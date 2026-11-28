"""Parameterized, manifest-driven ATS refresh & ingestion CLI.

Replaces the legacy per-cycle `build_vNNN_*.py`, `integrate_vNNN_*.py`, and
`exec(compile(...))` wrapper scripts with a single reusable runner backed by
the canonical URL-deduplicated SQLite store (`data/canonical/expansion.sqlite`).
"""
from __future__ import annotations

import argparse
import html
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ai_jobs.canonical_store import (
    DEFAULT_DB_PATH,
    DEFAULT_JSON_EXPORT,
    DEFAULT_MD_EXPORT,
    TAXONOMY_BY_ID,
    canonicalize_url,
    classify_theme,
    export_canonical_artifacts,
    init_db,
    posting_id_for_url,
    upsert_postings,
)

USER_AGENT = "ai-jobs-research/0.2 (+reproducible public ATS cycle runner)"


def clean_html_text(value: str | None) -> str:
    text = html.unescape(html.unescape(value or ""))
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def provider_endpoint(provider: str, board: str) -> str:
    prov = provider.strip().lower()
    slug = board.strip()
    if prov == "greenhouse":
        return f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    if prov == "ashby":
        return f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
    if prov == "lever":
        return f"https://api.lever.co/v0/postings/{slug}?mode=json"
    raise ValueError(f"Unsupported public ATS provider: {provider}")


def parse_provider_payload(provider: str, company: str, payload: Any) -> list[dict[str, Any]]:
    prov = provider.strip().lower()
    records: list[dict[str, Any]] = []
    if prov == "greenhouse" and isinstance(payload, Mapping):
        for item in payload.get("jobs") or []:
            records.append(
                {
                    "company": company,
                    "title": str(item.get("title") or "").strip(),
                    "url": str(item.get("absolute_url") or "").strip(),
                    "description": clean_html_text(str(item.get("content") or "")),
                    "source_observed": f"greenhouse:{item.get('id', '')}",
                }
            )
    elif prov == "ashby" and isinstance(payload, Mapping):
        for item in payload.get("jobs") or []:
            records.append(
                {
                    "company": company,
                    "title": str(item.get("title") or "").strip(),
                    "url": str(item.get("jobUrl") or item.get("applyUrl") or "").strip(),
                    "description": clean_html_text(
                        str(item.get("descriptionPlain") or item.get("descriptionHtml") or "")
                    ),
                    "source_observed": f"ashby:{item.get('id', '')}",
                }
            )
    elif prov == "lever" and isinstance(payload, list):
        for item in payload:
            desc_parts = [str(item.get("descriptionPlain") or item.get("description") or "")]
            for lst in item.get("lists") or []:
                desc_parts.append(str(lst.get("text") or ""))
                desc_parts.append(str(lst.get("content") or ""))
            records.append(
                {
                    "company": company,
                    "title": str(item.get("text") or "").strip(),
                    "url": str(item.get("hostedUrl") or item.get("applyUrl") or "").strip(),
                    "description": clean_html_text(" ".join(desc_parts)),
                    "source_observed": f"lever:{item.get('id', '')}",
                }
            )
    return [r for r in records if r["title"] and r["url"]]


def _default_fetcher(url: str, timeout: float = 20.0) -> Any:
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def extract_matching_span(title: str, description: str, query_terms: list[str]) -> str | None:
    """Return a bounded exact-text span matching at least one query term."""
    clean_desc = clean_html_text(description)
    combined = f"{title} {clean_desc}".lower()
    if query_terms:
        matched_term = None
        for term in query_terms:
            t = term.strip().lower()
            if t and re.search(r"\b" + re.escape(t) + r"\b", combined):
                matched_term = t
                break
        if matched_term is None:
            return None
        # Find the sentence containing the matched term
        sentences = re.split(r"(?<=[.!?])\s+", clean_desc)
        for sent in sentences:
            if matched_term in sent.lower() and len(sent) >= 24:
                return f"Title: {title}; Excerpt: {sent[:280]}"
    excerpt = clean_desc[:240]
    return f"Title: {title}; Excerpt: {excerpt}" if excerpt else f"Title: {title}"


def load_capture_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        rows.append(
            {
                "company": str(item.get("company") or "Unknown").strip(),
                "title": str(item.get("title") or item.get("role") or "").strip(),
                "url": str(item.get("url") or item.get("source_url") or "").strip(),
                "description": clean_html_text(str(item.get("description") or item.get("evidence_span") or "")),
                "source_observed": str(item.get("source_observed") or "capture_jsonl"),
            }
        )
    return [r for r in rows if r["title"] and r["url"]]


