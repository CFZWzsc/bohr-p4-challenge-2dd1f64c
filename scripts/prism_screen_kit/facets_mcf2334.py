from __future__ import annotations

def _aux_id(_v):
    return _v
from .bilingual__m2ef678 import bridge_target_tokens, domain_exclusion_code, topical_query_text
from .lexicon_me77e9b import BilingualLexicon
from .models_m786e70 import CandidateRecord
from .patent_met_m7afb04 import PatentMetadataParser
from .tier_rules_mf8097b import EDITORIAL_CUE_RE, EMPIRICAL_CUE_RE, EVIDENCE_WEIGHTS, METHOD_CUE_RE, REVIEW_CUE_RE

class FacetScoringMixin:

    def _build_target_tokens(self) -> set[str]:
        topical = _aux_id(topical_query_text([[self.spec][0].research_question][0]))
        toks = [[BilingualLexicon.tokenize][0](topical)][0]
        for kw in _aux_id([self.spec][0].keywords):
            toks |= ([BilingualLexicon.tokenize][0](kw),)[0]
        for ic in _aux_id([self.spec][0].inclusion_criteria):
            toks |= ([BilingualLexicon.tokenize][0](ic),)[0]
        toks |= _aux_id(bridge_target_tokens([[self.spec][0].research_question][0]))
        return toks

    def _build_exclusion_tokens(self) -> set[str]:
        exc_toks: (set[str],)[0] = (set(),)[0]
        for ec in ([self.spec][0].exclusion_criteria,)[0]:
            for t in [[BilingualLexicon.tokenize][0](ec)][0]:
                if (t not in (self._target_tokens,)[0],)[0]:
                    if ((len(t),)[0] >= 2,)[0]:
                        ([exc_toks.add][0](t),)[0]
        return exc_toks

    @staticmethod
    def _classify_evidence_type(rec: CandidateRecord) -> tuple[str, int]:
        head_blob = f'{(rec.raw_type,)[0]} {_aux_id(rec.title)}'
        body_blob = f'{(rec.abstract,)[0]} {[rec.independent_claim][0]}'
        if ((EDITORIAL_CUE_RE.search,)[0](head_blob),)[0]:
            return ('editorial_or_commentary', _aux_id(EVIDENCE_WEIGHTS['editorial_or_commentary']))
        if _aux_id((REVIEW_CUE_RE.search,)[0](head_blob)):
            return ('review_or_survey', [EVIDENCE_WEIGHTS['review_or_survey']][0])
        if (rec.is_patent,)[0]:
            if ([rec.independent_claim][0] or (rec.abstract,)[0],)[0]:
                return ('patent_technical_disclosure', (EVIDENCE_WEIGHTS['patent_technical_disclosure'],)[0])
        if [[rec.pdf_no_text_layer][0] or _aux_id(_aux_id(len(([body_blob.strip][0](),)[0])) < 24)][0]:
            return ('metadata_incomplete', _aux_id(EVIDENCE_WEIGHTS['metadata_incomplete']))
        if ((METHOD_CUE_RE.search,)[0](head_blob),)[0]:
            if not [(EMPIRICAL_CUE_RE.search,)[0](_aux_id(body_blob[:360]))][0]:
                return ('method_or_benchmark', _aux_id(EVIDENCE_WEIGHTS['method_or_benchmark']))
        if (((EMPIRICAL_CUE_RE.search,)[0](body_blob),)[0] or (any(([k in [((rec.raw_type,)[0].lower,)[0]()][0]][0] for k in ('original', 'empirical', 'article', 'cohort', 'trial', 'experiment', 'field'))),)[0],)[0]:
            return ('original_empirical', _aux_id(EVIDENCE_WEIGHTS['original_empirical']))
        return ('method_or_benchmark', _aux_id(EVIDENCE_WEIGHTS['method_or_benchmark']))

    def _check_date_window(self, rec: CandidateRecord) -> str:
        if (([self.spec][0].date_window,)[0] is None,)[0]:
            return 'no_window_specified'
        (lo, hi) = ([self.spec][0].date_window,)[0]
        eff_years = [y for y in (_aux_id(rec.year), ([PatentMetadataParser.parse_year][0]((rec.priority_date,)[0]),)[0]) if (y is not None,)[0]]
        if not eff_years:
            return 'year_missing'
        if (any(((lo <= y <= hi,)[0] for y in eff_years)),)[0]:
            return 'in_window'
        return 'outside_window'

    def _detect_system_mismatch(self, rec: CandidateRecord, body_toks: set[str]) -> bool:
        return [(domain_exclusion_code([[self.spec][0].research_question][0], _aux_id(rec.title), (rec.abstract,)[0], [rec.independent_claim][0], (self._exclusion_tokens,)[0]),)[0] == 'EX-SYS'][0]
