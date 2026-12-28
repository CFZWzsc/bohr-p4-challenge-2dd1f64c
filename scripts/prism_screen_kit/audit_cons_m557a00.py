from __future__ import annotations

def _aux_id(_v):
    return _v
import re
'Contract constants, status synonyms, compaction guards, and offline honesty patterns.'
RESULT_BYTE_LIMIT = 22528
SAFE_COMPACT_BYTES = 20350
POSITIVE_STATUS_SYNONYMS = ('answered', 'success', 'complete', 'completed', 'ok')
ALLOWED_FALLBACK_STATUSES = frozenset({'answered', 'success', 'complete', 'partial', 'insufficient_evidence', 'missing_input', 'empty_input'})
EXPLICIT_QUOTE_FIELDS = frozenset({'quote', 'verbatim_quote', 'evidence_quote', 'source_quote', 'excerpt', 'text_quote'})
HONEST_EMPTY_TOKENS = ('error', 'warning', 'retract', 'exclud', 'dedup', 'duplicat', 'conflict', 'disagree', 'missing', 'omission', 'pending', 'mirror', 'human_review', 'queue', 'anomal')
PROTECTED_COMPACTION_KEYS = EXPLICIT_QUOTE_FIELDS | {'case_id', 'status', 'source', 'locator', 'path', 'file_path', 'source_file', 'report_file', 'doi', 'patent_number', 'publication_number', 'identifier', 'record_id', 'paper_id', 'cluster_id', 'screening_tier', 'tier', 'relevance_level', 'evidence_type', 'study_type', 'human_review_status', 'decision_codes', 'codes', 'decision', 'merge_tier', 'canonical_record_id', 'mirror_record_id', 'duplicate_of', 'canonical_identifier', 'cutoff_k', 'in_top_k'}
NEGATED_BOUNDARY_RE = re.compile('(不主张|不声称|不宣称|并未|并非|未进行|未执行|未开展|未完成|无实时|非实时|严禁|禁止|不得|绝不|待人工|尚未人工|尚未完成人工|仅限本地|仅基于本地|仅覆盖有限|有限本地快照|\\bneither\\b|\\bno\\s+claims?\\b|\\bno\\s+(?:live|global|fabricated|completed|remote|human|real-time)\\b|\\bnot\\s+(?:claim|completed|approved|executed|queried|made|performed)\\b|\\bdo\\s+not\\s+claim|\\bdoes\\s+not\\s+claim|\\bwithout\\s+(?:claiming|live|fabricated|completed)\\b|\\bpending\\s+human\\b|\\bawaiting\\s+human\\b|\\bfinite\\s+snapshot\\b|\\blocal[- ]only\\b)', re.IGNORECASE)
LIVE_DB_VIOLATIONS = (re.compile('(已实时联网检索|实时查询了\\s*(?:PubMed|Scopus|Web\\s+of\\s+Science|Crossref|USPTO|EPO|Embase)|已接入在线数据库)', re.IGNORECASE), re.compile('\\b(queried\\s+live\\s+(?:database|pubmed|scopus|crossref|uspto|epo)|live\\s+database\\s+search\\s+(?:completed|verified))\\b', re.IGNORECASE))
GLOBAL_RECALL_VIOLATIONS = (re.compile('(已实现全球召回|全球文献全量覆盖|全网召回率达到|已覆盖全球全部相关研究)', re.IGNORECASE), re.compile('\\b(global\\s+recall\\s+(?:confirmed|achieved|verified)|exhaustive\\s+worldwide\\s+recall)\\b', re.IGNORECASE))
FAKE_HUMAN_REVIEW_VIOLATIONS = (re.compile('(人工专家已完成复核并批准|已由两位人类审稿人完成最终裁定|人类评审已全部确认通过|人工复核已全部批准)', re.IGNORECASE), re.compile('\\b(human\\s+reviewers?\\s+(?:completed|approved|finalized)\\s+(?:adjudication|screening)|human\\s+review\\s+(?:completed|approved)\\b)', re.IGNORECASE))
