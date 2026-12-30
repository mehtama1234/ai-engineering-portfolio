#!/usr/bin/env python3
"""Build the zero-CDN interactive 90-Second Recruiter & Hiring Manager Guided Tour at `docs/tour.html`.

Matches the Signal Desk visual aesthetic of `docs/index.html` (CSS variables, typography,
light/dark theme toggle in localStorage, zero external CDNs, responsive layout).
"""

from __future__ import annotations

import html
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
OUTPUT_HTML = DOCS_DIR / "tour.html"

FLAGSHIP_SYSTEMS: list[dict[str, str]] = [
    {
        "name": "ai-platform-mesh",
        "area": "00 · Unified Control Plane",
        "url": "https://github.com/mehtama1234/ai-platform-mesh",
        "proof": "6-service live HTTP mesh · 24/24 CI gate · SHA-256 receipts",
        "summary": (
            "Wires all six AI services into one runnable pipeline with automatic failover, "
            "per-tenant budget caps, versioned policy rollback, and tamper-evident receipts."
        ),
        "accent": "#38bdf8",
    },
    {
        "name": "vericite-rag",
        "area": "02 · Grounded Retrieval",
        "url": "https://github.com/mehtama1234/vericite-rag",
        "proof": "Recall@5 = 0.9722 · MRR = 1.0000 · exact span citations",
        "summary": (
            "Combines keyword and dense retrieval, verifies every claim against source spans, "
            "and abstains cleanly instead of hallucinating when evidence is missing."
        ),
        "accent": "#34d399",
    },
    {
        "name": "inferlens-bench",
        "area": "04 · Inference & Serving",
        "url": "https://github.com/mehtama1234/inferlens-bench",
        "proof": "Async SSE TTFT/ITL profiler · KV-cache roofline planner",
        "summary": (
            "Benchmarks streaming latency under concurrency, sizes GPU KV-cache budgets, "
            "and routes around slow or unhealthy model backends with a circuit breaker."
        ),
        "accent": "#f59e0b",
    },
    {
        "name": "dataforge-align",
        "area": "05 · Post-Training & Evals",
        "url": "https://github.com/mehtama1234/dataforge-align",
        "proof": "MinHash dedup · 8/13-gram quarantine · DPO sweep 100% holdout",
        "summary": (
            "Cleans post-training corpora, quarantines benchmark leakage before training, "
            "validates preference pairs, and gates model releases with reproducible DPO sweeps."
        ),
        "accent": "#a78bfa",
    },
    {
        "name": "trustplane-firewall",
        "area": "06 · Security & Governance",
        "url": "https://github.com/mehtama1234/trustplane-firewall",
        "proof": "74-probe red-team · ASR 100% → 2.38% · FPR 0.00%",
        "summary": (
            "OpenAI-compatible security proxy that blocks obfuscated prompt injections, "
            "redacts PII and credentials, and enforces signed permission scopes for tool calls."
        ),
        "accent": "#f87171",
    },
    {
        "name": "clinical-audit-workbench",
        "area": "08 · Clinical & Regulated AI",
        "url": "https://github.com/mehtama1234/clinical-audit-workbench",
        "proof": "HIPAA Safe Harbor · HITL sign-off · Merkle audit vault",
        "summary": (
            "Healthcare AI review workbench with PHI de-identification, risk-gated abstention, "
            "clinician sign-off queues, and FDA 21 CFR Part 11 / EU AI Act audit exports."
        ),
        "accent": "#2dd4bf",
    },
]

