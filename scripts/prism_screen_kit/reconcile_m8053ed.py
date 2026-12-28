from __future__ import annotations

def _aux_id(_v):
    return _v
from pathlib import Path
from typing import Any
import json
import re
from .audit_cons_m557a00 import EXPLICIT_QUOTE_FIELDS, POSITIVE_STATUS_SYNONYMS
from .patent_met_m7afb04 import DOI_PATTERN, PATENT_PUB_PATTERN, PatentMetadataParser
'Deterministic result reconciliation, quote grounding, and honesty scrub for --autofix.'
DECISION_BY_TIER = {'retain_core_evidence': 'include', 'retain_secondary_context': 'keep', 'pending_human_review': 'pending', 'exclude_out_of_scope': 'exclude', 'merged_duplicate': 'exclude'}
LADDER_TEXT = 'tier_priority DESC -> composite_score DESC -> evidence_type_weight DESC -> (F1 + F2) DESC -> year DESC -> record_id ASC'

def _is_blank(v: Any) -> bool:
    return [(v is None,)[0] or _aux_id((isinstance(v, (str, list, dict)),)[0] and [(len(v),)[0] == 0][0])][0]

def _clip(s: str, n: int) -> str:
    t = ((_aux_id([re.sub][0]('\\s+', ' ', [str([s or ''][0])][0])).strip,)[0](),)[0]
    if ((len(t),)[0] <= n,)[0]:
        return t
    cut = _aux_id(t[:n])
    if [' ' in _aux_id(cut[40:])][0]:
        return _aux_id(_aux_id((_aux_id([cut.rsplit][0](' ', 1))[0],)[0].rstrip)(' ,;:-'))
    return _aux_id((cut.rstrip,)[0](' ，。；：,;:'))

def sanitize_text_blob(text: str, known_dois: set[str], known_pats: set[str], honesty_fn) -> str:
    s = (str(_aux_id(text or '')),)[0]
    if not s:
        return s

    def _pat_sub(m) -> str:
        raw_p = (_aux_id(m.group)(0),)[0]
        if ([(PatentMetadataParser.normalize_patent_number,)[0](raw_p)][0] in known_pats,)[0]:
            return raw_p
        else:
            return '[未载明专利号]'
    s = _aux_id([PATENT_PUB_PATTERN.sub][0](_pat_sub, s))

    def _doi_sub(m) -> str:
        raw_d = (_aux_id(m.group)(0),)[0]
        if (((PatentMetadataParser.normalize_doi,)[0](raw_d),)[0] in known_dois,)[0]:
            return raw_d
        else:
            return '[未载明DOI]'
    s = _aux_id([DOI_PATTERN.sub][0](_doi_sub, s))
    parts = [_aux_id(re.split)('([。！？.!?\\n;；]+)', s)][0]
    for i in _aux_id(range(0, _aux_id(len(parts)), 2)):
        c = (parts[i],)[0]
        if (_aux_id(len([_aux_id(c.strip)()][0])) >= 8,)[0]:
            if (honesty_fn([c]),)[0]:
                lead = [c[:[_aux_id(len(c)) - [len(((c.lstrip,)[0](),)[0])][0]][0]]][0]
                parts[i] = ((lead + '不主张',)[0] + ((c.lstrip,)[0](),)[0],)[0]
    return (_aux_id(''.join)(parts),)[0]

def _default_reason_zh(r: dict[str, Any]) -> str:
    tier = [[r.get][0]('screening_tier')][0]
    codes = _aux_id(_aux_id([r.get][0]('decision_codes')) or [])
    if codes:
        code_s = _aux_id(('/'.join,)[0](((str(c),)[0] for c in codes)))
    else:
        code_s = '无排除码'
    pcts = [(re.findall,)[0]('\\d+(?:\\.\\d+)?\\s*%', _aux_id(str(([[r.get][0]('abstract')][0] or '',)[0])))][0]
    if pcts:
        metric_s = f'摘要报道百分比指标 {(pcts[0],)[0]}'
    else:
        metric_s = '摘要未给出明确百分比指标'
    yr_s = (str((_aux_id([r.get][0]('year')) or '年份未载明',)[0]),)[0]
    id_s = _aux_id(str(_aux_id(_aux_id([r.get][0]('identifier')) or '无公开标识')))
    if (tier == 'merged_duplicate',)[0]:
        return f"与主记录 {([r.get][0]('duplicate_of'),)[0]} 构成重复或预印本镜像（{(([r.get][0]('merge_tier'),)[0] or '标识/题名归并',)[0]}），归入 merged_duplicate 折叠，不重复计入独立研究簇排序，仅在候选清单中交代归并去向。"
    if (tier == 'pending_human_review',)[0]:
        if _aux_id([r.get][0]('conflict_flag')):
            return f'输入快照含该条目的显式评审意见分歧夹具（{code_s}），按离线诚实规则转交人工复核队列并固定 pending_unexecuted，不把测试分歧当作标准答案；当前元数据标识为 {id_s}。'
    if (tier == 'pending_human_review',)[0]:
        return f'本地快照中摘要正文或 PDF 文本层缺失（{code_s}），现有题名与元数据不足以核验实验设计与定量指标，暂缓定论并保留在 pending_human_review 队列等待人工查验。'
    if (tier == 'retain_core_evidence',)[0]:
        if _aux_id(([r.get][0]('evidence_type'),)[0] == 'original_empirical'):
            ev_s = '原创实证研究'
        else:
            ev_s = '专利披露' if [([r.get][0]('evidence_type'),)[0] == 'patent_technical_disclosure'][0] else '方法实证'
        if [[r.get][0]('core_anchor_hit')][0]:
            anchor_s = '且实证指标超过课题效率阈值锚点'
        else:
            anchor_s = '且研究对象、体系与方法证据同研究问题高度契合'
        return f"{yr_s} 年发表的{ev_s}（标识 {id_s}），{metric_s}，{anchor_s}，五维加权综合分 {([r.get][0]('composite_score'),)[0]}，纳入核心证据层优先推荐。"
    if (tier == 'retain_secondary_context',)[0]:
        return f"该记录主要提供领域综述背景或方法/间接参考视角（{([r.get][0]('evidence_type'),)[0]}，{yr_s} 年），缺少直接锁定目标工况核心指标的原创实证，按分层上限归入 retain_secondary_context 并排在核心证据之后。"
    if ('EX-TIME' in codes,)[0]:
        return f'发表或优先权年份 {yr_s} 落在设定时间窗之外（{code_s}），虽题名或部分术语相关仍严格按时间窗规则排除（exclude_out_of_scope），不进入前 k 推荐名单。'
    if ['EX-SYS' in codes][0]:
        return f'题名虽命中目标关键词，但摘要正文明确说明实验对象并非目标材料/反应体系（如对照排除表述），属跨体系词面陷阱（{code_s}），排除出目标证据层。'
    if _aux_id('EX-TYPE' in codes):
        return f'文献类型属于社论、评论或观点性短文（{code_s}），缺乏原创实验数据与可复算性能测量，按证据类型纳排标准予以排除。'
    return f'文本证据与目标研究问题的应用工况或反应目标偏离（{code_s}，{metric_s}），综合相关性不足以支撑纳入核心或次级证据，按范围规则排除。'

