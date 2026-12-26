"""Disjoint-Set (Union-Find) 5-level deduplication for papers, preprints, and DOCDB patent families."""

from __future__ import annotations

import re
from collections import defaultdict

from .models import CANONICAL_RANK_WEIGHT, ClusterGroup, DocumentItem

CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")
LATIN_WORD_RE = re.compile(r"[a-z0-9]+")


def bilingual_shingles(text: str) -> set[str]:
    low = str(text or "").lower()
    tokens: set[str] = {w for w in LATIN_WORD_RE.findall(low) if len(w) >= 2}
    cjk_seq = "".join(CJK_CHAR_RE.findall(low))
    if len(cjk_seq) == 1:
        tokens.add(cjk_seq)
    else:
        tokens.update(cjk_seq[i : i + 2] for i in range(len(cjk_seq) - 1))
    return tokens


def dice_similarity(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return (2.0 * inter) / (len(a) + len(b))


def _first_surname(authors: str) -> str:
    head = re.split(r"[,;&]+", str(authors or "").strip())[0].strip()
    if not head:
        return ""
    parts = [p for p in re.split(r"\s+", head) if p]
    return parts[0].lower() if parts else ""


def _canonical_sort_key(item: DocumentItem) -> tuple[int, int, int, str]:
    st_low = item.study_type.lower()
    if item.is_synthetic_duplicate:
        role_w = CANONICAL_RANK_WEIGHT["synthetic_duplicate"]
    elif item.is_preprint or "preprint" in st_low:
        role_w = CANONICAL_RANK_WEIGHT["preprint"]
    elif item.publication_number or "patent" in st_low:
        role_w = CANONICAL_RANK_WEIGHT["patent_technical_disclosure"]
    elif any(k in st_low for k in ("review", "survey")):
        role_w = CANONICAL_RANK_WEIGHT["review_or_survey"]
    elif any(k in st_low for k in ("editorial", "comment", "news", "errat")):
        role_w = CANONICAL_RANK_WEIGHT["editorial_or_commentary"]
    elif any(k in st_low for k in ("method", "benchmark", "protocol")):
        role_w = CANONICAL_RANK_WEIGHT["method_or_benchmark"]
    elif not item.abstract:
        role_w = CANONICAL_RANK_WEIGHT["metadata_incomplete"]
    else:
        role_w = CANONICAL_RANK_WEIGHT["original_empirical"]

    completeness = (
        int(bool(item.abstract)) * 4
        + int(bool(item.doi or item.publication_number)) * 2
        + int(bool(item.year))
        + int(bool(item.authors or item.assignee))
    )
    # Prefer earlier priority / primary patent jurisdiction (CN/US/EP before PCT mirror if equal)
    primary_bonus = 1 if (item.publication_number and not item.publication_number.startswith("WO")) else 0
    return (-role_w, -completeness, -primary_bonus, item.record_id)


class DisjointClusterIndex:
    """Path-compressed union-find tracking merge tiers per edge."""

    def __init__(self, keys: list[str]) -> None:
        self._parent: dict[str, str] = {k: k for k in keys}
        self._edge_reason: dict[tuple[str, str], str] = {}

    def root(self, key: str) -> str:
        cur = key
        while self._parent[cur] != cur:
            self._parent[cur] = self._parent[self._parent[cur]]
            cur = self._parent[cur]
        return cur

    def link(self, a: str, b: str, tier_code: str) -> None:
        ra, rb = self.root(a), self.root(b)
        if ra == rb:
            return
        if ra < rb:
            self._parent[rb] = ra
        else:
            self._parent[ra] = rb
        pair = (a, b) if a < b else (b, a)
        self._edge_reason.setdefault(pair, tier_code)

    def reason_for(self, a: str, b: str) -> str:
        pair = (a, b) if a < b else (b, a)
        if pair in self._edge_reason:
            return self._edge_reason[pair]
        for (u, v), code in self._edge_reason.items():
            if u == b or v == b:
                return code
        return "L2_EXACT_IDENTIFIER"


def cluster_duplicates(items: list[DocumentItem]) -> tuple[list[ClusterGroup], dict[str, tuple[str, str, str]]]:
    """Run 5-tier deduplication; returns clusters and map[record_id] -> (cluster_id, canonical_id, merge_tier)."""
    if not items:
        return [], {}

    by_id: dict[str, DocumentItem] = {it.record_id: it for it in items}
    uf = DisjointClusterIndex([it.record_id for it in items])

    # Level 1: Explicit links (duplicate_of / preprint_of / published_version_id)
    for it in items:
        if it.explicit_link and it.explicit_link in by_id and it.explicit_link != it.record_id:
            uf.link(it.record_id, it.explicit_link, "L1_EXPLICIT_RELATION")

    # Level 2: Exact identifiers (DOI / PMID / arXiv / Patent Pub No)
    id_buckets: dict[str, list[str]] = defaultdict(list)
    for it in items:
        for prefix, raw in (
            ("doi", it.doi),
            ("pmid", it.pmid.lower()),
            ("arxiv", it.arxiv_id.lower()),
            ("pat", it.publication_number.upper()),
        ):
            if raw:
                id_buckets[f"{prefix}:{raw}"].append(it.record_id)
    for rids in id_buckets.values():
        anchor = rids[0]
        for other in rids[1:]:
            uf.link(anchor, other, "L2_EXACT_IDENTIFIER")

    # Level 3: DOCDB patent family or shared priority number
    fam_buckets: dict[str, list[str]] = defaultdict(list)
    for it in items:
        if it.family_id:
            fam_buckets[f"fam:{it.family_id.lower()}"].append(it.record_id)
        if it.priority_number:
            fam_buckets[f"prio:{it.priority_number.upper()}"].append(it.record_id)
    for rids in fam_buckets.values():
        anchor = rids[0]
        for other in rids[1:]:
            uf.link(anchor, other, "L3_PATENT_FAMILY")

    # Precompute title shingles for Level 4 (preprint mirror) & Level 5 (fuzzy title+author)
    title_vecs = {it.record_id: bilingual_shingles(it.title) for it in items}
    surnames = {it.record_id: _first_surname(it.authors) for it in items}
    ordered_ids = [it.record_id for it in items]

    for i, aid in enumerate(ordered_ids):
        ia = by_id[aid]
        va = title_vecs[aid]
        if len(va) < 3:
            continue
        for bid in ordered_ids[i + 1 :]:
            if uf.root(aid) == uf.root(bid):
                continue
            ib = by_id[bid]
            vb = title_vecs[bid]
            if len(vb) < 3:
                continue
            sim = dice_similarity(va, vb)
            ydiff = abs((ia.year or 0) - (ib.year or 0)) if (ia.year and ib.year) else 0
            # Level 4: Preprint <-> Peer-reviewed mirror
            if (ia.is_preprint ^ ib.is_preprint) and sim >= 0.72 and ydiff <= 3:
                uf.link(aid, bid, "L4_PREPRINT_MIRROR")
                continue
            # Level 5: Fuzzy title + author/year near-duplicate (block distinct non-preprint DOIs)
            distinct_dois = bool(ia.doi and ib.doi and ia.doi != ib.doi and not (ia.is_preprint or ib.is_preprint))
            if not distinct_dois and sim >= 0.85:
                same_auth = bool(surnames[aid] and surnames[aid] == surnames[bid])
                same_yr = bool(ia.year and ib.year and ia.year == ib.year)
                if same_auth or same_yr:
                    uf.link(aid, bid, "L5_TITLE_AUTHOR_NEAR")

    grouped: dict[str, list[DocumentItem]] = defaultdict(list)
    for it in items:
        grouped[uf.root(it.record_id)].append(it)

    clusters: list[ClusterGroup] = []
    membership: dict[str, tuple[str, str, str]] = {}
    sorted_groups = sorted(grouped.values(), key=lambda grp: min(x.record_id for x in grp))

    for c_idx, members in enumerate(sorted_groups, 1):
        cid = f"CL-{c_idx:02d}"
        ordered_members = sorted(members, key=_canonical_sort_key)
        winner = ordered_members[0]
        merge_tiers: dict[str, str] = {}
        discrepancies: list[str] = []

        for m in ordered_members:
            if m.record_id == winner.record_id:
                membership[m.record_id] = (cid, winner.record_id, "")
            else:
                reason = uf.reason_for(winner.record_id, m.record_id)
                merge_tiers[m.record_id] = reason
                membership[m.record_id] = (cid, winner.record_id, reason)
                if winner.year and m.year and winner.year != m.year:
                    discrepancies.append(f"{m.record_id} 年份({m.year})与主记录 {winner.record_id}({winner.year})不同")
                if winner.doi and m.doi and winner.doi != m.doi:
                    discrepancies.append(f"{m.record_id} DOI({m.doi})与主记录 {winner.record_id}({winner.doi})属版本映射")

        clusters.append(
            ClusterGroup(
                cluster_id=cid,
                canonical_id=winner.record_id,
                member_ids=[m.record_id for m in ordered_members],
                merge_tiers=merge_tiers,
                field_discrepancies=discrepancies,
            )
        )

    return clusters, membership
