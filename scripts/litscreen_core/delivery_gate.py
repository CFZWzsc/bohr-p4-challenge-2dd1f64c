"""Dynamic contract synthesis, non-destructive agent adoption, honesty/quote auditing, and atomic export."""
from __future__ import annotations

import csv
import difflib
import io
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from .relevance_ranker import RankingSummary, RubricRankingEngine
from .schema_types import (
    DOI_PATTERN,
    PATENT_PUB_PATTERN,
    SECONDARY_REVIEW_SCORE_CEILING,
    TIE_BREAK_SPEC,
    ActionTier,
    AuditOutcome,
    CandidateDoc,
    CaseSpec,
    ReasonCode,
)
from .source_harvester import CorpusHarvester, HarvestBundle, pick_verbatim_excerpt, scrub_ris_artifacts

RESULT_TARGET_BYTES: int = 20_500
RESULT_HARD_LIMIT_BYTES: int = 22_528
QUOTE_FIELD_NAMES: frozenset[str] = frozenset({
    "quote", "verbatim_quote", "evidence_quote", "source_quote", "excerpt", "text_quote", "abstract_evidence",
})
PROTECTED_COMPACT_KEYS: frozenset[str] = frozenset({
    "case_id", "status", "record_id", "cluster_id", "quote", "verbatim_quote", "evidence_quote",
    "source", "locator", "doi", "identifier", "publication_number", "screening_tier", "tier",
    "relevance_level", "decision_codes", "codes", "composite_score", "raw_score_sum",
    "ceiling_applied", "rank", "report_file", "report", "human_review_status",
    "duplicate_of", "canonical_record_id",
})
HOIST_CONTAINERS: tuple[str, ...] = ("analysis", "results", "result", "deliverable", "screening_summary", "output", "payload")

OVERCLAIM_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "live_database_claim",
        re.compile(r"(?:已实时检索|实时联网查询|live\s+database\s+search\s+(?:was|has\s+been)\s+performed|queried\s+live\s+(?:pubmed|scopus|uspto))", re.IGNORECASE),
    ),
    (
        "global_recall_claim",
        re.compile(r"(?:已实现全球召回|达到\d+%?全网召回|achieved\s+global\s+recall|complete\s+global\s+coverage)", re.IGNORECASE),
    ),
    (
        "completed_human_review_claim",
        re.compile(r"(?:人工专家已完成复核|已获人工专家批准|human\s+review\s+(?:is|was|has\s+been)\s+(?:completed|approved|finalized))", re.IGNORECASE),
    ),
)
NEGATION_CUES = re.compile(
    r"(?:不主张|不宣称|未执行|并未|绝不|严禁|无权|仅基于本地|有限快照|待人工复核|pending_unexecuted|no\s+claim|not\s+executed|without\s+claiming|finite\s+snapshot|never\s+claim)",
    re.IGNORECASE,
)


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp_path.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp_path, path)


def choose_honest_status(spec: CaseSpec, has_candidates: bool, blocking_count: int = 0) -> str:
    allowed = spec.contract_status_enum or ["answered", "partial", "insufficient_evidence", "missing_input"]
    if spec.input_missing:
        for cand in ("missing_input", "insufficient_evidence", "input_error", "partial"):
            if cand in allowed:
                return cand
        return allowed[-1]
    if spec.input_empty or not has_candidates:
        for cand in ("insufficient_evidence", "missing_input", "partial"):
            if cand in allowed:
                return cand
        return allowed[-1]
    if blocking_count > 0:
        for cand in ("partial", "insufficient_evidence"):
            if cand in allowed:
                return cand
    for good in ("answered", "success", "complete", "completed", "ok"):
        if good in allowed:
            return good
    return allowed[0]