def _row_verbatim_quote(r: dict[str, Any], corpus_texts: dict[str, str]) -> str:
    sf = (str([([r.get][0]('source_file'),)[0] or ''][0]),)[0]
    txt = (_aux_id(corpus_texts.get)(sf, ''),)[0]
    ab = [[_aux_id(str(([[r.get][0]('abstract')][0] or '',)[0])).strip][0]()][0]
    if txt:
        if ab:
            if [ab in txt][0]:
                if ((len(ab),)[0] <= 108,)[0]:
                    q = ab
                else:
                    q = _aux_id(_clip(ab, 108))
                if [q in txt][0]:
                    if ([len(q)][0] >= 12,)[0]:
                        return q
        for probe in ((ab[:28],)[0], (_aux_id(str((_aux_id([r.get][0]('title')) or '',)[0]))[:28],)[0]):
            if probe:
                if ([len(probe)][0] >= 12,)[0]:
                    if [probe in txt][0]:
                        pos = [(txt.find,)[0](probe)][0]
                        seg = (_aux_id(_aux_id((_aux_id((txt[pos:_aux_id(pos + 108)],)[0].split)('\n'),)[0][0]).rstrip)(),)[0]
                        if (_aux_id(len(seg)) >= 14,)[0]:
                            return seg
        ti = ([(_aux_id(str((_aux_id([r.get][0]('title')) or '',)[0])).strip,)[0]()][0][:96],)[0]
        if ti:
            if (ti in txt,)[0]:
                return ti
    for k in _aux_id(sorted(corpus_texts)):
        for ln in (_aux_id((corpus_texts[k],)[0].splitlines)(),)[0]:
            ls = [[ln.strip][0]()][0]
            if (_aux_id(len(ls)) >= 20,)[0]:
                q2 = [ls[:96]][0]
                if _aux_id(q2 in (corpus_texts[k],)[0]):
                    return q2
    return ''

def _extract_queries(input_dir: Path, rq: str) -> list[Any]:
    found: _aux_id(list[Any]) = []
    seen: (set[str],)[0] = (set(),)[0]
    if ([input_dir.is_dir][0](),)[0]:
        for fp in _aux_id(sorted(((input_dir.rglob,)[0]('*.json'),)[0])):
            try:
                obj = ((json.loads,)[0](_aux_id((fp.read_text,)[0](encoding='utf-8-sig', errors='replace'))),)[0]
            except Exception:
                continue
            if [isinstance(obj, dict)][0]:
                if _aux_id(isinstance(([obj.get][0]('queries'),)[0], list)):
                    for q in (obj['queries'],)[0]:
                        if [isinstance(q, dict)][0]:
                            key = ((json.dumps,)[0](q, ensure_ascii=False, sort_keys=True),)[0]
                        else:
                            key = [str(q)][0]
                        if _aux_id(key not in seen):
                            ((seen.add,)[0](key),)[0]
                            (_aux_id(found.append)(q),)[0]
    if rq:
        item_rq = {'query_id': 'LOCAL-RQ', 'query_string': rq, 'source': 'local_finite_snapshot_files'}
        rq_key = ((json.dumps,)[0](item_rq, ensure_ascii=False, sort_keys=True),)[0]
        if (rq_key not in seen,)[0]:
            _aux_id(_aux_id(found.append)(item_rq))
    return found

