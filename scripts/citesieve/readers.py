"""Multi-format offline corpus ingestion with guarded optional PDF decoders."""

from __future__ import annotations

import csv
import io
import json
import re
import zlib
from pathlib import Path
from typing import Any, Callable

from .models import (
    DissentEntry,
    DocumentItem,
    PREPRINT_VENUES,
    ScreeningSpec,
    SnapshotBundle,
)

DOI_PATTERN = re.compile(r"\b(10\.\d{4,9}/[A-Za-z0-9._;:/()\-+]+)", re.I)
ARXIV_PATTERN = re.compile(r"\barXiv:\s*(\d{4}\.\d{4,5}(?:v\d+)?)\b", re.I)
PATENT_PATTERN = re.compile(r"\b((?:CN|US|WO|EP|JP|KR)\d{6,}[A-Z]\d?)\b")
YEAR_RANGE_PATTERN = re.compile(r"(19\d{2}|20\d{2})\s*[-–—~至to]+\s*(19\d{2}|20\d{2})")
YEAR_SINGLE_PATTERN = re.compile(r"\b(19\d{2}|20\d{2})\b")


def clean_doi(raw: str) -> str:
    txt = str(raw or "").strip()
    if not txt or "*" in txt:
        return ""
    txt = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", txt, flags=re.I)
    m = DOI_PATTERN.search(txt)
    val = m.group(1) if m else txt
    if "*" in val:
        return ""
    return val.rstrip(".,;:)]}").strip().lower()


def extract_year(val: Any) -> int | None:
    if isinstance(val, int) and 1900 <= val <= 2100:
        return val
    m = YEAR_SINGLE_PATTERN.search(str(val or ""))
    return int(m.group(1)) if m else None


def parse_year_window(spec_text: str) -> tuple[int | None, int | None]:
    m = YEAR_RANGE_PATTERN.search(spec_text or "")
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        return (min(lo, hi), max(lo, hi))
    years = [int(y) for y in YEAR_SINGLE_PATTERN.findall(spec_text or "")]
    if len(years) >= 2:
        return (min(years), max(years))
    return (None, None)


