"""Anti-title-trap 5-facet bilingual scoring, patent/date auditing, deterministic tie-breaking, and brief writers."""

from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from .deduplicator import bilingual_shingles, cluster_duplicates
from .models import (
    ClusterGroup,
    DECISION_CODE_CATALOG,
    DocumentItem,
    EVIDENCE_WEIGHT_TABLE,
    FacetVector,
    RankedRow,
    ScreeningSpec,
    ScreeningTier,
    SnapshotBundle,
    TIE_BREAK_SPEC,
)
from .readers import extract_year

IPC_CPC_RE = re.compile(r"^[A-HY]\d{2}[A-Z](?:\s*\d+/\d+)?$")
QUANT_SIGNAL_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*(?:%|°c|c\b|k\b|h\b|hr\b|hrs\b|min\b|mv|v\b|ma|nm|um|µm|mg|ml|mmol|molar|kj|ev|pa|mpa)\b"
    r"|\bn\s*=\s*\d+|\bp\s*[<=>]\s*0\.\d+|\btm\s*[=≈><]\s*\d+|\bkcat\b|\bkm\b|\bpce\b|\bvoc\b|\bt9[05]\b|±\s*\d)",
    re.I,
)
METHOD_SIGNAL_RE = re.compile(
    r"\b(?:experiment|assay|measured|synthesiz|characteriz|mutation|variant|directed evolution|control|replicate|"
    r"cohort|randomized|trial|benchmark|kinetics|dsc|hplc|xrd|sem|tem|claim\s*1|comprising|wherein|"
    r"实验|实测|突变体|测定|对照|重复|动力学|表征|权利要求)\b",
    re.I,
)
EDITORIAL_RE = re.compile(r"\b(?:editorial|commentary|news\s+feature|perspective|opinion|corrigendum|erratum|letter\s+to\s+the\s+editor|社论|新闻评论|勘误)\b", re.I)
REVIEW_RE = re.compile(r"\b(?:review|survey|overview|mini-?review|progress\s+report|state\s+of\s+the\s+art|综述|评述|研究进展)\b", re.I)
BENCHMARK_RE = re.compile(r"\b(?:benchmark|high-throughput\s+assay|screening\s+assay|dataset|protocol|pipeline|基准|数据集|筛选平台)\b", re.I)

STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "and", "for", "with", "that", "this", "from", "into", "over", "under", "using", "based",
        "study", "studies", "paper", "results", "show", "shows", "across", "within", "between", "their",
        "which", "where", "were", "have", "been", "also", "such", "than", "more", "most", "high", "low",
        "can", "may", "are", "was", "not", "all", "new", "our", "via", "per",
    }
)


def _query_token_pool(spec: ScreeningSpec) -> tuple[set[str], set[str]]:
    base_str = " ".join([spec.research_question, *spec.keywords, *spec.inclusion_criteria])
    full_toks = {t for t in bilingual_shingles(base_str) if t not in STOPWORDS}
    kw_toks = {t for t in bilingual_shingles(" ".join(spec.keywords)) if t not in STOPWORDS} or full_toks
    return full_toks, kw_toks


def _exclusion_system_tokens(spec: ScreeningSpec) -> set[str]:
    excl_blob = " ".join(spec.exclusion_criteria).lower()
    # Extract concrete domain nouns/acronyms inside parentheses or English tokens in exclusion rules
    cand = {t for t in bilingual_shingles(excl_blob) if t not in STOPWORDS and len(t) >= 3}
    # Subtract query tokens so we never penalize target-domain terms mentioned inside exclusion clauses
    q_all, _ = _query_token_pool(spec)
    generic_excl = {
        "non", "without", "pure", "only", "pre", "prior", "before", "early", "news", "editorial",
        "opinion", "commentary", "data", "study", "studies", "paper", "system", "research",
        "非", "纯", "以前", "早期", "研究", "数据", "支撑", "文章", "体系", "评论", "观点", "社论", "新闻",
    }
    return {t for t in (cand - q_all) if t not in generic_excl}


