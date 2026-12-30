#!/usr/bin/env python3
"""Build the zero-CDN Signal Desk Unified Portfolio & Career Command Center Hub at `docs/index.html`.

Links:
- The 17-Track AI Career Command Center (`career-kit/index.html`) with live track counts
- All 3 Live GitHub Pages Market Intelligence Hubs
- All 6 Flagship Engineering Systems with clickable GitHub repository URLs
"""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
CAREER_KIT_DIR = DOCS_DIR / "career-kit"
OUTPUT_HTML = DOCS_DIR / "index.html"

MARKET_HUBS: list[dict[str, str]] = [
    {
        "tag": "Hub 01 · Startup ATS Universe",
        "title": "AI Market Intelligence Atlas",
        "url": "https://mehtama1234.github.io/ai-market-intelligence-atlas/",
        "repo_url": "https://github.com/mehtama1234/ai-market-intelligence-atlas",
        "metric": "3,341 baseline + 21,328 Wave 5 live postings",
        "description": (
            "Tracks hiring demand across 670 AI startups, 389 ATS boards, 140 company dossiers, "
            "180 patents, and 120 research papers to map what teams actually hire for."
        ),
        "accent": "#38bdf8",
    },
    {
        "tag": "Hub 02 · Enterprise Audit",
        "title": "Fortune 1000 AI Jobs",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/",
        "repo_url": "https://github.com/mehtama1234/fortune-1000-ai-jobs",
        "metric": "1,000 / 1,000 companies · 577 live AI roles · $168,750 median base",
        "description": (
            "Full public JSON ATS audit of all 1,000 Fortune 1000 companies, verifying 216 public "
            "boards, 577 live AI postings across 91 enterprises, and salary midpoints by job family."
        ),
        "accent": "#34d399",
    },
    {
        "tag": "Hub 03 · Open Market Census",
        "title": "All-Market AI Jobs",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/",
        "repo_url": "https://github.com/mehtama1234/all-market-ai-jobs",
        "metric": "4,020 scanned → 470 AI roles · $190,000 median",
        "description": (
            "Cross-market census across 8 public job APIs and 324 employers, showing the 79.6% "
            "single-role long tail and the 17-profile role taxonomy."
        ),
        "accent": "#f59e0b",
    },
]

FLAGSHIP_SYSTEMS: list[dict[str, str]] = [
    {
        "name": "ai-platform-mesh",
        "area": "00 · Unified Production Mesh",
        "url": "https://github.com/mehtama1234/ai-platform-mesh",
        "proof": "6-service live HTTP mesh · 24/24 CI gate · SHA-256 receipts",
        "description": (
            "Connects all six AI infrastructure services into one working pipeline with automatic "
            "failover, per-tenant spend caps, versioned policy rollback, and downloadable proof receipts."
        ),
        "accent": "#38bdf8",
    },
    {
        "name": "vericite-rag",
        "area": "02 · Grounded Retrieval (RAG)",
        "url": "https://github.com/mehtama1234/vericite-rag",
        "proof": "Recall@5 = 0.9722 · MRR = 1.0000 · span citations",
        "description": (
            "Hybrid keyword-plus-dense search engine that checks every answer against exact source "
            "passages and abstains instead of guessing when evidence is missing."
        ),
        "accent": "#34d399",
    },
    {
        "name": "inferlens-bench",
        "area": "04 · Inference & Serving",
        "url": "https://github.com/mehtama1234/inferlens-bench",
        "proof": "Async SSE TTFT/ITL profiler · KV-cache & roofline planner",
        "description": (
            "Measures streaming model latency under load, plans GPU memory and KV-cache capacity, "
            "and routes traffic around slow or failing model endpoints with a circuit breaker."
        ),
        "accent": "#f59e0b",
    },
    {
        "name": "dataforge-align",
        "area": "05 · Post-Training & Alignment",
        "url": "https://github.com/mehtama1234/dataforge-align",
        "proof": "MinHash dedup · 8/13-gram quarantine · DPO sweep 100% holdout",
        "description": (
            "Cleans and audits post-training datasets by removing near-duplicates, quarantining "
            "benchmark leakage, validating preference pairs, and running reproducible DPO sweeps."
        ),
        "accent": "#a78bfa",
    },
    {
        "name": "trustplane-firewall",
        "area": "06 · Security & Governance",
        "url": "https://github.com/mehtama1234/trustplane-firewall",
        "proof": "74-probe red-team · ASR 100% → 2.38% · FPR 0.00%",
        "description": (
            "OpenAI-compatible AI security proxy that blocks obfuscated prompt injections, redacts "
            "PII and secrets, and enforces signed permission tokens for MCP tool calls."
        ),
        "accent": "#f87171",
    },
    {
        "name": "clinical-audit-workbench",
        "area": "08 · Clinical & Regulated AI",
        "url": "https://github.com/mehtama1234/clinical-audit-workbench",
        "proof": "HIPAA Safe Harbor · HITL sign-off · Merkle audit vault",
        "description": (
            "Healthcare AI review workbench combining PHI de-identification, risk-stratified "
            "abstention, clinician sign-off queues, and tamper-evident FDA 21 CFR Part 11 / EU AI Act exports."
        ),
        "accent": "#2dd4bf",
    },
]


