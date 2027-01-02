#!/usr/bin/env python3
"""Build the zero-CDN, print-ready 1-Page Executive Portfolio Sheet.

Emits docs/executive-sheet.html in the Signal Desk Ink-and-Paper theme
(warm paper #f3ede2, card #faf6ee, ink #1f1b18, rust #9a4a22, zero green),
formatted with @media print to fit cleanly onto a single US Letter or A4 page.
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = REPO_ROOT / "docs" / "executive-sheet.html"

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

GREEN_DISALLOWED_PATTERNS: tuple[str, ...] = (
    r"#(?:0[0-9a-f][89a-f][0-9a-f][0-9a-f]{2}|[0-3][0-9a-f][a-f][0-9a-f][0-9a-f]{2})",
    r"#(?:34d399|10b981|059669|22c55e|16a34a|4ade80|86efac|15803d|166534|2e7d32|1b5e20|00ff00|008000)",
    r"\b(?:green|lime|emerald|forestgreen|seagreen|mediumseagreen|limegreen|lightgreen|darkgreen)\b",
)

CENSUS_SOURCES: list[dict[str, Any]] = [
    {
        "label": "Startup ATS Atlas",
        "postings": "21,328",
        "share": "89.26%",
        "coverage": "670 AI startups · 389 ATS boards (Wave 5)",
        "url": "https://mehtama1234.github.io/ai-market-intelligence-atlas/",
        "bar_pct": 89.26,
        "bar_var": "var(--rust)",
    },
    {
        "label": "All-Market AI Jobs",
        "postings": "1,362",
        "share": "5.70%",
        "coverage": "1,355 full JDs (99.5%) · 375 salaries (27.5%)",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/",
        "bar_pct": 8.0,
        "bar_var": "var(--ochre)",
    },
    {
        "label": "Fortune 1000 AI Jobs",
        "postings": "1,203",
        "share": "5.04%",
        "coverage": "1,043 full JDs (86.7%) · 307 salaries (25.5%) · 0 opaque sectors",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/",
        "bar_pct": 7.2,
        "bar_var": "var(--slate)",
    },
]

PROOF_REPOS: list[dict[str, Any]] = [
    {
        "num": "01",
        "slug": "ai-platform-mesh",
        "domain": "Multi-Tenant Control Plane & Runtime",
        "tracks": "JF04 · JF05 · JF11 · NE01 · NE05",
        "receipt": "24/24 gates · 41 ms p95 routing · hard HTTP 429 spend caps · SHA-256 Proof Receipts",
        "repo_url": "https://github.com/mehtama1234/ai-platform-mesh",
        "demo_url": "",
    },
    {
        "num": "02",
        "slug": "trustplane-firewall",
        "domain": "Runtime Prompt-Injection & Policy Shield",
        "tracks": "JF09 · JF02 · NE02 · NE05",
        "receipt": "41/42 adversarial probes blocked · 1 explicit logged bypass · 64/64 deterministic tests",
        "repo_url": "https://github.com/mehtama1234/trustplane-firewall",
        "demo_url": "",
    },
    {
        "num": "03",
        "slug": "inferlens-bench",
        "domain": "Inference Roofline & Failover Economics",
        "tracks": "JF05 · JF06 · JF07 · NE03",
        "receipt": "Prefill/decode roofline · analytical KV-cache sizing · multi-region cost per 1M tokens",
        "repo_url": "https://github.com/mehtama1234/inferlens-bench",
        "demo_url": "",
    },
    {
        "num": "04",
        "slug": "vericite-rag",
        "domain": "Citation-Verified Retrieval & Abstention",
        "tracks": "JF03 · JF10 · JF11 · NE02",
        "receipt": "Strict claim-to-source span check · deterministic abstention + human escalation queue",
        "repo_url": "https://github.com/mehtama1234/vericite-rag",
        "demo_url": "",
    },
    {
        "num": "05",
        "slug": "clinical-audit-workbench",
        "domain": "HIPAA Safe Harbor & 21 CFR Part 11",
        "tracks": "JF10 · JF09 · NE02",
        "receipt": "Safe Harbor identifier redaction · hash-chained tamper-evident audit exports (synthetic)",
        "repo_url": "https://github.com/mehtama1234/clinical-audit-workbench",
        "demo_url": "",
    },
    {
        "num": "06",
        "slug": "dataforge-align",
        "domain": "Preference Curation & Controlled DPO",
        "tracks": "JF01 · JF02 · JF03",
        "receipt": "DPO ablation: 81.25% -> 100.0% holdout accuracy (+18.75 pts) · 6x holdout loss drop",
        "repo_url": "https://github.com/mehtama1234/dataforge-align",
        "demo_url": "",
    },
    {
        "num": "07",
        "slug": "triton-kernel-lab",
        "domain": "Fused GPU Kernels & H100/B200 Roofline",
        "tracks": "JF06 · JF01 · JF05",
        "receipt": "Fused RMSNorm (2.5x HBM) · FlashAttention (33.0x HBM, err < 1e-12) · H100/B200 model",
        "repo_url": "https://github.com/mehtama1234/triton-kernel-lab",
        "demo_url": "https://mehtama1234.github.io/triton-kernel-lab/",
    },
    {
        "num": "08",
        "slug": "silicon-roofline-rtl",
        "domain": "SystemVerilog Systolic Array & 7nm Energy",
        "tracks": "JF07 · JF06 · NE03",
        "receipt": "4x4 INT8 RTL (mac_pe.sv, systolic_4x4.sv) · 0 bit mismatches · 7nm 11.9x WS energy",
        "repo_url": "https://github.com/mehtama1234/silicon-roofline-rtl",
        "demo_url": "https://mehtama1234.github.io/silicon-roofline-rtl/",
    },
    {
        "num": "09",
        "slug": "physai-safety-sim",
        "domain": "CBF Robotics Shield & ROS2 Telemetry",
        "tracks": "JF08 · NE05",
        "receipt": "Stopping-distance CBF: 100% (200/200) safety vs 35.85% (0.95^20) law · ROS2 JSONL",
        "repo_url": "https://github.com/mehtama1234/physai-safety-sim",
        "demo_url": "https://mehtama1234.github.io/physai-safety-sim/",
    },
]

LIVE_TOOLS: list[dict[str, str]] = [
    {
        "label": "Unified Portfolio Hub",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/index.html",
        "short": "mehtama1234.github.io/ai-engineering-portfolio/docs/index.html",
        "tag": "HUB",
    },
    {
        "label": "16-Slide Keynote PDF",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/00_state_of_production_ai_2026_keynote.pdf",
        "short": "mehtama1234.github.io/.../00_state_of_production_ai_2026_keynote.pdf",
        "tag": "PDF",
    },
    {
        "label": "90-Topic Taxonomy",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/taxonomy.html",
        "short": "mehtama1234.github.io/.../docs/keynotes/taxonomy.html",
        "tag": "MAP",
    },
    {
        "label": "17-Track Apply Center",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/apply.html",
        "short": "mehtama1234.github.io/.../docs/career-kit/apply.html",
        "tag": "17 TRACKS",
    },
    {
        "label": "1-Page Resume Builder",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/resume-builder.html",
        "short": "mehtama1234.github.io/.../docs/career-kit/resume-builder.html",
        "tag": "ATS",
    },
    {
        "label": "Application Tracker",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/tracker.html",
        "short": "mehtama1234.github.io/.../docs/career-kit/tracker.html",
        "tag": "PIPELINE",
    },
    {
        "label": "Fortune 1000 Hub & Trends",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/",
        "short": "mehtama1234.github.io/fortune-1000-ai-jobs/ (+ trends.html)",
        "tag": "F1000",
    },
    {
        "label": "All-Market Hub & Trends",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/",
        "short": "mehtama1234.github.io/all-market-ai-jobs/ (+ trends.html)",
        "tag": "MARKET",
    },
]


def render_executive_sheet_html() -> str:
    """Render docs/executive-sheet.html with Signal Desk Ink-and-Paper styling."""
    census_rows: list[str] = []
    for src in CENSUS_SOURCES:
        census_rows.append(
            f"""          <tr>
            <td><a href="{html.escape(src['url'])}" target="_blank" rel="noopener noreferrer"><strong>{html.escape(src['label'])}</strong></a></td>
            <td class="num"><strong>{html.escape(src['postings'])}</strong></td>
            <td class="num mono">{html.escape(src['share'])}</td>
            <td class="bar-cell">
              <div class="mini-track" aria-hidden="true"><div class="mini-fill" style="width: {src['bar_pct']:.2f}%; background: {src['bar_var']};"></div></div>
            </td>
            <td class="cov-cell">{html.escape(src['coverage'])}</td>
          </tr>"""
        )

    proof_cards: list[str] = []
    for repo in PROOF_REPOS:
        demo_badge = ""
        if repo["demo_url"]:
            demo_badge = (
                f' · <a class="demo-link" href="{html.escape(repo["demo_url"])}" '
                'target="_blank" rel="noopener noreferrer">Live Demo ↗</a>'
            )
        proof_cards.append(
            f"""        <article class="proof-card">
          <div class="proof-head">
            <span class="proof-num">{html.escape(repo['num'])}</span>
            <a class="proof-slug" href="{html.escape(repo['repo_url'])}" target="_blank" rel="noopener noreferrer">{html.escape(repo['slug'])}</a>
          </div>
          <div class="proof-domain">{html.escape(repo['domain'])}</div>
          <div class="proof-receipt">{html.escape(repo['receipt'])}</div>
          <div class="proof-foot">
            <span class="proof-tracks">{html.escape(repo['tracks'])}</span>{demo_badge}
          </div>
        </article>"""
        )

    tool_items: list[str] = []
    for item in LIVE_TOOLS:
        tool_items.append(
            f"""        <a class="tool-item" href="{html.escape(item['url'])}" target="_blank" rel="noopener noreferrer">
          <div class="tool-top">
            <span class="tool-label">{html.escape(item['label'])}</span>
            <span class="tool-tag">{html.escape(item['tag'])}</span>
          </div>
          <div class="tool-url">{html.escape(item['short'])}</div>
        </a>"""
        )

    return f"""<!DOCTYPE html>