def _classify_evidence_type(item: DocumentItem) -> str:
    st = item.study_type.lower()
    head_tail = f"{st} {item.title}"
    if item.publication_number or "patent" in st:
        return "patent_technical_disclosure"
    if EDITORIAL_RE.search(head_tail) or "editorial" in st:
        return "editorial_or_commentary"
    if not item.abstract.strip() and not item.independent_claim.strip():
        return "metadata_incomplete"
    if REVIEW_RE.search(head_tail) or "review" in st or "no new experimental" in item.abstract.lower() or "without reporting new experimental" in item.abstract.lower():
        return "review_or_survey"
    if BENCHMARK_RE.search(f"{st} {item.title}") or "method" in st or "benchmark" in st:
        return "method_or_benchmark"
    return "original_empirical"


def _audit_ipc_cpc(codes: list[str]) -> tuple[list[str], list[str]]:
    valid: list[str] = []
    invalid: list[str] = []
    for raw in codes:
        norm = re.sub(r"\s+", "", raw.strip().upper())
        if not norm:
            continue
        if IPC_CPC_RE.match(norm):
            valid.append(norm)
        else:
            invalid.append(raw.strip())
    return valid, invalid


def _split_claim_clauses(claim_text: str) -> list[str]:
    if not claim_text.strip():
        return []
    parts = [p.strip() for p in re.split(r"(?:;\s*|\bcomprising\b|\bwherein\b|\([a-z0-9]+\))", claim_text, flags=re.I) if len(p.strip()) >= 8]
    return parts[:6]


def _check_date_window(item: DocumentItem, spec: ScreeningSpec) -> bool | None:
    if spec.year_min is None and spec.year_max is None:
        return True
    eff_years = [y for y in (item.year, extract_year(item.priority_date)) if y is not None]
    if not eff_years:
        return None
    lo = spec.year_min if spec.year_min is not None else 0
    hi = spec.year_max if spec.year_max is not None else 9999
    return any(lo <= y <= hi for y in eff_years)


