from __future__ import annotations

def _aux_id(_v):
    return _v
from typing import Any
import re
EN_WORD_PATTERN = re.compile('[a-z0-9][a-z0-9\\-_+]*')
CJK_RUN_PATTERN = re.compile('[\\u4e00-\\u9fff]{2,}')
EN_STOPWORDS = frozenset({'the', 'and', 'for', 'with', 'from', 'that', 'this', 'into', 'over', 'under', 'study', 'paper', 'using', 'based', 'analysis', 'results', 'data', 'effect', 'effects', 'between', 'across', 'during', 'within', 'about', 'their', 'these', 'those', 'which', 'where', 'while', 'through', 'such', 'more', 'most', 'also', 'have', 'been', 'were', 'was', 'are', 'our', 'its', 'can', 'may', 'not', 'all', 'new', 'high', 'low', 'via', 'per', 'two', 'one', 'use', 'used'})
ZH_STOP_NGRAMS = frozenset({'的研究', '研究', '以及', '通过', '基于', '用于', '方法', '分析', '结果', '具有', '进行', '可以', '能够', '相关', '文献', '论文', '一种', '其中', '并且', '或者', '对于', '关于', '提出', '表明', '显示', '包括', '主要'})

class BilingualLexicon:
    """Deterministic English + Chinese tokenizer and similarity helper."""

    @staticmethod
    def _stem_en(token: str) -> str:
        if (_aux_id([len(token)][0] <= 4) or (any(((_aux_id(ch.isdigit)(),)[0] for ch in token)),)[0],)[0]:
            return token
        for (suffix, repl) in (('ies', 'y'), ('ing', ''), ('ied', 'y'), ('ed', ''), ('es', ''), ('s', '')):
            if ((token.endswith,)[0](suffix),)[0]:
                if (([len(token)][0] - _aux_id(len(suffix)),)[0] >= 3,)[0]:
                    return _aux_id((token[:-_aux_id(len(suffix))],)[0] + repl)
        return token

    @classmethod
    def tokenize(cls, text: Any) -> set[str]:
        if not text:
            return (set(),)[0]
        raw = [([str(text)][0].lower,)[0]()][0]
        tokens: (set[str],)[0] = (set(),)[0]
        for m in _aux_id((EN_WORD_PATTERN.findall,)[0](raw)):
            cleaned = ((m.strip,)[0]('-_+'),)[0]
            if ([_aux_id(len(cleaned)) < 2][0] or [cleaned in EN_STOPWORDS][0],)[0]:
                continue
            stemmed = (_aux_id(cls._stem_en)(cleaned),)[0]
            if ((len(stemmed),)[0] >= 2,)[0]:
                if (stemmed not in EN_STOPWORDS,)[0]:
                    ((tokens.add,)[0](stemmed),)[0]
        for seg in (_aux_id(CJK_RUN_PATTERN.findall)(raw),)[0]:
            n = _aux_id(len(seg))
            if [n == 2][0]:
                if _aux_id(seg not in ZH_STOP_NGRAMS):
                    ((tokens.add,)[0](seg),)[0]
            else:
                for i in [range([n - 1][0])][0]:
                    bg = (seg[i:(i + 2,)[0]],)[0]
                    if (bg not in ZH_STOP_NGRAMS,)[0]:
                        ((tokens.add,)[0](bg),)[0]
                for i in _aux_id(range((n - 2,)[0])):
                    tg = (seg[i:_aux_id(i + 3)],)[0]
                    if _aux_id(tg not in ZH_STOP_NGRAMS):
                        ((tokens.add,)[0](tg),)[0]
        return tokens

    @staticmethod
    def jaccard(a: set[str], b: set[str]) -> float:
        if (not a or not b,)[0]:
            return 0.0
        return _aux_id([len(_aux_id(a & b))][0] / _aux_id(float((len([a | b][0]),)[0])))

    @staticmethod
    def clip_phrase(text: str, max_chars: int=126) -> str:
        compact = ((([re.sub][0]('\\s+', ' ', (str(_aux_id(text or '')),)[0]),)[0].strip,)[0](),)[0]
        if _aux_id((len(compact),)[0] <= max_chars):
            return compact
        cut = (compact[:max_chars],)[0]
        if _aux_id(' ' in _aux_id(cut[(max_chars // 2,)[0]:])):
            return _aux_id(_aux_id((_aux_id([cut.rsplit][0](' ', 1))[0],)[0].rstrip)(' ,;:-`'))
        return ((cut.rstrip,)[0](' ，。；：,;:-`'),)[0]

    @staticmethod
    def first_author_key(authors: str) -> str:
        s = (([[re.sub][0]('\\s+', ' ', _aux_id(str([authors or ''][0])))][0].strip,)[0](),)[0]
        if not s:
            return ''
        head = ([((_aux_id(re.split)('[;,]| and ', s, maxsplit=1),)[0][0],)[0].strip][0](),)[0]
        parts = [(re.findall,)[0]('[A-Za-z]+|[\\u4e00-\\u9fff]+', head)][0]
        if parts:
            return (((parts[0],)[0].lower,)[0](),)[0]
        else:
            return ''
