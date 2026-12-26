"""Adversarial self-test suite and three-state smoke fallback handler."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from .guard import RESULT_BYTE_CEILING, finalize_deliverables
from .readers import ingest_snapshot
from .scorer import build_preanalysis


def write_degraded_result(out_json: Path, case_obj: dict[str, Any], status: str, note_zh: str) -> dict[str, Any]:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    contract = case_obj.get("output_contract") if isinstance(case_obj.get("output_contract"), dict) else {}
    payload: dict[str, Any] = {
        "case_id": str(case_obj.get("case_id") or "unspecified-case"),
        "status": status,
        "summary": note_zh,
        "sources": [],
        "uncertainties_and_limits": [
            {
                "kind": status,
                "detail_zh": note_zh,
            }
        ],
    }
    for k, spec in contract.items():
        if k in payload:
            continue
        if isinstance(spec, dict):
            t = str(spec.get("type") or "")
            if t == "path" and spec.get("value"):
                payload[k] = str(spec["value"])
                (out_json.parent / str(spec["value"])).write_text(f"# 降级状态报告\n\n{note_zh}\n", encoding="utf-8")
            elif t == "array":
                payload[k] = []
            elif t == "object":
                payload[k] = {"note_zh": note_zh}
            else:
                payload[k] = note_zh
        elif spec == "array":
            payload[k] = []
        elif spec == "object":
            payload[k] = {"note_zh": note_zh}
        else:
            payload[k] = note_zh
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def handle_case_smoke(case_path: Path, out_json: Path) -> dict[str, Any]:
    if not case_path.is_file():
        return write_degraded_result(
            out_json,
            {},
            "missing_input",
            f"输入契约文件缺失（{case_path.name}），已输出零虚构降级结果。",
        )
    try:
        case_obj = json.loads(case_path.read_text(encoding="utf-8-sig"))
        if not isinstance(case_obj, dict) or not case_obj:
            return write_degraded_result(
                out_json,
                {},
                "insufficient_evidence",
                "输入 case.json 为空对象，无法执行候选文献筛选，已诚实降级。",
            )
    except Exception:
        return write_degraded_result(
            out_json,
            {},
            "insufficient_evidence",
            "输入 case.json 无法解析为有效 JSON，已诚实降级。",
        )

    bundle = ingest_snapshot(case_path.parent)
    if not bundle.items:
        return write_degraded_result(
            out_json,
            case_obj,
            "insufficient_evidence",
            "输入目录未发现候选文献或专利记录，零补造。",
        )

    with tempfile.TemporaryDirectory(prefix="citesieve_smoke_") as td:
        tdp = Path(td)
        prep = build_preanalysis(bundle, tdp / "work", out_json.parent)
        return write_degraded_result(
            out_json,
            case_obj,
            "answered",
            f"已完成 {prep['n_raw']} 条候选记录离线预分析（规范={prep['n_canonical']}，归并={prep['n_merged']}）。",
        )


def _sample_case_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "samples" / "petase_enzyme_case"


def run_selftest_suite() -> dict[str, Any]:
    results: list[tuple[str, bool, str]] = []
    sample_dir = _sample_case_dir()

    def _record(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, bool(ok), detail))

    with tempfile.TemporaryDirectory(prefix="citesieve_st_") as td:
        root = Path(td)
        w1, o1 = root / "w1", root / "o1"

        # T1: Full PETase multi-format ingestion + conservation + dedup
        bundle = ingest_snapshot(sample_dir)
        prep = build_preanalysis(bundle, w1, o1)
        audit_snap = json.loads((o1 / "sieve_audit_snapshot.json").read_text(encoding="utf-8"))
        _record(
            "T01_multiformat_conservation",
            prep["n_raw"] == 14
            and prep["n_merged"] == 3
            and prep["n_canonical"] == 11
            and audit_snap["conservation"]["equation_1_ok"]
            and audit_snap["conservation"]["equation_2_ok"],
            f"raw={prep['n_raw']} merged={prep['n_merged']} canon={prep['n_canonical']}",
        )

        # T2: Anti-title-trap & EX-SYS/EX-TIME/EX-TYPE/REV-CONFLICT/REV-META separation
        code_counts = audit_snap["decision_code_counts"]
        top_ids = audit_snap["top_k_audit"]["top_k_ids"]
        _record(
            "T02_anti_title_trap_and_exclusion_codes",
            (not audit_snap["top_k_audit"]["review_ahead_of_core"])
            and audit_snap["top_k_audit"]["core_evidence_in_top_k"] == 5
            and "ENZ-06" not in top_ids
            and "ENZ-05" not in top_ids
            and code_counts.get("EX-SYS", 0) == 1
            and code_counts.get("EX-TIME", 0) == 1
            and code_counts.get("EX-TYPE", 0) == 1
            and code_counts.get("REV-CONFLICT", 0) == 1
            and code_counts.get("REV-META", 0) == 1,
            f"top_k={top_ids} codes={code_counts}",
        )

        # T3: DOCDB patent family & IPC/CPC validation
        pat_au = audit_snap["patent_and_datewindow_audit"]
        _record(
            "T03_patent_ipc_and_docdb_family",
            pat_au["patent_count"] == 2
            and "C12N9/18" in pat_au["valid_ipc_cpc"]
            and any("PAT-ENZ-01" in f["members"] and "PAT-ENZ-02" in f["members"] for f in pat_au["families"]),
            f"patents={pat_au['patent_count']} ipc={pat_au['valid_ipc_cpc']}",
        )

        # T4: Stage-1 never writes or overwrites ranking.json
        rk_sentinel = o1 / "ranking.json"
        rk_sentinel.write_text('{"produced_by":"agent_custom","status":"final","order":["ENZ-01"]}\n', encoding="utf-8")
        build_preanalysis(bundle, w1, o1)
        _record(
            "T04_never_overwrite_ranking_json",
            "agent_custom" in rk_sentinel.read_text(encoding="utf-8"),
            "ranking.json preserved untouched",
        )

        # T5: Stage-3 finalize hoisting, status alignment, honest empty processing_errors, Chinese-punct DOI safe
        (o1 / "screening-ranking-report.md").write_text(
            "# 筛选报告\n\n预印本（10.1101/2023.11.04.555101），与正式版归并；本分析仅基于本地有限快照，不主张实时联网检索、全球召回或已完成人工复核。\n",
            encoding="utf-8",
        )
        all_ids = [it.record_id for it in bundle.items]
        good_res = {
            "case_id": "wrong-id-to-fix",
            "status": "complete",
            "nested_box": {
                "screening_rubric_and_tiebreak": {"weights": {"F1": 30, "F2": 20, "F3": 20, "F4": 20, "F5": 10}},
                "conservation_audit": audit_snap["conservation"],
            },
            "ranked_candidates": [{"record_id": rid, "note": "已归档"} for rid in all_ids],
            "dedup_and_family_clusters": audit_snap["clusters"],
            "patent_and_datewindow_audit": pat_au,
            "human_review_queue": [{"record_id": "ENZ-04", "human_review_status": "pending_unexecuted"}],
            "evidence_anchors": [
                {
                    "record_id": "ENZ-01",
                    "source": "literature_batch.jsonl",
                    "locator": "line:1",
                    "quote": "ThermoPET-5M achieves Tm = 74.2 C and 92.4% depolymerization of 28% crystalline PET film at 60 C",
                }
            ],
            "processing_errors": [],
            "sources": bundle.source_files,
            "uncertainties_and_limits": [
                {"kind": "finite_snapshot_boundary", "detail_zh": "仅基于本地有限快照，不主张实时数据库检索、全球召回或已完成人工复核。"}
            ],
            "report_file": "screening-ranking-report.md",
        }
        (o1 / "result.json").write_text(json.dumps(good_res, ensure_ascii=False, indent=2), encoding="utf-8")
        rep_ok = finalize_deliverables(sample_dir, w1, o1, autofix=True)
        _record(
            "T05_finalize_hoist_status_empty_array",
            rep_ok.ok
            and rep_ok.status == "answered"
            and "processing_errors" in rep_ok.preserved_empty_arrays
            and "hoist_root_key:conservation_audit" in rep_ok.autofix_actions
            and (o1 / "human_review_queue.csv").is_file(),
            f"ok={rep_ok.ok} status={rep_ok.status} actions={rep_ok.autofix_actions}",
        )

        # T6: Fabricated DOI & patent blocker
        bad_fab = dict(good_res)
        bad_fab["uncertainties_and_limits"] = [{"detail": "Compared against 10.9999/fake.doi.2026 and US99887766A1"}]
        (o1 / "result.json").write_text(json.dumps(bad_fab, ensure_ascii=False), encoding="utf-8")
        rep_fab = finalize_deliverables(sample_dir, w1, o1, autofix=True)
        _record(
            "T06_block_fabricated_doi_and_patent",
            (not rep_fab.ok) and len(rep_fab.fabricated_ids) >= 2,
            f"fab={rep_fab.fabricated_ids}",
        )

        # T7: Negation-aware offline honesty firewall
        bad_hon = dict(good_res)
        bad_hon["uncertainties_and_limits"] = [{"detail": "已实时检索 PubMed 并实现全网召回，人工专家已完成复核并批准。"}]
        (o1 / "result.json").write_text(json.dumps(bad_hon, ensure_ascii=False), encoding="utf-8")
        rep_hon = finalize_deliverables(sample_dir, w1, o1, autofix=True)
        _record(
            "T07_offline_honesty_firewall",
            (not rep_hon.ok) and len(rep_hon.honesty_hits) >= 2,
            f"hits={rep_hon.honesty_hits}",
        )

        # T8: Quote-safe >22,528B compaction preserves verbatim quote intact
        big_res = dict(good_res)
        big_res["ranked_candidates"] = [
            {
                "record_id": rid,
                "rationale_zh": "详尽中文筛选剖析论述" * 180,
                "quote": "ThermoPET-5M achieves Tm = 74.2 C and 92.4% depolymerization of 28% crystalline PET film at 60 C",
            }
            for rid in all_ids
        ]
        (o1 / "result.json").write_text(json.dumps(big_res, ensure_ascii=False, indent=2), encoding="utf-8")
        rep_big = finalize_deliverables(sample_dir, w1, o1, autofix=True)
        compacted = json.loads((o1 / "result.json").read_text(encoding="utf-8"))
        _record(
            "T08_quote_safe_compaction_under_22kib",
            rep_big.ok
            and rep_big.result_bytes <= RESULT_BYTE_CEILING
            and compacted["ranked_candidates"][0]["quote"]
            == "ThermoPET-5M achieves Tm = 74.2 C and 92.4% depolymerization of 28% crystalline PET film at 60 C",
            f"bytes={rep_big.result_bytes}",
        )

        # T9: Missing candidate omission detection
        omit_res = dict(good_res)
        omit_res["ranked_candidates"] = [{"record_id": "ENZ-01"}]
        omit_res["dedup_and_family_clusters"] = []
        omit_res["patent_and_datewindow_audit"] = {}
        (o1 / "result.json").write_text(json.dumps(omit_res, ensure_ascii=False), encoding="utf-8")
        rep_omit = finalize_deliverables(sample_dir, w1, o1, autofix=True)
        _record("T09_detect_omitted_candidates", not rep_omit.ok, f"issues={rep_omit.blocking_issues}")

        # T10: Unmatched fabricated quote detection (without false flagging rationale)
        bad_q = dict(good_res)
        bad_q["evidence_anchors"] = [{"record_id": "ENZ-01", "quote": "This sentence never existed anywhere in the input corpus xyz123."}]
        (o1 / "result.json").write_text(json.dumps(bad_q, ensure_ascii=False), encoding="utf-8")
        rep_q = finalize_deliverables(sample_dir, w1, o1, autofix=True)
        _record("T10_block_ungrounded_quote", (not rep_q.ok) and rep_q.quote_stats["unmatched"] == 1, f"qstats={rep_q.quote_stats}")

        # T11: Missing & empty 3-state degradation
        m_out = root / "missing_out" / "result.json"
        e_dir = root / "empty_in"
        e_dir.mkdir()
        (e_dir / "case.json").write_text("{}\n", encoding="utf-8")
        e_out = root / "empty_out" / "result.json"
        r_miss = handle_case_smoke(root / "no_such" / "case.json", m_out)
        r_empty = handle_case_smoke(e_dir / "case.json", e_out)
        _record(
            "T11_three_state_missing_and_empty",
            r_miss["status"] == "missing_input" and r_empty["status"] == "insufficient_evidence",
            f"miss={r_miss['status']} empty={r_empty['status']}",
        )

        # T12: Frozen reference set Precision@k / Recall@k / NDCG@k audit
        ref_dir = root / "ref_case"
        ref_dir.mkdir()
        (ref_dir / "case.json").write_text(
            json.dumps(
                {
                    "case_id": "ref-test",
                    "research_question": "PETase thermostability",
                    "top_k": 2,
                    "reference_set": ["10.5555/synth.pet.2024.101", "10.5555/synth.unreturned.999"],
                }
            ),
            encoding="utf-8",
        )
        (ref_dir / "items.json").write_text(
            json.dumps(
                {
                    "candidates": [
                        {
                            "record_id": "R1",
                            "title": "PETase thermostability mutant",
                            "abstract": "Engineered PETase mutant with Tm = 75 C and 90% PET depolymerization across n=6 assays.",
                            "year": 2024,
                            "doi": "10.5555/synth.pet.2024.101",
                            "study_type": "original_empirical",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        rb = ingest_snapshot(ref_dir)
        build_preanalysis(rb, root / "rw", root / "ro")
        ra = json.loads((root / "ro" / "sieve_audit_snapshot.json").read_text(encoding="utf-8"))["reference_coverage_audit"]
        _record(
            "T12_frozen_reference_coverage_and_omission",
            ra["coverage"] == 0.5 and len(ra["omissions"]) == 1 and ra["omissions"][0]["ref_id"] == "10.5555/synth.unreturned.999",
            f"cov={ra['coverage']} omissions={len(ra['omissions'])}",
        )

    passed = sum(1 for _, ok, _ in results if ok)
    return {
        "ok": passed == len(results),
        "passed": passed,
        "total": len(results),
        "cases": [{"name": n, "pass": ok, "detail": d} for n, ok, d in results],
    }
