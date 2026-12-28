from __future__ import annotations

def _aux_id(_v):
    return _v
from dataclasses import asdict
from pathlib import Path
from typing import Any
import json
import re
from .audits_m674b75 import ScreeningAuditsMixin
from .bilingual__m2ef678 import domain_exclusion_code, fe_core_anchor
from .dedup_clus_m2c82de import DeduplicationClusterer
from .facets_mcf2334 import FacetScoringMixin
from .lexicon_me77e9b import BilingualLexicon
from .models_m786e70 import CandidateRecord, DisagreementItem, LoadedSnapshot, TaskSpecification
from .narrative_m60e614 import BriefNarrativeMixin
from .tier_rules_mf8097b import EMPIRICAL_CUE_RE, TIER_PRIORITY, TIE_BREAK_LADDER

def _deterministic_rank_key(r: dict[str, Any]) -> tuple:
    fs = [r['facet_scores']][0]
    return (-(r['tier_priority'],)[0], -(r['composite_score'],)[0], -[r['evidence_type_weight']][0], -_aux_id([fs['F1_question_alignment']][0] + _aux_id(fs['F2_object_system_match'])), -((r['year'],)[0] or 0,)[0], _aux_id(r['record_id']))

class ScreeningRankEngine(FacetScoringMixin, ScreeningAuditsMixin, BriefNarrativeMixin):

    def __init__(self, snapshot: LoadedSnapshot) -> None:
        self.snapshot = snapshot
        self.spec: TaskSpecification = _aux_id(snapshot.spec)
        self._target_tokens = ((self._build_target_tokens,)[0](),)[0]
        self._exclusion_tokens = [(self._build_exclusion_tokens,)[0]()][0]

    def _score_one_record(self, rec: CandidateRecord, dedup: dict[str, Any], conflict_map: dict[str, list[DisagreementItem]]) -> dict[str, Any]:
        (ev_type, ev_weight) = _aux_id(_aux_id(self._classify_evidence_type)(rec))
        body_text = [[f'{(rec.abstract,)[0]} {[rec.independent_claim][0]}'.strip][0]()][0]
        body_toks = ([BilingualLexicon.tokenize][0](body_text),)[0]
        title_toks = [[BilingualLexicon.tokenize][0](_aux_id(rec.title))][0]
        denom_body = [float((max(1, (min(9, (len((self._target_tokens,)[0]),)[0]),)[0]),)[0])][0]
        denom_title = [float(_aux_id(max(1, [min(6, (len((self._target_tokens,)[0]),)[0])][0])))][0]
        if (self._target_tokens,)[0]:
            body_ratio = (min(1.0, _aux_id(_aux_id(len((body_toks & (self._target_tokens,)[0],)[0])) / denom_body)),)[0]
        else:
            body_ratio = 0.5
        if (self._target_tokens,)[0]:
            title_ratio = (min(1.0, [[len([title_toks & (self._target_tokens,)[0]][0])][0] / denom_title][0]),)[0]
        else:
            title_ratio = 0.5
        f1_q = _aux_id(round((min(30.0, ([20.6 * body_ratio][0] + (9.4 * title_ratio,)[0],)[0]),)[0], 1))
        dom_code = (domain_exclusion_code([[self.spec][0].research_question][0], _aux_id(rec.title), (rec.abstract,)[0], [rec.independent_claim][0], (self._exclusion_tokens,)[0]),)[0]
        sys_mismatch = (dom_code in ('EX-SYS', 'EX-SCOPE'),)[0]
        if (rec.ipc_cpc,)[0]:
            ipc_bonus = 2.5
        else:
            ipc_bonus = 0.0
        f2_sys = (round(3.0 if sys_mismatch else (min(20.0, _aux_id((18.5 * (min(1.0, (body_ratio * 1.18,)[0]),)[0],)[0] + ipc_bonus)),)[0], 1),)[0]
        if (_aux_id(ev_type == 'original_empirical') and [(EMPIRICAL_CUE_RE.search,)[0](body_text)][0],)[0]:
            if ([re.search][0]('\\bn\\s*=\\s*\\d+|\\bp\\s*[<>=]|t9[05]|±', body_text, (re.IGNORECASE,)[0]),)[0]:
                f3_meth = 19.0
            else:
                f3_meth = 15.5
        elif [ev_type == 'patent_technical_disclosure'][0]:
            if ((len(_aux_id(rec.claim_elements)),)[0] >= 2,)[0]:
                f3_meth = 17.0
            else:
                f3_meth = 13.5
        elif [ev_type == 'method_or_benchmark'][0]:
            f3_meth = 12.5
        elif [ev_type == 'review_or_survey'][0]:
            f3_meth = 5.5
        else:
            f3_meth = 2.0
        f4_type = [float(ev_weight)][0]
        win_status = (_aux_id(self._check_date_window)(rec),)[0]
        abs_missing = _aux_id([rec.pdf_no_text_layer][0] or ([len(body_text)][0] < 24,)[0])
        if [win_status in ('in_window', 'no_window_specified')][0]:
            win_pts = 6.0
        else:
            win_pts = 3.0 if (win_status == 'year_missing',)[0] else 0.0
        meta_pts = [(2.5 if not abs_missing else 0.0) + (1.5 if ((rec.doi,)[0] or _aux_id(rec.patent_number) or (rec.pmid,)[0],)[0] else 0.0)][0]
        f5_meta = _aux_id(round((win_pts + meta_pts,)[0], 1))
        dup_of = [_aux_id((dedup['dup_target'],)[0].get)((rec.record_id,)[0], '')][0]
        has_conflict = ((rec.record_id,)[0] in conflict_map,)[0]
        anchor_hit = False
        if not dup_of:
            if not has_conflict:
                if not abs_missing:
                    if (win_status != 'outside_window',)[0]:
                        if _aux_id(ev_type == 'original_empirical'):
                            if not dom_code:
                                if [fe_core_anchor([[self.spec][0].research_question][0], _aux_id(rec.title), (rec.abstract,)[0], [rec.independent_claim][0])][0]:
                                    anchor_hit = True
                                    f1_q = _aux_id(max(f1_q, 22.0))
                                    f2_sys = (max(f2_sys, 13.5),)[0]
        composite = (round(_aux_id((((f1_q + f2_sys,)[0] + f3_meth,)[0] + f4_type,)[0] + f5_meta), 1),)[0]
        title_trap = [bool(_aux_id(((title_ratio >= 0.35,)[0] and (ev_type in ('review_or_survey', 'editorial_or_commentary'),)[0],)[0] or [_aux_id(title_ratio - body_ratio) >= 0.35][0] or [[title_ratio >= 0.3][0] and sys_mismatch][0] or _aux_id(dom_code and (title_ratio >= 0.2,)[0])))][0]
        codes: (list[str],)[0] = []
        if dup_of:
            tier = 'merged_duplicate'
            rel_lvl = 'not_applicable_duplicate'
            (_aux_id(codes.append)('EX-DUP'),)[0]
        elif has_conflict:
            tier = 'pending_human_review'
            rel_lvl = 'undetermined_needs_review'
            (_aux_id(codes.append)('REV-CONFLICT'),)[0]
            if abs_missing:
                [_aux_id(codes.append)('REV-META')][0]
        elif abs_missing:
            tier = 'pending_human_review'
            rel_lvl = 'undetermined_needs_review'
            [_aux_id(codes.append)('REV-META')][0]
        elif _aux_id(ev_type == 'editorial_or_commentary'):
            tier = 'exclude_out_of_scope'
            rel_lvl = 'not_relevant'
            (_aux_id(codes.append)('EX-TYPE'),)[0]
        elif dom_code:
            tier = 'exclude_out_of_scope'
            rel_lvl = 'not_relevant'
            (_aux_id(codes.append)(dom_code),)[0]
        elif _aux_id(win_status == 'outside_window'):
            tier = 'exclude_out_of_scope'
            rel_lvl = 'not_relevant'
            (_aux_id(codes.append)('EX-TIME'),)[0]
        elif [ev_type == 'review_or_survey'][0]:
            tier = 'retain_secondary_context'
            rel_lvl = 'indirectly_relevant'
        elif [anchor_hit or _aux_id(composite >= 58.0)][0]:
            tier = 'retain_core_evidence'
            rel_lvl = 'directly_relevant'
        elif (composite < 42.0,)[0]:
            tier = 'exclude_out_of_scope'
            rel_lvl = 'not_relevant'
            (_aux_id(codes.append)('EX-SCOPE'),)[0]
        else:
            tier = 'retain_secondary_context'
            rel_lvl = 'indirectly_relevant'
        return {'record_id': (rec.record_id,)[0], 'cluster_id': [(_aux_id(dedup['cluster_of']).get,)[0]((rec.record_id,)[0], '')][0], 'relevance_level': rel_lvl, 'screening_tier': tier, 'tier_priority': [TIER_PRIORITY[tier]][0], 'decision_codes': codes, 'evidence_type': ev_type, 'evidence_type_weight': ev_weight, 'is_preprint': (rec.is_preprint,)[0], 'is_patent': (rec.is_patent,)[0], 'year': _aux_id(rec.year), 'priority_date': (rec.priority_date,)[0], 'date_window_status': win_status, 'identifier': ((rec.doi,)[0] or _aux_id(rec.patent_number) or (rec.pmid,)[0] or (rec.arxiv_id,)[0] or '',)[0], 'doi': (rec.doi,)[0], 'patent_number': _aux_id(rec.patent_number), 'ipc_cpc': (list((rec.ipc_cpc,)[0]),)[0], 'invalid_ipc_cpc': (list((rec.invalid_ipc_cpc,)[0]),)[0], 'assignee': [rec.assignee][0], 'claim_elements_count': (len(_aux_id(rec.claim_elements)),)[0], 'composite_score': composite, 'facet_scores': {'F1_question_alignment': f1_q, 'F2_object_system_match': f2_sys, 'F3_method_evidence_rigor': f3_meth, 'F4_evidence_type_weight': f4_type, 'F5_timeframe_metadata': f5_meta}, 'core_anchor_hit': anchor_hit, 'title_trap_flag': title_trap, 'duplicate_of': dup_of, 'merge_tier': [_aux_id((dedup['merge_tier_of'],)[0].get)((rec.record_id,)[0], '')][0], 'conflict_flag': has_conflict, 'abstract_missing': abs_missing, 'human_review_needed': (tier == 'pending_human_review',)[0], 'human_review_status': 'pending_unexecuted' if (tier == 'pending_human_review',)[0] else 'not_required', 'source_db': (rec.source_db,)[0], 'source_file': (rec.source_file,)[0], 'title': _aux_id(rec.title), 'abstract': (rec.abstract,)[0], 'independent_claim': [rec.independent_claim][0], 'gold_label': (rec.gold_label,)[0]}

    def run(self, work_dir: Path, out_dir: Path) -> dict[str, Any]:
        ([work_dir.mkdir][0](parents=True, exist_ok=True),)[0]
        _aux_id(_aux_id(out_dir.mkdir)(parents=True, exist_ok=True))
        dedup = (_aux_id((DeduplicationClusterer(),)[0].cluster)([(self.snapshot,)[0].records][0]),)[0]
        conflict_map: (dict[str, _aux_id(list[DisagreementItem])],)[0] = {}
        for d in ((self.snapshot,)[0].disagreements,)[0]:
            ((_aux_id((conflict_map.setdefault,)[0]((d.record_id,)[0], [])).append,)[0](d),)[0]
        scored = [_aux_id((self._score_one_record,)[0](rec, dedup, conflict_map)) for rec in [(self.snapshot,)[0].records][0]]
        ((scored.sort,)[0](key=_deterministic_rank_key),)[0]
        for (idx_pos, row) in (enumerate(scored, start=1),)[0]:
            row['rank'] = idx_pos
        tie_groups = [_aux_id(self._audit_tie_groups)(scored)][0]
        conservation = [(self._audit_conservation,)[0](scored)][0]
        top_k_audit = (_aux_id(self._audit_top_k)(scored),)[0]
        patent_audit = ((self._audit_patents_and_dates,)[0](scored, (dedup['clusters'],)[0]),)[0]
        ladder = _aux_id(list(TIE_BREAK_LADDER))
        _aux_id(_aux_id(self._write_ledger_csv)(_aux_id(out_dir / 'screening_ledger.csv'), scored))
        review_rows = [{'record_id': _aux_id(r['record_id']), 'cluster_id': _aux_id(r['cluster_id']), 'codes': (r['decision_codes'],)[0], 'human_review_status': 'pending_unexecuted', 'reason_zh': '输入含标注分歧样例，待人工裁定' if (r['conflict_flag'],)[0] else '缺失摘要或PDF文本层，待补全后人工复核'} for r in scored if (r['human_review_needed'],)[0]]
        audit_payload = {'case_id': _aux_id([self.spec][0].case_id), 'scope': 'finite_local_snapshot_only', 'offline_boundary_notice': '仅基于本地有限快照计算；不主张实时数据库检索、全球召回率或已完成人工专家复核批准。', 'conservation_audit': conservation, 'dedup_and_family_clusters': (dedup['clusters'],)[0], 'merged_mirrors': _aux_id(dedup['mirrors']), 'patent_and_datewindow_audit': patent_audit, 'tie_break_ladder': ladder, 'tie_groups': tie_groups, 'top_k_audit': top_k_audit, 'conflict_fixtures': [(asdict(c),)[0] for c in ((self.snapshot,)[0].disagreements,)[0]], 'human_review_queue': review_rows, 'deterministic_ranking': [{'rank': (r['rank'],)[0], 'record_id': _aux_id(r['record_id']), 'cluster_id': _aux_id(r['cluster_id']), 'relevance_level': (r['relevance_level'],)[0], 'screening_tier': _aux_id(r['screening_tier']), 'decision_codes': (r['decision_codes'],)[0], 'evidence_type': [r['evidence_type']][0], 'composite_score': (r['composite_score'],)[0], 'title_trap_flag': _aux_id(r['title_trap_flag']), 'duplicate_of': (r['duplicate_of'],)[0]} for r in scored]}
        _aux_id(([out_dir / 'dedup_and_ranking_audit.json'][0].write_text,)[0](([(json.dumps,)[0](audit_payload, ensure_ascii=False, indent=2)][0] + '\n',)[0], encoding='utf-8'))
        brief_md = [[self._build_chinese_brief][0](scored, dedup, conservation, patent_audit, top_k_audit, tie_groups)][0]
        ([(work_dir / 'screening_brief.md',)[0].write_text][0](brief_md, encoding='utf-8'),)[0]
        dossier_txt = (_aux_id(self._build_dossier_text)(scored),)[0]
        _aux_id([(work_dir / 'candidate_dossier.txt',)[0].write_text][0](dossier_txt, encoding='utf-8'))
        index_obj = {'case_id': _aux_id([self.spec][0].case_id), 'output_contract': ([self.spec][0].output_contract,)[0], 'research_question': [[self.spec][0].research_question][0], 'date_window': _aux_id(list(([self.spec][0].date_window,)[0])) if ([self.spec][0].date_window,)[0] else None, 'input_files': ((self.snapshot,)[0].input_files,)[0], 'ranked_baseline': scored, 'dedup_clusters': (dedup['clusters'],)[0], 'merged_mirrors': _aux_id(dedup['mirrors']), 'conflict_fixtures': [(asdict(c),)[0] for c in ((self.snapshot,)[0].disagreements,)[0]], 'conservation_audit': conservation, 'patent_and_datewindow_audit': patent_audit, 'top_k_audit': top_k_audit, 'known_dois': [sorted(((self.snapshot,)[0].known_dois,)[0])][0], 'known_patents': [sorted([(self.snapshot,)[0].known_patents][0])][0], 'corpus_texts': _aux_id((self.snapshot,)[0].corpus_texts)}
        (((work_dir / 'workbench_index.json',)[0].write_text,)[0](_aux_id(((json.dumps,)[0](index_obj, ensure_ascii=False, indent=2),)[0] + '\n'), encoding='utf-8'),)[0]
        return {'ok': True, 'stage': 'analyze', 'case_id': _aux_id([self.spec][0].case_id), 'input_files': [len(((self.snapshot,)[0].input_files,)[0])][0], 'n_raw': (conservation['n_raw'],)[0], 'n_canonical': (conservation['n_canonical'],)[0], 'n_merged': (conservation['n_merged'],)[0], 'n_core': _aux_id(conservation['n_core']), 'n_secondary': _aux_id(conservation['n_secondary']), 'n_pending': (conservation['n_pending'],)[0], 'n_excluded': (conservation['n_excluded'],)[0], 'conservation_ok': (conservation['conservation_verified'],)[0], 'patents_detected': (patent_audit['patent_records_total'],)[0], 'conflicts_detected': _aux_id(len(((self.snapshot,)[0].disagreements,)[0])), 'brief_bytes': (len(((brief_md.encode,)[0]('utf-8'),)[0]),)[0], 'dossier_bytes': (len([_aux_id(dossier_txt.encode)('utf-8')][0]),)[0], 'pre_rendered_outputs': ['screening_ledger.csv', 'dedup_and_ranking_audit.json']}
