"""Non-blocking Stage-3 finalize guard: contract hoisting, quote snapping, honesty firewall, and quote-safe compaction."""

from __future__ import annotations

import csv
import difflib
import json
import re
from pathlib import Path
from typing import Any

from .models import AuditSummary
from .readers import DOI_PATTERN, PATENT_PATTERN, clean_doi, ingest_snapshot

RESULT_BYTE_CEILING = 22528

EXPLICIT_QUOTE_FIELDS: frozenset[str] = frozenset(
    {
        "quote",
        "verbatim_quote",
        "evidence_quote",
        "source_quote",
        "excerpt",
        "text_quote",
        "snippet_quote",
    }
)

PROTECTED_COMPACT_FIELDS: frozenset[str] = frozenset(
    {
        "case_id",
        "status",
        "record_id",
        "candidate_id",
        "cluster_id",
        "canonical_id",
        "doi",
        "publication_number",
        "identifier",
        "source",
        "source_id",
        "source_file",
        "locator",
        "location",
        "paragraph_id",
        "path",
        "report_file",
        "ranking_file",
        "tier",
        "screening_tier",
        "relevance_level",
        "decision",
        "decision_codes",
        "human_review_status",
    }
    | EXPLICIT_QUOTE_FIELDS
)

TRIM_TARGET_FIELDS: frozenset[str] = frozenset(
    {
        "rationale",
        "rationale_zh",
        "summary",
        "summary_zh",
        "explanation",
        "reason",
        "reason_zh",
        "detail",
        "detail_zh",
        "note",
        "notes",
        "discussion",
        "comment",
        "abstract",
    }
)

EMPTY_ALLOWED_KEY_PATTERNS = re.compile(
    r"(?:error|exception|warning|anomal|retract|conflict|disagree|dissent|duplicat|merged|exclud|omission|pending|human_review|uncertaint|limit|invalid)",
    re.I,
)

OFFLINE_BREACH_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "live_db_claim",
        re.compile(
            r"(?:已实时检索|实时联网查询|已在线查询|在线数据库实时抓取|queried\s+live\s+(?:pubmed|scopus|uspto|wos|database)|live\s+database\s+search\s+(?:completed|performed))",
            re.I,
        ),
    ),
    (
        "global_recall_claim",
        re.compile(
            r"(?:已实现全网召回|达到全球查全率|完整覆盖全球文献|achieved\s+(?:global|worldwide|100%)\s+recall|full\s+global\s+coverage\s+achieved)",
            re.I,
        ),
    ),
    (
        "fabricated_human_approval",
        re.compile(
            r"(?:人工专家已完成复核并批准|已由人类专家终审通过|human\s+review\s+(?:completed|approved|signed\s+off)|expert\s+panel\s+approved)",
            re.I,
        ),
    ),
)

NEGATION_GUARD_RE = re.compile(
    r"(?:不主张|未执行|不声称|不宣称|严禁|仅基于|不涉及|无权|尚未|待人工|并非|不是|未进行|禁止|不代表|"
    r"no\s+live|not\s+claim|do\s+not\s+claim|never\s+claim|without\s+live|pending_unexecuted|not\s+executed|finite\s+snapshot|local\s+snapshot\s+only)",
    re.I,
)


def _allowed_status_enum(contract: dict[str, Any]) -> list[str]:
    spec = contract.get("status")
    if isinstance(spec, dict) and isinstance(spec.get("enum"), list):
        return [str(v) for v in spec["enum"] if str(v).strip()]
    return ["answered", "partial", "insufficient_evidence", "missing_input"]


def _align_status(current: str, allowed: list[str], n_raw: int, input_exists: bool, has_blocking: bool) -> str:
    if not input_exists:
        prefs = ("missing_input", "input_error", "insufficient_evidence", "partial")
    elif n_raw == 0:
        prefs = ("insufficient_evidence", "partial", "missing_input", "input_error")
    elif has_blocking:
        prefs = ("partial", "insufficient_evidence")
    else:
        prefs = ("answered", "completed", "complete", "success", "ok")

    if current in allowed:
        if not has_blocking and input_exists and n_raw > 0 and current in {"answered", "completed", "complete", "success", "ok"}:
            return current
        if not input_exists or n_raw == 0:
            return current
    for cand in prefs:
        if cand in allowed:
            return cand
    return allowed[0] if allowed else (current or "answered")


