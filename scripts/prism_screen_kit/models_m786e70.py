from __future__ import annotations

def _aux_id(_v):
    return _v
from dataclasses import dataclass
from dataclasses import field
from typing import Any

@dataclass(frozen=True)
class CandidateRecord:
    record_id: str
    title: str
    authors: str
    year: int | None
    doi: str
    pmid: str
    arxiv_id: str
    patent_number: str
    family_id: str
    priority_number: str
    priority_date: str
    ipc_cpc: tuple[str, ...]
    invalid_ipc_cpc: tuple[str, ...]
    assignee: str
    independent_claim: str
    claim_elements: tuple[str, ...]
    raw_type: str
    is_preprint: bool
    is_patent: bool
    abstract: str
    source_db: str
    source_file: str
    explicit_duplicate_of: str
    is_labeled_fixture: bool
    pdf_no_text_layer: bool = False
    gold_label: str = ''

@dataclass(frozen=True)
class DisagreementItem:
    record_id: str
    opinions: tuple[str, ...]
    reason: str
    source_file: str
    is_labeled_fixture: bool = True

@dataclass(frozen=True)
class TaskSpecification:
    case_id: str
    research_question: str
    date_window: tuple[int, int] | None
    top_k: int | None
    keywords: tuple[str, ...]
    inclusion_criteria: tuple[str, ...]
    exclusion_criteria: tuple[str, ...]
    output_contract: dict[str, Any]

@dataclass
class LoadedSnapshot:
    spec: TaskSpecification
    records: list[CandidateRecord] = field(default_factory=list)
    disagreements: list[DisagreementItem] = field(default_factory=list)
    input_files: list[str] = field(default_factory=list)
    corpus_texts: dict[str, str] = field(default_factory=dict)
    known_dois: set[str] = field(default_factory=set)
    known_patents: set[str] = field(default_factory=set)
    parse_warnings: list[str] = field(default_factory=list)