def _split_multi(val: Any) -> list[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if not val:
        return []
    return [tok.strip() for tok in re.split(r"[;|,\n]+", str(val)) if tok.strip()]


def _safe_quote_fragment(text: str, limit: int = 135) -> str:
    body = " ".join(str(text or "").split())
    if len(body) <= limit:
        return body
    cut = body[:limit]
    last_sp = cut.rfind(" ")
    if last_sp > int(limit * 0.65):
        return cut[:last_sp]
    return cut


def _extract_pdf_text_guarded(path: Path) -> tuple[str, str]:
    """Read PDF text using guarded fitz -> guarded pypdf -> stdlib FlateDecode fallback."""
    try:
        import fitz  # type: ignore

        chunks: list[str] = []
        with fitz.open(str(path)) as doc:
            for page in doc:
                chunks.append(page.get_text("text") or "")
        joined = "\n".join(c.strip() for c in chunks if c.strip())
        if joined:
            return joined, "pymupdf"
    except ImportError:
        pass
    except Exception:
        pass

    try:
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(str(path))
        chunks = [(p.extract_text() or "").strip() for p in reader.pages]
        joined = "\n".join(c for c in chunks if c)
        if joined:
            return joined, "pypdf"
    except ImportError:
        pass
    except Exception:
        pass

    # Pure-stdlib PDF text-stream fallback for uncompressed or FlateDecode text layers
    raw = path.read_bytes()
    streams = re.findall(rb"stream\r?\n(.*?)\r?\nendstream", raw, flags=re.S)
    collected: list[str] = []
    for st in streams[:120]:
        buf = st
        try:
            buf = zlib.decompress(st)
        except Exception:
            pass
        decoded = buf.decode("latin-1", errors="ignore")
        for seg in re.findall(r"\(([^()]{2,240})\)\s*Tj", decoded):
            cleaned = seg.replace(r"\(", "(").replace(r"\)", ")").strip()
            if cleaned:
                collected.append(cleaned)
    joined = " ".join(collected).strip()
    return joined, ("stdlib_pdf" if joined else "pdf_no_text_layer")


def _detect_preprint(study_type: str, venue: str, doi: str, arxiv_id: str, title: str) -> bool:
    low_blob = f"{study_type} {venue} {title}".lower()
    if arxiv_id or doi.startswith("10.1101/") or doi.startswith("10.48550/") or doi.startswith("10.26434/"):
        return True
    return any(v in low_blob for v in PREPRINT_VENUES)


def _normalize_record_dict(obj: dict[str, Any], source_file: str, locator: str, idx: int) -> DocumentItem:
    rec_id = str(
        obj.get("record_id")
        or obj.get("id")
        or obj.get("candidate_id")
        or obj.get("paper_id")
        or obj.get("doc_id")
        or f"REC-{idx:03d}"
    ).strip()
    title = str(obj.get("title") or obj.get("paper_title") or obj.get("headline") or "").strip()
    abstract = str(
        obj.get("abstract")
        or obj.get("summary")
        or obj.get("snippet")
        or obj.get("content")
        or obj.get("text")
        or ""
    ).strip()
    raw_auth = obj.get("authors") or obj.get("author") or obj.get("creators") or ""
    authors = ", ".join(str(a).strip() for a in raw_auth) if isinstance(raw_auth, list) else str(raw_auth).strip()
    year = extract_year(obj.get("year") or obj.get("pub_year") or obj.get("publication_date") or obj.get("date"))
    doi = clean_doi(str(obj.get("doi") or ""))
    if not doi:
        m_doi = DOI_PATTERN.search(f"{title} {abstract}")
        if m_doi:
            doi = clean_doi(m_doi.group(1))
    pmid = str(obj.get("pmid") or "").strip()
    arxiv_raw = str(obj.get("arxiv_id") or obj.get("arxiv") or "").strip()
    if not arxiv_raw:
        m_ax = ARXIV_PATTERN.search(f"{title} {abstract} {obj.get('url', '')}")
        if m_ax:
            arxiv_raw = m_ax.group(1)
    pub_no = str(obj.get("publication_number") or obj.get("patent_number") or obj.get("pub_no") or "").strip().upper()
    if not pub_no:
        m_pat = PATENT_PATTERN.search(f"{rec_id} {title}")
        if m_pat:
            pub_no = m_pat.group(1).upper()
    family_id = str(obj.get("family_id") or obj.get("docdb_family") or obj.get("patent_family") or "").strip()
    priority_number = str(obj.get("priority_number") or obj.get("priority_id") or "").strip().upper()
    priority_date = str(obj.get("priority_date") or obj.get("filing_date") or "").strip()
    ipc_cpc = _split_multi(obj.get("ipc_cpc") or obj.get("ipc") or obj.get("cpc") or obj.get("classifications"))
    assignee = str(obj.get("assignee") or obj.get("applicant") or "").strip()
    claim = str(obj.get("independent_claim") or obj.get("claim_1") or obj.get("claims") or "").strip()
    study_type = str(obj.get("study_type") or obj.get("document_type") or obj.get("pub_type") or obj.get("type") or "").strip()
    venue = str(obj.get("journal") or obj.get("venue") or obj.get("database") or obj.get("source_db") or "").strip()
    explicit_link = str(
        obj.get("duplicate_of")
        or obj.get("preprint_of")
        or obj.get("published_version_id")
        or obj.get("canonical_id")
        or obj.get("synthetic_duplicate_of")
        or ""
    ).strip()
    is_synth_dup = bool(
        obj.get("is_synthetic_duplicate")
        or obj.get("synthetic_duplicate")
        or "duplicate" in str(obj.get("fixture_role") or "").lower()
    )
    is_preprint = _detect_preprint(study_type, venue, doi, arxiv_raw, title)
    if pub_no and not study_type:
        study_type = "patent_technical_disclosure"
    quote_src = abstract or claim or title
    return DocumentItem(
        record_id=rec_id,
        title=title,
        abstract=abstract,
        authors=authors,
        year=year,
        doi=doi,
        pmid=pmid,
        arxiv_id=arxiv_raw,
        publication_number=pub_no,
        family_id=family_id,
        priority_number=priority_number,
        priority_date=priority_date,
        ipc_cpc=ipc_cpc,
        assignee=assignee,
        independent_claim=claim,
        study_type=study_type,
        venue=venue,
        source_file=source_file,
        locator=locator,
        explicit_link=explicit_link,
        is_synthetic_duplicate=is_synth_dup,
        is_preprint=is_preprint,
        raw_text_quote=_safe_quote_fragment(quote_src),
    )


def _extract_dissents_from_obj(obj: Any, source_file: str) -> list[DissentEntry]:
    found: list[DissentEntry] = []
    if not isinstance(obj, dict):
        return found
    for key in ("conflicting_opinions", "conflicts", "reviewer_conflicts", "disagreements", "dissenting_opinions", "opinions"):
        arr = obj.get(key)
        if not isinstance(arr, list):
            continue
        for row in arr:
            if not isinstance(row, dict):
                continue
            rid = str(row.get("record_id") or row.get("candidate_id") or row.get("id") or "").strip()
            if not rid:
                continue
            ops_raw = row.get("opinions") or row.get("reviewer_opinions") or row.get("views") or []
            ops = [str(o).strip() for o in ops_raw if str(o).strip()] if isinstance(ops_raw, list) else [str(ops_raw).strip()]
            reason = str(row.get("conflict_reason") or row.get("reason") or row.get("detail") or "").strip()
            found.append(DissentEntry(record_id=rid, opinions=ops, reason=reason, source_file=source_file))
    return found


def _parse_json_or_jsonl(text: str, rel: str, start_idx: int) -> tuple[list[DocumentItem], list[DissentEntry]]:
    items: list[DocumentItem] = []
    dissents: list[DissentEntry] = []
    stripped = text.strip()
    if not stripped:
        return items, dissents

    parsed_objs: list[Any] = []
    if rel.endswith(".jsonl"):
        for lno, line in enumerate(stripped.splitlines(), 1):
            ln = line.strip()
            if not ln:
                continue
            try:
                parsed_objs.append((f"line:{lno}", json.loads(ln)))
            except json.JSONDecodeError:
                continue
    else:
        try:
            parsed_objs.append(("root", json.loads(stripped)))
        except json.JSONDecodeError:
            for lno, line in enumerate(stripped.splitlines(), 1):
                ln = line.strip()
                if not ln:
                    continue
                try:
                    parsed_objs.append((f"line:{lno}", json.loads(ln)))
                except json.JSONDecodeError:
                    continue

    idx = start_idx
    for loc, payload in parsed_objs:
        match payload:
            case dict() as d:
                dissents.extend(_extract_dissents_from_obj(d, rel))
                container = None
                for k in ("candidates", "records", "papers", "documents", "items", "articles", "patents", "entries"):
                    if isinstance(d.get(k), list):
                        container = d[k]
                        break
                if container is not None:
                    for pos, row in enumerate(container, 1):
                        if isinstance(row, dict):
                            items.append(_normalize_record_dict(row, rel, f"item[{pos}]", idx))
                            idx += 1
                elif any(k in d for k in ("title", "abstract", "doi", "publication_number")):
                    items.append(_normalize_record_dict(d, rel, loc, idx))
                    idx += 1
            case list() as arr:
                for pos, row in enumerate(arr, 1):
                    if isinstance(row, dict):
                        items.append(_normalize_record_dict(row, rel, f"row[{pos}]", idx))
                        idx += 1
    return items, dissents


def _parse_delimited(text: str, rel: str, start_idx: int) -> tuple[list[DocumentItem], list[DissentEntry]]:
    delim = "\t" if rel.endswith(".tsv") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delim)
    items: list[DocumentItem] = []
    idx = start_idx
    for rno, row in enumerate(reader, 2):
        norm_row = {str(k).strip().lower(): (v or "").strip() for k, v in row.items() if k is not None}
        if not any(norm_row.values()):
            continue
        items.append(_normalize_record_dict(norm_row, rel, f"row:{rno}", idx))
        idx += 1
    return items, []


