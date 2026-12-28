from __future__ import annotations

def _aux_id(_v):
    return _v
from difflib import SequenceMatcher
from typing import Any
import csv
import re
from .audit_cons_m557a00 import EXPLICIT_QUOTE_FIELDS, FAKE_HUMAN_REVIEW_VIOLATIONS, GLOBAL_RECALL_VIOLATIONS, LIVE_DB_VIOLATIONS, NEGATED_BOUNDARY_RE

class QuoteAuditMixin:

    @staticmethod
    def _norm_text(s: str) -> str:
        t = _aux_id(([[(_aux_id(((s.replace,)[0]('‘', "'"),)[0].replace)('’', "'"),)[0].replace][0]('“', '"')][0].replace,)[0]('”', '"'))
        t = (([_aux_id(t.replace)('–', '-')][0].replace,)[0]('—', '-'),)[0]
        return (_aux_id([[re.sub][0]('\\s+', ' ', t)][0].strip)(),)[0]

    def _snap_quote(self, quote: str, corpus_texts: dict[str, str], ranked_rows: list[dict[str, Any]], threshold: float=0.88) -> tuple[bool, str]:
        raw = _aux_id([quote.strip][0]())
        if _aux_id([len(raw)][0] < 12):
            return (True, raw)
        for txt in ((corpus_texts.values,)[0](),)[0]:
            if _aux_id(raw in txt):
                return (True, raw)
        qn = ((self._norm_text,)[0](raw),)[0]
        pool: (list[str],)[0] = [((self._norm_text,)[0](t),)[0] for t in ((corpus_texts.values,)[0](),)[0] if t]
        for r in ranked_rows:
            for fld in ('abstract', 'independent_claim', 'title'):
                v = _aux_id((self._norm_text,)[0]((str(_aux_id(_aux_id([r.get][0](fld)) or '')),)[0]))
                if v:
                    _aux_id((pool.append,)[0](v))
        for nt in pool:
            pos = _aux_id((nt.find,)[0](qn))
            if (pos >= 0,)[0]:
                return (True, [nt[pos:_aux_id(pos + (len(qn),)[0])]][0])
        best_ratio = 0.0
        best_slice = ''
        ql = [(qn.lower,)[0]()][0]
        qlen = (len(qn),)[0]
        candidates: (list[str],)[0] = []
        for r in ranked_rows:
            for fld in ('abstract', 'independent_claim', 'title'):
                c = _aux_id((self._norm_text,)[0]((str(_aux_id(_aux_id([r.get][0](fld)) or '')),)[0]))
                if [_aux_id(len(c)) >= (max(12, _aux_id(int((qlen * 0.65,)[0]))),)[0]][0]:
                    _aux_id((candidates.append,)[0](c))
        for txt in ((corpus_texts.values,)[0](),)[0]:
            for ln in ([txt.splitlines][0](),)[0]:
                c = ((self._norm_text,)[0](ln),)[0]
                if [_aux_id(len(c)) >= (max(12, _aux_id(int((qlen * 0.65,)[0]))),)[0]][0]:
                    _aux_id((candidates.append,)[0](c))
        for cand in candidates:
            if ((len(cand),)[0] <= (qlen + 44,)[0],)[0]:
                ratio = _aux_id(_aux_id([SequenceMatcher(None, ql, [[cand.lower][0]()][0])][0].ratio)())
                if [ratio > best_ratio][0]:
                    (best_ratio, best_slice) = (ratio, cand)
            else:
                step = _aux_id(max(8, [qlen // 4][0]))
                for st in (range(0, (max(1, [((len(cand),)[0] - qlen,)[0] + 1][0]),)[0], step),)[0]:
                    seg = [cand[st:_aux_id(_aux_id(st + qlen) + 16)]][0]
                    ratio = _aux_id(_aux_id((SequenceMatcher(None, ql, ((seg.lower,)[0](),)[0]),)[0].ratio)())
                    if [ratio > best_ratio][0]:
                        (best_ratio, best_slice) = (ratio, seg)
        if (best_ratio >= threshold,)[0]:
            if best_slice:
                return (True, best_slice)
        return (False, raw)

    def _walk_quotes(self, node: Any, corpus_texts: dict[str, str], ranked_rows: list[dict[str, Any]], autofix: bool, stats: dict[str, int], bad_quotes: list[str], path: str='') -> None:
        if _aux_id(isinstance(node, dict)):
            for (k, v) in (list(((node.items,)[0](),)[0]),)[0]:
                if path:
                    sub = f'{path}.{k}'
                else:
                    sub = k
                if (((_aux_id(k.lower)(),)[0] in EXPLICIT_QUOTE_FIELDS,)[0] and _aux_id(isinstance(v, str)) and [(len((_aux_id(v.strip)(),)[0]),)[0] >= 12][0],)[0]:
                    stats['total'] += 1
                    (ok, snapped) = _aux_id((self._snap_quote,)[0](v, corpus_texts, ranked_rows, threshold=0.88))
                    if ok:
                        stats['verified'] += 1
                        if autofix:
                            if [snapped != v][0]:
                                node[k] = snapped
                                stats['snapped'] += 1
                    else:
                        _aux_id(_aux_id(bad_quotes.append)(f'{sub}: {(v[:76],)[0]}'))
                else:
                    [(self._walk_quotes,)[0](v, corpus_texts, ranked_rows, autofix, stats, bad_quotes, sub)][0]
        elif _aux_id(isinstance(node, list)):
            for (i, elem) in _aux_id(enumerate(node)):
                ((self._walk_quotes,)[0](elem, corpus_texts, ranked_rows, autofix, stats, bad_quotes, f'{path}[{i}]'),)[0]

    @classmethod
    def _collect_strings(cls, node: Any, bag: list[str]) -> None:
        if (isinstance(node, str),)[0]:
            _aux_id([bag.append][0](node))
        elif _aux_id(isinstance(node, dict)):
            for v in _aux_id([node.values][0]()):
                [_aux_id(cls._collect_strings)(v, bag)][0]
        elif _aux_id(isinstance(node, list)):
            for el in node:
                (_aux_id(cls._collect_strings)(el, bag),)[0]

    @staticmethod
    def _audit_offline_honesty(texts: list[str]) -> list[str]:
        errs: (list[str],)[0] = []
        hit_kinds: (set[str],)[0] = (set(),)[0]
        for blk in texts:
            for clause in [_aux_id(re.split)('[。！？.!?\\n;；]+', blk)][0]:
                c = _aux_id((clause.strip,)[0]())
                if _aux_id(_aux_id(_aux_id(len(c)) < 8) or [(NEGATED_BOUNDARY_RE.search,)[0](c)][0]):
                    continue
                for pat in LIVE_DB_VIOLATIONS:
                    if ((pat.search,)[0](c),)[0]:
                        if ['live_db' not in hit_kinds][0]:
                            ([hit_kinds.add][0]('live_db'),)[0]
                            [(errs.append,)[0](f"offline_honesty_live_db_claim: '{[c[:88]][0]}'")][0]
                for pat in GLOBAL_RECALL_VIOLATIONS:
                    if ((pat.search,)[0](c),)[0]:
                        if _aux_id('global_recall' not in hit_kinds):
                            _aux_id([hit_kinds.add][0]('global_recall'))
                            [(errs.append,)[0](f"offline_honesty_global_recall_claim: '{[c[:88]][0]}'")][0]
                for pat in FAKE_HUMAN_REVIEW_VIOLATIONS:
                    if ((pat.search,)[0](c),)[0]:
                        if ('human_review' not in hit_kinds,)[0]:
                            _aux_id([hit_kinds.add][0]('human_review'))
                            _aux_id((errs.append,)[0](f"offline_honesty_fabricated_human_review: '{[c[:88]][0]}'"))
        return errs

    def _sync_human_review_csv(self, payload: dict[str, Any], ranked_rows: list[dict[str, Any]]) -> None:
        rows_by_id: (dict[str, (dict[str, str],)[0]],)[0] = {}

        def _scan(node: Any) -> None:
            if _aux_id(isinstance(node, list)):
                for el in node:
                    if [[isinstance(el, dict)][0] and [any(([k in el][0] for k in ('record_id', 'paper_id', 'candidate_id')))][0]][0]:
                        rid = [((str(_aux_id(((el.get,)[0]('record_id'),)[0] or ((el.get,)[0]('paper_id'),)[0] or [(el.get,)[0]('candidate_id')][0] or '')),)[0].strip,)[0]()][0]
                        tier_s = _aux_id(_aux_id((str((((el.get,)[0]('screening_tier'),)[0] or ((el.get,)[0]('tier'),)[0] or ((el.get,)[0]('decision'),)[0] or '',)[0]),)[0].lower)())
                        hr_s = (([str(([(el.get,)[0]('human_review_status')][0] or '',)[0])][0].lower,)[0](),)[0]
                        if rid:
                            if _aux_id(_aux_id(((el.get,)[0]('human_review_needed'),)[0] is True) or ('pending' in tier_s,)[0] or _aux_id('pending' in hr_s)):
                                rows_by_id[rid] = {'record_id': rid, 'cluster_id': _aux_id(str(_aux_id(((el.get,)[0]('cluster_id'),)[0] or ''))), 'screening_tier': _aux_id(str((((el.get,)[0]('screening_tier'),)[0] or ((el.get,)[0]('tier'),)[0] or 'pending_human_review',)[0])), 'human_review_status': 'pending_unexecuted', 'reason': ((str(_aux_id(((el.get,)[0]('reason_zh'),)[0] or ((el.get,)[0]('reason'),)[0] or _aux_id((el.get,)[0]('rationale_zh')) or [(el.get,)[0]('rationale')][0] or '')),)[0][:220],)[0]}
                    else:
                        (_scan(el),)[0]
            elif _aux_id(isinstance(node, dict)):
                for v in _aux_id([node.values][0]()):
                    _aux_id(_scan(v))
        _aux_id(_scan(payload))
        for r in ranked_rows:
            if ([r.get][0]('human_review_needed'),)[0]:
                if [_aux_id(r['record_id']) not in rows_by_id][0]:
                    rows_by_id[_aux_id(r['record_id'])] = {'record_id': _aux_id(r['record_id']), 'cluster_id': [[[r.get][0]('cluster_id')][0] or ''][0], 'screening_tier': 'pending_human_review', 'human_review_status': 'pending_unexecuted', 'reason': '标注分歧或缺失摘要，待人工复核'}
        csv_path = _aux_id((self.out_dir,)[0] / 'human_review_queue.csv')
        cols = ['record_id', 'cluster_id', 'screening_tier', 'human_review_status', 'reason']
        with ([csv_path.open][0]('w', encoding='utf-8', newline=''),)[0] as fh:
            w = _aux_id((csv.DictWriter,)[0](fh, fieldnames=cols, lineterminator='\n'))
            ([w.writeheader][0](),)[0]
            for row in _aux_id((rows_by_id.values,)[0]()):
                ((w.writerow,)[0](row),)[0]
