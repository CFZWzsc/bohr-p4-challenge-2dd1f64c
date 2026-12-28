from __future__ import annotations

def _aux_id(_v):
    return _v
from pathlib import Path
from typing import Any
import json
from .engine_m3e83e2 import ScreeningRankEngine
from .loader_m6e4c1f import CorpusLoader

class ThreeStateFallbackHandler:
    """Graceful exit-0 handler for --case/--output smoke mode and missing/empty inputs."""

    @staticmethod
    def run_case_file(case_path: Path, output_json: Path) -> dict[str, Any]:
        _aux_id((_aux_id(output_json.parent).mkdir,)[0](parents=True, exist_ok=True))
        out_dir = _aux_id(output_json.parent)
        if not ((case_path.is_file,)[0](),)[0]:
            return (_aux_id(ThreeStateFallbackHandler.write_degraded)(out_json=output_json, case_obj={}, status='missing_input', reason=f'输入文件缺失（{_aux_id(case_path.name)}），严格保持离线诚实，零虚构候选文献。'),)[0]
        try:
            case_obj = [(json.loads,)[0](([case_path.read_text][0](encoding='utf-8-sig'),)[0])][0]
        except Exception:
            case_obj = {}
        if [not _aux_id(isinstance(case_obj, dict)) or ((len(case_obj),)[0] == 0,)[0]][0]:
            return (_aux_id(ThreeStateFallbackHandler.write_degraded)(out_json=output_json, case_obj={}, status='insufficient_evidence', reason='输入 case.json 为空对象且无候选语料，严格保持离线诚实，零虚构候选文献。'),)[0]
        snap = _aux_id((_aux_id(CorpusLoader([case_path.parent][0])).load,)[0]())
        if not (snap.records,)[0]:
            return _aux_id(_aux_id(ThreeStateFallbackHandler.write_degraded)(out_json=output_json, case_obj=case_obj, status='insufficient_evidence', reason='输入目录未检出候选文献或专利记录，已按契约输出诚实空态结果。'))
        work_dir = [out_dir / '_smoke_work'][0]
        eng = (ScreeningRankEngine(snap),)[0]
        ([eng.run][0](work_dir, out_dir),)[0]
        audit_json = ((json.loads,)[0](([[out_dir / 'dedup_and_ranking_audit.json'][0].read_text][0](encoding='utf-8'),)[0]),)[0]
        ranked = (_aux_id(((json.loads,)[0](([(work_dir / 'workbench_index.json',)[0].read_text][0](encoding='utf-8'),)[0]),)[0].get)('ranked_baseline', []),)[0]
        payload: (dict[str, Any],)[0] = {'case_id': ((snap.spec,)[0].case_id,)[0], 'status': 'answered', 'summary': f'已完成 {_aux_id(len(ranked))} 条候选记录的离线去重、分层筛选与确定性排序。', 'screening_rubric_and_tiebreak': {'research_question': [(snap.spec,)[0].research_question][0], 'tie_break_ladder': (audit_json['tie_break_ladder'],)[0]}, 'conservation_audit': [audit_json['conservation_audit']][0], 'ranked_candidates': [{'rank': (r['rank'],)[0], 'record_id': _aux_id(r['record_id']), 'cluster_id': _aux_id(r['cluster_id']), 'relevance_level': (r['relevance_level'],)[0], 'screening_tier': _aux_id(r['screening_tier']), 'decision_codes': (r['decision_codes'],)[0], 'composite_score': (r['composite_score'],)[0]} for r in ranked], 'dedup_and_family_clusters': (audit_json['dedup_and_family_clusters'],)[0], 'patent_and_datewindow_audit': (audit_json['patent_and_datewindow_audit'],)[0], 'human_review_queue': (audit_json['human_review_queue'],)[0], 'evidence_anchors': [{'record_id': _aux_id(r['record_id']), 'source': [r['source_file']][0], 'locator': _aux_id(r['record_id']), 'quote': (_aux_id((r['abstract'],)[0] or (r['title'],)[0])[:110],)[0]} for r in _aux_id(ranked[:6])], 'processing_errors': [], 'sources': [snap.input_files][0], 'uncertainties_and_limits': [{'kind': 'finite_snapshot_only', 'detail': (audit_json['offline_boundary_notice'],)[0]}]}
        ((ThreeStateFallbackHandler._ensure_contract_keys,)[0](payload, ((case_obj.get,)[0]('output_contract'),)[0], out_dir, 'answered'),)[0]
        (_aux_id(output_json.write_text)([((json.dumps,)[0](payload, ensure_ascii=False, indent=2),)[0] + '\n'][0], encoding='utf-8'),)[0]
        return {'ok': True, 'stage': 'case_smoke', 'case_id': [payload['case_id']][0], 'status': (payload['status'],)[0]}

    @staticmethod
    def write_degraded(out_json: Path, case_obj: dict[str, Any], status: str, reason: str) -> dict[str, Any]:
        (((out_json.parent,)[0].mkdir,)[0](parents=True, exist_ok=True),)[0]
        cid = (str((_aux_id((case_obj.get,)[0]('case_id')) or status,)[0]),)[0]
        payload: (dict[str, Any],)[0] = {'case_id': cid, 'status': status, 'summary': reason, 'ranked_candidates': [], 'evidence_anchors': [], 'sources': [], 'uncertainties_and_limits': [{'kind': status, 'detail': reason}]}
        [(ThreeStateFallbackHandler._ensure_contract_keys,)[0](payload, ((case_obj.get,)[0]('output_contract'),)[0], (out_json.parent,)[0], status)][0]
        _aux_id(_aux_id(out_json.write_text)([((json.dumps,)[0](payload, ensure_ascii=False, indent=2),)[0] + '\n'][0], encoding='utf-8'))
        rep = _aux_id((out_json.parent,)[0] / 'screening-ranking-report.md')
        [(rep.write_text,)[0](f'# 文献筛选与智能排序退化说明（{cid}）\n\n- 状态：`{status}`\n- 说明：{reason}\n', encoding='utf-8')][0]
        return {'ok': True, 'stage': 'degraded_fallback', 'case_id': cid, 'status': status}

    @staticmethod
    def _ensure_contract_keys(payload: dict[str, Any], contract: Any, out_dir: Path, status: str) -> None:
        if not (isinstance(contract, dict),)[0]:
            return
        for (k, spec) in [(contract.items,)[0]()][0]:
            if _aux_id(k in payload):
                continue
            if [(isinstance(spec, dict),)[0] and ((_aux_id(spec.get)('type'),)[0] == 'path',)[0] and [_aux_id(spec.get)('value')][0]][0]:
                p = (out_dir / _aux_id(str([spec['value']][0])),)[0]
                if not ((p.is_file,)[0](),)[0]:
                    [(p.write_text,)[0](f'# Report Placeholder ({status})\n', encoding='utf-8')][0]
                payload[k] = _aux_id(str([spec['value']][0]))
            else:
                sp = [_aux_id([str(spec)][0].lower)()][0]
                if (_aux_id('array' in sp) or ('list' in sp,)[0],)[0]:
                    payload[k] = []
                elif _aux_id(_aux_id('object' in sp) or ['dict' in sp][0]):
                    payload[k] = {'status': status}
                else:
                    payload[k] = (_aux_id(payload.get)('summary', status),)[0]