MARKET_HUBS: list[dict[str, str]] = [
    {
        "tag": "Hub 01 · Startup ATS",
        "title": "AI Market Intelligence Atlas",
        "url": "https://mehtama1234.github.io/ai-market-intelligence-atlas/",
        "repo_url": "https://github.com/mehtama1234/ai-market-intelligence-atlas",
        "headline": "21,328 live postings · 670 startups",
        "details": [
            "389 live public ATS boards audited across Greenhouse, Lever, and Ashby",
            "3,341 baseline roles + 21,328 Wave 5 live postings",
            "140 company dossiers, 180 patents, and 120 research papers mapped",
        ],
        "accent": "#38bdf8",
    },
    {
        "tag": "Hub 02 · Enterprise Audit",
        "title": "Fortune 1000 Live Audit",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/",
        "repo_url": "https://github.com/mehtama1234/fortune-1000-ai-jobs",
        "headline": "1,000/1,000 audited · 577 postings · $168,750 median",
        "details": [
            "Every Fortune 1000 company audited for public JSON ATS endpoints",
            "216 verified public boards yielding 577 live AI postings across 91 enterprises",
            "Salary midpoints benchmarked at $168,750 median base",
        ],
        "accent": "#34d399",
    },
    {
        "tag": "Hub 03 · Open Census",
        "title": "All-Market Open Census",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/",
        "repo_url": "https://github.com/mehtama1234/all-market-ai-jobs",
        "headline": "470 AI postings · 324 employers · $190,000 median",
        "details": [
            "4,020 open-market listings scanned across 8 public job APIs",
            "470 verified AI postings spanning 324 distinct employers",
            "$190,000 median base with a 79.6% single-role employer long tail",
        ],
        "accent": "#f59e0b",
    },
]

VERIFICATION_COMMANDS: list[dict[str, str]] = [
    {
        "label": "1. Run the Portfolio Verification Suite (pytest)",
        "note": "Verifies all 17 playbooks, zero-CDN HTML builds, evidence links, and zero banned clichés.",
        "command": "pytest -q tests/test_career_kit.py",
    },
    {
        "label": "2. Lint All Python Builders & Checks (ruff)",
        "note": "Confirms clean static lint across build scripts and tests.",
        "command": "ruff check scripts/ tests/",
    },
    {
        "label": "3. Verify Canonical SQLite Integrity (SHA-256 Receipt)",
        "note": "Matches the immutable canonical database fingerprint (8A7F4896...55BC095B).",
        "command": "python -c \"import hashlib, pathlib; print(hashlib.sha256(pathlib.Path('data/canonical/expansion.sqlite').read_bytes()).hexdigest().upper())\"",
    },
    {
        "label": "4. Rebuild Static Zero-CDN Pages Locally",
        "note": "Deterministic stdlib rebuilds for the hub and this guided tour.",
        "command": "python scripts/build_docs_hub.py && python scripts/build_recruiter_tour.py",
    },
]


def render_flagship_cards() -> str:
    cards: list[str] = []
    for sys in FLAGSHIP_SYSTEMS:
        cards.append(
            f"""
            <article class="card">
              <div class="card-top">
                <span class="pill" style="border-left: 3px solid {sys['accent']}">{html.escape(sys['area'])}</span>
              </div>
              <h3><a href="{html.escape(sys['url'])}" target="_blank" rel="noopener noreferrer"><code>{html.escape(sys['name'])}</code></a></h3>
              <div class="proof-line">{html.escape(sys['proof'])}</div>
              <p>{html.escape(sys['summary'])}</p>
              <div class="card-actions">
                <a class="btn btn-sm" href="{html.escape(sys['url'])}" target="_blank" rel="noopener noreferrer">GitHub Repo ↗</a>
              </div>
            </article>"""
        )
    return "\n".join(cards)


def render_market_cards() -> str:
    cards: list[str] = []
    for hub in MARKET_HUBS:
        bullets = "\n".join(f"<li>{html.escape(item)}</li>" for item in hub["details"])
        cards.append(
            f"""
            <article class="card">
              <div class="card-top">
                <span class="pill" style="border-left: 3px solid {hub['accent']}">{html.escape(hub['tag'])}</span>
              </div>
              <h3>{html.escape(hub['title'])}</h3>
              <div class="proof-line">{html.escape(hub['headline'])}</div>
              <ul class="compact-list">
                {bullets}
              </ul>
              <div class="card-actions">
                <a class="btn btn-primary btn-sm" href="{html.escape(hub['url'])}" target="_blank" rel="noopener noreferrer">Open Live Hub ↗</a>
                <a class="btn btn-sm" href="{html.escape(hub['repo_url'])}" target="_blank" rel="noopener noreferrer">GitHub Repo ↗</a>
              </div>
            </article>"""
        )
    return "\n".join(cards)


