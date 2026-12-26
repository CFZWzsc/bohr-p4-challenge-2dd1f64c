#!/usr/bin/env python3
"""CiteSieve Studio CLI dispatcher.

Modes:
  prepare  --input <dir> --work <dir> --out <dir>
  finalize --input <dir> --work <dir> --out <dir> [--autofix]
  --selftest
  --case <case.json> --output <result.json>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BASE_SCRIPTS = Path(__file__).resolve().parent
if str(BASE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(BASE_SCRIPTS))

from citesieve import (  # noqa: E402
    build_preanalysis,
    finalize_deliverables,
    handle_case_smoke,
    ingest_snapshot,
    run_selftest_suite,
)
from citesieve.selftest import write_degraded_result  # noqa: E402


def _exec_prepare(in_dir: Path, wk_dir: Path, out_dir: Path) -> int:
    bundle = ingest_snapshot(in_dir)
    summary = build_preanalysis(bundle, wk_dir, out_dir)
    if not bundle.input_root_exists:
        write_degraded_result(
            out_dir / "result.json",
            {},
            "missing_input",
            f"输入目录缺失（{in_dir.name}），零虚构候选条目。",
        )
    elif summary["n_raw"] == 0:
        write_degraded_result(
            out_dir / "result.json",
            {"case_id": bundle.spec.case_id, "output_contract": bundle.spec.output_contract},
            "insufficient_evidence",
            "输入目录不含可解析候选文献记录，已写出诚实空态结果。",
        )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


def _exec_finalize(in_dir: Path, wk_dir: Path, out_dir: Path, autofix: bool) -> int:
    rep = finalize_deliverables(in_dir, wk_dir, out_dir, autofix=autofix)
    print(json.dumps(rep.to_payload(), ensure_ascii=False, indent=2))
    # Stage-3 --autofix is strictly non-blocking (exit 0) so harness reads structured audit cleanly
    return 0 if (autofix or rep.ok) else 1


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in args:
        rep = run_selftest_suite()
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if rep["ok"] else 1

    match args[:1]:
        case ["prepare" | "finalize" as cmd]:
            ap = argparse.ArgumentParser(prog=f"run_skill_safe.py {cmd}")
            ap.add_argument("--input", type=Path, required=True)
            ap.add_argument("--work", type=Path, default=Path("/app/work"))
            ap.add_argument("--out", "--output", dest="out", type=Path, required=True)
            ap.add_argument("--autofix", action="store_true")
            ns = ap.parse_args(args[1:])
            if cmd == "prepare":
                return _exec_prepare(ns.input, ns.work, ns.out)
            return _exec_finalize(ns.input, ns.work, ns.out, ns.autofix)
        case _:
            ap = argparse.ArgumentParser(prog="run_skill_safe.py")
            ap.add_argument("--case", type=Path, default=None)
            ap.add_argument("--output", "--out", dest="output", type=Path, default=None)
            ap.add_argument("--input", type=Path, default=None)
            ap.add_argument("--work", type=Path, default=Path("/app/work"))
            ns = ap.parse_args(args)
            if ns.case is not None:
                res = handle_case_smoke(ns.case, ns.output or Path("/app/output/result.json"))
                print(json.dumps(res, ensure_ascii=False))
                return 0
            if ns.input is not None:
                return _exec_prepare(ns.input, ns.work, ns.output or Path("/app/output"))
            rep = run_selftest_suite()
            print(json.dumps(rep, ensure_ascii=False, indent=2))
            return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
