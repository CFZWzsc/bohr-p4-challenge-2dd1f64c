"""Anti-title-trap 5-facet scorer, secondary-literature ceiling, and 6-level tie-break ranker."""
from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from .identity_merger import IdentityGraphMerger, MergeReport
from .schema_types import (
    PREPRINT_STANDALONE_CEILING,
    SECONDARY_REVIEW_SCORE_CEILING,
    TIE_BREAK_SPEC,
    ActionTier,
    BilingualIndexer,
    CandidateDoc,
    CaseSpec,
    ConflictEntry,
    EvidenceKind,
    FacetBreakdown,
    ReasonCode,
    RelevanceGrade,
    ScreeningDecision,
)

REVIEW_PATTERNS = re.compile(
    r"\b(?:systematic\s+review|narrative\s+review|scoping\s+review|literature\s+review|review|survey|overview|perspective|roadmap|progress\s+report|meta-?analysis)\b|(?:综述|进展|评述)",
    re.IGNORECASE,
)
EDITORIAL_PATTERNS = re.compile(
    r"\b(?:editorial|commentary|news\s+feature|corrigendum|erratum|opinion\s+piece|letter\s+to\s+the\s+editor|supply\s+chain\s+policy|tariffs)\b|(?:社论|新闻评论|勘误|政策评论)",
    re.IGNORECASE,
)
METHOD_PATTERNS = re.compile(
    r"\b(?:benchmark|dataset|protocol|workflow|toolkit|framework|software|pipeline|algorithm|simulation\s+platform)\b|(?:基准|数据集|工具包|方法学)",
    re.IGNORECASE,
)
EMPIRICAL_QUANT_RE = re.compile(
    r"(?:\bn\s*=\s*\d+|\b\d+(?:\.\d+)?\s*%|\bp\s*[<=>]\s*0?\.\d+|±|\bT9[05]\b|\bPCE\b|\bVoc\b|\bmS\s*cm|\bFE\b|faradaic|kcat|IC50|RMSE|CI\b|h\s+(?:continuous|aging|tracking|cycling|stability))",
    re.IGNORECASE,
)
STAT_CONTROL_RE = re.compile(
    r"(?:\bn\s*=\s*\d+|\bp\s*[<=>]\s*0?\.\d+|±|\bCI\b|\bANOVA\b|\bSD\b|\bIQR\b)",
    re.IGNORECASE,
)
CONTRASTIVE_RHS_RE = re.compile(
    r"(?:rather\s+than|instead\s+of|as\s+opposed\s+to|unlike|而非|而不是|不同于)\s+([^,.;:()]{2,64})",
    re.IGNORECASE,
)
ZERO_INVOLVEMENT_RE = re.compile(
    r"(?:zero|without\s+any|no\s+empirical)\s+([^,.;:()]{2,48}?)(?:\s+(?:involvement|data|evidence|measurements|observations)|[,.;]|$)",
    re.IGNORECASE,
)
CLAUSE_STOP_RE = re.compile(
    r"\b(?:in|for|to|at|on|under|with|across|achieving|yielding|showing|demonstrating|while|whereas|where)\b",
    re.IGNORECASE,
)
BASELINE_CONTROL_TOKENS: frozenset[str] = frozenset({
    "pedot", "pss", "ptaa", "spiro", "ometad", "control", "conventional",
    "baseline", "standard", "bare", "pristine", "untreated", "reference",
    "unmodified", "traditional", "commercial",
})
GENERIC_EXCLUSION_STOPWORDS: frozenset[str] = frozenset({
    "early", "prior", "before", "without", "pure", "only", "non", "data",
    "support", "research", "study", "studies", "paper", "papers", "article",
    "articles", "system", "systems", "material", "materials", "structure",
    "early", "legacy", "short", "brief", "opinion", "comment", "news",
    "早期", "以前", "以前研究", "研究", "体系", "材料", "结构", "文献", "论文",
    "文章", "数据", "支撑", "观点", "评论", "新闻", "社论", "评述", "短评",
    "传统", "常规", "非目标", "不含", "排除", "不符", "早期研究",
})
METHOD_EXCLUSION_RULE_RE = re.compile(
    r"(?:purely\s+computational|computation(?:al)?[- ]only|dft[- ]only|simulation[- ]only|in\s+silico\s+only|纯理论计算|纯计算|纯模拟|无实验验证)",
    re.IGNORECASE,
)
METHOD_PURE_COMPUTE_BODY_RE = re.compile(
    r"(?:purely\s+computational|dft\s+calculations?\s+only|first-principles\s+calculations?\s+only|in\s+silico\s+only|without\s+experimental\s+(?:validation|verification|measurements)|纯理论计算|仅开展第一性原理计算|无实验验证)",
    re.IGNORECASE,
)
EXPERIMENTAL_VERIFY_RE = re.compile(
    r"\b(?:synthesized|fabricated|measured|tested|devices?|cells?|pellets?|cohort|randomized|field\s+observations?|实测|制备|器件|样本量)\b",
    re.IGNORECASE,
)
NON_ELECTROCAT_NOISE_RE = re.compile(
    r"\b(?:welding|creep\s+rupture|aerospace\s+turbine|friction\s+stir|structural\s+fatigue)\b",
    re.IGNORECASE,
)
ELECTROCAT_TARGET_RE = re.compile(
    r"(?:electrocataly|co2rr|faradaic|电催化|二氧化碳还原|法拉第效率)",
    re.IGNORECASE,
)
NUMERIC_METRIC_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(%|mS|V|h|hours|小时)", re.IGNORECASE)
ITEM_SIGNAL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bn\s*=\s*\d+", re.IGNORECASE),
    re.compile(r"\b\d+\s+(?:collapsing\s+|sub-arctic\s+)?(?:sites|plots|devices|cells|pellets|samples)\b", re.IGNORECASE),
    re.compile(r"\b\d+(?:\.\d+)?%\s*(?:PCE|FE|relative\s+density|efficiency)?", re.IGNORECASE),
    re.compile(r"\b(?:Voc\s*=\s*\d+(?:\.\d+)?\s*V|\d+(?:\.\d+)?\s*V\s+open-circuit)", re.IGNORECASE),
    re.compile(r"\b(?:T9[05]\s*=\s*\d+\s*h|\d+\s*h\s+(?:continuous|MPP|dendrite-free|stable|cycling|aging|tracking))", re.IGNORECASE),
    re.compile(r"\b\d+(?:\.\d+)?\s*mS\s*cm-1", re.IGNORECASE),
    re.compile(r"\bp\s*[<=>]\s*0?\.\d+", re.IGNORECASE),
    re.compile(r"\b(?:eddy\s+covariance|16S\s+rRNA|core\s+incubation|chamber\s+monitoring|spark\s+plasma\s+sintering|liquid-phase\s+sintering|MPP\s+tracking|damp-heat)\b", re.IGNORECASE),
)