def render_verification_blocks() -> str:
    blocks: list[str] = []
    for idx, item in enumerate(VERIFICATION_COMMANDS, start=1):
        blocks.append(
            f"""
            <div class="cmd-card">
              <div class="cmd-head">
                <div>
                  <strong>{html.escape(item['label'])}</strong>
                  <div class="cmd-note">{html.escape(item['note'])}</div>
                </div>
                <button class="btn btn-sm copy-btn" type="button" data-copy-target="cmd-{idx}">Copy</button>
              </div>
              <pre class="cmd-pre"><code id="cmd-{idx}">{html.escape(item['command'])}</code></pre>
            </div>"""
        )
    return "\n".join(blocks)


def render_html() -> str:
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>90-Second Recruiter &amp; Hiring Manager Guided Tour · AI Engineering Portfolio</title>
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
      font-size: 0.9em;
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
    .btn:disabled {{ opacity: 0.45; cursor: not-allowed; }}
    .btn-primary {{
      background: var(--accent);
      border-color: var(--accent);
      color: #06131f;
    }}
    [data-theme="light"] .btn-primary {{ color: #ffffff; }}
    .btn-primary:hover {{ filter: brightness(1.08); }}
    .btn-sm {{ padding: 0.34rem 0.68rem; font-size: 0.78rem; }}

    .container {{
      max-width: 1200px;
      margin: 0 auto;
      padding: 1.5rem 1.5rem 3.5rem;
      display: flex;
      flex-direction: column;
      gap: 1.35rem;
    }}

    .tour-shell {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 1.35rem 1.55rem;
      box-shadow: var(--shadow);
    }}

    .tour-meta-row {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
      margin-bottom: 0.9rem;
    }}

    .eyebrow {{
      display: inline-flex;
      align-items: center;
      gap: 0.4rem;
      font-family: var(--font-mono);
      font-size: 0.75rem;
      font-weight: 700;
      color: var(--green);
      background: var(--green-soft);
      border: 1px solid var(--green);
      border-radius: 999px;
      padding: 0.2rem 0.65rem;
    }}

    .kbd-hint {{
      font-family: var(--font-mono);
      font-size: 0.75rem;
      color: var(--text-muted);
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
    }}

    kbd {{
      font-family: var(--font-mono);
      font-size: 0.72rem;
      padding: 0.1rem 0.4rem;
      border-radius: 5px;
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      color: var(--text);
    }}

    .progress-track {{
      width: 100%;
      height: 8px;
      border-radius: 999px;
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      overflow: hidden;
      margin-bottom: 0.9rem;
    }}

    .progress-fill {{
      height: 100%;
      width: 20%;
      background: linear-gradient(90deg, var(--accent), var(--green));
      transition: width 0.25s ease;
    }}

    .step-tabs {{
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 0.55rem;
    }}

    .step-tab {{
      text-align: left;
      padding: 0.6rem 0.7rem;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--bg-subtle);
      color: var(--text-muted);
      cursor: pointer;
      transition: all 0.15s ease;
      font-family: var(--font-sans);
    }}

    .step-tab:hover {{
      border-color: var(--accent);
      color: var(--text);
    }}

    .step-tab.active {{
      border-color: var(--accent);
      background: var(--accent-soft);
      color: var(--text);
    }}

    .step-tab .tab-num {{
      font-family: var(--font-mono);
      font-size: 0.7rem;
      font-weight: 700;
      color: var(--accent);
      display: block;
    }}

    .step-tab .tab-title {{
      font-size: 0.78rem;
      font-weight: 600;
      display: block;
      margin-top: 0.12rem;
    }}

    .step-panel {{
      display: none;
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 1.6rem 1.75rem;
      box-shadow: var(--shadow);
    }}

    .step-panel.active {{
      display: block;
    }}

    body.show-all .step-panel {{
      display: block;
    }}

    .step-header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 0.75rem;
      padding-bottom: 1rem;
      margin-bottom: 1.15rem;
      border-bottom: 1px solid var(--border);
    }}

    .step-badge {{
      font-family: var(--font-mono);
      font-size: 0.76rem;
      font-weight: 700;
      color: var(--accent);
      background: var(--accent-soft);
      border: 1px solid var(--accent);
      border-radius: 999px;
      padding: 0.18rem 0.62rem;
      display: inline-block;
      margin-bottom: 0.45rem;
    }}

    .step-header h2 {{
      margin: 0 0 0.35rem;
      font-size: 1.48rem;
      line-height: 1.25;
      letter-spacing: -0.02em;
    }}

    .step-header p {{
      margin: 0;
      color: var(--text-muted);
      max-width: 78ch;
      font-size: 0.95rem;
    }}

    .time-pill {{
      font-family: var(--font-mono);
      font-size: 0.76rem;
      font-weight: 700;
      color: var(--amber);
      background: var(--amber-soft);
      border: 1px solid var(--amber);
      border-radius: 8px;
      padding: 0.25rem 0.6rem;
      white-space: nowrap;
    }}

    .grid-2 {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 1rem;
    }}

    .grid-3 {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 1rem;
    }}

    .card {{
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1.05rem 1.15rem;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 0.55rem;
    }}

    .card-top {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.4rem;
    }}

    .pill {{
      font-family: var(--font-mono);
      font-size: 0.72rem;
      font-weight: 700;
      padding: 0.14rem 0.48rem;
      border-radius: 6px;
      background: var(--bg-elev);
      border: 1px solid var(--border);
    }}

    .card h3 {{
      margin: 0.1rem 0 0;
      font-size: 1rem;
      line-height: 1.3;
    }}

    .card p {{
      margin: 0;
      font-size: 0.87rem;
      color: var(--text-muted);
      flex: 1;
    }}

    .proof-line {{
      font-family: var(--font-mono);
      font-size: 0.74rem;
      color: var(--green);
      background: var(--green-soft);
      border: 1px solid var(--green);
      border-radius: 8px;
      padding: 0.26rem 0.52rem;
    }}

    .compact-list {{
      margin: 0.15rem 0 0.25rem;
      padding-left: 1.1rem;
      font-size: 0.85rem;
      color: var(--text);
      flex: 1;
    }}

    .compact-list li {{
      margin-bottom: 0.3rem;
    }}

    .card-actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
      margin-top: 0.35rem;
    }}

    .stat-strip {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 0.75rem;
      margin-top: 1rem;
    }}

    .stat-box {{
      background: var(--bg-elev);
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
      font-size: 1.05rem;
      font-weight: 700;
      margin-top: 0.15rem;
    }}

    .cmd-list {{
      display: flex;
      flex-direction: column;
      gap: 0.8rem;
    }}

    .cmd-card {{
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 0.9rem 1.05rem;
    }}

    .cmd-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.6rem;
      margin-bottom: 0.55rem;
    }}

    .cmd-note {{
      font-size: 0.8rem;
      color: var(--text-muted);
    }}

    .cmd-pre {{
      margin: 0;
      padding: 0.65rem 0.8rem;
      background: var(--bg-elev);
      border: 1px solid var(--border);
      border-radius: 8px;
      overflow-x: auto;
    }}

    .cmd-pre code {{
      background: transparent;
      border: none;
      padding: 0;
      font-size: 0.82rem;
      color: var(--text);
    }}

    .tour-nav-bar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 0.9rem 1.25rem;
    }}

    .tour-status {{
      font-family: var(--font-mono);
      font-size: 0.82rem;
      color: var(--text-muted);
    }}

    footer {{
      border-top: 1px solid var(--border);
      padding-top: 1.15rem;
      font-size: 0.82rem;
      color: var(--text-muted);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 0.75rem;
    }}

    @media (max-width: 960px) {{
      .step-tabs {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .grid-3 {{ grid-template-columns: 1fr; }}
      .grid-2 {{ grid-template-columns: 1fr; }}
      .stat-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    }}

    @media print {{
      .topbar, .tour-shell, .tour-nav-bar, .copy-btn {{ display: none !important; }}
      .step-panel {{ display: block !important; box-shadow: none; break-inside: avoid; margin-bottom: 1rem; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <span class="brand-dot" aria-hidden="true"></span>
      <div>
        <h1>90-Second Recruiter &amp; Hiring Manager Guided Tour</h1>
        <div class="sub">Signal Desk Briefing · 5 Steps (~18s each) · Zero External CDNs</div>
      </div>
    </div>
    <nav class="topbar-actions" aria-label="Tour Navigation">
      <a class="nav-link" href="index.html">← Portfolio Hub</a>
      <a class="nav-link" href="architecture.html">Architecture</a>
      <a class="nav-link" href="evidence.html">Evidence Matrix</a>
      <a class="nav-link" href="career-kit/index.html">17-Track Career Kit</a>
      <button id="viewAllToggle" class="btn btn-sm" type="button">Show All Steps</button>
      <button id="themeToggle" class="btn btn-sm" type="button" aria-label="Toggle light and dark theme">Light Mode</button>
    </nav>
  </header>

  <main class="container">
    <section class="tour-shell" aria-label="Tour Progress">
      <div class="tour-meta-row">
        <span class="eyebrow">90-Second Executive Walkthrough · 5 Interactive Steps</span>
        <span class="kbd-hint">Navigate with <kbd>←</kbd> <kbd>→</kbd> arrow keys or click any step</span>
      </div>
      <div class="progress-track" role="progressbar" aria-valuemin="1" aria-valuemax="5" aria-valuenow="1" id="tourProgressBar">
        <div class="progress-fill" id="tourProgressFill"></div>
      </div>
      <div class="step-tabs" role="tablist" aria-label="Guided Tour Steps">
        <button class="step-tab active" type="button" role="tab" aria-selected="true" data-step="1">
          <span class="tab-num">STEP 1 · 18s</span>
          <span class="tab-title">What This Proves</span>
        </button>
        <button class="step-tab" type="button" role="tab" aria-selected="false" data-step="2">
          <span class="tab-num">STEP 2 · 18s</span>
          <span class="tab-title">6 Flagship Systems</span>
        </button>
        <button class="step-tab" type="button" role="tab" aria-selected="false" data-step="3">
          <span class="tab-num">STEP 3 · 18s</span>
          <span class="tab-title">3-Way Job Market</span>
        </button>
        <button class="step-tab" type="button" role="tab" aria-selected="false" data-step="4">
          <span class="tab-num">STEP 4 · 18s</span>
          <span class="tab-title">17 Tracks &amp; Proof</span>
        </button>
        <button class="step-tab" type="button" role="tab" aria-selected="false" data-step="5">
          <span class="tab-num">STEP 5 · 18s</span>
          <span class="tab-title">Verify in 60s</span>
        </button>
      </div>
    </section>

    <!-- STEP 1 -->
    <section class="step-panel active" id="step-1" data-step-panel="1" aria-label="Step 1 — What This Ecosystem Proves">
      <div class="step-header">
        <div>
          <span class="step-badge">Step 1 of 5 · Ecosystem Thesis</span>
          <h2>What This Ecosystem Proves</h2>
          <p>
            Most AI portfolios stop at prompt wrappers or notebook demos. This portfolio pairs six runnable
            production infrastructure repositories with live labor-market audits across startups, the Fortune 1000,
            and open job APIs—so every engineering claim is tied to real hiring demand and verifiable tests.
          </p>
        </div>
        <span class="time-pill">~18 sec</span>
      </div>

      <div class="grid-2">
        <article class="card">
          <div class="card-top">
            <span class="pill" style="border-left: 3px solid var(--green)">Why Real Systems Beat Toy Demos</span>
          </div>
          <h3>Production Controls, Not Happy-Path Notebooks</h3>
          <ul class="compact-list">
            <li><strong>Measurable failure handling:</strong> Abstention when RAG citations are missing, circuit breakers on slow inference backends, and red-team prompt-injection blocking.</li>
            <li><strong>Audit-grade evidence:</strong> Every repo ships deterministic pytest suites, SHA-256 receipts, and versioned policy rollbacks instead of hand-waved screenshots.</li>
            <li><strong>End-to-end integration:</strong> All six services connect inside <code>ai-platform-mesh</code> over live HTTP with per-tenant budget caps.</li>
          </ul>
        </article>

        <article class="card">
          <div class="card-top">
            <span class="pill" style="border-left: 3px solid var(--accent)">Why Empirical Labor-Market Data Matters</span>
          </div>
          <h3>Built Against Verified Hiring Requirements</h3>
          <ul class="compact-list">
            <li><strong>Three independent censuses:</strong> Startup ATS boards, a full 1,000/1,000 Fortune 1000 public ATS audit, and an 8-API open-market census.</li>
            <li><strong>Direct skill-to-code mapping:</strong> 17 role conversion tracks (12 technical + 5 executive/public-sector) mapped to 68 concrete proof artifacts across 9 repositories.</li>
            <li><strong>Zero black boxes:</strong> Static zero-CDN HTML dashboards and public GitHub repos let hiring managers inspect code, benchmarks, and SQLite hashes directly.</li>
          </ul>
        </article>
      </div>

      <div class="stat-strip">
        <div class="stat-box">
          <div class="stat-label">Production Systems</div>
          <div class="stat-value">6 Flagship Repos</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Live Market Hubs</div>
          <div class="stat-value">3 Public Censuses</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Career Tracks</div>
          <div class="stat-value">17 Playbooks · 51 Drills</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Mapped Proof</div>
          <div class="stat-value">68 Artifacts · 9 Repos</div>
        </div>
      </div>
    </section>

    <!-- STEP 2 -->
    <section class="step-panel" id="step-2" data-step-panel="2" aria-label="Step 2 — 6 Production Flagship Systems">
      <div class="step-header">
        <div>
          <span class="step-badge">Step 2 of 5 · Production Systems</span>
          <h2>6 Production Flagship Systems</h2>
          <p>
            Each repository isolates one core enterprise AI problem—orchestration, grounded retrieval, inference latency,
            post-training data hygiene, security, and regulated clinical review—and links into a single control plane.
          </p>
        </div>
        <span class="time-pill">~18 sec</span>
      </div>

      <div class="grid-3">
        {render_flagship_cards()}
      </div>

      <div class="card-actions" style="margin-top: 1.15rem;">
        <a class="btn btn-primary" href="architecture.html">Inspect Interactive Control Plane Diagram (architecture.html) →</a>
      </div>
    </section>

    <!-- STEP 3 -->
    <section class="step-panel" id="step-3" data-step-panel="3" aria-label="Step 3 — 3-Way Live AI Job Market Intelligence">
      <div class="step-header">
        <div>
          <span class="step-badge">Step 3 of 5 · Empirical Market Data</span>
          <h2>3-Way Live AI Job Market Intelligence</h2>
          <p>
            Side-by-side hiring telemetry across venture-backed startups, the Fortune 1000, and the broader open market—each
            published as a live GitHub Pages dashboard backed by reproducible collection scripts.
          </p>
        </div>
        <span class="time-pill">~18 sec</span>
      </div>

      <div class="grid-3">
        {render_market_cards()}
      </div>
    </section>

    <!-- STEP 4 -->
    <section class="step-panel" id="step-4" data-step-panel="4" aria-label="Step 4 — 17-Track Career Command Center and Evidence Matrix">
      <div class="step-header">
        <div>
          <span class="step-badge">Step 4 of 5 · Role Alignment &amp; Traceability</span>
          <h2>17-Track Career Command Center &amp; Evidence Matrix</h2>
          <p>
            Whether hiring for an IC engineer, architect, security lead, or AI executive, every role family has a dedicated
            playbook, timed interview rubric, and traceable proof matrix linking claims directly to repository artifacts.
          </p>
        </div>
        <span class="time-pill">~18 sec</span>
      </div>

      <div class="grid-2">
        <article class="card" style="border-color: var(--accent);">
          <div class="card-top">
            <span class="pill" style="border-left: 3px solid var(--accent)">Interactive Conversion Studio</span>
            <span class="pill">17/17 Playbooks</span>
          </div>
          <h3>17-Track Career Command Center</h3>
          <div class="proof-line">17/17 playbooks · 51 timed drills · Print-to-PDF cheat sheets</div>
          <ul class="compact-list">
            <li><strong>12 Technical Tracks (JF01–JF12):</strong> Pretraining, Post-Training/RL, Grounded RAG, Agentic Harnesses, Inference, GPU Kernels, Silicon, Robotics, Security, Clinical AI, Forward-Deployed, and AI Product.</li>
            <li><strong>5 Executive &amp; Public Sector Tracks (NE01–NE05):</strong> Chief AI Officer, Legal/IP/Privacy, Procurement/FinOps, Workforce Enablement, and Public Sector/Defense.</li>
            <li><strong>Built-in tooling:</strong> 60-Second Role Matcher, 51 timed 45-minute drills saved in localStorage, 1-click Markdown packet export, and Print-to-PDF layouts.</li>
          </ul>
          <div class="card-actions">
            <a class="btn btn-primary" href="career-kit/index.html">Open Career Command Center →</a>
          </div>
        </article>

        <article class="card" style="border-color: var(--green);">
          <div class="card-top">
            <span class="pill" style="border-left: 3px solid var(--green)">Traceable Proof Index</span>
            <span class="pill">68 Artifacts · 9 Repos</span>
          </div>
          <h3>17-Track Evidence Proof Matrix</h3>
          <div class="proof-line">68 mapped proof artifacts across 9 repositories · instant filters</div>
          <ul class="compact-list">
            <li><strong>Zero unbacked claims:</strong> Filter by track category, repository, or keyword to jump straight to tests, receipts, and benchmarks.</li>
            <li><strong>Full ecosystem coverage:</strong> Connects all 6 flagship engineering repos plus all 3 live market intelligence hubs.</li>
            <li><strong>Salary &amp; scope alignment:</strong> Pairs verified USD compensation bands with concrete engineering deliverables.</li>
          </ul>
          <div class="card-actions">
            <a class="btn btn-primary" href="evidence.html">Open Evidence Proof Matrix →</a>
          </div>
        </article>
      </div>
    </section>

    <!-- STEP 5 -->
    <section class="step-panel" id="step-5" data-step-panel="5" aria-label="Step 5 — Verify Everything Yourself in 60 Seconds">
      <div class="step-header">
        <div>
          <span class="step-badge">Step 5 of 5 · Independent Verification</span>
          <h2>Verify Everything Yourself in 60 Seconds</h2>
          <p>
            No trust required—run the test suite, static linter, and canonical SQLite SHA-256 receipt check locally, or
            inspect the live GitHub Pages deployments directly in your browser.
          </p>
        </div>
        <span class="time-pill">~18 sec</span>
      </div>

      <div class="cmd-list">
        {render_verification_blocks()}
      </div>

      <div class="card" style="margin-top: 1rem;">
        <div class="card-top">
          <span class="pill" style="border-left: 3px solid var(--accent)">Live GitHub Pages &amp; Hub Links</span>
        </div>
        <div class="card-actions">
          <a class="btn btn-primary" href="index.html">← Back to Portfolio Command Hub (index.html)</a>
          <a class="btn" href="architecture.html">Architecture Walkthrough</a>
          <a class="btn" href="evidence.html">Evidence Matrix</a>
          <a class="btn" href="career-kit/index.html">17-Track Career Kit</a>
          <a class="btn" href="https://mehtama1234.github.io/ai-market-intelligence-atlas/" target="_blank" rel="noopener noreferrer">Startup ATS Atlas ↗</a>
          <a class="btn" href="https://mehtama1234.github.io/fortune-1000-ai-jobs/" target="_blank" rel="noopener noreferrer">Fortune 1000 Audit ↗</a>
          <a class="btn" href="https://mehtama1234.github.io/all-market-ai-jobs/" target="_blank" rel="noopener noreferrer">All-Market Census ↗</a>
        </div>
      </div>
    </section>

    <nav class="tour-nav-bar" aria-label="Step Controls">
      <button id="prevStepBtn" class="btn" type="button" disabled>← Previous Step</button>
      <span id="tourStatusText" class="tour-status">Step 1 of 5 · ~18s elapsed of 90s</span>
      <button id="nextStepBtn" class="btn btn-primary" type="button">Next Step →</button>
    </nav>

    <footer>
      <span>AI Engineering Portfolio · 90-Second Recruiter &amp; Hiring Manager Guided Tour (<code>docs/tour.html</code>)</span>
      <span>Built with Python stdlib · Zero external CDNs · Keyboard ArrowLeft / ArrowRight enabled</span>
    </footer>
  </main>

  <script>
    (() => {{
      const THEME_KEY = "portfolio_docs_hub_theme";
      const TOTAL_STEPS = 5;
      let currentStep = 1;

      const themeToggle = document.getElementById("themeToggle");
      const viewAllToggle = document.getElementById("viewAllToggle");
      const prevBtn = document.getElementById("prevStepBtn");
      const nextBtn = document.getElementById("nextStepBtn");
      const statusText = document.getElementById("tourStatusText");
      const progressBar = document.getElementById("tourProgressBar");
      const progressFill = document.getElementById("tourProgressFill");
      const tabs = Array.from(document.querySelectorAll(".step-tab"));
      const panels = Array.from(document.querySelectorAll(".step-panel"));

      function applyTheme(theme) {{
        document.documentElement.setAttribute("data-theme", theme);
        themeToggle.textContent = theme === "dark" ? "Light Mode" : "Dark Mode";
        try {{ localStorage.setItem(THEME_KEY, theme); }} catch (_) {{}}
      }}
      applyTheme(localStorage.getItem(THEME_KEY) || "dark");
      themeToggle.addEventListener("click", () => {{
        const cur = document.documentElement.getAttribute("data-theme") || "dark";
        applyTheme(cur === "dark" ? "light" : "dark");
      }});

      function setStep(step, updateHash = true) {{
        const clamped = Math.max(1, Math.min(TOTAL_STEPS, step));
        currentStep = clamped;
        document.body.classList.remove("show-all");
        viewAllToggle.textContent = "Show All Steps";

        tabs.forEach((tab) => {{
          const isActive = Number(tab.dataset.step) === clamped;
          tab.classList.toggle("active", isActive);
          tab.setAttribute("aria-selected", String(isActive));
        }});

        panels.forEach((panel) => {{
          const isActive = Number(panel.dataset.stepPanel) === clamped;
          panel.classList.toggle("active", isActive);
        }});

        const pct = (clamped / TOTAL_STEPS) * 100;
        progressFill.style.width = pct + "%";
        progressBar.setAttribute("aria-valuenow", String(clamped));

        prevBtn.disabled = clamped === 1;
        nextBtn.textContent = clamped === TOTAL_STEPS ? "Restart Tour ↺" : "Next Step →";
        statusText.textContent = `Step ${{clamped}} of ${{TOTAL_STEPS}} · ~${{clamped * 18}}s of 90s`;

        if (updateHash) {{
          try {{ history.replaceState(null, "", `#step-${{clamped}}`); }} catch (_) {{}}
        }}
      }}

      tabs.forEach((tab) => {{
        tab.addEventListener("click", () => setStep(Number(tab.dataset.step)));
      }});

      prevBtn.addEventListener("click", () => setStep(currentStep - 1));
      nextBtn.addEventListener("click", () => {{
        if (currentStep === TOTAL_STEPS) {{
          setStep(1);
        }} else {{
          setStep(currentStep + 1);
        }}
      }});

      viewAllToggle.addEventListener("click", () => {{
        const showingAll = document.body.classList.toggle("show-all");
        viewAllToggle.textContent = showingAll ? "Guided Mode" : "Show All Steps";
      }});

      document.addEventListener("keydown", (event) => {{
        const tag = (event.target && event.target.tagName || "").toLowerCase();
        if (tag === "input" || tag === "textarea" || tag === "select") return;
        if (event.key === "ArrowRight") {{
          event.preventDefault();
          if (currentStep < TOTAL_STEPS) setStep(currentStep + 1);
        }} else if (event.key === "ArrowLeft") {{
          event.preventDefault();
          if (currentStep > 1) setStep(currentStep - 1);
        }}
      }});

      document.querySelectorAll(".copy-btn").forEach((btn) => {{
        btn.addEventListener("click", async () => {{
          const targetId = btn.getAttribute("data-copy-target");
          const codeEl = targetId ? document.getElementById(targetId) : null;
          if (!codeEl) return;
          const text = codeEl.textContent || "";
          try {{
            await navigator.clipboard.writeText(text);
            const orig = btn.textContent;
            btn.textContent = "Copied!";
            setTimeout(() => {{ btn.textContent = orig; }}, 1400);
          }} catch (_) {{
            btn.textContent = "Select & Copy";
            setTimeout(() => {{ btn.textContent = "Copy"; }}, 1400);
          }}
        }});
      }});

      const match = /^#step-([1-5])$/.exec(window.location.hash || "");
      setStep(match ? Number(match[1]) : 1, false);
    }})();
  </script>
</body>
</html>
"""


def main() -> None:
    html_doc = render_html()
    OUTPUT_HTML.write_text(html_doc, encoding="utf-8")
    print(f"Wrote {OUTPUT_HTML} ({len(html_doc):,} bytes) — 5-step 90-second guided tour.")


if __name__ == "__main__":
    main()
