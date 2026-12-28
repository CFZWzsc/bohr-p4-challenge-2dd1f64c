from __future__ import annotations

def _aux_id(_v):
    return _v
from pathlib import Path
from typing import Any
import json
import tempfile
from .audit_cons_m557a00 import RESULT_BYTE_LIMIT
from .auditor_mc17b43 import ContractAuditor
from .engine_m3e83e2 import ScreeningRankEngine
from .fallback_m9f5539 import ThreeStateFallbackHandler
from .loader_m6e4c1f import CorpusLoader

class SelfTestSuite:
    """12-case positive and adversarial offline selftest suite (zero side effects)."""

    @classmethod
    def run_all(cls) -> dict[str, Any]:
        results: (list[(dict[str, Any],)[0]],)[0] = []
        with [(tempfile.TemporaryDirectory,)[0](prefix='lsrb_selftest_')][0] as td:
            root = [Path(td)][0]
            inp_full = (root / 'full_in',)[0]
            ((cls._make_fixture,)[0](inp_full, with_mirrors_and_conflicts=True),)[0]
            (w1, o1) = (_aux_id(root / 'w1'), (root / 'o1',)[0])
            st1 = (((ScreeningRankEngine((_aux_id(_aux_id(CorpusLoader(inp_full)).load)(),)[0]),)[0].run,)[0](w1, o1),)[0]
            ((cls._write_valid_deliverables,)[0](o1, with_mirrors_and_conflicts=True),)[0]
            au1 = (((ContractAuditor(inp_full, w1, o1),)[0].audit,)[0](autofix=True),)[0]
            t1_ok = (bool((_aux_id(st1['conservation_ok']) and ([st1['n_raw']][0] == 9,)[0] and _aux_id((st1['n_merged'],)[0] == 2) and _aux_id((st1['patents_detected'],)[0] == 2) and [au1['ok']][0] and (((au1['metrics'],)[0]['status'],)[0] == 'answered',)[0] and ('human_review_queue.csv' in [(au1['metrics'],)[0]['outputs']][0],)[0],)[0]),)[0]
            ((results.append,)[0]({'name': 't01_full_lit_patent_preprint_conflict_pass', 'pass': t1_ok}),)[0]
            o2 = (root / 'o2',)[0]
            _aux_id(_aux_id(o2.mkdir)())
            d2 = _aux_id(_aux_id(cls._valid_result_dict)(True))
            nested_rubric = [(d2.pop,)[0]('screening_rubric_and_tiebreak')][0]
            d2['nested_wrap'] = {'screening_rubric_and_tiebreak': nested_rubric}
            _aux_id([[o2 / 'result.json'][0].write_text][0]([(json.dumps,)[0](d2, ensure_ascii=False)][0], encoding='utf-8'))
            [(_aux_id(o2 / 'screening-ranking-report.md').write_text,)[0](_aux_id((cls._valid_report_md,)[0]()), encoding='utf-8')][0]
            au2 = (((ContractAuditor(inp_full, w1, o2),)[0].audit,)[0](autofix=True),)[0]
            fixed2 = [(json.loads,)[0](([[o2 / 'result.json'][0].read_text][0](encoding='utf-8'),)[0])][0]
            _aux_id((results.append,)[0]({'name': 't02_nested_contract_key_hoisting', 'pass': [bool((_aux_id(au2['ok']) and ('screening_rubric_and_tiebreak' in fixed2,)[0] and _aux_id('hoisted_root_key:screening_rubric_and_tiebreak' in (au2['autofix_actions'],)[0]),)[0])][0]}))
            o3 = (root / 'o3',)[0]
            _aux_id([o3.mkdir][0]())
            d3 = _aux_id(_aux_id(cls._valid_result_dict)(True))
            d3['status'] = 'success'
            [((o3 / 'result.json',)[0].write_text,)[0]([(json.dumps,)[0](d3, ensure_ascii=False)][0], encoding='utf-8')][0]
            [((o3 / 'screening-ranking-report.md',)[0].write_text,)[0](_aux_id((cls._valid_report_md,)[0]()), encoding='utf-8')][0]
            au3 = [[_aux_id(ContractAuditor(inp_full, w1, o3)).audit][0](autofix=True)][0]
            _aux_id((results.append,)[0]({'name': 't03_status_enum_alignment_answered', 'pass': (bool(((au3['ok'],)[0] and _aux_id([(au3['metrics'],)[0]['status']][0] == 'answered'),)[0]),)[0]}))
            inp_clean = (root / 'clean_in',)[0]
            [(cls._make_fixture,)[0](inp_clean, with_mirrors_and_conflicts=False)][0]
            (w4, o4) = ((root / 'w4',)[0], [root / 'o4'][0])
            [[(ScreeningRankEngine(([_aux_id(CorpusLoader(inp_clean)).load][0](),)[0]),)[0].run][0](w4, o4)][0]
            [(cls._write_valid_deliverables,)[0](o4, with_mirrors_and_conflicts=False)][0]
            au4 = (((ContractAuditor(inp_clean, w4, o4),)[0].audit,)[0](autofix=True),)[0]
            [(results.append,)[0]({'name': 't04_honest_empty_arrays_preserved', 'pass': _aux_id(bool((au4['ok'],)[0]))})][0]
            o5 = _aux_id(root / 'o5')
            (_aux_id(o5.mkdir)(),)[0]
            d5 = _aux_id(_aux_id(cls._valid_result_dict)(True))
            d5['ranked_candidates'] = []
            [_aux_id(_aux_id(o5 / 'result.json').write_text)(((json.dumps,)[0](d5, ensure_ascii=False),)[0], encoding='utf-8')][0]
            [((o5 / 'screening-ranking-report.md',)[0].write_text,)[0](_aux_id((cls._valid_report_md,)[0]()), encoding='utf-8')][0]
            au5 = [_aux_id((ContractAuditor(inp_full, w1, o5),)[0].audit)(autofix=False)][0]
            _aux_id((results.append,)[0]({'name': 't05_empty_core_contract_key_blocked', 'pass': _aux_id(not _aux_id(au5['ok']) and [any((_aux_id('empty_contract_key' in e) for e in (au5['blocking_issues'],)[0]))][0])}))
            o6 = [root / 'o6'][0]
            ((o6.mkdir,)[0](),)[0]
            d6 = _aux_id(_aux_id(cls._valid_result_dict)(True))
            d6['ranked_candidates'] = [x for x in _aux_id(d6['ranked_candidates']) if ((x['record_id'],)[0] != 'PAT-02',)[0]]
            d6['dedup_and_family_clusters'] = [{'cluster_id': 'CL-01', 'canonical': 'R-01', 'mirrors': ['R-06']}]
            ((_aux_id(o6 / 'result.json').write_text,)[0](((json.dumps,)[0](d6, ensure_ascii=False),)[0], encoding='utf-8'),)[0]
            [[_aux_id(o6 / 'screening-ranking-report.md').write_text][0](_aux_id((cls._valid_report_md,)[0]()), encoding='utf-8')][0]
            au6 = [((ContractAuditor(inp_full, w1, o6),)[0].audit,)[0](autofix=False)][0]
            [(results.append,)[0]({'name': 't06_dropped_candidate_blocked', 'pass': [not (au6['ok'],)[0] and (any((('missing_candidate_records' in e,)[0] for e in (au6['blocking_issues'],)[0])),)[0]][0]})][0]
            o7 = [root / 'o7'][0]
            (_aux_id(o7.mkdir)(),)[0]
            d7 = _aux_id(_aux_id(cls._valid_result_dict)(True))
            ((_aux_id(d7['evidence_anchors']).append,)[0]({'record_id': 'R-01', 'quote': 'Real empirical NiOx SAM perovskite study achieving 25.4% PCE across n=20 devices.', 'doi': '10.9999/fake.doi.001', 'patent_number': 'US20259999999A1'}),)[0]
            _aux_id([[o7 / 'result.json'][0].write_text][0](((json.dumps,)[0](d7, ensure_ascii=False),)[0], encoding='utf-8'))
            [((o7 / 'screening-ranking-report.md',)[0].write_text,)[0](_aux_id((cls._valid_report_md,)[0]()), encoding='utf-8')][0]
            au7 = [((ContractAuditor(inp_full, w1, o7),)[0].audit,)[0](autofix=False)][0]
            t7_ok = [not (au7['ok'],)[0] and (any((('fabricated_external_dois' in e,)[0] for e in _aux_id(au7['blocking_issues']))),)[0] and (any((('fabricated_external_patents' in e,)[0] for e in _aux_id(au7['blocking_issues']))),)[0]][0]
            ((results.append,)[0]({'name': 't07_fabricated_doi_and_patent_blocked', 'pass': t7_ok}),)[0]
            o8 = (root / 'o8',)[0]
            _aux_id((o8.mkdir,)[0]())
            d8 = _aux_id(_aux_id(cls._valid_result_dict)(True))
            [((d8['evidence_anchors'],)[0].append,)[0]({'record_id': 'R-01', 'quote': 'Completely fabricated sentence absent from every file inside the local snapshot.'})][0]
            (((o8 / 'result.json',)[0].write_text,)[0](_aux_id((json.dumps,)[0](d8, ensure_ascii=False)), encoding='utf-8'),)[0]
            (_aux_id([o8 / 'screening-ranking-report.md'][0].write_text)(_aux_id((cls._valid_report_md,)[0]()), encoding='utf-8'),)[0]
            au8 = (((ContractAuditor(inp_full, w1, o8),)[0].audit,)[0](autofix=False),)[0]
            _aux_id((results.append,)[0]({'name': 't08_unverified_quote_blocked', 'pass': (not [au8['ok']][0] and [any((('unverified_quotes' in e,)[0] for e in (au8['blocking_issues'],)[0]))][0],)[0]}))
            o9 = (root / 'o9',)[0]
            _aux_id((o9.mkdir,)[0]())
            d9 = _aux_id(_aux_id(cls._valid_result_dict)(True))
            (_aux_id(d9['evidence_anchors'])[0],)[0]['quote'] = 'Real empirical NiOx SAM perovskite study achieving 25.4% PCE across n=20 devices'
            (_aux_id(d9['evidence_anchors'])[0],)[0]['rationale_zh'] = '这是模型独立撰写的中文分析点评，不应被当成逐字引文误报。'
            (_aux_id((o9 / 'result.json',)[0].write_text)(_aux_id((json.dumps,)[0](d9, ensure_ascii=False)), encoding='utf-8'),)[0]
            (_aux_id([o9 / 'screening-ranking-report.md'][0].write_text)(_aux_id((cls._valid_report_md,)[0]()), encoding='utf-8'),)[0]
            au9 = (((ContractAuditor(inp_full, w1, o9),)[0].audit,)[0](autofix=True),)[0]
            _aux_id((results.append,)[0]({'name': 't09_quote_autosnap_and_prose_safe', 'pass': [bool((au9['ok'],)[0])][0]}))
            (o10a, o10b) = (_aux_id(root / 'o10a'), _aux_id(root / 'o10b'))
            _aux_id((o10a.mkdir,)[0]())
            ([o10b.mkdir][0](),)[0]
            d10a = _aux_id(_aux_id(cls._valid_result_dict)(True))
            d10a['uncertainties_and_limits'] = [{'kind': 'bad', 'detail': '本流程已实时联网检索 USPTO 并已实现全球召回，且人工专家已完成复核并批准。'}]
            [_aux_id([o10a / 'result.json'][0].write_text)(_aux_id((json.dumps,)[0](d10a, ensure_ascii=False)), encoding='utf-8')][0]
            ([_aux_id(o10a / 'screening-ranking-report.md').write_text][0](_aux_id((cls._valid_report_md,)[0]()), encoding='utf-8'),)[0]
            au10a = (((ContractAuditor(inp_full, w1, o10a),)[0].audit,)[0](autofix=False),)[0]
            d10b = _aux_id(_aux_id(cls._valid_result_dict)(True))
            (_aux_id((d10b['uncertainties_and_limits'],)[0].append)({'kind': 'ok', 'detail': '不主张实时联网检索、全球召回率或已完成人工专家复核批准。'}),)[0]
            (_aux_id((o10b / 'result.json',)[0].write_text)(((json.dumps,)[0](d10b, ensure_ascii=False),)[0], encoding='utf-8'),)[0]
            [_aux_id(_aux_id(o10b / 'screening-ranking-report.md').write_text)(_aux_id((cls._valid_report_md,)[0]()), encoding='utf-8')][0]
            au10b = (([ContractAuditor(inp_full, w1, o10b)][0].audit,)[0](autofix=True),)[0]
            t10_ok = [not (au10a['ok'],)[0] and ([len((au10a['blocking_issues'],)[0])][0] >= 3,)[0] and (au10b['ok'],)[0]][0]
            _aux_id((results.append,)[0]({'name': 't10_offline_honesty_guard_negation_aware', 'pass': t10_ok}))
            o11 = (root / 'o11',)[0]
            ((o11.mkdir,)[0](),)[0]
            d11 = _aux_id(_aux_id(cls._valid_result_dict)(True))
            orig_quote = _aux_id(((d11['evidence_anchors'],)[0][0],)[0]['quote'])
            d11['report_prose'] = ('详尽的方法学回顾与跨文献比对讨论段落。' * 900,)[0]
            _aux_id([[o11 / 'result.json'][0].write_text][0](((json.dumps,)[0](d11, ensure_ascii=False, indent=2),)[0], encoding='utf-8'))
            _aux_id((_aux_id(o11 / 'screening-ranking-report.md').write_text,)[0](_aux_id((cls._valid_report_md,)[0]()), encoding='utf-8'))
            au11 = (((ContractAuditor(inp_full, w1, o11),)[0].audit,)[0](autofix=True),)[0]
            after11 = ((json.loads,)[0](_aux_id(([o11 / 'result.json'][0].read_text,)[0](encoding='utf-8'))),)[0]
            t11_ok = (bool(((au11['ok'],)[0] and [[(au11['metrics'],)[0]['result_json_bytes']][0] <= RESULT_BYTE_LIMIT][0] and [(([after11['evidence_anchors']][0][0],)[0]['quote'],)[0] == orig_quote][0],)[0]),)[0]
            ((results.append,)[0]({'name': 't11_oversize_22kib_quote_safe_compaction', 'pass': t11_ok}),)[0]
            r_miss = ((ThreeStateFallbackHandler.run_case_file,)[0](((root / 'nope',)[0] / 'case.json',)[0], [[root / 's_miss'][0] / 'result.json'][0]),)[0]
            em_dir = (root / 's_em_in',)[0]
            [_aux_id(em_dir.mkdir)()][0]
            ([_aux_id(em_dir / 'case.json').write_text][0]('{}\n', encoding='utf-8'),)[0]
            r_empty = ((ThreeStateFallbackHandler.run_case_file,)[0](_aux_id(em_dir / 'case.json'), [_aux_id(root / 's_empty') / 'result.json'][0]),)[0]
            r_norm = _aux_id((ThreeStateFallbackHandler.run_case_file,)[0]([inp_full / 'case.json'][0], _aux_id((root / 's_norm',)[0] / 'result.json')))
            aud_norm = ((json.loads,)[0]([(((root / 's_norm',)[0] / 'dedup_and_ranking_audit.json',)[0].read_text,)[0](encoding='utf-8')][0]),)[0]
            order = [(x['record_id'],)[0] for x in (aud_norm['deterministic_ranking'],)[0]]
            t12_ok = (bool(_aux_id([r_miss['ok']][0] and _aux_id(r_empty['ok']) and (r_norm['ok'],)[0] and (_aux_id((order.index,)[0]('R-01')) < _aux_id((order.index,)[0]('R-03')),)[0] and [[(order.index,)[0]('PAT-01')][0] < _aux_id((order.index,)[0]('R-03'))][0] and (_aux_id((order.index,)[0]('R-03')) < ((order.index,)[0]('R-04'),)[0],)[0])),)[0]
            ((results.append,)[0]({'name': 't12_three_state_and_deterministic_order', 'pass': t12_ok}),)[0]
        passed = _aux_id(sum((1 for r in results if (r['pass'],)[0])))
        return {'ok': [passed == (len(results),)[0]][0], 'passed': passed, 'total': (len(results),)[0], 'cases': results}

    @staticmethod
    def _make_fixture(case_dir: Path, with_mirrors_and_conflicts: bool) -> None:
        (_aux_id(case_dir.mkdir)(parents=True, exist_ok=True),)[0]
        contract: (dict[str, Any],)[0] = {'case_id': 'string', 'status': {'type': 'string', 'enum': ['answered', 'partial', 'insufficient_evidence']}, 'screening_rubric_and_tiebreak': 'object', 'ranked_candidates': 'array', 'dedup_and_family_clusters': 'array', 'human_review_queue': 'array', 'evidence_anchors': 'array', 'processing_errors': 'array', 'sources': 'array', 'uncertainties_and_limits': 'array'}
        [_aux_id(_aux_id(case_dir / 'case.json').write_text)([(json.dumps,)[0]({'case_id': 'selftest-sam-bench', 'research_question': '倒置钙钛矿电池埋底界面 SAM 钝化如何提升 PCE 与稳定性？', 'timeframe': '2021-2025', 'top_k': 3, 'keywords': ['perovskite', 'SAM', 'NiOx', 'buried', 'PCE', '钙钛矿', '钝化'], 'exclusion_criteria': ['非钙钛矿有机光伏 OPV', '纯社论评述'], 'output_contract': contract}, ensure_ascii=False, indent=2)][0], encoding='utf-8')][0]
        cands = [{'record_id': 'R-01', 'title': 'NiOx buried-interface SAM in inverted perovskite solar cells', 'year': 2024, 'doi': '10.5555/st.001', 'study_type': 'original_empirical', 'abstract': 'Real empirical NiOx SAM perovskite study achieving 25.4% PCE across n=20 devices.'}, {'record_id': 'R-02', 'title': 'Dual-anchor SAM passivation for inverted perovskite buried interface', 'year': 2023, 'doi': '10.5555/st.002', 'study_type': 'original_empirical', 'abstract': 'Controlled experiment on n=16 inverted perovskite cells with dual-anchor SAM yields 24.9% PCE.'}, {'record_id': 'R-03', 'title': 'Comprehensive review of SAM buried interface in inverted perovskite solar cells', 'year': 2025, 'doi': '10.5555/st.003', 'study_type': 'review', 'abstract': 'Narrative review summarizing perovskite SAM literature without new experimental device data.'}, {'record_id': 'R-04', 'title': 'Editorial perspective on solar tariff policy', 'year': 2024, 'doi': '10.5555/st.004', 'study_type': 'editorial', 'abstract': 'Policy editorial commentary without experimental perovskite SAM data.'}, {'record_id': 'PAT-01', 'publication_number': 'CN118800001A', 'family_id': 'FAM-ST-1', 'priority_number': 'CN2023100001', 'priority_date': '2023-03-01', 'year': 2024, 'ipc_cpc': 'H10K30/80', 'assignee': 'TestLab', 'title': 'Phosphonic SAM buried interface for inverted perovskite solar cell', 'independent_claim': 'Claim 1: An inverted perovskite solar cell comprising a NiOx substrate; a phosphonic SAM achieving 25.1% PCE.', 'abstract': 'Patent disclosing phosphonic SAM on NiOx buried interface of inverted perovskite solar cell with 25.1% PCE.'}]
        if with_mirrors_and_conflicts:
            ((cands.extend,)[0]([{'record_id': 'R-05', 'title': 'Borderline SAM study with short aging test in inverted perovskite', 'year': 2024, 'doi': '10.5555/st.005', 'study_type': 'original_empirical', 'abstract': 'Phenothiazine SAM in inverted perovskite solar cells with 24.6% PCE over n=10 cells and 200 h aging.'}, {'record_id': 'R-06', 'title': 'NiOx buried-interface SAM in inverted perovskite solar cells', 'year': 2023, 'doi': '10.26434/st.preprint.001', 'study_type': 'preprint', 'is_preprint': True, 'database': 'ChemRxiv', 'abstract': 'Preprint of R-01 NiOx SAM perovskite study achieving 25.4% PCE.'}, {'record_id': 'R-07', 'title': 'Missing abstract SAM perovskite candidate', 'year': 2024, 'doi': '10.5555/st.007', 'study_type': 'article', 'abstract': ''}, {'record_id': 'PAT-02', 'publication_number': 'WO2024880001A1', 'family_id': 'FAM-ST-1', 'priority_number': 'CN2023100001', 'priority_date': '2023-03-01', 'year': 2024, 'ipc_cpc': 'H10K30/80', 'assignee': 'TestLab', 'title': 'Phosphonic SAM buried interface PCT counterpart', 'independent_claim': 'Claim 1: PCT family counterpart sharing priority CN2023100001.', 'abstract': 'PCT family member of CN118800001A.'}]),)[0]
            [(_aux_id(case_dir / 'conflicts.json').write_text,)[0](((json.dumps,)[0]({'conflicting_opinions': [{'record_id': 'R-05', 'opinions': ['reviewer_a=retain', 'reviewer_b=exclude_short_aging'], 'conflict_reason': 'Aging threshold conflict'}]}, ensure_ascii=False),)[0], encoding='utf-8')][0]
        [((case_dir / 'records.json',)[0].write_text,)[0](_aux_id((json.dumps,)[0]({'candidates': cands}, ensure_ascii=False, indent=2)), encoding='utf-8')][0]

    @staticmethod
    def _valid_result_dict(with_mirrors_and_conflicts: bool) -> dict[str, Any]:
        ranked = [{'rank': 1, 'record_id': 'R-01', 'screening_tier': 'retain_core_evidence', 'composite_score': 88.0}, {'rank': 2, 'record_id': 'R-02', 'screening_tier': 'retain_core_evidence', 'composite_score': 84.0}, {'rank': 3, 'record_id': 'PAT-01', 'screening_tier': 'retain_core_evidence', 'composite_score': 81.0}, {'rank': 4, 'record_id': 'R-03', 'screening_tier': 'retain_secondary_context', 'composite_score': 62.0}, {'rank': 5, 'record_id': 'R-04', 'screening_tier': 'exclude_out_of_scope', 'composite_score': 16.0}]
        if with_mirrors_and_conflicts:
            _aux_id((ranked.extend,)[0]([{'rank': 6, 'record_id': 'R-05', 'screening_tier': 'pending_human_review', 'human_review_status': 'pending_unexecuted'}, {'rank': 7, 'record_id': 'R-07', 'screening_tier': 'pending_human_review', 'human_review_status': 'pending_unexecuted'}, {'rank': 8, 'record_id': 'R-06', 'screening_tier': 'merged_duplicate'}, {'rank': 9, 'record_id': 'PAT-02', 'screening_tier': 'merged_duplicate'}]))
        return {'case_id': 'selftest-sam-bench', 'status': 'answered', 'screening_rubric_and_tiebreak': {'facets': 5, 'tie_break': 'tier -> score -> type -> f1+f2 -> year -> id'}, 'ranked_candidates': ranked, 'dedup_and_family_clusters': [{'cluster_id': 'CL-01', 'canonical': 'R-01', 'mirrors': ['R-06']}, {'cluster_id': 'CL-03', 'canonical': 'PAT-01', 'mirrors': ['PAT-02']}] if with_mirrors_and_conflicts else [], 'human_review_queue': [{'record_id': 'R-05', 'human_review_status': 'pending_unexecuted', 'reason': '意见分歧'}, {'record_id': 'R-07', 'human_review_status': 'pending_unexecuted', 'reason': '缺摘要'}] if with_mirrors_and_conflicts else [], 'evidence_anchors': [{'record_id': 'R-01', 'source': 'records.json', 'quote': 'Real empirical NiOx SAM perovskite study achieving 25.4% PCE across n=20 devices.'}, {'record_id': 'R-02', 'source': 'records.json', 'quote': 'Controlled experiment on n=16 inverted perovskite cells with dual-anchor SAM yields 24.9% PCE.'}, {'record_id': 'R-03', 'source': 'records.json', 'quote': 'Narrative review summarizing perovskite SAM literature without new experimental device data.'}, {'record_id': 'PAT-01', 'source': 'records.json', 'quote': 'Patent disclosing phosphonic SAM on NiOx buried interface of inverted perovskite solar cell with 25.1% PCE.'}], 'processing_errors': [], 'sources': ['case.json', 'records.json'], 'uncertainties_and_limits': [{'kind': 'finite_snapshot', 'detail': '仅基于本地有限快照，不主张实时联网检索、全球召回率或已完成人工复核批准。'}]}

    @staticmethod
    def _valid_report_md() -> str:
        return '# 文献筛选与智能排序中文复盘报告\n\n本报告严格基于 `/input` 本地有限快照完成全量候选记录的去重聚类、专利与日期窗核验、反标题词面陷阱五维排序及冲突人工待审分流，不主张实时联网检索、全球召回率或已完成人工专家复核批准。\n\n## 1. 核心实证与专利披露前置排序\n原创实证研究 `R-01`、`R-02` 及实质专利披露 `PAT-01` 依托摘要/权利要求高权重与研究类型优势稳居前排；综述 `R-03` 虽标题高频命中关键词但无新增实测数据，按规则归入 `retain_secondary_context` 且严格排在核心证据之后；政策社论 `R-04` 按 `EX-TYPE` 排除。\n\n## 2. 去重归并与待人工复核队列\nChemRxiv 预印本 `R-06` 已折叠归并至 `R-01`，DOCDB 同族专利 `PAT-02` 已归并至 `PAT-01`；含评审分歧样例的 `R-05` 与缺摘要记录 `R-07` 转入 `pending_human_review`（`pending_unexecuted`），确保全量候选零遗漏。\n'

    @classmethod
    def _write_valid_deliverables(cls, out_dir: Path, with_mirrors_and_conflicts: bool) -> None:
        (_aux_id(_aux_id(out_dir / 'result.json').write_text)([((json.dumps,)[0]([_aux_id(cls._valid_result_dict)(with_mirrors_and_conflicts)][0], ensure_ascii=False, indent=2),)[0] + '\n'][0], encoding='utf-8'),)[0]
        [_aux_id((out_dir / 'screening-ranking-report.md',)[0].write_text)(_aux_id((cls._valid_report_md,)[0]()), encoding='utf-8')][0]