<html lang="en" data-paper="letter">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>1-Page Executive Portfolio Sheet · AI Engineering Portfolio</title>
<style id="dynamicPageSize">
@page {{
  size: letter portrait;
  margin: 0.28in;
}}
</style>
<style>
  :root {{
    --paper: #f3ede2;
    --paper-card: #faf6ee;
    --paper-subtle: #ede4d5;
    --ink: #1f1b18;
    --ink-muted: #5a5149;
    --rule: #d6cbb9;
    --rust: #9a4a22;
    --rust-dark: #783717;
    --rust-tint: #f4e6dc;
    --ochre: #b07d2b;
    --slate: #475569;
    --font-serif: Georgia, "Iowan Old Style", "Palatino Linotype", "Book Antiqua", Palatino, serif;
    --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    --font-mono: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
  }}

  * {{ box-sizing: border-box; }}

  html, body {{
    margin: 0;
    padding: 0;
    background: var(--paper);
    color: var(--ink);
    font-family: var(--font-sans);
    -webkit-font-smoothing: antialiased;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}

  a {{
    color: var(--rust-dark);
    text-decoration: none;
  }}
  a:hover {{ text-decoration: underline; }}

  /* Screen-only control bar */
  .screen-toolbar {{
    position: sticky;
    top: 0;
    z-index: 30;
    background: var(--paper-card);
    border-bottom: 1px solid var(--rule);
    padding: 0.6rem 1.2rem;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
  }}

  .toolbar-left {{
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.6rem;
    font-size: 0.8rem;
  }}

  .toolbar-link {{
    display: inline-flex;
    align-items: center;
    padding: 0.3rem 0.65rem;
    border: 1px solid var(--rule);
    border-radius: 6px;
    background: var(--paper);
    color: var(--ink);
    font-weight: 600;
  }}
  .toolbar-link:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
    text-decoration: none;
  }}

  .toolbar-hint {{
    color: var(--ink-muted);
    font-family: var(--font-mono);
    font-size: 0.74rem;
  }}

  .toolbar-right {{
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.5rem;
  }}

  .size-toggle {{
    display: inline-flex;
    border: 1px solid var(--rule);
    border-radius: 6px;
    overflow: hidden;
    background: var(--paper);
  }}

  .size-btn {{
    appearance: none;
    border: 0;
    background: transparent;
    color: var(--ink-muted);
    font-family: var(--font-mono);
    font-size: 0.74rem;
    font-weight: 700;
    padding: 0.36rem 0.72rem;
    cursor: pointer;
  }}
  .size-btn[aria-pressed="true"] {{
    background: var(--ink);
    color: var(--paper-card);
  }}

  .print-btn {{
    appearance: none;
    border: 1px solid var(--rust-dark);
    background: var(--rust);
    color: var(--paper-card);
    font-family: var(--font-sans);
    font-size: 0.8rem;
    font-weight: 700;
    padding: 0.38rem 0.85rem;
    border-radius: 6px;
    cursor: pointer;
  }}
  .print-btn:hover {{ background: var(--rust-dark); }}

  /* Screen preview wrapper */
  .sheet-stage {{
    width: 100%;
    padding: 1.25rem 1rem 2rem;
    display: flex;
    justify-content: center;
  }}

  .sheet {{
    width: 8.5in;
    max-width: 100%;
    min-width: 0;
    background: var(--paper-card);
    border: 1px solid var(--rule);
    box-shadow: 0 10px 28px rgba(31, 27, 24, 0.1);
    padding: 0.32in 0.36in 0.28in;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}

  html[data-paper="a4"] .sheet {{
    width: 210mm;
    max-width: 100%;
  }}

  /* Masthead */
  .masthead {{
    border-bottom: 2px solid var(--ink);
    padding-bottom: 7px;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 12px;
  }}

  .masthead > div {{
    min-width: 0;
  }}

  .eyebrow {{
    font-family: var(--font-mono);
    font-size: 7.5pt;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--rust);
    margin-bottom: 2px;
  }}

  .masthead h1 {{
    margin: 0;
    font-family: var(--font-serif);
    font-size: 16.5pt;
    line-height: 1.12;
    letter-spacing: -0.015em;
    color: var(--ink);
  }}

  .masthead-sub {{
    margin-top: 2px;
    font-size: 8.2pt;
    color: var(--ink-muted);
  }}

  .masthead-meta {{
    text-align: right;
    font-family: var(--font-mono);
    font-size: 7.3pt;
    line-height: 1.45;
    color: var(--ink-muted);
    white-space: nowrap;
  }}
  .masthead-meta strong {{ color: var(--ink); }}

  /* KPI Strip */
  .kpi-strip {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 7px;
  }}

  .kpi-box {{
    min-width: 0;
    background: var(--paper);
    border: 1px solid var(--rule);
    border-top: 2px solid var(--rust);
    padding: 5px 8px;
  }}

  .kpi-num {{
    font-family: var(--font-serif);
    font-size: 13pt;
    font-weight: 700;
    line-height: 1.1;
    color: var(--ink);
  }}

  .kpi-label {{
    font-family: var(--font-mono);
    font-size: 6.7pt;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--rust-dark);
    margin-top: 1px;
  }}

  .kpi-note {{
    font-size: 7pt;
    color: var(--ink-muted);
    margin-top: 1px;
  }}

  /* Section Headings */
  .sec-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 4px 10px;
    border-bottom: 1px solid var(--rule);
    padding-bottom: 2px;
    margin-bottom: 5px;
  }}

  .sec-head h2 {{
    margin: 0;
    font-family: var(--font-serif);
    font-size: 9.8pt;
    letter-spacing: 0.01em;
    color: var(--ink);
  }}

  .sec-tag {{
    font-family: var(--font-mono);
    font-size: 6.8pt;
    color: var(--ink-muted);
    text-transform: uppercase;
    letter-spacing: 0.05em;
  }}

  /* Census Table */
  .table-scroll {{
    width: 100%;
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
  }}

  .census-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 7.7pt;
  }}

  .census-table th {{
    text-align: left;
    font-family: var(--font-mono);
    font-size: 6.7pt;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--ink-muted);
    border-bottom: 1px solid var(--rule);
    padding: 2px 4px 3px;
  }}

  .census-table td {{
    padding: 3px 4px;
    border-bottom: 1px solid var(--paper-subtle);
    vertical-align: middle;
  }}

  .census-table .num {{
    text-align: right;
    white-space: nowrap;
  }}

  .census-table .mono {{
    font-family: var(--font-mono);
    font-size: 7.2pt;
    color: var(--ink-muted);
  }}

  .bar-cell {{ width: 78px; }}
  .mini-track {{
    width: 100%;
    height: 6px;
    background: var(--paper-subtle);
    border: 1px solid var(--rule);
    overflow: hidden;
  }}
  .mini-fill {{ height: 100%; }}
  .cov-cell {{ color: var(--ink-muted); font-size: 7.3pt; }}

  .track-strip {{
    margin-top: 4px;
    background: var(--paper);
    border: 1px solid var(--rule);
    padding: 4px 7px;
    font-size: 7.2pt;
    line-height: 1.35;
    color: var(--ink-muted);
  }}
  .track-strip strong {{ color: var(--ink); }}

  /* 3x3 Proof Receipt Grid */
  .proof-grid {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
  }}

  .proof-card {{
    min-width: 0;
    background: var(--paper);
    border: 1px solid var(--rule);
    padding: 5px 7px;
    display: flex;
    flex-direction: column;
    gap: 2px;
    break-inside: avoid;
  }}

  .proof-head {{
    display: flex;
    align-items: baseline;
    gap: 5px;
    min-width: 0;
  }}

  .proof-num {{
    font-family: var(--font-mono);
    font-size: 6.8pt;
    font-weight: 700;
    color: var(--paper-card);
    background: var(--rust);
    padding: 0.5px 4px;
    border-radius: 2px;
    flex-shrink: 0;
  }}

  .proof-slug {{
    font-family: var(--font-mono);
    font-size: 7.8pt;
    font-weight: 700;
    color: var(--ink);
    overflow-wrap: anywhere;
  }}

  .proof-domain {{
    font-size: 7.2pt;
    font-weight: 600;
    color: var(--rust-dark);
    line-height: 1.2;
  }}

  .proof-receipt {{
    font-size: 6.95pt;
    line-height: 1.28;
    color: var(--ink);
  }}

  .proof-foot {{
    margin-top: auto;
    padding-top: 2px;
    border-top: 1px dotted var(--rule);
    font-family: var(--font-mono);
    font-size: 6.4pt;
    color: var(--ink-muted);
  }}

  .demo-link {{
    color: var(--rust);
    font-weight: 700;
  }}

  /* Live Tools Grid */
  .tools-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 5px;
  }}

  .tool-item {{
    display: block;
    min-width: 0;
    max-width: 100%;
    overflow: hidden;
    background: var(--paper);
    border: 1px solid var(--rule);
    padding: 4px 6px;
    color: var(--ink);
    break-inside: avoid;
  }}
  .tool-item:hover {{
    border-color: var(--rust);
    text-decoration: none;
  }}

  .tool-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 4px;
    min-width: 0;
  }}

  .tool-label {{
    font-size: 7.3pt;
    font-weight: 700;
    color: var(--ink);
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }}

  .tool-tag {{
    font-family: var(--font-mono);
    font-size: 5.9pt;
    font-weight: 700;
    color: var(--rust-dark);
    background: var(--rust-tint);
    border: 1px solid var(--rule);
    padding: 0 3px;
    white-space: nowrap;
    flex-shrink: 0;
  }}

  .tool-url {{
    margin-top: 1px;
    font-family: var(--font-mono);
    font-size: 6pt;
    color: var(--ink-muted);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    max-width: 100%;
  }}

  /* Explicit 2-line Boundary Footer */
  .boundary-footer {{
    border-top: 1.5px solid var(--ink);
    background: var(--rust-tint);
    border-left: 3px solid var(--rust);
    padding: 5px 8px;
    font-size: 6.9pt;
    line-height: 1.32;
    color: var(--ink);
    break-inside: avoid;
  }}

  .boundary-footer strong {{
    font-family: var(--font-mono);
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--rust-dark);
  }}

  @media (max-width: 780px) {{
    .sheet-stage {{ padding: 0.75rem 0.5rem 1.25rem; }}
    .sheet {{ padding: 14px; }}
    .masthead {{ flex-direction: column; align-items: flex-start; }}
    .masthead-meta {{ text-align: left; white-space: normal; overflow-wrap: anywhere; }}
    .kpi-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .proof-grid {{ grid-template-columns: minmax(0, 1fr); }}
    .tools-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  }}

  @media (max-width: 480px) {{
    .tools-grid {{ grid-template-columns: minmax(0, 1fr); }}
  }}

  @media print {{
    html, body {{
      background: #ffffff;
    }}
    .screen-toolbar {{
      display: none !important;
    }}
    .sheet-stage {{
      padding: 0 !important;
      display: block !important;
    }}
    .table-scroll {{
      overflow: visible !important;
    }}
    .sheet {{
      width: 100% !important;
      max-width: 100% !important;
      border: 0 !important;
      box-shadow: none !important;
      padding: 0 !important;
      background: var(--paper-card) !important;
      gap: 8px !important;
    }}
    a {{
      color: var(--ink);
      text-decoration: none;
    }}
  }}