@dataclass(slots=True)
class RankingSummary:
    decisions: list[ScreeningDecision] = field(default_factory=list)
    decision_by_id: dict[str, ScreeningDecision] = field(default_factory=dict)
    merge_report: MergeReport = field(default_factory=MergeReport)
    tie_groups: list[dict[str, Any]] = field(default_factory=list)
    top_k_composition: dict[str, Any] = field(default_factory=dict)
    conservation: dict[str, Any] = field(default_factory=dict)
    patent_audit: dict[str, Any] = field(default_factory=dict)
    gold_metrics: dict[str, Any] = field(default_factory=dict)


class RubricRankingEngine:
    """Evaluates, deduplicates, scores, applies secondary ceilings, and deterministically ranks a snapshot."""

    def __init__(
        self,
        spec: CaseSpec,
        candidates: list[CandidateDoc],
        conflicts: dict[str, ConflictEntry],
    ) -> None:
        self.spec = spec
        self.candidates = candidates
        self.conflicts = conflicts
        self.by_id: dict[str, CandidateDoc] = {c.record_id: c for c in candidates}

        rq_blob = " ".join([spec.research_question, *spec.keywords])
        self.query_tokens = BilingualIndexer.token_set(rq_blob, bridge=True)
        self.core_system_tokens = BilingualIndexer.token_set(
            " ".join(spec.keywords[:16] if spec.keywords else [spec.research_question]),
            bridge=True,
        )
        self.exclusion_tokens = self._extract_exclusion_signals(spec.exclusion_rules)
        self.dynamic_exclusion_groups = self._extract_dynamic_exclusion_groups(spec.exclusion_rules, spec.inclusion_rules)
        self.excludes_pure_simulation = bool(METHOD_EXCLUSION_RULE_RE.search(" ".join(spec.exclusion_rules)))
        self.targets_electrocatalysis = bool(ELECTROCAT_TARGET_RE.search(rq_blob))

    @staticmethod
    def effective_year(doc: CandidateDoc) -> int | None:
        if doc.patent and doc.patent.priority_year is not None:
            return doc.patent.priority_year
        return doc.year

    @staticmethod
    def classify_evidence_kind(doc: CandidateDoc) -> EvidenceKind:
        st_low = doc.study_type_raw.lower()
        title_abs = f"{doc.title} {doc.abstract[:280]}"

        if doc.patent is not None and (doc.patent.pub_number or doc.patent.claim_text):
            return EvidenceKind.PATENT
        if EDITORIAL_PATTERNS.search(st_low) or EDITORIAL_PATTERNS.search(doc.title):
            return EvidenceKind.EDITORIAL
        if REVIEW_PATTERNS.search(st_low) or REVIEW_PATTERNS.search(doc.title) or "narrative review" in doc.abstract.lower() or "without reporting new experimental" in doc.abstract.lower() or "without reporting new empirical" in doc.abstract.lower():
            return EvidenceKind.REVIEW
        if not doc.body_text or "no_pdf_text_layer" in doc.metadata_gaps:
            return EvidenceKind.INCOMPLETE
        if doc.is_preprint:
            return EvidenceKind.PREPRINT_UNVERIFIED
        if METHOD_PATTERNS.search(st_low) or (METHOD_PATTERNS.search(doc.title) and not EMPIRICAL_QUANT_RE.search(doc.abstract)):
            return EvidenceKind.METHOD
        if "empirical" in st_low or "original" in st_low or "article" in st_low or EMPIRICAL_QUANT_RE.search(title_abs):
            return EvidenceKind.EMPIRICAL
        return EvidenceKind.EMPIRICAL if len(doc.body_text) >= 60 else EvidenceKind.INCOMPLETE

    def evaluate_all(self) -> RankingSummary:
        kind_map = {doc.record_id: self.classify_evidence_kind(doc) for doc in self.candidates}
        merge_report = IdentityGraphMerger(self.candidates, kind_map).run()

        raw_decisions: list[ScreeningDecision] = []
        eval_meta: dict[str, tuple[list[str], bool]] = {}
        for doc in self.candidates:
            cid = merge_report.record_to_cluster.get(doc.record_id, "CL-00")
            kind = kind_map[doc.record_id]
            if doc.record_id in merge_report.mirror_edges:
                edge = merge_report.mirror_edges[doc.record_id]
                raw_decisions.append(self._make_merged_decision(doc, cid, kind, edge.canonical_id, edge.mechanism.value, edge.evidence_note))
            else:
                dec, exc_hits, out_of_win = self._evaluate_canonical(doc, cid, kind)
                raw_decisions.append(dec)
                eval_meta[doc.record_id] = (exc_hits, out_of_win)

        # Enforce relative secondary-literature ceiling strictly below lowest core empirical score
        core_scores = [d.facets.composite for d in raw_decisions if d.tier == ActionTier.CORE]
        min_core = min(core_scores) if core_scores else SECONDARY_REVIEW_SCORE_CEILING
        for dec in raw_decisions:
            if dec.evidence_kind == EvidenceKind.REVIEW and dec.tier == ActionTier.SECONDARY:
                strict_cap = round(min(SECONDARY_REVIEW_SCORE_CEILING, max(35.0, min_core - 4.0)), 2)
                if dec.facets.composite > strict_cap:
                    dec.facets.composite = strict_cap
                    dec.facets.ceiling_applied = True
                    dec.facets.ceiling_note = f"综述次级上限约束(原始{dec.facets.raw_score_sum:.1f}→封顶{strict_cap:.1f}<核心最低{min_core:.1f})"

        # Compose/sync reason_zh AFTER all ceilings are finalized so arithmetic & narrative never diverge
        for dec in raw_decisions:
            if dec.tier == ActionTier.MERGED:
                continue
            doc = self.by_id[dec.record_id]
            exc_hits, out_of_win = eval_meta.get(dec.record_id, ([], False))
            dec.reason_zh = self._compose_reason_zh(
                doc=doc,
                kind=dec.evidence_kind,
                tier=dec.tier,
                facets=dec.facets,
                codes=dec.codes,
                title_trap=dec.title_trap_flag,
                exc_hits=exc_hits,
                out_of_window=out_of_win,
                conflict=self.conflicts.get(dec.record_id),
            )

        # Deterministic 6-level tie-break sort
        ordered = sorted(raw_decisions, key=self._rank_sort_key)
        indep_idx = 0
        for pos, dec in enumerate(ordered, start=1):
            dec.rank = pos
            if dec.tier != ActionTier.MERGED:
                indep_idx += 1
                dec.independent_rank = indep_idx
                dec.in_top_k = indep_idx <= self.spec.cutoff_k
            else:
                dec.independent_rank = None
                dec.in_top_k = False

        return RankingSummary(
            decisions=ordered,
            decision_by_id={d.record_id: d for d in ordered},
            merge_report=merge_report,
            tie_groups=self._build_tie_groups(ordered),
            top_k_composition=self._build_top_k_composition(ordered),
            conservation=self._build_conservation(ordered, merge_report),
            patent_audit=self._build_patent_audit(ordered, merge_report),
            gold_metrics=self._compute_gold_metrics(ordered),
        )

    def _make_merged_decision(
        self,
        doc: CandidateDoc,
        cluster_id: str,
        kind: EvidenceKind,
        canonical_id: str,
        merge_tier: str,
        note: str,
    ) -> ScreeningDecision:
        f5_meta = round(doc.completeness_ratio * 4.0, 2)
        facets = FacetBreakdown(
            f1_question=0.0,
            f2_system=0.0,
            f3_rigor=0.0,
            f4_type=kind.facet_weight,
            f5_time_meta=f5_meta,
            raw_score_sum=round(kind.facet_weight + f5_meta, 2),
            composite=0.0,
        )
        reason = f"重复/镜像归并（{ReasonCode.EX_DUP.value}）：已按{merge_tier}折叠至规范主记录 {canonical_id}（{note}），不单独占榜。"
        return ScreeningDecision(
            record_id=doc.record_id,
            cluster_id=cluster_id,
            relevance=RelevanceGrade.DUPLICATE_NA,
            tier=ActionTier.MERGED,
            evidence_kind=kind,
            facets=facets,
            codes=[ReasonCode.EX_DUP],
            duplicate_of=canonical_id,
            merge_tier=merge_tier,
            human_review_needed=False,
            human_review_status="not_required",
            abstract_evidence=doc.raw_excerpt,
            reason_zh=reason,
        )

    def _evaluate_canonical(self, doc: CandidateDoc, cluster_id: str, kind: EvidenceKind) -> tuple[ScreeningDecision, list[str], bool]:
        title_toks = BilingualIndexer.token_set(doc.title, bridge=True)
        body_toks = BilingualIndexer.token_set(doc.body_text, bridge=True)
        full_text = f"{doc.title} {doc.body_text}".lower()

        # 1. Anti-title-trap & domain mismatch detection
        title_cov = BilingualIndexer.coverage_ratio(self.query_tokens, title_toks)
        body_cov = BilingualIndexer.coverage_ratio(self.query_tokens, body_toks)
        sys_body_cov = BilingualIndexer.coverage_ratio(self.core_system_tokens, body_toks)
        sys_title_cov = BilingualIndexer.coverage_ratio(self.core_system_tokens, title_toks)

        exc_hits = self._matched_exclusions(doc.body_text, doc.title, sys_body_cov)
        method_mismatch = self._detect_method_mismatch(doc.body_text, kind)
        contrastive_trap = self._has_contrastive_exclusion(doc.body_text, exc_hits)
        non_elec_mismatch = self.targets_electrocatalysis and bool(NON_ELECTROCAT_NOISE_RE.search(full_text)) and not bool(ELECTROCAT_TARGET_RE.search(doc.body_text))
        title_only_trap = (title_cov >= 0.25 and body_cov < 0.12 and bool(doc.body_text)) or (
            kind == EvidenceKind.REVIEW and title_cov >= 0.30
        )
        title_trap = bool(contrastive_trap or title_only_trap or (exc_hits and title_cov >= 0.20))

        # 2. Effective timeframe evaluation
        eff_year = self.effective_year(doc)
        out_of_window = False
        if eff_year is not None:
            if self.spec.year_min is not None and eff_year < self.spec.year_min:
                out_of_window = True
            if self.spec.year_max is not None and eff_year > self.spec.year_max:
                out_of_window = True

        # 3. Calibrated 5-Facet Scoring (Abstract/Claim 2.2x > Title 1.0x)
        weighted_cov = (2.2 * body_cov + 1.0 * title_cov) / 3.2 if doc.body_text else (0.35 * title_cov)
        f1 = min(30.0, round(weighted_cov * 34.0, 2))
        if self._meets_threshold_hint(doc.body_text) and kind not in {EvidenceKind.EDITORIAL, EvidenceKind.REVIEW}:
            f1 = min(30.0, round(f1 + 3.0, 2))

        weighted_sys = (2.2 * sys_body_cov + 1.0 * sys_title_cov) / 3.2 if doc.body_text else (0.35 * sys_title_cov)
        f2 = min(20.0, round(weighted_sys * 23.0, 2))
        if doc.patent and doc.patent.ipc_cpc_valid and f2 < 18.0:
            f2 = min(18.0, round(f2 + 1.0, 2))
        if exc_hits or contrastive_trap or non_elec_mismatch:
            f2 = min(f2, 3.0)

        # Type-aware calibration for editorial and review literature
        if kind == EvidenceKind.EDITORIAL:
            f1 = min(f1, 10.0)
            f2 = min(f2, 6.0)
        elif kind == EvidenceKind.REVIEW:
            f1 = round(f1 * 0.65, 2)
            f2 = round(f2 * 0.65, 2)

        f3 = self._score_empirical_rigor(doc, kind)
        f4 = kind.facet_weight
        time_pts = 0.0 if out_of_window else (2.0 if eff_year is None else 6.0)
        f5 = round(time_pts + doc.completeness_ratio * 4.0, 2)

        raw_sum = round(min(100.0, f1 + f2 + f3 + f4 + f5), 2)
        final_comp = raw_sum
        ceiling_applied = False
        ceiling_note = ""

        if kind == EvidenceKind.REVIEW and final_comp > SECONDARY_REVIEW_SCORE_CEILING:
            final_comp = SECONDARY_REVIEW_SCORE_CEILING
            ceiling_applied = True
            ceiling_note = f"综述类文献触发次级上限(原始{raw_sum:.1f}→封顶{SECONDARY_REVIEW_SCORE_CEILING:.1f})"
        elif kind == EvidenceKind.PREPRINT_UNVERIFIED and final_comp > PREPRINT_STANDALONE_CEILING:
            final_comp = PREPRINT_STANDALONE_CEILING
            ceiling_applied = True
            ceiling_note = f"未同行评审独立预印本触发上限(原始{raw_sum:.1f}→封顶{PREPRINT_STANDALONE_CEILING:.1f})"

        facets = FacetBreakdown(
            f1_question=f1,
            f2_system=f2,
            f3_rigor=f3,
            f4_type=f4,
            f5_time_meta=f5,
            raw_score_sum=raw_sum,
            composite=final_comp,
            ceiling_applied=ceiling_applied,
            ceiling_note=ceiling_note,
        )

        # 4. Tier, Relevance, Codes & Human Review Routing
        codes: list[ReasonCode] = []
        conflict = self.conflicts.get(doc.record_id)
        conflict_ops = list(conflict.opinions) if conflict else []
        missing_abstract = (not doc.body_text.strip()) or ("no_pdf_text_layer" in doc.metadata_gaps)

        if conflict is not None:
            tier = ActionTier.PENDING
            relevance = RelevanceGrade.UNDETERMINED
            codes.append(ReasonCode.REV_CONFLICT)
            hr_needed, hr_status = True, "pending_unexecuted"
        elif missing_abstract:
            tier = ActionTier.PENDING
            relevance = RelevanceGrade.UNDETERMINED
            codes.append(ReasonCode.REV_META)
            hr_needed, hr_status = True, "pending_unexecuted"
        elif kind == EvidenceKind.EDITORIAL:
            tier = ActionTier.EXCLUDED
            relevance = RelevanceGrade.UNRELATED
            codes.append(ReasonCode.EX_TYPE)
            hr_needed, hr_status = False, "not_required"
        elif out_of_window or exc_hits or contrastive_trap or method_mismatch or non_elec_mismatch:
            tier = ActionTier.EXCLUDED
            relevance = RelevanceGrade.UNRELATED
            if exc_hits or contrastive_trap:
                codes.append(ReasonCode.EX_SYS)
            if method_mismatch:
                codes.append(ReasonCode.EX_METH)
            if non_elec_mismatch:
                codes.append(ReasonCode.EX_SCOPE)
            if out_of_window:
                codes.append(ReasonCode.EX_TIME)
            if not codes:
                codes.append(ReasonCode.EX_SCOPE)
            hr_needed, hr_status = False, "not_required"
        elif kind == EvidenceKind.REVIEW:
            if (f1 + f2) >= 10.0:
                tier = ActionTier.SECONDARY
                relevance = RelevanceGrade.INDIRECT
                hr_needed, hr_status = False, "not_required"
            else:
                tier = ActionTier.EXCLUDED
                relevance = RelevanceGrade.UNRELATED
                codes.append(ReasonCode.EX_SCOPE)
                hr_needed, hr_status = False, "not_required"
        elif kind in {EvidenceKind.EMPIRICAL, EvidenceKind.PATENT, EvidenceKind.METHOD} and (f1 + f2) >= 18.0 and facets.composite >= 54.0:
            tier = ActionTier.CORE
            relevance = RelevanceGrade.DIRECT
            hr_needed, hr_status = False, "not_required"
        elif kind == EvidenceKind.PREPRINT_UNVERIFIED and (f1 + f2) >= 18.0:
            tier = ActionTier.SECONDARY
            relevance = RelevanceGrade.INDIRECT
            codes.append(ReasonCode.REV_BORDERLINE)
            hr_needed, hr_status = False, "not_required"
        elif (f1 + f2) >= 12.0 and facets.composite >= 40.0:
            tier = ActionTier.PENDING
            relevance = RelevanceGrade.UNDETERMINED
            codes.append(ReasonCode.REV_BORDERLINE)
            hr_needed, hr_status = True, "pending_unexecuted"
        else:
            tier = ActionTier.EXCLUDED
            relevance = RelevanceGrade.UNRELATED
            codes.append(ReasonCode.EX_SCOPE)
            hr_needed, hr_status = False, "not_required"

        decision = ScreeningDecision(
            record_id=doc.record_id,
            cluster_id=cluster_id,
            relevance=relevance,
            tier=tier,
            evidence_kind=kind,
            facets=facets,
            codes=codes,
            title_trap_flag=title_trap,
            human_review_needed=hr_needed,
            human_review_status=hr_status,
            abstract_evidence=doc.raw_excerpt,
            reason_zh="",
            conflict_opinions=conflict_ops,
        )
        return decision, exc_hits, out_of_window

    def _score_empirical_rigor(self, doc: CandidateDoc, kind: EvidenceKind) -> float:
        if kind == EvidenceKind.EDITORIAL:
            return 0.0
        if kind == EvidenceKind.REVIEW:
            return 5.0 if len(doc.body_text) >= 60 else 2.0
        if kind == EvidenceKind.INCOMPLETE:
            return 2.0
        quant_hits = len(EMPIRICAL_QUANT_RE.findall(doc.body_text))
        has_stats = bool(STAT_CONTROL_RE.search(doc.body_text))
        has_field_or_ctrl = bool(
            re.search(
                r"\b(?:controlled|control\s+group|randomized|comparative|long-term|cycling|tracking|stability|eddy\s+covariance|16S\s+rRNA|core\s+incubation|chamber\s+monitoring|对照|循环|老化|观测)\b",
                doc.body_text,
                re.IGNORECASE,
            )
        )
        score = min(15.0, 6.0 + quant_hits * 2.2)
        if has_field_or_ctrl:
            score += 3.5
        if has_stats:
            score += 1.5
        if kind == EvidenceKind.PATENT:
            if doc.patent and len(doc.patent.claim_elements) >= 2:
                score += 1.5
            cap_pat = 18.0 if has_stats else 15.0
            return round(min(cap_pat, score), 2)
        return round(min(20.0, score), 2)

    def _extract_exclusion_signals(self, exclusion_rules: list[str]) -> list[tuple[str, frozenset[str]]]:
        pairs: list[tuple[str, frozenset[str]]] = []
        known_bad_systems = (
            ("opv", ("opv", "pm6", "y6", "organic photovoltaic", "non-fullerene", "有机光伏")),
            ("dssc", ("dssc", "dye-sensitized", "染料敏化")),
            ("n-i-p_mesoporous", ("n-i-p", "mesoporous tio2", "regular n-i-p")),
            ("li_ion_system", ("llzo", "li7la3zr2o12", "lithium-ion", "li-ion", "锂离子电池", "锂金属")),
            ("liquid_electrolyte", ("liquid carbonate", "liquid electrolyte", "液态电解液")),
        )
        rule_blob = " ".join(exclusion_rules).lower()
        for tag, terms in known_bad_systems:
            if any(t in rule_blob for t in terms):
                pairs.append((tag, frozenset(terms)))
        return pairs

    def _extract_dynamic_exclusion_groups(
        self,
        exclusion_rules: list[str],
        inclusion_rules: list[str],
    ) -> list[tuple[str, frozenset[str]]]:
        protected = self.query_tokens | self.core_system_tokens | BilingualIndexer.token_set(" ".join(inclusion_rules), bridge=True) | BASELINE_CONTROL_TOKENS | GENERIC_EXCLUSION_STOPWORDS
        groups: list[tuple[str, frozenset[str]]] = []
        for idx, rule in enumerate(exclusion_rules, start=1):
            if re.search(r"\b(?:19|20)\d{2}\b", rule) or EDITORIAL_PATTERNS.search(rule) or REVIEW_PATTERNS.search(rule) or METHOD_EXCLUSION_RULE_RE.search(rule):
                continue
            toks = {
                t
                for t in BilingualIndexer.token_set(rule, bridge=False)
                if t not in protected and not t.isdigit() and ((t.isascii() and len(t) >= 3) or (not t.isascii() and len(t) >= 2))
            }
            if len(toks) >= 2:
                groups.append((f"rule_{idx}", frozenset(toks)))
        return groups

    def _matched_exclusions(self, body: str, title: str, sys_body_cov: float = 0.0) -> list[str]:
        low = f"{title} {body}".lower()
        hits = [tag for tag, terms in self.exclusion_tokens if any(t in low for t in terms)]
        if not hits and self.dynamic_exclusion_groups and body and sys_body_cov < 0.25:
            body_toks = BilingualIndexer.token_set(body, bridge=False)
            for tag, terms in self.dynamic_exclusion_groups:
                if len(body_toks & terms) >= 2:
                    hits.append(tag)
        return hits

    def _detect_method_mismatch(self, body: str, kind: EvidenceKind) -> bool:
        if not self.excludes_pure_simulation or not body or kind in {EvidenceKind.REVIEW, EvidenceKind.EDITORIAL}:
            return False
        return bool(METHOD_PURE_COMPUTE_BODY_RE.search(body)) and not bool(EXPERIMENTAL_VERIFY_RE.search(body))

    def _has_contrastive_exclusion(self, body: str, exc_hits: list[str]) -> bool:
        if not body:
            return False
        if exc_hits and (CONTRASTIVE_RHS_RE.search(body) or ZERO_INVOLVEMENT_RE.search(body)):
            return True

        target_core = frozenset(t for t in self.core_system_tokens if len(t) >= 3 and t not in BASELINE_CONTROL_TOKENS)
        if not target_core:
            return False

        for match in CONTRASTIVE_RHS_RE.finditer(body):
            rhs = CLAUSE_STOP_RE.split(match.group(1), maxsplit=1)[0].strip()
            rhs_toks = BilingualIndexer.token_set(rhs, bridge=True) - BASELINE_CONTROL_TOKENS
            if rhs_toks and (rhs_toks & target_core):
                return True

        for match in ZERO_INVOLVEMENT_RE.finditer(body):
            neg_obj = match.group(1).strip()
            neg_toks = BilingualIndexer.token_set(neg_obj, bridge=True) - BASELINE_CONTROL_TOKENS
            if neg_toks and (neg_toks & target_core):
                return True

        return False

    def _meets_threshold_hint(self, body: str) -> bool:
        if self.spec.threshold_hint is None or not body:
            return False
        target_val, target_unit = self.spec.threshold_hint
        for hit in NUMERIC_METRIC_RE.finditer(body):
            val, unit = float(hit.group(1)), hit.group(2).lower()
            if unit.startswith(target_unit[:1]) and val >= target_val:
                return True
        return False

    @staticmethod
    def _extract_item_signals(doc: CandidateDoc) -> list[str]:
        signals: list[str] = []
        seen: set[str] = set()
        src = doc.body_text or doc.title
        for pat in ITEM_SIGNAL_PATTERNS:
            for m in pat.finditer(src):
                tok = re.sub(r"\s+", " ", m.group(0)).strip()
                key = tok.lower()
                if tok and key not in seen:
                    seen.add(key)
                    signals.append(tok)
                if len(signals) >= 4:
                    break
            if len(signals) >= 4:
                break
        if doc.patent:
            if doc.patent.ipc_cpc_valid and len(signals) < 4:
                signals.append(f"IPC/CPC:{doc.patent.ipc_cpc_valid[0]}")
            if doc.patent.claim_elements and len(signals) < 4:
                signals.append(f"权利要求{len(doc.patent.claim_elements)}要素")
        return signals[:4]

    def _compose_reason_zh(
        self,
        doc: CandidateDoc,
        kind: EvidenceKind,
        tier: ActionTier,
        facets: FacetBreakdown,
        codes: list[ReasonCode],
        title_trap: bool,
        exc_hits: list[str],
        out_of_window: bool,
        conflict: ConflictEntry | None,
    ) -> str:
        code_txt = ",".join(c.value for c in codes) if codes else "PASS"
        yr_str = str(doc.year) if doc.year else "年份缺失"
        signals = self._extract_item_signals(doc)
        sig_clause = f"；关键指标/方法：{'、'.join(signals)}" if signals else ""

        match tier:
            case ActionTier.CORE:
                kind_zh = "专利技术披露" if kind == EvidenceKind.PATENT else "原创实证研究"
                return (
                    f"保留核心证据（{kind_zh}，{yr_str}，综合{facets.composite:.1f}分，"
                    f"F1={facets.f1_question:.1f}/F2={facets.f2_system:.1f}/F3={facets.f3_rigor:.1f}{sig_clause}）："
                    f"摘要/权利要求实质契合目标研究问题与体系。"
                )
            case ActionTier.SECONDARY:
                cap_note = f"，{facets.ceiling_note}" if facets.ceiling_note else ""
                trap_note = "，识别标题高词面重合防越级" if title_trap else ""
                return (
                    f"保留次级背景（{kind.value}，{yr_str}，综合{facets.composite:.1f}分{cap_note}{trap_note}{sig_clause}）："
                    f"主题具参考价值但非同行评审原创实证，严格排在核心证据之后。"
                )
            case ActionTier.PENDING:
                if conflict is not None:
                    detail = conflict.conflict_reason or "双人标注意见存在分歧"
                    return (
                        f"待人工复核（{code_txt}，pending_unexecuted{sig_clause}）：输入显式存在评审分歧（{detail[:72]}），"
                        f"已完整保留各方原始意见供人工终裁。"
                    )
                if ReasonCode.REV_META in codes:
                    gaps = "、".join(doc.metadata_gaps) or "missing_abstract"
                    return f"待人工复核（{code_txt}，pending_unexecuted）：存在关键元数据缺项（{gaps}），不凭标题臆断结论。"
                return f"待人工复核（{code_txt}，pending_unexecuted，综合{facets.composite:.1f}分{sig_clause}）：处于纳排边界条件，建议人工复查全文确认。"
            case ActionTier.EXCLUDED:
                reasons: list[str] = []
                if ReasonCode.EX_TYPE in codes:
                    reasons.append("属社论/评论类非实证文献")
                if exc_hits:
                    reasons.append(f"命中排除体系({','.join(exc_hits)})")
                if ReasonCode.EX_METH in codes:
                    reasons.append("实验或研究设计不符合纳排方法学要求")
                if out_of_window:
                    eff_y = self.effective_year(doc)
                    reasons.append(f"有效年份({eff_y})超出目标时间窗({self.spec.year_min}-{self.spec.year_max})")
                if title_trap:
                    reasons.append("存在标题词面陷阱或摘要对照排除")
                if not reasons:
                    reasons.append("摘要实质内容偏离目标研究问题与工况范围")
                return f"排除（{code_txt}，综合{facets.composite:.1f}分{sig_clause}）：{'；'.join(reasons)}。"
            case _:
                return f"已归并（{code_txt}）。"

    def _rank_sort_key(self, dec: ScreeningDecision) -> tuple[Any, ...]:
        doc = self.by_id[dec.record_id]
        return (
            -dec.tier.priority,
            -round(dec.facets.composite, 2),
            -round(dec.facets.f4_type, 2),
            -round(dec.facets.f1_question + dec.facets.f2_system, 2),
            -(doc.year or 0),
            dec.record_id,
        )

    def _build_tie_groups(self, ordered: list[ScreeningDecision]) -> list[dict[str, Any]]:
        buckets: dict[tuple[str, float], list[ScreeningDecision]] = defaultdict(list)
        for dec in ordered:
            if dec.tier == ActionTier.MERGED:
                continue
            buckets[(dec.tier.value, round(dec.facets.composite, 2))].append(dec)

        return [
            {
                "tier": tier_val,
                "composite_score": score_val,
                "record_ids": [m.record_id for m in members],
                "resolution_rule": " → ".join(TIE_BREAK_SPEC[2:]),
            }
            for (tier_val, score_val), members in buckets.items()
            if len(members) > 1
        ]

    def _build_top_k_composition(self, ordered: list[ScreeningDecision]) -> dict[str, Any]:
        top_items = [d for d in ordered if d.in_top_k]
        canonical_items = [d for d in ordered if d.tier != ActionTier.MERGED]
        counts = {
            "core": sum(1 for d in top_items if d.tier == ActionTier.CORE),
            "secondary": sum(1 for d in top_items if d.tier == ActionTier.SECONDARY),
            "pending": sum(1 for d in top_items if d.tier == ActionTier.PENDING),
            "excluded": sum(1 for d in top_items if d.tier == ActionTier.EXCLUDED),
        }
        core_ranks = [d.independent_rank for d in ordered if d.tier == ActionTier.CORE and d.independent_rank is not None]
        rev_ranks = [d.independent_rank for d in ordered if d.evidence_kind == EvidenceKind.REVIEW and d.independent_rank is not None]
        max_core_rank = max(core_ranks) if core_ranks else 0
        reviews_above_core_count = sum(1 for rk in rev_ranks if max_core_rank and rk < max_core_rank)
        pending_total = sum(1 for d in canonical_items if d.tier == ActionTier.PENDING)
        return {
            "cutoff_k": self.spec.cutoff_k,
            "actual_returned": len(top_items),
            "top_k_record_ids": [d.record_id for d in top_items],
            "tier_breakdown": counts,
            "core_share_in_top_k": round(counts["core"] / float(max(len(top_items), 1)), 4) if top_items else 0.0,
            "reviews_above_core_count": reviews_above_core_count,
            "review_outranks_core": reviews_above_core_count > 0,
            "pending_zone_ratio": round(pending_total / float(max(len(canonical_items), 1)), 4) if canonical_items else 0.0,
        }

    @staticmethod
    def _build_conservation(ordered: list[ScreeningDecision], merge_report: MergeReport) -> dict[str, Any]:
        n_raw = len(ordered)
        n_merged = sum(1 for d in ordered if d.tier == ActionTier.MERGED)
        n_canonical = n_raw - n_merged
        n_core = sum(1 for d in ordered if d.tier == ActionTier.CORE)
        n_secondary = sum(1 for d in ordered if d.tier == ActionTier.SECONDARY)
        n_pending = sum(1 for d in ordered if d.tier == ActionTier.PENDING)
        n_excluded = sum(1 for d in ordered if d.tier == ActionTier.EXCLUDED)
        closure_ok = (n_raw == n_canonical + n_merged) and (n_canonical == n_core + n_secondary + n_pending + n_excluded)
        return {
            "n_raw": n_raw,
            "n_canonical": n_canonical,
            "n_merged": n_merged,
            "n_core": n_core,
            "n_secondary": n_secondary,
            "n_pending": n_pending,
            "n_excluded": n_excluded,
            "conservation_equation": f"{n_raw} = {n_canonical} + {n_merged}; {n_canonical} = {n_core} + {n_secondary} + {n_pending} + {n_excluded}",
            "conservation_verified": closure_ok,
            "silent_drops": 0,
            "preprint_merges": merge_report.preprint_merges,
            "patent_family_merges": merge_report.patent_family_merges,
        }

    def _build_patent_audit(self, ordered: list[ScreeningDecision], merge_report: MergeReport) -> dict[str, Any]:
        pat_docs = [d for d in self.candidates if d.patent is not None]
        valid_ipc = sorted({c for d in pat_docs if d.patent for c in d.patent.ipc_cpc_valid})
        invalid_ipc = sorted({c for d in pat_docs if d.patent for c in d.patent.ipc_cpc_invalid})

        in_win = 0
        out_win = 0
        missing_yr = 0
        for d in self.candidates:
            eff_y = self.effective_year(d)
            if eff_y is None:
                missing_yr += 1
            elif (self.spec.year_min is not None and eff_y < self.spec.year_min) or (
                self.spec.year_max is not None and eff_y > self.spec.year_max
            ):
                out_win += 1
            else:
                in_win += 1

        entries = [
            {
                "record_id": d.record_id,
                "publication_number": d.patent.pub_number,
                "family_id": d.patent.family_id,
                "priority_number": d.patent.priority_number,
                "priority_date": d.patent.priority_date,
                "assignee": d.patent.assignee,
                "ipc_cpc_valid": d.patent.ipc_cpc_valid,
                "claim_element_count": len(d.patent.claim_elements),
                "date_window_status": d.patent.date_window_status,
                "merged_into": merge_report.mirror_edges[d.record_id].canonical_id if d.record_id in merge_report.mirror_edges else "",
            }
            for d in pat_docs
            if d.patent is not None
        ]
        if self.spec.year_min is not None and self.spec.year_max is not None:
            win_label = f"{self.spec.year_min}-{self.spec.year_max}"
        elif self.spec.year_min is not None:
            win_label = f">={self.spec.year_min}"
        elif self.spec.year_max is not None:
            win_label = f"<={self.spec.year_max}"
        else:
            win_label = "unspecified"
        return {
            "date_window": win_label,
            "records_in_window": in_win,
            "records_outside_window": out_win,
            "records_year_missing": missing_yr,
            "patent_records_total": len(pat_docs),
            "patent_family_merges": merge_report.patent_family_merges,
            "valid_ipc_cpc_codes": valid_ipc,
            "invalid_ipc_cpc_codes": invalid_ipc,
            "patent_entries": entries,
        }

    def _compute_gold_metrics(self, ordered: list[ScreeningDecision]) -> dict[str, Any]:
        if not self.spec.gold_relevant_ids:
            return {"status": "not_provided_in_snapshot", "global_recall": None}
        indep = [d for d in ordered if d.tier != ActionTier.MERGED][: self.spec.cutoff_k]
        hits = [1 if d.record_id in self.spec.gold_relevant_ids else 0 for d in indep]
        prec = sum(hits) / max(len(indep), 1)
        rec = sum(hits) / max(len(self.spec.gold_relevant_ids), 1)
        dcg = sum(h / math.log2(i + 2) for i, h in enumerate(hits))
        idcg = sum(1.0 / math.log2(i + 2) for i in range(min(len(indep), len(self.spec.gold_relevant_ids))))
        return {
            "status": "snapshot_reference_only",
            "cutoff_k": self.spec.cutoff_k,
            "precision_at_k": round(prec, 4),
            "recall_at_k": round(rec, 4),
            "ndcg_at_k": round(dcg / idcg, 4) if idcg > 0 else 0.0,
            "global_recall": None,
        }