def _compute_facets_and_tier(
    item: DocumentItem,
    spec: ScreeningSpec,
    q_full: set[str],
    q_kw: set[str],
    excl_sys: set[str],
    is_merged: bool,
    canonical_id: str,
    merge_tier: str,
    dissents: list[str],
) -> tuple[FacetVector, ScreeningTier, str, str, list[str], str, bool, list[str], list[str], list[str], bool | None, str, str]:
    ev_type = _classify_evidence_type(item)
    valid_ipc, invalid_ipc = _audit_ipc_cpc(item.ipc_cpc)
    claim_clauses = _split_claim_clauses(item.independent_claim)
    in_window = _check_date_window(item, spec)

    title_toks = {t for t in bilingual_shingles(item.title) if t not in STOPWORDS}
    body_blob = f"{item.abstract} {item.independent_claim}"
    body_toks = {t for t in bilingual_shingles(body_blob) if t not in STOPWORDS}

    denom_kw = max(min(len(q_kw), 10), 1)
    denom_full = max(min(len(q_full), 14), 1)
    t_overlap = min(len(title_toks & q_full) / denom_full, 1.0)
    b_overlap = min(len(body_toks & q_full) / denom_full, 1.0)
    kw_body = min(len(body_toks & q_kw) / denom_kw, 1.0)

    # Anti-title-trap F1 (0-30): abstract/claims carry 2.25x weight over title
    weighted_fit = (2.25 * max(b_overlap, kw_body) + 1.0 * t_overlap) / 3.25
    title_trap = bool(
        (t_overlap >= 0.28 and (ev_type == "review_or_survey" or b_overlap < t_overlap * 0.55))
        or (ev_type == "review_or_survey" and len(title_toks & q_kw) >= 2)
    )
    f1_raw = min(30.0, weighted_fit * 34.0)
    f1 = round(f1_raw * 0.72 if (title_trap and ev_type == "review_or_survey") else f1_raw, 2)

    # F2 Object/System/Classification fit (0-20)
    excl_hits = body_toks & excl_sys
    title_excl_hits = title_toks & excl_sys
    zero_target_cue = bool(
        re.search(
            r"\b(?:zero|no|without)\s+(?:[A-Za-z0-9\-/]+\s+){1,5}(?:involvement|involved|component|absorber|substrate|activity|target)\b"
            r"|(?:不涉及|不含|零)\S{0,8}(?:参与|体系|底物|材料)",
            item.abstract,
            re.I,
        )
    )
    sys_mismatch = bool(
        bool(title_excl_hits)
        or zero_target_cue
        or (len(excl_hits) >= 1 and kw_body < 0.30)
        or (len(excl_hits) >= 2 and b_overlap < 0.45)
    )
    if sys_mismatch:
        f2 = round(max(0.0, 4.0 * kw_body), 2)
    else:
        ipc_bonus = 3.0 if valid_ipc else 0.0
        f2 = round(min(20.0, kw_body * 18.0 + b_overlap * 5.0 + ipc_bonus), 2)

    # F3 Method & Quantitative Rigor (0-20)
    quant_n = len(QUANT_SIGNAL_RE.findall(body_blob))
    meth_n = len(METHOD_SIGNAL_RE.findall(body_blob))
    if ev_type in {"editorial_or_commentary", "metadata_incomplete"}:
        f3 = 0.0
    elif ev_type == "review_or_survey":
        f3 = round(min(6.0, meth_n * 1.5), 2)
    else:
        f3 = round(min(20.0, quant_n * 3.2 + meth_n * 2.4 + (3.0 if claim_clauses else 0.0)), 2)

    # F4 Evidence Type Weight (0-20)
    f4 = float(EVIDENCE_WEIGHT_TABLE.get(ev_type, 10))

    # F5 Timeframe & Metadata Completeness (0-10)
    time_pts = 6.0 if in_window is True else (2.0 if in_window is None else 0.0)
    meta_pts = (
        (1.5 if item.abstract else 0.0)
        + (1.0 if (item.doi or item.publication_number or item.arxiv_id) else 0.0)
        + (0.8 if item.year else 0.0)
        + (0.7 if (item.authors or item.assignee) else 0.0)
    )
    f5 = round(min(10.0, time_pts + meta_pts), 2)

    facets = FacetVector(f1, f2, f3, f4, f5)
    codes: list[str] = []
    hr_status = "not_required"
    confidence = "high"

    if is_merged:
        tier = ScreeningTier.MERGED_DUPLICATE
        rel_code, rel_zh = "indirectly_relevant", "重复归并镜像"
        codes.append("EX-DUP")
        rationale = f"按 {merge_tier} 归并至规范主记录 {canonical_id}，保留原始来源不重复计入排位。"
    elif dissents:
        tier = ScreeningTier.PENDING_HUMAN_REVIEW
        rel_code, rel_zh = "undetermined_needs_review", "待定_信息不足或分歧"
        codes.append("REV-CONFLICT")
        hr_status = "pending_unexecuted"
        confidence = "low"
        rationale = f"输入含显式标注意见分歧（{len(dissents)}方观点冲突），交人工复核且不擅自裁定。"
    elif ev_type == "metadata_incomplete" or "material_not_machine_readable" in item.extra_notes:
        tier = ScreeningTier.PENDING_HUMAN_REVIEW
        rel_code, rel_zh = "undetermined_needs_review", "待定_信息不足或分歧"
        codes.append("REV-META")
        hr_status = "pending_unexecuted"
        confidence = "low"
        rationale = "缺失摘要或无可读取文本层，依据有限快照原则转入待人工复核队列，不凭标题臆断。"
    elif ev_type == "editorial_or_commentary":
        tier = ScreeningTier.EXCLUDE_OUT_OF_SCOPE
        rel_code, rel_zh = "not_relevant", "不相关"
        codes.append("EX-TYPE")
        rationale = "属社论/新闻评论类非实质研究文献，违反研究类型纳入条件。"
    elif sys_mismatch:
        tier = ScreeningTier.EXCLUDE_OUT_OF_SCOPE
        rel_code, rel_zh = "not_relevant", "不相关"
        codes.append("EX-SYS")
        rationale = "摘要实质研究对象或材料/生物体系与目标问题不匹配，属跨体系噪声。"
    elif in_window is False:
        tier = ScreeningTier.EXCLUDE_OUT_OF_SCOPE
        rel_code, rel_zh = "not_relevant", "不相关"
        codes.append("EX-TIME")
        rationale = f"文献年份({item.year})超出限定时间窗({spec.timeframe_raw or f'{spec.year_min}-{spec.year_max}'})。"
    elif ev_type == "review_or_survey":
        if f1 + f2 >= 14.0:
            tier = ScreeningTier.RETAIN_SECONDARY_CONTEXT
            rel_code, rel_zh = "indirectly_relevant", "间接相关"
            rationale = "主题相关综述文献，无新增原创实验数据，按反标题词面陷阱规则排于核心实证之后。"
        else:
            tier = ScreeningTier.EXCLUDE_OUT_OF_SCOPE
            rel_code, rel_zh = "not_relevant", "不相关"
            codes.append("EX-SCOPE")
            rationale = "综述内容与目标研究问题实质契合度不足。"
    elif (
        (facets.composite >= 52.0 and ev_type in {"original_empirical", "patent_technical_disclosure"})
        or (facets.composite >= 46.0 and f3 >= 8.0 and ev_type == "method_or_benchmark")
    ):
        tier = ScreeningTier.RETAIN_CORE_EVIDENCE
        rel_code, rel_zh = "directly_relevant", "直接相关"
        rationale = f"直接契合研究问题与对象体系，具备可核对定量实证或权利要求参数（综合分 {facets.composite}）。"
    elif facets.composite >= 34.0:
        tier = ScreeningTier.RETAIN_SECONDARY_CONTEXT
        rel_code, rel_zh = "indirectly_relevant", "间接相关"
        confidence = "medium"
        rationale = f"提供相邻方法参考或部分契合证据（综合分 {facets.composite}），列为次级背景保留。"
    else:
        tier = ScreeningTier.EXCLUDE_OUT_OF_SCOPE
        rel_code, rel_zh = "not_relevant", "不相关"
        codes.append("EX-SCOPE")
        rationale = "摘要与目标研究问题及纳入条件语义契合度过低，排除。"

    return (
        facets,
        tier,
        rel_code,
        rel_zh,
        codes,
        ev_type,
        title_trap,
        valid_ipc,
        invalid_ipc,
        claim_clauses,
        in_window,
        hr_status,
        rationale if confidence != "high" or not title_trap else f"{rationale}",
    )