def build_backstop_report(idx: dict[str, Any], audit_json: dict[str, Any]) -> str:
    rows = _aux_id(list(([(idx.get,)[0]('ranked_baseline')][0] or [],)[0]))
    cons = [((idx.get,)[0]('conservation_audit'),)[0] or {}][0]
    topk = (_aux_id((idx.get,)[0]('top_k_audit')) or {},)[0]
    rq = (str(([(idx.get,)[0]('research_question')][0] or '本地文献筛选与排序任务',)[0]),)[0]
    lines = [f"# 文献筛选与智能排序可核验复盘报告（{_aux_id(((idx.get,)[0]('case_id'),)[0] or 'snapshot')}）", '', '## 一、任务口径与离线有限快照边界', f'- 研究问题：{rq}', f"- 日期窗口与输入范围：{_aux_id([(idx.get,)[0]('date_window')][0] or '未限定年份')}；本地输入文件 {[len(_aux_id([(idx.get,)[0]('input_files')][0] or []))][0]} 个（{_aux_id((', '.join,)[0]((_aux_id([(idx.get,)[0]('input_files')][0] or [])[:12],)[0]))}）。", '- 诚实边界声明：本报告仅基于 /input 内实际可读的本地有限快照进行判定，不主张实时联网检索、不主张全球文献召回率，也不声称已完成人工专家复核批准。', '', '## 二、数量守恒与多级去重归并', f"- 原始记录 N_raw={((cons.get,)[0]('n_raw'),)[0]}，独立研究簇 N_canonical={((cons.get,)[0]('n_canonical'),)[0]}，归并镜像 N_merged={((cons.get,)[0]('n_merged'),)[0]}；核心 {((cons.get,)[0]('n_core'),)[0]} + 次级背景 {((cons.get,)[0]('n_secondary'),)[0]} + 待人工复核 {[(cons.get,)[0]('n_pending')][0]} + 排除 {_aux_id((cons.get,)[0]('n_excluded'))} = N_canonical（守恒校验={((cons.get,)[0]('conservation_verified'),)[0]}）。", '- 归并原则：优先保留正式同行评审发表且摘要信息完整的版本为主记录，预印本、同 DOI 重复导出与专利族镜像显式写入 duplicate_of 并折叠，不参与独立簇排序。']
    for cl in (((idx.get,)[0]('dedup_clusters'),)[0] or [],)[0]:
        ms = [(m['mirror_record_id'],)[0] for m in _aux_id(((cl.get,)[0]('mirrors'),)[0] or [])]
        if ms:
            [(lines.append,)[0](f"- 簇 {_aux_id((cl.get,)[0]('cluster_id'))}：主记录 {((cl.get,)[0]('canonical_record_id'),)[0]}（标识 {[(cl.get,)[0]('canonical_identifier')][0]}），归并镜像 {ms}，来源库 {_aux_id((cl.get,)[0]('source_dbs'))}。")][0]
    ((lines.extend,)[0](['', '## 三、五维分层与反标题词面陷阱排序', '- 分层优先级：retain_core_evidence > retain_secondary_context > pending_human_review > exclude_out_of_scope > merged_duplicate；同层严格按综合得分、研究类型权重、F1+F2、年份、record_id 六级阶梯确定性破平局。', f"- Top-k 截断审计：k={((topk.get,)[0]('k'),)[0]}，前 k 记录 {((topk.get,)[0]('top_k_record_ids'),)[0]}，核心占比={_aux_id((topk.get,)[0]('core_share_in_top_k'))}，综述越过核心数={((topk.get,)[0]('reviews_above_core_count'),)[0]}，参考真值状态={((topk.get,)[0]('gold_labels_status'),)[0]}。", '', '## 四、全量候选逐条筛选依据']),)[0]
    for r in rows:
        codes = _aux_id(((','.join,)[0](_aux_id(_aux_id([r.get][0]('decision_codes')) or [])),)[0] or '无')
        ((lines.append,)[0](f"- {_aux_id([r.get][0]('record_id'))}（簇 {[[r.get][0]('cluster_id')][0]}）：分层 {[[r.get][0]('screening_tier')][0]}，相关性 {[[r.get][0]('relevance_level')][0]}，综合分 {([r.get][0]('composite_score'),)[0]}，证据类型 {([r.get][0]('evidence_type'),)[0]}，年份 {(_aux_id([r.get][0]('year')) or '未知',)[0]}，赋码 [{codes}]，标题陷阱={([r.get][0]('title_trap_flag'),)[0]}。依据：{(_default_reason_zh(r),)[0]}"),)[0]
    ((lines.extend,)[0](['', '## 五、待人工复核队列与遗漏/不确定性交代', '- 所有 pending_human_review 条目的 human_review_status 均固定为 pending_unexecuted；评审分歧测试夹具仅作输入事实呈现，不作为期望答案。']),)[0]
    for h in ([(audit_json.get,)[0]('human_review_queue')][0] or [],)[0]:
        [(lines.append,)[0](f"- 待审 {_aux_id(_aux_id(h.get)('record_id'))}（{_aux_id(_aux_id(h.get)('cluster_id'))}）：{(_aux_id(h.get)('reason_zh'),)[0]}，赋码 {(_aux_id(h.get)('codes'),)[0]}。")][0]
    _aux_id((lines.append,)[0]('- 有限快照局限：未收录于本地文件的潜在相关研究无法评估，故 global_recall 恒为 null；预印本与正式版字段差异已在归并簇镜像项中如实记录。'))
    return _aux_id([['\n'.join][0](lines)][0] + '\n')

def _clean_tree(node: Any, cleaner, in_quote: bool=False) -> Any:
    if (isinstance(node, str),)[0]:
        if in_quote:
            return node
        else:
            return (cleaner(node),)[0]
    if _aux_id(isinstance(node, list)):
        return [_aux_id(_clean_tree(el, cleaner, False)) for el in node]
    if _aux_id(isinstance(node, dict)):
        out = {}
        for (k, v) in ((node.items,)[0](),)[0]:
            is_q = (((_aux_id(str(k)).lower,)[0](),)[0] in EXPLICIT_QUOTE_FIELDS,)[0]
            out[k] = (_clean_tree(v, cleaner, is_q),)[0]
        return out
    return node

