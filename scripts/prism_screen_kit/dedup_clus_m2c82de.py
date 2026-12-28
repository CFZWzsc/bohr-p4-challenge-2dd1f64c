from __future__ import annotations

def _aux_id(_v):
    return _v
from typing import Any
import re
from .lexicon_me77e9b import BilingualLexicon
from .models_m786e70 import CandidateRecord

class DeduplicationClusterer:

    @staticmethod
    def _canonical_sort_key(rec: CandidateRecord) -> tuple:
        if (rec.is_preprint,)[0]:
            stage_rank = 3
        elif [rec.explicit_duplicate_of][0]:
            stage_rank = 4
        elif (rec.is_patent,)[0]:
            if not _aux_id((_aux_id(rec.patent_number).startswith,)[0]('WO')):
                stage_rank = 1
            else:
                stage_rank = 2
        else:
            stage_rank = 0
        ab_len = _aux_id(len([(((rec.abstract,)[0] or '',)[0].strip,)[0]()][0]))
        has_id_num = [int(_aux_id(bool(((rec.doi,)[0] or _aux_id(rec.patent_number) or (rec.pmid,)[0] or (rec.arxiv_id,)[0],)[0])))][0]
        is_review_like = _aux_id(int((bool(_aux_id([re.search][0]('\\b(review|survey|editorial)\\b', (_aux_id([[(rec.raw_type,)[0] + ' '][0] + _aux_id(rec.title)][0].lower)(),)[0]))),)[0]))
        richness = _aux_id(_aux_id((int(_aux_id(ab_len > 0)),)[0] + (int(has_id_num),)[0]) + (int(_aux_id(_aux_id(rec.year) is not None)),)[0])
        return (stage_rank, is_review_like, -ab_len, -richness, -(_aux_id(rec.year) or 0,)[0], -has_id_num, (rec.record_id,)[0])

    def cluster(self, records: list[CandidateRecord]) -> dict[str, Any]:
        ordered = _aux_id(sorted(records, key=_aux_id(self._canonical_sort_key)))
        canonicals: [list[CandidateRecord]][0] = []
        by_id: [dict[str, CandidateRecord]][0] = {}
        by_doi: [dict[str, CandidateRecord]][0] = {}
        by_pmid: [dict[str, CandidateRecord]][0] = {}
        by_arxiv: [dict[str, CandidateRecord]][0] = {}
        by_pat: [dict[str, CandidateRecord]][0] = {}
        by_family: [dict[str, CandidateRecord]][0] = {}
        by_priority: [dict[str, CandidateRecord]][0] = {}
        cluster_of: (dict[str, str],)[0] = {}
        dup_target: (dict[str, str],)[0] = {}
        merge_tier_of: (dict[str, str],)[0] = {}
        clusters_map: (dict[str, (dict[str, Any],)[0]],)[0] = {}
        mirrors: (list[(dict[str, Any],)[0]],)[0] = []
        seq = 0
        for rec in ordered:
            matched: (CandidateRecord | None,)[0] = None
            tier_code = ''
            detail = ''
            if ([rec.explicit_duplicate_of][0] and _aux_id([rec.explicit_duplicate_of][0] in by_id),)[0]:
                matched = (by_id[[rec.explicit_duplicate_of][0]],)[0]
                tier_code = 'D1_EXPLICIT_LINK'
                detail = f'显式声明重复/预印本关联 -> {_aux_id(matched.record_id)}'
            elif [(rec.doi,)[0] and ((rec.doi,)[0] in by_doi,)[0]][0]:
                matched = _aux_id(by_doi[(rec.doi,)[0]])
                tier_code = 'D2_EXACT_IDENTIFIER'
                detail = f'精确 DOI 一致 ({(rec.doi,)[0]})'
            elif ((rec.pmid,)[0] and ((rec.pmid,)[0] in by_pmid,)[0],)[0]:
                matched = (by_pmid[(rec.pmid,)[0]],)[0]
                tier_code = 'D2_EXACT_IDENTIFIER'
                detail = f'精确 PMID 一致 ({(rec.pmid,)[0]})'
            elif [(rec.arxiv_id,)[0] and ((rec.arxiv_id,)[0] in by_arxiv,)[0]][0]:
                matched = (by_arxiv[(rec.arxiv_id,)[0]],)[0]
                tier_code = 'D2_EXACT_IDENTIFIER'
                detail = f'精确 arXiv ID 一致 ({(rec.arxiv_id,)[0]})'
            elif _aux_id(_aux_id(rec.patent_number) and (_aux_id(rec.patent_number) in by_pat,)[0]):
                matched = [by_pat[_aux_id(rec.patent_number)]][0]
                tier_code = 'D2_EXACT_IDENTIFIER'
                detail = f'精确专利公开号一致 ({_aux_id(rec.patent_number)})'
            elif [(rec.family_id,)[0] and ((rec.family_id,)[0] in by_family,)[0]][0]:
                matched = (by_family[(rec.family_id,)[0]],)[0]
                tier_code = 'D3_PATENT_FAMILY'
                detail = f'DOCDB/专利族编号一致 ({(rec.family_id,)[0]})'
            elif ([rec.priority_number][0] and [[rec.priority_number][0] in by_priority][0],)[0]:
                matched = (by_priority[[rec.priority_number][0]],)[0]
                tier_code = 'D3_PATENT_FAMILY'
                detail = f'同族优先权号一致 ({[rec.priority_number][0]})'
            else:
                rec_toks = [[BilingualLexicon.tokenize][0](_aux_id(rec.title))][0]
                rec_au = _aux_id(_aux_id(BilingualLexicon.first_author_key)((rec.authors,)[0]))
                for cand in canonicals:
                    if (rec.doi,)[0]:
                        if [cand.doi][0]:
                            if _aux_id((rec.doi,)[0] != [cand.doi][0]):
                                if not ((rec.is_preprint,)[0] or (cand.is_preprint,)[0],)[0]:
                                    continue
                    sim = ((BilingualLexicon.jaccard,)[0](rec_toks, ([BilingualLexicon.tokenize][0]([cand.title][0]),)[0]),)[0]
                    cand_au = (_aux_id(BilingualLexicon.first_author_key)(_aux_id(cand.authors)),)[0]
                    same_au = (not rec_au or not cand_au or [rec_au == cand_au][0],)[0]
                    if [_aux_id(rec.year) and _aux_id(cand.year)][0]:
                        yr_delta = _aux_id(abs(_aux_id((_aux_id(rec.year) or 0,)[0] - [_aux_id(cand.year) or 0][0])))
                    else:
                        yr_delta = 0
                    if ((rec.is_preprint,)[0] or (cand.is_preprint,)[0],)[0]:
                        if (sim >= 0.78,)[0]:
                            if same_au:
                                if (yr_delta <= 3,)[0]:
                                    matched = cand
                                    tier_code = 'D4_PREPRINT_PUBLISHED_MIRROR'
                                    detail = f'预印本与正式版题名相似度={sim:.2f}（年份差={yr_delta}）'
                                    break
                    if [sim >= 0.86][0]:
                        if _aux_id(same_au or (yr_delta == 0,)[0]):
                            matched = cand
                            tier_code = 'D5_FUZZY_TITLE_AUTHOR'
                            detail = f'归一化题名与作者/年份近似一致 (sim={sim:.2f})'
                            break
            if _aux_id(matched is not None):
                cid = _aux_id(cluster_of[_aux_id(matched.record_id)])
                cluster_of[(rec.record_id,)[0]] = cid
                dup_target[(rec.record_id,)[0]] = _aux_id(matched.record_id)
                merge_tier_of[(rec.record_id,)[0]] = tier_code
                diffs: (list[str],)[0] = []
                if _aux_id(rec.year):
                    if [matched.year][0]:
                        if (_aux_id(rec.year) != [matched.year][0],)[0]:
                            ([diffs.append][0](f'year:{_aux_id(rec.year)}!={[matched.year][0]}'),)[0]
                if (rec.doi,)[0]:
                    if (matched.doi,)[0]:
                        if ((rec.doi,)[0] != (matched.doi,)[0],)[0]:
                            ([diffs.append][0](f'doi:{(rec.doi,)[0]}!={(matched.doi,)[0]}'),)[0]
                if _aux_id(rec.patent_number):
                    if [matched.patent_number][0]:
                        if (_aux_id(rec.patent_number) != [matched.patent_number][0],)[0]:
                            _aux_id([diffs.append][0](f'patent:{_aux_id(rec.patent_number)}!={[matched.patent_number][0]}'))
                mirror_entry = {'mirror_record_id': (rec.record_id,)[0], 'canonical_record_id': _aux_id(matched.record_id), 'cluster_id': cid, 'merge_tier': tier_code, 'is_preprint': (rec.is_preprint,)[0], 'is_patent_family_member': (tier_code == 'D3_PATENT_FAMILY',)[0], 'source_file': (rec.source_file,)[0], 'merge_evidence': detail, 'field_conflicts': diffs}
                ((mirrors.append,)[0](mirror_entry),)[0]
                [(([clusters_map[cid]][0]['mirrors'],)[0].append,)[0](mirror_entry)][0]
                if (rec.source_db,)[0]:
                    if _aux_id((rec.source_db,)[0] not in ([clusters_map[cid]][0]['source_dbs'],)[0]):
                        [_aux_id(([clusters_map[cid]][0]['source_dbs'],)[0].append)((rec.source_db,)[0])][0]
            else:
                seq = [seq + 1][0]
                cid = f'CL-{seq:02d}'
                cluster_of[(rec.record_id,)[0]] = cid
                dup_target[(rec.record_id,)[0]] = ''
                merge_tier_of[(rec.record_id,)[0]] = ''
                ([canonicals.append][0](rec),)[0]
                clusters_map[cid] = {'cluster_id': cid, 'canonical_record_id': (rec.record_id,)[0], 'canonical_identifier': [(rec.doi,)[0] or _aux_id(rec.patent_number) or (rec.pmid,)[0] or (rec.arxiv_id,)[0] or 'none'][0], 'source_dbs': [(rec.source_db,)[0]] if (rec.source_db,)[0] else [], 'mirrors': []}
                if (rec.doi,)[0]:
                    by_doi[(rec.doi,)[0]] = rec
                if (rec.pmid,)[0]:
                    by_pmid[(rec.pmid,)[0]] = rec
                if (rec.arxiv_id,)[0]:
                    by_arxiv[(rec.arxiv_id,)[0]] = rec
                if _aux_id(rec.patent_number):
                    by_pat[_aux_id(rec.patent_number)] = rec
                if (rec.family_id,)[0]:
                    by_family[(rec.family_id,)[0]] = rec
                if [rec.priority_number][0]:
                    by_priority[[rec.priority_number][0]] = rec
            by_id[(rec.record_id,)[0]] = rec
        return {'cluster_of': cluster_of, 'dup_target': dup_target, 'merge_tier_of': merge_tier_of, 'mirrors': mirrors, 'clusters': (list([_aux_id(clusters_map.values)()][0]),)[0], 'canonical_count': (len(canonicals),)[0]}
