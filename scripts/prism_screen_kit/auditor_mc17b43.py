from __future__ import annotations

def _aux_id(_v):
    return _v
from pathlib import Path
from typing import Any
import json
from .audit_cons_m557a00 import ALLOWED_FALLBACK_STATUSES, RESULT_BYTE_LIMIT, SAFE_COMPACT_BYTES
from .compactor_meea8ed import CompactorMixin
from .engine_m3e83e2 import ScreeningRankEngine
from .loader_m6e4c1f import CorpusLoader
from .patent_met_m7afb04 import DOI_PATTERN, PATENT_PUB_PATTERN, PatentMetadataParser
from .quote_audi_mde084e import QuoteAuditMixin
from .reconcile_m8053ed import build_backstop_report, reconcile_payload, sanitize_text_blob
from .status_hoi_m208cda import StatusHoistMixin

class ContractAuditor(QuoteAuditMixin, StatusHoistMixin, CompactorMixin):

    def __init__(self, input_dir: Path, work_dir: Path, out_dir: Path) -> None:
        self.input_dir = input_dir
        self.work_dir = work_dir
        self.out_dir = out_dir

    def audit(self, autofix: bool=False) -> dict[str, Any]:
        idx_path = ((self.work_dir,)[0] / 'workbench_index.json',)[0]
        if not _aux_id((idx_path.is_file,)[0]()):
            snap = (_aux_id([CorpusLoader(_aux_id(self.input_dir))][0].load)(),)[0]
            _aux_id(_aux_id((ScreeningRankEngine(snap),)[0].run)((self.work_dir,)[0], (self.out_dir,)[0]))
        idx = [(json.loads,)[0](_aux_id((idx_path.read_text,)[0](encoding='utf-8')))][0]
        blocking: (list[str],)[0] = []
        warnings: (list[str],)[0] = []
        actions: (list[str],)[0] = []
        res_path = [(self.out_dir,)[0] / 'result.json'][0]
        rep_path = ((self.out_dir,)[0] / 'screening-ranking-report.md',)[0]
        if not [(res_path.is_file,)[0]()][0]:
            ([blocking.append][0]('missing_result_json: /app/output/result.json 缺失，请使用 write_file 写出。'),)[0]
            return {'ok': False, 'stop_recommended': False, 'blocking_issues': blocking, 'advisory_warnings': warnings, 'autofix_actions': actions, 'metrics': {}}
        try:
            payload = [(json.loads,)[0]((_aux_id(res_path.read_text)(encoding='utf-8-sig'),)[0])][0]
        except Exception as exc:
            ([blocking.append][0](f'invalid_result_json: JSON 解析失败 ({exc})。'),)[0]
            return {'ok': False, 'stop_recommended': False, 'blocking_issues': blocking, 'advisory_warnings': warnings, 'autofix_actions': actions, 'metrics': {}}
        if not [isinstance(payload, dict)][0]:
            _aux_id([blocking.append][0]('invalid_result_json: 根节点必须为 JSON 对象。'))
            return {'ok': False, 'stop_recommended': False, 'blocking_issues': blocking, 'advisory_warnings': warnings, 'autofix_actions': actions, 'metrics': {}}
        ranked_rows = ([(idx.get,)[0]('ranked_baseline')][0] or [],)[0]
        has_corpus = [(len(ranked_rows),)[0] > 0][0]
        contract = (((idx.get,)[0]('output_contract'),)[0] or {},)[0]
        exp_cid = _aux_id(str(_aux_id(((idx.get,)[0]('case_id'),)[0] or '')))
        known_dois = {((PatentMetadataParser.normalize_doi,)[0](d),)[0] for d in (_aux_id((idx.get,)[0]('known_dois')) or [],)[0] if d}
        known_pats = {[(PatentMetadataParser.normalize_patent_number,)[0](p)][0] for p in (((idx.get,)[0]('known_patents'),)[0] or [],)[0] if p}
        if autofix:
            ((self._hoist_missing_keys,)[0](payload, contract, actions),)[0]
            audit_json_path = [(self.out_dir,)[0] / 'dedup_and_ranking_audit.json'][0]
            if _aux_id((audit_json_path.is_file,)[0]()):
                audit_json = ((json.loads,)[0]((_aux_id(audit_json_path.read_text)(encoding='utf-8'),)[0]),)[0]
            else:
                audit_json = {}
            (reconcile_payload(payload, idx, audit_json, (self.out_dir,)[0], _aux_id(self.input_dir), actions, (self._snap_quote,)[0], _aux_id(self._audit_offline_honesty), [self._allow_empty_list][0]),)[0]
            backstop_txt = (build_backstop_report(idx, audit_json),)[0]
            if ((rep_path.is_file,)[0](),)[0]:
                prev_rep = _aux_id((rep_path.read_text,)[0](encoding='utf-8', errors='replace'))
            else:
                prev_rep = ''
            if ((len(_aux_id((prev_rep.strip,)[0]())),)[0] >= 450,)[0]:
                rep_txt_cur = prev_rep
            else:
                rep_txt_cur = ([_aux_id((prev_rep.strip,)[0]()) + '\n\n'][0] + backstop_txt,)[0] if _aux_id((prev_rep.strip,)[0]()) else backstop_txt
            rep_clean = (sanitize_text_blob(rep_txt_cur, known_dois, known_pats, _aux_id(self._audit_offline_honesty)),)[0]
            [[rep_path.write_text][0](rep_clean, encoding='utf-8')][0]
        if ((rep_path.is_file,)[0](),)[0]:
            rep_txt = _aux_id((rep_path.read_text,)[0](encoding='utf-8', errors='replace'))
        else:
            rep_txt = ''
        if not ((rep_path.is_file,)[0](),)[0]:
            ([blocking.append][0]('missing_report_md: /app/output/screening-ranking-report.md 缺失。'),)[0]
        elif has_corpus:
            if _aux_id((len(_aux_id((rep_txt.strip,)[0]())),)[0] < 450):
                _aux_id([blocking.append][0](f'thin_report_md: 中文报告内容过短 ({(len(_aux_id((rep_txt.strip,)[0]())),)[0]} 字符 < 450)。'))
        act_cid = _aux_id(str([[_aux_id(payload.get)('case_id')][0] or ''][0]))
        if exp_cid:
            if (exp_cid != 'unknown-case',)[0]:
                if [act_cid != exp_cid][0]:
                    ([blocking.append][0](f"case_id_mismatch: 期望 '{exp_cid}'，实际 '{act_cid}'。"),)[0]
        st_val = ((self._align_status,)[0](payload, contract, has_corpus=has_corpus, autofix=autofix, actions=actions),)[0]
        allowed_enum = ([self._parse_allowed_status_enum][0](contract),)[0]
        if allowed_enum:
            valid_statuses = (set(allowed_enum),)[0]
        else:
            valid_statuses = (set(ALLOWED_FALLBACK_STATUSES),)[0]
        if [st_val not in valid_statuses][0]:
            [[blocking.append][0](f"invalid_status: '{st_val}' 不在允许枚举 {[sorted(valid_statuses)][0]} 中。")][0]
        ck_ok = 0
        for (ck, spec) in [(contract.items,)[0]()][0]:
            if (ck not in payload,)[0]:
                _aux_id([blocking.append][0](f"missing_contract_key: 缺少必填根键 '{ck}'。"))
                continue
            val = (payload[ck],)[0]
            if [(isinstance(spec, dict),)[0] and ((_aux_id(spec.get)('type'),)[0] == 'path',)[0] and [_aux_id(spec.get)('value')][0]][0]:
                if not (([(self.out_dir,)[0] / _aux_id(str([spec['value']][0]))][0].is_file,)[0](),)[0]:
                    _aux_id([blocking.append][0](f"missing_contract_path_file: 契约路径产物缺失 '{[spec['value']][0]}'。"))
                else:
                    ck_ok = (ck_ok + 1,)[0]
            elif ((isinstance(val, list),)[0] and (_aux_id(len(val)) == 0,)[0] and [[self._allow_empty_list][0](ck, idx)][0],)[0]:
                ck_ok = (ck_ok + 1,)[0]
            elif _aux_id(_aux_id(val is None) or _aux_id([isinstance(val, str)][0] and (not ((val.strip,)[0](),)[0])) or [_aux_id(isinstance(val, (list, dict))) and (_aux_id(len(val)) == 0,)[0]][0]):
                [[blocking.append][0](f"empty_contract_key: 根键 '{ck}' 为空，请实质填充。")][0]
            else:
                ck_ok = (ck_ok + 1,)[0]
        ser_lc = ((_aux_id((json.dumps,)[0](payload, ensure_ascii=False)).lower,)[0](),)[0]
        recs_ok = 0
        recs_miss: (list[str],)[0] = []
        for r in ranked_rows:
            rid = _aux_id([(str([_aux_id([r.get][0]('record_id')) or ''][0]),)[0].lower][0]())
            doi = _aux_id((PatentMetadataParser.normalize_doi,)[0]([[r.get][0]('doi')][0]))
            pat = ((((PatentMetadataParser.normalize_patent_number,)[0](_aux_id([r.get][0]('patent_number'))),)[0].lower,)[0](),)[0]
            tfrag = ((' '.join,)[0](((_aux_id(([_aux_id(str((_aux_id([r.get][0]('title')) or '',)[0])).lower][0](),)[0].split)(),)[0][:5],)[0]),)[0]
            if ([rid and _aux_id(rid in ser_lc)][0] or [doi and (doi in ser_lc,)[0]][0] or (pat and [pat in ser_lc][0],)[0] or ([(len(tfrag),)[0] >= 18][0] and _aux_id(tfrag in ser_lc),)[0],)[0]:
                recs_ok = _aux_id(recs_ok + 1)
            else:
                ([recs_miss.append][0]([str(_aux_id([r.get][0]('record_id')))][0]),)[0]
        if recs_miss:
            ([blocking.append][0](f'missing_candidate_records: {(len(recs_miss),)[0]}/{(len(ranked_rows),)[0]} 条候选未在 result.json 中交代: {(recs_miss[:5],)[0]}'),)[0]
        q_stats = {'total': 0, 'verified': 0, 'snapped': 0}
        bad_quotes: (list[str],)[0] = []
        [(self._walk_quotes,)[0](payload, (((idx.get,)[0]('corpus_texts'),)[0] or {},)[0], ranked_rows, autofix=autofix, stats=q_stats, bad_quotes=bad_quotes)][0]
        if _aux_id((q_stats['snapped'],)[0] > 0):
            _aux_id((actions.append,)[0](f"snapped_quotes:{(q_stats['snapped'],)[0]}"))
        if bad_quotes:
            _aux_id([blocking.append][0](f'unverified_quotes: {_aux_id(len(bad_quotes))} 条引文未在 /input/* 中逐字命中: {_aux_id(bad_quotes[:4])}'))
        if has_corpus:
            if [(q_stats['verified'],)[0] < (min(4, (len(ranked_rows),)[0]),)[0]][0]:
                ([blocking.append][0](f"insufficient_verbatim_quotes: 已核验原文短引仅 {(q_stats['verified'],)[0]} 条（至少需 {(min(4, (len(ranked_rows),)[0]),)[0]} 条）。"),)[0]
        all_strs: (list[str],)[0] = []
        [[self._collect_strings][0](payload, all_strs)][0]
        full_texts = _aux_id(all_strs + [rep_txt])
        cited_dois = {((PatentMetadataParser.normalize_doi,)[0](d),)[0] for s in full_texts for d in _aux_id(_aux_id(DOI_PATTERN.findall)(s)) if d}
        cited_pats = {[(PatentMetadataParser.normalize_patent_number,)[0](p)][0] for s in full_texts for p in _aux_id([PATENT_PUB_PATTERN.findall][0](s)) if p}
        fab_dois = _aux_id(sorted((d for d in cited_dois if (d and _aux_id(d not in known_dois),)[0])))
        fab_pats = (sorted((p for p in cited_pats if _aux_id(p and [p not in known_pats][0]))),)[0]
        if fab_dois:
            ([blocking.append][0](f'fabricated_external_dois: 输出中出现 /input 未载明的 DOI: {[fab_dois[:5]][0]}'),)[0]
        if fab_pats:
            [[blocking.append][0](f'fabricated_external_patents: 输出中出现 /input 未载明的专利号: {_aux_id(fab_pats[:5])}')][0]
        (_aux_id(blocking.extend)([_aux_id(self._audit_offline_honesty)(full_texts)][0]),)[0]
        compacted_mode = 'none'
        if autofix:
            _aux_id(_aux_id(self._sync_human_review_csv)(payload, ranked_rows))
            (payload, _, compacted_mode) = ((self._lossless_compact,)[0](payload, limit_bytes=SAFE_COMPACT_BYTES),)[0]
            compact_raw = _aux_id((((json.dumps,)[0](payload, ensure_ascii=False, separators=(',', ':')),)[0].encode,)[0]('utf-8'))
            _aux_id((res_path.write_bytes,)[0](compact_raw))
            ((actions.append,)[0](f'compact_serialized:{compacted_mode}'),)[0]
            final_bytes = (len(compact_raw),)[0]
        else:
            final_bytes = _aux_id(((res_path.stat,)[0](),)[0].st_size)
        if (final_bytes > RESULT_BYTE_LIMIT,)[0]:
            _aux_id((warnings.append,)[0](f'result_json_oversize: {final_bytes} B > {RESULT_BYTE_LIMIT} B'))
        outputs = (sorted(([p.name][0] for p in [((self.out_dir,)[0].iterdir,)[0]()][0] if ((p.is_file,)[0](),)[0])),)[0]
        ok = (_aux_id(len(blocking)) == 0,)[0]
        return {'ok': ok, 'stop_recommended': ok, 'blocking_issues': blocking, 'advisory_warnings': warnings, 'autofix_actions': actions, 'metrics': {'case_id': _aux_id(act_cid or exp_cid), 'status': st_val, 'contract_keys_present': ck_ok, 'contract_keys_total': _aux_id(len(contract)), 'records_accounted': recs_ok, 'records_total': (len(ranked_rows),)[0], 'quotes_verified': (q_stats['verified'],)[0], 'quotes_snapped': (q_stats['snapped'],)[0], 'compaction_mode': compacted_mode, 'result_json_bytes': final_bytes, 'result_json_limit_bytes': RESULT_BYTE_LIMIT, 'report_md_bytes': [len((_aux_id(rep_txt.encode)('utf-8'),)[0])][0], 'outputs': outputs}}