def _tie_sort_key(row: RankedRow) -> tuple[int, float, float, float, int, str]:
    return (
        -int(row.tier),
        -row.facets.composite,
        -row.facets.f4_evidence_type,
        -row.facets.core_pair,
        -(row.item.year or 0),
        row.item.record_id,
    )


def _audit_tie_groups(rows: list[RankedRow]) -> list[dict[str, Any]]:
    buckets: dict[tuple[int, float], list[RankedRow]] = defaultdict(list)
    for r in rows:
        buckets[(int(r.tier), r.facets.composite)].append(r)
    groups: list[dict[str, Any]] = []
    for (tier_val, score), grp in sorted(buckets.items(), key=lambda kv: (-kv[0][0], -kv[0][1])):
        if len(grp) < 2:
            continue
        breaker = "record_id ASC"
        if len({g.facets.f4_evidence_type for g in grp}) > 1:
            breaker = "evidence_type_weight DESC"
        elif len({g.facets.core_pair for g in grp}) > 1:
            breaker = "core_relevance_f1_f2 DESC"
        elif len({g.item.year or 0 for g in grp}) > 1:
            breaker = "year DESC"
        groups.append(
            {
                "tier_priority": tier_val,
                "composite_score": score,
                "record_ids": [g.item.record_id for g in grp],
                "resolved_by": breaker,
            }
        )
    return groups


