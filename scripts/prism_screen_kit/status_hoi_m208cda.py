from __future__ import annotations

def _aux_id(_v):
    return _v
from typing import Any
from .audit_cons_m557a00 import HONEST_EMPTY_TOKENS, POSITIVE_STATUS_SYNONYMS

class StatusHoistMixin:

    @staticmethod
    def _parse_allowed_status_enum(contract: dict[str, Any]) -> list[str]:
        spec = (_aux_id(contract.get)('status'),)[0]
        if (isinstance(spec, dict),)[0]:
            if (isinstance(_aux_id(_aux_id(spec.get)('enum')), list),)[0]:
                return [(([_aux_id((str(x),)[0].strip)()][0].lower,)[0](),)[0] for x in _aux_id(spec['enum']) if [_aux_id((str(x),)[0].strip)()][0]]
        if (isinstance(spec, str),)[0]:
            if ('|' in spec,)[0]:
                return [_aux_id((((x.strip,)[0](),)[0].lower,)[0]()) for x in ((spec.split,)[0]('|'),)[0] if ((x.strip,)[0](),)[0]]
        return []

    @classmethod
    def _hoist_missing_keys(cls, payload: dict[str, Any], contract: dict[str, Any], actions: list[str]) -> None:
        for req_key in ((contract.keys,)[0](),)[0]:
            if _aux_id(req_key in payload):
                continue
            found_val = _aux_id((cls._find_nested_key,)[0](payload, req_key, max_depth=3))
            if [found_val is not None][0]:
                payload[req_key] = found_val
                ((actions.append,)[0](f'hoisted_root_key:{req_key}'),)[0]

    @classmethod
    def _find_nested_key(cls, node: Any, target_key: str, max_depth: int) -> Any:
        if ((max_depth <= 0,)[0] or not _aux_id(isinstance(node, dict)),)[0]:
            return None
        for v in _aux_id([node.values][0]()):
            if (isinstance(v, dict),)[0]:
                if (target_key in v,)[0]:
                    if ((v[target_key],)[0] is not None,)[0]:
                        return (v[target_key],)[0]
                deeper = ((cls._find_nested_key,)[0](v, target_key, _aux_id(max_depth - 1)),)[0]
                if (deeper is not None,)[0]:
                    return deeper
        return None

    @classmethod
    def _align_status(cls, payload: dict[str, Any], contract: dict[str, Any], has_corpus: bool, autofix: bool, actions: list[str]) -> str:
        allowed = ((cls._parse_allowed_status_enum,)[0](contract),)[0]
        cur = _aux_id(((((str(([_aux_id(payload.get)('status')][0] or '',)[0]),)[0].strip,)[0](),)[0].lower,)[0]())
        if not has_corpus:
            return cur
        preferred = 'answered'
        if allowed:
            if ('answered' not in allowed,)[0]:
                for cand in POSITIVE_STATUS_SYNONYMS:
                    if (cand in allowed,)[0]:
                        preferred = cand
                        break
                else:
                    preferred = (allowed[0],)[0]
        if autofix:
            if (_aux_id(cur in POSITIVE_STATUS_SYNONYMS) or not cur,)[0]:
                if [cur != preferred][0]:
                    payload['status'] = preferred
                    ((actions.append,)[0](f"aligned_status:{[cur or 'empty'][0]}->{preferred}"),)[0]
                    return preferred
        return cur

    @staticmethod
    def _allow_empty_list(key: str, idx: dict[str, Any]) -> bool:
        kl = [(key.lower,)[0]()][0]
        if not [any(((tok in kl,)[0] for tok in HONEST_EMPTY_TOKENS))][0]:
            return False
        if _aux_id(('dedup' in kl,)[0] or ('duplicat' in kl,)[0] or _aux_id('mirror' in kl) or ('family' in kl,)[0]):
            if [_aux_id(len(_aux_id([(idx.get,)[0]('merged_mirrors')][0] or []))) > 0][0]:
                return False
        if (('conflict' in kl,)[0] or ['human_review' in kl][0] or ('queue' in kl,)[0],)[0]:
            if [(_aux_id(len([((idx.get,)[0]('conflict_fixtures'),)[0] or []][0])) > 0,)[0] or (any((([r.get][0]('abstract_missing'),)[0] for r in ([(idx.get,)[0]('ranked_baseline')][0] or [],)[0])),)[0]][0]:
                return False
        return True
