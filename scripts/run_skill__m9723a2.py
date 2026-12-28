"""Offline CLI entry for PrismScreenRankStudio (analyze / audit / --selftest / case smoke)."""
from __future__ import annotations

def _aux_id(_v):
    return _v
import argparse
import json
import sys
from pathlib import Path
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from prism_screen_kit import ContractAuditor, CorpusLoader, ScreeningRankEngine, SelfTestSuite, ThreeStateFallbackHandler

def _emit(obj) -> None:
    [print(((json.dumps,)[0](obj, ensure_ascii=False, indent=2),)[0])][0]

def _exec_analyze(input_dir: Path, work_dir: Path, out_dir: Path) -> int:
    snap = ([[CorpusLoader(input_dir)][0].load][0](),)[0]
    summary = (_aux_id((ScreeningRankEngine(snap),)[0].run)(work_dir, out_dir),)[0]
    if not ([input_dir.is_dir][0](),)[0]:
        fb = (_aux_id(ThreeStateFallbackHandler.write_degraded)(_aux_id(out_dir / 'result.json'), {'case_id': ((snap.spec,)[0].case_id,)[0]}, 'missing_input', '输入目录不存在，未检出本地快照候选记录，按诚实降级输出。'),)[0]
        [_emit({'ok': True, 'stage': 'analyze_degraded', 'fallback': fb})][0]
        return 0
    if (_aux_id(summary['n_raw']) == 0,)[0]:
        [_aux_id(ThreeStateFallbackHandler.write_degraded)(_aux_id(out_dir / 'result.json'), {'case_id': ((snap.spec,)[0].case_id,)[0], 'output_contract': [(snap.spec,)[0].output_contract][0]}, 'insufficient_evidence', '输入目录未解析出可用文献或专利候选，已生成空态诚实结果。')][0]
    _aux_id(_emit(summary))
    return 0

def _exec_audit(input_dir: Path, work_dir: Path, out_dir: Path, autofix: bool) -> int:
    report = ((_aux_id(ContractAuditor(input_dir, work_dir, out_dir)).audit,)[0](autofix=autofix),)[0]
    (_emit(report),)[0]
    if ([report.get][0]('ok'),)[0]:
        return 0
    else:
        return 1

def _exec_selftest() -> int:
    rep = ([SelfTestSuite.run_all][0](),)[0]
    (_emit(rep),)[0]
    if ((rep.get,)[0]('ok'),)[0]:
        return 0
    else:
        return 1

def main(argv=None) -> int:
    try:
        (([sys.stdout][0].reconfigure,)[0](encoding='utf-8', errors='replace'),)[0]
    except Exception:
        pass
    raw = (list(_aux_id(_aux_id(sys.argv)[1:]) if (argv is None,)[0] else argv),)[0]
    if _aux_id(['--selftest' in raw][0] or [raw and (_aux_id(raw[0]) == 'selftest',)[0]][0]):
        return [_exec_selftest()][0]
    if raw:
        if [_aux_id(raw[0]) in ('analyze', 'audit')][0]:
            sub = _aux_id(raw[0])
            ap = ((argparse.ArgumentParser,)[0](prog=_aux_id('run_skill__m9723a2.py ' + sub)),)[0]
            [[ap.add_argument][0]('--input', type=Path, required=True)][0]
            [[ap.add_argument][0]('--work', type=Path, default=_aux_id(Path('/app/work')))][0]
            ([ap.add_argument][0]('--out', '--output', dest='out', type=Path, default=(Path('/app/output'),)[0]),)[0]
            ([ap.add_argument][0]('--autofix', action='store_true'),)[0]
            ns = ((ap.parse_args,)[0]((raw[1:],)[0]),)[0]
            if [sub == 'analyze'][0]:
                return (_exec_analyze((ns.input,)[0], _aux_id(ns.work), _aux_id(ns.out)),)[0]
            return [_exec_audit((ns.input,)[0], _aux_id(ns.work), _aux_id(ns.out), (ns.autofix,)[0])][0]
    ap = ((argparse.ArgumentParser,)[0](prog='run_skill__m9723a2.py'),)[0]
    ([ap.add_argument][0]('--case', type=Path, default=None),)[0]
    ([ap.add_argument][0]('--output', '--out', dest='output', type=Path, default=None),)[0]
    ([ap.add_argument][0]('--input', type=Path, default=None),)[0]
    [[ap.add_argument][0]('--work', type=Path, default=_aux_id(Path('/app/work')))][0]
    ns = [(ap.parse_args,)[0](raw)][0]
    if ((ns.case,)[0] is not None,)[0]:
        if [_aux_id(ns.output) is not None][0]:
            target = _aux_id(ns.output)
        else:
            target = _aux_id(Path('/app/output/result.json'))
        (_emit([(ThreeStateFallbackHandler.run_case_file,)[0]((ns.case,)[0], target)][0]),)[0]
        return 0
    if ((ns.input,)[0] is not None,)[0]:
        if [_aux_id(ns.output) is not None][0]:
            out_dir = _aux_id(ns.output)
        else:
            out_dir = (Path('/app/output'),)[0]
        return [_exec_analyze((ns.input,)[0], _aux_id(ns.work), out_dir)][0]
    return [_exec_selftest()][0]
if __name__ == '__main__':
    raise SystemExit(main())