def count_live_tracks() -> dict[str, int]:
    """Count live technical (JF*) and executive/public-sector (NE*) playbooks on disk."""
    tech_files = sorted(CAREER_KIT_DIR.glob("jf*_playbook.md"))
    exec_files = sorted(CAREER_KIT_DIR.glob("ne*_playbook.md"))
    total_drills = 0
    for path in [*tech_files, *exec_files]:
        total_drills += path.read_text(encoding="utf-8").count("### Drill ")
    return {
        "technical": len(tech_files),
        "executive_public": len(exec_files),
        "total": len(tech_files) + len(exec_files),
        "drills": total_drills,
    }


def render_market_cards() -> str:
    cards: list[str] = []
    for hub in MARKET_HUBS:
        cards.append(
            f"""
        <article class="card">
          <div class="card-top">
            <span class="pill" style="border-left: 3px solid {hub['accent']}">{html.escape(hub['tag'])}</span>
            <span class="mono-meta">{html.escape(hub['metric'])}</span>
          </div>
          <h3>{html.escape(hub['title'])}</h3>
          <p>{html.escape(hub['description'])}</p>
          <div class="card-actions">
            <a class="btn btn-primary btn-sm" href="{html.escape(hub['url'])}" target="_blank" rel="noopener noreferrer">Open Live Hub ↗</a>
            <a class="btn btn-sm" href="{html.escape(hub['repo_url'])}" target="_blank" rel="noopener noreferrer">GitHub Repo ↗</a>
          </div>
        </article>"""
        )
    return "\n".join(cards)


def render_flagship_cards() -> str:
    cards: list[str] = []
    for repo in FLAGSHIP_SYSTEMS:
        cards.append(
            f"""
        <article class="card">
          <div class="card-top">
            <span class="pill" style="border-left: 3px solid {repo['accent']}">{html.escape(repo['area'])}</span>
          </div>
          <h3><a href="{html.escape(repo['url'])}" target="_blank" rel="noopener noreferrer"><code>{html.escape(repo['name'])}</code></a></h3>
          <div class="proof-line">{html.escape(repo['proof'])}</div>
          <p>{html.escape(repo['description'])}</p>
          <div class="card-actions">
            <a class="btn btn-sm" href="{html.escape(repo['url'])}" target="_blank" rel="noopener noreferrer">View on GitHub ↗</a>
          </div>
        </article>"""
        )
    return "\n".join(cards)


