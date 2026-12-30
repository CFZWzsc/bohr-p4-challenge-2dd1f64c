"""Deterministic multi-tier deduplication, preprint folding, and DOCDB patent family clustering."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from .schema_types import (
    BilingualIndexer,
    CandidateDoc,
    DedupCluster,
    EvidenceKind,
    MergeEdge,
    MergeMechanism,
)


class _DisjointUnion:
    """Compact path-compressed union-find with component member lookup."""

    def __init__(self, keys: list[str]) -> None:
        self._parent: dict[str, str] = {k: k for k in keys}
        self._members: dict[str, set[str]] = {k: {k} for k in keys}

    def find(self, key: str) -> str:
        root = key
        while self._parent[root] != root:
            root = self._parent[root]
        while self._parent[key] != root:
            nxt = self._parent[key]
            self._parent[key] = root
            key = nxt
        return root

    def component(self, key: str) -> set[str]:
        return self._members[self.find(key)]

    def union(self, left: str, right: str) -> bool:
        rl, rr = self.find(left), self.find(right)
        if rl == rr:
            return False
        keep, drop = (rl, rr) if rl < rr else (rr, rl)
        self._parent[drop] = keep
        self._members[keep] |= self._members.pop(drop)
        return True


@dataclass(slots=True)
class MergeReport:
    clusters: list[DedupCluster] = field(default_factory=list)
    record_to_cluster: dict[str, str] = field(default_factory=dict)
    mirror_edges: dict[str, MergeEdge] = field(default_factory=dict)
    canonical_ids: set[str] = field(default_factory=set)
    patent_family_merges: int = 0
    preprint_merges: int = 0


class IdentityGraphMerger:
    """Performs 5-tier deduplication with component-level DOI/patent guards and peer-reviewed master selection."""

    def __init__(self, docs: list[CandidateDoc], kind_lookup: dict[str, EvidenceKind]) -> None:
        self.docs = docs
        self.by_id: dict[str, CandidateDoc] = {d.record_id: d for d in docs}
        self.kind_lookup = kind_lookup
        self.title_tokens: dict[str, frozenset[str]] = {
            d.record_id: BilingualIndexer.normalized_title_tokens(d.title) for d in docs
        }

    def _components_compatible(self, dsu: _DisjointUnion, left_id: str, right_id: str) -> bool:
        combined = dsu.component(left_id) | dsu.component(right_id)
        formal_dois = {
            self.by_id[mid].doi
            for mid in combined
            if self.by_id[mid].doi and not self.by_id[mid].is_preprint
        }
        if len(formal_dois) > 1:
            return False

        patents = [self.by_id[mid].patent for mid in combined if self.by_id[mid].patent and self.by_id[mid].patent.pub_number]
        if len(patents) > 1:
            anchor = patents[0]
            for peer in patents[1:]:
                if peer.pub_number == anchor.pub_number:
                    continue
                same_fam = bool(anchor.family_id and peer.family_id and anchor.family_id == peer.family_id)
                same_prio = bool(anchor.priority_number and peer.priority_number and anchor.priority_number == peer.priority_number)
                if not (same_fam or same_prio):
                    return False
        return True

    def run(self) -> MergeReport:
        ids = [d.record_id for d in self.docs]
        dsu = _DisjointUnion(ids)
        pair_meta: dict[tuple[str, str], tuple[MergeMechanism, float, str]] = {}

        def link(a_id: str, b_id: str, mech: MergeMechanism, sim: float, note: str, enforce_guard: bool = False) -> bool:
            if a_id == b_id or a_id not in self.by_id or b_id not in self.by_id:
                return False
            if dsu.find(a_id) == dsu.find(b_id):
                return False
            if enforce_guard and not self._components_compatible(dsu, a_id, b_id):
                return False
            edge_key = (a_id, b_id) if a_id < b_id else (b_id, a_id)
            if edge_key not in pair_meta:
                pair_meta[edge_key] = (mech, sim, note)
            return dsu.union(a_id, b_id)

        # Tier 1: Explicit duplicate / preprint link
        for doc in self.docs:
            if doc.explicit_duplicate_of and doc.explicit_duplicate_of in self.by_id:
                link(doc.record_id, doc.explicit_duplicate_of, MergeMechanism.EXPLICIT, 1.0, "输入显式指定重复或预印本关联")

        # Tier 2: Exact canonical identifier (DOI / PMID / PMCID / arXiv / Patent pub)
        id_buckets: dict[str, list[str]] = defaultdict(list)
        for doc in self.docs:
            if doc.doi:
                id_buckets[f"doi:{doc.doi}"].append(doc.record_id)
            if doc.pmid:
                id_buckets[f"pmid:{doc.pmid}"].append(doc.record_id)
            if doc.pmcid:
                id_buckets[f"pmcid:{doc.pmcid.lower()}"].append(doc.record_id)
            if doc.arxiv_id:
                id_buckets[f"arxiv:{doc.arxiv_id}"].append(doc.record_id)
            if doc.patent and doc.patent.pub_number:
                id_buckets[f"pat:{doc.patent.pub_number}"].append(doc.record_id)

        for key_label, members in id_buckets.items():
            if len(members) > 1:
                anchor = members[0]
                for peer in members[1:]:
                    link(anchor, peer, MergeMechanism.EXACT_ID, 1.0, f"精确标识符一致({key_label})")

        # Tier 3: DOCDB patent simple family / priority number match
        fam_buckets: dict[str, list[str]] = defaultdict(list)
        for doc in self.docs:
            if doc.patent is None:
                continue
            if doc.patent.family_id:
                fam_buckets[f"fam:{doc.patent.family_id}"].append(doc.record_id)
            if doc.patent.priority_number:
                fam_buckets[f"prio:{doc.patent.priority_number}"].append(doc.record_id)

        for fam_label, members in fam_buckets.items():
            if len(members) > 1:
                anchor = members[0]
                for peer in members[1:]:
                    link(anchor, peer, MergeMechanism.PATENT_FAMILY, 1.0, f"DOCDB同族专利优先权一致({fam_label})")

        # Tier 4: Preprint-to-Published single-best match (prevents hub transitive collapse)
        preprints = [d for d in self.docs if d.is_preprint and len(self.title_tokens[d.record_id]) >= 3]
        non_preprints = [d for d in self.docs if not d.is_preprint and len(self.title_tokens[d.record_id]) >= 3]
        for pdoc in preprints:
            ptok = self.title_tokens[pdoc.record_id]
            best_target: tuple[tuple[Any, ...], CandidateDoc, float] | None = None
            for cdoc in non_preprints:
                if dsu.find(pdoc.record_id) == dsu.find(cdoc.record_id):
                    continue
                if not self._components_compatible(dsu, pdoc.record_id, cdoc.record_id):
                    continue
                yr_gap = abs(pdoc.year - cdoc.year) if (pdoc.year is not None and cdoc.year is not None) else 0
                if yr_gap > 3:
                    continue
                sim = BilingualIndexer.dice_overlap(ptok, self.title_tokens[cdoc.record_id])
                if sim < 0.78:
                    continue
                both_authors = bool(pdoc.first_author_surname and cdoc.first_author_surname)
                author_match = both_authors and (pdoc.first_author_surname == cdoc.first_author_surname)
                if both_authors and not author_match and sim < 0.90:
                    continue
                cand_rank = (-round(sim, 4), 0 if author_match else 1, yr_gap, 1 if cdoc.is_synthetic_duplicate else 0, cdoc.record_id)
                if best_target is None or cand_rank < best_target[0]:
                    best_target = (cand_rank, cdoc, sim)
            if best_target is not None:
                _, winner_doc, best_sim = best_target
                link(
                    pdoc.record_id,
                    winner_doc.record_id,
                    MergeMechanism.PREPRINT_MIRROR,
                    round(best_sim, 3),
                    f"预印本单一最优匹配正式版(Dice={best_sim:.2f})",
                    enforce_guard=True,
                )

        # Tier 5: Fuzzy title + first-author/year match (strict full-component DOI/patent guard)
        total = len(self.docs)
        for i in range(total):
            left = self.docs[i]
            ltok = self.title_tokens[left.record_id]
            if len(ltok) < 3 or left.is_preprint:
                continue
            for j in range(i + 1, total):
                right = self.docs[j]
                if right.is_preprint or dsu.find(left.record_id) == dsu.find(right.record_id):
                    continue
                rtok = self.title_tokens[right.record_id]
                if len(rtok) < 3:
                    continue
                if not self._components_compatible(dsu, left.record_id, right.record_id):
                    continue
                sim = BilingualIndexer.dice_overlap(ltok, rtok)
                if sim < 0.86:
                    continue
                author_ok = bool(
                    left.first_author_surname and right.first_author_surname
                    and left.first_author_surname == right.first_author_surname
                )
                year_ok = left.year is not None and right.year is not None and left.year == right.year
                if author_ok or year_ok:
                    link(
                        left.record_id,
                        right.record_id,
                        MergeMechanism.FUZZY_KEY,
                        round(sim, 3),
                        f"规范化题名+首作者/年份模糊命中(Dice={sim:.2f})",
                        enforce_guard=True,
                    )

        # Assemble deterministic clusters
        groups: dict[str, list[str]] = defaultdict(list)
        for rid in ids:
            groups[dsu.find(rid)].append(rid)

        report = MergeReport()
        ordered_groups = sorted(groups.values(), key=lambda g: min(g))

        for c_idx, member_ids in enumerate(ordered_groups, start=1):
            cluster_id = f"CL-{c_idx:02d}"
            master_id = min(member_ids, key=self._master_priority_key)
            master_doc = self.by_id[master_id]
            report.canonical_ids.add(master_id)

            source_dbs = sorted({self.by_id[m].source_db for m in member_ids if self.by_id[m].source_db})
            mirrors: list[MergeEdge] = []

            for m_id in sorted(member_ids):
                report.record_to_cluster[m_id] = cluster_id
                if m_id == master_id:
                    continue
                mirror_doc = self.by_id[m_id]
                mech, sim, note = self._resolve_pair_reason(master_id, m_id, pair_meta)
                diffs = self._collect_field_diffs(master_doc, mirror_doc)
                edge = MergeEdge(
                    mirror_id=m_id,
                    canonical_id=master_id,
                    mechanism=mech,
                    similarity=sim,
                    is_preprint=mirror_doc.is_preprint,
                    evidence_note=note,
                    field_diffs=diffs,
                )
                mirrors.append(edge)
                report.mirror_edges[m_id] = edge
                if mech == MergeMechanism.PATENT_FAMILY:
                    report.patent_family_merges += 1
                if mirror_doc.is_preprint:
                    report.preprint_merges += 1

            report.clusters.append(
                DedupCluster(
                    cluster_id=cluster_id,
                    canonical_id=master_id,
                    canonical_identifier=master_doc.primary_identifier,
                    source_dbs=source_dbs,
                    member_ids=sorted(member_ids),
                    mirrors=mirrors,
                )
            )

        return report

    def _master_priority_key(self, record_id: str) -> tuple[Any, ...]:
        doc = self.by_id[record_id]
        kind = self.kind_lookup.get(record_id, EvidenceKind.INCOMPLETE)
        is_wo_pct = 1 if (doc.patent and doc.patent.pub_number.startswith("WO")) else 0
        return (
            1 if doc.is_synthetic_duplicate else 0,
            1 if doc.is_preprint else 0,
            -kind.master_rank,
            is_wo_pct,
            0 if len(doc.body_text) >= 40 else 1,
            -len(doc.body_text),
            -doc.completeness_ratio,
            -(doc.year or 0),
            doc.record_id,
        )

    @staticmethod
    def _resolve_pair_reason(
        master_id: str,
        mirror_id: str,
        pair_meta: dict[tuple[str, str], tuple[MergeMechanism, float, str]],
    ) -> tuple[MergeMechanism, float, str]:
        direct_key = (master_id, mirror_id) if master_id < mirror_id else (mirror_id, master_id)
        if direct_key in pair_meta:
            return pair_meta[direct_key]
        for (a_id, b_id), meta in pair_meta.items():
            if mirror_id in (a_id, b_id):
                return meta
        return MergeMechanism.FUZZY_KEY, 0.85, "传递闭包归并至同一研究簇"

    @staticmethod
    def _collect_field_diffs(master: CandidateDoc, mirror: CandidateDoc) -> list[str]:
        diffs: list[str] = []
        if master.year != mirror.year:
            diffs.append(f"year:{master.year} vs {mirror.year}")
        if master.doi and mirror.doi and master.doi != mirror.doi:
            diffs.append(f"doi:{master.doi} vs {mirror.doi}")
        if master.patent and mirror.patent and master.patent.pub_number != mirror.patent.pub_number:
            diffs.append(f"pub_number:{master.patent.pub_number} vs {mirror.patent.pub_number}")
        if master.venue and mirror.venue and master.venue.lower() != mirror.venue.lower():
            diffs.append(f"venue:{master.venue[:40]} vs {mirror.venue[:40]}")
        if bool(master.abstract) != bool(mirror.abstract):
            diffs.append("abstract_completeness_diff")
        return diffs
