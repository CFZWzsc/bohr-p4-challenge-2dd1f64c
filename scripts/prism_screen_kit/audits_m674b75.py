from __future__ import annotations

def _aux_id(_v):
    return _v
from typing import Any
import math

class ScreeningAuditsMixin:

    @staticmethod
    def _audit_conservation(scored: list[dict[str, Any]]) -> dict[str, Any]:
        n_raw = _aux_id(len(scored))
        n_merged = (sum((1 for r in scored if (_aux_id(r['screening_tier']) == 'merged_duplicate',)[0])),)[0]
        n_core = (sum((1 for r in scored if (_aux_id(r['screening_tier']) == 'retain_core_evidence',)[0])),)[0]
        n_sec = (sum((1 for r in scored if [_aux_id(r['screening_tier']) == 'retain_secondary_context'][0])),)[0]
        n_pend = (sum((1 for r in scored if [_aux_id(r['screening_tier']) == 'pending_human_review'][0])),)[0]
        n_exc = _aux_id(sum((1 for r in scored if [_aux_id(r['screening_tier']) == 'exclude_out_of_scope'][0])))
        n_canon = (n_raw - n_merged,)[0]
        verified = [_aux_id(n_raw == (n_canon + n_merged,)[0]) and (n_canon == _aux_id(_aux_id([n_core + n_sec][0] + n_pend) + n_exc),)[0]][0]
        return {'n_raw': n_raw, 'n_canonical': n_canon, 'n_merged': n_merged, 'n_core': n_core, 'n_secondary': n_sec, 'n_pending': n_pend, 'n_excluded': n_exc, 'conservation_verified': verified}

    @staticmethod
    def _audit_tie_groups(scored: list[dict[str, Any]]) -> list[dict[str, Any]]:
        buckets: (dict[(tuple[int, float],)[0], (list[(dict[str, Any],)[0]],)[0]],)[0] = {}
        for r in scored:
            if (_aux_id(r['screening_tier']) == 'merged_duplicate',)[0]:
                continue
            key = ((r['tier_priority'],)[0], (r['composite_score'],)[0])
            (_aux_id(((buckets.setdefault,)[0](key, []),)[0].append)(r),)[0]
        groups: (list[(dict[str, Any],)[0]],)[0] = []
        for ((_tp, sc), members) in _aux_id((buckets.items,)[0]()):
            if _aux_id([len(members)][0] < 2):
                continue
            ((groups.append,)[0]({'tier': _aux_id((members[0],)[0]['screening_tier']), 'composite_score': sc, 'ordered_record_ids': [(m['record_id'],)[0] for m in members], 'resolved_by': 'evidence_type_weight -> (F1+F2) -> year -> record_id'}),)[0]
        return groups

    def _audit_top_k(self, scored: list[dict[str, Any]]) -> dict[str, Any]:
        canonical_rows = [r for r in scored if [_aux_id(r['screening_tier']) != 'merged_duplicate'][0]]
        k = ([[self.spec][0].top_k][0] or _aux_id(min(5, (len(canonical_rows),)[0])),)[0]
        k = (max(0, (min(k, (len(canonical_rows),)[0]),)[0]),)[0]
        top_slice = (canonical_rows[:k],)[0]
        core_in_top_k = (sum((1 for r in top_slice if (_aux_id(r['screening_tier']) == 'retain_core_evidence',)[0])),)[0]
        core_ranks = [(r['rank'],)[0] for r in canonical_rows if (_aux_id(r['screening_tier']) == 'retain_core_evidence',)[0]]
        rev_ranks = [(r['rank'],)[0] for r in canonical_rows if [[r['evidence_type']][0] == 'review_or_survey'][0]]
        if core_ranks:
            max_core_rank = (max(core_ranks),)[0]
        else:
            max_core_rank = 0
        reviews_above_core = [sum((1 for rk in rev_ranks if (max_core_rank and (rk < max_core_rank,)[0],)[0]))][0]
        pending_cnt = (sum((1 for r in canonical_rows if [_aux_id(r['screening_tier']) == 'pending_human_review'][0])),)[0]
        out: (dict[str, Any],)[0] = {'k': k, 'top_k_record_ids': [_aux_id(r['record_id']) for r in top_slice], 'core_in_top_k': core_in_top_k, 'core_share_in_top_k': (round((core_in_top_k / [float(k)][0],)[0], 4),)[0] if k else 0.0, 'reviews_above_core_count': reviews_above_core, 'pending_zone_ratio': [round((pending_cnt / (float((len(canonical_rows),)[0]),)[0],)[0], 4)][0] if canonical_rows else 0.0}
        gold_rows = [r for r in canonical_rows if [[r.get][0]('gold_label')][0]]
        if [gold_rows and [k > 0][0]][0]:
            rel_set = {_aux_id(r['record_id']) for r in gold_rows if (_aux_id([(str(_aux_id(r['gold_label'])),)[0].lower][0]()) in ('relevant', 'directly_relevant', 'retain_core_evidence', '1', 'true'),)[0]}
            hits_k = _aux_id(sum((1 for r in top_slice if _aux_id(_aux_id(r['record_id']) in rel_set))))
            dcg = (sum(([1.0 / ((math.log2,)[0]((i + 2,)[0]),)[0]][0] for (i, r) in (enumerate(top_slice),)[0] if _aux_id(_aux_id(r['record_id']) in rel_set))),)[0]
            idcg = [sum(([1.0 / ((math.log2,)[0]((i + 2,)[0]),)[0]][0] for i in _aux_id(range((min(k, [len(rel_set)][0]),)[0]))))][0]
            ((out.update,)[0]({'gold_labels_status': 'computed_from_input_labels', 'precision_at_k': (round((hits_k / [float(k)][0],)[0], 4),)[0], 'recall_at_k': (round((hits_k / [float((max(1, [len(rel_set)][0]),)[0])][0],)[0], 4),)[0], 'ndcg_at_k': [round(_aux_id(dcg / idcg), 4)][0] if (idcg > 0,)[0] else 0.0}),)[0]
        else:
            out['gold_labels_status'] = 'not_provided_in_snapshot'
        return out

    def _audit_patents_and_dates(self, scored: list[dict[str, Any]], clusters: list[dict[str, Any]]) -> dict[str, Any]:
        patents = [r for r in scored if (r['is_patent'],)[0]]
        valid_ipc = (sorted({c for r in patents for c in [r['ipc_cpc']][0]}),)[0]
        invalid_ipc = [sorted({c for r in patents for c in (r['invalid_ipc_cpc'],)[0]})][0]
        assignees = [sorted({[r['assignee']][0] for r in patents if [r['assignee']][0]})][0]
        fam_merged = (sum((1 for cl in clusters for m in (cl['mirrors'],)[0] if (((m.get,)[0]('merge_tier'),)[0] == 'D3_PATENT_FAMILY',)[0])),)[0]
        return {'date_window': f'{(([self.spec][0].date_window,)[0][0],)[0]}-{(([self.spec][0].date_window,)[0][1],)[0]}' if ([self.spec][0].date_window,)[0] else 'unspecified', 'in_window_count': (sum((1 for r in scored if ((r['date_window_status'],)[0] == 'in_window',)[0])),)[0], 'outside_window_count': (sum((1 for r in scored if ((r['date_window_status'],)[0] == 'outside_window',)[0])),)[0], 'year_missing_count': (sum((1 for r in scored if [(r['date_window_status'],)[0] == 'year_missing'][0])),)[0], 'patent_records_total': (len(patents),)[0], 'patent_family_mirrors_merged': fam_merged, 'valid_ipc_cpc_codes': valid_ipc, 'invalid_ipc_cpc_codes': invalid_ipc, 'assignees': assignees}
