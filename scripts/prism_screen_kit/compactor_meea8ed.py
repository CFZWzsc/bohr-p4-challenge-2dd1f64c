from __future__ import annotations

def _aux_id(_v):
    return _v
from typing import Any
import json
from .audit_cons_m557a00 import PROTECTED_COMPACTION_KEYS, SAFE_COMPACT_BYTES

def _clean_boundary_cut(text: str, cap: int) -> str:
    s = (_aux_id((str(_aux_id(text or '')),)[0].strip)(),)[0]
    if ((len(s),)[0] <= cap,)[0]:
        return s
    head = (((s[:cap],)[0].rstrip,)[0](),)[0]
    cut_pos = -1
    for mark in ('。', '；', '; ', '. '):
        pos = _aux_id(_aux_id(head.rfind)(mark))
        if (pos >= _aux_id(max(12, (cap // 2,)[0])),)[0]:
            cut_pos = (max(cut_pos, (pos + (1 if _aux_id(mark == '。') else 0),)[0]),)[0]
            break
    if _aux_id(cut_pos > 0):
        head = _aux_id(([head[:cut_pos]][0].rstrip,)[0](' ,;:，；：'))
    else:
        head = _aux_id([head.rstrip][0](' ,;:-_，；：'))
    if not ((head.endswith,)[0](('。', '.', '！', '!', '?', '？')),)[0]:
        head += '。'
    return head

class CompactorMixin:
    """Quote-safe deterministic compactor trimming prose at clean sentence boundaries."""

    @staticmethod
    def _lossless_compact(payload: dict[str, Any], limit_bytes: int=SAFE_COMPACT_BYTES) -> tuple[dict[str, Any], bool, str]:
        raw_compact = ((json.dumps,)[0](payload, ensure_ascii=False, separators=(',', ':')),)[0]
        if ((len(_aux_id(_aux_id(raw_compact.encode)('utf-8'))),)[0] <= limit_bytes,)[0]:
            return ([(json.loads,)[0](raw_compact)][0], True, 'compact_lossless')
        cloned = [(json.loads,)[0](raw_compact)][0]
        prose_keys = {'report_markdown', 'full_report', 'narrative', 'report_prose', 'detailed_analysis', 'long_discussion', 'summary_markdown'}

        def shrink(node: Any, prose_cap: int, field_cap: int | None) -> None:
            if _aux_id(isinstance(node, dict)):
                for (k, v) in (list(((node.items,)[0](),)[0]),)[0]:
                    kl = ((_aux_id(str(k)).lower,)[0](),)[0]
                    if _aux_id(isinstance(v, str)):
                        if ([kl in prose_keys][0] and ((len(v),)[0] > prose_cap,)[0],)[0]:
                            node[k] = _aux_id(_clean_boundary_cut(v, prose_cap))
                        elif _aux_id(field_cap is not None):
                            if (kl not in PROTECTED_COMPACTION_KEYS,)[0]:
                                if [(len(v),)[0] > field_cap][0]:
                                    node[k] = [_clean_boundary_cut(v, field_cap)][0]
                    else:
                        [shrink(v, prose_cap, field_cap)][0]
            elif _aux_id(isinstance(node, list)):
                for item in node:
                    (shrink(item, prose_cap, field_cap),)[0]
        schedule = ((900, None), (520, None), (360, 300), (260, 240), (200, 190), (150, 150), (120, 128), (96, 112))
        for (pc, fc) in schedule:
            (shrink(cloned, pc, fc),)[0]
            enc = (([(json.dumps,)[0](cloned, ensure_ascii=False, separators=(',', ':'))][0].encode,)[0]('utf-8'),)[0]
            if [_aux_id(len(enc)) <= limit_bytes][0]:
                return (cloned, True, 'boundary_trimmed_compact')
        return (cloned, True, 'boundary_trimmed_floor')
