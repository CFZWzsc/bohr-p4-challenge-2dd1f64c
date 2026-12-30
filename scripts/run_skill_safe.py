#!/usr/bin/env python3
"""ScholarSieveRanker unified CLI entrypoint (analyze | audit | --case | --input | --selftest)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

_SCRIPT_ROOT = Path(__file__).resolve().parent
if str(_SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_ROOT))

from litscreen_core.delivery_gate import ContractDeliveryGate, atomic_write_text, run_builtin_selftest
from litscreen_core.relevance_ranker import RubricRankingEngine
from litscreen_core.source_harvester import CorpusHarvester

STDOUT_CAP_BYTES = 1950


def emit_compact_stdout(payload: dict[str, Any]) -> None:
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    if len(text.encode("utf-8")) > STDOUT_CAP_BYTES:
        trimmed = {
            "ok": payload.get("ok", True),
            "mode": payload.get("mode", ""),
            "status": payload.get("status", ""),
            "stop_recommended": payload.get("stop_recommended", False),
            "metrics": payload.get("metrics", {}),
            "blocking_count": len(payload.get("blocking_issues", [])),
        }
        text = json.dumps(trimmed, ensure_ascii=False, separators=(",", ":"))
    print(text)


def load_optional_json(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.is_file():
        return None
    try:
        loaded = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        return loaded if isinstance(loaded, dict) else None
    except Exception:
        return None


def execute_pipeline(args: argparse.Namespace) -> int:
    if args.selftest:
        report = run_builtin_selftest()
        emit_compact_stdout({"mode": "selftest", **report})
        return 0 if report["ok"] else 1

    mode = args.mode or ("case" if args.case else "analyze")
    in_dir = Path(args.input).resolve() if args.input else None
    case_path = Path(args.case).resolve() if args.case else None
    work_dir = Path(args.work).resolve() if args.work else None

    if args.output:
        cand_out = Path(args.output).resolve()
        if mode in ("analyze", "audit") and cand_out.suffix.lower() != ".json":
            out_dir = cand_out
            result_path = out_dir / "result.json"
        else:
            result_path = cand_out
            out_dir = result_path.parent
    else:
        out_dir = Path(args.out or ".").resolve()
        result_path = out_dir / "result.json"

    bundle = CorpusHarvester(case_path=case_path, input_dir=in_dir).harvest()
    ranking = RubricRankingEngine(bundle.spec, bundle.candidates, bundle.conflicts).evaluate_all()
    gate = ContractDeliveryGate(bundle, ranking)

    match mode:
        case "analyze":
            draft = gate.synthesize_result()
            if work_dir is not None:
                gate.write_work_briefs(work_dir)
            # On missing/empty snapshots emit degraded result.json immediately; on normal corpus emit companions only
            # (anti-shortcut: Harbor agent authors/enriches result.json via write_file before audit --autofix).
            if bundle.spec.input_missing or ranking.conservation["n_raw"] == 0:
                gate.export_unified_outputs(
                    out_dir=out_dir,
                    result_path=result_path,
                    final_result=draft,
                    write_report_if_missing=True,
                )
            else:
                gate.export_companions_atomically(out_dir=out_dir, status=str(draft.get("status") or ""))
            c = ranking.conservation
            emit_compact_stdout({
                "ok": True,
                "mode": "analyze",
                "case_id": bundle.spec.case_id,
                "status": draft.get("status"),
                "n_raw": c["n_raw"],
                "n_canonical": c["n_canonical"],
                "n_merged": c["n_merged"],
                "n_core": c["n_core"],
                "n_secondary": c["n_secondary"],
                "n_pending": c["n_pending"],
                "n_excluded": c["n_excluded"],
                "conservation_ok": c["conservation_verified"],
                "conflicts_detected": len(bundle.conflicts),
            })
            return 0

        case "audit":
            agent_src = Path(args.agent_json).resolve() if args.agent_json else result_path
            agent_obj = load_optional_json(agent_src)
            report_path = out_dir / bundle.spec.preferred_report_name
            final_obj, outcome = gate.adopt_and_audit(agent_obj, report_path, autofix=bool(args.autofix))
            gate.export_unified_outputs(
                out_dir=out_dir,
                result_path=result_path,
                final_result=final_obj,
                write_report_if_missing=bool(args.autofix),
            )
            emit_compact_stdout({
                "ok": outcome.ok,
                "mode": "audit",
                "stop_recommended": outcome.stop_recommended,
                "blocking_issues": outcome.blocking_issues[:6],
                "advisory_warnings": outcome.advisory_warnings[:6],
                "autofix_actions": outcome.autofix_actions[:8],
                "metrics": outcome.metrics,
            })
            return 0 if outcome.ok else 1

        case _:
            if work_dir is not None:
                gate.write_work_briefs(work_dir)
            agent_src = Path(args.agent_json).resolve() if args.agent_json else None
            agent_obj = load_optional_json(agent_src)
            report_path = out_dir / bundle.spec.preferred_report_name
            if agent_obj is not None:
                final_obj, outcome = gate.adopt_and_audit(agent_obj, report_path, autofix=True)
            else:
                final_obj = gate.synthesize_result()
                final_obj, outcome = gate.adopt_and_audit(final_obj, report_path, autofix=True)
            gate.export_unified_outputs(
                out_dir=out_dir,
                result_path=result_path,
                final_result=final_obj,
                write_report_if_missing=True,
            )
            emit_compact_stdout({
                "ok": outcome.ok,
                "mode": "standalone",
                "case_id": final_obj.get("case_id"),
                "status": final_obj.get("status"),
                "stop_recommended": outcome.stop_recommended,
                "metrics": outcome.metrics,
            })
            return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_skill_safe.py",
        description="ScholarSieveRanker offline literature screening, deduplication, and deterministic ranking CLI",
    )
    parser.add_argument("mode", nargs="?", choices=("analyze", "audit"), default=None)
    parser.add_argument("--input", dest="input", default=None, help="Input snapshot directory")
    parser.add_argument("--work", dest="work", default=None, help="Working directory for briefs/dossiers")
    parser.add_argument("--out", dest="out", default=None, help="Output directory")
    parser.add_argument("--case", dest="case", default=None, help="Path to case.json")
    parser.add_argument("--output", dest="output", default=None, help="Path to output result.json")
    parser.add_argument("--agent-json", dest="agent_json", default=None, help="Agent-authored JSON to adopt and verify")
    parser.add_argument("--autofix", action="store_true", help="Apply non-destructive hoisting, quote snapping, and compaction")
    parser.add_argument("--selftest", action="store_true", help="Run built-in 16-check offline verification suite")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    try:
        return execute_pipeline(args)
    except Exception as exc:
        out_path = Path(args.output) if args.output else (Path(args.out or ".") / "result.json")
        fallback = {
            "case_id": "runtime-fallback",
            "status": "partial",
            "processing_errors": [{"stage": "cli_entrypoint", "error": str(exc)[:240]}],
            "uncertainties_and_limits": [{"kind": "runtime_exception", "detail_zh": f"运行时捕获异常并已安全降级：{str(exc)[:180]}"}],
        }
        try:
            atomic_write_text(out_path, json.dumps(fallback, ensure_ascii=False, separators=(",", ":")) + "\n")
        except Exception:
            pass
        emit_compact_stdout({"ok": False, "mode": "fallback", "error": str(exc)[:200]})
        return 0 if (args.case or args.input) else 1


if __name__ == "__main__":
    raise SystemExit(main())
