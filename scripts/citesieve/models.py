"""Core immutable data models, enumerations, and declarative scoring rubrics."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, NamedTuple


class ScreeningTier(IntEnum):
    MERGED_DUPLICATE = 0
    EXCLUDE_OUT_OF_SCOPE = 1
    PENDING_HUMAN_REVIEW = 2
    RETAIN_SECONDARY_CONTEXT = 3
    RETAIN_CORE_EVIDENCE = 4

    @property
    def slug(self) -> str:
        match self:
            case ScreeningTier.RETAIN_CORE_EVIDENCE:
                return "retain_core_evidence"
            case ScreeningTier.RETAIN_SECONDARY_CONTEXT:
                return "retain_secondary_context"
            case ScreeningTier.PENDING_HUMAN_REVIEW:
                return "pending_human_review"
            case ScreeningTier.EXCLUDE_OUT_OF_SCOPE:
                return "exclude_out_of_scope"
            case ScreeningTier.MERGED_DUPLICATE:
                return "merged_duplicate"

    @property
    def zh_label(self) -> str:
        match self:
            case ScreeningTier.RETAIN_CORE_EVIDENCE:
                return "保留-核心实证"
            case ScreeningTier.RETAIN_SECONDARY_CONTEXT:
                return "保留-方法/综述背景"
            case ScreeningTier.PENDING_HUMAN_REVIEW:
                return "待人工复核"
            case ScreeningTier.EXCLUDE_OUT_OF_SCOPE:
                return "排除"
            case ScreeningTier.MERGED_DUPLICATE:
                return "重复/同族/预印本归并"


EVIDENCE_WEIGHT_TABLE: dict[str, int] = {
    "original_empirical": 20,
    "patent_technical_disclosure": 18,
    "method_or_benchmark": 14,
    "metadata_incomplete": 8,
    "review_or_survey": 6,
    "editorial_or_commentary": 0,
}

CANONICAL_RANK_WEIGHT: dict[str, int] = {
    "original_empirical": 60,
    "patent_technical_disclosure": 52,
    "method_or_benchmark": 44,
    "review_or_survey": 34,
    "metadata_incomplete": 24,
    "editorial_or_commentary": 18,
    "preprint": 10,
    "synthetic_duplicate": 2,
}

DECISION_CODE_CATALOG: dict[str, str] = {
    "EX-DUP": "重复导出、预印本镜像或 DOCDB 同族专利已归并至规范主记录",
    "EX-TYPE": "社论、新闻评论、勘误或纯观点类非实质文献",
    "EX-SYS": "研究对象、材料/生物体系、人群或底物与目标问题错配",
    "EX-METH": "研究方法或实验设计不符合纳入标准",
    "EX-TIME": "发表年份或有效优先权年份超出目标时间窗",
    "EX-SCOPE": "仅标题词面偶发匹配，摘要实质内容偏离研究问题",
    "REV-CONFLICT": "输入含显式标注的审稿/筛选意见分歧，交人工复核",
    "REV-META": "摘要缺失、PDF 无文本层或核心元数据不全，无法可靠定论",
    "REV-BORDERLINE": "处于纳排边界或摘要未披露关键约束参数，建议人工确认",
}

PREPRINT_VENUES: frozenset[str] = frozenset(
    {
        "arxiv",
        "biorxiv",
        "medrxiv",
        "chemrxiv",
        "ssrn",
        "research square",
        "researchsquare",
        "preprints",
        "engrxiv",
        "eartharxiv",
        "preprint",
    }
)

TIE_BREAK_SPEC: tuple[str, ...] = (
    "tier_priority DESC",
    "composite_score DESC",
    "evidence_type_weight DESC",
    "core_relevance_f1_f2 DESC",
    "year DESC",
    "record_id ASC",
)


class FacetVector(NamedTuple):
    f1_question: float
    f2_system: float
    f3_rigor: float
    f4_evidence_type: float
    f5_time_meta: float

    @property
    def composite(self) -> float:
        return round(
            self.f1_question
            + self.f2_system
            + self.f3_rigor
            + self.f4_evidence_type
            + self.f5_time_meta,
            2,
        )

    @property
    def core_pair(self) -> float:
        return round(self.f1_question + self.f2_system, 2)

    def as_dict(self) -> dict[str, float]:
        return {
            "F1": round(self.f1_question, 2),
            "F2": round(self.f2_system, 2),
            "F3": round(self.f3_rigor, 2),
            "F4": round(self.f4_evidence_type, 2),
            "F5": round(self.f5_time_meta, 2),
        }


@dataclass(slots=True)
class ScreeningSpec:
    case_id: str = ""
    research_question: str = ""
    timeframe_raw: str = ""
    year_min: int | None = None
    year_max: int | None = None
    top_k: int = 5
    keywords: list[str] = field(default_factory=list)
    inclusion_criteria: list[str] = field(default_factory=list)
    exclusion_criteria: list[str] = field(default_factory=list)
    reference_set: list[str] = field(default_factory=list)
    reference_set_source: str = "not_provided_in_snapshot"
    output_contract: dict[str, Any] = field(default_factory=dict)
    raw_case: dict[str, Any] = field(default_factory=dict)
    task_text: str = ""


@dataclass(slots=True)
class DocumentItem:
    record_id: str
    title: str
    abstract: str
    authors: str
    year: int | None
    doi: str
    pmid: str
    arxiv_id: str
    publication_number: str
    family_id: str
    priority_number: str
    priority_date: str
    ipc_cpc: list[str]
    assignee: str
    independent_claim: str
    study_type: str
    venue: str
    source_file: str
    locator: str
    explicit_link: str = ""
    is_synthetic_duplicate: bool = False
    is_preprint: bool = False
    raw_text_quote: str = ""
    extra_notes: list[str] = field(default_factory=list)

    @property
    def primary_identifier(self) -> str:
        for val in (self.doi, self.publication_number, self.arxiv_id, self.pmid):
            if val:
                return val
        return self.record_id


@dataclass(slots=True)
class DissentEntry:
    record_id: str
    opinions: list[str]
    reason: str
    source_file: str


@dataclass(slots=True)
class SnapshotBundle:
    input_root_exists: bool
    spec: ScreeningSpec
    items: list[DocumentItem]
    dissents: dict[str, list[DissentEntry]]
    raw_file_texts: dict[str, str]
    source_files: list[str]
    ingest_warnings: list[str]


@dataclass(slots=True)
class ClusterGroup:
    cluster_id: str
    canonical_id: str
    member_ids: list[str]
    merge_tiers: dict[str, str]
    field_discrepancies: list[str]


@dataclass(slots=True)
class RankedRow:
    rank: int
    item: DocumentItem
    cluster_id: str
    is_merged: bool
    canonical_id: str
    merge_tier: str
    tier: ScreeningTier
    relevance_level: str
    relevance_zh: str
    decision_codes: list[str]
    evidence_type: str
    facets: FacetVector
    title_trap_flag: bool
    ipc_cpc_valid: list[str]
    ipc_cpc_invalid: list[str]
    claim_clauses: list[str]
    in_date_window: bool | None
    human_review_status: str
    dissent_opinions: list[str]
    quote_text: str
    rationale_zh: str
    confidence: str


@dataclass(slots=True)
class AuditSummary:
    ok: bool
    stop_recommended: bool
    status: str
    result_bytes: int
    blocking_issues: list[str]
    warnings: list[str]
    autofix_actions: list[str]
    quote_stats: dict[str, int]
    honesty_hits: list[str]
    fabricated_ids: list[str]
    missing_contract_keys: list[str]
    missing_path_files: list[str]
    preserved_empty_arrays: list[str]

    def to_payload(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "stop_recommended": self.stop_recommended,
            "status": self.status,
            "result_bytes": self.result_bytes,
            "blocking_issues": self.blocking_issues,
            "warnings": self.warnings,
            "autofix_actions": self.autofix_actions,
            "quote_stats": self.quote_stats,
            "honesty_hits": self.honesty_hits,
            "fabricated_ids": self.fabricated_ids,
            "missing_contract_keys": self.missing_contract_keys,
            "missing_path_files": self.missing_path_files,
            "preserved_empty_arrays": self.preserved_empty_arrays,
        }
