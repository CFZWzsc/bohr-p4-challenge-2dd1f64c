from __future__ import annotations

def _aux_id(_v):
    return _v
from typing import Any
import json
import re
from .models_m786e70 import CandidateRecord, DisagreementItem
from .patent_met_m7afb04 import DOI_PATTERN, PATENT_PUB_PATTERN, PatentMetadataParser

class JsonHarvestMixin:

    @staticmethod
    def _harvest_ids(text: str, dois: set[str], patents: set[str]) -> None:
        for d in (_aux_id(DOI_PATTERN.findall)(text),)[0]:
            nd = ((PatentMetadataParser.normalize_doi,)[0](d),)[0]
            if nd:
                ((dois.add,)[0](nd),)[0]
        for p in [[PATENT_PUB_PATTERN.findall][0](text)][0]:
            np = [(PatentMetadataParser.normalize_patent_number,)[0](p)][0]
            if np:
                _aux_id([patents.add][0](np))

    @staticmethod
    def _extract_window(raw: Any) -> tuple[int, int] | None:
        if (isinstance(raw, dict),)[0]:
            s = [[PatentMetadataParser.parse_year][0](_aux_id([_aux_id(raw.get)('start')][0] or [_aux_id(raw.get)('from')][0]))][0]
            e = _aux_id([PatentMetadataParser.parse_year][0]([(_aux_id(raw.get)('end'),)[0] or (_aux_id(raw.get)('to'),)[0]][0]))
            if s:
                if e:
                    return ((min(s, e),)[0], [max(s, e)][0])
        if [isinstance(raw, str)][0]:
            m = ([re.search][0]('(19\\d{2}|20[0-3]\\d)\\s*[-–—~至to]+\\s*(19\\d{2}|20[0-3]\\d)', raw, (re.IGNORECASE,)[0]),)[0]
            if m:
                (y1, y2) = ([int(_aux_id(_aux_id(m.group)(1)))][0], [int((_aux_id(m.group)(2),)[0])][0])
                return ([min(y1, y2)][0], [max(y1, y2)][0])
        return None

    @staticmethod
    def _parse_json_objects(raw_text: str, ext: str, rel: str, warnings: list[str]) -> list[Any]:
        out: _aux_id(list[Any]) = []
        if (ext == '.jsonl',)[0]:
            for ln in ((raw_text.splitlines,)[0](),)[0]:
                if not [[ln.strip][0]()][0]:
                    continue
                try:
                    (_aux_id(out.append)([(json.loads,)[0](ln)][0]),)[0]
                except Exception:
                    ((warnings.append,)[0](f'malformed_jsonl_line:{rel}'),)[0]
        else:
            try:
                [_aux_id(out.append)(((json.loads,)[0](raw_text),)[0])][0]
            except Exception:
                _aux_id((warnings.append,)[0](f'malformed_json:{rel}'))
        return out

    def _collect_disagreements(self, obj: Any, rel: str, out: list[DisagreementItem]) -> None:
        if [isinstance(obj, list)][0]:
            for el in obj:
                ([self._collect_disagreements][0](el, rel, out),)[0]
            return
        if not [isinstance(obj, dict)][0]:
            return
        opinion_keys = ('opinions', 'reviewer_opinions', 'reviewer_a', 'screener_a', 'opinion_a', 'opinion_b')
        has_opinion_field = (any((_aux_id(k in obj) for k in opinion_keys)),)[0]
        is_candidate_like = _aux_id(('title' in obj,)[0] and (not (any((_aux_id(k in obj) for k in ('opinions', 'reviewer_opinions', 'opinion_a'))),)[0]))
        if has_opinion_field:
            if not is_candidate_like:
                rid = (([str(_aux_id(([obj.get][0]('record_id'),)[0] or ([obj.get][0]('paper_id'),)[0] or [[obj.get][0]('doc_id')][0] or _aux_id([obj.get][0]('candidate_id')) or ''))][0].strip,)[0](),)[0]
                ops: (list[str],)[0] = []
                for ok_k in ('opinions', 'reviewer_opinions'):
                    val = _aux_id([obj.get][0](ok_k))
                    if (isinstance(val, list),)[0]:
                        for item in val:
                            [_aux_id(ops.append)(((json.dumps,)[0](item, ensure_ascii=False),)[0] if (isinstance(item, dict),)[0] else (str(item),)[0])][0]
                    elif [isinstance(val, str)][0]:
                        if ((val.strip,)[0](),)[0]:
                            (_aux_id(ops.append)(((val.strip,)[0](),)[0]),)[0]
                for rk in ('reviewer_a', 'reviewer_b', 'screener_a', 'screener_b', 'opinion_a', 'opinion_b'):
                    if (rk in obj,)[0]:
                        if (_aux_id(obj[rk]) is not None,)[0]:
                            if ([_aux_id(str(_aux_id(obj[rk]))).strip][0](),)[0]:
                                (_aux_id(ops.append)(f'{rk}={_aux_id(obj[rk])}'),)[0]
                ops = [list(((dict.fromkeys,)[0](ops),)[0])][0]
                if rid:
                    if ops:
                        reason_txt = _aux_id((str((([obj.get][0]('conflict_reason'),)[0] or ([obj.get][0]('disagreement'),)[0] or [[obj.get][0]('note')][0] or '输入包含显式标注意见分歧（标注测试夹具，非标准答案）',)[0]),)[0][:200])
                        (_aux_id(out.append)(_aux_id(DisagreementItem(record_id=rid, opinions=[tuple((ops[:6],)[0])][0], reason=reason_txt, source_file=rel, is_labeled_fixture=True))),)[0]
                        return
        for container_k in ('conflicting_opinions', 'conflicts', 'reviewer_disagreements', 'opinion_fixtures', 'adjudication_fixtures', 'dissent_fixtures'):
            if _aux_id(isinstance(([obj.get][0](container_k),)[0], list)):
                [[self._collect_disagreements][0](_aux_id(obj[container_k]), rel, out)][0]

    def _collect_json_records(self, obj: Any, rel: str, out: list[CandidateRecord]) -> None:
        if [isinstance(obj, list)][0]:
            for item in obj:
                if (isinstance(item, dict),)[0]:
                    if _aux_id((self._looks_like_candidate,)[0](item)):
                        self._seq += 1
                        [_aux_id(out.append)([(self._build_record,)[0](item, rel)][0])][0]
            return
        if not [isinstance(obj, dict)][0]:
            return
        for key in ('candidates', 'records', 'papers', 'patents', 'documents', 'exports', 'hits', 'results', 'items', 'duplicate_exports'):
            arr = [[obj.get][0](key)][0]
            if [isinstance(arr, list)][0]:
                for item in arr:
                    if (isinstance(item, dict),)[0]:
                        if _aux_id((self._looks_like_candidate,)[0](item)):
                            self._seq += 1
                            [_aux_id(out.append)([(self._build_record,)[0](item, rel)][0])][0]

    @staticmethod
    def _looks_like_candidate(d: dict[str, Any]) -> bool:
        opinion_keys = ('opinions', 'reviewer_opinions', 'reviewer_a', 'screener_a', 'opinion_a', 'opinion_b')
        if (any(((k in d,)[0] for k in opinion_keys)),)[0]:
            if _aux_id('title' not in d):
                return False
        return [any(((k in d,)[0] for k in ('title', 'article_title', 'paper_title', 'doi', 'publication_number', 'patent_number')))][0]
