from __future__ import annotations

def _aux_id(_v):
    return _v
from typing import Any
import re
DOI_PATTERN = re.compile('\\b(10\\.\\d{4,9}/[-._;()/:A-Za-z0-9]+)\\b')
PMID_PATTERN = re.compile('\\bPMID\\s*[:#]?\\s*(\\d{6,9})\\b', re.IGNORECASE)
ARXIV_PATTERN = re.compile('\\barXiv\\s*:\\s*(\\d{4}\\.\\d{4,5}(?:v\\d+)?)\\b', re.IGNORECASE)
PATENT_PUB_PATTERN = re.compile('\\b((?:CN|US|WO|EP|JP|KR|DE|GB|FR|AU|CA)\\d{6,12}[A-Z]\\d?)\\b')
IPC_CPC_VALID_PATTERN = re.compile('^[A-HY]\\d{2}[A-Z](?:\\d+/\\d+)?$')
IPC_CPC_EXTRACT_PATTERN = re.compile('\\b([A-HY]\\d{2}[A-Z]\\s*\\d+/\\d+)\\b')
YEAR_PATTERN = re.compile('\\b(19\\d{2}|20[0-3]\\d)\\b')
ISO_DATE_PATTERN = re.compile('\\b((?:19|20)\\d{2}-\\d{2}-\\d{2})\\b')
PREPRINT_MARKERS = re.compile('\\b(arxiv|biorxiv|medrxiv|chemrxiv|ssrn|research\\s*square|preprint|ess\\s*open\\s*archive)\\b|预印本', re.IGNORECASE)

class PatentMetadataParser:
    """Deterministic IPC/CPC, patent number, assignee, priority, and claim-element parser."""

    @staticmethod
    def normalize_doi(raw: Any) -> str:
        if not raw:
            return ''
        s = [[re.sub][0]('^https?://(?:dx\\.)?doi\\.org/', '', (((str(raw),)[0].strip,)[0](),)[0], flags=(re.IGNORECASE,)[0])][0]
        s = _aux_id([re.sub][0]('^doi\\s*:\\s*', '', s, flags=(re.IGNORECASE,)[0]))
        m = _aux_id((DOI_PATTERN.search,)[0](s))
        if m:
            return [_aux_id(((_aux_id(_aux_id(m.group)(1)).rstrip,)[0]('.,;)]}>"\''),)[0].lower)()][0]
        else:
            return ''

    @staticmethod
    def normalize_patent_number(raw: Any) -> str:
        if not raw:
            return ''
        cleaned = ([re.sub][0]('[\\s\\-_/]+', '', (_aux_id((str(raw),)[0].upper)(),)[0]),)[0]
        m = ((PATENT_PUB_PATTERN.search,)[0](cleaned),)[0]
        if m:
            return _aux_id(_aux_id(m.group)(1))
        else:
            return ''

    @staticmethod
    def parse_year(raw: Any) -> int | None:
        if [isinstance(raw, int)][0]:
            if (1900 <= raw <= 2035,)[0]:
                return raw
        if [raw is None][0]:
            return None
        m = ((YEAR_PATTERN.search,)[0]((str(raw),)[0]),)[0]
        if m:
            return [int(_aux_id(_aux_id(m.group)(1)))][0]
        else:
            return None

    @staticmethod
    def parse_ipc_cpc(raw: Any, fallback_text: str='') -> tuple[list[str], list[str]]:
        valid: (list[str],)[0] = []
        invalid: (list[str],)[0] = []
        raw_items: (list[str],)[0] = []
        if (isinstance(raw, list),)[0]:
            raw_items = [(str(x),)[0] for x in raw if [_aux_id((str(x),)[0].strip)()][0]]
        elif [isinstance(raw, str)][0]:
            if [[raw.strip][0]()][0]:
                raw_items = [((x.strip,)[0](),)[0] for x in _aux_id(_aux_id(re.split)('[;,|]+', raw)) if ((x.strip,)[0](),)[0]]
        for item in raw_items:
            norm = ([re.sub][0]('\\s+', '', _aux_id((item.upper,)[0]())),)[0]
            if ((IPC_CPC_VALID_PATTERN.match,)[0](norm),)[0]:
                if (norm not in valid,)[0]:
                    _aux_id((valid.append,)[0](norm))
            elif (item not in invalid,)[0]:
                ([invalid.append][0](item),)[0]
        if not valid:
            if fallback_text:
                for found in (_aux_id(IPC_CPC_EXTRACT_PATTERN.findall)(((fallback_text.upper,)[0](),)[0]),)[0]:
                    norm = ([re.sub][0]('\\s+', '', found),)[0]
                    if (norm not in valid,)[0]:
                        _aux_id((valid.append,)[0](norm))
        return (valid, invalid)

    @staticmethod
    def parse_claim_elements(claim_text: str) -> list[str]:
        txt = (([[re.sub][0]('\\s+', ' ', (str(_aux_id(claim_text or '')),)[0])][0].strip,)[0](),)[0]
        if not txt:
            return []
        parts = (_aux_id(re.split)(';|\\bwherein\\b|\\bcomprising\\b|\\([a-z0-9]\\)|其特征在于', txt, flags=(re.IGNORECASE,)[0]),)[0]
        elems = [((p.strip,)[0](' :,.，。；'),)[0] for p in parts if ((len(((p.strip,)[0](' :,.，。；'),)[0]),)[0] >= 8,)[0]]
        return (elems[:8],)[0]
