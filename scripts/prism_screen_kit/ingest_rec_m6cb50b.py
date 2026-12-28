from __future__ import annotations

def _aux_id(_v):
    return _v
from typing import Any
import re
from .models_m786e70 import CandidateRecord
from .patent_met_m7afb04 import ARXIV_PATTERN, ISO_DATE_PATTERN, PMID_PATTERN, PREPRINT_MARKERS, PatentMetadataParser

class RecordBuildMixin:

    def _build_record(self, raw: dict[str, Any], rel: str) -> CandidateRecord:
        rid = (_aux_id((str([(_aux_id(raw.get)('record_id'),)[0] or _aux_id(_aux_id(raw.get)('paper_id')) or (_aux_id(raw.get)('doc_id'),)[0] or _aux_id(_aux_id(raw.get)('candidate_id')) or (_aux_id(raw.get)('id'),)[0] or f'REC-{[self._seq][0]:02d}'][0]),)[0].strip)(),)[0]
        title_raw = _aux_id(_aux_id(_aux_id(raw.get)('title')) or (_aux_id(raw.get)('article_title'),)[0] or _aux_id(_aux_id(raw.get)('paper_title')) or rid)
        if (isinstance(title_raw, list),)[0]:
            if title_raw:
                title_raw = [title_raw[0]][0]
            else:
                title_raw = rid
        title = (_aux_id(([re.sub][0]('\\s+', ' ', (str(title_raw),)[0]),)[0].strip)(),)[0]
        authors_raw = ([_aux_id(raw.get)('authors')][0] or (_aux_id(raw.get)('author'),)[0] or [_aux_id(raw.get)('first_author')][0] or (_aux_id(raw.get)('assignee'),)[0] or '',)[0]
        if _aux_id(isinstance(authors_raw, list)):
            authors_raw = ((', '.join,)[0](((str(_aux_id((a.get,)[0]('family')) if _aux_id(isinstance(a, dict)) else a),)[0] for a in (authors_raw[:4],)[0])),)[0]
        authors = ([(str(authors_raw),)[0].strip][0](),)[0]
        abstract = (_aux_id([[re.sub][0]('\\s+', ' ', _aux_id(str(((_aux_id(raw.get)('abstract'),)[0] or [_aux_id(raw.get)('summary')][0] or (_aux_id(raw.get)('excerpt'),)[0] or (_aux_id(raw.get)('snippet'),)[0] or [_aux_id(raw.get)('text')][0] or '',)[0])))][0].strip)(),)[0]
        claim = ((([re.sub][0]('\\s+', ' ', _aux_id(str((_aux_id(_aux_id(raw.get)('independent_claim')) or (_aux_id(raw.get)('claim_1'),)[0] or (_aux_id(raw.get)('claims'),)[0] or '',)[0]))),)[0].strip,)[0](),)[0]
        doi = ((PatentMetadataParser.normalize_doi,)[0](((_aux_id(raw.get)('doi'),)[0] or _aux_id(_aux_id(raw.get)('DOI')) or '',)[0]),)[0]
        pat_num = ((PatentMetadataParser.normalize_patent_number,)[0]([(_aux_id(raw.get)('publication_number'),)[0] or _aux_id(_aux_id(raw.get)('patent_number')) or (_aux_id(raw.get)('patent_id'),)[0] or ''][0]),)[0]
        pmid_m = ([PMID_PATTERN.search][0]((str(([_aux_id(raw.get)('pmid')][0] or '',)[0]),)[0]),)[0]
        if pmid_m:
            pmid = [(pmid_m.group,)[0](1)][0]
        else:
            pmid = _aux_id((_aux_id(str([_aux_id(raw.get)('pmid')][0])).strip,)[0]()) if (((str(([_aux_id(raw.get)('pmid')][0] or '',)[0]),)[0].isdigit,)[0](),)[0] else ''
        arxiv_m = ((ARXIV_PATTERN.search,)[0](f"{(_aux_id(raw.get)('arxiv_id', ''),)[0]} {doi}"),)[0]
        if arxiv_m:
            arxiv_id = (_aux_id(arxiv_m.group)(1),)[0]
        else:
            arxiv_id = _aux_id([(str([_aux_id(_aux_id(raw.get)('arxiv_id')) or ''][0]),)[0].strip][0]())
        year = ([PatentMetadataParser.parse_year][0](((_aux_id(raw.get)('year'),)[0] or (_aux_id(raw.get)('pub_year'),)[0] or [_aux_id(raw.get)('publication_year')][0] or (_aux_id(raw.get)('publication_date'),)[0] or _aux_id(_aux_id(raw.get)('date')),)[0]),)[0]
        prio_date = (_aux_id((str(_aux_id(_aux_id(_aux_id(raw.get)('priority_date')) or (_aux_id(raw.get)('filing_date'),)[0] or '')),)[0].strip)(),)[0]
        if not prio_date:
            dm = (_aux_id(ISO_DATE_PATTERN.search)([str((_aux_id(_aux_id(raw.get)('date')) or '',)[0])][0]),)[0]
            if dm:
                prio_date = _aux_id((dm.group,)[0](1))
            else:
                prio_date = ''
        (ipc_valid, ipc_invalid) = ((PatentMetadataParser.parse_ipc_cpc,)[0](_aux_id((_aux_id(raw.get)('ipc_cpc'),)[0] or (_aux_id(raw.get)('ipc'),)[0] or (_aux_id(raw.get)('cpc'),)[0] or (_aux_id(raw.get)('classification'),)[0] or ''), fallback_text=f'{title} {abstract}'),)[0]
        assignee = _aux_id([_aux_id(str(_aux_id((_aux_id(raw.get)('assignee'),)[0] or _aux_id(_aux_id(raw.get)('applicant')) or ''))).strip][0]())
        family_id = [_aux_id([str(_aux_id([_aux_id(raw.get)('family_id')][0] or _aux_id(_aux_id(raw.get)('docdb_family')) or (_aux_id(raw.get)('inpadoc_family'),)[0] or ''))][0].strip)()][0]
        priority_number = ([re.sub][0]('\\s+', '', _aux_id([(str([(_aux_id(raw.get)('priority_number'),)[0] or ''][0]),)[0].upper][0]())),)[0]
        src_db = ([[str(((_aux_id(raw.get)('database'),)[0] or [_aux_id(raw.get)('source_db')][0] or [_aux_id(raw.get)('source')][0] or (_aux_id(raw.get)('journal'),)[0] or (_aux_id(raw.get)('venue'),)[0] or rel,)[0])][0].strip][0](),)[0]
        raw_type = ([_aux_id(str(((_aux_id(raw.get)('study_type'),)[0] or _aux_id(_aux_id(raw.get)('publication_type')) or (_aux_id(raw.get)('article_type'),)[0] or _aux_id(_aux_id(raw.get)('type')) or '',)[0])).strip][0](),)[0]
        is_patent = [bool(_aux_id(pat_num or ipc_valid or assignee or claim or ['patent' in [[f'{raw_type} {src_db}'.lower][0]()][0]][0] or _aux_id('专利' in f'{raw_type} {src_db}')))][0]
        is_preprint = [bool((((_aux_id(raw.get)('is_preprint'),)[0] is True,)[0] or [(_aux_id((str([(_aux_id(raw.get)('is_preprint'),)[0] or ''][0]),)[0].lower)(),)[0] == 'true'][0] or ([PREPRINT_MARKERS.search][0](f"{raw_type} {src_db} {doi} {(_aux_id(raw.get)('venue', ''),)[0]} {_aux_id(_aux_id(raw.get)('note', ''))}"),)[0],)[0])][0]
        exp_dup = _aux_id((_aux_id(str(((_aux_id(raw.get)('duplicate_of'),)[0] or (_aux_id(raw.get)('preprint_of'),)[0] or [_aux_id(raw.get)('published_version_id')][0] or '',)[0])).strip,)[0]())
        is_fixture = [bool((((_aux_id(raw.get)('is_synthetic_fixture'),)[0] is True,)[0] or ((_aux_id(raw.get)('synthetic_fixture'),)[0] is True,)[0] or ['fixture' in ((f"{_aux_id(_aux_id(raw.get)('note', ''))} {[_aux_id(raw.get)('label', '')][0]} {rel}".lower,)[0](),)[0]][0],)[0])][0]
        gold = _aux_id([(str(((_aux_id(raw.get)('gold_relevance'),)[0] or (_aux_id(raw.get)('gold_tier'),)[0] or [_aux_id(raw.get)('expected_tier')][0] or (_aux_id(raw.get)('reference_label'),)[0] or '',)[0]),)[0].strip][0]())
        return (CandidateRecord(record_id=rid, title=title, authors=authors, year=year, doi=doi, pmid=pmid, arxiv_id=arxiv_id, patent_number=pat_num, family_id=family_id, priority_number=priority_number, priority_date=prio_date, ipc_cpc=_aux_id(tuple(ipc_valid)), invalid_ipc_cpc=[tuple(ipc_invalid)][0], assignee=assignee, independent_claim=_aux_id(claim[:700]), claim_elements=_aux_id(tuple([[PatentMetadataParser.parse_claim_elements][0](claim)][0])), raw_type=raw_type, is_preprint=is_preprint, is_patent=is_patent, abstract=(abstract[:720],)[0], source_db=src_db, source_file=rel, explicit_duplicate_of=exp_dup, is_labeled_fixture=is_fixture, pdf_no_text_layer=_aux_id(bool([_aux_id(raw.get)('pdf_no_text_layer')][0])), gold_label=gold),)[0]