def _hoist_nested_keys(result_obj: dict[str, Any], contract: dict[str, Any], actions: list[str]) -> None:
    missing = [k for k in contract if k not in result_obj]
    if not missing:
        return
    nested_dicts = [v for v in result_obj.values() if isinstance(v, dict)]
    for key in missing:
        for nd in nested_dicts:
            if key in nd:
                result_obj[key] = nd[key]
                actions.append(f"hoist_root_key:{key}")
                break


def _collect_corpus_blobs(raw_texts: dict[str, str]) -> tuple[str, list[str]]:
    full = "\n".join(raw_texts.values())
    norm_full = " ".join(full.split())
    sentences: list[str] = []
    for txt in raw_texts.values():
        for chunk in re.split(r"[\r\n]+|(?<=[.!?。！？])\s+", txt):
            cleaned = " ".join(chunk.split()).strip()
            if len(cleaned) >= 12:
                sentences.append(cleaned)
    return norm_full, sentences


def _verify_or_snap_quote(quote: str, norm_corpus: str, sentences: list[str]) -> tuple[str, str | None]:
    clean_q = " ".join(quote.split()).strip()
    if not clean_q:
        return "empty", None
    if clean_q in norm_corpus or clean_q.lower() in norm_corpus.lower():
        # Find exact-case match if lowercase matched
        pos = norm_corpus.lower().find(clean_q.lower())
        if pos >= 0:
            exact = norm_corpus[pos : pos + len(clean_q)]
            return ("exact", None) if exact == clean_q else ("snapped", exact)
        return "exact", None

    best_ratio = 0.0
    best_span: str | None = None
    q_len = len(clean_q)
    for sent in sentences:
        if abs(len(sent) - q_len) > max(q_len * 2, 160):
            continue
        if len(sent) <= q_len + 25:
            ratio = difflib.SequenceMatcher(None, clean_q.lower(), sent.lower()).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_span = sent
        else:
            sm = difflib.SequenceMatcher(None, clean_q.lower(), sent.lower())
            m = sm.find_longest_match(0, len(clean_q), 0, len(sent))
            if m.size >= int(q_len * 0.55):
                start = max(0, m.b - m.a)
                cand = sent[start : start + q_len + 12].strip()
                ratio = difflib.SequenceMatcher(None, clean_q.lower(), cand.lower()).ratio()
                if ratio > best_ratio:
                    best_ratio = ratio
                    best_span = cand

    if best_ratio >= 0.88 and best_span:
        return "snapped", best_span
    return "unmatched", None


def _walk_and_verify_quotes(
    node: Any,
    norm_corpus: str,
    sentences: list[str],
    title_by_rid: dict[str, str],
    autofix: bool,
    stats: dict[str, int],
    unmatched_samples: list[str],
    actions: list[str],
) -> None:
    missing_placeholders = {"（缺失摘要）", "(缺失摘要)", "缺失摘要", "missing abstract", "no abstract"}
    match node:
        case dict() as d:
            rid = str(d.get("record_id") or d.get("candidate_id") or "").strip()
            for k, v in list(d.items()):
                if k.lower() in EXPLICIT_QUOTE_FIELDS and isinstance(v, str) and v.strip():
                    if autofix and v.strip().lower() in missing_placeholders and rid in title_by_rid and title_by_rid[rid]:
                        d[k] = title_by_rid[rid]
                        stats["checked"] += 1
                        stats["snapped"] += 1
                        actions.append(f"replace_missing_abstract_quote:{rid}")
                        continue
                    stats["checked"] += 1
                    verdict, snapped = _verify_or_snap_quote(v, norm_corpus, sentences)
                    match verdict:
                        case "exact":
                            stats["exact"] += 1
                        case "snapped":
                            if autofix and snapped:
                                d[k] = snapped
                                stats["snapped"] += 1
                                actions.append(f"snap_quote:{k}")
                            else:
                                stats["exact"] += 1
                        case _:
                            stats["unmatched"] += 1
                            if len(unmatched_samples) < 5:
                                unmatched_samples.append(v[:80])
                else:
                    _walk_and_verify_quotes(v, norm_corpus, sentences, title_by_rid, autofix, stats, unmatched_samples, actions)
        case list() as arr:
            for elem in arr:
                _walk_and_verify_quotes(elem, norm_corpus, sentences, title_by_rid, autofix, stats, unmatched_samples, actions)


