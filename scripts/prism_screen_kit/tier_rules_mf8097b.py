from __future__ import annotations

def _aux_id(_v):
    return _v
import re
TIER_PRIORITY = {'retain_core_evidence': 4, 'retain_secondary_context': 3, 'pending_human_review': 2, 'exclude_out_of_scope': 1, 'merged_duplicate': 0}
EVIDENCE_WEIGHTS = {'original_empirical': 20, 'patent_technical_disclosure': 18, 'method_or_benchmark': 14, 'metadata_incomplete': 8, 'review_or_survey': 6, 'editorial_or_commentary': 0}
REVIEW_CUE_RE = re.compile('\\b(review|survey|overview|meta-analysis|systematic\\s+review|scoping\\s+review|state\\s+of\\s+the\\s+art)\\b|综述|评述|进展汇总', re.IGNORECASE)
EDITORIAL_CUE_RE = re.compile('\\b(editorial|commentary|perspective|letter\\s+to|erratum|corrigendum|news\\s+and\\s+views|viewpoint)\\b|社论|新闻评论|勘误', re.IGNORECASE)
METHOD_CUE_RE = re.compile('\\b(benchmark|dataset|protocol|method(?:ology)?|pipeline|framework|toolbox|software|algorithm)\\b|基准|数据集|算法框架', re.IGNORECASE)
EMPIRICAL_CUE_RE = re.compile('\\b(measured|observed|experiment|experiments|experimental|devices?|cells?|cohort|randomized|controlled|clinical|field|sampled|monitored|pce|voc|t90|t95)\\b|n\\s*=\\s*\\d+|p\\s*[<>=]\\s*0?\\.\\d+|±|\\d+(?:\\.\\d+)?\\s*%|\\d+\\s*(?:h|hr|hours|mg|mmol|ms|ev|kv|nm|um)\\b|实测|实验|器件|样本量|对照|效率|稳定性', re.IGNORECASE)
TIE_BREAK_LADDER = ['tier_priority DESC', 'composite_score DESC', 'evidence_type_weight DESC', '(F1 + F2) DESC', 'year DESC', 'record_id ASC']