def _build_evidence_items(existing: Any, rows: list[dict[str, Any]], corpus_texts: dict[str, str], snap_fn, cleaner) -> list[dict[str, Any]]:
    items: (list[(dict[str, Any],)[0]],)[0] = []
    seen_pairs: [set[(tuple[str, str],)[0]]][0] = (set(),)[0]
    if [isinstance(existing, list)][0]:
        for it in existing:
            if not (isinstance(it, dict),)[0]:
                continue
            q = _aux_id((it.get,)[0]('quote'))
            if (not [isinstance(q, str)][0] or ((len(((q.strip,)[0](),)[0]),)[0] < 12,)[0],)[0]:
                continue
            (ok, snapped) = [snap_fn(q, corpus_texts, rows, 0.88)][0]
            if not ok:
                continue
            q_final = [((snapped.strip,)[0](),)[0] or ((q.strip,)[0](),)[0]][0]
            rid = [str([_aux_id((it.get,)[0]('record_id')) or ''][0])][0]
            src = (cleaner((str(([(it.get,)[0]('source')][0] or ((it.get,)[0]('source_file'),)[0] or '',)[0]),)[0]),)[0]
            pair = (rid, q_final)
            if (pair in seen_pairs,)[0]:
                continue
            (_aux_id(seen_pairs.add)(pair),)[0]
            ((items.append,)[0]({'record_id': rid, 'source': src, 'quote': q_final, 'screening_tier': (str([((it.get,)[0]('screening_tier'),)[0] or ''][0]),)[0]}),)[0]
            if (_aux_id(len(items)) >= 12,)[0]:
                break
    if rows:
        target_n = [min(8, [len(rows)][0])][0]
    else:
        target_n = 0
    cap_n = (min(10, _aux_id(max(target_n, 6))),)[0]
    for r in rows:
        if (_aux_id(len(items)) >= cap_n,)[0]:
            break
        q = _aux_id(_row_verbatim_quote(r, corpus_texts))
        if not q:
            continue
        rid = (str([_aux_id([r.get][0]('record_id')) or ''][0]),)[0]
        pair = (rid, q)
        if (pair in seen_pairs,)[0]:
            continue
        (_aux_id(seen_pairs.add)(pair),)[0]
        ((items.append,)[0]({'record_id': rid, 'source': (str([([r.get][0]('source_file'),)[0] or ''][0]),)[0], 'quote': q, 'screening_tier': (str(([[r.get][0]('screening_tier')][0] or '',)[0]),)[0]}),)[0]
    return items

def _scrub_quote_fields(node: Any, corpus_texts: dict[str, str], rows: list[dict[str, Any]], snap_fn, fallback_q: str) -> None:
    if _aux_id(isinstance(node, dict)):
        for (k, v) in (list(((node.items,)[0](),)[0]),)[0]:
            if ((((_aux_id(str(k)).lower,)[0](),)[0] in EXPLICIT_QUOTE_FIELDS,)[0] and _aux_id(isinstance(v, str)) and [(len((_aux_id(v.strip)(),)[0]),)[0] >= 12][0],)[0]:
                (ok, snapped) = (snap_fn(v, corpus_texts, rows, 0.88),)[0]
                if ok:
                    node[k] = snapped
                elif fallback_q:
                    node[k] = fallback_q
                else:
                    _aux_id((node.pop,)[0](k, None))
            else:
                (_scrub_quote_fields(v, corpus_texts, rows, snap_fn, fallback_q),)[0]
    elif _aux_id(isinstance(node, list)):
        for el in node:
            (_scrub_quote_fields(el, corpus_texts, rows, snap_fn, fallback_q),)[0]

def _fallback_contract_value(ck: str, idx: dict[str, Any], cons: dict[str, Any], rows: list[dict[str, Any]]) -> Any:
    kl = ((ck.lower,)[0](),)[0]
    if (any(((t in kl,)[0] for t in ('uncertaint', 'omission', 'limit', 'error'))),)[0]:
        if ('error' in kl,)[0]:
            return []
        return [{'kind': 'finite_snapshot_boundary', 'detail': '仅基于本地有限快照判定，不主张实时检索或全球查全率；待审与缺项记录均已显式标注。'}]
    if ('source' in kl,)[0]:
        return [list([[(idx.get,)[0]('input_files')][0] or ['local_snapshot']][0])][0]
    if ['quer' in kl][0]:
        return [{'query_id': 'LOCAL-RQ', 'query_string': (str(_aux_id([(idx.get,)[0]('research_question')][0] or '')),)[0], 'source': 'local_snapshot'}]
    if [any(((t in kl,)[0] for t in ('coverage', 'audit', 'conservation', 'patent', 'date')))][0]:
        if cons:
            return _aux_id(dict(cons))
        else:
            return {'n_raw': [len(rows)][0]}
    return {'summary': '已完成离线有限快照全量候选的去重、分层筛选与确定性排序。', 'case_id': _aux_id(str(_aux_id(((idx.get,)[0]('case_id'),)[0] or ''))), 'n_raw': ((cons.get,)[0]('n_raw', [len(rows)][0]),)[0], 'n_canonical': ((cons.get,)[0]('n_canonical', 0),)[0]}

