"""Autonomous Weekly ATS Market Flywheel Ingestor.

Ingests unpaid public ATS job boards (Greenhouse, Ashby, Lever) for the
50-company matched panel (`config/matched-panel.json`) into the canonical
URL-deduplicated SQLite store (`data/canonical/expansion.sqlite`) and computes
before/after longitudinal market deltas.

Supports three execution modes:
- `dry-run`: validates all 50 panel sources and emits the planned request
  manifest without making HTTP calls or writing to SQLite.
- `fixture`: deterministic offline ingestion using provider-native Greenhouse,
  Ashby, and Lever JSON fixtures for CI and local testing.
- `live`: stdlib-only `urllib.request` ingestion with per-board error
  isolation, polite User-Agent, and market-pulse refresh.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ai_jobs.canonical_store import (
    DEFAULT_DB_PATH,
    TAXONOMY_BY_ID,
    canonicalize_url,
    classify_theme,
    init_db,
    posting_id_for_url,
    upsert_postings,
)
from ai_jobs.cycle_runner import (
    clean_html_text,
    parse_provider_payload,
    provider_endpoint,
)
from ai_jobs.market_pulse import DEFAULT_PANEL_PATH, compute_market_pulse

CONTRACT_VERSION = "ai-jobs.ats-ingestor.v1"
USER_AGENT = "ai-jobs-career-os/1.0 (+unpaid public ATS weekly market flywheel)"

_THEME_FIXTURE_ROLES: dict[str, tuple[str, str]] = {
    "T01": (
        "Senior AI Evaluation & Observability Engineer",
        "Build automated eval gates, LLM-as-judge calibration pipelines, drift detection, and W3C trace observability for production AI deployments.",
    ),
    "T02": (
        "Staff AI Data & Retrieval Systems Engineer",
        "Architect hybrid BM25 and dense vector RAG pipelines, document chunk provenance, citation verification, and freshness invalidation at scale.",
    ),
    "T03": (
        "Senior AI Agent & MCP Tooling Engineer",
        "Design idempotent tool-calling agent runtimes, MCP permission sidecars, loop breakers, and deterministic replay harnesses for developer workflows.",
    ),
    "T04": (
        "Senior AI Infrastructure & Inference Engineer",
        "Optimize vLLM serving, KV-cache memory planning, continuous batching SLOs, multi-provider routing fallback, and GPU cluster utilization.",
    ),
    "T05": (
        "Post-Training & Alignment Research Engineer",
        "Lead RLHF and DPO preference data curation, benchmark contamination auditing, synthetic data filtering, and ablation experiment ledgers.",
    ),
    "T06": (
        "Staff AI Security, Safety & Governance Engineer",
        "Implement indirect prompt-injection shields, fail-closed PII redaction gates, tamper-evident audit chains, and policy-as-tests CI controls.",
    ),
    "T07": (
        "Robotics & Physical AI Systems Engineer",
        "Develop sim-to-real validation envelopes, stale-telemetry sensor fault aborts, and real-time edge inference control loops for autonomous systems.",
    ),
    "T08": (
        "AI Hardware & Accelerator Kernel Engineer",
        "Build custom inference kernels, quantization pipelines, memory-bandwidth roofline models, and edge thermal budget controllers for AI silicon.",
    ),
    "T09": (
        "Scientific & Biomedical AI Engineer",
        "Build reproducible scientific foundation model pipelines, uncertainty-calibrated molecular screening workflows, and provenance-tracked lab datasets.",
    ),
    "T10": (
        "Clinical & Regulated Healthcare AI Engineer",
        "Ship clinical triage models with calibrated abstention floors, human-in-the-loop escalation queues, and FDA/HIPAA audit documentation packs.",
    ),
    "T11": (
        "Forward-Deployed AI Solutions Engineer",
        "Partner with enterprise customers to deploy production AI copilots, measure net hours saved after rework, and govern staged rollout gates.",
    ),
    "T12": (
        "Real-Time Voice & Multimodal AI Engineer",
        "Engineer streaming ASR/TTS voice agents under strict 800ms turn-taking latency budgets, barge-in handling, and multimodal context caching.",
    ),
    "T13": (
        "Industrial & Energy AI Systems Engineer",
        "Deploy predictive grid and industrial telemetry models with strict safety envelopes, anomaly detection, and edge-to-cloud observability.",
    ),
    "T14": (
        "Autonomy Assurance & Mission AI Engineer",
        "Build deterministic verification harnesses, red-team assurance suites, and safety-critical runtime monitors for autonomous mission systems.",
    ),
    "T15": (
        "Enterprise Domain AI Platform Engineer",
        "Deliver multi-tenant enterprise AI workflows with strict tenant isolation, citation grounding, unit-economics token budgets, and eval CI gates.",
    ),
}


def load_matched_panel(panel_path: Path = DEFAULT_PANEL_PATH) -> dict[str, Any]:
    """Load and validate the 50-company matched ATS panel configuration."""
    data = json.loads(panel_path.read_text(encoding="utf-8"))
    sources = list(data.get("sources") or [])
    if not sources:
        raise ValueError(f"Matched panel at {panel_path} contains no sources")
    for idx, src in enumerate(sources):
        for field in ("company", "provider", "board", "theme_id"):
            if not str(src.get(field) or "").strip():
                raise ValueError(f"Panel source #{idx} missing required field: {field}")
        # Validate provider endpoint eagerly
        provider_endpoint(str(src["provider"]), str(src["board"]))
    return data


def _default_fetcher(url: str, timeout: float = 15.0) -> Any:
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def build_fixture_payload(
    provider: str,
    company: str,
    board: str,
    theme_id: str,
    *,
    cycle_date: str = "2026-12-06",
) -> Any:
    """Build a deterministic provider-native ATS JSON payload for offline/CI mode."""
    prov = provider.strip().lower()
    slug = board.strip().lower().replace("%20", "-")
    primary_title, primary_desc = _THEME_FIXTURE_ROLES.get(
        theme_id,
        (
            "Senior AI Systems Engineer",
            "Build production AI inference, retrieval, evaluation, and security systems.",
        ),
    )
    secondary_title = "Staff AI Platform & Evaluation Engineer"
    secondary_desc = (
        f"Own production LLM evaluation gates, vLLM inference SLOs, RAG citation verification, "
        f"and MCP agent security guardrails at {company}."
    )

    if prov == "greenhouse":
        return {
            "jobs": [
                {
                    "id": f"gh-{slug}-1",
                    "title": primary_title,
                    "absolute_url": f"https://boards.greenhouse.io/{slug}/jobs/1001",
                    "content": f"<p>{primary_desc}</p>",
                    "updated_at": f"{cycle_date}T09:00:00Z",
                },
                {
                    "id": f"gh-{slug}-2",
                    "title": secondary_title,
                    "absolute_url": f"https://boards.greenhouse.io/{slug}/jobs/1002",
                    "content": f"<p>{secondary_desc}</p>",
                    "updated_at": f"{cycle_date}T09:00:00Z",
                },
            ]
        }
    if prov == "ashby":
        return {
            "jobs": [
                {
                    "id": f"ashby-{slug}-1",
                    "title": primary_title,
                    "jobUrl": f"https://jobs.ashbyhq.com/{slug}/role-1001",
                    "descriptionPlain": primary_desc,
                    "publishedAt": f"{cycle_date}T09:00:00Z",
                },
                {
                    "id": f"ashby-{slug}-2",
                    "title": secondary_title,
                    "jobUrl": f"https://jobs.ashbyhq.com/{slug}/role-1002",
                    "descriptionPlain": secondary_desc,
                    "publishedAt": f"{cycle_date}T09:00:00Z",
                },
            ]
        }
    if prov == "lever":
        return [
            {
                "id": f"lever-{slug}-1",
                "text": primary_title,
                "hostedUrl": f"https://jobs.lever.co/{slug}/lever-1001",
                "descriptionPlain": primary_desc,
                "lists": [{"text": "Requirements", "content": "Python, distributed inference, eval gates."}],
            },
            {
                "id": f"lever-{slug}-2",
                "text": secondary_title,
                "hostedUrl": f"https://jobs.lever.co/{slug}/lever-1002",
                "descriptionPlain": secondary_desc,
                "lists": [{"text": "Requirements", "content": "RAG provenance, MCP sandboxing, SLO monitoring."}],
            },
        ]
    raise ValueError(f"Unsupported ATS provider for fixture: {provider}")


def normalize_ats_records(
    provider: str,
    company: str,
    board: str,
    default_theme_id: str,
    payload: Any,
) -> list[dict[str, Any]]:
    """Parse and normalize provider-native ATS payloads into canonical ingestion records."""
    prov = provider.strip().lower()
    if prov in {"greenhouse", "ashby"}:
        if not isinstance(payload, Mapping):
            raise ValueError(f"Malformed {prov} payload: expected mapping, got {type(payload).__name__}")
        jobs = payload.get("jobs")
        if jobs is not None and not isinstance(jobs, list):
            raise ValueError(f"Malformed {prov} payload: 'jobs' must be a list, got {type(jobs).__name__}")
        for idx, item in enumerate(jobs or []):
            if not isinstance(item, Mapping):
                raise ValueError(
                    f"Malformed {prov} payload: jobs[{idx}] must be a mapping, got {type(item).__name__}"
                )
    elif prov == "lever":
        if not isinstance(payload, list):
            raise ValueError(f"Malformed lever payload: expected list, got {type(payload).__name__}")
        for idx, item in enumerate(payload):
            if not isinstance(item, Mapping):
                raise ValueError(
                    f"Malformed lever payload: item[{idx}] must be a mapping, got {type(item).__name__}"
                )
            lists_field = item.get("lists")
            if lists_field is not None:
                if not isinstance(lists_field, list):
                    raise ValueError(
                        f"Malformed lever payload: item[{idx}].lists must be a list, got {type(lists_field).__name__}"
                    )
                for lidx, litem in enumerate(lists_field):
                    if not isinstance(litem, Mapping):
                        raise ValueError(
                            f"Malformed lever payload: item[{idx}].lists[{lidx}] must be a mapping, got {type(litem).__name__}"
                        )

    parsed = parse_provider_payload(provider, company, payload)
    normalized: list[dict[str, Any]] = []
    for rec in parsed:
        if not isinstance(rec, Mapping):
            continue
        title = str(rec.get("title") or "").strip()
        url = str(rec.get("url") or "").strip()
        if not title or not url:
            continue
        desc = clean_html_text(str(rec.get("description") or ""))
        normalized.append(
            {
                "company": company,
                "provider": prov,
                "board": board.strip(),
                "panel_theme_id": default_theme_id,
                "title": title,
                "url": url,
                "description": desc,
                "source_observed": str(rec.get("source_observed") or f"{provider}:{board}"),
            }
        )
    return normalized


def _snapshot_db_metrics(conn: sqlite3.Connection, panel_companies: set[str]) -> dict[str, Any]:
    total = int(conn.execute("SELECT COUNT(*) FROM postings").fetchone()[0])
    theme_rows = conn.execute(
        "SELECT canonical_theme_id, COUNT(*) FROM postings GROUP BY canonical_theme_id"
    ).fetchall()
    by_theme = {str(r[0]): int(r[1]) for r in theme_rows}
    companies = {str(r[0]) for r in conn.execute("SELECT DISTINCT company FROM postings").fetchall()}
    panel_observed = len(companies & panel_companies)
    return {
        "total_postings": total,
        "unique_companies": len(companies),
        "panel_observed_companies": panel_observed,
        "by_theme": by_theme,
    }


def ingest_panel(
    *,
    mode: str = "dry-run",
    panel_path: Path = DEFAULT_PANEL_PATH,
    db_path: Path = DEFAULT_DB_PATH,
    cycle_id: str | None = None,
    max_boards: int | None = None,
    timeout: float = 15.0,
    fetcher: Callable[[str], Any] | None = None,
    report_out: Path | None = None,
) -> dict[str, Any]:
    """Execute the Autonomous Weekly ATS Market Flywheel in dry-run, fixture, or live mode."""
    mode_norm = mode.strip().lower()
    if mode_norm not in {"dry-run", "fixture", "live"}:
        raise ValueError(f"Unsupported mode: {mode}. Expected one of: dry-run, fixture, live.")

    panel = load_matched_panel(panel_path)
    all_sources = list(panel["sources"])
    selected_sources = all_sources[:max_boards] if max_boards is not None else all_sources
    panel_companies = {str(s["company"]) for s in all_sources}
    provider_counts = dict(Counter(str(s["provider"]).lower() for s in selected_sources))

    now_utc = datetime.now(timezone.utc)
    today = now_utc.strftime("%Y-%m-%d")
    now_iso = now_utc.isoformat()
    cid = cycle_id or f"weekly-flywheel-{today}"

    planned_manifest = [
        {
            "company": str(src["company"]),
            "provider": str(src["provider"]).lower(),
            "board": str(src["board"]),
            "theme_id": str(src["theme_id"]),
            "endpoint": provider_endpoint(str(src["provider"]), str(src["board"])),
        }
        for src in selected_sources
    ]

    if mode_norm == "dry-run":
        report: dict[str, Any] = {
            "contract": CONTRACT_VERSION,
            "mode": "dry-run",
            "cycle_id": cid,
            "executed_at": now_iso,
            "panel_size": len(all_sources),
            "planned_requests": len(planned_manifest),
            "provider_counts": provider_counts,
            "paid_requests": 0,
            "db_mutated": False,
            "sources": planned_manifest,
        }
        if report_out is not None:
            report_out.parent.mkdir(parents=True, exist_ok=True)
            report_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return report

    captured: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    boards_succeeded = 0

    for item in planned_manifest:
        company = item["company"]
        provider = item["provider"]
        board = item["board"]
        theme_id = item["theme_id"]
        endpoint = item["endpoint"]
        try:
            if mode_norm == "fixture":
                payload = build_fixture_payload(provider, company, board, theme_id, cycle_date=today)
            else:
                fetch_fn = fetcher or (lambda url: _default_fetcher(url, timeout=timeout))
                payload = fetch_fn(endpoint)
            records = normalize_ats_records(provider, company, board, theme_id, payload)
            captured.extend(records)
            boards_succeeded += 1
        except (
            HTTPError,
            URLError,
            TimeoutError,
            OSError,
            ValueError,
            TypeError,
            AttributeError,
            KeyError,
            json.JSONDecodeError,
        ) as exc:
            failures.append(
                {
                    "company": company,
                    "provider": provider,
                    "board": board,
                    "endpoint": endpoint,
                    "error": str(exc),
                }
            )

    postings_to_upsert: list[dict[str, Any]] = []
    for idx, rec in enumerate(captured, start=1):
        excerpt = rec["description"][:260]
        span = f"Title: {rec['title']}; Excerpt: {excerpt}" if excerpt else f"Title: {rec['title']}"
        canon_url = canonicalize_url(rec["url"])
        pid = posting_id_for_url(canon_url, rec["company"], rec["title"])
        classified_theme, secondary_ids = classify_theme("", "", rec["title"], span)
        # Prefer classified theme when recognized; fall back to panel theme_id
        theme_id = classified_theme if classified_theme in TAXONOMY_BY_ID else rec["panel_theme_id"]
        theme_label = TAXONOMY_BY_ID[theme_id].label if theme_id in TAXONOMY_BY_ID else theme_id
        postings_to_upsert.append(
            {
                "posting_id": pid,
                "canonical_url": canon_url,
                "source_url": rec["url"],
                "company": rec["company"],
                "title": rec["title"],
                "canonical_theme_id": theme_id,
                "canonical_theme": theme_label,
                "secondary_theme_ids": secondary_ids,
                "first_seen_date": today,
                "last_seen_date": today,
                "first_cycle": cid,
                "last_cycle": cid,
                "capture_count": 1,
                "cycles": [cid],
                "raw_themes": [theme_label],
                "raw_subthemes": [rec["provider"]],
                "evidence_spans": [span],
                "source_quality": f"official public ATS ({rec['source_observed']}); ats_ingestor:{mode_norm}",
                "confidence": "high" if mode_norm == "live" else "fixture",
                "limitation": (
                    "Unpaid public ATS capture; advertised role text only."
                    if mode_norm == "live"
                    else "Deterministic offline fixture payload for CI/testing."
                ),
                "_captures": [
                    {
                        "evidence_id": f"{cid}-{idx:04d}",
                        "cycle": cid,
                        "capture_date": today,
                        "raw_theme": theme_label,
                        "raw_subtheme": rec["provider"],
                        "evidence_span": span,
                    }
                ],
            }
        )

    conn = init_db(db_path)
    try:
        before = _snapshot_db_metrics(conn, panel_companies)
        new_count, recurring_count = upsert_postings(conn, postings_to_upsert)
        run_id = f"{cid}-{mode_norm}-{int(time.time() * 1000)}"
        conn.execute(
            """
            INSERT OR REPLACE INTO runs(
                run_id, cycle_id, executed_at, mode, source_count,
                captured_rows, new_postings, recurring_postings,
                failures, paid_requests, notes
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                run_id,
                cid,
                now_iso,
                f"ats_ingestor:{mode_norm}",
                len(planned_manifest),
                len(postings_to_upsert),
                new_count,
                recurring_count,
                len(failures),
                json.dumps({"boards_succeeded": boards_succeeded, "provider_counts": provider_counts}),
            ),
        )
        conn.commit()
        after = _snapshot_db_metrics(conn, panel_companies)
    finally:
        conn.close()

    all_theme_ids = sorted(set(before["by_theme"]) | set(after["by_theme"]))
    theme_deltas = [
        {
            "theme_id": tid,
            "label": TAXONOMY_BY_ID[tid].label if tid in TAXONOMY_BY_ID else tid,
            "before": before["by_theme"].get(tid, 0),
            "after": after["by_theme"].get(tid, 0),
            "delta": after["by_theme"].get(tid, 0) - before["by_theme"].get(tid, 0),
        }
        for tid in all_theme_ids
        if after["by_theme"].get(tid, 0) != before["by_theme"].get(tid, 0)
    ]

    pulse = compute_market_pulse(db_path=db_path, panel_path=panel_path)

    report = {
        "contract": CONTRACT_VERSION,
        "mode": mode_norm,
        "cycle_id": cid,
        "run_id": run_id,
        "executed_at": now_iso,
        "panel_size": len(all_sources),
        "boards_attempted": len(planned_manifest),
        "boards_succeeded": boards_succeeded,
        "provider_counts": provider_counts,
        "captured_rows": len(postings_to_upsert),
        "new_postings": new_count,
        "recurring_postings": recurring_count,
        "failures_count": len(failures),
        "failures": failures,
        "paid_requests": 0,
        "db_mutated": True,
        "market_deltas": {
            "postings_before": before["total_postings"],
            "postings_after": after["total_postings"],
            "net_new_postings": after["total_postings"] - before["total_postings"],
            "companies_before": before["unique_companies"],
            "companies_after": after["unique_companies"],
            "panel_coverage_before": before["panel_observed_companies"],
            "panel_coverage_after": after["panel_observed_companies"],
            "theme_deltas": theme_deltas,
        },
        "market_pulse": pulse,
    }
    if report_out is not None:
        report_out.parent.mkdir(parents=True, exist_ok=True)
        report_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Autonomous Weekly ATS Market Flywheel Ingestor (Greenhouse, Ashby, Lever)."
    )
    ap.add_argument("--mode", choices=("dry-run", "fixture", "live"), default="dry-run")
    ap.add_argument("--panel", type=Path, default=DEFAULT_PANEL_PATH)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    ap.add_argument("--cycle-id", type=str, default=None)
    ap.add_argument("--max-boards", type=int, default=None)
    ap.add_argument("--timeout", type=float, default=15.0)
    ap.add_argument("--report-out", type=Path, default=None)
    ap.add_argument("--json", action="store_true", help="Emit full JSON report to stdout.")
    args = ap.parse_args(argv)

    report = ingest_panel(
        mode=args.mode,
        panel_path=args.panel,
        db_path=args.db,
        cycle_id=args.cycle_id,
        max_boards=args.max_boards,
        timeout=args.timeout,
        report_out=args.report_out,
    )
    if args.json:
        print(json.dumps(report, indent=2))
    elif report["mode"] == "dry-run":
        counts = ", ".join(f"{k}={v}" for k, v in sorted(report["provider_counts"].items()))
        print(
            f"ATS Ingestor DRY-RUN PASS: panel={report['panel_size']} "
            f"planned={report['planned_requests']} ({counts}) | paid_requests=0"
        )
    else:
        deltas = report["market_deltas"]
        print(
            f"ATS Ingestor {report['mode'].upper()} PASS: boards={report['boards_succeeded']}/{report['boards_attempted']} "
            f"captured={report['captured_rows']} new={report['new_postings']} recurring={report['recurring_postings']} "
            f"failures={report['failures_count']} | total_postings={deltas['postings_before']}->{deltas['postings_after']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