</style>
</head>
<body>
  <header class="screen-toolbar" aria-label="Executive Sheet Print Controls">
    <div class="toolbar-left">
      <a class="toolbar-link" href="index.html">← Portfolio Hub</a>
      <a class="toolbar-link" href="proofs.html">9-Repo Proofs</a>
      <a class="toolbar-link" href="ecosystem-status.html">Ecosystem Status</a>
      <span class="toolbar-hint">Zero-CDN · Print-Ready 1-Page Executive Sheet</span>
    </div>
    <div class="toolbar-right">
      <div class="size-toggle" role="group" aria-label="Paper Size">
        <button id="btnLetter" class="size-btn" type="button" aria-pressed="true">US Letter</button>
        <button id="btnA4" class="size-btn" type="button" aria-pressed="false">A4</button>
      </div>
      <a class="toolbar-link" href="EXECUTIVE_PORTFOLIO_SHEET_2027.pdf" download>Download Pre-Built PDF</a>
      <button id="btnPrint" class="print-btn" type="button">Print / Save 1-Page PDF</button>
    </div>
  </header>

  <main class="sheet-stage">
    <article class="sheet" aria-label="1-Page Executive Portfolio Sheet">
      <header class="masthead">
        <div>
          <div class="eyebrow">Signal Desk · 1-Page Executive Portfolio Sheet · Zero-CDN Verified</div>
          <h1>AI Engineering Portfolio — Empirical Market Census &amp; 9-Repo Proof Suite</h1>
          <div class="masthead-sub">Production AI systems, live market census, and 17-track role conversion playbooks built as deterministic, inspectable artifacts.</div>
        </div>
        <div class="masthead-meta">
          <div><strong>GitHub:</strong> github.com/mehtama1234</div>
          <div><strong>Hub:</strong> mehtama1234.github.io/ai-engineering-portfolio/</div>
          <div><strong>Scope:</strong> 23,893 Postings · 9 Proof Repos · 17 Tracks</div>
        </div>
      </header>

      <section class="kpi-strip" aria-label="Headline Metrics">
        <div class="kpi-box">
          <div class="kpi-num">23,893</div>
          <div class="kpi-label">Live Verified Postings</div>
          <div class="kpi-note">Startup ATS + F1000 + All-Market</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-num">9 Repos</div>
          <div class="kpi-label">CI-Verified Proof Systems</div>
          <div class="kpi-note">3 with live interactive Pages demos</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-num">17 Tracks</div>
          <div class="kpi-label">12 JF + 5 NE Coverage</div>
          <div class="kpi-note">51 timed drills · 90-topic taxonomy</div>
        </div>
        <div class="kpi-box">
          <div class="kpi-num">0 Opaque</div>
          <div class="kpi-label">F1000 Sector Coverage</div>
          <div class="kpi-note">1,000 audited enterprises · 21 sectors</div>
        </div>
      </section>

      <section aria-label="Empirical Live Market Census">
        <div class="sec-head">
          <h2>A. Empirical Live Market Census &amp; 17-Track Coverage</h2>
          <span class="sec-tag">3 Public-ATS Hubs · 23,893 Live Postings</span>
        </div>
        <div class="table-scroll">
        <table class="census-table">
          <thead>
            <tr>
              <th>Market Intelligence Hub</th>
              <th class="num">Postings</th>
              <th class="num">Share</th>
              <th>Weight</th>
              <th>Verified Coverage &amp; Disclosure Depth</th>
            </tr>
          </thead>
          <tbody>
{chr(10).join(census_rows)}
          </tbody>
        </table>
        </div>
        <div class="track-strip">
          <strong>17-Track Taxonomy Coverage:</strong>
          <strong>12 Technical (JF01–JF12)</strong> — Post-Training/Alignment, AI Eval &amp; Red-Teaming, RAG &amp; Retrieval, Agentic Platforms, Inference &amp; Serving, GPU Kernels/Triton, AI Silicon/RTL, Physical AI/Robotics, AI Security/Firewall, Regulated/Clinical AI, Forward-Deployed Engineering, Coding Agents ·
          <strong>5 Executive &amp; Public Sector (NE01–NE05)</strong> — AI Platform Strategy, Legal/Governance, AI FinOps, Enterprise Transformation, Sovereign/Public Sector AI.
        </div>
      </section>

      <section aria-label="Standalone CI-Verified Proof Repositories">
        <div class="sec-head">
          <h2>B. 9 Standalone CI-Verified Proof Repositories</h2>
          <span class="sec-tag">3×3 Receipt Grid · Reproducible Local Tests</span>
        </div>
        <div class="proof-grid">
{chr(10).join(proof_cards)}
        </div>
      </section>

      <section aria-label="Live Interactive Tools and Links">
        <div class="sec-head">
          <h2>C. Live Interactive Tools, Keynote Exports &amp; Market Hubs</h2>
          <span class="sec-tag">Zero-CDN Static HTML · Direct GitHub Pages URLs</span>
        </div>
        <div class="tools-grid">
{chr(10).join(tool_items)}
        </div>
      </section>

      <footer class="boundary-footer" aria-label="Scope Boundary">
        <strong>What This Does Not Show:</strong>
        Census totals (23,893 live postings across Startup ATS, Fortune 1000, and All-Market) reflect point-in-time public ATS snapshots and do not claim exhaustive private headcount, unlisted executive searches, or real-time job availability.
        Proof repo receipts execute deterministic CI checks and synthetic/analytical fixtures (including HIPAA Safe Harbor, GPU roofline, 4×4 RTL, and CBF robotics replay) rather than customer PHI, proprietary model weights, or live multi-node H100 cluster telemetry.
      </footer>
    </article>
  </main>