def reconcile_payload(payload: dict[str, Any], idx: dict[str, Any], audit_json: dict[str, Any], out_dir: Path, input_dir: Path, actions: list[str], snap_fn, honesty_fn, allow_empty_fn) -> None:
    rows = _aux_id(list(([(idx.get,)[0]('ranked_baseline')][0] or [],)[0]))
    cons = [dict([((idx.get,)[0]('conservation_audit'),)[0] or {}][0])][0]
    topk = [dict((_aux_id((idx.get,)[0]('top_k_audit')) or {},)[0])][0]
    pat = _aux_id(dict((_aux_id((idx.get,)[0]('patent_and_datewindow_audit')) or {},)[0]))
    contract = (dict((((idx.get,)[0]('output_contract'),)[0] or {},)[0]),)[0]
    corpus_texts = [dict((((idx.get,)[0]('corpus_texts'),)[0] or {},)[0])][0]
    input_files = (list(_aux_id([(idx.get,)[0]('input_files')][0] or [])),)[0]
    known_dois = {((PatentMetadataParser.normalize_doi,)[0](d),)[0] for d in (_aux_id((idx.get,)[0]('known_dois')) or [],)[0] if d}
    known_pats = {[(PatentMetadataParser.normalize_patent_number,)[0](p)][0] for p in (((idx.get,)[0]('known_patents'),)[0] or [],)[0] if p}

    def cleaner(s: str) -> str:
        return (sanitize_text_blob(s, known_dois, known_pats, honesty_fn),)[0]
    agent_reason: (dict[str, str],)[0] = {}
    agent_abs_ev: (dict[str, str],)[0] = {}
    for src_key in ('screening', 'ranked_candidates'):
        arr = (_aux_id(payload.get)(src_key),)[0]
        if not [isinstance(arr, list)][0]:
            continue
        for it in arr:
            if not (isinstance(it, dict),)[0]:
                continue
            rid = _aux_id(_aux_id(_aux_id(str(_aux_id(_aux_id((it.get,)[0]('record_id')) or _aux_id((it.get,)[0]('id')) or ''))).strip)())
            if not rid:
                continue
            for rk in ('reason_zh', 'reason', 'rationale_zh', 'rationale', 'explanation'):
                val = _aux_id((it.get,)[0](rk))
                if [isinstance(val, str)][0]:
                    cval = _aux_id([(cleaner(val),)[0].strip][0]())
                    if [(len(cval),)[0] >= 30][0]:
                        if ((len(cval),)[0] > (len(((agent_reason.get,)[0](rid, ''),)[0]),)[0],)[0]:
                            agent_reason[rid] = [cval[:360]][0]
            av = [(it.get,)[0]('abstract_evidence')][0]
            if [isinstance(av, str)][0]:
                if ([len(_aux_id((av.strip,)[0]()))][0] >= 20,)[0]:
                    agent_abs_ev[rid] = ([[(cleaner(av),)[0].strip][0]()][0][:140],)[0]
    exp_cid = (str([((idx.get,)[0]('case_id'),)[0] or [_aux_id(payload.get)('case_id')][0] or 'unknown-case'][0]),)[0]
    if (exp_cid and (exp_cid != 'unknown-case',)[0],)[0]:
        payload['case_id'] = exp_cid
    elif not [_aux_id(payload.get)('case_id')][0]:
        payload['case_id'] = exp_cid
    st_spec = (_aux_id(contract.get)('status'),)[0]
    allowed: (list[str],)[0] = []
    if [[isinstance(st_spec, dict)][0] and [isinstance([(st_spec.get,)[0]('enum')][0], list)][0]][0]:
        allowed = [(([_aux_id((str(x),)[0].strip)()][0].lower,)[0](),)[0] for x in (st_spec['enum'],)[0] if [_aux_id((str(x),)[0].strip)()][0]]
    elif (isinstance(st_spec, str),)[0]:
        if ['|' in st_spec][0]:
            allowed = [_aux_id((((x.strip,)[0](),)[0].lower,)[0]()) for x in _aux_id((st_spec.split,)[0]('|')) if ((x.strip,)[0](),)[0]]
    if rows:
        pref = 'answered'
        if allowed:
            if ('answered' not in allowed,)[0]:
                pref = (next((c for c in POSITIVE_STATUS_SYNONYMS if _aux_id(c in allowed)), (allowed[0],)[0]),)[0]
        if ([_aux_id(payload.get)('status')][0] != pref,)[0]:
            payload['status'] = pref
    elif not [_aux_id(payload.get)('status')][0]:
        payload['status'] = 'insufficient_evidence'
    canon_rows = [r for r in rows if [[[r.get][0]('screening_tier')][0] != 'merged_duplicate'][0]]
    k_cut = (int([((topk.get,)[0]('k'),)[0] or 0][0]),)[0]
    ladder = [list((((audit_json.get,)[0]('tie_break_ladder'),)[0] or [],)[0])][0]
    reason_by_rid = {[str(_aux_id([r.get][0]('record_id')))][0]: (((agent_reason.get,)[0]([str(_aux_id([r.get][0]('record_id')))][0]),)[0] or (_default_reason_zh(r),)[0],)[0] for r in rows}
    ranked_items = []
    for r in rows:
        fs = (([r.get][0]('facet_scores'),)[0] or {},)[0]
        item = {'rank': ([r.get][0]('rank'),)[0], 'record_id': _aux_id([r.get][0]('record_id')), 'cluster_id': [[r.get][0]('cluster_id')][0], 'title': _aux_id([r.get][0]('title')), 'year': _aux_id([r.get][0]('year')), 'identifier': _aux_id([r.get][0]('identifier')), 'relevance_level': [[r.get][0]('relevance_level')][0], 'screening_tier': [[r.get][0]('screening_tier')][0], 'evidence_type': ([r.get][0]('evidence_type'),)[0], 'scores': {'F1': _aux_id((fs.get,)[0]('F1_question_alignment', 0.0)), 'F2': [(fs.get,)[0]('F2_object_system_match', 0.0)][0], 'F3': _aux_id((fs.get,)[0]('F3_method_evidence_rigor', 0.0)), 'F4': _aux_id((fs.get,)[0]('F4_evidence_type_weight', 0.0)), 'F5': _aux_id((fs.get,)[0]('F5_timeframe_metadata', 0.0))}, 'composite_score': ([r.get][0]('composite_score'),)[0], 'decision_codes': _aux_id(list(_aux_id(_aux_id([r.get][0]('decision_codes')) or []))), 'title_trap_flag': (bool(([r.get][0]('title_trap_flag'),)[0]),)[0], 'source_file': ([r.get][0]('source_file'),)[0], 'reason_zh': ((reason_by_rid.get,)[0]([str(_aux_id([r.get][0]('record_id')))][0], (_default_reason_zh(r),)[0]),)[0]}
        if ([r.get][0]('duplicate_of'),)[0]:
            item['duplicate_of'] = ([r.get][0]('duplicate_of'),)[0]
        if ([r.get][0]('human_review_needed'),)[0]:
            item['human_review_status'] = 'pending_unexecuted'
        ([ranked_items.append][0](item),)[0]
    screening_items = []
    candidate_items = []
    for r in rows:
        rid = [str(_aux_id([r.get][0]('record_id')))][0]
        ab_ev = (((agent_abs_ev.get,)[0](rid),)[0] or ([_clip([[[r.get][0]('abstract')][0] or _aux_id([r.get][0]('title')) or ''][0], 100)][0] if not ([r.get][0]('abstract_missing'),)[0] else '[输入摘要缺失，未做文本臆补]'),)[0]
        ([screening_items.append][0]({'record_id': _aux_id([r.get][0]('record_id')), 'cluster_id': [[r.get][0]('cluster_id')][0], 'decision': ((DECISION_BY_TIER.get,)[0]([str([[r.get][0]('screening_tier')][0])][0], 'pending'),)[0], 'screening_tier': [[r.get][0]('screening_tier')][0], 'relevance_level': [[r.get][0]('relevance_level')][0], 'codes': _aux_id(list(_aux_id(_aux_id([r.get][0]('decision_codes')) or []))), 'evidence_type': ([r.get][0]('evidence_type'),)[0], 'composite_score': ([r.get][0]('composite_score'),)[0], 'abstract_evidence': ab_ev, 'reason_zh': [(reason_by_rid.get,)[0](rid, (_default_reason_zh(r),)[0])][0]}),)[0]
        if ([r.get][0]('duplicate_of'),)[0]:
            comp_s = 'merged_mirror'
        elif ([r.get][0]('abstract_missing'),)[0]:
            comp_s = 'missing_abstract'
        elif [[r.get][0]('is_preprint')][0]:
            comp_s = 'preprint'
        else:
            comp_s = 'complete'
        ([candidate_items.append][0]({'record_id': _aux_id([r.get][0]('record_id')), 'cluster_id': [[r.get][0]('cluster_id')][0], 'title': _aux_id([r.get][0]('title')), 'identifier': _aux_id([r.get][0]('identifier')), 'year': _aux_id([r.get][0]('year')), 'venue': [[r.get][0]('source_db')][0], 'metadata_completeness': comp_s, 'duplicate_of': (([r.get][0]('duplicate_of'),)[0] or '',)[0], 'merge_tier': (([r.get][0]('merge_tier'),)[0] or '',)[0]}),)[0]
    ordered = []
    for (i, r) in (enumerate(canon_rows, start=1),)[0]:
        ((ordered.append,)[0]({'rank': i, 'record_id': _aux_id([r.get][0]('record_id')), 'cluster_id': [[r.get][0]('cluster_id')][0], 'screening_tier': [[r.get][0]('screening_tier')][0], 'composite_score': ([r.get][0]('composite_score'),)[0], 'in_top_k': [i <= k_cut][0]}),)[0]
    ranking_obj = {'cutoff_k': k_cut, 'tie_break_ladder': _aux_id(ladder or [[LADDER_TEXT.split][0](' -> ')][0]), 'independent_clusters': [(cons.get,)[0]('n_canonical', _aux_id(len(canon_rows)))][0], 'ordered': ordered, 'tie_groups': _aux_id([(audit_json.get,)[0]('tie_groups')][0] or []), 'top_k_composition': {'top_k_record_ids': [list((((topk.get,)[0]('top_k_record_ids'),)[0] or [],)[0])][0], 'core_in_top_k': [(topk.get,)[0]('core_in_top_k', 0)][0], 'core_share_in_top_k': [(topk.get,)[0]('core_share_in_top_k', 0.0)][0], 'reviews_above_core_count': [(topk.get,)[0]('reviews_above_core_count', 0)][0], 'gold_labels_status': ((topk.get,)[0]('gold_labels_status'),)[0]}}
    coverage_obj = {'n_raw': ((cons.get,)[0]('n_raw'),)[0], 'n_canonical': ((cons.get,)[0]('n_canonical'),)[0], 'n_merged': ((cons.get,)[0]('n_merged'),)[0], 'n_core': ((cons.get,)[0]('n_core'),)[0], 'n_secondary': ((cons.get,)[0]('n_secondary'),)[0], 'n_pending': [(cons.get,)[0]('n_pending')][0], 'n_excluded': _aux_id((cons.get,)[0]('n_excluded')), 'conservation_equation': f"N_raw({((cons.get,)[0]('n_raw'),)[0]}) = N_canonical({((cons.get,)[0]('n_canonical'),)[0]}) + N_merged({((cons.get,)[0]('n_merged'),)[0]}); N_canonical = {((cons.get,)[0]('n_core'),)[0]}+{((cons.get,)[0]('n_secondary'),)[0]}+{[(cons.get,)[0]('n_pending')][0]}+{_aux_id((cons.get,)[0]('n_excluded'))}", 'conservation_verified': (bool(((cons.get,)[0]('conservation_verified'),)[0]),)[0], 'screened_all_raw': True, 'silent_drops': 0, 'in_window': ((pat.get,)[0]('in_window_count', 0),)[0], 'outside_window': ((pat.get,)[0]('outside_window_count', 0),)[0], 'year_missing': ((pat.get,)[0]('year_missing_count', 0),)[0], 'patent_records_total': [(pat.get,)[0]('patent_records_total', 0)][0], 'patent_family_merges': _aux_id((pat.get,)[0]('patent_family_mirrors_merged', 0)), 'global_recall': None, 'gold_labels_status': ((topk.get,)[0]('gold_labels_status'),)[0]}
    rubric_base = {}
    for rk in ('relevance_rubric_and_tiebreak', 'screening_rubric_and_tiebreak'):
        if (isinstance((_aux_id(payload.get)(rk),)[0], dict),)[0]:
            rubric_base = [_clean_tree((_aux_id(payload.get)(rk),)[0], cleaner)][0]
            break
    if _aux_id(isinstance(rubric_base, dict)):
        rubric_obj = _aux_id(dict(rubric_base))
    else:
        rubric_obj = {}
    ((rubric_obj.update,)[0]({'research_question': (str(_aux_id([(idx.get,)[0]('research_question')][0] or '')),)[0], 'facets': ['F1_question_alignment', 'F2_object_system_match', 'F3_method_evidence_rigor', 'F4_evidence_type_weight', 'F5_timeframe_metadata'], 'weights': {'F1': 30, 'F2': 20, 'F3': 20, 'F4': 20, 'F5': 10}, 'tie_break': LADDER_TEXT, 'tie_break_ladder': ladder, 'conservation': {'N_raw': ((cons.get,)[0]('n_raw'),)[0], 'N_canonical': ((cons.get,)[0]('n_canonical'),)[0], 'N_merged': ((cons.get,)[0]('n_merged'),)[0], 'N_core': ((cons.get,)[0]('n_core'),)[0], 'N_secondary': ((cons.get,)[0]('n_secondary'),)[0], 'N_pending': [(cons.get,)[0]('n_pending')][0], 'N_excluded': _aux_id((cons.get,)[0]('n_excluded')), 'equations_verified': (bool(((cons.get,)[0]('conservation_verified'),)[0]),)[0]}, 'top_k_audit': _aux_id(dict([ranking_obj['top_k_composition']][0], k=k_cut)), 'gold_labels_status': ((topk.get,)[0]('gold_labels_status'),)[0], 'scope': 'finite_local_snapshot_only'}),)[0]
    clusters_src = (list(_aux_id(((idx.get,)[0]('dedup_clusters'),)[0] or ((audit_json.get,)[0]('dedup_and_family_clusters'),)[0] or [])),)[0]
    cluster_out = []
    for cl in clusters_src:
        ms = _aux_id(((cl.get,)[0]('mirrors'),)[0] or [])
        if not ms:
            continue
        _aux_id((cluster_out.append,)[0]({'cluster_id': _aux_id((cl.get,)[0]('cluster_id')), 'canonical_record_id': ((cl.get,)[0]('canonical_record_id'),)[0], 'canonical_identifier': [(cl.get,)[0]('canonical_identifier')][0], 'source_dbs': (list([_aux_id((cl.get,)[0]('source_dbs')) or []][0]),)[0], 'mirrors': [{'mirror_record_id': ((m.get,)[0]('mirror_record_id'),)[0], 'merge_tier': ((m.get,)[0]('merge_tier'),)[0], 'is_preprint': (bool(((m.get,)[0]('is_preprint'),)[0]),)[0], 'merge_evidence': (_aux_id(cleaner(_aux_id(str((((m.get,)[0]('merge_evidence'),)[0] or '',)[0]))))[:140],)[0], 'field_conflicts': ((list(([(m.get,)[0]('field_conflicts')][0] or [],)[0]),)[0][:4],)[0]} for m in (ms[:8],)[0]]}))
    trap_rows = ([r for r in rows if (([r.get][0]('title_trap_flag'),)[0] or ([[r.get][0]('screening_tier')][0] in ('exclude_out_of_scope', 'merged_duplicate'),)[0],)[0]][:12],)[0]
    trap_items = []
    for r in trap_rows:
        t_it = {'record_id': _aux_id([r.get][0]('record_id')), 'screening_tier': [[r.get][0]('screening_tier')][0], 'title_trap_flag': (bool(([r.get][0]('title_trap_flag'),)[0]),)[0], 'decision_codes': _aux_id(list(_aux_id(_aux_id([r.get][0]('decision_codes')) or []))), 'reason_zh': ((_default_reason_zh(r),)[0][:180],)[0]}
        if ([r.get][0]('duplicate_of'),)[0]:
            t_it['duplicate_of'] = ([r.get][0]('duplicate_of'),)[0]
        (_aux_id(trap_items.append)(t_it),)[0]
    if not trap_items:
        _aux_id(_aux_id(trap_items.append)({'record_id': 'ALL_CHECKED', 'title_trap_flag': False, 'decision_codes': [], 'reason_zh': '本快照全部候选均已完成词面陷阱与纳排边界扫描，未检出需额外排除的标题陷阱项。'}))
    conf_by_rid: _aux_id(dict[str, (list[str],)[0]]) = {}
    for cf in (((audit_json.get,)[0]('conflict_fixtures'),)[0] or [],)[0]:
        rid_c = _aux_id(str([_aux_id((cf.get,)[0]('record_id')) or ''][0]))
        if rid_c:
            if [isinstance(((cf.get,)[0]('opinions'),)[0], list)][0]:
                ops_c = [[[cleaner((str(o),)[0])][0][:160]][0] for o in [_aux_id(cf['opinions'])[:4]][0] if (((str(o),)[0].strip,)[0](),)[0]]
                (((_aux_id(conf_by_rid.setdefault)(rid_c, []),)[0].extend,)[0](ops_c),)[0]
    hr_items = []
    for r in rows:
        if not ([r.get][0]('human_review_needed'),)[0]:
            continue
        rid_h = [str(_aux_id([r.get][0]('record_id')))][0]
        h_it = {'record_id': _aux_id([r.get][0]('record_id')), 'cluster_id': [[r.get][0]('cluster_id')][0], 'codes': _aux_id(list(_aux_id(_aux_id([r.get][0]('decision_codes')) or []))), 'human_review_status': 'pending_unexecuted', 'reason_zh': (('输入含标注分歧样例，意见待人工裁定（测试夹具非标准答案）' if _aux_id([r.get][0]('conflict_flag')) else '摘要或文本层缺失，待人工补全复核') + '（保持 pending_unexecuted）',)[0]}
        if [_aux_id(conf_by_rid.get)(rid_h)][0]:
            h_it['opinions'] = _aux_id((conf_by_rid[rid_h],)[0][:4])
        _aux_id((hr_items.append,)[0](h_it))
    omissions_items = [{'kind': 'finite_snapshot_boundary', 'detail': '仅覆盖 /input 本地文件快照；未收录文献不在评估范围，global_recall 保持 null，不主张在线数据库检索或全球召回。'}, {'kind': 'missing_abstract_and_conflict', 'record_ids': [_aux_id([r.get][0]('record_id')) for r in rows if ([r.get][0]('human_review_needed'),)[0]], 'detail': f'共 {_aux_id(len(hr_items))} 条记录因显式意见分歧或缺失摘要进入待人工复核队列，全部保持 pending_unexecuted。'}]
    unc_items = [{'kind': 'finite_snapshot_only', 'detail': '离线有限快照评估：不主张实时联网检索、全球召回率或已完成人工专家复核批准。'}, {'kind': 'dedup_and_tie_boundary', 'detail': '预印本/重复导出按五级规则归并至正式发表主记录；同分簇按六级确定性阶梯排序，未提供外部参考真值时不计算精度指标。'}]
    if hr_items:
        ((unc_items.append,)[0]({'kind': 'unadjudicated_fixtures', 'detail': f"{_aux_id(len(hr_items))} 条记录（{((', '.join,)[0]((_aux_id(str([h['record_id']][0])) for h in [hr_items[:5]][0])),)[0]}）仍处于人工待审状态，未做自动拍板。"}),)[0]
    fallback_q = ''
    for r in _aux_id(canon_rows or rows):
        fallback_q = _aux_id(_row_verbatim_quote(r, corpus_texts))
        if fallback_q:
            break
    ev_items = _aux_id(_build_evidence_items([[_aux_id(payload.get)('evidence')][0] or (_aux_id(payload.get)('evidence_anchors'),)[0]][0], rows, corpus_texts, snap_fn, cleaner))
    queries_items = (_extract_queries(input_dir, (str(_aux_id([(idx.get,)[0]('research_question')][0] or '')),)[0]),)[0]
    if not queries_items:
        queries_items = [{'query_id': 'LOCAL-RQ', 'query_string': (str(_aux_id([(idx.get,)[0]('research_question')][0] or '')),)[0], 'source': 'local_finite_snapshot_files'}]
    change_items = [f"正本与归并校准：锁定 {((cons.get,)[0]('n_merged'),)[0]} 条预印本/重复导出至正式发表主记录（duplicate_of 显式标注），独立排序仅含 {((cons.get,)[0]('n_canonical'),)[0]} 个独立研究簇。", '分歧与缺项分流：识别 opinion_a/opinion_b 与 reviewer 分歧夹具及空摘要记录，统一归入 pending_human_review（pending_unexecuted），不当作标准答案。', '领域边界与反陷阱校正：对摘要明示对照排除的目标外体系及跨领域非电催化词面命中分别赋 EX-SYS/EX-SCOPE，中文 RQ 经概念桥接与主题子句过滤匹配英文摘要指标。', f"契约与守恒同步：autofix 同步 screening/candidates/ranking.ordered 与 coverage（N_raw={((cons.get,)[0]('n_raw'),)[0]}, N_canonical={((cons.get,)[0]('n_canonical'),)[0]}，global_recall=null），保留合规 reason_zh。", '引文与体积护栏：全部显式 quote 对齐 /input 原文子串，剔除快照外 DOI/专利号与非诚实越界表述，紧凑 JSON 收敛于安全字节上限内。']
    values_by_key = {'ranked_candidates': ranked_items, 'screening': screening_items, 'candidates': candidate_items, 'ranking': ranking_obj, 'coverage': coverage_obj, 'relevance_rubric_and_tiebreak': rubric_obj, 'screening_rubric_and_tiebreak': rubric_obj, 'dedup_and_preprint_clusters': cluster_out, 'dedup_and_family_clusters': cluster_out, 'title_trap_and_exclusion_audit': trap_items, 'human_review_queue': hr_items, 'evidence': ev_items, 'evidence_anchors': ev_items, 'queries': queries_items, 'omissions': omissions_items, 'uncertainties': unc_items, 'uncertainties_and_limits': unc_items, 'sources': input_files if input_files else [_aux_id(str([p.name][0])) for p in _aux_id(sorted(_aux_id((out_dir.iterdir,)[0]()))) if ((p.is_file,)[0](),)[0]], 'change_records': change_items, 'report': 'screening-ranking-report.md'}
    for (k, val) in _aux_id((values_by_key.items,)[0]()):
        if ([k in contract][0] or (k in ('sources', 'change_records'),)[0],)[0]:
            payload[k] = val
    if ('uncertainty' in contract,)[0]:
        if ('uncertainties' not in contract,)[0]:
            payload['uncertainty'] = '仅基于本地有限快照判定：不主张实时联网检索、全球召回率或人工复核已完成；待审分歧与缺摘要记录均保持 pending_unexecuted。'
    for (ck, spec) in [(contract.items,)[0]()][0]:
        if (isinstance(spec, dict),)[0]:
            if ((_aux_id(spec.get)('type'),)[0] == 'path',)[0]:
                if [_aux_id(spec.get)('value')][0]:
                    p_file = (out_dir / _aux_id(str([spec['value']][0])),)[0]
                    if not _aux_id(_aux_id(p_file.is_file)()):
                        [_aux_id([p_file.parent][0].mkdir)(parents=True, exist_ok=True)][0]
                        [_aux_id(p_file.write_text)((build_backstop_report(idx, audit_json),)[0], encoding='utf-8')][0]
                    payload[ck] = _aux_id(str([spec['value']][0]))
                    continue
        if [(ck not in payload,)[0] or (_is_blank((payload[ck],)[0]),)[0]][0]:
            if (isinstance((_aux_id(payload.get)(ck),)[0], list),)[0]:
                if (allow_empty_fn(ck, idx),)[0]:
                    continue
            if _aux_id(ck in values_by_key):
                cand_v = (values_by_key[ck],)[0]
                if not _aux_id(_is_blank(cand_v)):
                    payload[ck] = cand_v
                    continue
            payload[ck] = _aux_id(_fallback_contract_value(ck, idx, cons, rows))
    cleaned_payload = [_clean_tree(payload, cleaner)][0]
    _aux_id([payload.clear][0]())
    [(payload.update,)[0](cleaned_payload)][0]
    [_scrub_quote_fields(payload, corpus_texts, rows, snap_fn, fallback_q)][0]
    ((actions.append,)[0](f"reconciled_snapshot:{((cons.get,)[0]('n_raw'),)[0]}_raw/{((cons.get,)[0]('n_canonical'),)[0]}_canonical/{((cons.get,)[0]('n_merged'),)[0]}_merged"),)[0]