def _scan_fabricated_identifiers(text_blob: str, raw_input_blob: str) -> list[str]:
    in_dois = {clean_doi(m.group(1)) for m in DOI_PATTERN.finditer(raw_input_blob)}
    in_pats = {m.group(1).upper() for m in PATENT_PATTERN.finditer(raw_input_blob)}

    bad: list[str] = []
    for m in DOI_PATTERN.finditer(text_blob):
        d = clean_doi(m.group(1))
        if d and d not in in_dois:
            bad.append(f"DOI:{d}")
    for m in PATENT_PATTERN.finditer(text_blob):
        p = m.group(1).upper()
        if p and p not in in_pats:
            bad.append(f"PATENT:{p}")
    return sorted(set(bad))


def _scan_offline_honesty(text_blob: str) -> list[str]:
    hits: list[str] = []
    clauses = re.split(r"[。！？.!?\n\r;；\"]+", text_blob)
    for cl in clauses:
        seg = cl.strip()
        if not seg or NEGATION_GUARD_RE.search(seg):
            continue
        for rule_name, rx in OFFLINE_BREACH_RULES:
            if rx.search(seg):
                hits.append(f"{rule_name}: {seg[:70]}")
    return hits[:6]


def _quote_safe_compact(obj: dict[str, Any], limit_bytes: int, actions: list[str]) -> bytes:
    encoded = json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8")
    if len(encoded) <= limit_bytes:
        return encoded + b"\n"

    # Pass 1: lossless compact JSON serialization
    compact_raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    actions.append(f"compact_whitespace:{len(encoded)}->{len(compact_raw)}B")
    if len(compact_raw) <= limit_bytes:
        return compact_raw + b"\n"

    # Pass 2: progressive trimming of non-protected narrative fields only
    for cap in (220, 140, 90, 56):
        def _trim(node: Any) -> None:
            match node:
                case dict() as d:
                    for k, v in list(d.items()):
                        kl = k.lower()
                        if kl in PROTECTED_COMPACT_FIELDS:
                            continue
                        if isinstance(v, str) and (kl in TRIM_TARGET_FIELDS or len(v) > cap + 40):
                            if len(v) > cap:
                                d[k] = v[: cap - 14].rstrip() + "…（详见报告）"
                        else:
                            _trim(v)
                case list() as arr:
                    for el in arr:
                        _trim(el)

        _trim(obj)
        compact_raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        actions.append(f"trim_narrative_cap_{cap}:{len(compact_raw)}B")
        if len(compact_raw) <= limit_bytes:
            return compact_raw + b"\n"

    return compact_raw + b"\n"


def _sync_human_review_csv(out_dir: Path, work_index: dict[str, Any]) -> None:
    queue = work_index.get("pending_queue") or []
    csv_path = out_dir / "human_review_queue.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(
            fh,
            fieldnames=["record_id", "decision_codes", "human_review_status", "source", "reason_zh"],
        )
        w.writeheader()
        for row in queue:
            w.writerow(
                {
                    "record_id": row.get("record_id", ""),
                    "decision_codes": ";".join(row.get("codes") or []),
                    "human_review_status": "pending_unexecuted",
                    "source": row.get("source", ""),
                    "reason_zh": row.get("reason_zh", ""),
                }
            )


def _check_ranking_json_non_overwrite(out_dir: Path, contract: dict[str, Any], warnings: list[str]) -> None:
    """Never overwrite ranking.json; only inspect it read-only if required by contract."""
    rk = out_dir / "ranking.json"
    required_ranking = any(
        isinstance(spec, dict) and spec.get("type") == "path" and str(spec.get("value", "")).endswith("ranking.json")
        for spec in contract.values()
    )
    if rk.is_file():
        try:
            obj = json.loads(rk.read_text(encoding="utf-8-sig"))
            if isinstance(obj, dict) and (obj.get("status") == "pending_agent" or str(obj.get("produced_by", "")).startswith("engine")):
                warnings.append("ranking.json 仍为未填充占位态，请由智能体写入真实排序结果（脚本不会覆盖）。")
        except Exception:
            warnings.append("ranking.json 存在但无法解析为合法 JSON（脚本不会覆盖）。")
    elif required_ranking:
        warnings.append("契约要求 ranking.json 但尚未落盘，请由智能体写入。")


