"""Multi-format offline corpus harvester with zero RIS residue and guarded PDF fallback."""
from __future__ import annotations

import contextlib
import csv
import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

from .schema_types import (
    ARXIV_PATTERN,
    IPC_CPC_EXTRACT_PATTERN,
    PMID_PATTERN,
    THRESHOLD_PATTERN,
    CandidateDoc,
    CaseSpec,
    ConflictEntry,
    PatentProfile,
    canonicalize_doi,
    canonicalize_ipc_code,
    canonicalize_patent_pub,
    extract_year,
    parse_bool_flag,
    parse_year_window,
)

try:
    import fitz as _pymupdf  # type: ignore
except ImportError:
    _pymupdf = None

try:
    import pypdf as _pypdf  # type: ignore
except ImportError:
    _pypdf = None


RIS_LINE_RE = re.compile(r"^([A-Z0-9]{2})\s{1,3}-\s?(.*)$")
RIS_RESIDUE_LINE_RE = re.compile(r"(?m)^[A-Z0-9]{2}\s{1,3}-\s*")
RIS_INLINE_RESIDUE_RE = re.compile(r"\b(?:TY|ER|TI|T1|AB|N2|AU|A1|PY|Y1|DO|JO|JF)\s{1,2}-\s+")
PREPRINT_HINTS = (
    "preprint", "arxiv", "biorxiv", "medrxiv", "chemrxiv",
    "ssrn", "research square", "preprints.org", "techrxiv", "ess open archive", "预印本",
)
SYNTH_DUP_HINTS = ("duplicate export", "synthetic_fixture", "duplicate bibtex", "exact doi duplicate")
SKIP_FILENAMES = frozenset({"task.md", "readme.md", "license", "license.txt", "prompt.md"})
AUX_TEXT_SKIP_TOKENS = ("readme", "rubric", "notes", "query", "queries", "opinion", "conflict", "protocol", "criteria")


def scrub_ris_artifacts(text: str) -> str:
    if not text:
        return ""
    cleaned = RIS_RESIDUE_LINE_RE.sub("", text)
    cleaned = RIS_INLINE_RESIDUE_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\bER\s{1,2}-\s*$", "", cleaned).strip()
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def extract_first_surname(authors: str) -> str:
    if not authors:
        return ""
    first = re.split(r"[;\n]|(?:\band\b)", authors, maxsplit=1, flags=re.IGNORECASE)[0].strip()
    if "," in first:
        return re.sub(r"[^a-z\u4e00-\u9fff]", "", first.split(",", 1)[0].lower())
    parts = [p for p in re.split(r"\s+", first) if p]
    if not parts:
        return ""
    candidate = parts[0] if len(parts[0]) > 2 else parts[-1]
    return re.sub(r"[^a-z\u4e00-\u9fff]", "", candidate.lower())


def split_claim_elements(claim_text: str) -> list[str]:
    if not claim_text:
        return []
    parts = re.split(r"(?:;\s*|\(\s*[a-z0-9]\s*\)|\bcomprising\b|\bwherein\b|其特征在于)", claim_text, flags=re.IGNORECASE)
    return [p.strip(" .:,;-，。；：") for p in parts if len(p.strip(" .:,;-，。；：")) >= 8]


def pick_verbatim_excerpt(text: str, max_chars: int = 135) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "")).strip()
    if len(cleaned) <= max_chars:
        return cleaned
    window = cleaned[: max_chars + 1]
    if (cut := window.rfind(" ")) >= int(max_chars * 0.6):
        return window[:cut].rstrip(" ,;:")
    return cleaned[:max_chars].rstrip(" ,;:")


@dataclass(slots=True)
class HarvestBundle:
    spec: CaseSpec
    candidates: list[CandidateDoc] = field(default_factory=list)
    conflicts: dict[str, ConflictEntry] = field(default_factory=dict)
    raw_texts: dict[str, str] = field(default_factory=dict)
    processing_errors: list[dict[str, str]] = field(default_factory=list)