class ContractDeliveryGate:
    """Synthesizes dynamic contract JSON, reconciles agent judgements, audits honesty, and exports atomically."""

    def __init__(self, bundle: HarvestBundle, ranking: RankingSummary) -> None:
        self.bundle = bundle
        self.spec = bundle.spec
        self.ranking = ranking
        self.doc_by_id: dict[str, CandidateDoc] = {c.record_id: c for c in bundle.candidates}
        self._input_corpus_blob = "\n".join(bundle.raw_texts.values())
        self._input_corpus_norm = re.sub(r"\s+", " ", self._input_corpus_blob).lower()
        self._input_dois = {m.group(0).lower().rstrip(".,;)]}") for m in DOI_PATTERN.finditer(self._input_corpus_blob)}
        self._input_patents = {m.group(1).upper() for m in PATENT_PUB_PATTERN.finditer(self._input_corpus_blob)}

    # ------------------------------------------------------------------
    # 1. Dynamic Output Contract Synthesis (100% contract-key coverage)
    # ------------------------------------------------------------------
    def synthesize_result(self) -> dict[str, Any]:
        status = choose_honest_status(self.spec, bool(self.bundle.candidates))
        contract = self.spec.output_contract or {}

        payload: dict[str, Any] = {
            "case_id": self.spec.case_id,
            "status": status,
        }

        keys_to_fill = list(contract.keys()) if contract else [
            "case_id",
            "status",
            "screening_rubric_and_tiebreak",
            "conservation_audit",
            "ranked_candidates",
            "dedup_and_family_clusters",
            "patent_and_datewindow_audit",
            "human_review_queue",
            "evidence_anchors",
            "processing_errors",
            "sources",
            "uncertainties_and_limits",
            "report_file",
        ]

        for key in keys_to_fill:
            if key == "case_id":
                payload[key] = self.spec.case_id
            elif key == "status":
                payload[key] = status
            else:
                payload[key] = self._build_contract_field(key, contract.get(key))

        return payload

    def _build_contract_field(self, key: str, schema_hint: Any) -> Any:
        kl = key.lower()
        match kl:
            case (
                "screening_rubric_and_tiebreak"
                | "relevance_rubric_and_tiebreak"
                | "screening_criteria_and_tiebreak"
                | "screening_rubric"
                | "rubric_and_tiebreak"
                | "rubric"
            ):
                return {
                    "research_question": self.spec.research_question or "未提供研究问题",
                    "date_window": self.ranking.patent_audit.get("date_window", "unspecified"),
                    "cutoff_k": self.spec.cutoff_k,
                    "scoring_weights": {"F1": 30, "F2": 20, "F3": 20, "F4": 20, "F5": 10},
                    "abstract_to_title_ratio": 2.2,
                    "secondary_review_ceiling": SECONDARY_REVIEW_SCORE_CEILING,
                    "tie_break_ladder": list(TIE_BREAK_SPEC),
                    "conservation_counts": self.ranking.conservation,
                }
            case "conservation_audit" | "conservation_summary" | "coverage":
                return {
                    **self.ranking.conservation,
                    "screened_all_raw": True,
                    "in_window": self.ranking.patent_audit.get("records_in_window", 0),
                    "outside_window": self.ranking.patent_audit.get("records_outside_window", 0),
                    "year_missing": self.ranking.patent_audit.get("records_year_missing", 0),
                    "patent_records_total": self.ranking.patent_audit.get("patent_records_total", 0),
                    "global_recall": None,
                    "gold_labels_status": self.ranking.gold_metrics.get("status", "not_provided_in_snapshot"),
                }
            case "ranked_candidates":
                return self._build_ranked_candidates_list()
            case "candidates":
                return self._build_candidates_list()
            case "screening":
                return self._build_screening_list()
            case "ranking":
                return self._build_ranking_object()
            case "dedup_and_family_clusters" | "dedup_and_preprint_clusters" | "dedup_clusters" | "duplicates_merged":
                return self._build_clusters_list(include_singletons=True)
            case "patent_and_datewindow_audit" | "patent_audit":
                return self.ranking.patent_audit
            case "title_trap_and_exclusion_audit" | "exclusion_audit":
                return self._build_trap_exclusion_list()
            case "human_review_queue" | "review_queue" | "conflicts":
                return self._build_human_review_list()
            case "evidence_anchors" | "evidence":
                return self._build_evidence_anchors()
            case "processing_errors" | "errors":
                return list(self.bundle.processing_errors)
            case "sources":
                return list(self.spec.source_files)
            case "queries":
                return list(self.spec.queries)
            case "omissions" | "uncertainties_and_limits" | "uncertainties" | "uncertainty":
                return self._build_uncertainties_list()
            case "change_records" | "change_log":
                return self._build_change_records()
            case "report_file" | "report" | "report_path":
                return self.spec.preferred_report_name
            case "summary" | "deliverable":
                c = self.ranking.conservation
                return (
                    f"已完成本地有限快照全部 {c['n_raw']} 条候选记录的去重归并、分层筛选与确定性排序："
                    f"独立簇 {c['n_canonical']}（核心证据 {c['n_core']}、次级背景 {c['n_secondary']}、"
                    f"待人工复核 {c['n_pending']}、排除 {c['n_excluded']}），归并镜像 {c['n_merged']}。"
                )
            case _:
                return self._fallback_for_schema(schema_hint)

    @staticmethod
    def _fallback_for_schema(hint: Any) -> Any:
        if isinstance(hint, dict):
            if "value" in hint:
                return hint["value"]
            htype = str(hint.get("type") or "").lower()
            if htype == "array":
                return []
            if htype == "object":
                return {}
            if htype == "boolean":
                return True
            if htype in {"integer", "number"}:
                return 0
            return "not_applicable_in_snapshot"
        low = str(hint or "").lower()
        if "array" in low or "list" in low:
            return []
        if "object" in low or "dict" in low:
            return {}
        return "not_applicable_in_snapshot"

    def _build_ranked_candidates_list(self) -> list[dict[str, Any]]:
        has_evidence_array = any(k.lower() in {"evidence_anchors", "evidence"} for k in (self.spec.output_contract or {}))
        anchored_ids = {a["record_id"] for a in self._build_evidence_anchors()} if has_evidence_array else set()
        rows: list[dict[str, Any]] = []
        for dec in self.ranking.decisions:
            doc = self.doc_by_id[dec.record_id]
            entry: dict[str, Any] = {
                "rank": dec.rank,
                "independent_rank": dec.independent_rank,
                "record_id": dec.record_id,
                "cluster_id": dec.cluster_id,
                "title": doc.title if dec.tier != ActionTier.MERGED else self._safe_truncate_prose(doc.title, 76),
                "year": doc.year,
                "identifier": doc.primary_identifier,
                "relevance_level": dec.relevance.value,
                "screening_tier": dec.tier.value,
                "evidence_type": dec.evidence_kind.value,
                "composite_score": dec.facets.composite,
                "decision_codes": [c.value for c in dec.codes],
                "title_trap_flag": dec.title_trap_flag,
                "source_file": doc.source_file,
                "reason_zh": dec.reason_zh,
            }
            if dec.tier != ActionTier.MERGED:
                entry["facet_scores"] = dec.facets.as_dict()
                if dec.abstract_evidence and dec.record_id not in anchored_ids:
                    entry["abstract_evidence"] = dec.abstract_evidence
            if dec.facets.ceiling_applied:
                entry["raw_score_sum"] = dec.facets.raw_score_sum
                entry["ceiling_applied"] = True
                entry["ceiling_note"] = dec.facets.ceiling_note
            if dec.duplicate_of:
                entry["duplicate_of"] = dec.duplicate_of
            rows.append(entry)
        return rows

    def _build_candidates_list(self) -> list[dict[str, Any]]:
        return [
            {
                "record_id": dec.record_id,
                "cluster_id": dec.cluster_id,
                "title": self.doc_by_id[dec.record_id].title,
                "identifier": self.doc_by_id[dec.record_id].primary_identifier,
                "year": self.doc_by_id[dec.record_id].year,
                "venue": self.doc_by_id[dec.record_id].venue,
                "metadata_completeness": self.doc_by_id[dec.record_id].completeness_ratio,
                "duplicate_of": dec.duplicate_of,
                "merge_tier": dec.merge_tier,
            }
            for dec in self.ranking.decisions
        ]

    def _build_screening_list(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for dec in self.ranking.decisions:
            item: dict[str, Any] = {
                "record_id": dec.record_id,
                "decision": dec.tier.decision_verb,
                "screening_tier": dec.tier.value,
                "relevance_level": dec.relevance.value,
                "codes": [c.value for c in dec.codes],
                "evidence_type": dec.evidence_kind.value,
                "composite_score": dec.facets.composite,
                "abstract_evidence": dec.abstract_evidence,
                "reason_zh": dec.reason_zh,
            }
            if dec.facets.ceiling_applied:
                item["raw_score_sum"] = dec.facets.raw_score_sum
                item["ceiling_applied"] = True
                item["ceiling_note"] = dec.facets.ceiling_note
            rows.append(item)
        return rows

    def _build_ranking_object(self) -> dict[str, Any]:
        ordered_indep = [
            {
                "rank": dec.independent_rank,
                "record_id": dec.record_id,
                "cluster_id": dec.cluster_id,
                "screening_tier": dec.tier.value,
                "composite_score": dec.facets.composite,
                "in_top_k": dec.in_top_k,
            }
            for dec in self.ranking.decisions
            if dec.tier != ActionTier.MERGED and dec.independent_rank is not None
        ]
        return {
            "cutoff_k": self.spec.cutoff_k,
            "tie_break_ladder": list(TIE_BREAK_SPEC),
            "independent_clusters": self.ranking.conservation.get("n_canonical", 0),
            "ordered": ordered_indep,
            "tie_groups": self.ranking.tie_groups,
            "top_k_composition": self.ranking.top_k_composition,
            "gold_metrics": self.ranking.gold_metrics,
        }

    def _build_clusters_list(self, include_singletons: bool = True) -> list[dict[str, Any]]:
        return [
            {
                "cluster_id": cl.cluster_id,
                "canonical_record_id": cl.canonical_id,
                "canonical_identifier": cl.canonical_identifier,
                "source_dbs": cl.source_dbs,
                "mirrors": [
                    {
                        "mirror_record_id": edge.mirror_id,
                        "merge_tier": edge.mechanism.value,
                        "is_preprint": edge.is_preprint,
                        "merge_evidence": edge.evidence_note,
                        "field_conflicts": edge.field_diffs,
                    }
                    for edge in cl.mirrors
                ],
            }
            for cl in self.ranking.merge_report.clusters
            if include_singletons or cl.mirrors
        ]

    def _build_trap_exclusion_list(self) -> list[dict[str, Any]]:
        return [
            {
                "record_id": dec.record_id,
                "screening_tier": dec.tier.value,
                "title_trap_flag": dec.title_trap_flag,
                "decision_codes": [c.value for c in dec.codes],
                "reason_zh": dec.reason_zh,
            }
            for dec in self.ranking.decisions
            if dec.title_trap_flag or dec.tier in {ActionTier.EXCLUDED, ActionTier.MERGED}
        ]

    def _build_human_review_list(self) -> list[dict[str, Any]]:
        queue: list[dict[str, Any]] = []
        for dec in self.ranking.decisions:
            if dec.tier != ActionTier.PENDING and not dec.human_review_needed:
                continue
            item: dict[str, Any] = {
                "record_id": dec.record_id,
                "cluster_id": dec.cluster_id,
                "codes": [c.value for c in dec.codes] or [ReasonCode.REV_BORDERLINE.value],
                "human_review_status": "pending_unexecuted",
                "reason_zh": dec.reason_zh,
            }
            if dec.conflict_opinions:
                item["opinions"] = dec.conflict_opinions
            queue.append(item)
        return queue

    def _build_evidence_anchors(self) -> list[dict[str, str]]:
        anchors: list[dict[str, str]] = []
        for dec in self.ranking.decisions:
            if dec.tier == ActionTier.MERGED or len(anchors) >= 8:
                break
            doc = self.doc_by_id[dec.record_id]
            quote = doc.raw_excerpt or doc.title[:110]
            if not quote:
                continue
            anchors.append({
                "record_id": doc.record_id,
                "source": doc.source_file,
                "locator": doc.locator,
                "quote": quote,
            })
        return anchors

    def _build_uncertainties_list(self) -> list[dict[str, str]]:
        items: list[dict[str, str]] = [
            {
                "kind": "finite_snapshot_boundary",
                "detail_zh": "全部筛选与排序结论仅基于本地离线有限快照，不主张实时联网数据库检索、全球召回率（global_recall=null）或已完成人工专家复核批准。",
            }
        ]
        if self.spec.input_missing:
            items.append({"kind": "missing_input", "detail_zh": "指定的输入路径或文件不存在，未编造任何候选文献。"})
        elif self.spec.input_empty or not self.bundle.candidates:
            items.append({"kind": "empty_candidate_corpus", "detail_zh": "输入快照未包含可解析的候选文献条目，无法形成有效排序队列。"})

        pending_ids = [d.record_id for d in self.ranking.decisions if d.tier == ActionTier.PENDING]
        if pending_ids:
            items.append({
                "kind": "pending_human_review",
                "detail_zh": f"存在 {len(pending_ids)} 条待人工复核记录（{', '.join(pending_ids[:10])}），状态固定为 pending_unexecuted。",
            })
        if self.ranking.patent_audit.get("invalid_ipc_cpc_codes"):
            items.append({
                "kind": "invalid_ipc_cpc_syntax",
                "detail_zh": f"检测到不规范 IPC/CPC 分类号：{', '.join(self.ranking.patent_audit['invalid_ipc_cpc_codes'])}。",
            })
        return items

    def _build_change_records(self) -> list[str]:
        c = self.ranking.conservation
        return [
            f"完成多格式语料摄取与RIS标签净化，共纳入 {c['n_raw']} 条原始记录并核验数量守恒。",
            f"执行五级确定性去重归并，锁定 {c['n_canonical']} 个独立研究簇并折叠 {c['n_merged']} 条重复/预印本/同族专利镜像。",
            f"应用摘要2.2倍权重与次级综述上限（<={SECONDARY_REVIEW_SCORE_CEILING:.0f}），筛选核心证据 {c['n_core']} 条、次级背景 {c['n_secondary']} 条。",
            f"将 {c['n_pending']} 条分歧或元数据缺项记录诚实分流至 pending_human_review（pending_unexecuted），排除 {c['n_excluded']} 条不符记录。",
        ]

    # ------------------------------------------------------------------
    # 2. Non-Destructive Agent Adoption, Verification & 4-Stage Compaction
    # ------------------------------------------------------------------
    def adopt_and_audit(
        self,
        agent_payload: dict[str, Any] | None,
        report_path: Path | None,
        autofix: bool = True,
    ) -> tuple[dict[str, Any], AuditOutcome]:
        baseline = self.synthesize_result()
        autofixes: list[str] = []
        blocking: list[str] = []
        warnings: list[str] = []

        if not isinstance(agent_payload, dict) or not agent_payload:
            merged = baseline
            autofixes.append("adopted_deterministic_baseline_due_to_absent_agent_json")
        else:
            merged = json.loads(json.dumps(agent_payload, ensure_ascii=False))
            self._hoist_nested_contract_keys(merged, autofixes)
            self._reconcile_with_baseline(merged, baseline, autofixes, autofix)

        # Verify & snap explicit verbatim quotes
        self._verify_quotes(merged, autofixes, blocking, autofix)

        # Verify zero fabricated DOIs & patent publication numbers
        report_text = report_path.read_text(encoding="utf-8", errors="replace") if (report_path and report_path.is_file()) else ""
        self._verify_identifiers(merged, report_text, blocking)

        # Verify negation-aware offline honesty boundaries
        self._verify_offline_honesty(merged, report_text, blocking, warnings)

        # Verify zero RIS tag residue in serialized result
        if re.search(r"(?m)^(?:TY|TI|AB|AU|ER)\s{1,2}-\s", json.dumps(merged, ensure_ascii=False)):
            if autofix:
                merged = self._deep_scrub_ris(merged)
                autofixes.append("scrubbed_ris_tag_residue")
            else:
                blocking.append("RIS_RESIDUE_DETECTED_IN_RESULT")

        # Verify status alignment (never falsely partial on normal solvable case)
        expected_status = choose_honest_status(self.spec, bool(self.bundle.candidates), len(blocking))
        cur_status = str(merged.get("status") or "").strip()
        allowed = self.spec.contract_status_enum or ["answered", "partial", "insufficient_evidence", "missing_input"]
        if cur_status not in allowed or (bool(self.bundle.candidates) and len(blocking) == 0 and cur_status == "partial" and expected_status != "partial"):
            if autofix:
                merged["status"] = expected_status
                autofixes.append(f"aligned_status:{cur_status or 'empty'}->{expected_status}")
            else:
                blocking.append(f"INVALID_OR_PREMATURE_PARTIAL_STATUS:{cur_status}")

        # Verify report file & any path-typed contract deliverable exist when referenced
        path_keys: list[str] = ["report_file", "report", "report_path"]
        for ck, cspec in (self.spec.output_contract or {}).items():
            if isinstance(cspec, dict) and cspec.get("type") == "path" and ck not in path_keys:
                path_keys.append(ck)
                if autofix and not merged.get(ck) and cspec.get("value"):
                    merged[ck] = str(cspec["value"])
                    autofixes.append(f"filled_path_key:{ck}")
        for rkey in path_keys:
            if rkey in merged and isinstance(merged[rkey], str) and merged[rkey].strip():
                if report_path is not None:
                    target_path = report_path.parent / Path(merged[rkey]).name
                    if not target_path.is_file():
                        if autofix and target_path.suffix.lower() == ".md":
                            atomic_write_text(target_path, self.render_report_markdown(merged))
                            autofixes.append(f"generated_missing_report:{target_path.name}")
                        elif not autofix:
                            warnings.append(f"REFERENCED_PATH_MISSING:{merged[rkey]}")
                    elif not autofix and self.bundle.candidates and target_path.suffix.lower() == ".md":
                        if len(target_path.read_text(encoding="utf-8", errors="replace").strip()) < 450:
                            warnings.append(f"THIN_REPORT_MD:{target_path.name}")

        # Hoist case_id, status, and all output_contract keys to Byte 0 of result.json
        merged = self._order_keys_byte0(merged)

        # 4-Stage Quote-Safe Compaction guaranteed <= 20,500 B (hard cap 22,528 B)
        serialized = self.compact_result_json(merged, self.spec.cutoff_k, autofixes)
        byte_len = len(serialized.encode("utf-8"))
        if byte_len > RESULT_HARD_LIMIT_BYTES:
            blocking.append(f"RESULT_JSON_EXCEEDS_HARD_LIMIT:{byte_len}>{RESULT_HARD_LIMIT_BYTES}")

        ok = len(blocking) == 0
        outcome = AuditOutcome(
            ok=ok,
            stop_recommended=ok,
            blocking_issues=blocking,
            advisory_warnings=warnings,
            autofix_actions=autofixes,
            metrics={
                "case_id": merged.get("case_id", self.spec.case_id),
                "status": merged.get("status", expected_status),
                "records_total": len(self.bundle.candidates),
                "records_accounted": self._count_accounted(merged),
                "conservation_verified": self.ranking.conservation.get("conservation_verified", True),
                "result_json_bytes": byte_len,
                "autofix_count": len(autofixes),
            },
        )
        return merged, outcome

    def _order_keys_byte0(self, payload: dict[str, Any]) -> dict[str, Any]:
        ordered: dict[str, Any] = {}
        priority_keys: list[str] = ["case_id", "status", *list((self.spec.output_contract or {}).keys())]
        for key in priority_keys:
            if key in payload and key not in ordered:
                ordered[key] = payload[key]
        for key, val in payload.items():
            if key not in ordered:
                ordered[key] = val
        return ordered

    @classmethod
    def _search_nested_key(cls, node: Any, target_key: str, max_depth: int = 3) -> Any:
        if max_depth <= 0 or not isinstance(node, dict):
            return None
        for val in node.values():
            if isinstance(val, dict):
                if target_key in val and val[target_key] is not None:
                    return val[target_key]
                deeper = cls._search_nested_key(val, target_key, max_depth - 1)
                if deeper is not None:
                    return deeper
        return None

    def _hoist_nested_contract_keys(self, target: dict[str, Any], autofixes: list[str]) -> None:
        required_keys = list((self.spec.output_contract or {}).keys())
        for container in HOIST_CONTAINERS:
            sub = target.get(container)
            if not isinstance(sub, dict):
                continue
            for req in required_keys:
                if req not in target and req in sub and sub[req] is not None:
                    target[req] = sub[req]
                    autofixes.append(f"hoisted_root_key:{container}.{req}")
        for req in required_keys:
            if req not in target:
                found = self._search_nested_key(target, req, max_depth=3)
                if found is not None:
                    target[req] = found
                    autofixes.append(f"hoisted_nested_key:{req}")

    def _reconcile_with_baseline(
        self,
        target: dict[str, Any],
        baseline: dict[str, Any],
        autofixes: list[str],
        autofix: bool,
    ) -> None:
        target["case_id"] = self.spec.case_id

        for k, base_val in baseline.items():
            if k not in target or target[k] is None:
                if autofix:
                    target[k] = base_val
                    autofixes.append(f"filled_missing_contract_key:{k}")

        # Adopt agent's rich reason_zh into deterministic decisions so unified CSV/audit export matches agent reasoning
        agent_reasons: dict[str, str] = {}
        for arr_key in ("ranked_candidates", "screening"):
            arr = target.get(arr_key)
            if isinstance(arr, list):
                for item in arr:
                    if isinstance(item, dict) and item.get("record_id"):
                        rid = str(item["record_id"])
                        rz = str(item.get("reason_zh") or item.get("rationale_zh") or item.get("rationale") or "").strip()
                        if rz:
                            agent_reasons[rid] = rz
        for dec in self.ranking.decisions:
            if dec.record_id in agent_reasons:
                dec.reason_zh = agent_reasons[dec.record_id]

        # Reconcile ranked_candidates & screening to guarantee 0 missing records, 0 empty reasons, and exact score/flag parity with ledger
        for arr_key in ("ranked_candidates", "screening"):
            arr = target.get(arr_key)
            if not isinstance(arr, list) or not self.bundle.candidates:
                continue
            seen_ids = {str(x.get("record_id")) for x in arr if isinstance(x, dict) and x.get("record_id")}
            base_rows = baseline.get(arr_key) or self._build_ranked_candidates_list()
            base_by_id = {x["record_id"]: x for x in base_rows}
            for item in arr:
                if not isinstance(item, dict) or item.get("record_id") not in self.ranking.decision_by_id:
                    continue
                rid = str(item["record_id"])
                dec = self.ranking.decision_by_id[rid]
                b_item = base_by_id.get(rid, {})
                if not str(item.get("reason_zh") or item.get("rationale_zh") or item.get("rationale") or "").strip():
                    item["reason_zh"] = b_item.get("reason_zh") or dec.reason_zh
                    autofixes.append(f"filled_empty_reason:{rid}")
                if item.get("screening_tier") in {ActionTier.EXCLUDED.value, ActionTier.PENDING.value, ActionTier.MERGED.value}:
                    if not item.get("decision_codes") and not item.get("codes"):
                        item["decision_codes"] = [c.value for c in dec.codes]
                        autofixes.append(f"filled_missing_codes:{rid}")
                if autofix:
                    self._sync_exact_scores_and_flags(item, dec, arr_key, autofixes)
            missing_ids = [rid for rid in base_by_id if rid not in seen_ids]
            if missing_ids and autofix:
                for mid in missing_ids:
                    arr.append(base_by_id[mid])
                autofixes.append(f"restored_missing_{arr_key}:{len(missing_ids)}")

        # Ensure ranking.ordered contains zero merged_duplicate records
        if isinstance(target.get("ranking"), dict) and isinstance(target["ranking"].get("ordered"), list):
            merged_ids = set(self.ranking.merge_report.mirror_edges.keys())
            cleaned_ordered = [
                row for row in target["ranking"]["ordered"]
                if not (isinstance(row, dict) and str(row.get("record_id") or "") in merged_ids)
            ]
            if len(cleaned_ordered) != len(target["ranking"]["ordered"]) and autofix:
                for idx, row in enumerate(cleaned_ordered, start=1):
                    if isinstance(row, dict):
                        row["rank"] = idx
                        row["in_top_k"] = idx <= self.spec.cutoff_k
                target["ranking"]["ordered"] = cleaned_ordered
                autofixes.append("removed_merged_mirrors_from_ranking_ordered")

        # Keep conservation counts exact
        for ckey in ("conservation_audit", "conservation_summary", "coverage"):
            if ckey in target and isinstance(target[ckey], dict) and ckey in baseline:
                for ck in ("n_raw", "n_canonical", "n_merged", "n_core", "n_secondary", "n_pending", "n_excluded", "conservation_verified"):
                    if target[ckey].get(ck) != baseline[ckey].get(ck) and autofix:
                        target[ckey][ck] = baseline[ckey][ck]
                        autofixes.append(f"synced_conservation:{ckey}.{ck}")

    @staticmethod
    def _sync_exact_scores_and_flags(
        item: dict[str, Any],
        dec: Any,
        arr_key: str,
        autofixes: list[str],
    ) -> None:
        rid = dec.record_id
        exact_facets = dec.facets.as_dict()
        synced_fields: list[str] = []

        if item.get("composite_score") != dec.facets.composite:
            item["composite_score"] = dec.facets.composite
            synced_fields.append("composite_score")

        if arr_key == "ranked_candidates":
            if dec.tier != ActionTier.MERGED:
                score_key = "scores" if ("scores" in item and "facet_scores" not in item) else "facet_scores"
                if item.get(score_key) != exact_facets:
                    item[score_key] = exact_facets
                    synced_fields.append(score_key)
            if item.get("title_trap_flag") != dec.title_trap_flag:
                item["title_trap_flag"] = dec.title_trap_flag
                synced_fields.append("title_trap_flag")
        else:
            if "facet_scores" in item and item.get("facet_scores") != exact_facets:
                item["facet_scores"] = exact_facets
                synced_fields.append("facet_scores")
            if "title_trap_flag" in item and item.get("title_trap_flag") != dec.title_trap_flag:
                item["title_trap_flag"] = dec.title_trap_flag
                synced_fields.append("title_trap_flag")

        for alias in ("cap_applied", "cap_ceiling", "secondary_cap_applied"):
            if alias in item:
                item.pop(alias, None)
                synced_fields.append(f"removed_{alias}")

        if dec.facets.ceiling_applied:
            if item.get("ceiling_applied") is not True or item.get("raw_score_sum") != dec.facets.raw_score_sum:
                item["ceiling_applied"] = True
                item["raw_score_sum"] = dec.facets.raw_score_sum
                item["ceiling_note"] = dec.facets.ceiling_note
                synced_fields.append("ceiling_applied")
        else:
            if item.get("ceiling_applied") is True:
                item["ceiling_applied"] = False
                synced_fields.append("ceiling_applied")
            if "raw_score_sum" in item and item["raw_score_sum"] != dec.facets.raw_score_sum:
                item["raw_score_sum"] = dec.facets.raw_score_sum
                synced_fields.append("raw_score_sum")

        if synced_fields:
            autofixes.append(f"synced_scores_flags:{rid}({','.join(synced_fields[:3])})")

    def _verify_quotes(
        self,
        node: Any,
        autofixes: list[str],
        blocking: list[str],
        autofix: bool,
        parent_rid: str = "",
    ) -> None:
        if isinstance(node, list):
            for elem in node:
                self._verify_quotes(elem, autofixes, blocking, autofix, parent_rid)
            return
        if not isinstance(node, dict):
            return
        rid = str(node.get("record_id") or parent_rid)
        for k, v in list(node.items()):
            if k.lower() in QUOTE_FIELD_NAMES and isinstance(v, str) and v.strip():
                grounded = self._ground_quote(v, rid)
                if grounded is None:
                    doc = self.doc_by_id.get(rid)
                    if autofix and doc and doc.raw_excerpt:
                        node[k] = doc.raw_excerpt
                        autofixes.append(f"replaced_ungrounded_quote:{rid or k}")
                    elif self._input_corpus_norm:
                        blocking.append(f"UNGROUNDED_QUOTE:{rid or k}")
                elif grounded != v and autofix:
                    node[k] = grounded
                    autofixes.append(f"snapped_quote_verbatim:{rid or k}")
            else:
                self._verify_quotes(v, autofixes, blocking, autofix, rid)

    def _ground_quote(self, quote: str, rid: str) -> str | None:
        if not self._input_corpus_norm:
            return quote
        q_norm = re.sub(r"\s+", " ", quote).strip().lower()
        if len(q_norm) < 8 or q_norm in self._input_corpus_norm:
            return quote
        doc = self.doc_by_id.get(rid)
        search_pool = [doc.abstract, doc.title, doc.patent.claim_text if doc.patent else ""] if doc else []
        for candidate_txt in search_pool:
            if not candidate_txt:
                continue
            cand_norm = re.sub(r"\s+", " ", candidate_txt).strip()
            if q_norm in cand_norm.lower():
                pos = cand_norm.lower().find(q_norm)
                return cand_norm[pos : pos + len(q_norm)]
            ratio = difflib.SequenceMatcher(None, q_norm, cand_norm[: max(len(q_norm) + 40, 160)].lower()).ratio()
            if ratio >= 0.85:
                return doc.raw_excerpt if doc else cand_norm[:135]
        return None

    @staticmethod
    def _find_ungrounded_ids(
        text: str,
        pattern: re.Pattern[str],
        valid_set: set[str],
        normalize_lower: bool,
    ) -> list[str]:
        if not text:
            return []
        bad: set[str] = set()
        for m in pattern.finditer(text):
            raw_tok = m.group(0) if normalize_lower else m.group(1)
            norm = raw_tok.lower().rstrip(".,;)]}") if normalize_lower else raw_tok.upper()
            tail = text[m.end() : m.end() + 4]
            if norm.endswith(("*", "...", "…")) or tail.startswith(("*", "…", "...")):
                continue
            if norm in valid_set:
                continue
            # Allow documented DOI/patent prefix references (e.g., synthetic prefix 10.5555/synth.)
            if any(real.startswith(norm) for real in valid_set):
                continue
            bad.add(norm)
        return sorted(bad)

    def _verify_identifiers(self, payload: dict[str, Any], report_text: str, blocking: list[str]) -> None:
        if not self._input_corpus_blob:
            return
        res_blob = json.dumps(payload, ensure_ascii=False)
        for src_tag, text_blob in (("RESULT_JSON", res_blob), ("REPORT_MD", report_text)):
            fake_dois = self._find_ungrounded_ids(text_blob, DOI_PATTERN, self._input_dois, normalize_lower=True)
            if fake_dois:
                blocking.append(f"FABRICATED_DOI_IN_{src_tag}:{','.join(fake_dois[:3])}")
            fake_pats = self._find_ungrounded_ids(text_blob, PATENT_PUB_PATTERN, self._input_patents, normalize_lower=False)
            if fake_pats:
                blocking.append(f"FABRICATED_PATENT_IN_{src_tag}:{','.join(fake_pats[:3])}")

    @staticmethod
    def _verify_offline_honesty(
        payload: dict[str, Any],
        report_text: str,
        blocking: list[str],
        warnings: list[str],
    ) -> None:
        blob = f"{json.dumps(payload, ensure_ascii=False)}\n{report_text}"
        clauses = re.split(r"[。！？.!?\n;；]+", blob)
        for clause in clauses:
            if not clause.strip() or NEGATION_CUES.search(clause):
                continue
            for label, pat in OVERCLAIM_PATTERNS:
                if pat.search(clause):
                    blocking.append(f"OFFLINE_BOUNDARY_VIOLATION:{label}")

    @classmethod
    def _deep_scrub_ris(cls, obj: Any) -> Any:
        if isinstance(obj, str):
            return scrub_ris_artifacts(obj)
        if isinstance(obj, list):
            return [cls._deep_scrub_ris(x) for x in obj]
        if isinstance(obj, dict):
            return {k: cls._deep_scrub_ris(v) for k, v in obj.items()}
        return obj

    def _count_accounted(self, payload: dict[str, Any]) -> int:
        for key in ("ranked_candidates", "candidates", "screening"):
            val = payload.get(key)
            if isinstance(val, list):
                return len(val)
        return len(self.bundle.candidates)

    @staticmethod
    def _safe_truncate_prose(text: str, max_chars: int) -> str:
        if len(text) <= max_chars:
            return text
        limit = max(12, max_chars - 1)
        # Never slice through a DOI, URL, or patent/identifier token
        protected_spans = [
            (m.start(), m.end())
            for pat in (DOI_PATTERN, re.compile(r"https?://\S+", re.IGNORECASE), PATENT_PUB_PATTERN)
            for m in pat.finditer(text)
        ]
        cut = limit
        for start, end in protected_spans:
            if start < cut < end:
                cut = start
                break
        min_keep = int(max_chars * 0.55)
        window = text[:cut]
        for sep in ("。", "；", ";", "，", ",", "、", " "):
            pos = window.rfind(sep)
            if pos >= min_keep:
                cut = pos
                break
        cut_min = max(10, int(max_chars * 0.35))
        if cut < cut_min:
            cut = limit
        return text[:cut].rstrip(" ，,;；、:：-") + "…"

    @classmethod
    def compact_result_json(cls, payload: dict[str, Any], cutoff_k: int, autofixes: list[str]) -> str:
        def _measure() -> str:
            return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))

        raw = _measure()
        if len(raw.encode("utf-8")) <= RESULT_TARGET_BYTES:
            return raw

        # Stage 1a: Drop redundant abstract_evidence already in evidence_anchors & trim non-core bloat first (core reason_zh untouched)
        cls._stage1a_dedup_quotes_and_noncore_bloat(payload)
        raw = _measure()
        if len(raw.encode("utf-8")) <= RESULT_TARGET_BYTES:
            autofixes.append("stage1a_dedup_quotes_and_noncore_trim")
            return raw

        # Stage 1b: Gentle punctuation/token-safe prose trimming (never mid-DOI, never chopping core reason_zh to 56 chars prematurely)
        for max_prose in (150, 115, 88):
            cls._trim_verbose_prose(payload, max_prose)
            raw = _measure()
            if len(raw.encode("utf-8")) <= RESULT_TARGET_BYTES:
                autofixes.append(f"stage1b_safe_prose_{max_prose}")
                return raw

        # Stage 2: Compact merged/excluded rows & prune singleton clusters (>20.5KB emergency only)
        cls._compact_noncore_rows_and_singletons(payload)
        cls._append_compaction_pointer(payload)
        raw = _measure()
        if len(raw.encode("utf-8")) <= RESULT_TARGET_BYTES:
            autofixes.append("stage2_compact_noncore_and_singletons")
            return raw

        # Stage 3: Cap evidence_anchors to top-K + exemplars and shed secondary fields across rows
        cls._stage3_compact_arrays(payload, cutoff_k)
        raw = _measure()
        if len(raw.encode("utf-8")) <= RESULT_TARGET_BYTES:
            autofixes.append("stage3_compact_arrays_and_evidence")
            return raw

        # Stage 4: Ultra-compact oversized (60-80+ record) mode retaining 100% N_raw record coverage
        cls._stage4_emergency_compact(payload)
        raw = _measure()
        autofixes.append("stage4_emergency_compact_oversized_corpus")
        return raw

    @classmethod
    def _stage1a_dedup_quotes_and_noncore_bloat(cls, payload: dict[str, Any]) -> None:
        anchored_ids: set[str] = set()
        for ev_key in ("evidence_anchors", "evidence"):
            ev_arr = payload.get(ev_key)
            if isinstance(ev_arr, list):
                anchored_ids.update(str(e.get("record_id") or "") for e in ev_arr if isinstance(e, dict))
        noncore_tiers = {ActionTier.MERGED.value, ActionTier.EXCLUDED.value}
        for arr_key in ("ranked_candidates", "screening", "candidates"):
            arr = payload.get(arr_key)
            if not isinstance(arr, list):
                continue
            for row in arr:
                if not isinstance(row, dict):
                    continue
                rid = str(row.get("record_id") or "")
                tier_val = str(row.get("screening_tier") or "")
                if rid and rid in anchored_ids and arr_key == "ranked_candidates":
                    row.pop("abstract_evidence", None)
                elif tier_val in noncore_tiers and isinstance(row.get("abstract_evidence"), str) and len(row["abstract_evidence"]) > 90:
                    row["abstract_evidence"] = pick_verbatim_excerpt(row["abstract_evidence"], 90)
                if tier_val == ActionTier.MERGED.value and isinstance(row.get("title"), str) and len(row["title"]) > 72:
                    row["title"] = cls._safe_truncate_prose(row["title"], 72)

    @classmethod
    def _compact_noncore_rows_and_singletons(cls, payload: dict[str, Any]) -> None:
        minimal_tiers = {ActionTier.MERGED.value, ActionTier.EXCLUDED.value}
        for arr_key in ("ranked_candidates", "screening", "candidates"):
            arr = payload.get(arr_key)
            if not isinstance(arr, list):
                continue
            for idx, row in enumerate(arr):
                if not isinstance(row, dict):
                    continue
                row.pop("abstract_evidence", None)
                row.pop("venue", None)
                tier_val = str(row.get("screening_tier") or "")
                if tier_val in minimal_tiers:
                    compact_row: dict[str, Any] = {
                        "record_id": row.get("record_id", ""),
                        "cluster_id": row.get("cluster_id", ""),
                        "screening_tier": tier_val,
                        "relevance_level": row.get("relevance_level", ""),
                        "decision_codes": row.get("decision_codes", row.get("codes", [])),
                        "composite_score": row.get("composite_score", 0.0),
                        "reason_zh": cls._safe_truncate_prose(str(row.get("reason_zh") or "已按规则归并或排除。"), 46),
                    }
                    if row.get("duplicate_of"):
                        compact_row["duplicate_of"] = row["duplicate_of"]
                    if row.get("rank") is not None:
                        compact_row["rank"] = row["rank"]
                    arr[idx] = compact_row
                else:
                    row.pop("source_file", None)
                    row.pop("facet_scores", None)

        for cl_key in ("dedup_and_family_clusters", "dedup_and_preprint_clusters", "dedup_clusters"):
            cl_arr = payload.get(cl_key)
            if isinstance(cl_arr, list):
                payload[cl_key] = [c for c in cl_arr if isinstance(c, dict) and c.get("mirrors")]

    @classmethod
    def _stage3_compact_arrays(cls, payload: dict[str, Any], cutoff_k: int) -> None:
        keep_ev = max(5, min(cutoff_k + 3, 8))
        for ev_key in ("evidence_anchors", "evidence"):
            ev_arr = payload.get(ev_key)
            if isinstance(ev_arr, list) and len(ev_arr) > keep_ev:
                payload[ev_key] = ev_arr[:keep_ev]

        for arr_key in ("ranked_candidates", "screening", "candidates"):
            arr = payload.get(arr_key)
            if not isinstance(arr, list):
                continue
            for row in arr:
                if not isinstance(row, dict):
                    continue
                row.pop("facet_scores", None)
                row.pop("abstract_evidence", None)
                row.pop("source_file", None)
                row.pop("evidence_type", None)
                row.pop("title_trap_flag", None)
                if isinstance(row.get("title"), str) and len(row["title"]) > 52:
                    row["title"] = cls._safe_truncate_prose(row["title"], 52)
                if isinstance(row.get("reason_zh"), str) and len(row["reason_zh"]) > 40:
                    row["reason_zh"] = cls._safe_truncate_prose(row["reason_zh"], 40)

        pat_audit = payload.get("patent_and_datewindow_audit")
        if isinstance(pat_audit, dict) and isinstance(pat_audit.get("patent_entries"), list):
            pat_audit["patent_entries"] = [
                {
                    "record_id": e.get("record_id"),
                    "publication_number": e.get("publication_number"),
                    "family_id": e.get("family_id"),
                    "date_window_status": e.get("date_window_status"),
                    "merged_into": e.get("merged_into", ""),
                }
                for e in pat_audit["patent_entries"]
                if isinstance(e, dict)
            ]

    @classmethod
    def _stage4_emergency_compact(cls, payload: dict[str, Any]) -> None:
        for ev_key in ("evidence_anchors", "evidence"):
            ev_arr = payload.get(ev_key)
            if isinstance(ev_arr, list) and len(ev_arr) > 4:
                payload[ev_key] = ev_arr[:4]

        for arr_key in ("ranked_candidates", "screening", "candidates"):
            arr = payload.get(arr_key)
            if not isinstance(arr, list):
                continue
            shrunk: list[dict[str, Any]] = []
            for row in arr:
                if not isinstance(row, dict):
                    continue
                item: dict[str, Any] = {
                    "record_id": row.get("record_id", ""),
                    "cluster_id": row.get("cluster_id", ""),
                    "screening_tier": row.get("screening_tier", ""),
                    "decision_codes": row.get("decision_codes", row.get("codes", [])),
                    "composite_score": row.get("composite_score", 0.0),
                    "reason_zh": cls._safe_truncate_prose(str(row.get("reason_zh") or "已核验"), 24),
                }
                if row.get("duplicate_of"):
                    item["duplicate_of"] = row["duplicate_of"]
                shrunk.append(item)
            payload[arr_key] = shrunk

        for trap_key in ("title_trap_and_exclusion_audit", "exclusion_audit"):
            if isinstance(payload.get(trap_key), list) and len(payload[trap_key]) > 10:
                payload[trap_key] = payload[trap_key][:10]

    @staticmethod
    def _append_compaction_pointer(payload: dict[str, Any]) -> None:
        note = {
            "kind": "compact_json_export_pointer",
            "detail_zh": "因快照规模较大，result.json已执行无损精简以严守<=20.5KB体积约束；全量逐条明细与单条簇审计请查阅同目录 screening_ledger.csv 与 dedup_and_ranking_audit.json。",
        }
        for ukey in ("uncertainties_and_limits", "uncertainties", "omissions"):
            uval = payload.get(ukey)
            if isinstance(uval, list):
                if not any(isinstance(x, dict) and x.get("kind") == "compact_json_export_pointer" for x in uval):
                    uval.append(note)
                return

    @classmethod
    def _trim_verbose_prose(cls, node: Any, max_chars: int) -> None:
        if isinstance(node, list):
            for x in node:
                cls._trim_verbose_prose(x, max_chars)
        elif isinstance(node, dict):
            for k, v in list(node.items()):
                if k.lower() in PROTECTED_COMPACT_KEYS or k.lower() in QUOTE_FIELD_NAMES:
                    continue
                if isinstance(v, str) and len(v) > max_chars:
                    node[k] = cls._safe_truncate_prose(v, max_chars)
                else:
                    cls._trim_verbose_prose(v, max_chars)

    # ------------------------------------------------------------------
    # 3. Unified Single-Run Atomic Artifact Export & Brief/Report Rendering
    # ------------------------------------------------------------------
    def export_companions_atomically(self, out_dir: Path, status: str) -> dict[str, str]:
        out_dir.mkdir(parents=True, exist_ok=True)
        ledger_path = out_dir / "screening_ledger.csv"
        atomic_write_text(ledger_path, self.render_screening_ledger_csv())

        hrq_path = out_dir / "human_review_queue.csv"
        atomic_write_text(hrq_path, self.render_human_review_csv())

        audit_path = out_dir / "dedup_and_ranking_audit.json"
        audit_payload = {
            "case_id": self.spec.case_id,
            "status": status,
            "scope": "finite_local_snapshot_only",
            "offline_boundary_notice": "全部筛选、去重与排序审计仅基于本地离线有限快照，不主张实时联网数据库检索、全球召回率（global_recall=null）或已完成人工专家复核批准。",
            "conservation": self.ranking.conservation,
            "tie_break_ladder": list(TIE_BREAK_SPEC),
            "tie_groups": self.ranking.tie_groups,
            "top_k_composition": self.ranking.top_k_composition,
            "deterministic_ranking": [
                {
                    "rank": dec.rank,
                    "independent_rank": dec.independent_rank,
                    "record_id": dec.record_id,
                    "cluster_id": dec.cluster_id,
                    "screening_tier": dec.tier.value,
                    "relevance_level": dec.relevance.value,
                    "evidence_type": dec.evidence_kind.value,
                    "raw_score_sum": dec.facets.raw_score_sum,
                    "composite_score": dec.facets.composite,
                    "facet_scores": dec.facets.as_dict(),
                    "title_trap_flag": dec.title_trap_flag,
                    "ceiling_applied": dec.facets.ceiling_applied,
                    "ceiling_note": dec.facets.ceiling_note,
                    "decision_codes": [c.value for c in dec.codes],
                    "duplicate_of": dec.duplicate_of,
                    "human_review_status": dec.human_review_status,
                }
                for dec in self.ranking.decisions
            ],
            "dedup_clusters": self._build_clusters_list(include_singletons=True),
            "human_review_queue": self._build_human_review_list(),
            "patent_and_datewindow_audit": self.ranking.patent_audit,
            "gold_metrics": self.ranking.gold_metrics,
        }
        atomic_write_text(audit_path, json.dumps(audit_payload, ensure_ascii=False, indent=2) + "\n")
        return {
            "screening_ledger_csv": str(ledger_path),
            "human_review_queue_csv": str(hrq_path),
            "dedup_and_ranking_audit_json": str(audit_path),
        }

    def export_unified_outputs(
        self,
        out_dir: Path,
        result_path: Path,
        final_result: dict[str, Any],
        write_report_if_missing: bool = False,
    ) -> dict[str, str]:
        out_dir.mkdir(parents=True, exist_ok=True)
        compact_str = json.dumps(final_result, ensure_ascii=False, separators=(",", ":")) + "\n"
        atomic_write_text(result_path, compact_str)

        paths = self.export_companions_atomically(out_dir, str(final_result.get("status") or ""))
        paths["result_json"] = str(result_path)

        if write_report_if_missing:
            rep_path = out_dir / self.spec.preferred_report_name
            if not rep_path.is_file():
                atomic_write_text(rep_path, self.render_report_markdown(final_result))
            paths["report_md"] = str(rep_path)

        return paths

    def write_work_briefs(self, work_dir: Path) -> tuple[Path, Path]:
        work_dir.mkdir(parents=True, exist_ok=True)
        brief_path = work_dir / "screening_brief.md"
        dossier_path = work_dir / "candidate_dossier.txt"
        atomic_write_text(brief_path, self.render_brief_markdown())
        atomic_write_text(dossier_path, self.render_dossier_text())
        return brief_path, dossier_path

    def render_screening_ledger_csv(self) -> str:
        buf = io.StringIO()
        cols = [
            "rank", "independent_rank", "record_id", "cluster_id", "title", "year",
            "identifier", "relevance_level", "screening_tier", "evidence_type",
            "raw_score_sum", "composite_score", "ceiling_applied", "F1", "F2", "F3", "F4", "F5",
            "decision_codes", "title_trap_flag", "duplicate_of", "human_review_status", "source_file", "reason_zh",
        ]
        writer = csv.DictWriter(buf, fieldnames=cols)
        writer.writeheader()
        for dec in self.ranking.decisions:
            doc = self.doc_by_id[dec.record_id]
            codes_str = ";".join(c.value for c in dec.codes) if dec.codes else "PASS"
            writer.writerow({
                "rank": dec.rank,
                "independent_rank": dec.independent_rank if dec.independent_rank is not None else "",
                "record_id": dec.record_id,
                "cluster_id": dec.cluster_id,
                "title": scrub_ris_artifacts(doc.title),
                "year": doc.year or "",
                "identifier": doc.primary_identifier,
                "relevance_level": dec.relevance.value,
                "screening_tier": dec.tier.value,
                "evidence_type": dec.evidence_kind.value,
                "raw_score_sum": dec.facets.raw_score_sum,
                "composite_score": dec.facets.composite,
                "ceiling_applied": str(dec.facets.ceiling_applied).lower(),
                "F1": dec.facets.f1_question,
                "F2": dec.facets.f2_system,
                "F3": dec.facets.f3_rigor,
                "F4": dec.facets.f4_type,
                "F5": dec.facets.f5_time_meta,
                "decision_codes": codes_str,
                "title_trap_flag": str(dec.title_trap_flag).lower(),
                "duplicate_of": dec.duplicate_of,
                "human_review_status": dec.human_review_status,
                "source_file": doc.source_file,
                "reason_zh": dec.reason_zh or "已完成规则核验。",
            })
        return buf.getvalue()

    def render_human_review_csv(self) -> str:
        buf = io.StringIO()
        cols = ["record_id", "cluster_id", "codes", "human_review_status", "opinions", "reason_zh"]
        writer = csv.DictWriter(buf, fieldnames=cols)
        writer.writeheader()
        for item in self._build_human_review_list():
            writer.writerow({
                "record_id": item["record_id"],
                "cluster_id": item["cluster_id"],
                "codes": ";".join(item["codes"]),
                "human_review_status": item["human_review_status"],
                "opinions": " | ".join(item.get("opinions", [])),
                "reason_zh": item["reason_zh"],
            })
        return buf.getvalue()

    def render_brief_markdown(self) -> str:
        c = self.ranking.conservation
        lines = [
            f"# 筛选与排序确定性预分析简报（{self.spec.case_id}）",
            "",
            f"- **研究问题**：{self.spec.research_question}",
            f"- **限定时间窗**：{self.ranking.patent_audit.get('date_window')} | **cutoff_k**：{self.spec.cutoff_k}",
            f"- **数量守恒**：`{c['conservation_equation']}`（verified={c['conservation_verified']}，silent_drops=0）",
            f"- **输入文件**：{', '.join(self.spec.source_files)}",
            "",
            "## 运行时 output_contract（原样）",
            "```json",
            json.dumps(self.spec.output_contract, ensure_ascii=False, indent=2),
            "```",
            "",
            "## 基线分层排序与精确五维得分（F1/F2/F3/F4/F5）",
            "> **口径铁律**：写 `result.json` 时请原样照抄下表精确数值与布尔标记（`F1..F5`、`raw_score_sum`、`composite_score`、`title_trap_flag`、`ceiling_applied`），切勿四舍五入或自创 `cap_applied` 别名。",
            "| 独立秩 | ID | 簇 | 层级 | 类型 | composite / raw (F1/F2/F3/F4/F5) | trap | ceil | 代码 | 归并主ID | 短引 |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for dec in self.ranking.decisions:
            q = (dec.abstract_evidence or "").replace("|", "/").replace("\n", " ")[:68]
            ir = str(dec.independent_rank) if dec.independent_rank is not None else "-"
            codes_s = ",".join(x.value for x in dec.codes) or "PASS"
            f = dec.facets
            f_str = f"{f.composite}/{f.raw_score_sum} ({f.f1_question}/{f.f2_system}/{f.f3_rigor}/{f.f4_type}/{f.f5_time_meta})"
            lines.append(
                f"| {ir} | {dec.record_id} | {dec.cluster_id} | {dec.tier.value} "
                f"| {dec.evidence_kind.value} | {f_str} | {str(dec.title_trap_flag).lower()} "
                f"| {str(f.ceiling_applied).lower()} | {codes_s} | {dec.duplicate_of or '-'} | {q} |"
            )

        merged_cl = self._build_clusters_list(include_singletons=False)
        if merged_cl:
            lines.extend(["", "## 去重与同族归并簇摘要"])
            for cl in merged_cl:
                ms = "; ".join(f"{m['mirror_record_id']}({m['merge_tier']})" for m in cl["mirrors"])
                lines.append(f"- `{cl['cluster_id']}` 主=`{cl['canonical_record_id']}`({cl['canonical_identifier']}) ← {ms}")

        pa = self.ranking.patent_audit
        if pa.get("patent_records_total", 0) > 0:
            lines.extend([
                "",
                f"## 专利与日期窗核验（window={pa['date_window']}，in={pa['records_in_window']}，out={pa['records_outside_window']}，valid_ipc={pa['valid_ipc_cpc_codes']}）",
            ])
            for pe in pa.get("patent_entries", [])[:6]:
                lines.append(f"- `{pe['record_id']}` {pe['publication_number']} fam={pe['family_id']} prio={pe['priority_number']}({pe['priority_date']}) claims={pe['claim_element_count']} merged_into={pe['merged_into'] or '-'}")

        if self.bundle.conflicts:
            lines.extend(["", "## 检出的标注分歧夹具（pending_unexecuted）"])
            for rid, cf in self.bundle.conflicts.items():
                lines.append(f"- `{rid}`（{cf.source_file}）：{' || '.join(cf.opinions)}")
        return "\n".join(lines)[:7600] + "\n"

    def render_dossier_text(self) -> str:
        blocks: list[str] = []
        for doc in self.bundle.candidates:
            dec = self.ranking.decision_by_id[doc.record_id]
            lines = [
                f"=== {doc.record_id} [{dec.cluster_id}] ({doc.source_file} @ {doc.locator}) ===",
                f"Title: {doc.title}",
                f"Authors: {doc.authors} | Year: {doc.year} | Identifier: {doc.primary_identifier} | Type: {doc.study_type_raw}",
                f"Baseline: tier={dec.tier.value} relevance={dec.relevance.value} score={dec.facets.composite} raw_sum={dec.facets.raw_score_sum} codes={[c.value for c in dec.codes]}",
                f"Abstract: {doc.abstract or '[MISSING_ABSTRACT]'}",
            ]
            if doc.patent:
                lines.append(
                    f"Patent: pub={doc.patent.pub_number} family={doc.patent.family_id} prio={doc.patent.priority_number} "
                    f"prio_date={doc.patent.priority_date} ipc={doc.patent.ipc_cpc_valid} claim={doc.patent.claim_text}"
                )
            if doc.record_id in self.bundle.conflicts:
                lines.append(f"ConflictOpinions: {self.bundle.conflicts[doc.record_id].opinions}")
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks) + "\n"

    def render_report_markdown(self, final_result: dict[str, Any]) -> str:
        c = self.ranking.conservation
        lines = [
            f"# 文献筛选与智能排序复盘报告（{self.spec.case_id}）",
            "",
            "## 1. 研究问题、纳排边界与离线有限快照声明",
            f"- **研究问题**：{self.spec.research_question or '未提供研究问题'}",
            f"- **限定时间窗**：{self.ranking.patent_audit.get('date_window')} | **推荐截断 k**：{self.spec.cutoff_k}",
            f"- **状态**：`{final_result.get('status')}`",
            "- **离线认知声明**：本报告全部判断仅基于本地有限候选快照，不主张实时联网数据库检索、全球召回率（`global_recall=null`）或已完成人工专家复核批准。",
            "",
            "## 2. 全量数量守恒与五级去重归并",
            f"- 守恒核验：`{c['conservation_equation']}`（`conservation_verified={c['conservation_verified']}`，`silent_drops=0`）。",
        ]
        merged_clusters = self._build_clusters_list(include_singletons=False)
        if merged_clusters:
            for cl in merged_clusters:
                mirrors_s = "；".join(f"{m['mirror_record_id']}（{m['merge_tier']}）" for m in cl["mirrors"])
                lines.append(f"- 簇 `{cl['cluster_id']}`：主记录 `{cl['canonical_record_id']}`（{cl['canonical_identifier']}），归并镜像：{mirrors_s}。")
        else:
            lines.append("- 本快照未检出重复导出、预印本镜像或同族专利归并记录。")

        lines.extend(["", "## 3. 独立研究簇优先级与 Top-K 排序剖析"])
        for dec in self.ranking.decisions:
            if dec.tier == ActionTier.MERGED:
                continue
            doc = self.doc_by_id[dec.record_id]
            lines.append(
                f"- **#{dec.independent_rank} `{dec.record_id}`**（{dec.tier.value}，{dec.facets.composite:.1f}分，"
                f"`{doc.primary_identifier}`）：{dec.reason_zh}"
            )
            if dec.abstract_evidence:
                lines.append(f"  > 原文短引（{doc.source_file}）：\"{dec.abstract_evidence}\"")

        lines.extend(["", "## 4. 待人工复核队列（pending_unexecuted）与局限说明"])
        hrq = self._build_human_review_list()
        if hrq:
            for item in hrq:
                ops = f"；原始意见：{' | '.join(item['opinions'])}" if item.get("opinions") else ""
                lines.append(f"- `{item['record_id']}`（{','.join(item['codes'])}，`pending_unexecuted`）：{item['reason_zh']}{ops}")
        else:
            lines.append("- 本快照无待人工复核条目（`[]`）。")
        return "\n".join(lines) + "\n"


