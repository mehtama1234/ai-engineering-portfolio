#!/usr/bin/env python3
"""Audit the 13-repo AI Engineering Portfolio live GitHub Pages ecosystem.

Default mode (--local-only) runs fast offline CI checks:
  1. Verifies the canonical live URL registry across all 13 repositories (49 URLs).
  2. Verifies local file existence for every ai-engineering-portfolio docs/ URL.
  3. Audits all local docs/**/*.html files for zero external CDNs, zero banned
     cliches, and strict LF line endings.
  4. Verifies data/canonical/expansion.sqlite SHA-256 equals the canonical digest:
     8a7f48965217673224aeae78ccdd8fce76746f4a915d877748116c3655bc095b.

Live mode (--live) additionally performs HTTP 200 health checks against all 49
live GitHub Pages URLs across the 13-repo ecosystem (with GET fallback on HEAD
errors and a single retry for transient network faults).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
EXPANSION_SQLITE_PATH = REPO_ROOT / "data" / "canonical" / "expansion.sqlite"
EXPECTED_EXPANSION_SQLITE_SHA256 = (
    "8a7f48965217673224aeae78ccdd8fce76746f4a915d877748116c3655bc095b"
)

BANNED_CLICHES: tuple[str, ...] = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)

EXTERNAL_CDN_PATTERNS: tuple[str, ...] = (
    r"<script\b[^>]*\bsrc\s*=\s*[\"']?https?://",
    r"<link\b[^>]*\bhref\s*=\s*[\"']?https?://",
    r"<img\b[^>]*\bsrc\s*=\s*[\"']?https?://",
    r"https?://cdn\.",
    r"https?://unpkg\.com",
    r"https?://cdn\.jsdelivr\.net",
    r"https?://cdnjs\.cloudflare\.com",
    r"https?://fonts\.googleapis\.com",
    r"https?://fonts\.gstatic\.com",
)

ECOSYSTEM_URLS: tuple[dict[str, str], ...] = (
    # Repo 01: ai-engineering-portfolio (17 live URLs)
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "Editorial Signal Desk Site (site/)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/",
        "local_path": "site/index.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "Unified Portfolio Hub (docs/index.html)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/index.html",
        "local_path": "docs/index.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "16-Slide Flagship Master Keynote (HTML)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/00_state_of_production_ai_2026_keynote.html",
        "local_path": "docs/keynotes/00_state_of_production_ai_2026_keynote.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "16-Slide Flagship Master Keynote (Print PDF)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/00_state_of_production_ai_2026_keynote.pdf",
        "local_path": "docs/keynotes/00_state_of_production_ai_2026_keynote.pdf",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "136-Slide Keynote Library",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/index.html",
        "local_path": "docs/keynotes/index.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "90-Topic Interactive Taxonomy",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/taxonomy.html",
        "local_path": "docs/keynotes/taxonomy.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "Launch & Distribution Studio",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/distribution.html",
        "local_path": "docs/keynotes/distribution.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "9-Repo Engineering Proofs Showcase",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/proofs.html",
        "local_path": "docs/proofs.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "Live Ecosystem Map & Receipt",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/ecosystem-status.html",
        "local_path": "docs/ecosystem-status.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "1-Page Executive Sheet",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/executive-sheet.html",
        "local_path": "docs/executive-sheet.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "1-Page Executive Portfolio Sheet (Print PDF)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/EXECUTIVE_PORTFOLIO_SHEET_2027.pdf",
        "local_path": "docs/EXECUTIVE_PORTFOLIO_SHEET_2027.pdf",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "Unified Ecosystem Search",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/search.html",
        "local_path": "docs/search.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "Unified Print & PDF Download Library (54 PDFs)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/downloads.html",
        "local_path": "docs/downloads.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "17-Track Career Command Center",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/index.html",
        "local_path": "docs/career-kit/index.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "17-Track Ready-to-Apply Command Center",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/apply.html",
        "local_path": "docs/career-kit/apply.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "1-Page Track-Tailored Resume Builder",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/resume-builder.html",
        "local_path": "docs/career-kit/resume-builder.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "Application & Outreach Pipeline Tracker",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/tracker.html",
        "local_path": "docs/career-kit/tracker.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "90-Second Executive Pitch & Architecture Teleprompter",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/pitch-coach.html",
        "local_path": "docs/career-kit/pitch-coach.html",
    },
    {
        "repo": "ai-engineering-portfolio",
        "group": "portfolio",
        "label": "30/60/90-Day Execution Plan & System Design Memo Studio",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/case-study-studio.html",
        "local_path": "docs/career-kit/case-study-studio.html",
    },
    # Repo 02: fortune-1000-ai-jobs (7 live URLs)
    {
        "repo": "fortune-1000-ai-jobs",
        "group": "f1000",
        "label": "Fortune 1000 AI Jobs Dashboard",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/",
    },
    {
        "repo": "fortune-1000-ai-jobs",
        "group": "f1000",
        "label": "F1000 20 Flagship Target Briefs",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/target-briefs.html",
    },
    {
        "repo": "fortune-1000-ai-jobs",
        "group": "f1000",
        "label": "F1000 21-Sector Matrix",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/sectors.html",
    },
    {
        "repo": "fortune-1000-ai-jobs",
        "group": "f1000",
        "label": "F1000 1,000-Company Lookup",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/company-lookup.html",
    },
    {
        "repo": "fortune-1000-ai-jobs",
        "group": "f1000",
        "label": "F1000 Hiring Trends",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/trends.html",
    },
    {
        "repo": "fortune-1000-ai-jobs",
        "group": "f1000",
        "label": "F1000 Open Data & Feeds",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/open-data.html",
    },
    {
        "repo": "fortune-1000-ai-jobs",
        "group": "f1000",
        "label": "F1000 Live Role Explorer",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/roles.html",
    },
    {
        "repo": "fortune-1000-ai-jobs",
        "group": "f1000",
        "label": "F1000 Executive Briefing (Print PDF)",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/F1000_EXECUTIVE_BRIEFING_2027.pdf",
    },
    # Repo 03: all-market-ai-jobs (12 live URLs)
    {
        "repo": "all-market-ai-jobs",
        "group": "allmarket",
        "label": "All-Market AI Jobs Atlas",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/",
    },
    {
        "repo": "all-market-ai-jobs",
        "group": "allmarket",
        "label": "12-Track Live JD-Backed Interview Packs",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/interviews.html",
    },
    {
        "repo": "all-market-ai-jobs",
        "group": "allmarket",
        "label": "All-Market Compensation Benchmark",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/comp-benchmark.html",
    },
    {
        "repo": "all-market-ai-jobs",
        "group": "allmarket",
        "label": "All-Market Skills Matrix",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/skills.html",
    },
    {
        "repo": "all-market-ai-jobs",
        "group": "allmarket",
        "label": "All-Market Role Matcher",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/matcher.html",
    },
    {
        "repo": "all-market-ai-jobs",
        "group": "allmarket",
        "label": "All-Market Hiring Trends",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/trends.html",
    },
    {
        "repo": "all-market-ai-jobs",
        "group": "allmarket",
        "label": "All-Market Open Data & Feeds",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/open-data.html",
    },
    {
        "repo": "all-market-ai-jobs",
        "group": "allmarket",
        "label": "Cross-Census AI Market Comparison",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/cross-census.html",
    },
    {
        "repo": "all-market-ai-jobs",
        "group": "allmarket",
        "label": "AI Offer & Compensation Negotiation Workbench",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/negotiation.html",
    },
    {
        "repo": "all-market-ai-jobs",
        "group": "allmarket",
        "label": "All-Market Employers Directory",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/employers.html",
    },
    {
        "repo": "all-market-ai-jobs",
        "group": "allmarket",
        "label": "All-Market Pulse Digest (Print PDF)",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/ALL_MARKET_PULSE_DIGEST_2027.pdf",
    },
    {
        "repo": "all-market-ai-jobs",
        "group": "allmarket",
        "label": "Cross-Census AI Market Report (Print PDF)",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/CROSS_CENSUS_REPORT_2027.pdf",
    },
    # Repo 04: ai-market-intelligence-atlas (1 live URL)
    {
        "repo": "ai-market-intelligence-atlas",
        "group": "startup",
        "label": "Startup ATS Universe & Market Intelligence Atlas",
        "url": "https://mehtama1234.github.io/ai-market-intelligence-atlas/",
    },
    # Repos 05-13: All 9 Standalone Proof-Repo Interactive Demos (9 live URLs)
    {
        "repo": "ai-platform-mesh",
        "group": "proof_demo",
        "label": "Proof 01: AI Platform Mesh Live Demo",
        "url": "https://mehtama1234.github.io/ai-platform-mesh/",
    },
    {
        "repo": "trustplane-firewall",
        "group": "proof_demo",
        "label": "Proof 02: TrustPlane Firewall Live Demo",
        "url": "https://mehtama1234.github.io/trustplane-firewall/",
    },
    {
        "repo": "inferlens-bench",
        "group": "proof_demo",
        "label": "Proof 03: InferLens Bench Live Demo",
        "url": "https://mehtama1234.github.io/inferlens-bench/",
    },
    {
        "repo": "vericite-rag",
        "group": "proof_demo",
        "label": "Proof 04: VeriCite RAG Live Demo",
        "url": "https://mehtama1234.github.io/vericite-rag/",
    },
    {
        "repo": "clinical-audit-workbench",
        "group": "proof_demo",
        "label": "Proof 05: Clinical Audit Workbench Live Demo",
        "url": "https://mehtama1234.github.io/clinical-audit-workbench/",
    },
    {
        "repo": "dataforge-align",
        "group": "proof_demo",
        "label": "Proof 06: DataForge Align Live Demo",
        "url": "https://mehtama1234.github.io/dataforge-align/",
    },
    {
        "repo": "triton-kernel-lab",
        "group": "proof_demo",
        "label": "Proof 07: Triton Kernel Lab Live Demo",
        "url": "https://mehtama1234.github.io/triton-kernel-lab/",
    },
    {
        "repo": "silicon-roofline-rtl",
        "group": "proof_demo",
        "label": "Proof 08: Silicon Roofline RTL Live Demo",
        "url": "https://mehtama1234.github.io/silicon-roofline-rtl/",
    },
    {
        "repo": "physai-safety-sim",
        "group": "proof_demo",
        "label": "Proof 09: PhysAI Safety Sim Live Demo",
        "url": "https://mehtama1234.github.io/physai-safety-sim/",
    },
)


def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def audit_expansion_sqlite(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    db_path = repo_root / "data" / "canonical" / "expansion.sqlite"
    if not db_path.is_file():
        return {
            "path": "data/canonical/expansion.sqlite",
            "exists": False,
            "expected_sha256": EXPECTED_EXPANSION_SQLITE_SHA256,
            "actual_sha256": "",
            "verified": False,
        }
    actual = compute_sha256(db_path)
    return {
        "path": "data/canonical/expansion.sqlite",
        "exists": True,
        "expected_sha256": EXPECTED_EXPANSION_SQLITE_SHA256,
        "actual_sha256": actual,
        "verified": actual == EXPECTED_EXPANSION_SQLITE_SHA256,
    }


def audit_local_docs(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    docs_dir = repo_root / "docs"
    html_files = sorted(docs_dir.rglob("*.html"))
    failures: list[str] = []

    for path in html_files:
        rel = path.relative_to(repo_root).as_posix()
        raw = path.read_bytes()
        if len(raw) == 0:
            failures.append(f"{rel}: empty file")
            continue
        if b"\r\n" in raw:
            failures.append(f"{rel}: CRLF line endings detected")
        text = raw.decode("utf-8", errors="replace")
        lower = text.lower()
        for pat in EXTERNAL_CDN_PATTERNS:
            if re.search(pat, text, flags=re.IGNORECASE):
                failures.append(f"{rel}: external CDN/asset pattern matched ({pat})")
        for cliche in BANNED_CLICHES:
            if cliche in lower:
                failures.append(f"{rel}: banned cliche detected ({cliche})")

    missing_local_targets: list[str] = []
    for entry in ECOSYSTEM_URLS:
        local_rel = entry.get("local_path")
        if local_rel and not (repo_root / local_rel).is_file():
            missing_local_targets.append(local_rel)

    return {
        "html_files_checked": len(html_files),
        "failures": failures,
        "missing_local_targets": missing_local_targets,
        "passed": len(failures) == 0 and len(missing_local_targets) == 0,
    }


def audit_registry() -> dict[str, Any]:
    urls = [item["url"] for item in ECOSYSTEM_URLS]
    repos = sorted({item["repo"] for item in ECOSYSTEM_URLS})
    duplicates = sorted({u for u in urls if urls.count(u) > 1})
    bad_prefix = [
        u for u in urls if not u.startswith("https://mehtama1234.github.io/")
    ]
    return {
        "total_urls": len(urls),
        "unique_repos": len(repos),
        "repos": repos,
        "duplicates": duplicates,
        "bad_prefix": bad_prefix,
        "passed": len(duplicates) == 0 and len(bad_prefix) == 0 and len(repos) == 13,
    }


def _probe_single_url(
    entry: dict[str, str], timeout: float
) -> dict[str, Any]:
    url = entry["url"]
    headers = {"User-Agent": "AIEngineeringPortfolio-EcosystemAudit/1.0"}
    last_status: int | None = None
    last_error = ""
    start = time.monotonic()

    for attempt in range(2):
        for method in ("HEAD", "GET"):
            req = urllib.request.Request(url, method=method, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    status = int(resp.status)
                    elapsed_ms = round((time.monotonic() - start) * 1000.0, 1)
                    if status == 200:
                        return {
                            "repo": entry["repo"],
                            "group": entry["group"],
                            "label": entry["label"],
                            "url": url,
                            "status": status,
                            "ok": True,
                            "method": method,
                            "elapsed_ms": elapsed_ms,
                            "error": "",
                        }
                    last_status = status
                    if method == "HEAD":
                        continue
            except urllib.error.HTTPError as exc:
                last_status = int(exc.code)
                last_error = f"HTTP {exc.code}: {exc.reason}"
                if method == "HEAD" and exc.code in (403, 405, 501):
                    continue
                if exc.code < 500:
                    break
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
        if attempt == 0:
            time.sleep(0.5)

    elapsed_ms = round((time.monotonic() - start) * 1000.0, 1)
    return {
        "repo": entry["repo"],
        "group": entry["group"],
        "label": entry["label"],
        "url": url,
        "status": last_status,
        "ok": False,
        "method": "GET",
        "elapsed_ms": elapsed_ms,
        "error": last_error or f"Unexpected HTTP status {last_status}",
    }


def audit_live_urls(timeout: float = 15.0, max_workers: int = 8) -> dict[str, Any]:
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        results = list(
            pool.map(lambda item: _probe_single_url(item, timeout), ECOSYSTEM_URLS)
        )
    ok_count = sum(1 for r in results if r["ok"])
    failed = [r for r in results if not r["ok"]]
    return {
        "total_urls": len(results),
        "ok_count": ok_count,
        "failed_count": len(failed),
        "passed": len(failed) == 0,
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit the 13-repo AI Engineering Portfolio live GitHub Pages "
            "ecosystem, local docs/ invariants, and canonical SQLite SHA-256."
        )
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--live",
        action="store_true",
        help="Perform live HTTP 200 checks across all 49 GitHub Pages URLs.",
    )
    mode_group.add_argument(
        "--local-only",
        action="store_true",
        help="Run offline local invariants and SQLite SHA-256 checks only (default).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=15.0,
        help="Per-request HTTP timeout in seconds when --live is enabled (default: 15).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Optional file path to write the JSON audit report (LF-only).",
    )
    args = parser.parse_args(argv)

    registry = audit_registry()
    sqlite_check = audit_expansion_sqlite()
    local_docs = audit_local_docs()
    live_check: dict[str, Any] | None = None

    if args.live:
        live_check = audit_live_urls(timeout=args.timeout)

    overall_ok = (
        registry["passed"]
        and sqlite_check["verified"]
        and local_docs["passed"]
        and (live_check["passed"] if live_check is not None else True)
    )

    report: dict[str, Any] = {
        "schema": "ai_engineering_portfolio.live_ecosystem_audit.v1",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "live" if args.live else "local-only",
        "overall_ok": overall_ok,
        "registry": registry,
        "expansion_sqlite": sqlite_check,
        "local_docs": local_docs,
        "live_urls": live_check,
    }

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        with args.json_out.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(report, indent=2) + "\n")

    print(
        f"[{'OK' if registry['passed'] else 'FAIL'}] Registry: "
        f"{registry['total_urls']} live URLs across {registry['unique_repos']} repos"
    )
    print(
        f"[{'OK' if sqlite_check['verified'] else 'FAIL'}] expansion.sqlite SHA-256: "
        f"{sqlite_check['actual_sha256']}"
    )
    print(
        f"[{'OK' if local_docs['passed'] else 'FAIL'}] Local docs/ HTML audit: "
        f"{local_docs['html_files_checked']} files checked, "
        f"{len(local_docs['failures'])} invariant failures, "
        f"{len(local_docs['missing_local_targets'])} missing local targets"
    )
    for err in local_docs["failures"]:
        print(f"  - {err}", file=sys.stderr)
    for missing in local_docs["missing_local_targets"]:
        print(f"  - Missing local target: {missing}", file=sys.stderr)

    if live_check is not None:
        print(
            f"[{'OK' if live_check['passed'] else 'FAIL'}] Live GitHub Pages HTTP 200 audit: "
            f"{live_check['ok_count']}/{live_check['total_urls']} OK"
        )
        for item in live_check["results"]:
            tag = "200" if item["ok"] else str(item["status"] or "ERR")
            extra = "" if item["ok"] else f" ({item['error']})"
            print(f"  [{tag}] {item['url']} ({item['elapsed_ms']} ms){extra}")

    return 0 if overall_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