class CorpusHarvester:
    """Ingests heterogeneous offline literature/patent files into typed CandidateDoc records."""

    def __init__(self, case_path: Path | None = None, input_dir: Path | None = None) -> None:
        self.case_path = case_path
        self.input_dir = input_dir
        self._seq_counter = 0

    def _next_id(self, prefix: str = "REC") -> str:
        self._seq_counter += 1
        return f"{prefix}-{self._seq_counter:03d}"

    def harvest(self) -> HarvestBundle:
        root_dir = self._resolve_root_dir()
        if root_dir is None:
            missing_spec = CaseSpec(
                case_id="missing-input",
                input_missing=True,
                output_contract={"case_id": "string", "status": "string", "ranked_candidates": "array"},
            )
            return HarvestBundle(spec=missing_spec)

        raw_texts: dict[str, str] = {}
        proc_errors: list[dict[str, str]] = []
        case_obj: dict[str, Any] = {}
        task_text = ""

        if self.case_path and self.case_path.is_file():
            case_file = self.case_path
        elif (root_dir / "case.json").is_file():
            case_file = root_dir / "case.json"
        else:
            case_file = root_dir / "input.json"
        if case_file.is_file():
            rel_case = self._rel(case_file, root_dir)
            try:
                raw_case = case_file.read_text(encoding="utf-8", errors="replace")
                raw_texts[rel_case] = raw_case
                loaded = json.loads(raw_case)
                if isinstance(loaded, dict):
                    case_obj = loaded
            except Exception as exc:
                proc_errors.append({"file": rel_case, "error": f"case_json_parse_error: {exc}"})

        task_file = root_dir / "task.md"
        if task_file.is_file():
            rel_task = self._rel(task_file, root_dir)
            task_text = task_file.read_text(encoding="utf-8", errors="replace")
            raw_texts[rel_task] = task_text

        spec = self._build_case_spec(case_obj, task_text)
        candidates: list[CandidateDoc] = []
        conflicts: dict[str, ConflictEntry] = {}

        if case_obj:
            c_rel = self._rel(case_file, root_dir) if case_file.is_file() else "case.json"
            self._harvest_json_payload(case_obj, c_rel, spec, candidates, conflicts)

        # Scan all files under root_dir cleanly
        files_to_scan = sorted(p for p in root_dir.rglob("*") if p.is_file()) if root_dir.is_dir() else []
        for fpath in files_to_scan:
            rel = self._rel(fpath, root_dir)
            spec.source_files.append(rel)
            if case_file.is_file() and fpath.resolve() == case_file.resolve():
                continue
            if fpath.name.lower() in SKIP_FILENAMES:
                continue
            self._dispatch_file(fpath, rel, spec, candidates, conflicts, raw_texts, proc_errors)

        spec.source_files = sorted(dict.fromkeys(spec.source_files))
        self._apply_patent_windows(candidates, spec)
        self._collect_gold_labels(candidates, spec)

        if not case_obj and not candidates and not task_text.strip():
            spec.input_empty = True
        elif not candidates and len(case_obj) == 0:
            spec.input_empty = True

        return HarvestBundle(
            spec=spec,
            candidates=candidates,
            conflicts=conflicts,
            raw_texts=raw_texts,
            processing_errors=proc_errors,
        )

    def _resolve_root_dir(self) -> Path | None:
        if self.input_dir is not None:
            return self.input_dir if self.input_dir.is_dir() else None
        if self.case_path is not None:
            if self.case_path.is_file():
                return self.case_path.parent
            return None
        return None

    @staticmethod
    def _rel(path: Path, root: Path) -> str:
        try:
            return path.resolve().relative_to(root.resolve()).as_posix()
        except Exception:
            return path.name

    def _build_case_spec(self, case_obj: dict[str, Any], task_text: str) -> CaseSpec:
        cid = str(case_obj.get("case_id") or case_obj.get("id") or "unspecified-case").strip()
        rq = str(
            case_obj.get("research_question")
            or case_obj.get("question")
            or case_obj.get("task_instruction")
            or case_obj.get("query")
            or case_obj.get("task")
            or case_obj.get("topic")
            or case_obj.get("prompt")
            or ""
        ).strip()
        if not rq and task_text:
            lines = [ln.strip("#* >-") for ln in task_text.splitlines() if len(ln.strip()) >= 15]
            rq = lines[0] if lines else ""

        raw_tf = (
            case_obj.get("timeframe")
            or case_obj.get("date_window")
            or case_obj.get("year_range")
            or case_obj.get("year_window")
        )
        ymin, ymax = self._parse_structured_timeframe(raw_tf, f"{rq} {task_text}")
        if isinstance(case_obj.get("year_min"), int):
            ymin = case_obj["year_min"]
        if isinstance(case_obj.get("year_max"), int):
            ymax = case_obj["year_max"]
        tf_text = f"{ymin}-{ymax}" if (ymin and ymax) else (str(raw_tf or "") if not isinstance(raw_tf, (dict, list)) else "")

        cutoff_k = 5
        if (tk_hit := re.search(r"cutoff_k\s*[:=]\s*(\d+)", task_text, re.IGNORECASE)) is not None:
            cutoff_k = max(1, int(tk_hit.group(1)))
        elif isinstance(case_obj.get("cutoff_k"), int) and case_obj["cutoff_k"] > 0:
            cutoff_k = case_obj["cutoff_k"]
        elif isinstance(case_obj.get("top_k"), int) and case_obj["top_k"] > 0:
            cutoff_k = case_obj["top_k"]

        raw_contract = case_obj.get("output_contract")
        if isinstance(raw_contract, dict):
            contract: dict[str, Any] = dict(raw_contract)
        elif isinstance(raw_contract, list):
            contract = {str(k).strip(): "any" for k in raw_contract if str(k).strip()}
        else:
            contract = {}
        status_enum = self._extract_status_enum(contract)
        pref_report = self._extract_report_name(contract)

        keywords: list[str] = []
        for k_alias in ("keywords", "target_terms", "query_terms", "search_terms", "inclusion_terms"):
            kval = case_obj.get(k_alias)
            if isinstance(kval, list):
                keywords.extend(str(k).strip() for k in kval if str(k).strip())
        keywords = list(dict.fromkeys(keywords))

        inc_rules: list[str] = []
        for i_alias in ("inclusion_criteria", "inclusion_rules", "include_rules", "criteria"):
            ival = case_obj.get(i_alias)
            if isinstance(ival, list):
                inc_rules.extend(str(x).strip() for x in ival if str(x).strip())
        inc_rules = list(dict.fromkeys(inc_rules))

        exc_rules: list[str] = []
        for e_alias in ("exclusion_criteria", "exclusion_rules", "exclude_rules"):
            eval_list = case_obj.get(e_alias)
            if isinstance(eval_list, list):
                exc_rules.extend(str(x).strip() for x in eval_list if str(x).strip())
        exc_rules = list(dict.fromkeys(exc_rules))

        queries: list[dict[str, Any]] = []
        raw_q = case_obj.get("queries") or case_obj.get("search_queries") or []
        if isinstance(raw_q, list):
            for idx, qitem in enumerate(raw_q, start=1):
                if isinstance(qitem, dict):
                    queries.append(qitem)
                elif isinstance(qitem, str) and qitem.strip():
                    queries.append({"query_id": f"Q{idx}", "query_string": qitem.strip()})
        if not queries and (rq or keywords):
            queries.append({
                "query_id": "Q1",
                "source": "case.json",
                "research_question": rq[:160],
                "keywords": keywords[:12],
                "timeframe": f"{ymin}-{ymax}" if (ymin and ymax) else (tf_text or "unspecified"),
            })

        thresh: tuple[float, str] | None = None
        if (th := THRESHOLD_PATTERN.search(f"{rq} {task_text}")) is not None:
            thresh = (float(th.group(1)), th.group(2).lower())

        return CaseSpec(
            case_id=cid,
            research_question=rq,
            task_text=task_text,
            year_min=ymin,
            year_max=ymax,
            cutoff_k=cutoff_k,
            keywords=keywords,
            inclusion_rules=inc_rules,
            exclusion_rules=exc_rules,
            output_contract=contract,
            contract_status_enum=status_enum,
            queries=queries,
            threshold_hint=thresh,
            preferred_report_name=pref_report,
        )

    @staticmethod
    def _parse_structured_timeframe(raw_tf: Any, fallback_text: str) -> tuple[int | None, int | None]:
        if isinstance(raw_tf, dict):
            low_map = {str(k).strip().lower(): v for k, v in raw_tf.items()}
            lo: int | None = None
            hi: int | None = None
            for lk in ("start_year", "start", "from", "from_year", "min_year", "year_min", "begin", "after"):
                if lk in low_map and (yr := extract_year(low_map[lk])) is not None:
                    lo = yr
                    break
            for hk in ("end_year", "end", "to", "to_year", "max_year", "year_max", "until", "before"):
                if hk in low_map and (yr := extract_year(low_map[hk])) is not None:
                    hi = yr
                    break
            if lo is not None or hi is not None:
                return (min(lo, hi), max(lo, hi)) if (lo is not None and hi is not None) else (lo, hi)
        elif isinstance(raw_tf, (list, tuple)) and len(raw_tf) >= 2:
            lo = extract_year(raw_tf[0])
            hi = extract_year(raw_tf[1])
            if lo is not None or hi is not None:
                return (min(lo, hi), max(lo, hi)) if (lo is not None and hi is not None) else (lo, hi)
        elif isinstance(raw_tf, str) and raw_tf.strip():
            lo, hi = parse_year_window(raw_tf)
            if lo is not None or hi is not None:
                return lo, hi
        return parse_year_window(fallback_text)

    @staticmethod
    def _extract_status_enum(contract: dict[str, Any]) -> list[str]:
        st = contract.get("status")
        if isinstance(st, dict) and isinstance(st.get("enum"), list):
            return [str(v).strip() for v in st["enum"] if str(v).strip()]
        if isinstance(st, list):
            return [str(v).strip() for v in st if str(v).strip()]
        if isinstance(st, str) and "|" in st:
            return [v.strip() for v in st.split("|") if v.strip()]
        return ["answered", "partial", "insufficient_evidence", "missing_input"]

    @staticmethod
    def _extract_report_name(contract: dict[str, Any]) -> str:
        for key in ("report_file", "report", "report_path", "screening_report"):
            spec = contract.get(key)
            if isinstance(spec, dict) and isinstance(spec.get("value"), str) and spec["value"].strip():
                return Path(spec["value"].strip()).name
            if isinstance(spec, str) and spec.strip().endswith(".md"):
                return Path(spec.strip()).name
        for spec in contract.values():
            if isinstance(spec, dict) and spec.get("type") == "path" and isinstance(spec.get("value"), str) and spec["value"].strip().endswith(".md"):
                return Path(spec["value"].strip()).name
        return "screening-ranking-report.md"

    def _dispatch_file(
        self,
        fpath: Path,
        rel: str,
        spec: CaseSpec,
        candidates: list[CandidateDoc],
        conflicts: dict[str, ConflictEntry],
        raw_texts: dict[str, str],
        proc_errors: list[dict[str, str]],
    ) -> None:
        ext = fpath.suffix.lower()
        try:
            match ext:
                case ".pdf":
                    text, pdf_err = self._read_pdf_text(fpath)
                    raw_texts[rel] = text
                    if pdf_err:
                        proc_errors.append({"file": rel, "error": pdf_err})
                    candidates.append(self._doc_from_fulltext(rel, fpath.stem, text, is_pdf=True))
                case ".json":
                    raw = fpath.read_text(encoding="utf-8", errors="replace")
                    raw_texts[rel] = raw
                    payload = json.loads(raw)
                    self._harvest_json_payload(payload, rel, spec, candidates, conflicts)
                case ".jsonl" | ".ndjson":
                    raw = fpath.read_text(encoding="utf-8", errors="replace")
                    raw_texts[rel] = raw
                    for idx, ln in enumerate(raw.splitlines(), start=1):
                        if ln.strip():
                            obj = json.loads(ln)
                            if isinstance(obj, dict):
                                candidates.append(self._doc_from_mapping(obj, rel, f"line:{idx}"))
                case ".csv" | ".tsv":
                    raw = fpath.read_text(encoding="utf-8-sig", errors="replace")
                    raw_texts[rel] = raw
                    delim = "\t" if ext == ".tsv" else ","
                    candidates.extend(self._iter_csv_docs(raw, rel, delim, conflicts))
                case ".bib":
                    raw = fpath.read_text(encoding="utf-8", errors="replace")
                    raw_texts[rel] = raw
                    candidates.extend(self._iter_bibtex_docs(raw, rel))
                case ".ris" | ".enw" | ".nbib":
                    raw = fpath.read_text(encoding="utf-8", errors="replace")
                    raw_texts[rel] = raw
                    candidates.extend(self._iter_ris_docs(raw, rel))
                case ".txt" | ".md" | ".rst":
                    raw = fpath.read_text(encoding="utf-8", errors="replace")
                    raw_texts[rel] = raw
                    if re.search(r"(?m)^TY\s{1,2}-\s", raw):
                        candidates.extend(self._iter_ris_docs(raw, rel))
                    elif re.search(r"(?m)^@\w+\s*\{", raw):
                        candidates.extend(self._iter_bibtex_docs(raw, rel))
                    elif any(tok in fpath.name.lower() for tok in AUX_TEXT_SKIP_TOKENS):
                        return
                    else:
                        parsed = list(self._iter_markdown_docs(raw, rel))
                        candidates.extend(parsed)
                case _:
                    return
        except Exception as exc:
            proc_errors.append({"file": rel, "error": f"parse_failed({ext}): {exc}"})

    def _harvest_json_payload(
        self,
        payload: Any,
        rel: str,
        spec: CaseSpec,
        candidates: list[CandidateDoc],
        conflicts: dict[str, ConflictEntry],
    ) -> None:
        if isinstance(payload, list):
            for idx, item in enumerate(payload, start=1):
                if isinstance(item, dict):
                    if self._looks_like_conflict(item):
                        self._register_conflict(item, rel, conflicts)
                    elif self._looks_like_candidate(item):
                        candidates.append(self._doc_from_mapping(item, rel, f"index:{idx}"))
            return
        if not isinstance(payload, dict):
            return

        # Direct conflict object at root
        if self._looks_like_conflict(payload) and not self._looks_like_candidate(payload):
            self._register_conflict(payload, rel, conflicts)
            return

        # Extract conflicts if present
        for ckey in (
            "conflicting_opinions", "reviewer_opinions", "reviewer_conflicts", "disagreements",
            "conflicts", "reviewer_disagreements", "opinion_fixtures", "adjudication_fixtures",
        ):
            cval = payload.get(ckey)
            if isinstance(cval, list):
                for item in cval:
                    if isinstance(item, dict):
                        self._register_conflict(item, rel, conflicts)

        # Extract queries if present in non-case files
        if Path(rel).name.lower() not in {"case.json", "input.json"}:
            for qkey in ("queries", "search_queries", "query_log"):
                qval = payload.get(qkey)
                if isinstance(qval, list):
                    for qitem in qval:
                        if isinstance(qitem, dict):
                            spec.queries.append(qitem)

        # Extract candidate lists
        found_list = False
        for dkey in (
            "candidates", "records", "papers", "articles", "documents", "items",
            "patents", "entries", "exports", "hits", "results", "duplicate_exports",
        ):
            dval = payload.get(dkey)
            if isinstance(dval, list):
                found_list = True
                for idx, item in enumerate(dval, start=1):
                    if isinstance(item, dict) and self._looks_like_candidate(item):
                        candidates.append(self._doc_from_mapping(item, rel, f"{dkey}[{idx}]"))
        if not found_list and Path(rel).name.lower() not in {"case.json", "input.json"} and self._looks_like_candidate(payload):
            candidates.append(self._doc_from_mapping(payload, rel, "root"))

    @staticmethod
    def _looks_like_conflict(obj: dict[str, Any]) -> bool:
        keys = {str(k).lower() for k in obj.keys()}
        return bool(keys & {
            "opinions", "reviewer_opinions", "opinion_a", "opinion_b",
            "reviewer_a", "reviewer_b", "screener_a", "screener_b", "conflict_reason", "disagreement",
        })

    @staticmethod
    def _looks_like_candidate(obj: dict[str, Any]) -> bool:
        keys = {str(k).lower() for k in obj.keys()}
        if (keys & {"opinions", "reviewer_opinions", "reviewer_a", "screener_a"}) and not (keys & {"title", "article_title", "paper_title"}):
            return False
        return bool(keys & {"title", "article_title", "paper_title", "abstract", "doi", "publication_number", "patent_number", "independent_claim"})

    @staticmethod
    def _format_opinion_value(label: str, val: Any) -> str:
        if isinstance(val, dict):
            rev = str(val.get("reviewer") or val.get("screener") or val.get("author") or label).strip()
            verdict = str(val.get("decision") or val.get("verdict") or val.get("tier") or val.get("label") or "").strip()
            note = str(val.get("reason") or val.get("rationale") or val.get("note") or val.get("comment") or "").strip()
            parts = [p for p in (verdict, note) if p]
            if not parts:
                parts = [f"{k}={v}" for k, v in val.items() if str(v).strip()]
            body = " — ".join(parts)
            return f"{rev}: {body}" if rev else body
        text = str(val).strip()
        return f"{label}: {text}" if (label and not text.lower().startswith(f"{label.lower()}:") and not text.lower().startswith(f"{label.lower()}=")) else text

    @classmethod
    def _register_conflict(cls, item: dict[str, Any], rel: str, conflicts: dict[str, ConflictEntry]) -> None:
        rid = str(
            item.get("record_id")
            or item.get("paper_id")
            or item.get("doc_id")
            or item.get("candidate_id")
            or item.get("id")
            or ""
        ).strip()
        if not rid:
            return
        ops: list[str] = []
        for op_key in ("opinions", "reviewer_opinions"):
            raw_ops = item.get(op_key)
            if isinstance(raw_ops, list):
                for o in raw_ops:
                    formatted = cls._format_opinion_value("", o)
                    if formatted:
                        ops.append(formatted)
            elif isinstance(raw_ops, dict):
                for ok, ov in raw_ops.items():
                    formatted = cls._format_opinion_value(str(ok), ov)
                    if formatted:
                        ops.append(formatted)
        for alt_k in ("opinion_a", "opinion_b", "reviewer_a", "reviewer_b", "screener_a", "screener_b", "label_a", "label_b"):
            if (val := item.get(alt_k)) is not None and str(val).strip():
                ops.append(cls._format_opinion_value(alt_k, val))
        reason = str(item.get("conflict_reason") or item.get("reason") or item.get("disagreement") or item.get("note") or "").strip()
        if rid in conflicts:
            conflicts[rid].opinions.extend(o for o in ops if o not in conflicts[rid].opinions)
            if reason and reason not in conflicts[rid].conflict_reason:
                conflicts[rid].conflict_reason = f"{conflicts[rid].conflict_reason}; {reason}".strip("; ")
        else:
            conflicts[rid] = ConflictEntry(record_id=rid, opinions=ops, conflict_reason=reason, source_file=rel)

    @staticmethod
    def _format_authors_field(val: Any) -> str:
        if val is None:
            return ""
        if isinstance(val, list):
            parts: list[str] = []
            for entry in val[:8]:
                if isinstance(entry, dict):
                    fam = str(entry.get("family") or entry.get("last") or entry.get("surname") or "").strip()
                    giv = str(entry.get("given") or entry.get("first") or "").strip()
                    full = str(entry.get("name") or entry.get("literal") or "").strip()
                    if fam and giv:
                        parts.append(f"{fam}, {giv}")
                    elif fam or full:
                        parts.append(fam or full)
                elif str(entry).strip():
                    parts.append(str(entry).strip())
            return "; ".join(parts)
        return str(val).strip()

    def _doc_from_mapping(self, row: dict[str, Any], rel: str, locator: str) -> CandidateDoc:
        lower_map = {str(k).strip().lower(): v for k, v in row.items()}

        def grab(*names: str) -> str:
            for nm in names:
                val = lower_map.get(nm)
                if val is None:
                    continue
                if isinstance(val, list):
                    joined = "; ".join(str(x).strip() for x in val if str(x).strip())
                    if joined:
                        return joined
                elif str(val).strip():
                    return str(val).strip()
            return ""

        rid = grab("record_id", "paper_id", "doc_id", "candidate_id", "id", "uid", "key") or self._next_id()
        raw_title_val = lower_map.get("title") or lower_map.get("article_title") or lower_map.get("paper_title") or lower_map.get("ti") or lower_map.get("t1") or lower_map.get("headline")
        if isinstance(raw_title_val, list):
            raw_title_val = raw_title_val[0] if raw_title_val else ""
        title = scrub_ris_artifacts(str(raw_title_val or "").strip())
        raw_auth_val = lower_map.get("authors") or lower_map.get("author") or lower_map.get("first_author") or lower_map.get("creators") or lower_map.get("au")
        authors = scrub_ris_artifacts(self._format_authors_field(raw_auth_val))
        abstract = scrub_ris_artifacts(grab("abstract", "summary", "excerpt", "ab", "description", "snippet", "text"))
        venue = scrub_ris_artifacts(grab("venue", "journal", "source_title", "booktitle", "publication", "jo", "jf"))
        source_db = grab("database", "source_db", "source", "db", "provider") or Path(rel).stem
        study_type = grab("study_type", "doc_type", "publication_type", "type", "article_type")
        note = grab("note", "notes", "fixture_note", "comment")
        doi = canonicalize_doi(grab("doi", "do", "di"))
        pub_num = canonicalize_patent_pub(grab("publication_number", "patent_number", "pub_no", "patent_id"))
        year = extract_year(grab("year", "pub_year", "publication_year", "py", "date", "published_date"))

        arxiv_raw = grab("arxiv_id", "arxiv", "eprint")
        arxiv_id = ""
        if (ax := ARXIV_PATTERN.search(arxiv_raw or doi or venue)) is not None and ("arxiv" in (arxiv_raw + doi + venue).lower() or arxiv_raw):
            arxiv_id = ax.group(1)
        pmid_raw = grab("pmid", "pubmed_id")
        pmid = pm.group(1) if (pm := PMID_PATTERN.search(pmid_raw)) is not None else ""
        pmcid = grab("pmcid", "pmc_id")

        preprint_flag = parse_bool_flag(lower_map.get("is_preprint")) or any(
            h in f"{study_type} {venue} {source_db} {doi} {note}".lower() for h in PREPRINT_HINTS
        )
        synth_dup = (
            parse_bool_flag(lower_map.get("is_duplicate"))
            or parse_bool_flag(lower_map.get("is_synthetic_fixture"))
            or parse_bool_flag(lower_map.get("synthetic_fixture"))
            or any(h in f"{note} {abstract}".lower() for h in SYNTH_DUP_HINTS)
        )
        exp_dup = grab("duplicate_of", "preprint_of", "published_version_id", "same_study_as", "canonical_id")

        patent_obj: PatentProfile | None = None
        explicit_ipc_str = grab("ipc_cpc", "ipc", "cpc", "classifications", "classification")
        has_patent_cue = bool(
            pub_num
            or explicit_ipc_str
            or grab("family_id", "docdb_family", "priority_number", "independent_claim", "claim_1")
            or "patent" in f"{study_type} {source_db}".lower()
            or "专利" in f"{study_type} {source_db}"
        )
        if has_patent_cue:
            raw_codes = [c.strip() for c in re.split(r"[;,\n|]+", explicit_ipc_str) if c.strip()]
            valid_codes: list[str] = []
            invalid_codes: list[str] = []
            for code in raw_codes:
                norm_c, is_ok = canonicalize_ipc_code(code)
                (valid_codes if is_ok else invalid_codes).append(norm_c)
            if not valid_codes:
                for found in IPC_CPC_EXTRACT_PATTERN.findall(f"{title} {abstract}".upper()):
                    norm_c, is_ok = canonicalize_ipc_code(found)
                    if is_ok and norm_c not in valid_codes:
                        valid_codes.append(norm_c)
            claim_txt = scrub_ris_artifacts(grab("independent_claim", "claim_1", "claims", "claim_text"))
            patent_obj = PatentProfile(
                pub_number=pub_num,
                family_id=grab("family_id", "docdb_family", "docdb_family_id", "inpadoc_family").upper(),
                priority_number=re.sub(r"\s+", "", grab("priority_number", "priority_no", "priority_id").upper()),
                priority_date=grab("priority_date", "effective_priority_date", "filing_date"),
                ipc_cpc_raw=raw_codes,
                ipc_cpc_valid=valid_codes,
                ipc_cpc_invalid=invalid_codes,
                assignee=grab("assignee", "applicant", "organization"),
                claim_text=claim_txt,
                claim_elements=split_claim_elements(claim_txt),
            )
            if not study_type:
                study_type = "patent"

        gaps: list[str] = []
        if not abstract and not (patent_obj and patent_obj.claim_text):
            gaps.append("missing_abstract")
        if year is None:
            gaps.append("missing_year")
        if not (doi or pub_num or arxiv_id or pmid):
            gaps.append("missing_standard_identifier")

        excerpt_src = abstract or (patent_obj.claim_text if patent_obj else "") or title
        return CandidateDoc(
            record_id=rid,
            title=title,
            authors=authors or (patent_obj.assignee if patent_obj else ""),
            first_author_surname=extract_first_surname(authors or (patent_obj.assignee if patent_obj else "")),
            year=year,
            venue=venue or (patent_obj.assignee if patent_obj else ""),
            doi=doi,
            pmid=pmid,
            pmcid=pmcid,
            arxiv_id=arxiv_id,
            abstract=abstract,
            study_type_raw=study_type,
            is_preprint=preprint_flag,
            is_synthetic_duplicate=synth_dup,
            explicit_duplicate_of=exp_dup,
            source_file=rel,
            locator=locator,
            source_db=source_db,
            raw_excerpt=pick_verbatim_excerpt(excerpt_src),
            patent=patent_obj,
            gold_label=grab("gold_label", "gold_relevance", "gold_tier", "expected_tier", "expected_label", "reference_label"),
            metadata_gaps=gaps,
        )

    def _iter_csv_docs(
        self,
        raw_text: str,
        rel: str,
        delimiter: str,
        conflicts: dict[str, ConflictEntry],
    ) -> Iterator[CandidateDoc]:
        reader = csv.DictReader(io.StringIO(raw_text), delimiter=delimiter)
        for row_num, row in enumerate(reader, start=2):
            if not any(str(v or "").strip() for v in row.values()):
                continue
            low = {str(k or "").strip().lower(): str(v or "").strip() for k, v in row.items()}
            if any(low.get(k) for k in ("reviewer_a", "reviewer_b", "screener_a", "screener_b")) and not low.get("title"):
                self._register_conflict(low, rel, conflicts)
                continue
            yield self._doc_from_mapping(row, rel, f"row:{row_num}")

    def _iter_ris_docs(self, raw_text: str, rel: str) -> Iterator[CandidateDoc]:
        bucket: dict[str, list[str]] = {}
        active_tag = ""
        rec_index = 0

        def flush_bucket() -> CandidateDoc | None:
            nonlocal rec_index
            if not bucket:
                return None
            rec_index += 1
            title = scrub_ris_artifacts(" ".join(bucket.get("TI", []) + bucket.get("T1", []) + bucket.get("CT", [])))
            authors = "; ".join(scrub_ris_artifacts(a) for a in (bucket.get("AU", []) + bucket.get("A1", [])))
            abstract = scrub_ris_artifacts(" ".join(bucket.get("AB", []) + bucket.get("N2", [])))
            venue = scrub_ris_artifacts(" ".join(bucket.get("JF", []) + bucket.get("JO", []) + bucket.get("T2", [])))
            doi = canonicalize_doi(" ".join(bucket.get("DO", []) + bucket.get("DI", [])))
            year_raw = " ".join(bucket.get("PY", []) + bucket.get("Y1", []) + bucket.get("DA", []))
            rid = scrub_ris_artifacts(" ".join(bucket.get("AN", []) + bucket.get("ID", []))) or self._next_id("RIS")
            ty = scrub_ris_artifacts(" ".join(bucket.get("TY", [])))
            db = scrub_ris_artifacts(" ".join(bucket.get("DB", []))) or "RISExport"
            note = scrub_ris_artifacts(" ".join(bucket.get("N1", []) + bucket.get("NT", [])))
            if not (title or abstract or doi):
                return None
            mapped = {
                "record_id": rid,
                "title": title,
                "authors": authors,
                "year": year_raw,
                "doi": doi,
                "venue": venue,
                "abstract": abstract,
                "study_type": self._map_ris_type(ty),
                "database": db,
                "note": note,
            }
            return self._doc_from_mapping(mapped, rel, f"ris_record:{rec_index}")

        for line in raw_text.splitlines():
            if (match := RIS_LINE_RE.match(line)) is not None:
                tag, val = match.group(1), match.group(2).strip()
                if tag == "ER":
                    if (doc := flush_bucket()) is not None:
                        yield doc
                    bucket = {}
                    active_tag = ""
                else:
                    if tag == "TY" and bucket:
                        if (doc := flush_bucket()) is not None:
                            yield doc
                        bucket = {}
                    bucket.setdefault(tag, []).append(val)
                    active_tag = tag
            elif active_tag and line.strip():
                bucket[active_tag][-1] = f"{bucket[active_tag][-1]} {line.strip()}".strip()

        if (tail_doc := flush_bucket()) is not None:
            yield tail_doc

    @staticmethod
    def _map_ris_type(ris_ty: str) -> str:
        match ris_ty.upper():
            case "JOUR" | "JFULL" | "CONF" | "CPAPER":
                return "original_empirical"
            case "PAT":
                return "patent"
            case "UNPB" | "PREPRINT":
                return "preprint"
            case "EDBOOK" | "NEWS" | "MGZN":
                return "editorial"
            case _:
                return "article"

    def _iter_bibtex_docs(self, raw_text: str, rel: str) -> Iterator[CandidateDoc]:
        idx = 0
        length = len(raw_text)
        entry_no = 0
        while idx < length:
            at_pos = raw_text.find("@", idx)
            if at_pos == -1:
                break
            open_pos = raw_text.find("{", at_pos)
            if open_pos == -1:
                break
            entry_type = raw_text[at_pos + 1 : open_pos].strip().lower()
            depth = 1
            cursor = open_pos + 1
            while cursor < length and depth > 0:
                ch = raw_text[cursor]
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                cursor += 1
            block = raw_text[open_pos + 1 : cursor - 1]
            idx = cursor
            if entry_type in {"comment", "preamble", "string"}:
                continue
            comma = block.find(",")
            if comma == -1:
                continue
            cite_key = block[:comma].strip()
            fields = self._parse_bib_fields(block[comma + 1 :])
            entry_no += 1
            fields.setdefault("record_id", cite_key or self._next_id("BIB"))
            if "journal" in fields and "venue" not in fields:
                fields["venue"] = fields["journal"]
            fields.setdefault("study_type", "preprint" if entry_type == "misc" and "arxiv" in str(fields).lower() else entry_type)
            fields.setdefault("database", "BibTeXExport")
            yield self._doc_from_mapping(fields, rel, f"bib:{cite_key or entry_no}")

    @staticmethod
    def _parse_bib_fields(body: str) -> dict[str, str]:
        fields: dict[str, str] = {}
        pos = 0
        total = len(body)
        while pos < total:
            eq = body.find("=", pos)
            if eq == -1:
                break
            key = re.sub(r"[^a-zA-Z0-9_]", "", body[pos:eq]).lower()
            cur = eq + 1
            while cur < total and body[cur].isspace():
                cur += 1
            if cur >= total:
                break
            if body[cur] == "{":
                depth = 1
                start = cur + 1
                cur += 1
                while cur < total and depth > 0:
                    if body[cur] == "{":
                        depth += 1
                    elif body[cur] == "}":
                        depth -= 1
                    cur += 1
                val = body[start : cur - 1]
            elif body[cur] == '"':
                start = cur + 1
                cur += 1
                while cur < total and body[cur] != '"':
                    cur += 1
                val = body[start:cur]
                cur += 1
            else:
                start = cur
                while cur < total and body[cur] not in ",\n\r":
                    cur += 1
                val = body[start:cur]
            clean_val = re.sub(r"\s+", " ", val.replace("{", "").replace("}", "")).strip()
            if key:
                fields[key] = clean_val
            nxt_comma = body.find(",", cur)
            pos = nxt_comma + 1 if nxt_comma != -1 else total
        return fields

    def _iter_markdown_docs(self, raw_text: str, rel: str) -> Iterator[CandidateDoc]:
        blocks = re.split(r"(?m)^##+\s+", raw_text)
        if len(blocks) >= 3:
            for idx, blk in enumerate(blocks[1:], start=1):
                lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
                if not lines:
                    continue
                heading = lines[0]
                body = "\n".join(lines[1:])
                rid_m = re.match(r"^([A-Za-z0-9_-]{2,20})\s*[:：\-|]\s*(.+)$", heading)
                rid = rid_m.group(1) if rid_m else self._next_id("MD")
                title = rid_m.group(2) if rid_m else heading
                doi = canonicalize_doi(body)
                yr = extract_year(body)
                yield self._doc_from_mapping(
                    {"record_id": rid, "title": title, "year": yr or "", "doi": doi, "abstract": body},
                    rel,
                    f"section:{idx}",
                )
            return
        if len(raw_text.strip()) >= 80:
            yield self._doc_from_fulltext(rel, Path(rel).stem, raw_text, is_pdf=False)

    def _doc_from_fulltext(self, rel: str, stem: str, text: str, is_pdf: bool) -> CandidateDoc:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        title = lines[0][:220] if lines else stem
        doi = canonicalize_doi(text[:4000])
        yr = extract_year(text[:2500])
        abstract = ""
        if (abs_m := re.search(r"(?:abstract|摘要)[:\s\n]+(.{60,1200}?)(?:\n\n|\b1\.?\s+introduction\b|\bkeywords\b|$)", text, re.IGNORECASE | re.DOTALL)) is not None:
            abstract = re.sub(r"\s+", " ", abs_m.group(1)).strip()
        elif len(text.strip()) >= 120:
            abstract = re.sub(r"\s+", " ", text[:900]).strip()
        doc = self._doc_from_mapping(
            {"record_id": stem, "title": title, "year": yr or "", "doi": doi, "abstract": abstract, "database": "PDFText" if is_pdf else "LocalText"},
            rel,
            "fulltext",
        )
        if is_pdf and len(text.strip()) < 30:
            if "no_pdf_text_layer" not in doc.metadata_gaps:
                doc.metadata_gaps.append("no_pdf_text_layer")
        return doc

    @staticmethod
    def _read_pdf_text(fpath: Path) -> tuple[str, str]:
        if _pymupdf is not None:
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    try:
                        _pymupdf.TOOLS.mupdf_display_errors(False)
                        _pymupdf.TOOLS.mupdf_display_warnings(False)
                    except Exception:
                        pass
                    with _pymupdf.open(str(fpath)) as pdf_doc:
                        pages = [pg.get_text("text") for pg in pdf_doc]
                return "\n".join(pages).strip(), ""
            except Exception as exc:
                return "", f"pymupdf_error: {exc}"
        if _pypdf is not None:
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    reader = _pypdf.PdfReader(str(fpath))
                    pages = [(pg.extract_text() or "") for pg in reader.pages]
                return "\n".join(pages).strip(), ""
            except Exception as exc:
                return "", f"pypdf_error: {exc}"
        # Pure-stdlib minimal fallback extracting ASCII parenthesized strings from uncompressed streams
        try:
            raw = fpath.read_bytes()
            chunks = re.findall(rb"\(([ -~]{8,240})\)", raw)
            text = " ".join(c.decode("latin-1", errors="ignore") for c in chunks[:400]).strip()
            if text.startswith("%PDF-"):
                return "", ""
            return text, ""
        except Exception as exc:
            return "", f"pdf_stdlib_fallback_error: {exc}"

    @staticmethod
    def _apply_patent_windows(candidates: list[CandidateDoc], spec: CaseSpec) -> None:
        for doc in candidates:
            if doc.patent is None:
                continue
            eff_year = doc.patent.priority_year or doc.year
            if eff_year is None:
                doc.patent.date_window_status = "date_missing"
            elif spec.year_min is not None and eff_year < spec.year_min:
                doc.patent.date_window_status = "prior_to_window"
            elif spec.year_max is not None and eff_year > spec.year_max:
                doc.patent.date_window_status = "after_window"
            else:
                doc.patent.date_window_status = "within_window"

    @staticmethod
    def _collect_gold_labels(candidates: list[CandidateDoc], spec: CaseSpec) -> None:
        for doc in candidates:
            if doc.gold_label.lower() in {"relevant", "include", "core", "directly_relevant", "retain_core_evidence", "1", "true"}:
                spec.gold_relevant_ids.add(doc.record_id)