def render_html(counts: dict[str, int]) -> str:
    tech_count = counts["technical"]
    exec_count = counts["executive_public"]
    total_count = counts["total"]
    drills_count = counts["drills"]

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AI Engineering Portfolio · Unified Portfolio &amp; Career Command Center</title>
  <style>
    :root {{
      --bg: #0b0f17;
      --bg-elev: #111827;
      --bg-card: #151e2e;
      --bg-subtle: #1c2638;
      --border: #263348;
      --text: #e6edf7;
      --text-muted: #94a3b8;
      --accent: #38bdf8;
      --accent-soft: rgba(56, 189, 248, 0.14);
      --green: #34d399;
      --green-soft: rgba(52, 211, 153, 0.14);
      --amber: #f59e0b;
      --amber-soft: rgba(245, 158, 11, 0.14);
      --shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
      --font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      --font-mono: 'JetBrains Mono', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
    }}

    [data-theme="light"] {{
      --bg: #f6f8fb;
      --bg-elev: #ffffff;
      --bg-card: #ffffff;
      --bg-subtle: #eef2f7;
      --border: #d5dfec;
      --text: #0f172a;
      --text-muted: #475569;
      --accent: #0284c7;
      --accent-soft: rgba(2, 132, 199, 0.10);
      --green: #059669;
      --green-soft: rgba(5, 150, 105, 0.10);
      --amber: #d97706;
      --amber-soft: rgba(217, 119, 6, 0.12);
      --shadow: 0 8px 24px rgba(15, 23, 42, 0.08);
    }}

    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      background: var(--bg);
      color: var(--text);
      font-family: var(--font-sans);
      line-height: 1.6;
      -webkit-font-smoothing: antialiased;
    }}

    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}

    code {{
      font-family: var(--font-mono);
      font-size: 0.92em;
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      padding: 0.12em 0.42em;
      border-radius: 6px;
    }}

    .topbar {{
      position: sticky;
      top: 0;
      z-index: 40;
      background: var(--bg-elev);
      border-bottom: 1px solid var(--border);
      padding: 0.85rem 1.5rem;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.85rem;
    }}

    .brand {{
      display: flex;
      align-items: center;
      gap: 0.75rem;
    }}

    .brand-dot {{
      width: 11px;
      height: 11px;
      border-radius: 999px;
      background: var(--green);
      box-shadow: 0 0 0 4px var(--green-soft);
    }}

    .brand h1 {{
      margin: 0;
      font-size: 1.02rem;
      font-weight: 700;
      letter-spacing: -0.01em;
    }}

    .brand .sub {{
      font-size: 0.78rem;
      color: var(--text-muted);
      font-family: var(--font-mono);
    }}

    .topbar-actions {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.5rem;
    }}

    .nav-link {{
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      padding: 0.38rem 0.72rem;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--bg-subtle);
      color: var(--text);
      font-size: 0.78rem;
      font-weight: 600;
      transition: border-color 0.15s ease, transform 0.15s ease;
    }}

    .nav-link:hover {{
      border-color: var(--accent);
      text-decoration: none;
      transform: translateY(-1px);
    }}

    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 0.4rem;
      padding: 0.48rem 0.9rem;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--bg-subtle);
      color: var(--text);
      font-family: var(--font-sans);
      font-size: 0.82rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s ease;
    }}

    .btn:hover {{ border-color: var(--accent); text-decoration: none; }}
    .btn-primary {{
      background: var(--accent);
      border-color: var(--accent);
      color: #06131f;
    }}
    [data-theme="light"] .btn-primary {{ color: #ffffff; }}
    .btn-primary:hover {{ filter: brightness(1.08); }}
    .btn-sm {{ padding: 0.34rem 0.68rem; font-size: 0.78rem; }}

    .container {{
      max-width: 1280px;
      margin: 0 auto;
      padding: 1.5rem 1.5rem 3.5rem;
      display: flex;
      flex-direction: column;
      gap: 1.6rem;
    }}

    .hero {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 1.6rem 1.8rem;
      box-shadow: var(--shadow);
    }}

    .hero-eyebrow {{
      display: inline-flex;
      align-items: center;
      gap: 0.4rem;
      font-family: var(--font-mono);
      font-size: 0.76rem;
      font-weight: 700;
      color: var(--green);
      background: var(--green-soft);
      border: 1px solid var(--green);
      border-radius: 999px;
      padding: 0.2rem 0.65rem;
      margin-bottom: 0.75rem;
    }}

    .hero h2 {{
      margin: 0 0 0.55rem;
      font-size: 1.75rem;
      line-height: 1.22;
      letter-spacing: -0.02em;
    }}

    .hero p {{
      margin: 0;
      color: var(--text-muted);
      font-size: 0.98rem;
      max-width: 78ch;
    }}

    .hero-cta-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.65rem;
      margin-top: 1.15rem;
    }}

    .stat-strip {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 0.75rem;
      margin-top: 1.3rem;
      padding-top: 1.2rem;
      border-top: 1px solid var(--border);
    }}

    .stat-box {{
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 0.7rem 0.85rem;
    }}

    .stat-label {{
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-muted);
    }}

    .stat-value {{
      font-family: var(--font-mono);
      font-size: 1.08rem;
      font-weight: 700;
      margin-top: 0.18rem;
    }}

    .section-header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 0.6rem;
      margin-bottom: 0.85rem;
    }}

    .section-header h2 {{
      margin: 0;
      font-size: 1.18rem;
      letter-spacing: -0.01em;
    }}

    .section-header .hint {{
      font-size: 0.82rem;
      color: var(--text-muted);
      font-family: var(--font-mono);
    }}

    .featured-kit {{
      background: var(--bg-card);
      border: 1px solid var(--accent);
      border-radius: 16px;
      padding: 1.4rem 1.6rem;
      box-shadow: var(--shadow);
      display: grid;
      grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr);
      gap: 1.25rem;
      align-items: center;
    }}

    .featured-kit h3 {{
      margin: 0.35rem 0 0.45rem;
      font-size: 1.28rem;
    }}

    .featured-kit p {{
      margin: 0 0 0.85rem;
      color: var(--text-muted);
      font-size: 0.92rem;
    }}

    .feature-list {{
      margin: 0;
      padding-left: 1.15rem;
      font-size: 0.86rem;
      color: var(--text);
    }}

    .feature-list li {{
      margin-bottom: 0.32rem;
    }}

    .kit-counts {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 0.6rem;
    }}

    .count-row {{
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 0.7rem 0.9rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
    }}

    .count-row strong {{
      font-size: 0.88rem;
    }}

    .count-badge {{
      font-family: var(--font-mono);
      font-size: 0.82rem;
      font-weight: 700;
      color: var(--accent);
      background: var(--accent-soft);
      border: 1px solid var(--accent);
      border-radius: 999px;
      padding: 0.16rem 0.55rem;
      white-space: nowrap;
    }}

    .grid-3 {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 1rem;
    }}

    .card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 1.15rem 1.25rem;
      box-shadow: var(--shadow);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 0.6rem;
    }}

    .card-top {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.45rem;
    }}

    .pill {{
      font-family: var(--font-mono);
      font-size: 0.74rem;
      font-weight: 700;
      padding: 0.14rem 0.48rem;
      border-radius: 6px;
      background: var(--bg-elev);
      border: 1px solid var(--border);
    }}

    .mono-meta {{
      font-family: var(--font-mono);
      font-size: 0.72rem;
      color: var(--text-muted);
    }}

    .card h3 {{
      margin: 0.2rem 0 0;
      font-size: 1.02rem;
      line-height: 1.3;
    }}

    .proof-line {{
      font-family: var(--font-mono);
      font-size: 0.75rem;
      color: var(--green);
      background: var(--green-soft);
      border: 1px solid var(--green);
      border-radius: 8px;
      padding: 0.28rem 0.55rem;
    }}

    .card p {{
      margin: 0;
      font-size: 0.88rem;
      color: var(--text-muted);
      flex: 1;
    }}

    .card-actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      margin-top: 0.35rem;
    }}

    footer {{
      border-top: 1px solid var(--border);
      padding-top: 1.25rem;
      font-size: 0.82rem;
      color: var(--text-muted);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 0.75rem;
    }}

    @media (max-width: 980px) {{
      .stat-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .featured-kit {{ grid-template-columns: 1fr; }}
      .grid-3 {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <span class="brand-dot" aria-hidden="true"></span>
      <div>
        <h1>AI Engineering Portfolio · Signal Desk Hub</h1>
        <div class="sub">Zero-CDN Unified Command Center · {total_count} Career Playbooks · 3 Market Hubs · 6 Flagship Systems</div>
      </div>
    </div>
    <nav class="topbar-actions" aria-label="Primary Hub Links">
      <a class="nav-link" href="tour.html">90-Second Recruiter Tour</a>
      <a class="nav-link" href="career-kit/index.html">17-Track Career Kit</a>
      <a class="nav-link" href="evidence.html">17-Track Evidence Matrix</a>
      <a class="nav-link" href="architecture.html">Flagship Architecture Walkthrough</a>
      <a class="nav-link" href="#market-hubs">3 Market Hubs</a>
      <a class="nav-link" href="#flagship-systems">6 Flagship Systems</a>
      <button id="themeToggle" class="btn btn-sm" type="button" aria-label="Toggle light and dark theme">Light Mode</button>
    </nav>
  </header>

  <main class="container">
    <section class="hero">
      <span class="hero-eyebrow">Verified Evidence · Zero External CDNs · Local-First HTML</span>
      <h2>Unified Portfolio &amp; 17-Track AI Career Command Center</h2>
      <p>
        One entry point connecting empirical AI hiring data across Startups, the Fortune 1000, and the Open Market
        with {total_count} role conversion playbooks ({tech_count} Technical JF01–JF12 + {exec_count} Executive &amp; Public Sector NE01–NE05)
        and 6 standalone engineering repositories built to prove each production skill.
      </p>
      <div class="hero-cta-row">
        <a class="btn btn-primary" href="tour.html">Start 90-Second Recruiter Tour →</a>
        <a class="btn" href="career-kit/index.html">Open 17-Track Career Command Center →</a>
        <a class="btn" href="evidence.html">17-Track Evidence Proof Matrix →</a>
        <a class="btn" href="architecture.html">Flagship Architecture Walkthrough →</a>
        <a class="btn" href="https://mehtama1234.github.io/ai-market-intelligence-atlas/" target="_blank" rel="noopener noreferrer">Startup ATS Atlas ↗</a>
        <a class="btn" href="https://github.com/mehtama1234/ai-platform-mesh" target="_blank" rel="noopener noreferrer">Flagship Mesh Repo ↗</a>
      </div>
      <div class="stat-strip">
        <div class="stat-box">
          <div class="stat-label">Career Conversion Tracks</div>
          <div class="stat-value">{total_count} Playbooks ({tech_count} JF + {exec_count} NE)</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Timed Interview Drills</div>
          <div class="stat-value">{drills_count} × 45-Min Rubrics</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Live Market Hubs</div>
          <div class="stat-value">3 GitHub Pages Atlases</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Standalone Proof Systems</div>
          <div class="stat-value">6 Flagship Repositories</div>
        </div>
      </div>
    </section>

    <section id="career-center">
      <div class="section-header">
        <h2>1. 17-Track AI Career Command Center</h2>
        <span class="hint">docs/career-kit/index.html</span>
      </div>
      <div class="featured-kit">
        <div>
          <span class="pill" style="border-left: 3px solid var(--accent)">Interactive Conversion Studio</span>
          <h3>Target-Role Playbooks, Timed Drills &amp; Printable Cheat Sheets</h3>
          <p>
            Match your background in 60 seconds, copy ATS-ready 1-page resume blueprints, self-score timed 45-minute
            war-room drills in localStorage, print an ink-friendly cheat sheet, or export any track's full Markdown study packet.
          </p>
          <ul class="feature-list">
            <li><strong>60-Second Role Matcher:</strong> Ranks your top 3 tracks across technical, executive, legal, FinOps, and public-sector roles.</li>
            <li><strong>Print-to-PDF Cheat Sheet:</strong> Clean <code>@media print</code> layout hiding navigation chrome for 1-page interview prep.</li>
            <li><strong>1-Click Study Packet Export:</strong> Downloads the complete Markdown playbook (resume, drills, rubrics, and red flags).</li>
          </ul>
          <div class="card-actions" style="margin-top: 1rem;">
            <a class="btn btn-primary" href="career-kit/index.html">Launch Career Command Center →</a>
            <a class="btn" href="evidence.html">Open 17-Track Evidence Proof Matrix →</a>
            <a class="btn" href="career-kit/README.md">Browse Markdown Index</a>
          </div>
        </div>
        <div class="kit-counts">
          <div class="count-row">
            <strong>Technical Tracks (JF01–JF12)</strong>
            <span class="count-badge">{tech_count} Technical JF01–JF12</span>
          </div>
          <div class="count-row">
            <strong>Executive &amp; Public Sector (NE01–NE05)</strong>
            <span class="count-badge">{exec_count} Executive &amp; Public Sector NE01–NE05</span>
          </div>
          <div class="count-row">
            <strong>Total Timed War-Room Drills</strong>
            <span class="count-badge">{drills_count} Graded Drills</span>
          </div>
        </div>
      </div>

      <div class="card" style="margin-top: 1rem; border-color: var(--green);">
        <div class="card-top">
          <span class="pill" style="border-left: 3px solid var(--green)">Traceable Proof Matrix</span>
          <span class="mono-meta">17 Tracks · 9 Ecosystem Repos · Interactive Filters</span>
        </div>
        <h3>17-Track Evidence Proof Matrix (<code>docs/evidence.html</code>)</h3>
        <p>
          Inspect how every technical (JF01–JF12) and executive/public-sector (NE01–NE05) career track maps to
          verified USD base bands, primary and secondary flagship repositories, and concrete proof artifacts
          (SHA-256 receipts, policy replay diffs, TTFT/TPOT benchmarks, DPO eval gates, PHI redaction, and live ATS sweeps).
        </p>
        <div class="card-actions">
          <a class="btn btn-primary btn-sm" href="evidence.html">Open 17-Track Evidence Proof Matrix →</a>
        </div>
      </div>
    </section>

    <section id="market-hubs">
      <div class="section-header">
        <h2>2. Live GitHub Pages Market Intelligence Hubs</h2>
        <span class="hint">3 Empirical Hiring Censuses</span>
      </div>
      <div class="grid-3">
        {render_market_cards()}
      </div>
    </section>

    <section id="flagship-systems">
      <div class="section-header">
        <h2>3. Six Flagship Engineering Systems</h2>
        <span class="hint">Standalone Open-Source Proof Repositories</span>
      </div>
      <div class="card" style="margin-bottom: 1rem; border-color: var(--accent);">
        <div class="card-top">
          <span class="pill" style="border-left: 3px solid var(--accent)">Interactive Control Plane Diagram</span>
          <span class="mono-meta">6 Flagship Systems · Click-a-Node Inspector · Invariant Matrix</span>
        </div>
        <h3>Flagship Architecture Walkthrough (<code>docs/architecture.html</code>)</h3>
        <p>
          Walk through the end-to-end enterprise AI control plane SVG—from <code>trustplane-firewall</code> ingress
          screening and <code>ai-platform-mesh</code> routing to <code>vericite-rag</code>,
          <code>clinical-audit-workbench</code>, <code>inferlens-bench</code>, and the offline
          <code>dataforge-align</code> DPO eval loop.
        </p>
        <div class="card-actions">
          <a class="btn btn-primary btn-sm" href="architecture.html">Open Flagship Architecture Walkthrough →</a>
        </div>
      </div>
      <div class="grid-3">
        {render_flagship_cards()}
      </div>
    </section>

    <footer>
      <span>AI Engineering Portfolio · Unified Signal Desk Hub (`docs/index.html`)</span>
      <span>Built with Python stdlib · Zero external CDNs · LocalStorage theme toggle</span>
    </footer>
  </main>

  <script>
    (() => {{
      const THEME_KEY = "portfolio_docs_hub_theme";
      const toggle = document.getElementById("themeToggle");
      function applyTheme(theme) {{
        document.documentElement.setAttribute("data-theme", theme);
        toggle.textContent = theme === "dark" ? "Light Mode" : "Dark Mode";
        try {{ localStorage.setItem(THEME_KEY, theme); }} catch (_) {{}}
      }}
      applyTheme(localStorage.getItem(THEME_KEY) || "dark");
      toggle.addEventListener("click", () => {{
        const cur = document.documentElement.getAttribute("data-theme") || "dark";
        applyTheme(cur === "dark" ? "light" : "dark");
      }});
    }})();
  </script>
</body>
</html>
"""


def main() -> None:
    counts = count_live_tracks()
    html_doc = render_html(counts)
    OUTPUT_HTML.write_text(html_doc, encoding="utf-8")
    print(
        f"Wrote {OUTPUT_HTML} ({len(html_doc):,} bytes) — "
        f"{counts['total']} tracks ({counts['technical']} technical, {counts['executive_public']} executive/public)."
    )


if __name__ == "__main__":
    main()
