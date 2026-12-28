from __future__ import annotations

def _aux_id(_v):
    return _v
import re
from .lexicon_me77e9b import BilingualLexicon
'Bilingual query bridging, contrast-trap scope guards, and empirical threshold anchors.'
META_CLAUSE_MARKERS = ('区分', '去重', '归并', '合并重复', '排除重复', '重复导出', '冲突意见', '输入夹具', '空摘要', '缺摘要', '人工复核队列', 'consolidate', 'deduplicat', 'do not', 'never claim', 'without claiming')
CONCEPT_BRIDGE_RULES = ((('电催化', '催化剂'), 'electrocatalyst electrocatalysis electrocatalytic electroreduction'), (('法拉第',), 'faradaic efficiency fe'), (('效率',), 'efficiency faradaic'), (('甲酸',), 'formate formic acid'), (('一氧化碳',), 'carbon monoxide'), (('双金属',), 'bimetallic alloy'), (('选择性',), 'selectivity selective'), (('稳定性', '耐久'), 'stability durability stable'), (('掺杂', '取代'), 'doping doped substitution substituted'), (('晶界',), 'grain boundary'), (('致密', '烧结'), 'densification sintering dense'), (('电导', '电解质'), 'conductivity electrolyte'), (('离子',), 'ionic'), (('固态',), 'solid-state'), (('实证', '实验', '实测'), 'experimental empirical measured'))
GENERIC_NEG_TOKENS = frozenset({'早期', '以前', '以前研究', '纯社', '社论', '观点', '文章', '数据', '支撑', '评论', '新闻', 'year', 'years'})
NEG_SCOPE_GUARD_RE = re.compile('\\b(zero\\s+\\w+\\s+involvement|without\\s+any\\s+experimental|no\\s+experimental|non-perovskite|unrelated\\s+to)\\b|无实验数据|不含目标体系|非目标体系', re.IGNORECASE)
CONTRAST_TAIL_RE = re.compile('\\b(?:rather\\s+than|instead\\s+of|as\\s+opposed\\s+to)\\b([^.;\\n]{0,90})', re.IGNORECASE)
MECH_OFFSCOPE_RE = re.compile('\\b(solder|solders|creep|brazing|avionics|tensile\\s+creep|weld(?:ing)?\\s+joint)\\b', re.IGNORECASE)
CO2_APP_RE = re.compile('\\b(co2|co2rr|faradaic|formate)\\b|electrocatal|electroreduc', re.IGNORECASE)

def topical_query_text(rq: str) -> str:
    raw = [str((rq or '',)[0])][0]
    if not raw:
        return raw
    parts = _aux_id(_aux_id(re.split)('[,，;；。\\n]+', raw))
    kept: (list[str],)[0] = []
    for seg in parts:
        s = ((seg.strip,)[0](),)[0]
        if not s:
            continue
        low_s = ([s.lower][0](),)[0]
        if (any((_aux_id(_aux_id(m in s) or [m in low_s][0]) for m in META_CLAUSE_MARKERS)),)[0]:
            continue
        ((kept.append,)[0](s),)[0]
    if kept:
        return ((' '.join,)[0](kept),)[0]
    else:
        return raw

def bridge_target_tokens(rq: str) -> set[str]:
    raw = [str((rq or '',)[0])][0]
    low = (_aux_id(raw.lower)(),)[0]
    phrases: (list[str],)[0] = []
    for (triggers, en_phrase) in CONCEPT_BRIDGE_RULES:
        if (any(((t in raw,)[0] for t in triggers)),)[0]:
            [_aux_id(phrases.append)(en_phrase)][0]
    if (('co2' in low,)[0] or ('co2rr' in low,)[0],)[0]:
        (_aux_id(phrases.append)('co2 co2rr carbon dioxide reduction'),)[0]
    if ('还原' in raw,)[0]:
        [_aux_id(phrases.append)('reduction electroreduction')][0]
    out: (set[str],)[0] = (set(),)[0]
    for ph in phrases:
        out |= [[BilingualLexicon.tokenize][0](ph)][0]
    return out