def _audit_reference_coverage(rows: list[RankedRow], spec: ScreeningSpec) -> dict[str, Any]:
    if not spec.reference_set:
        return {
            "reference_set_source": "not_provided_in_snapshot",
            "reference_set_size": 0,
            "hit_count": None,
            "coverage": None,
            "precision_at_k": None,
            "recall_at_k": None,
            "ndcg_at_k": None,
            "omissions": [],
        }

    ref_ids = spec.reference_set
    cand_id_set = {
        v.lower()
        for r in rows
        for v in (r.item.doi, r.item.publication_number, r.item.arxiv_id, r.item.pmid, r.item.record_id)
        if v
    }
    hits = [rid for rid in ref_ids if rid in cand_id_set]
    cov = round(len(hits) / len(ref_ids), 4)

    canonical_rows = [r for r in rows if not r.is_merged]
    top_slice = canonical_rows[: max(spec.top_k, 1)]
    rel_flags = [
        1
        if any(
            v.lower() in set(ref_ids)
            for v in (r.item.doi, r.item.publication_number, r.item.arxiv_id, r.item.pmid, r.item.record_id)
            if v
        )
        else 0
        for r in top_slice
    ]
    p_at_k = round(sum(rel_flags) / max(len(top_slice), 1), 4)
    r_at_k = round(sum(rel_flags) / len(ref_ids), 4)
    dcg = sum(flag / math.log2(idx + 2) for idx, flag in enumerate(rel_flags))
    ideal_n = min(len(ref_ids), len(top_slice))
    idcg = sum(1.0 / math.log2(idx + 2) for idx in range(ideal_n)) or 1.0
    ndcg = round(dcg / idcg, 4)

    omissions = [
        {
            "omission_id": f"OM-{idx:02d}",
            "ref_id": rid,
            "reason": "query_terms_present_but_record_not_returned",
            "detail_zh": "该冻结参考集标识未出现在当前本地快照候选清单中，需补充检索式验证（未执行实时联网检索）。",
        }
        for idx, rid in enumerate(ref_ids, 1)
        if rid not in cand_id_set
    ]
    return {
        "reference_set_source": spec.reference_set_source,
        "reference_set_size": len(ref_ids),
        "hit_count": len(hits),
        "coverage": cov,
        "precision_at_k": p_at_k,
        "recall_at_k": r_at_k,
        "ndcg_at_k": ndcg,
        "omissions": omissions,
    }


def _write_ledger_csv(path: Path, rows: list[RankedRow]) -> None:
    cols = [
        "rank", "record_id", "cluster_id", "canonical_id", "merge_tier",
        "relevance_level", "screening_tier", "decision_codes", "evidence_type",
        "composite_score", "F1", "F2", "F3", "F4", "F5", "title_trap_flag",
        "year", "identifier", "human_review_status", "source_file", "locator", "rationale_zh",
    ]
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            fd = r.facets.as_dict()
            w.writerow(
                {
                    "rank": r.rank,
                    "record_id": r.item.record_id,
                    "cluster_id": r.cluster_id,
                    "canonical_id": r.canonical_id,
                    "merge_tier": r.merge_tier,
                    "relevance_level": r.relevance_level,
                    "screening_tier": r.tier.slug,
                    "decision_codes": ";".join(r.decision_codes),
                    "evidence_type": r.evidence_type,
                    "composite_score": r.facets.composite,
                    **fd,
                    "title_trap_flag": r.title_trap_flag,
                    "year": r.item.year or "",
                    "identifier": r.item.primary_identifier,
                    "human_review_status": r.human_review_status,
                    "source_file": r.item.source_file,
                    "locator": r.item.locator,
                    "rationale_zh": r.rationale_zh,
                }
            )