<script>
(function () {{
  var root = document.documentElement;
  var styleEl = document.getElementById("dynamicPageSize");
  var btnLetter = document.getElementById("btnLetter");
  var btnA4 = document.getElementById("btnA4");
  var btnPrint = document.getElementById("btnPrint");

  function setPaper(mode) {{
    var isA4 = mode === "a4";
    root.setAttribute("data-paper", isA4 ? "a4" : "letter");
    btnLetter.setAttribute("aria-pressed", isA4 ? "false" : "true");
    btnA4.setAttribute("aria-pressed", isA4 ? "true" : "false");
    styleEl.textContent = isA4
      ? "@page {{ size: A4 portrait; margin: 7mm; }}"
      : "@page {{ size: letter portrait; margin: 0.28in; }}";
  }}

  btnLetter.addEventListener("click", function () {{ setPaper("letter"); }});
  btnA4.addEventListener("click", function () {{ setPaper("a4"); }});
  btnPrint.addEventListener("click", function () {{ window.print(); }});
}})();
</script>
</body>
</html>
"""


def validate_output(html_text: str) -> list[str]:
    """Validate zero-CDN, zero-cliche, zero-green, LF-only, and boundary invariants."""
    errors: list[str] = []
    if "\r\n" in html_text:
        errors.append("CRLF line endings detected in rendered HTML")

    lower = html_text.lower()
    for cliche in BANNED_CLICHES:
        if cliche in lower:
            errors.append(f"Banned cliche detected: {cliche}")

    for pat in EXTERNAL_CDN_PATTERNS:
        if re.search(pat, html_text, flags=re.IGNORECASE):
            errors.append(f"External CDN pattern matched: {pat}")

    for pat in GREEN_DISALLOWED_PATTERNS:
        if re.search(pat, html_text, flags=re.IGNORECASE):
            errors.append(f"Disallowed green color pattern matched: {pat}")

    if "what this does not show" not in lower:
        errors.append("Missing explicit 'What This Does Not Show' boundary")

    return errors


def main() -> int:
    rendered = render_executive_sheet_html()
    errors = validate_output(rendered)
    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(rendered)

    print(
        f"[OK] Wrote {OUTPUT_PATH.relative_to(REPO_ROOT)} "
        f"({len(rendered.encode('utf-8')):,} bytes, LF-only, zero-CDN, zero-green)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
