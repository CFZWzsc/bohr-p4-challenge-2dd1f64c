"""Typed domain models, taxonomy enumerations, and bilingual scientific indexer."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterator


class RelevanceGrade(str, Enum):
    DIRECT = "directly_relevant"
    INDIRECT = "indirectly_relevant"
    UNRELATED = "not_relevant"
    UNDETERMINED = "undetermined_needs_review"
    DUPLICATE_NA = "not_applicable_duplicate"

    @property
    def label_zh(self) -> str:
        match self:
            case RelevanceGrade.DIRECT:
                return "直接相关"
            case RelevanceGrade.INDIRECT:
                return "间接相关"
            case RelevanceGrade.UNRELATED:
                return "不相关"
            case RelevanceGrade.UNDETERMINED:
                return "待定_信息不足或分歧"
            case RelevanceGrade.DUPLICATE_NA:
                return "不适用_已归并镜像"


class ActionTier(str, Enum):
    CORE = "retain_core_evidence"
    SECONDARY = "retain_secondary_context"
    PENDING = "pending_human_review"
    EXCLUDED = "exclude_out_of_scope"
    MERGED = "merged_duplicate"

    @property
    def priority(self) -> int:
        match self:
            case ActionTier.CORE:
                return 4
            case ActionTier.SECONDARY:
                return 3
            case ActionTier.PENDING:
                return 2
            case ActionTier.EXCLUDED:
                return 1
            case ActionTier.MERGED:
                return 0

    @property
    def decision_verb(self) -> str:
        match self:
            case ActionTier.CORE:
                return "include"
            case ActionTier.SECONDARY:
                return "keep"
            case ActionTier.PENDING:
                return "pending"
            case ActionTier.EXCLUDED | ActionTier.MERGED:
                return "exclude"


class EvidenceKind(str, Enum):
    EMPIRICAL = "original_empirical"
    PATENT = "patent_technical_disclosure"
    METHOD = "method_or_benchmark"
    PREPRINT_UNVERIFIED = "preprint_unverified"
    INCOMPLETE = "metadata_incomplete"
    REVIEW = "review_or_survey"
    EDITORIAL = "editorial_or_commentary"

    @property
    def facet_weight(self) -> float:
        match self:
            case EvidenceKind.EMPIRICAL:
                return 20.0
            case EvidenceKind.PATENT:
                return 18.0
            case EvidenceKind.METHOD:
                return 14.0
            case EvidenceKind.PREPRINT_UNVERIFIED:
                return 10.0
            case EvidenceKind.INCOMPLETE:
                return 8.0
            case EvidenceKind.REVIEW:
                return 6.0
            case EvidenceKind.EDITORIAL:
                return 0.0

    @property
    def master_rank(self) -> int:
        match self:
            case EvidenceKind.EMPIRICAL:
                return 6
            case EvidenceKind.PATENT:
                return 5
            case EvidenceKind.METHOD:
                return 4
            case EvidenceKind.REVIEW:
                return 3
            case EvidenceKind.PREPRINT_UNVERIFIED:
                return 2
            case EvidenceKind.INCOMPLETE:
                return 1
            case EvidenceKind.EDITORIAL:
                return 0


class ReasonCode(str, Enum):
    EX_DUP = "EX-DUP"
    EX_TYPE = "EX-TYPE"
    EX_SYS = "EX-SYS"
    EX_METH = "EX-METH"
    EX_TIME = "EX-TIME"
    EX_SCOPE = "EX-SCOPE"
    REV_CONFLICT = "REV-CONFLICT"
    REV_META = "REV-META"
    REV_BORDERLINE = "REV-BORDERLINE"

    @property
    def summary_zh(self) -> str:
        match self:
            case ReasonCode.EX_DUP:
                return "重复导出、预印本镜像或DOCDB同族专利已归并至规范主记录"
            case ReasonCode.EX_TYPE:
                return "社论、新闻评论或勘误等非实质研究文献类型"
            case ReasonCode.EX_SYS:
                return "研究对象、材料体系、物种或人群与研究问题不匹配"
            case ReasonCode.EX_METH:
                return "实验或研究设计不符合纳排方法要求"
            case ReasonCode.EX_TIME:
                return "发表年份或有效优先权年份超出目标时间窗"
            case ReasonCode.EX_SCOPE:
                return "摘要实质内容或应用场景偏离核心研究问题"
            case ReasonCode.REV_CONFLICT:
                return "输入存在显式标注的审稿或筛选意见分歧，待人工复核"
            case ReasonCode.REV_META:
                return "缺失摘要、无PDF文本层或核心元数据不全，无法可靠定级"
            case ReasonCode.REV_BORDERLINE:
                return "处于纳排或阈值边界条件，建议人工复核确认"


class MergeMechanism(str, Enum):
    EXPLICIT = "D1_EXPLICIT_LINK"
    EXACT_ID = "D2_EXACT_IDENTIFIER"
    PATENT_FAMILY = "D3_PATENT_FAMILY"
    PREPRINT_MIRROR = "D4_PREPRINT_PUBLISHED_MIRROR"
    FUZZY_KEY = "D5_FUZZY_TITLE_AUTHOR_YEAR"


SECONDARY_REVIEW_SCORE_CEILING: float = 70.0
PREPRINT_STANDALONE_CEILING: float = 76.0
TIE_BREAK_SPEC: tuple[str, ...] = (
    "tier_priority DESC",
    "composite_score DESC",
    "evidence_type_weight DESC",
    "core_relevance_f1_f2 DESC",
    "year DESC",
    "record_id ASC",
)

DOI_PATTERN = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", re.IGNORECASE)
ARXIV_PATTERN = re.compile(r"(?:arxiv[:\s/]*)?(\d{4}\.\d{4,5})(?:v\d+)?", re.IGNORECASE)
PMID_PATTERN = re.compile(r"(?:pmid[:\s]*)?(\d{6,9})\b", re.IGNORECASE)
PATENT_PUB_PATTERN = re.compile(r"\b((?:CN|US|WO|EP|JP|KR|DE|GB|FR|AU|CA)\d{4,14}[A-Z]\d?)\b", re.IGNORECASE)
IPC_CPC_PATTERN = re.compile(r"^[A-HY]\d{2}[A-Z](?:\d+/\d+)?$")
IPC_CPC_EXTRACT_PATTERN = re.compile(r"\b([A-HY]\d{2}[A-Z]\s*\d+/\d+)\b")
YEAR_PATTERN = re.compile(r"\b(19[5-9]\d|20[0-3]\d)\b")
THRESHOLD_PATTERN = re.compile(r"(?:>|>=|≥|超过|高于|大于|above|exceed\w*|over)\s*(\d+(?:\.\d+)?)\s*(%|mS|V|h|hours|小时)", re.IGNORECASE)


def parse_bool_flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    low = str(value or "").strip().lower()
    if low in {"true", "1", "yes", "y", "on"}:
        return True
    if low in {"false", "0", "no", "n", "off", "", "none", "null"}:
        return False
    return False


def canonicalize_doi(raw: str) -> str:
    if not raw:
        return ""
    cleaned = raw.strip().rstrip(".,;)]}")
    if (hit := DOI_PATTERN.search(cleaned)) is not None:
        return hit.group(0).lower().rstrip(".,;)]}")
    return ""


def canonicalize_patent_pub(raw: str) -> str:
    if not raw:
        return ""
    compact = re.sub(r"[\s\-_/]+", "", raw.upper())
    if (hit := PATENT_PUB_PATTERN.search(compact)) is not None:
        return hit.group(1).upper()
    return ""


def canonicalize_ipc_code(code: str) -> tuple[str, bool]:
    compact = re.sub(r"\s+", "", code.strip().upper())
    return compact, bool(IPC_CPC_PATTERN.fullmatch(compact))


def extract_year(value: Any) -> int | None:
    if isinstance(value, int) and 1950 <= value <= 2035:
        return value
    text = str(value or "")
    if (hit := YEAR_PATTERN.search(text)) is not None:
        return int(hit.group(1))
    return None


def parse_year_window(text: str) -> tuple[int | None, int | None]:
    if not text:
        return None, None
    span = re.search(r"(19[5-9]\d|20[0-3]\d)\s*(?:-|–|—|~|to|至)\s*(19[5-9]\d|20[0-3]\d)", text)
    if span:
        lo, hi = int(span.group(1)), int(span.group(2))
        return (min(lo, hi), max(lo, hi))
    since = re.search(r"(?:since|from|after|自|起)\s*(19[5-9]\d|20[0-3]\d)", text, re.IGNORECASE)
    if since:
        return int(since.group(1)), None
    until = re.search(r"(?:until|before|through|截止|至)\s*(19[5-9]\d|20[0-3]\d)", text, re.IGNORECASE)
    if until:
        return None, int(until.group(1))
    return None, None


@dataclass(slots=True)
class PatentProfile:
    pub_number: str = ""
    family_id: str = ""
    priority_number: str = ""
    priority_date: str = ""
    ipc_cpc_raw: list[str] = field(default_factory=list)
    ipc_cpc_valid: list[str] = field(default_factory=list)
    ipc_cpc_invalid: list[str] = field(default_factory=list)
    assignee: str = ""
    claim_text: str = ""
    claim_elements: list[str] = field(default_factory=list)
    date_window_status: str = "not_applicable"

    @property
    def priority_year(self) -> int | None:
        return extract_year(self.priority_date)


@dataclass(slots=True)
class ConflictEntry:
    record_id: str
    opinions: list[str]
    conflict_reason: str = ""
    source_file: str = ""


@dataclass(slots=True)
class CandidateDoc:
    record_id: str
    title: str = ""
    authors: str = ""
    first_author_surname: str = ""
    year: int | None = None
    venue: str = ""
    doi: str = ""
    pmid: str = ""
    pmcid: str = ""
    arxiv_id: str = ""
    abstract: str = ""
    study_type_raw: str = ""
    is_preprint: bool = False
    is_synthetic_duplicate: bool = False
    explicit_duplicate_of: str = ""
    source_file: str = ""
    locator: str = ""
    source_db: str = ""
    raw_excerpt: str = ""
    patent: PatentProfile | None = None
    gold_label: str = ""
    metadata_gaps: list[str] = field(default_factory=list)

    @property
    def primary_identifier(self) -> str:
        if self.doi:
            return self.doi
        if self.patent and self.patent.pub_number:
            return self.patent.pub_number
        if self.arxiv_id:
            return f"arXiv:{self.arxiv_id}"
        if self.pmid:
            return f"PMID:{self.pmid}"
        return self.record_id

    @property
    def body_text(self) -> str:
        parts = [self.abstract]
        if self.patent and self.patent.claim_text:
            parts.append(self.patent.claim_text)
        return " ".join(p for p in parts if p).strip()

    @property
    def completeness_ratio(self) -> float:
        checks = (
            bool(self.title.strip()),
            len(self.body_text) >= 40,
            self.year is not None,
            bool(self.doi or (self.patent and self.patent.pub_number) or self.pmid or self.arxiv_id),
            bool(self.authors.strip() or (self.patent and self.patent.assignee)),
        )
        return round(sum(checks) / len(checks), 3)


@dataclass(slots=True)
class CaseSpec:
    case_id: str
    research_question: str = ""
    task_text: str = ""
    year_min: int | None = None
    year_max: int | None = None
    cutoff_k: int = 5
    keywords: list[str] = field(default_factory=list)
    inclusion_rules: list[str] = field(default_factory=list)
    exclusion_rules: list[str] = field(default_factory=list)
    output_contract: dict[str, Any] = field(default_factory=dict)
    contract_status_enum: list[str] = field(default_factory=list)
    queries: list[dict[str, Any]] = field(default_factory=list)
    source_files: list[str] = field(default_factory=list)
    threshold_hint: tuple[float, str] | None = None
    gold_relevant_ids: set[str] = field(default_factory=set)
    input_missing: bool = False
    input_empty: bool = False
    preferred_report_name: str = "screening-ranking-report.md"


@dataclass(slots=True)
class MergeEdge:
    mirror_id: str
    canonical_id: str
    mechanism: MergeMechanism
    similarity: float
    is_preprint: bool
    evidence_note: str
    field_diffs: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DedupCluster:
    cluster_id: str
    canonical_id: str
    canonical_identifier: str
    source_dbs: list[str] = field(default_factory=list)
    member_ids: list[str] = field(default_factory=list)
    mirrors: list[MergeEdge] = field(default_factory=list)


@dataclass(slots=True)
class FacetBreakdown:
    f1_question: float = 0.0
    f2_system: float = 0.0
    f3_rigor: float = 0.0
    f4_type: float = 0.0
    f5_time_meta: float = 0.0
    raw_score_sum: float = 0.0
    composite: float = 0.0
    ceiling_applied: bool = False
    ceiling_note: str = ""

    def as_dict(self) -> dict[str, float]:
        return {
            "F1": round(self.f1_question, 2),
            "F2": round(self.f2_system, 2),
            "F3": round(self.f3_rigor, 2),
            "F4": round(self.f4_type, 2),
            "F5": round(self.f5_time_meta, 2),
        }


@dataclass(slots=True)
class ScreeningDecision:
    record_id: str
    cluster_id: str
    relevance: RelevanceGrade
    tier: ActionTier
    evidence_kind: EvidenceKind
    facets: FacetBreakdown
    codes: list[ReasonCode] = field(default_factory=list)
    rank: int = 0
    independent_rank: int | None = None
    title_trap_flag: bool = False
    duplicate_of: str = ""
    merge_tier: str = ""
    human_review_needed: bool = False
    human_review_status: str = "not_required"
    abstract_evidence: str = ""
    reason_zh: str = ""
    in_top_k: bool = False
    conflict_opinions: list[str] = field(default_factory=list)


@dataclass(slots=True)
class AuditOutcome:
    ok: bool
    stop_recommended: bool
    blocking_issues: list[str] = field(default_factory=list)
    advisory_warnings: list[str] = field(default_factory=list)
    autofix_actions: list[str] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)


ENGLISH_STOPWORDS: frozenset[str] = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "into", "over", "under", "between", "using", "based",
    "study", "paper", "results", "data", "show", "shows", "shown", "which",
    "their", "than", "more", "most", "such", "also", "been", "being", "through",
    "about", "these", "those", "both", "each", "only", "very", "well", "can",
    "may", "will", "not", "but", "all", "its", "our", "via", "per",
})

BILINGUAL_BRIDGE_TABLE: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("钙钛矿", ("perovskite", "halide")),
    ("倒置", ("inverted", "p-i-n", "pin")),
    ("埋底界面", ("buried", "interface", "hole-transport")),
    ("自组装单分子层", ("self-assembled", "monolayer", "sam", "phosphonic")),
    ("钝化", ("passivation", "passivating", "defect", "trap")),
    ("光电转换效率", ("pce", "efficiency", "photovoltaic")),
    ("稳定性", ("stability", "aging", "t90", "t95", "tracking")),
    ("固态电解质", ("solid-state", "electrolyte", "nasicon", "garnet", "ceramic")),
    ("钠离子", ("sodium", "na-ion", "na+", "nasicon", "nzsp")),
    ("锂离子", ("lithium", "li-ion", "li+", "llzo")),
    ("晶界", ("grain", "boundary", "intergranular", "sintering")),
    ("离子电导率", ("ionic", "conductivity", "activation", "impedance")),
    ("电催化", ("electrocatalytic", "electrocatalysis", "electrochemical", "catalyst")),
    ("二氧化碳还原", ("co2rr", "co2", "reduction", "electroreduction")),
    ("法拉第效率", ("faradaic", "efficiency", "selectivity", "fe")),
    ("酶催化", ("enzyme", "enzymatic", "catalytic", "kcat", "biocatalysis")),
    ("永冻土", ("permafrost", "thaw", "active-layer", "arctic", "sub-arctic", "boreal")),
    ("泥炭地", ("peatland", "fen", "bog", "mire", "wetland")),
    ("产甲烷菌", ("methanogen", "methanogenic", "methanogenesis", "microbiome", "anaerobic")),
    ("碳通量", ("carbon", "flux", "ch4", "co2", "methane", "respiration")),
    ("临床试验", ("clinical", "trial", "randomized", "cohort", "patients")),
    ("耐药", ("resistance", "resistant", "refractory")),
    ("综述", ("review", "survey", "overview", "meta-analysis")),
    ("专利", ("patent", "claim", "priority", "ipc", "cpc")),
    ("有机光伏", ("opv", "organic", "pm6", "y6", "non-fullerene")),
    ("染料敏化", ("dssc", "dye-sensitized")),
    ("单原子催化剂", ("single-atom", "sac", "catalyst", "coordination")),
    ("水凝胶", ("hydrogel", "polymer", "crosslinked", "biocompatible")),
    ("膜分离", ("membrane", "separation", "permeance", "selectivity")),
    ("肿瘤免疫", ("tumor", "oncology", "immunotherapy", "checkpoint", "t-cell")),
    ("动物实验", ("mouse", "mice", "murine", "rat", "preclinical", "in-vivo")),
)

EN_TOKEN_RE = re.compile(r"[a-z][a-z0-9+-]{1,}")
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]{2,}")


class BilingualIndexer:
    """Deterministic bilingual tokenizer with scientific concept bridging."""

    @staticmethod
    def stem_en(token: str) -> str:
        word = token.lower().strip("-")
        if len(word) <= 4:
            return word
        for suffix in ("ings", "tion", "sion", "ment", "ness", "ing", "ied", "ies", "ed", "es"):
            if word.endswith(suffix) and len(word) - len(suffix) >= 3:
                return word[: -len(suffix)]
        return word[:-1] if word.endswith("s") and not word.endswith("ss") else word

    @classmethod
    def iter_tokens(cls, text: str, bridge: bool = True) -> Iterator[str]:
        if not text:
            return
        norm = unicodedata.normalize("NFKC", text).lower()
        for hit in EN_TOKEN_RE.finditer(norm):
            raw_w = hit.group(0)
            if raw_w not in ENGLISH_STOPWORDS:
                yield raw_w
                stemmed = cls.stem_en(raw_w)
                if stemmed != raw_w:
                    yield stemmed
        for run in CJK_RUN_RE.finditer(norm):
            seg = run.group(0)
            yield seg
            for span in (2, 3):
                for idx in range(0, max(0, len(seg) - span + 1)):
                    yield seg[idx : idx + span]
        if bridge:
            for zh_term, en_terms in BILINGUAL_BRIDGE_TABLE:
                if zh_term in norm:
                    yield from en_terms
                elif any(en_w in norm for en_w in en_terms):
                    yield zh_term

    @classmethod
    def token_set(cls, text: str, bridge: bool = True) -> frozenset[str]:
        return frozenset(cls.iter_tokens(text, bridge=bridge))

    @classmethod
    def normalized_title_tokens(cls, title: str) -> frozenset[str]:
        cleaned = re.sub(r"\([^)]*member[^)]*\)", " ", title, flags=re.IGNORECASE)
        return cls.token_set(cleaned, bridge=False)

    @staticmethod
    def dice_overlap(left: frozenset[str], right: frozenset[str]) -> float:
        if not left or not right:
            return 0.0
        shared = len(left & right)
        return (2.0 * shared) / (len(left) + len(right))

    @staticmethod
    def coverage_ratio(query_tokens: frozenset[str], doc_tokens: frozenset[str]) -> float:
        if not query_tokens or not doc_tokens:
            return 0.0
        q_en = frozenset(t for t in query_tokens if t.isascii())
        q_zh = frozenset(t for t in query_tokens if not t.isascii())
        d_en = frozenset(t for t in doc_tokens if t.isascii())
        d_zh = frozenset(t for t in doc_tokens if not t.isascii())

        scores: list[float] = []
        if q_en and d_en:
            denom_en = min(len(q_en), 16)
            scores.append(min(1.0, len(q_en & d_en) / max(denom_en, 1)))
        if q_zh and d_zh:
            denom_zh = min(len(q_zh), 16)
            scores.append(min(1.0, len(q_zh & d_zh) / max(denom_zh, 1)))
        if scores:
            return max(scores)
        return min(1.0, len(query_tokens & doc_tokens) / max(min(len(query_tokens), 16), 1))