def _build_brief_markdown(
    bundle: SnapshotBundle,
    rows: list[RankedRow],
    clusters: list[ClusterGroup],
    conservation: dict[str, Any],
    tie_groups: list[dict[str, Any]],
    ref_audit: dict[str, Any],
    patent_audit: dict[str, Any],
) -> str:
    spec = bundle.spec
    lines = [
        "# 文献筛选与智能排序预分析简报（CiteSieve Studio）",
        "",
        f"- **case_id**: `{spec.case_id}`",
        f"- **研究问题**: {spec.research_question or '（见 /input/task.md）'}",
        f"- **限定时间窗**: `{spec.timeframe_raw or f'{spec.year_min}-{spec.year_max}'}` | **top_k**: `{spec.top_k}`",
        f"- **数量守恒**: `N_raw={conservation['n_raw']} = N_canonical({conservation['n_canonical']}) + N_merged({conservation['n_merged']})` | "
        f"`core={conservation['n_core']}, secondary={conservation['n_secondary']}, pending={conservation['n_pending']}, excluded={conservation['n_excluded']}`",
        f"- **去重/同族簇数（含镜像）**: `{sum(1 for c in clusters if len(c.member_ids) > 1)}` | **平局组数**: `{len(tie_groups)}` | **参考集**: `{ref_audit['reference_set_source']}`",
        "",
        "## 运行时 output_contract（原样照录，最终 result.json 顶层必须 100% 覆写）",
        "```json",
        json.dumps(spec.output_contract, ensure_ascii=False, indent=2),
        "```",
        "",
        "## 全量候选基线排位与词边界原文短引",
        "| Rank | ID | Cluster | 分层 | 相关性 | 码 | 类型 | 总分 (F1/F2/F3/F4/F5) | 年份 | 标识 | 来源 | 短引 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        fd = r.facets.as_dict()
        q_clean = r.quote_text.replace("|", "/").replace("\n", " ")[:95]
        lines.append(
            f"| {r.rank} | {r.item.record_id} | {r.cluster_id} | {r.tier.slug} | {r.relevance_zh} | "
            f"{','.join(r.decision_codes) or '-'} | {r.evidence_type} | "
            f"{r.facets.composite} ({fd['F1']}/{fd['F2']}/{fd['F3']}/{fd['F4']}/{fd['F5']}) | "
            f"{r.item.year or 'NA'} | {r.item.primary_identifier} | {r.item.source_file}#{r.item.locator} | {q_clean} |"
        )
    multi_clusters = [c for c in clusters if len(c.member_ids) > 1]
    if multi_clusters:
        lines.extend(["", "## 去重 / 预印本 / DOCDB 同族专利归并簇"])
        for c in multi_clusters:
            lines.append(f"- `{c.cluster_id}` 主记录 `{c.canonical_id}` <- 镜像 `{c.merge_tiers}` | 字段差异: `{c.field_discrepancies or '无'}`")
    if patent_audit["patent_count"] > 0:
        lines.extend(
            [
                "",
                "## 专利分类号、权利要求与日期窗预审",
                f"- 专利记录数: `{patent_audit['patent_count']}` | 有效 IPC/CPC: `{patent_audit['valid_ipc_cpc']}` | 异常分类号: `{patent_audit['invalid_ipc_cpc']}`",
            ]
        )
        for pr in patent_audit["records"]:
            lines.append(
                f"- `{pr['record_id']}` ({pr['publication_number']}): assignee=`{pr['assignee']}` priority=`{pr['priority_date']}` year=`{pr['year']}` in_window=`{pr['in_date_window']}` claims=`{pr['claim_clauses']}`"
            )
    if tie_groups:
        lines.extend(["", "## 同分组裁决明细"])
        for tg in tie_groups:
            lines.append(f"- tier={tg['tier_priority']} score={tg['composite_score']}: {tg['record_ids']} -> `{tg['resolved_by']}`")
    pending_rows = [r for r in rows if r.tier == ScreeningTier.PENDING_HUMAN_REVIEW]
    if pending_rows:
        lines.extend(["", "## 待人工复核队列（固定标 pending_unexecuted）"])
        for pr in pending_rows:
            lines.append(f"- `{pr.item.record_id}` ({','.join(pr.decision_codes)}): {pr.rationale_zh} | 分歧={pr.dissent_opinions}")
    return "\n".join(lines) + "\n"


def _build_abstracts_dossier(bundle: SnapshotBundle, rows: list[RankedRow]) -> str:
    blocks = ["# 候选语料无损摘要、权利要求与分歧档案", ""]
    for r in rows:
        it = r.item
        blocks.append(f"## [{r.rank}] {it.record_id} | {it.title}")
        blocks.append(
            f"- Source: `{it.source_file}#{it.locator}` | Year: `{it.year or 'NA'}` | ID: `{it.primary_identifier}` | Type: `{r.evidence_type}`"
        )
        if it.authors or it.assignee:
            blocks.append(f"- Authors/Assignee: {it.authors or it.assignee}")
        if it.ipc_cpc or it.family_id or it.priority_number:
            blocks.append(
                f"- PatentMeta: family=`{it.family_id}` priority=`{it.priority_number}` ({it.priority_date}) ipc_cpc=`{it.ipc_cpc}`"
            )
        blocks.append(f"- Abstract: {it.abstract or '[MISSING — 摘要为空；quote 须逐字引用上方原文 Title，禁止把缺失提示写入 quote]'}")
        if it.independent_claim:
            blocks.append(f"- IndependentClaim: {it.independent_claim}")
        if r.dissent_opinions:
            blocks.append(f"- LabeledConflictingOpinions (pending_unexecuted): {json.dumps(r.dissent_opinions, ensure_ascii=False)}")
        blocks.append("")
    return "\n".join(blocks)


def build_preanalysis(bundle: SnapshotBundle, work_dir: Path, out_dir: Path) -> dict[str, Any]:
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    clusters, membership = cluster_duplicates(bundle.items)
    q_full, q_kw = _query_token_pool(bundle.spec)
    excl_sys = _exclusion_system_tokens(bundle.spec)

    rows: list[RankedRow] = []
    for it in bundle.items:
        cid, canonical_id, merge_tier = membership[it.record_id]
        is_merged = it.record_id != canonical_id
        d_entries = bundle.dissents.get(it.record_id, [])
        d_ops = [op for de in d_entries for op in (de.opinions or ([de.reason] if de.reason else []))]
        (
            facets,
            tier,
            rel_code,
            rel_zh,
            codes,
            ev_type,
            title_trap,
            valid_ipc,
            invalid_ipc,
            claim_clauses,
            in_window,
            hr_status,
            rationale,
        ) = _compute_facets_and_tier(it, bundle.spec, q_full, q_kw, excl_sys, is_merged, canonical_id, merge_tier, d_ops)

        rows.append(
            RankedRow(
                rank=0,
                item=it,
                cluster_id=cid,
                is_merged=is_merged,
                canonical_id=canonical_id,
                merge_tier=merge_tier,
                tier=tier,
                relevance_level=rel_code,
                relevance_zh=rel_zh,
                decision_codes=codes,
                evidence_type=ev_type,
                facets=facets,
                title_trap_flag=title_trap,
                ipc_cpc_valid=valid_ipc,
                ipc_cpc_invalid=invalid_ipc,
                claim_clauses=claim_clauses,
                in_date_window=in_window,
                human_review_status=hr_status,
                dissent_opinions=d_ops,
                quote_text=it.raw_text_quote,
                rationale_zh=rationale,
                confidence="low" if tier == ScreeningTier.PENDING_HUMAN_REVIEW else ("high" if facets.composite >= 55 else "medium"),
            )
        )

    rows.sort(key=_tie_sort_key)
    for pos, r in enumerate(rows, 1):
        r.rank = pos

    counts = Counter(r.tier for r in rows)
    n_raw = len(rows)
    n_merged = counts[ScreeningTier.MERGED_DUPLICATE]
    n_canonical = n_raw - n_merged
    n_core = counts[ScreeningTier.RETAIN_CORE_EVIDENCE]
    n_secondary = counts[ScreeningTier.RETAIN_SECONDARY_CONTEXT]
    n_pending = counts[ScreeningTier.PENDING_HUMAN_REVIEW]
    n_excluded = counts[ScreeningTier.EXCLUDE_OUT_OF_SCOPE]
    conservation = {
        "n_raw": n_raw,
        "n_canonical": n_canonical,
        "n_merged": n_merged,
        "n_core": n_core,
        "n_secondary": n_secondary,
        "n_pending": n_pending,
        "n_excluded": n_excluded,
        "equation_1_ok": n_raw == (n_canonical + n_merged),
        "equation_2_ok": n_canonical == (n_core + n_secondary + n_pending + n_excluded),
    }

    tie_groups = _audit_tie_groups(rows)
    ref_audit = _audit_reference_coverage(rows, bundle.spec)

    patent_rows = [r for r in rows if r.item.publication_number or r.evidence_type == "patent_technical_disclosure"]
    patent_audit = {
        "patent_count": len(patent_rows),
        "valid_ipc_cpc": sorted({c for r in patent_rows for c in r.ipc_cpc_valid}),
        "invalid_ipc_cpc": sorted({c for r in patent_rows for c in r.ipc_cpc_invalid}),
        "families": [
            {"cluster_id": c.cluster_id, "canonical_id": c.canonical_id, "members": c.member_ids}
            for c in clusters
            if any(r.item.record_id in c.member_ids for r in patent_rows)
        ],
        "date_window": bundle.spec.timeframe_raw or f"{bundle.spec.year_min}-{bundle.spec.year_max}",
        "records": [
            {
                "record_id": r.item.record_id,
                "publication_number": r.item.publication_number,
                "assignee": r.item.assignee,
                "priority_date": r.item.priority_date,
                "year": r.item.year,
                "in_date_window": r.in_date_window,
                "claim_clauses": r.claim_clauses,
            }
            for r in patent_rows
        ],
    }

    canonical_only = [r for r in rows if not r.is_merged]
    top_k_rows = canonical_only[: max(bundle.spec.top_k, 1)]
    first_review_rank = next((r.rank for r in canonical_only if r.evidence_type == "review_or_survey"), None)
    last_core_rank = max((r.rank for r in canonical_only if r.tier == ScreeningTier.RETAIN_CORE_EVIDENCE), default=None)

    audit_doc = {
        "case_id": bundle.spec.case_id,
        "tie_break_ladder": list(TIE_BREAK_SPEC),
        "conservation": conservation,
        "decision_code_counts": dict(Counter(c for r in rows for c in r.decision_codes)),
        "clusters": [
            {
                "cluster_id": c.cluster_id,
                "canonical_id": c.canonical_id,
                "member_ids": c.member_ids,
                "merge_tiers": c.merge_tiers,
                "field_discrepancies": c.field_discrepancies,
            }
            for c in clusters
        ],
        "tie_groups": tie_groups,
        "top_k_audit": {
            "k": bundle.spec.top_k,
            "top_k_ids": [r.item.record_id for r in top_k_rows],
            "core_evidence_in_top_k": sum(1 for r in top_k_rows if r.tier == ScreeningTier.RETAIN_CORE_EVIDENCE),
            "review_ahead_of_core": bool(first_review_rank and last_core_rank and first_review_rank < last_core_rank),
        },
        "patent_and_datewindow_audit": patent_audit,
        "reference_coverage_audit": ref_audit,
        "ingest_warnings": bundle.ingest_warnings,
    }

    # Write non-colliding auxiliary artifacts (NEVER overwrite ranking.json or agent reports!)
    _write_ledger_csv(out_dir / "sieve_ledger.csv", rows)
    (out_dir / "sieve_audit_snapshot.json").write_text(
        json.dumps(audit_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (work_dir / "sieve_brief.md").write_text(
        _build_brief_markdown(bundle, rows, clusters, conservation, tie_groups, ref_audit, patent_audit),
        encoding="utf-8",
    )
    (work_dir / "corpus_abstracts.txt").write_text(
        _build_abstracts_dossier(bundle, rows), encoding="utf-8"
    )

    # Compact machine index for Stage-3 finalize guard
    index_doc = {
        "case_id": bundle.spec.case_id,
        "record_ids": [r.item.record_id for r in rows],
        "n_raw": n_raw,
        "n_merged": n_merged,
        "n_pending": n_pending,
        "n_excluded": n_excluded,
        "n_conflicts": sum(1 for r in rows if "REV-CONFLICT" in r.decision_codes),
        "known_dois": sorted({r.item.doi for r in rows if r.item.doi}),
        "known_patents": sorted({r.item.publication_number for r in rows if r.item.publication_number}),
        "pending_queue": [
            {
                "record_id": r.item.record_id,
                "codes": r.decision_codes,
                "human_review_status": "pending_unexecuted",
                "source": f"{r.item.source_file}#{r.item.locator}",
                "reason_zh": r.rationale_zh,
            }
            for r in rows
            if r.tier == ScreeningTier.PENDING_HUMAN_REVIEW
        ],
        "output_contract": bundle.spec.output_contract,
        "decision_code_catalog": DECISION_CODE_CATALOG,
    }
    (work_dir / "sieve_index.json").write_text(
        json.dumps(index_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    return {
        "stage": "prepare",
        "case_id": bundle.spec.case_id,
        "n_raw": n_raw,
        "n_canonical": n_canonical,
        "n_merged": n_merged,
        "n_core": n_core,
        "n_secondary": n_secondary,
        "n_pending": n_pending,
        "n_excluded": n_excluded,
        "patent_count": len(patent_rows),
        "contract_keys": list(bundle.spec.output_contract.keys()),
        "work_files": ["sieve_brief.md", "corpus_abstracts.txt", "sieve_index.json"],
        "out_aux_files": ["sieve_ledger.csv", "sieve_audit_snapshot.json"],
    }