def run_cycle(
    config: Mapping[str, Any],
    *,
    db_path: Path = DEFAULT_DB_PATH,
    cycle_id: str | None = None,
    dry_run: bool = False,
    from_capture: Path | None = None,
    fetcher: Callable[[str], Any] | None = None,
    export_json: Path | None = None,
    export_md: Path | None = None,
) -> dict[str, Any]:
    """Execute a bounded, deduplicated refresh cycle into the canonical SQLite store."""
    cid = cycle_id or str(config.get("scope_version") or f"cycle-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}")
    sources = list(config.get("sources") or [])
    query_terms = [str(t) for t in (config.get("query_terms") or [])]
    result_limit = int(config.get("result_limit") or 500)
    max_requests = int(config.get("max_requests") or len(sources) or 10)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    now_iso = datetime.now(timezone.utc).isoformat()

    if dry_run:
        return {
            "status": "dry_run",
            "cycle_id": cid,
            "source_count": len(sources),
            "planned_requests": min(len(sources), max_requests),
            "sources": [
                {
                    "company": s.get("company"),
                    "provider": s.get("provider"),
                    "endpoint": provider_endpoint(str(s.get("provider", "")), str(s.get("board", ""))),
                }
                for s in sources[:max_requests]
            ],
            "paid_requests": 0,
        }

    captured: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []

    if from_capture is not None:
        captured = load_capture_jsonl(from_capture)[:result_limit]
    else:
        fetch_fn = fetcher or _default_fetcher
        for src in sources[:max_requests]:
            company = str(src.get("company") or "Unknown")
            provider = str(src.get("provider") or "")
            board = str(src.get("board") or "")
            try:
                endpoint = provider_endpoint(provider, board)
                payload = fetch_fn(endpoint)
                parsed = parse_provider_payload(provider, company, payload)
                captured.extend(parsed)
            except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
                failures.append({"company": company, "provider": provider, "board": board, "error": str(exc)})
            if len(captured) >= result_limit:
                captured = captured[:result_limit]
                break

    postings_to_upsert: list[dict[str, Any]] = []
    for idx, rec in enumerate(captured, start=1):
        span = extract_matching_span(rec["title"], rec.get("description", ""), query_terms)
        if span is None:
            continue
        canon_url = canonicalize_url(rec["url"])
        pid = posting_id_for_url(canon_url, rec["company"], rec["title"])
        theme_id, secondary_ids = classify_theme("", "", rec["title"], span)
        postings_to_upsert.append(
            {
                "posting_id": pid,
                "canonical_url": canon_url,
                "source_url": rec["url"],
                "company": rec["company"],
                "title": rec["title"],
                "canonical_theme_id": theme_id,
                "canonical_theme": TAXONOMY_BY_ID[theme_id].label,
                "secondary_theme_ids": secondary_ids,
                "first_seen_date": today,
                "last_seen_date": today,
                "first_cycle": cid,
                "last_cycle": cid,
                "capture_count": 1,
                "cycles": [cid],
                "raw_themes": [TAXONOMY_BY_ID[theme_id].label],
                "raw_subthemes": [],
                "evidence_spans": [span],
                "source_quality": f"official public ATS ({rec.get('source_observed', 'ats')}); parameterized cycle runner",
                "confidence": "high",
                "limitation": "Unpaid public ATS capture; advertised role text only.",
                "_captures": [
                    {
                        "evidence_id": f"{cid}-{idx:04d}",
                        "cycle": cid,
                        "capture_date": today,
                        "raw_theme": TAXONOMY_BY_ID[theme_id].label,
                        "raw_subtheme": "",
                        "evidence_span": span,
                    }
                ],
            }
        )

    conn = init_db(db_path)
    try:
        new_count, recurring_count = upsert_postings(conn, postings_to_upsert)
        run_id = f"{cid}-{int(time.time())}"
        conn.execute(
            """
            INSERT INTO runs(
                run_id, cycle_id, executed_at, mode, source_count,
                captured_rows, new_postings, recurring_postings, failures, paid_requests, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                cid,
                now_iso,
                "from_capture" if from_capture else "live_ats",
                len(sources) if sources else len({r["company"] for r in captured}),
                len(captured),
                new_count,
                recurring_count,
                len(failures),
                0,
                str(config.get("scope_question") or ""),
            ),
        )
        conn.commit()
        if export_json and export_md:
            export_canonical_artifacts(conn, export_json, export_md)
    finally:
        conn.close()

    return {
        "status": "passed_with_source_failures" if failures else "passed",
        "cycle_id": cid,
        "captured_records": len(captured),
        "matched_records": len(postings_to_upsert),
        "new_postings": new_count,
        "recurring_postings": recurring_count,
        "failures": failures,
        "paid_requests": 0,
        "db_path": str(db_path),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a parameterized, deduplicated AI jobs ATS cycle.")
    parser.add_argument("--config", type=Path, required=True, help="Path to cycle JSON config.")
    parser.add_argument("--cycle-id", type=str, default=None, help="Override cycle identifier.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="Path to canonical SQLite database.")
    parser.add_argument("--from-capture", type=Path, default=None, help="Ingest an existing discovery-records.jsonl instead of live HTTP.")
    parser.add_argument("--dry-run", action="store_true", help="Plan requests without executing HTTP calls or mutating SQLite.")
    parser.add_argument("--export", action="store_true", help="Regenerate canonical JSON and Markdown exports after ingestion.")
    parser.add_argument("--json-export", type=Path, default=DEFAULT_JSON_EXPORT)
    parser.add_argument("--md-export", type=Path, default=DEFAULT_MD_EXPORT)
    args = parser.parse_args(argv)

    config = json.loads(args.config.read_text(encoding="utf-8"))
    result = run_cycle(
        config,
        db_path=args.db,
        cycle_id=args.cycle_id,
        dry_run=args.dry_run,
        from_capture=args.from_capture,
        export_json=args.json_export if args.export else None,
        export_md=args.md_export if args.export else None,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