def _parse_bibtex(text: str, rel: str, start_idx: int) -> tuple[list[DocumentItem], list[DissentEntry]]:
    entries = re.split(r"(?m)^(?=@\w+\s*\{)", text)
    items: list[DocumentItem] = []
    idx = start_idx
    for pos, block in enumerate(entries, 1):
        hdr = re.match(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", block.strip())
        if not hdr:
            continue
        etype, citekey = hdr.group(1).lower(), hdr.group(2).strip()
        fields: dict[str, Any] = {"record_id": citekey, "study_type": etype}
        for fm in re.finditer(r"(\w+)\s*=\s*(?:\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}|\"([^\"]*)\"|(\d+))", block, flags=re.S):
            k = fm.group(1).lower()
            v = next((g for g in fm.groups()[1:] if g is not None), "")
            fields[k] = " ".join(v.replace("{", "").replace("}", "").split())
        items.append(_normalize_record_dict(fields, rel, f"bib:{citekey}", idx))
        idx += 1
    return items, []


def _parse_ris(text: str, rel: str, start_idx: int) -> tuple[list[DocumentItem], list[DissentEntry]]:
    blocks = re.split(r"(?m)^ER\s*-\s*$", text)
    items: list[DocumentItem] = []
    idx = start_idx
    for bno, block in enumerate(blocks, 1):
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        rec: dict[str, Any] = {}
        authors: list[str] = []
        notes: list[str] = []
        for ln in lines:
            m = re.match(r"^([A-Z0-9]{2})\s*-\s*(.*)$", ln.strip())
            if not m:
                continue
            tag, val = m.group(1), m.group(2).strip()
            match tag:
                case "ID" | "AN":
                    rec.setdefault("record_id", val)
                case "TI" | "T1":
                    rec["title"] = val
                case "AB" | "N2":
                    rec["abstract"] = f"{rec.get('abstract', '')} {val}".strip()
                case "AU" | "A1":
                    authors.append(val)
                case "PY" | "Y1":
                    rec["year"] = val
                case "DO":
                    rec["doi"] = val
                case "JO" | "T2" | "JF":
                    rec.setdefault("journal", val)
                case "DB":
                    rec.setdefault("database", val)
                case "TY":
                    rec["study_type"] = val
                case "N1":
                    notes.append(val)
        if not rec.get("title") and not rec.get("doi"):
            continue
        if authors:
            rec["authors"] = ", ".join(authors)
        joined_notes = " ".join(notes).lower()
        if "duplicate" in joined_notes:
            rec["is_synthetic_duplicate"] = True
            m_ref = re.search(r"duplicate_of\s*[:=]\s*([A-Za-z0-9_\-]+)", " ".join(notes), re.I)
            if m_ref:
                rec["duplicate_of"] = m_ref.group(1)
        items.append(_normalize_record_dict(rec, rel, f"ris:{bno}", idx))
        idx += 1
    return items, []


def _parse_markdown_or_text(text: str, rel: str, start_idx: int) -> tuple[list[DocumentItem], list[DissentEntry]]:
    if Path(rel).name.lower() in {"task.md", "readme.md", "instructions.md"}:
        return [], []
    sections = re.split(r"(?m)^(?=#{1,3}\s+|\[\d+\]\s+|Record\s+\w+[:：])", text)
    items: list[DocumentItem] = []
    idx = start_idx
    for sno, sec in enumerate(sections, 1):
        chunk = sec.strip()
        if len(chunk) < 25:
            continue
        lines = [ln.strip() for ln in chunk.splitlines() if ln.strip()]
        head = re.sub(r"^#+\s*", "", lines[0])
        body = " ".join(lines[1:]) if len(lines) > 1 else ""
        if not (DOI_PATTERN.search(chunk) or ARXIV_PATTERN.search(chunk) or PATENT_PATTERN.search(chunk) or len(lines) >= 2):
            continue
        items.append(
            _normalize_record_dict(
                {"title": head[:220], "abstract": body},
                rel,
                f"sec:{sno}",
                idx,
            )
        )
        idx += 1
    return items, []


PARSER_BY_EXT: dict[str, Callable[[str, str, int], tuple[list[DocumentItem], list[DissentEntry]]]] = {
    ".json": _parse_json_or_jsonl,
    ".jsonl": _parse_json_or_jsonl,
    ".csv": _parse_delimited,
    ".tsv": _parse_delimited,
    ".bib": _parse_bibtex,
    ".ris": _parse_ris,
    ".md": _parse_markdown_or_text,
    ".txt": _parse_markdown_or_text,
}


def _load_spec(input_dir: Path, raw_texts: dict[str, str]) -> ScreeningSpec:
    spec = ScreeningSpec()
    case_path = input_dir / "case.json"
    if case_path.is_file():
        try:
            txt = case_path.read_text(encoding="utf-8-sig")
            raw_texts["case.json"] = txt
            obj = json.loads(txt)
            if isinstance(obj, dict):
                spec.raw_case = obj
                spec.case_id = str(obj.get("case_id") or "")
                spec.research_question = str(
                    obj.get("research_question") or obj.get("task_instruction") or obj.get("query") or obj.get("question") or ""
                )
                spec.timeframe_raw = str(obj.get("timeframe") or obj.get("date_window") or obj.get("year_range") or "")
                spec.top_k = int(obj.get("top_k") or obj.get("k") or 5)
                spec.keywords = _split_multi(obj.get("keywords") or obj.get("query_terms") or [])
                spec.inclusion_criteria = _split_multi(obj.get("inclusion_criteria") or [])
                spec.exclusion_criteria = _split_multi(obj.get("exclusion_criteria") or [])
                if isinstance(obj.get("output_contract"), dict):
                    spec.output_contract = dict(obj["output_contract"])
                for ref_key in ("reference_set", "referenceSet", "known_relevant", "gold_set"):
                    if isinstance(obj.get(ref_key), list) and obj[ref_key]:
                        spec.reference_set = [str(x).strip().lower() for x in obj[ref_key] if str(x).strip()]
                        spec.reference_set_source = f"case.json:{ref_key}"
                        break
        except Exception:
            pass

    task_path = input_dir / "task.md"
    if task_path.is_file():
        t_txt = task_path.read_text(encoding="utf-8", errors="replace")
        raw_texts["task.md"] = t_txt
        spec.task_text = t_txt
        if not spec.research_question:
            spec.research_question = _safe_quote_fragment(t_txt, 260)

    win_src = f"{spec.timeframe_raw} {spec.research_question} {' '.join(spec.inclusion_criteria)} {spec.task_text[:500]}"
    spec.year_min, spec.year_max = parse_year_window(win_src)
    return spec


def ingest_snapshot(input_dir: Path) -> SnapshotBundle:
    if not input_dir.is_dir():
        return SnapshotBundle(
            input_root_exists=False,
            spec=ScreeningSpec(),
            items=[],
            dissents={},
            raw_file_texts={},
            source_files=[],
            ingest_warnings=[f"输入目录不存在: {input_dir.name}"],
        )

    raw_texts: dict[str, str] = {}
    spec = _load_spec(input_dir, raw_texts)
    all_items: list[DocumentItem] = []
    dissent_map: dict[str, list[DissentEntry]] = {}
    source_files: list[str] = []
    warnings: list[str] = []

    # Also check embedded candidates inside case.json if present
    if any(k in spec.raw_case for k in ("candidates", "records", "papers", "documents")):
        c_items, c_diss = _parse_json_or_jsonl(raw_texts.get("case.json", ""), "case.json", 1)
        all_items.extend(c_items)
        for d in c_diss:
            dissent_map.setdefault(d.record_id, []).append(d)

    for fp in sorted(input_dir.rglob("*")):
        if not fp.is_file() or "__pycache__" in fp.parts:
            continue
        rel = fp.relative_to(input_dir).as_posix()
        source_files.append(rel)
        if rel in {"case.json", "task.md"}:
            continue
        ext = fp.suffix.lower()
        if ext == ".pdf":
            pdf_txt, mode = _extract_pdf_text_guarded(fp)
            raw_texts[rel] = pdf_txt
            if not pdf_txt:
                warnings.append(f"PDF 无可提取文本层({mode}): {rel}")
                all_items.append(
                    DocumentItem(
                        record_id=f"PDF-{len(all_items) + 1:03d}",
                        title=fp.stem,
                        abstract="",
                        authors="",
                        year=extract_year(fp.stem),
                        doi="",
                        pmid="",
                        arxiv_id="",
                        publication_number="",
                        family_id="",
                        priority_number="",
                        priority_date="",
                        ipc_cpc=[],
                        assignee="",
                        independent_claim="",
                        study_type="metadata_incomplete",
                        venue="pdf_snapshot",
                        source_file=rel,
                        locator="pdf:no_text_layer",
                        raw_text_quote=fp.stem,
                        extra_notes=["material_not_machine_readable"],
                    )
                )
            else:
                parsed, _ = _parse_markdown_or_text(pdf_txt, rel, len(all_items) + 1)
                if parsed:
                    all_items.extend(parsed)
                else:
                    all_items.append(
                        _normalize_record_dict(
                            {"title": fp.stem, "abstract": pdf_txt[:1800]},
                            rel,
                            f"pdf:{mode}",
                            len(all_items) + 1,
                        )
                    )
            continue

        parser = PARSER_BY_EXT.get(ext)
        if parser is None:
            continue
        txt = fp.read_text(encoding="utf-8", errors="replace")
        raw_texts[rel] = txt
        parsed_items, parsed_diss = parser(txt, rel, len(all_items) + 1)
        all_items.extend(parsed_items)
        for d in parsed_diss:
            dissent_map.setdefault(d.record_id, []).append(d)

    # Deduplicate record_ids cleanly if two different files accidentally reused an identical bare ID
    seen_ids: dict[str, int] = {}
    for item in all_items:
        base_id = item.record_id
        count = seen_ids.get(base_id, 0)
        if count > 0:
            item.record_id = f"{base_id}__dup{count}"
        seen_ids[base_id] = count + 1

    return SnapshotBundle(
        input_root_exists=True,
        spec=spec,
        items=all_items,
        dissents=dissent_map,
        raw_file_texts=raw_texts,
        source_files=sorted(set(source_files)),
        ingest_warnings=warnings,
    )