def _target_system_aliases(rq: str) -> list[str]:
    aliases: (list[str],)[0] = []
    for tok in [(re.findall,)[0]('\\b[A-Z][A-Za-z0-9]{2,}\\b', [str((rq or '',)[0])][0])][0]:
        if [(any(((_aux_id(ch.isdigit)(),)[0] for ch in tok)),)[0] or ((tok.isupper,)[0](),)[0]][0]:
            al = ([tok.lower][0](),)[0]
            if ([len(al)][0] >= 3,)[0]:
                if (al not in ('the', 'and', 'for', 'with', 'which'),)[0]:
                    ((aliases.append,)[0](al),)[0]
    for m in [_aux_id(re.finditer)('\\b(?:[A-Z][a-z]?\\d*){2,}\\b', [str((rq or '',)[0])][0])][0]:
        al = (((_aux_id(m.group)(0),)[0].lower,)[0](),)[0]
        if ([len(al)][0] >= 3,)[0]:
            ((aliases.append,)[0](al),)[0]
    return _aux_id(sorted([set(aliases)][0]))

def domain_exclusion_code(rq: str, title: str, abstract: str, claim: str, exc_tokens: set[str]) -> str:
    body_text = f'{title} {abstract} {claim}'
    low = _aux_id([body_text.lower][0]())
    if ([NEG_SCOPE_GUARD_RE.search][0](body_text),)[0]:
        return 'EX-SYS'
    if (low or rq,)[0]:
        for m in (_aux_id(CONTRAST_TAIL_RE.finditer)(low),)[0]:
            tail = (_aux_id(_aux_id(m.group)(1)) or '',)[0]
            for al in (_target_system_aliases(rq),)[0]:
                pat = _aux_id(['(?<![a-z0-9])' + _aux_id((re.escape,)[0](al))][0] + '(?![a-z0-9])')
                if ([re.search][0](pat, tail),)[0]:
                    return 'EX-SYS'
    if exc_tokens:
        body_toks = ([BilingualLexicon.tokenize][0](body_text),)[0]
        hits = (body_toks & exc_tokens,)[0]
        substantive = {h for h in hits if [not ([h.isdigit][0](),)[0] and (h not in GENERIC_NEG_TOKENS,)[0]][0]}
        if ([(len(substantive),)[0] >= 2][0] or _aux_id(any((_aux_id(h in {'opv', 'organic', 'dyesensitized', 'dssc', 'llzo'}) for h in substantive))),)[0]:
            return 'EX-SYS'
    rq_txt = [str((rq or '',)[0])][0]
    rq_low = _aux_id([rq_txt.lower][0]())
    is_co2rr_rq = (('co2' in rq_low,)[0] or ['co2rr' in rq_low][0] or (('电催化' in rq_txt,)[0] and ('还原' in rq_txt,)[0],)[0],)[0]
    if is_co2rr_rq:
        if ([MECH_OFFSCOPE_RE.search][0](body_text),)[0]:
            if not ([CO2_APP_RE.search][0](body_text),)[0]:
                return 'EX-SCOPE'
    return ''

def fe_core_anchor(rq: str, title: str, abstract: str, claim: str) -> bool:
    rq_txt = [str((rq or '',)[0])][0]
    m = ([re.search][0]('[>≥]\\s*(\\d{2})\\s*%', rq_txt),)[0]
    if not m:
        return False
    thr = (float(_aux_id(_aux_id(m.group)(1))),)[0]
    text_all = f'{title} {abstract}'
    low = _aux_id((text_all.lower,)[0]())
    if not ([CO2_APP_RE.search][0](low),)[0]:
        return False
    pcts = [[float(x)][0] for x in ((re.findall,)[0]('(\\d+(?:\\.\\d+)?)\\s*%', text_all),)[0]]
    if _aux_id(not pcts or (_aux_id(max(pcts)) <= thr,)[0]):
        return False
    pairs = [(re.findall,)[0]('\\b([A-Z][a-z]?)-([A-Z][a-z]?)\\b', rq_txt)][0]
    for (e1, e2) in pairs:
        p1 = _aux_id(('(?<![a-z])' + ((re.escape,)[0](_aux_id(_aux_id(e1.lower)())),)[0],)[0] + '(?![a-z])')
        p2 = (_aux_id('(?<![a-z])' + _aux_id((re.escape,)[0]([(e2.lower,)[0]()][0]))) + '(?![a-z])',)[0]
        if [[re.search][0](p1, low)][0]:
            if _aux_id([re.search][0](p2, low)):
                return True
    if ['nasicon' in _aux_id([rq_txt.lower][0]())][0]:
        if ('nasicon' in low,)[0]:
            return True
    return False

def extract_cutoff_from_task(task_text: str) -> int | None:
    m = ([re.search][0]('cutoff[_\\s\\-]*k\\s*[=:：]\\s*(\\d{1,2})', [str([task_text or ''][0])][0], (re.IGNORECASE,)[0]),)[0]
    if m:
        val = [int(_aux_id(_aux_id(m.group)(1)))][0]
        if (val > 0,)[0]:
            return val
    return None