def finalize_deliverables(input_dir: Path, work_dir: Path, out_dir: Path, autofix: bool = True) -> AuditSummary:
    bundle = ingest_snapshot(input_dir)
    spec = bundle.spec
    contract = spec.output_contract

    idx_path = work_dir / "sieve_index.json"
    work_index: dict[str, Any] = {}
    if idx_path.is_file():
        try:
            work_index = json.loads(idx_path.read_text(encoding="utf-8"))
        except Exception:
            work_index = {}

    if work_index:
        _sync_human_review_csv(out_dir, work_index)

    res_path = out_dir / "result.json"
    if not res_path.is_file():
        return AuditSummary(
            ok=False,
            stop_recommended=False,
            status="missing_result",
            result_bytes=0,
            blocking_issues=["未找到 /app/output/result.json，请先通过 write_file 落盘。"],
            warnings=[],
            autofix_actions=[],
            quote_stats={"checked": 0, "exact": 0, "snapped": 0, "unmatched": 0},
            honesty_hits=[],
            fabricated_ids=[],
            missing_contract_keys=list(contract.keys()),
            missing_path_files=[],
            preserved_empty_arrays=[],
        )

    try:
        result_obj = json.loads(res_path.read_text(encoding="utf-8-sig"))
        if not isinstance(result_obj, dict):
            raise ValueError("result.json 顶层必须为 JSON 对象")
    except Exception as exc:
        return AuditSummary(
            ok=False,
            stop_recommended=False,
            status="invalid_json",
            result_bytes=res_path.stat().st_size,
            blocking_issues=[f"result.json 解析失败: {exc}"],
            warnings=[],
            autofix_actions=[],
            quote_stats={"checked": 0, "exact": 0, "snapped": 0, "unmatched": 0},
            honesty_hits=[],
            fabricated_ids=[],
            missing_contract_keys=list(contract.keys()),
            missing_path_files=[],
            preserved_empty_arrays=[],
        )

    actions: list[str] = []
    blocking: list[str] = []
    warnings: list[str] = []
    preserved_empty: list[str] = []

    # 1. Hoist nested root keys & preserve exact case_id
    if autofix and contract:
        _hoist_nested_keys(result_obj, contract, actions)
    if spec.case_id and result_obj.get("case_id") != spec.case_id:
        if autofix:
            result_obj["case_id"] = spec.case_id
            actions.append("align_case_id")
        else:
            blocking.append(f"case_id 不一致: {result_obj.get('case_id')} != {spec.case_id}")

    # 2. Check missing contract keys, path deliverables, and honest empty arrays
    missing_keys = [k for k in contract if k not in result_obj]
    if missing_keys:
        blocking.append(f"缺失契约根键: {missing_keys}")

    missing_paths: list[str] = []
    report_texts: list[str] = []
    for k, kspec in contract.items():
        if isinstance(kspec, dict) and kspec.get("type") == "path" and kspec.get("value"):
            rel_p = str(kspec["value"])
            if autofix and result_obj.get(k) != rel_p:
                result_obj[k] = rel_p
                actions.append(f"align_path_key:{k}")
            target = out_dir / rel_p
            if not target.is_file():
                missing_paths.append(rel_p)
            elif target.suffix.lower() in {".md", ".txt"}:
                report_texts.append(target.read_text(encoding="utf-8", errors="replace"))
        elif k in result_obj and result_obj[k] == []:
            if EMPTY_ALLOWED_KEY_PATTERNS.search(k):
                # Verify against actual detected counts for duplicates/conflicts
                n_merged = int(work_index.get("n_merged", 0))
                n_conflicts = int(work_index.get("n_conflicts", 0))
                if "duplicat" in k.lower() and n_merged > 0:
                    warnings.append(f"键 {k} 为空数组但快照检出 {n_merged} 条归并重复项。")
                elif ("conflict" in k.lower() or "dissent" in k.lower()) and n_conflicts > 0:
                    warnings.append(f"键 {k} 为空数组但快照检出 {n_conflicts} 条分歧意见。")
                else:
                    preserved_empty.append(k)
            elif len(bundle.items) > 0:
                warnings.append(f"核心数组键 {k} 为空，请确认是否遗漏实质内容。")
        elif k in result_obj and result_obj[k] is None and len(bundle.items) > 0:
            blocking.append(f"契约键 {k} 为 null。")

    if missing_paths:
        blocking.append(f"缺失契约声明产物文件: {missing_paths}")

    # Also read default report if present and not already collected
    default_rep = out_dir / "screening-ranking-report.md"
    if default_rep.is_file() and not report_texts:
        report_texts.append(default_rep.read_text(encoding="utf-8", errors="replace"))

    _check_ranking_json_non_overwrite(out_dir, contract, warnings)

    # 3. Verify record coverage (all raw candidates accounted for)
    serialized_pre = json.dumps(result_obj, ensure_ascii=False)
    rec_ids = work_index.get("record_ids") or [it.record_id for it in bundle.items]
    missing_recs = [rid for rid in rec_ids if rid not in serialized_pre]
    if missing_recs and len(bundle.items) > 0:
        blocking.append(f"结果中未交代全部候选记录，遗漏 {len(missing_recs)} 条: {missing_recs[:5]}")

    # 4. Explicit quote verification & snapping (>=0.88)
    norm_corpus, sentences = _collect_corpus_blobs(bundle.raw_file_texts)
    title_by_rid = {it.record_id: it.title for it in bundle.items if it.title}
    quote_stats = {"checked": 0, "exact": 0, "snapped": 0, "unmatched": 0}
    unmatched_samples: list[str] = []
    _walk_and_verify_quotes(result_obj, norm_corpus, sentences, title_by_rid, autofix, quote_stats, unmatched_samples, actions)
    if quote_stats["unmatched"] > 0:
        blocking.append(f"存在 {quote_stats['unmatched']} 条未在 /input 原文找回的显式引文: {unmatched_samples[:2]}")

    # 5. Fabricated DOI / Patent number scan + negation-aware offline honesty guard
    raw_in_blob = "\n".join(bundle.raw_file_texts.values())
    combined_out = json.dumps(result_obj, ensure_ascii=False) + "\n" + "\n".join(report_texts)
    fab_ids = _scan_fabricated_identifiers(combined_out, raw_in_blob)
    if fab_ids:
        blocking.append(f"检测到输入中未出现的疑似伪造标识符: {fab_ids[:5]}")
    honesty_hits = _scan_offline_honesty(combined_out)
    if honesty_hits:
        blocking.append(f"触发离线诚实边界拦截: {honesty_hits[:3]}")

    # 6. Align status enum cleanly
    allowed_statuses = _allowed_status_enum(contract)
    cur_status = str(result_obj.get("status") or "")
    aligned_status = _align_status(cur_status, allowed_statuses, len(bundle.items), bundle.input_root_exists, bool(blocking))
    if autofix and aligned_status != cur_status:
        result_obj["status"] = aligned_status
        actions.append(f"align_status:{cur_status or 'empty'}->{aligned_status}")

    # 7. Quote-safe lossless compaction <= 22,528 B (non-destructive)
    if autofix:
        final_bytes = _quote_safe_compact(result_obj, RESULT_BYTE_CEILING, actions)
        res_path.write_bytes(final_bytes)
        out_size = len(final_bytes)
    else:
        out_size = res_path.stat().st_size

    if out_size > RESULT_BYTE_CEILING:
        blocking.append(f"result.json 体积({out_size} B)超出 {RESULT_BYTE_CEILING} B 上限。")

    ok = len(blocking) == 0
    return AuditSummary(
        ok=ok,
        stop_recommended=ok,
        status=str(result_obj.get("status") or aligned_status),
        result_bytes=out_size,
        blocking_issues=blocking,
        warnings=warnings,
        autofix_actions=actions,
        quote_stats=quote_stats,
        honesty_hits=honesty_hits,
        fabricated_ids=fab_ids,
        missing_contract_keys=missing_keys,
        missing_path_files=missing_paths,
        preserved_empty_arrays=preserved_empty,
    )