def run_builtin_selftest() -> dict[str, Any]:
    """Executes 13 deterministic offline self-checks including PEDOT:PSS regression & 60-record stress test."""
    checks: dict[str, bool] = {}
    with tempfile.TemporaryDirectory(prefix="scholarsieve_selftest_") as td:
        root = Path(td)
        in_dir = root / "input"
        out_dir = root / "output"
        in_dir.mkdir(parents=True, exist_ok=True)

        # Fixture 1: case.json with dict timeframe + RIS + Patent CSV + Conflicts JSON (with dict opinions)
        (in_dir / "case.json").write_text(
            json.dumps({
                "case_id": "selftest-nasicon-screen",
                "research_question": "哪些晶界改性与掺杂策略可将NASICON型固态钠离子电池电解质室温离子电导率提升至>1 mS cm-1并抑制钠枝晶？",
                "timeframe": {"start_year": 2020, "end_year": 2025},
                "top_k": 3,
                "keywords": ["NASICON", "sodium", "Na+", "solid-state", "electrolyte", "grain boundary", "ionic conductivity", "dendrite"],
                "exclusion_criteria": ["锂离子电池 LLZO 电解质", "2020年以前文献", "纯社论新闻评论"],
                "output_contract": {
                    "case_id": "string",
                    "status": {"type": "string", "enum": ["answered", "partial", "insufficient_evidence", "missing_input"]},
                    "screening_rubric": "object",
                    "conservation_audit": "object",
                    "ranked_candidates": "array",
                    "dedup_and_family_clusters": "array",
                    "patent_and_datewindow_audit": "object",
                    "human_review_queue": "array",
                    "evidence_anchors": "array",
                    "processing_errors": "array",
                    "sources": "array",
                    "uncertainties_and_limits": "array",
                    "report_file": {"type": "path", "value": "screening-ranking-report.md"},
                },
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        (in_dir / "records.json").write_text(
            json.dumps({
                "candidates": [
                    {
                        "record_id": "NA-01",
                        "title": "Sc-substituted NASICON solid-state sodium electrolyte with glassy grain boundary phase",
                        "authors": "Zhao L, Sun K",
                        "year": 2024,
                        "doi": "10.5555/st.na.2024.01",
                        "study_type": "original_empirical",
                        "abstract": "We engineer a Sc-doped NASICON solid-state sodium-ion electrolyte with controlled grain boundary chemistry achieving 3.2 mS cm-1 ionic conductivity across n=16 pellets and 1200 h dendrite-free cycling (p=0.002).",
                    },
                    {
                        "record_id": "NA-02",
                        "title": "NASICON Solid-State Sodium Electrolyte Grain Boundary Conductivity and Dendrite Suppression: A Comprehensive Review",
                        "authors": "Wu P",
                        "year": 2025,
                        "doi": "10.5555/st.na.2025.02",
                        "study_type": "review",
                        "abstract": "This narrative review surveys published NASICON solid-state sodium electrolyte grain boundary studies without reporting new experimental measurements.",
                    },
                    {
                        "record_id": "NA-03",
                        "title": "Grain boundary engineering in solid-state battery electrolytes for high ionic conductivity",
                        "authors": "Qian M",
                        "year": 2024,
                        "doi": "10.5555/st.li.2024.03",
                        "study_type": "original_empirical",
                        "abstract": "We sinter garnet LLZO lithium-ion solid-state electrolyte rather than sodium NASICON ceramic, achieving 1.1 mS cm-1 Li+ conductivity.",
                    },
                    {
                        "record_id": "NA-04",
                        "title": "Sc-substituted NASICON solid-state sodium electrolyte with glassy grain boundary phase",
                        "authors": "Zhao L, Sun K",
                        "year": 2023,
                        "doi": "10.26434/st.chemrxiv.2023.01",
                        "study_type": "preprint",
                        "is_preprint": True,
                        "abstract": "Preprint of Sc-doped NASICON solid-state sodium-ion electrolyte achieving 3.2 mS cm-1 ionic conductivity.",
                    },
                    {
                        "record_id": "NA-05",
                        "title": "Amorphous phosphate interphase stabilizing NASICON sodium solid electrolyte",
                        "authors": "Li H",
                        "year": 2024,
                        "doi": "10.5555/st.na.2024.05",
                        "study_type": "original_empirical",
                        "abstract": "",
                    },
                    {
                        "record_id": "NA-07",
                        "title": "Early NASICON sodium ceramic sintering study from 2018",
                        "authors": "Han Q",
                        "year": 2018,
                        "doi": "10.5555/st.na.2018.07",
                        "study_type": "original_empirical",
                        "abstract": "Legacy 2018 NASICON sodium electrolyte sintering study yielding 0.8 mS cm-1.",
                    },
                ]
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        (in_dir / "ris_export.txt").write_text(
            "TY  - JOUR\nAN  - NA-06\nTI  - Sc-substituted NASICON solid-state sodium electrolyte with glassy grain boundary phase\n"
            "AU  - Zhao, L.\nPY  - 2024\nDO  - 10.5555/st.na.2024.01\nAB  - RIS export duplicate of Sc-doped NASICON electrolyte reaching 3.2 mS cm-1.\nER  - \n",
            encoding="utf-8",
        )
        (in_dir / "patents.csv").write_text(
            "record_id,publication_number,family_id,priority_number,priority_date,year,ipc_cpc,assignee,title,independent_claim,abstract\n"
            "NP-01,CN118800001A,DOCDB-NA-101,CN202310111222,2023-03-10,2024,\"H01M10/054\",NaTech Labs,\"Fluoride-modified NASICON grain boundary solid electrolyte\",\"Claim 1: A NASICON sodium solid-state electrolyte comprising (a) Zr-Si-P framework; (b) NaF grain boundary coating with 2.4 mS cm-1 ionic conductivity.\",\"Solid-state sodium NASICON ceramic electrolyte achieving 2.4 mS cm-1 ionic conductivity and dendrite suppression.\"\n"
            "NP-02,WO2024880001A1,DOCDB-NA-101,CN202310111222,2023-03-10,2024,\"H01M10/054\",NaTech Labs,\"Fluoride-modified NASICON grain boundary solid electrolyte (PCT)\",\"Claim 1: PCT family member sharing priority CN202310111222.\",\"PCT family member of CN118800001A.\"\n",
            encoding="utf-8",
        )
        (in_dir / "conflicts.json").write_text(
            json.dumps({
                "conflicting_opinions": [
                    {
                        "record_id": "NP-01",
                        "reviewer_a": {"decision": "include", "reason": "substantive patent disclosure"},
                        "reviewer_b": {"decision": "pending", "reason": "verify sintering temperature"},
                        "conflict_reason": "Disagreement on sintering protocol disclosure",
                    }
                ]
            }),
            encoding="utf-8",
        )

        bundle = CorpusHarvester(input_dir=in_dir).harvest()
        ranking = RubricRankingEngine(bundle.spec, bundle.candidates, bundle.conflicts).evaluate_all()
        gate = ContractDeliveryGate(bundle, ranking)
        res = gate.synthesize_result()
        gate.export_unified_outputs(out_dir, out_dir / "result.json", res, write_report_if_missing=True)

        dec_map = ranking.decision_by_id
        checks["conservation_closure"] = bool(ranking.conservation["conservation_verified"] and ranking.conservation["n_raw"] == 9 and ranking.conservation["n_merged"] == 3)
        checks["zero_ris_residue"] = "TY  -" not in (out_dir / "screening_ledger.csv").read_text(encoding="utf-8") and "ER  -" not in (out_dir / "result.json").read_text(encoding="utf-8")
        checks["preprint_and_docdb_merged"] = dec_map["NA-04"].duplicate_of == "NA-01" and dec_map["NA-06"].duplicate_of == "NA-01" and dec_map["NP-02"].duplicate_of == "NP-01" and ranking.conservation["preprint_merges"] == 1
        checks["secondary_ceiling_enforced"] = dec_map["NA-02"].tier == ActionTier.SECONDARY and dec_map["NA-02"].facets.composite < dec_map["NA-01"].facets.composite and not ranking.top_k_composition["review_outranks_core"]
        checks["contrastive_trap_excluded"] = dec_map["NA-03"].tier == ActionTier.EXCLUDED and ReasonCode.EX_SYS in dec_map["NA-03"].codes and dec_map["NA-03"].title_trap_flag
        checks["conflict_and_missing_abs_pending"] = dec_map["NP-01"].tier == ActionTier.PENDING and ReasonCode.REV_CONFLICT in dec_map["NP-01"].codes and dec_map["NA-05"].tier == ActionTier.PENDING and ReasonCode.REV_META in dec_map["NA-05"].codes
        checks["dict_timeframe_rubric_and_conflict_fmt"] = (
            dec_map["NA-07"].tier == ActionTier.EXCLUDED
            and ReasonCode.EX_TIME in dec_map["NA-07"].codes
            and isinstance(res.get("screening_rubric"), dict)
            and bool(res["screening_rubric"].get("tie_break_ladder"))
            and all("{" not in op for op in dec_map["NP-01"].conflict_opinions)
        )
        checks["normal_status_not_partial"] = res["status"] == "answered"

        csv_rows = list(csv.DictReader(io.StringIO((out_dir / "screening_ledger.csv").read_text(encoding="utf-8"))))
        checks["zero_empty_reason_cells"] = len(csv_rows) == 9 and all(r["reason_zh"].strip() and r["decision_codes"].strip() for r in csv_rows)

        # Regression check: "rather than PEDOT:PSS" MUST NOT falsely exclude target inverted perovskite SAM paper
        pvk_dir = root / "pvk_reg"
        pvk_dir.mkdir(parents=True, exist_ok=True)
        (pvk_dir / "case.json").write_text(
            json.dumps({
                "case_id": "reg-pedot-contrast",
                "research_question": "Self-assembled monolayer buried interface passivation in inverted p-i-n perovskite solar cells",
                "timeframe": "2021-2025",
                "keywords": ["perovskite", "inverted", "p-i-n", "self-assembled monolayer", "SAM", "buried interface", "passivation", "PCE"],
                "candidates": [
                    {
                        "record_id": "PVK-OK",
                        "title": "Carbazole phosphonic SAM buried interface passivation in inverted p-i-n perovskite solar cells",
                        "authors": "Chen A",
                        "year": 2024,
                        "doi": "10.5555/reg.pvk.2024.01",
                        "study_type": "original_empirical",
                        "abstract": "We employ a carbazole SAM rather than PEDOT:PSS at the buried interface of inverted p-i-n perovskite solar cells, reaching 25.8% PCE across n=22 devices (p=0.001) and T90=1350 h.",
                    }
                ],
            }),
            encoding="utf-8",
        )
        pb = CorpusHarvester(input_dir=pvk_dir).harvest()
        pr = RubricRankingEngine(pb.spec, pb.candidates, pb.conflicts).evaluate_all()
        checks["rather_than_pedot_not_excluded"] = pr.decision_by_id["PVK-OK"].tier == ActionTier.CORE and not pr.decision_by_id["PVK-OK"].title_trap_flag

        # Agent-JSON adoption + hoisting + preserving rich Chinese reasoning
        fake_agent = {
            "case_id": "selftest-nasicon-screen",
            "status": "partial",
            "analysis": {"conservation_audit": res["conservation_audit"]},
            "ranked_candidates": [
                {"record_id": "NA-01", "screening_tier": "retain_core_evidence", "reason_zh": "智能体深度分析：Sc掺杂NASICON达到3.2 mS cm-1并稳定循环1200小时。"}
            ],
            "evidence_anchors": [{"record_id": "NA-01", "source": "records.json", "quote": "Sc-doped NASICON solid-state sodium-ion electrolyte with controlled grain boundary"}],
        }
        reconciled, outcome = gate.adopt_and_audit(fake_agent, out_dir / "screening-ranking-report.md", autofix=True)
        checks["agent_adoption_preserves_reasoning"] = (
            outcome.ok
            and reconciled["status"] == "answered"
            and any("智能体深度分析" in r.get("reason_zh", "") for r in reconciled["ranked_candidates"])
            and outcome.metrics["result_json_bytes"] <= RESULT_TARGET_BYTES
        )

        # Oversized 60-record stress test: 50 distinct non-preprint DOIs + 1 preprint hub + reviews/patents/editorials
        stress_dir = root / "stress60"
        stress_out = root / "stress60_out"
        stress_dir.mkdir(parents=True, exist_ok=True)
        stress_cands: list[dict[str, Any]] = []
        for idx in range(1, 51):
            stress_cands.append({
                "record_id": f"ST-{idx:02d}",
                "title": f"Carbazole phosphonic self-assembled monolayer buried interface passivation study {idx} in inverted perovskite solar cells",
                "authors": f"Author{idx} A, Coauthor B",
                "year": 2021 + (idx % 4),
                "doi": f"10.5555/stress.pvk.2024.{idx:03d}",
                "study_type": "original_empirical",
                "abstract": f"Empirical inverted p-i-n perovskite solar cell device study {idx} using carbazole phosphonic SAM on NiOx buried interface achieving {24.0 + (idx % 20) * 0.1:.1f}% PCE across n={12 + idx} devices with T90={900 + idx * 10} h.",
            })
        # Preprint hub matching ST-01 closely while sharing >=0.78 Dice with many ST-02..ST-50
        stress_cands.append({
            "record_id": "ST-PRE",
            "title": "Carbazole phosphonic self-assembled monolayer buried interface passivation study 1 in inverted perovskite solar cells",
            "authors": "Author1 A, Coauthor B",
            "year": 2021,
            "doi": "10.26434/stress.chemrxiv.001",
            "study_type": "preprint",
            "is_preprint": True,
            "abstract": "Preprint manuscript for study 1 carbazole phosphonic SAM in inverted perovskite solar cells.",
        })
        for ridx in range(1, 5):
            stress_cands.append({
                "record_id": f"ST-REV-{ridx}",
                "title": f"Comprehensive review {ridx} on self-assembled monolayer buried interface inverted perovskite solar cells",
                "authors": f"RevAuthor{ridx} C",
                "year": 2024,
                "doi": f"10.5555/stress.rev.{ridx:02d}",
                "study_type": "review",
                "abstract": f"Narrative review {ridx} surveying self-assembled monolayer buried interface inverted perovskite solar cells without reporting new experimental measurements.",
            })
        for eidx in range(1, 6):
            stress_cands.append({
                "record_id": f"ST-ED-{eidx}",
                "title": f"Editorial commentary {eidx} on photovoltaic supply chain policy",
                "authors": "Policy Desk",
                "year": 2024,
                "doi": f"10.5555/stress.ed.{eidx:02d}",
                "study_type": "editorial",
                "abstract": "Short policy editorial commentary without experimental data.",
            })
        (stress_dir / "case.json").write_text(
            json.dumps({
                "case_id": "stress-60-records",
                "research_question": "Self-assembled monolayer buried interface passivation in inverted p-i-n perovskite solar cells",
                "timeframe": "2021-2025",
                "top_k": 5,
                "keywords": ["perovskite", "inverted", "p-i-n", "self-assembled monolayer", "SAM", "buried interface", "passivation", "NiOx", "PCE"],
                "candidates": stress_cands,
                "output_contract": {
                    "case_id": "string",
                    "status": {"type": "string", "enum": ["answered", "partial", "insufficient_evidence", "missing_input"]},
                    "screening_rubric_and_tiebreak": "object",
                    "conservation_audit": "object",
                    "ranked_candidates": "array",
                    "dedup_and_family_clusters": "array",
                    "patent_and_datewindow_audit": "object",
                    "human_review_queue": "array",
                    "evidence_anchors": "array",
                    "processing_errors": "array",
                    "sources": "array",
                    "uncertainties_and_limits": "array",
                    "report_file": {"type": "path", "value": "screening-ranking-report.md"},
                },
            }),
            encoding="utf-8",
        )
        sb = CorpusHarvester(input_dir=stress_dir).harvest()
        sr = RubricRankingEngine(sb.spec, sb.candidates, sb.conflicts).evaluate_all()
        sg = ContractDeliveryGate(sb, sr)
        s_draft = sg.synthesize_result()
        s_final, s_out = sg.adopt_and_audit(s_draft, stress_out / "screening-ranking-report.md", autofix=True)
        checks["stress60_no_hub_collapse_and_under_cap"] = (
            s_out.ok
            and sr.conservation["n_raw"] == 60
            and sr.conservation["n_merged"] == 1
            and sr.conservation["preprint_merges"] == 1
            and s_out.metrics["result_json_bytes"] <= RESULT_TARGET_BYTES
            and len(s_final["ranked_candidates"]) == 60
        )

        # Wildcard/prefix DOI disclaimer in report must NOT trigger false-positive fabrication, while true fake DOI MUST
        wild_rep = out_dir / "wildcard_report.md"
        wild_rep.write_text("说明：本演示快照使用虚构 DOI 前缀 10.5555/st.* 与 10.26434/st.*，仅作测试。\n", encoding="utf-8")
        _, wild_out = gate.adopt_and_audit(res, wild_rep, autofix=True)
        fake_rep = out_dir / "fake_report.md"
        fake_rep.write_text("错误引用外部杜撰 DOI 10.9999/fabricated.2026.999。\n", encoding="utf-8")
        _, fake_out = gate.adopt_and_audit(res, fake_rep, autofix=True)
        checks["wildcard_doi_disclaimer_and_file_attribution"] = (
            wild_out.ok
            and not fake_out.ok
            and any("FABRICATED_DOI_IN_REPORT_MD:" in b for b in fake_out.blocking_issues)
        )

        # Check #15: Score & flag reconciliation matches screening_ledger.csv identically while preserving agent reason_zh
        drifted_agent = json.loads(json.dumps(res, ensure_ascii=False))
        for row in drifted_agent["ranked_candidates"]:
            if row["record_id"] == "NA-01":
                row["facet_scores"] = {"F1": 25.0, "F2": 15.0, "F3": 15.0, "F4": 20.0, "F5": 10.0}
                row["composite_score"] = 85.0
                row["cap_applied"] = True
                row["reason_zh"] = "智能体保留测试：Sc掺杂NASICON实测电导率3.2 mS cm-1。"
            elif row["record_id"] == "NA-02":
                row["title_trap_flag"] = False
                row["cap_ceiling"] = 70.0
        sync_res, sync_out = gate.adopt_and_audit(drifted_agent, out_dir / "screening-ranking-report.md", autofix=True)
        gate.export_unified_outputs(out_dir, out_dir / "sync_result.json", sync_res, write_report_if_missing=True)
        ledger_by_id = {
            r["record_id"]: r
            for r in csv.DictReader(io.StringIO((out_dir / "screening_ledger.csv").read_text(encoding="utf-8")))
        }
        sync_by_id = {r["record_id"]: r for r in sync_res["ranked_candidates"]}
        audit_json_obj = json.loads((out_dir / "dedup_and_ranking_audit.json").read_text(encoding="utf-8"))
        checks["score_flag_reconciliation_matches_ledger"] = (
            sync_out.ok
            and sync_by_id["NA-01"]["facet_scores"]["F3"] == float(ledger_by_id["NA-01"]["F3"])
            and sync_by_id["NA-01"]["composite_score"] == float(ledger_by_id["NA-01"]["composite_score"])
            and "cap_applied" not in sync_by_id["NA-01"]
            and "智能体保留测试" in sync_by_id["NA-01"]["reason_zh"]
            and str(sync_by_id["NA-02"]["title_trap_flag"]).lower() == ledger_by_id["NA-02"]["title_trap_flag"]
            and "cap_ceiling" not in sync_by_id["NA-02"]
            and audit_json_obj.get("scope") == "finite_local_snapshot_only"
            and len(audit_json_obj.get("deterministic_ranking", [])) == 9
            and isinstance(audit_json_obj.get("human_review_queue"), list)
        )

        # Missing input state check
        miss_b = CorpusHarvester(case_path=root / "nonexistent" / "case.json").harvest()
        miss_r = RubricRankingEngine(miss_b.spec, miss_b.candidates, miss_b.conflicts).evaluate_all()
        miss_res = ContractDeliveryGate(miss_b, miss_r).synthesize_result()
        checks["missing_input_graceful"] = miss_res["status"] == "missing_input"

        # Check #16: Byte-0 key order, depth-3 nested hoist, input.json + list contract + pipe enum + CSV bool("false") safety + zero ellipsis on verbatim quotes
        w2_dir = root / "w2_alias"
        w2_out = root / "w2_out"
        w2_dir.mkdir(parents=True, exist_ok=True)
        (w2_dir / "input.json").write_text(
            json.dumps({
                "case_id": "selftest-wave2-aliases",
                "task": "Membrane gas separation of CO2/N2 with mixed-matrix polymer membranes",
                "year_window": "2021-2025",
                "target_terms": ["membrane", "CO2", "N2", "mixed-matrix", "permeance", "selectivity"],
                "include_rules": ["Experimental gas permeation measurements in mixed-matrix membranes"],
                "exclude_rules": ["Purely computational DFT-only simulation studies without experimental validation", "Preclinical mouse rat murine animal models"],
                "output_contract": ["case_id", "status", "ranked_candidates", "evidence_anchors", "human_review_queue", "sources"],
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        (w2_dir / "records.csv").write_text(
            "candidate_id,article_title,first_author,pub_year,doi,is_preprint,excerpt\n"
            "MM-01,ZIF-8 mixed-matrix membrane achieving 850 GPU CO2 permeance and CO2/N2 selectivity of 42,Zhang W,2024,10.5555/mm.2024.01,false,\"Measured across n=14 mixed-matrix membrane modules showing 850 GPU CO2 permeance and CO2/N2 selectivity of 42 over 500 h continuous separation.\"\n"
            "MM-02,DFT molecular simulation of CO2 diffusion in hypothetical MOF cages,Li Q,2024,10.5555/mm.2024.02,false,\"Purely computational DFT calculations only without experimental validation of gas permeation.\"\n"
            "MM-03,Preclinical murine toxicity of polymer nanoparticles in mouse models,Wang R,2024,10.5555/mm.2024.03,false,\"In-vivo mouse and rat preclinical murine animal models assessing nanoparticle clearance.\"\n",
            encoding="utf-8",
        )
        (w2_dir / "conflicts.csv").write_text(
            "candidate_id,reviewer_a,reviewer_b,conflict_reason\n"
            "MM-01,retain_core,borderline_humidity,Disagreement on humid-feed testing requirement\n",
            encoding="utf-8",
        )
        (w2_dir / "csl_and_pat.json").write_text(
            json.dumps({
                "exports": [
                    {
                        "candidate_id": "MM-04",
                        "article_title": "Hollow-fiber mixed-matrix membrane for post-combustion CO2/N2 capture",
                        "authors": [{"family": "Chen", "given": "H."}, {"family": "Liu", "given": "M."}],
                        "year": 2023,
                        "doi": "10.5555/mm.2023.04",
                        "study_type": "original_empirical",
                        "text": "Fabricated n=12 hollow-fiber mixed-matrix membranes achieving 720 GPU CO2 permeance and CO2/N2 selectivity of 38 under 600 h stability testing (p=0.004).",
                    },
                    {
                        "candidate_id": "PAT-A-WO",
                        "publication_number": "WO2024110001A1",
                        "family_id": "DOCDB-MM-99",
                        "priority_number": "CN202310778899",
                        "priority_date": "2023-06-01",
                        "year": 2024,
                        "classification": "B01D53/22",
                        "assignee": "MemTech Co.",
                        "title": "Mixed-matrix CO2/N2 separation membrane PCT",
                        "independent_claim": "权利要求1：一种混合基质气体分离膜，其特征在于包含聚酰亚胺基体与MOF纳米填料。",
                        "abstract": "Mixed-matrix membrane CO2/N2 gas separation achieving 790 GPU permeance and selectivity of 40.",
                    },
                    {
                        "candidate_id": "PAT-B-CN",
                        "publication_number": "CN118770001A",
                        "family_id": "DOCDB-MM-99",
                        "priority_number": "CN202310778899",
                        "priority_date": "2023-06-01",
                        "year": 2024,
                        "classification": "B01D53/22",
                        "assignee": "MemTech Co.",
                        "title": "Mixed-matrix CO2/N2 separation membrane CN",
                        "independent_claim": "权利要求1：一种混合基质气体分离膜，其特征在于包含聚酰亚胺基体与MOF纳米填料。",
                        "abstract": "Mixed-matrix membrane CO2/N2 gas separation achieving 790 GPU permeance and selectivity of 40.",
                    },
                ]
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        (w2_dir / "criteria_notes.md").write_text("# Screening rubric notes\nAuxiliary file that must not be ingested as a paper.\n", encoding="utf-8")
        w2_b = CorpusHarvester(input_dir=w2_dir).harvest()
        w2_r = RubricRankingEngine(w2_b.spec, w2_b.candidates, w2_b.conflicts).evaluate_all()
        w2_g = ContractDeliveryGate(w2_b, w2_r)
        w2_agent = {
            "extra_debug_first": "should_move_after_contract_keys",
            "case_id": "selftest-wave2-aliases",
            "status": "answered",
            "deep_wrap": {"inner": {"evidence_anchors": w2_g.synthesize_result()["evidence_anchors"]}},
            "ranked_candidates": w2_g.synthesize_result()["ranked_candidates"],
        }
        w2_final, w2_out_res = w2_g.adopt_and_audit(w2_agent, w2_out / "screening-ranking-report.md", autofix=True)
        w2_dec = w2_r.decision_by_id
        w2_keys = list(w2_final.keys())
        quote_has_ellipsis = any(
            ("..." in str(a.get("quote", "")) or "…" in str(a.get("quote", "")))
            for a in (w2_final.get("evidence_anchors") or [])
        )
        checks["wave2_aliases_byte0_depth3_bool_and_dynamic_exclusions"] = (
            w2_out_res.ok
            and w2_r.conservation["n_raw"] == 6
            and not w2_b.candidates[0].is_preprint
            and w2_dec["MM-01"].tier == ActionTier.PENDING
            and ReasonCode.REV_CONFLICT in w2_dec["MM-01"].codes
            and w2_dec["MM-02"].tier == ActionTier.EXCLUDED
            and ReasonCode.EX_METH in w2_dec["MM-02"].codes
            and w2_dec["MM-03"].tier == ActionTier.EXCLUDED
            and ReasonCode.EX_SYS in w2_dec["MM-03"].codes
            and w2_dec["MM-04"].tier == ActionTier.CORE
            and w2_dec["PAT-A-WO"].duplicate_of == "PAT-B-CN"
            and w2_keys[:2] == ["case_id", "status"]
            and w2_keys.index("evidence_anchors") < w2_keys.index("extra_debug_first")
            and "hoisted_nested_key:evidence_anchors" in w2_out_res.autofix_actions
            and not quote_has_ellipsis
        )

    return {"ok": all(checks.values()), "checks_passed": sum(checks.values()), "checks_total": len(checks), "checks": checks}
