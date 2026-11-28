"""Longitudinal Market-Delta & AI Hiring Pulse Engine.

Computes dated cohort arrivals, role persistence, theme velocity, and
matched-panel coverage from `data/canonical/expansion.sqlite` while enforcing
strict temporal-validity guardrails (refusing unsupported rising/declining
claims when snapshots are same-day or panel-mismatched).
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_jobs.canonical_store import DEFAULT_DB_PATH, TAXONOMY_BY_ID

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PANEL_PATH = REPO_ROOT / "config/matched-panel.json"
DEFAULT_PULSE_JSON = REPO_ROOT / "reports/market-pulse.json"
DEFAULT_PULSE_MD = REPO_ROOT / "reports/market-pulse.md"


def evaluate_temporal_validity(
    earliest_date: str,
    latest_date: str,
    *,
    matched_panel_overlap: int,
    min_panel_overlap: int = 10,
) -> dict[str, Any]:
    """Enforce temporal comparison rules before permitting directional trend claims."""
    reasons: list[str] = []
    if not earliest_date or not latest_date:
        reasons.append("missing_snapshot_dates")
    elif earliest_date >= latest_date:
        reasons.append("same_day_or_non_increasing_dates")
    if matched_panel_overlap < min_panel_overlap:
        reasons.append(f"insufficient_matched_panel_overlap:{matched_panel_overlap}<{min_panel_overlap}")
    return {
        "directional_trend_permitted": len(reasons) == 0,
        "earliest_date": earliest_date,
        "latest_date": latest_date,
        "matched_panel_overlap": matched_panel_overlap,
        "refusal_reasons": reasons,
    }


def compute_market_pulse(
    db_path: Path = DEFAULT_DB_PATH,
    panel_path: Path = DEFAULT_PANEL_PATH,
) -> dict[str, Any]:
    panel = json.loads(panel_path.read_text(encoding="utf-8")) if panel_path.exists() else {"sources": []}
    panel_companies = {s["company"] for s in panel.get("sources", [])}

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        postings = conn.execute(
            """
            SELECT posting_id, company, title, canonical_theme_id,
                   first_seen_date, last_seen_date, capture_count
            FROM postings
            """
        ).fetchall()
    finally:
        conn.close()

    by_first_date: Counter[str] = Counter()
    by_last_date: Counter[str] = Counter()
    theme_total: Counter[str] = Counter()
    theme_persisting: Counter[str] = Counter()
    theme_recent_new: Counter[str] = Counter()
    panel_seen_companies: set[str] = set()
    panel_postings = 0
    panel_persisting = 0

    all_dates = sorted({r["first_seen_date"] for r in postings if r["first_seen_date"]})
    earliest_date = all_dates[0] if all_dates else ""
    latest_date = all_dates[-1] if all_dates else ""
    recent_cutoff = all_dates[-2] if len(all_dates) >= 2 else latest_date

    for r in postings:
        fdate = r["first_seen_date"] or ""
        ldate = r["last_seen_date"] or ""
        tid = r["canonical_theme_id"]
        persisting = int(r["capture_count"]) > 1
        if fdate:
            by_first_date[fdate] += 1
        if ldate:
            by_last_date[ldate] += 1
        theme_total[tid] += 1
        if persisting:
            theme_persisting[tid] += 1
        if fdate >= recent_cutoff:
            theme_recent_new[tid] += 1
        if r["company"] in panel_companies:
            panel_seen_companies.add(r["company"])
            panel_postings += 1
            if persisting:
                panel_persisting += 1

    temporal_gate = evaluate_temporal_validity(
        earliest_date,
        latest_date,
        matched_panel_overlap=len(panel_seen_companies),
    )

    daily_arrivals = [
        {"date": d, "new_unique_postings": by_first_date[d], "active_last_seen": by_last_date[d]}
        for d in all_dates
    ]

    theme_velocity = []
    for tid, total in theme_total.most_common():
        pers = theme_persisting[tid]
        rec_new = theme_recent_new[tid]
        theme_velocity.append(
            {
                "theme_id": tid,
                "label": TAXONOMY_BY_ID[tid].label if tid in TAXONOMY_BY_ID else tid,
                "unique_postings": total,
                "persisting_postings": pers,
                "persistence_rate_pct": round(pers / total * 100.0, 1) if total else 0.0,
                "recent_window_new": rec_new,
                "recent_share_pct": round(rec_new / total * 100.0, 1) if total else 0.0,
            }
        )

    pulse = {
        "contract": "ai-jobs.market-pulse.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "temporal_gate": temporal_gate,
        "matched_panel": {
            "configured_companies": len(panel_companies),
            "observed_companies": len(panel_seen_companies),
            "panel_unique_postings": panel_postings,
            "panel_persisting_postings": panel_persisting,
            "panel_persistence_rate_pct": round(panel_persisting / panel_postings * 100.0, 1) if panel_postings else 0.0,
        },
        "recent_window_start": recent_cutoff,
        "daily_arrivals": daily_arrivals,
        "theme_velocity": theme_velocity,
        "charts": {
            "daily_arrivals": {
                "type": "bars",
                "title": "New Unique Postings Discovered by Date",
                "axisLabel": "Unique new postings",
                "unit": "",
                "items": [
                    {"label": row["date"], "value": row["new_unique_postings"], "em": row["date"] >= recent_cutoff}
                    for row in daily_arrivals
                ],
            },
            "theme_persistence": {
                "type": "bars",
                "title": "Multi-Cycle Role Persistence Rate by Theme (%)",
                "axisLabel": "Roles persisting across 2+ cycles (%)",
                "unit": "%",
                "items": [
                    {"label": f"{t['theme_id']} {t['label']}", "value": t["persistence_rate_pct"], "em": i < 3}
                    for i, t in enumerate(sorted(theme_velocity, key=lambda x: -x["persistence_rate_pct"])[:10])
                ],
            },
        },
    }
    return pulse


def write_market_pulse(
    db_path: Path = DEFAULT_DB_PATH,
    panel_path: Path = DEFAULT_PANEL_PATH,
    json_out: Path = DEFAULT_PULSE_JSON,
    md_out: Path = DEFAULT_PULSE_MD,
) -> dict[str, Any]:
    pulse = compute_market_pulse(db_path=db_path, panel_path=panel_path)
    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(pulse, indent=2) + "\n", encoding="utf-8")

    tg = pulse["temporal_gate"]
    mp = pulse["matched_panel"]
    lines = [
        "# AI Hiring Pulse — Longitudinal Market-Delta Report",
        "",
        f"- **Observation window:** `{tg['earliest_date']}` → `{tg['latest_date']}`",
        f"- **Matched 50-company panel coverage:** {mp['observed_companies']}/{mp['configured_companies']} companies ({mp['panel_unique_postings']:,} unique postings, {mp['panel_persistence_rate_pct']}% multi-cycle persistence)",
        f"- **Temporal validity gate:** `{'PERMITTED (bounded window)' if tg['directional_trend_permitted'] else 'REFUSED'}`",
        "",
        "## Daily New Unique Posting Arrivals",
        "",
        "| Date | New Unique Postings | Active Last-Seen |",
        "|---|---:|---:|",
    ]
    for row in pulse["daily_arrivals"]:
        lines.append(f"| `{row['date']}` | {row['new_unique_postings']} | {row['active_last_seen']} |")
    lines.extend(
        [
            "",
            "## Theme Persistence & Recent-Window Share",
            "",
            "| Theme | Unique Postings | Persisting (2+ cycles) | Persistence % | Recent-Window New |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for t in pulse["theme_velocity"]:
        lines.append(
            f"| `{t['theme_id']}` {t['label']} | {t['unique_postings']} | {t['persisting_postings']} | {t['persistence_rate_pct']}% | {t['recent_window_new']} |"
        )
    lines.extend(
        [
            "",
            "## Interpretation Limits",
            "",
            "- Multi-cycle persistence reflects postings remaining live on public ATS boards across capture dates, not confirmed unfilled duration or hiring difficulty.",
            "- Discovery spikes on a date can reflect newly added ATS boards rather than sudden market-wide hiring surges; always inspect matched-panel counts separately.",
        ]
    )
    md_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return pulse


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Compute longitudinal AI Hiring Pulse from canonical SQLite store.")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    ap.add_argument("--panel", type=Path, default=DEFAULT_PANEL_PATH)
    ap.add_argument("--json-out", type=Path, default=DEFAULT_PULSE_JSON)
    ap.add_argument("--md-out", type=Path, default=DEFAULT_PULSE_MD)
    args = ap.parse_args(argv)
    pulse = write_market_pulse(args.db, args.panel, args.json_out, args.md_out)
    print(f"Market Pulse PASS: window={pulse['temporal_gate']['earliest_date']}..{pulse['temporal_gate']['latest_date']} | panel={pulse['matched_panel']['observed_companies']}/{pulse['matched_panel']['configured_companies']} companies")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
