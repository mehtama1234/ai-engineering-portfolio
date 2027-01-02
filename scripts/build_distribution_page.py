#!/usr/bin/env python3
"""Build zero-CDN Signal Desk Launch & Distribution Studio at docs/keynotes/distribution.html.

Reads canonical copy from docs/keynotes/DISTRIBUTION_KIT.md and generates a
self-contained, local-first, zero-CDN HTML studio in the Signal Desk
Ink-and-Paper theme (warm paper #f3ede2, card #faf6ee, ink #1f1b18, rust #9a4a22,
zero green, strict LF line endings).
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
KIT_MD_PATH = REPO_ROOT / "docs" / "keynotes" / "DISTRIBUTION_KIT.md"
OUT_HTML_PATH = REPO_ROOT / "docs" / "keynotes" / "distribution.html"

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
    r"https?://cdn\.",
    r"https?://unpkg\.com",
    r"https?://cdn\.jsdelivr\.net",
    r"https?://cdnjs\.cloudflare\.com",
    r"https?://fonts\.googleapis\.com",
    r"https?://fonts\.gstatic\.com",
    r"<script[^>]+src=",
    r"<link[^>]+rel=[\"']stylesheet[\"'][^>]+href=[\"']https?://",
)

GREEN_DISALLOWED_PATTERNS: tuple[str, ...] = (
    r"#(?:0[0-9a-f][89a-f][0-9a-f][0-9a-f]{2}|[0-3][0-9a-f][a-f][0-9a-f][0-9a-f]{2})",
    r"#(?:34d399|10b981|059669|22c55e|16a34a|4ade80|86efac|15803d|166534|2e7d32|1b5e20|00ff00|008000)",
    r"\b(?:green|lime|emerald|forestgreen|seagreen|mediumseagreen|limegreen|lightgreen|darkgreen)\b",
)


PROOF_REPOS: list[dict[str, Any]] = [
    {
        "num": "01",
        "name": "ai-platform-mesh",
        "url": "https://github.com/mehtama1234/ai-platform-mesh",
        "demo_url": "https://mehtama1234.github.io/ai-platform-mesh/",
        "tracks": ["JF04", "JF05", "JF11", "JF12", "NE01", "NE05"],
        "receipt": "24/24 pre-release gates, 41 ms p95 control-plane latency, hard tenant spend caps (HTTP 429), 3-role human sign-off, SHA-256 Proof Receipts.",
    },
    {
        "num": "02",
        "name": "trustplane-firewall",
        "url": "https://github.com/mehtama1234/trustplane-firewall",
        "demo_url": "https://mehtama1234.github.io/trustplane-firewall/",
        "tracks": ["JF09", "JF04", "NE02", "NE05"],
        "receipt": "Runtime prompt-injection firewall blocking 41/42 adversarial probes while explicitly logging its 1 known bypass case (64/64 tests).",
    },
    {
        "num": "03",
        "name": "inferlens-bench",
        "url": "https://github.com/mehtama1234/inferlens-bench",
        "demo_url": "https://mehtama1234.github.io/inferlens-bench/",
        "tracks": ["JF05", "JF06", "NE03"],
        "receipt": "Analytical roofline, KV-cache memory pressure, and multi-region failover capacity/FinOps sizing.",
    },
    {
        "num": "04",
        "name": "vericite-rag",
        "url": "https://github.com/mehtama1234/vericite-rag",
        "demo_url": "https://mehtama1234.github.io/vericite-rag/",
        "tracks": ["JF03", "JF10", "JF11", "NE02"],
        "receipt": "Citation-verified grounded RAG with deterministic ABSTAIN_ESCALATE behavior when evidence is incomplete.",
    },
    {
        "num": "05",
        "name": "clinical-audit-workbench",
        "url": "https://github.com/mehtama1234/clinical-audit-workbench",
        "demo_url": "https://mehtama1234.github.io/clinical-audit-workbench/",
        "tracks": ["JF10", "JF09", "NE02"],
        "receipt": "Deterministic HIPAA Safe Harbor PHI de-identification and 21 CFR Part 11 tamper-evident audit exports.",
    },
    {
        "num": "06",
        "name": "dataforge-align",
        "url": "https://github.com/mehtama1234/dataforge-align",
        "demo_url": "https://mehtama1234.github.io/dataforge-align/",
        "tracks": ["JF01", "JF02"],
        "receipt": "Controlled DPO preference-curation sweep: +18.75-point holdout accuracy recovery and 6x lower holdout loss.",
    },
    {
        "num": "07",
        "name": "triton-kernel-lab",
        "url": "https://github.com/mehtama1234/triton-kernel-lab",
        "demo_url": "https://mehtama1234.github.io/triton-kernel-lab/",
        "tracks": ["JF06", "JF01", "JF07", "NE03"],
        "receipt": "@triton.jit fused RMSNorm (2.5x HBM reduction), SRAM-tiled online-softmax FlashAttention (33.0x HBM reduction, max_abs_err < 1e-12), H100/B200 roofline.",
    },
    {
        "num": "08",
        "name": "silicon-roofline-rtl",
        "url": "https://github.com/mehtama1234/silicon-roofline-rtl",
        "demo_url": "https://mehtama1234.github.io/silicon-roofline-rtl/",
        "tracks": ["JF07", "JF06", "NE03"],
        "receipt": "Synthesizable SystemVerilog INT8 weight-stationary MAC PE and 4x4 systolic array, bit-exact cycle-accurate verifier, 7nm energy balance (11.9x SRAM reuse savings).",
    },
    {
        "num": "09",
        "name": "physai-safety-sim",
        "url": "https://github.com/mehtama1234/physai-safety-sim",
        "demo_url": "https://mehtama1234.github.io/physai-safety-sim/",
        "tracks": ["JF08", "NE05"],
        "receipt": "Deterministic stopping-distance Control Barrier Function (CBF) shield achieving 100.0% (200/200) episode safety satisfaction + ROS2-compatible JSONL telemetry.",
    },
]

LIVE_HUB_URLS: list[dict[str, str]] = [
    # Portfolio, Keynotes & Career Kit (15)
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "Unified Portfolio Hub (docs/index.html)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/index.html",
        "note": "Primary entry point across 17 career playbooks, 3 market hubs, and 9 proof repos.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "Editorial Signal Desk Site (site/)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/",
        "note": "Compiled editorial flagship site and interactive Signal Desk workbench.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "16-Slide Flagship Master Keynote (HTML)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/00_state_of_production_ai_2026_keynote.html",
        "note": "Interactive zero-CDN flagship executive keynote deck.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "16-Slide Flagship Master Keynote (Print PDF)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/00_state_of_production_ai_2026_keynote.pdf",
        "note": "Carousel-ready print PDF export of the Master Keynote.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "136-Slide Keynote Library",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/index.html",
        "note": "Full index of all 11 decks (136 slides) and deep-dive monographs.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "90-Topic Interactive Taxonomy (taxonomy.html)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/taxonomy.html",
        "note": "10 Trends -> 30 Sub-Trends -> 90 Sub-Sub-Trends explorer.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "Launch & Distribution Studio (distribution.html)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/distribution.html",
        "note": "This interactive launch studio: LinkedIn post, outreach personalizer, outline, and URL bank.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "9-Repo Engineering Proofs Showcase (proofs.html)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/proofs.html",
        "note": "Filterable showcase of all 9 standalone public proof repos and verified CI receipts.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "Live Ecosystem Map & Receipt (ecosystem-status.html)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/ecosystem-status.html",
        "note": "Deterministic audit of all local HTML pages, census breakdown, and SQLite SHA-256 receipt.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "1-Page Executive Sheet (executive-sheet.html)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/executive-sheet.html",
        "note": "Print-ready 1-page Letter/A4 executive summary of 23,893 postings, 17 tracks, and 9 proof repos.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "Unified Ecosystem Search (search.html)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/search.html",
        "note": "Zero-CDN instant search across live hubs, 9 proof repos, 17 tracks, 12 F1000 accounts, and 12 interview packs.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "17-Track Career Command Center (51 Drills)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/index.html",
        "note": "60-second role matcher, 17 conversion playbooks, and 51 timed 45-minute drills.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "17-Track Ready-to-Apply Command Center (apply.html)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/apply.html",
        "note": "Ready-to-apply outreach packets, hiring-manager notes, and proof checklists.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "1-Page Track-Tailored Resume Builder (resume-builder.html)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/resume-builder.html",
        "note": "ATS-ready 1-page resume composer with print-to-PDF and JSON export.",
    },
    {
        "group": "portfolio",
        "group_label": "Portfolio & Career Kit",
        "title": "Application & Outreach Pipeline Tracker (tracker.html)",
        "url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/tracker.html",
        "note": "Local-first pipeline tracker pre-seeded with F1000 target enterprises and stages.",
    },
    # Fortune 1000 Hub (6)
    {
        "group": "f1000",
        "group_label": "Fortune 1000 Hub",
        "title": "Fortune 1000 AI Jobs Dashboard (1,000/1,000 Live)",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/",
        "note": "1,203 live AI roles across 264 hiring enterprises, 1,000 audited companies, 0 opaque sectors.",
    },
    {
        "group": "f1000",
        "group_label": "Fortune 1000 Hub",
        "title": "F1000 12 Flagship Target Briefs (target-briefs.html)",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/target-briefs.html",
        "note": "Deep-dive enterprise target briefs mapping open AI roles, stack signals, and outreach angles.",
    },
    {
        "group": "f1000",
        "group_label": "Fortune 1000 Hub",
        "title": "F1000 21-Sector Matrix (sectors.html)",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/sectors.html",
        "note": "Cross-sector breakdown of Fortune 1000 AI demand, JD coverage, and disclosed base bands.",
    },
    {
        "group": "f1000",
        "group_label": "Fortune 1000 Hub",
        "title": "F1000 Company Lookup (company-lookup.html)",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/company-lookup.html",
        "note": "Instant lookup across all 1,000 audited Fortune 1000 enterprises and public ATS feeds.",
    },
    {
        "group": "f1000",
        "group_label": "Fortune 1000 Hub",
        "title": "F1000 Hiring Trends (trends.html)",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/trends.html",
        "note": "Longitudinal Fortune 1000 AI hiring velocity, sector shifts, and salary disclosure trends.",
    },
    {
        "group": "f1000",
        "group_label": "Fortune 1000 Hub",
        "title": "F1000 Open Data & Feeds (open-data.html)",
        "url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/open-data.html",
        "note": "Downloadable JSON/CSV datasets, field schemas, and SHA-256 checksums for the F1000 census.",
    },
    # All-Market & Startup Hubs (8)
    {
        "group": "allmarket",
        "group_label": "All-Market & Startup Hubs",
        "title": "All-Market AI Jobs Atlas (17 Profiles)",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/",
        "note": "1,362 deduplicated AI roles across 873 open-market employers (99.49% full JD coverage).",
    },
    {
        "group": "allmarket",
        "group_label": "All-Market & Startup Hubs",
        "title": "12-Track Live JD-Backed Interview Packs (interviews.html)",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/interviews.html",
        "note": "Interactive 12-track AI engineering interview packs and grading rubrics.",
    },
    {
        "group": "allmarket",
        "group_label": "All-Market & Startup Hubs",
        "title": "All-Market Compensation Benchmark (comp-benchmark.html)",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/comp-benchmark.html",
        "note": "Zero-CDN salary and offer benchmark calculator anchored to disclosed base ranges.",
    },
    {
        "group": "allmarket",
        "group_label": "All-Market & Startup Hubs",
        "title": "All-Market Skills Matrix (skills.html)",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/skills.html",
        "note": "Empirical co-occurrence and frequency matrix of production AI skills across full JDs.",
    },
    {
        "group": "allmarket",
        "group_label": "All-Market & Startup Hubs",
        "title": "All-Market Role Matcher (matcher.html)",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/matcher.html",
        "note": "Interactive role-matching tool scoring open-market AI requisitions against candidate skills.",
    },
    {
        "group": "allmarket",
        "group_label": "All-Market & Startup Hubs",
        "title": "All-Market Hiring Trends (trends.html)",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/trends.html",
        "note": "Longitudinal All-Market AI demand trends, track growth, and compensation movement.",
    },
    {
        "group": "allmarket",
        "group_label": "All-Market & Startup Hubs",
        "title": "All-Market Open Data & Feeds (open-data.html)",
        "url": "https://mehtama1234.github.io/all-market-ai-jobs/open-data.html",
        "note": "Downloadable JSON/CSV datasets, track rollups, and SHA-256 checksums for the All-Market census.",
    },
    {
        "group": "allmarket",
        "group_label": "All-Market & Startup Hubs",
        "title": "Startup ATS Universe & Market Intelligence Atlas",
        "url": "https://mehtama1234.github.io/ai-market-intelligence-atlas/",
        "note": "21,328 Wave 5 live postings across 670 AI startups, 389 ATS boards, 140 dossiers, and 180 patents.",
    },
    # 9 Interactive Proof-Repo GitHub Pages Demos (9)
    {
        "group": "demos",
        "group_label": "9 Interactive Proof Demos",
        "title": "01. AI Platform Mesh — Live Control-Plane Demo",
        "url": "https://mehtama1234.github.io/ai-platform-mesh/",
        "note": "Interactive multi-tenant control plane, 24/24 gates, 41 ms p95 routing, HTTP 429 spend caps, and SHA-256 Proof Receipts.",
    },
    {
        "group": "demos",
        "group_label": "9 Interactive Proof Demos",
        "title": "02. TrustPlane Firewall — Live Prompt-Injection Shield",
        "url": "https://mehtama1234.github.io/trustplane-firewall/",
        "note": "Interactive runtime firewall blocking 41/42 adversarial probes with 1 explicit logged bypass (64/64 tests).",
    },
    {
        "group": "demos",
        "group_label": "9 Interactive Proof Demos",
        "title": "03. InferLens Bench — Live Roofline & KV-Cache Sizing",
        "url": "https://mehtama1234.github.io/inferlens-bench/",
        "note": "Interactive prefill/decode roofline, KV-cache memory pressure, and multi-region failover FinOps sizing.",
    },
    {
        "group": "demos",
        "group_label": "9 Interactive Proof Demos",
        "title": "04. VeriCite RAG — Live Grounded Citation & Abstention Demo",
        "url": "https://mehtama1234.github.io/vericite-rag/",
        "note": "Interactive claim-to-source span verification with deterministic ABSTAIN_ESCALATE human review queue.",
    },
    {
        "group": "demos",
        "group_label": "9 Interactive Proof Demos",
        "title": "05. Clinical Audit Workbench — Live HIPAA & 21 CFR Part 11 Demo",
        "url": "https://mehtama1234.github.io/clinical-audit-workbench/",
        "note": "Interactive HIPAA Safe Harbor PHI redaction and 21 CFR Part 11 tamper-evident audit export verifier.",
    },
    {
        "group": "demos",
        "group_label": "9 Interactive Proof Demos",
        "title": "06. DataForge Align — Live DPO Preference-Curation Sweep",
        "url": "https://mehtama1234.github.io/dataforge-align/",
        "note": "Interactive DPO ablation showing +18.75-point holdout accuracy recovery and 6x lower holdout loss.",
    },
    {
        "group": "demos",
        "group_label": "9 Interactive Proof Demos",
        "title": "07. Triton Kernel Lab — Live H100/B200 GPU Roofline Demo",
        "url": "https://mehtama1234.github.io/triton-kernel-lab/",
        "note": "Interactive fused RMSNorm (2.5x HBM) and SRAM-tiled FlashAttention (33.0x HBM, max_abs_err < 1e-12) explorer.",
    },
    {
        "group": "demos",
        "group_label": "9 Interactive Proof Demos",
        "title": "08. Silicon Roofline RTL — Live 4x4 INT8 Systolic Array Demo",
        "url": "https://mehtama1234.github.io/silicon-roofline-rtl/",
        "note": "Interactive cycle-accurate 4x4 INT8 systolic array visualizer and 7nm 11.9x weight-stationary energy model.",
    },
    {
        "group": "demos",
        "group_label": "9 Interactive Proof Demos",
        "title": "09. PhysAI Safety Sim — Live CBF Robotics Safety Replay",
        "url": "https://mehtama1234.github.io/physai-safety-sim/",
        "note": "Interactive stopping-distance Control Barrier Function shield (200/200 safe episodes) vs compounding failure law.",
    },
]


def _extract_section(md_text: str, heading_prefix: str) -> str:
    """Return text between `heading_prefix` and the next `## ` heading."""
    lines = md_text.splitlines()
    start_idx: int | None = None
    for i, line in enumerate(lines):
        if line.startswith(heading_prefix):
            start_idx = i + 1
            break
    if start_idx is None:
        raise ValueError(f"Could not find section starting with {heading_prefix!r}")
    end_idx = len(lines)
    for i in range(start_idx, len(lines)):
        if lines[i].startswith("## "):
            end_idx = i
            break
    return "\n".join(lines[start_idx:end_idx]).strip()


def _strip_md_inline(text: str) -> str:
    """Convert light Markdown bold/italic/code into clean plain text for LinkedIn/email."""
    out = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    out = re.sub(r"\*([^*]+)\*", r"\1", out)
    out = re.sub(r"`([^`]+)`", r"\1", out)
    return out


def parse_distribution_kit(md_path: Path = KIT_MD_PATH) -> dict[str, Any]:
    """Parse LinkedIn post, Substack outline, 4 outreach templates, and boundaries."""
    raw = md_path.read_text(encoding="utf-8")

    # 1. LinkedIn Launch Post
    sec1 = _extract_section(raw, "## 1. LinkedIn Launch Post")
    quote_lines: list[str] = []
    for line in sec1.splitlines():
        if line.startswith(">"):
            content = line[1:]
            if content.startswith(" "):
                content = content[1:]
            quote_lines.append(_strip_md_inline(content))
    linkedin_post = "\n".join(quote_lines).strip()
    if not linkedin_post:
        raise ValueError("Parsed empty LinkedIn post from DISTRIBUTION_KIT.md")

    # 2. Substack / Medium Long-Form Launch Outline
    sec2 = _extract_section(raw, "## 2. Substack / Medium Long-Form Launch Outline")
    outline_lines = [ln for ln in sec2.splitlines() if ln.strip().startswith("- ")]
    if not outline_lines:
        raise ValueError("Parsed empty Substack outline from DISTRIBUTION_KIT.md")
    substack_markdown = (
        "# Substack / Medium Long-Form Launch Outline\n\n" + "\n".join(outline_lines)
    )
    outline_items: list[dict[str, str]] = []
    for ln in outline_lines:
        m = re.match(r"^-\s+\*\*([^*]+)\*\*\s*(.*)$", ln.strip())
        if m:
            outline_items.append({"label": m.group(1).rstrip(":"), "body_md": m.group(2)})
        else:
            outline_items.append({"label": "Item", "body_md": ln.strip()[2:]})

    # 3. Four 3-Sentence Hiring-Manager / Executive Outreach Templates
    sec3 = _extract_section(raw, "## 3. Four 3-Sentence Hiring-Manager")
    template_blocks = re.split(r"(?m)^###\s+", sec3)
    templates: list[dict[str, Any]] = []
    url_re = re.compile(r"https://[^\s`]+")
    for block in template_blocks[1:]:
        b_lines = block.strip().splitlines()
        heading = b_lines[0].strip()
        m_head = re.match(r"^([A-D])\.\s+(.+?)\s+\(([^)]+)\)$", heading)
        if m_head:
            code = m_head.group(1)
            title = m_head.group(2).strip()
            tracks = m_head.group(3).replace("`", "").strip()
        else:
            code = heading[:1]
            title = heading
            tracks = ""
        body_lines = []
        for ln in b_lines[1:]:
            if ln.startswith(">"):
                c = ln[1:]
                if c.startswith(" "):
                    c = c[1:]
                body_lines.append(_strip_md_inline(c))
        body_text = " ".join(body_lines).strip()
        urls_found = url_re.findall(body_text)
        default_url = urls_found[-1].rstrip(".") if urls_found else ""
        # Replace the default URL with [Link] token so the JS personalizer can swap cleanly
        template_with_token = (
            body_text.replace(default_url, "[Link]") if default_url else body_text
        )
        templates.append(
            {
                "id": f"tpl-{code.lower()}",
                "code": code,
                "title": title,
                "tracks": tracks,
                "default_url": default_url,
                "template": template_with_token,
            }
        )
    if len(templates) != 4:
        raise ValueError(f"Expected 4 outreach templates, parsed {len(templates)}")

    # 4. What This Does Not Show
    sec4 = _extract_section(raw, "## 4. What This Does Not Show")
    boundaries: list[dict[str, str]] = []
    for ln in sec4.splitlines():
        if ln.strip().startswith("- "):
            m = re.match(r"^-\s+\*\*([^*]+)\*\*\s*(.*)$", ln.strip())
            if m:
                boundaries.append(
                    {
                        "title": m.group(1).rstrip(":"),
                        "detail": _strip_md_inline(m.group(2)),
                    }
                )
    if not boundaries:
        raise ValueError("Parsed empty 'What This Does Not Show' boundaries")

    return {
        "linkedin_post": linkedin_post,
        "substack_markdown": substack_markdown,
        "outline_items": outline_items,
        "templates": templates,
        "boundaries": boundaries,
    }


def _render_outline_item_html(body_md: str) -> str:
    """Render minimal inline Markdown (italic, code, bare URLs) safely to HTML."""
    escaped = html.escape(body_md)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escaped)
    escaped = re.sub(
        r"(https://[^\s)&lt;]+)",
        r'<a href="\1" target="_blank" rel="noopener noreferrer">\1</a>',
        escaped,
    )
    return escaped


def build_html(parsed: dict[str, Any]) -> str:
    """Render docs/keynotes/distribution.html in zero-CDN Signal Desk Ink-and-Paper theme."""
    payload = {
        "linkedinPost": parsed["linkedin_post"],
        "substackMarkdown": parsed["substack_markdown"],
        "templates": parsed["templates"],
        "proofRepos": PROOF_REPOS,
        "hubUrls": LIVE_HUB_URLS,
    }
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    outline_cards_html = "\n".join(
        f"""          <div class="outline-row">
            <div class="outline-label">{html.escape(item['label'])}</div>
            <div class="outline-body">{_render_outline_item_html(item['body_md'])}</div>
          </div>"""
        for item in parsed["outline_items"]
    )

    boundary_items_html = "\n".join(
        f"""        <li><strong>{html.escape(b['title'])}:</strong> {html.escape(b['detail'])}</li>"""
        for b in parsed["boundaries"]
    )

    initial_char_count = len(parsed["linkedin_post"])
    initial_pct = min(100.0, round((initial_char_count / 3000.0) * 100.0, 1))

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Signal Desk · Launch &amp; Distribution Studio (2026–2027 Empirical AI Library)</title>
  <style>
    :root {{
      --paper: #f3ede2;
      --card: #faf6ee;
      --sand: #ece4d5;
      --ink: #1f1b18;
      --muted: #5c524a;
      --espresso: #3a2e26;
      --rule: #d6ccbc;
      --rust: #9a4a22;
      --rust-dark: #7a3717;
      --rust-soft: rgba(154, 74, 34, 0.11);
      --ochre: #8b6220;
      --ochre-soft: rgba(139, 98, 32, 0.12);
      --slate: #3b4958;
      --slate-soft: rgba(59, 73, 88, 0.11);
      --warn: #a6341b;
      --warn-soft: rgba(166, 52, 27, 0.12);
      --serif: Georgia, "Times New Roman", serif;
      --sans: "Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
      --mono: ui-monospace, "Cascadia Code", "SFMono-Regular", Consolas, monospace;
    }}

    [data-theme="dark"] {{
      --paper: #1b1714;
      --card: #25201c;
      --sand: #312a24;
      --ink: #f3ede2;
      --muted: #c2b6a6;
      --espresso: #e8decb;
      --rule: #463c33;
      --rust: #d97848;
      --rust-dark: #ea8e5f;
      --rust-soft: rgba(217, 120, 72, 0.15);
      --ochre: #d1a152;
      --ochre-soft: rgba(209, 161, 82, 0.14);
      --slate: #93a7bd;
      --slate-soft: rgba(147, 167, 189, 0.14);
      --warn: #e06b4f;
      --warn-soft: rgba(224, 107, 79, 0.16);
    }}

    * {{ box-sizing: border-box; }}

    html, body {{
      margin: 0;
      padding: 0;
      background: var(--paper);
      color: var(--ink);
      font-family: var(--serif);
      font-size: 16px;
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
    }}

    a {{ color: var(--rust); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}

    code {{
      font-family: var(--mono);
      font-size: 0.88em;
      background: var(--sand);
      border: 1px solid var(--rule);
      padding: 0.08em 0.36em;
      border-radius: 3px;
    }}

    .topbar {{
      position: sticky;
      top: 0;
      z-index: 40;
      background: var(--card);
      border-bottom: 1px solid var(--rule);
      padding: 10px 22px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      font-family: var(--sans);
    }}

    .topbar-left, .topbar-nav {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }}

    .brand {{
      font-weight: 700;
      font-size: 13px;
      letter-spacing: 0.05em;
      text-transform: uppercase;
      color: var(--ink);
      margin-right: 4px;
    }}

    .nav-pill {{
      font-size: 12.5px;
      font-weight: 600;
      padding: 5px 10px;
      border: 1px solid var(--rule);
      border-radius: 4px;
      background: var(--paper);
      color: var(--ink);
      transition: background 0.14s ease, border-color 0.14s ease;
    }}

    .nav-pill:hover {{
      background: var(--sand);
      border-color: var(--rust);
      text-decoration: none;
    }}

    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      min-height: 36px;
      padding: 6px 13px;
      font-family: var(--sans);
      font-size: 13px;
      font-weight: 600;
      border-radius: 4px;
      border: 1px solid var(--rule);
      background: var(--paper);
      color: var(--ink);
      cursor: pointer;
      transition: background 0.14s ease, border-color 0.14s ease, color 0.14s ease;
    }}

    .btn:hover {{
      background: var(--sand);
      border-color: var(--rust);
      text-decoration: none;
    }}

    .btn-rust {{
      background: var(--rust);
      border-color: var(--rust);
      color: #faf6ee;
    }}

    .btn-rust:hover {{
      background: var(--rust-dark);
      border-color: var(--rust-dark);
      color: #faf6ee;
    }}

    .btn-sm {{
      min-height: 30px;
      padding: 4px 10px;
      font-size: 12px;
    }}

    .btn-copied {{
      background: var(--espresso);
      border-color: var(--espresso);
      color: #faf6ee;
    }}

    .wrap {{
      max-width: 1220px;
      margin: 24px auto 64px;
      padding: 0 22px;
      display: flex;
      flex-direction: column;
      gap: 24px;
    }}

    .masthead {{
      background: var(--card);
      border: 1px solid var(--rule);
      border-top: 3px double var(--ink);
      border-bottom: 3px double var(--ink);
      padding: 26px 32px;
    }}

    .kicker {{
      font-family: var(--sans);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      color: var(--rust);
      margin-bottom: 6px;
    }}

    .masthead h1 {{
      font-family: var(--serif);
      font-size: clamp(26px, 3.2vw, 38px);
      line-height: 1.15;
      margin: 0 0 10px;
      letter-spacing: -0.01em;
    }}

    .masthead h1 em {{
      font-style: italic;
      font-weight: 400;
      color: var(--rust);
    }}

    .lead {{
      font-size: 16px;
      color: var(--muted);
      margin: 0 0 16px;
      max-width: 82ch;
    }}

    .jump-bar {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      padding-top: 14px;
      border-top: 1px solid var(--rule);
    }}

    .stat-ribbon {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 12px;
      margin-top: 16px;
    }}

    .stat-cell {{
      background: var(--paper);
      border: 1px solid var(--rule);
      border-radius: 4px;
      padding: 10px 12px;
      font-family: var(--sans);
    }}

    .stat-label {{
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
    }}

    .stat-val {{
      font-family: var(--mono);
      font-size: 15px;
      font-weight: 700;
      color: var(--ink);
      margin-top: 2px;
    }}

    .panel {{
      background: var(--card);
      border: 1px solid var(--rule);
      border-left: 4px solid var(--rust);
      border-radius: 4px;
      padding: 22px 26px;
    }}

    .panel-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      padding-bottom: 12px;
      margin-bottom: 16px;
      border-bottom: 1px solid var(--rule);
    }}

    .panel-num {{
      font-family: var(--mono);
      font-size: 11.5px;
      font-weight: 700;
      color: var(--rust);
      letter-spacing: 0.06em;
      text-transform: uppercase;
    }}

    .panel-head h2 {{
      font-family: var(--serif);
      font-size: 23px;
      margin: 2px 0 4px;
      line-height: 1.2;
    }}

    .panel-sub {{
      font-family: var(--sans);
      font-size: 13.5px;
      color: var(--muted);
      margin: 0;
    }}

    .panel-actions {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }}

    /* Section 1: LinkedIn Composer */
    .char-meter-wrap {{
      background: var(--paper);
      border: 1px solid var(--rule);
      border-radius: 4px;
      padding: 10px 14px;
      margin-bottom: 12px;
      font-family: var(--sans);
    }}

    .char-meter-top {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      margin-bottom: 6px;
    }}

    .char-count-mono {{
      font-family: var(--mono);
      font-weight: 700;
      color: var(--ink);
    }}

    .char-count-mono.over-limit {{
      color: var(--warn);
    }}

    .meter-track {{
      width: 100%;
      height: 8px;
      background: var(--sand);
      border-radius: 999px;
      overflow: hidden;
      border: 1px solid var(--rule);
    }}

    .meter-fill {{
      height: 100%;
      background: var(--rust);
      transition: width 0.15s ease, background 0.15s ease;
    }}

    .meter-fill.over-limit {{
      background: var(--warn);
    }}

    .post-editor {{
      width: 100%;
      min-height: 360px;
      padding: 16px 18px;
      font-family: var(--sans);
      font-size: 14.5px;
      line-height: 1.58;
      background: var(--paper);
      color: var(--ink);
      border: 1px solid var(--rule);
      border-radius: 4px;
      resize: vertical;
    }}

    .post-editor:focus {{
      outline: 2px solid var(--rust);
      outline-offset: 1px;
    }}

    .carousel-strip {{
      margin-top: 12px;
      padding: 12px 14px;
      background: var(--rust-soft);
      border: 1px solid var(--rust);
      border-radius: 4px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      font-family: var(--sans);
      font-size: 13.5px;
    }}

    /* Section 2: Outreach Personalizer */
    .var-bar {{
      background: var(--paper);
      border: 1px solid var(--rule);
      border-radius: 4px;
      padding: 16px;
      margin-bottom: 16px;
      font-family: var(--sans);
    }}

    .var-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 12px;
    }}

    .var-field label {{
      display: block;
      font-size: 11.5px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--espresso);
      margin-bottom: 5px;
      font-family: var(--mono);
    }}

    .var-field input {{
      width: 100%;
      min-height: 36px;
      padding: 7px 10px;
      font-family: var(--sans);
      font-size: 13.5px;
      background: var(--card);
      color: var(--ink);
      border: 1px solid var(--rule);
      border-radius: 4px;
    }}

    .var-field input:focus {{
      outline: 2px solid var(--rust);
      outline-offset: 1px;
    }}

    .preset-row {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      margin-top: 12px;
      padding-top: 10px;
      border-top: 1px solid var(--rule);
      font-size: 12px;
      color: var(--muted);
    }}

    .tpl-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
    }}

    .tpl-card {{
      background: var(--paper);
      border: 1px solid var(--rule);
      border-radius: 4px;
      padding: 16px 18px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }}

    .tpl-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 8px;
      border-bottom: 1px solid var(--rule);
      padding-bottom: 8px;
    }}

    .tpl-code {{
      font-family: var(--mono);
      font-size: 11.5px;
      font-weight: 700;
      color: var(--rust);
    }}

    .tpl-title {{
      font-family: var(--serif);
      font-size: 17px;
      font-weight: 700;
      margin: 2px 0 0;
    }}

    .track-chip {{
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 700;
      padding: 2px 7px;
      border-radius: 3px;
      border: 1px solid var(--rule);
      background: var(--card);
      color: var(--espresso);
    }}

    .tpl-body {{
      font-family: var(--sans);
      font-size: 14px;
      line-height: 1.55;
      color: var(--ink);
      background: var(--card);
      border: 1px solid var(--rule);
      border-radius: 4px;
      padding: 12px 14px;
      flex: 1;
      word-break: break-word;
    }}

    .tpl-body .var-filled {{
      background: var(--rust-soft);
      color: var(--rust-dark);
      font-weight: 700;
      padding: 0 3px;
      border-radius: 2px;
    }}

    .tpl-body .var-placeholder {{
      background: var(--ochre-soft);
      color: var(--ochre);
      font-family: var(--mono);
      font-size: 0.9em;
      padding: 0 3px;
      border-radius: 2px;
    }}

    .tpl-foot {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      font-family: var(--mono);
      font-size: 11.5px;
      color: var(--muted);
    }}

    /* Section 3: Substack / Medium Outline */
    .outline-list {{
      display: flex;
      flex-direction: column;
      gap: 10px;
    }}

    .outline-row {{
      display: grid;
      grid-template-columns: 140px minmax(0, 1fr);
      gap: 14px;
      background: var(--paper);
      border: 1px solid var(--rule);
      border-radius: 4px;
      padding: 12px 14px;
      min-width: 0;
    }}

    .outline-label {{
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 700;
      text-transform: uppercase;
      color: var(--rust);
      padding-top: 2px;
      min-width: 0;
      overflow-wrap: anywhere;
    }}

    .outline-body {{
      font-family: var(--sans);
      font-size: 14.5px;
      line-height: 1.5;
      color: var(--ink);
      min-width: 0;
      overflow-wrap: anywhere;
      word-break: break-word;
    }}

    code {{
      overflow-wrap: anywhere;
      word-break: break-word;
    }}

    .raw-md-box {{
      display: none;
      margin-top: 12px;
      width: 100%;
      min-height: 220px;
      padding: 14px;
      font-family: var(--mono);
      font-size: 12.5px;
      line-height: 1.5;
      background: var(--paper);
      color: var(--ink);
      border: 1px solid var(--rule);
      border-radius: 4px;
    }}

    .raw-md-box.visible {{
      display: block;
    }}

    /* Section 4: URL Bank */
    .bank-controls {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      margin-bottom: 14px;
      font-family: var(--sans);
    }}

    .bank-search {{
      flex: 1 1 200px;
      min-width: 0;
      max-width: 100%;
      min-height: 36px;
      padding: 6px 12px;
      font-family: var(--sans);
      font-size: 13.5px;
      background: var(--paper);
      color: var(--ink);
      border: 1px solid var(--rule);
      border-radius: 4px;
    }}

    .filter-pill {{
      min-height: 34px;
      padding: 0 11px;
      font-family: var(--sans);
      font-size: 12.5px;
      font-weight: 600;
      background: var(--paper);
      color: var(--muted);
      border: 1px solid var(--rule);
      border-radius: 4px;
      cursor: pointer;
    }}

    .filter-pill.active {{
      background: var(--rust);
      border-color: var(--rust);
      color: #faf6ee;
    }}

    .bank-subhead {{
      font-family: var(--sans);
      font-size: 13px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--espresso);
      margin: 18px 0 10px;
      padding-bottom: 6px;
      border-bottom: 1px solid var(--rule);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 6px;
    }}

    .url-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }}

    .url-card {{
      background: var(--paper);
      border: 1px solid var(--rule);
      border-radius: 4px;
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      gap: 6px;
      font-family: var(--sans);
      min-width: 0;
      max-width: 100%;
    }}

    .url-card-top {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 8px;
      min-width: 0;
    }}

    .url-title {{
      font-size: 14px;
      font-weight: 700;
      color: var(--ink);
      min-width: 0;
      overflow-wrap: anywhere;
    }}

    .url-tag {{
      font-family: var(--mono);
      font-size: 10.5px;
      font-weight: 700;
      padding: 2px 6px;
      border-radius: 3px;
      background: var(--slate-soft);
      color: var(--slate);
      white-space: nowrap;
    }}

    .url-mono {{
      font-family: var(--mono);
      font-size: 11.5px;
      color: var(--rust);
      word-break: break-all;
    }}

    .url-note {{
      font-size: 12.5px;
      color: var(--muted);
      line-height: 1.45;
    }}

    .url-tracks {{
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
    }}

    .url-actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: auto;
      padding-top: 6px;
    }}

    /* Footer: What This Does Not Show */
    .boundary-footer {{
      background: var(--card);
      border: 1px solid var(--rule);
      border-top: 3px double var(--ink);
      border-radius: 4px;
      padding: 22px 26px;
      font-family: var(--sans);
    }}

    .boundary-footer h2 {{
      font-family: var(--serif);
      font-size: 20px;
      margin: 0 0 8px;
      color: var(--ink);
    }}

    .boundary-footer ul {{
      margin: 0 0 14px;
      padding-left: 20px;
      font-size: 13.5px;
      color: var(--muted);
    }}

    .boundary-footer li {{
      margin-bottom: 6px;
    }}

    .footer-links {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      padding-top: 12px;
      border-top: 1px solid var(--rule);
      font-size: 13px;
    }}

    @media (max-width: 920px) {{
      .stat-ribbon {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .var-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .tpl-grid {{ grid-template-columns: minmax(0, 1fr); }}
      .url-grid {{ grid-template-columns: minmax(0, 1fr); }}
      .outline-row {{ grid-template-columns: minmax(0, 1fr); gap: 4px; }}
    }}

    @media (max-width: 560px) {{
      .var-grid {{ grid-template-columns: minmax(0, 1fr); }}
      .stat-ribbon {{ grid-template-columns: minmax(0, 1fr); }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-left">
      <span class="brand">Signal Desk · Distribution Studio</span>
      <a class="nav-pill" href="../index.html">← Portfolio Hub</a>
      <a class="nav-pill" href="00_state_of_production_ai_2026_keynote.html">16-Slide Keynote</a>
      <a class="nav-pill" href="taxonomy.html">90-Topic Taxonomy</a>
      <a class="nav-pill" href="../proofs.html">9-Repo Proofs</a>
      <a class="nav-pill" href="../career-kit/apply.html">Ready-to-Apply</a>
    </div>
    <nav class="topbar-nav" aria-label="Studio Utilities">
      <a class="nav-pill" href="index.html">136-Slide Library</a>
      <a class="nav-pill" href="../ecosystem-status.html">Ecosystem Receipt</a>
      <button class="btn btn-sm" id="themeBtn" type="button">Dark Paper</button>
    </nav>
  </header>

  <main class="wrap">
    <section class="masthead">
      <div class="kicker">Zero-CDN Signal Desk · Executive Launch &amp; Distribution Studio</div>
      <h1>Launch, Personalize &amp; <em>Distribute With Verified Receipts</em></h1>
      <p class="lead">
        Interactive publishing desk compiled directly from <code>docs/keynotes/DISTRIBUTION_KIT.md</code>:
        copy-ready LinkedIn launch post with live 3,000-character meter and carousel PDF, real-time outreach
        personalizer across 4 hiring-manager/executive tracks, Substack/Medium Markdown outline, and a
        searchable quick-copy bank for all 9 standalone proof repos and every live GitHub Pages hub.
      </p>
      <div class="jump-bar">
        <a class="btn btn-rust btn-sm" href="#sec-linkedin">1. LinkedIn Post</a>
        <a class="btn btn-sm" href="#sec-outreach">2. Outreach Personalizer (4 Templates)</a>
        <a class="btn btn-sm" href="#sec-outline">3. Substack / Medium Outline</a>
        <a class="btn btn-sm" href="#sec-urlbank">4. Live URL Bank ({len(PROOF_REPOS)} Repos + {len(LIVE_HUB_URLS)} Live Pages)</a>
        <a class="btn btn-sm" href="00_state_of_production_ai_2026_keynote.pdf" download>Download 16-Slide PDF ↓</a>
      </div>
      <div class="stat-ribbon">
        <div class="stat-cell">
          <div class="stat-label">Audited Live AI Roles</div>
          <div class="stat-val">23,893 Postings</div>
        </div>
        <div class="stat-cell">
          <div class="stat-label">Standalone Proof Repos</div>
          <div class="stat-val">9 Public CI Systems</div>
        </div>
        <div class="stat-cell">
          <div class="stat-label">Outreach Templates</div>
          <div class="stat-val">4 Live-Filled Tracks</div>
        </div>
        <div class="stat-cell">
          <div class="stat-label">External CDNs</div>
          <div class="stat-val">0 (Local-First HTML)</div>
        </div>
      </div>
    </section>

    <!-- SECTION 1: LINKEDIN LAUNCH POST -->
    <section class="panel" id="sec-linkedin">
      <div class="panel-head">
        <div>
          <div class="panel-num">Section 01 · Social Launch</div>
          <h2>LinkedIn Launch Post &amp; Carousel Attachment</h2>
          <p class="panel-sub">Edit directly if needed — the live meter tracks LinkedIn's 3,000-character ceiling in real time.</p>
        </div>
        <div class="panel-actions">
          <button class="btn btn-sm" id="resetPostBtn" type="button">Reset Canonical Copy</button>
          <button class="btn btn-rust" id="copyPostBtn" type="button">Copy LinkedIn Post</button>
        </div>
      </div>

      <div class="char-meter-wrap">
        <div class="char-meter-top">
          <span>LinkedIn Post Length Limit: <strong>3,000 characters</strong></span>
          <span class="char-count-mono" id="charCountLabel">{initial_char_count:,} / 3,000 chars ({3000 - initial_char_count:,} remaining)</span>
        </div>
        <div class="meter-track" role="progressbar" aria-valuemin="0" aria-valuemax="3000" aria-valuenow="{initial_char_count}" id="charMeterRole">
          <div class="meter-fill" id="charMeterFill" style="width: {initial_pct}%"></div>
        </div>
      </div>

      <textarea class="post-editor" id="linkedinEditor" aria-label="LinkedIn Launch Post Editor">{html.escape(parsed['linkedin_post'])}</textarea>

      <div class="carousel-strip">
        <div>
          <strong>Carousel PDF Attachment:</strong> <code>00_state_of_production_ai_2026_keynote.pdf</code> (16-Slide State of Production AI Flagship Keynote)
        </div>
        <div class="panel-actions">
          <a class="btn btn-rust btn-sm" href="00_state_of_production_ai_2026_keynote.pdf" download>Download Carousel PDF ↓</a>
          <a class="btn btn-sm" href="00_state_of_production_ai_2026_keynote.pdf" target="_blank" rel="noopener noreferrer">Preview PDF ↗</a>
        </div>
      </div>
    </section>

    <!-- SECTION 2: LIVE VARIABLE PERSONALIZER -->
    <section class="panel" id="sec-outreach">
      <div class="panel-head">
        <div>
          <div class="panel-num">Section 02 · Direct Outreach</div>
          <h2>Live Variable Personalizer (4 Hiring-Manager &amp; Executive Templates)</h2>
          <p class="panel-sub">Fill <code>[Name]</code>, <code>[Company]</code>, <code>[Role]</code>, and optional <code>[Link]</code> once — all 4 three-sentence notes update live.</p>
        </div>
        <div class="panel-actions">
          <button class="btn btn-sm" id="clearVarsBtn" type="button">Clear Variables</button>
          <button class="btn btn-rust btn-sm" id="copyAllTplBtn" type="button">Copy All 4 Templates</button>
        </div>
      </div>

      <div class="var-bar">
        <div class="var-grid">
          <div class="var-field">
            <label for="varName">[Name]</label>
            <input id="varName" type="text" placeholder="e.g. Jordan Rivera" autocomplete="off" />
          </div>
          <div class="var-field">
            <label for="varCompany">[Company]</label>
            <input id="varCompany" type="text" placeholder="e.g. JPMorganChase" autocomplete="off" />
          </div>
          <div class="var-field">
            <label for="varRole">[Role]</label>
            <input id="varRole" type="text" placeholder="e.g. Staff AI Platform Engineer" autocomplete="off" />
          </div>
          <div class="var-field">
            <label for="varLink">[Link] (optional override)</label>
            <input id="varLink" type="url" placeholder="Default: each template's live URL" autocomplete="off" />
          </div>
        </div>
        <div class="preset-row">
          <span>Quick Test Presets:</span>
          <button class="btn btn-sm preset-btn" type="button" data-name="Elena Vance" data-company="NVIDIA" data-role="Staff Inference Systems Engineer" data-link="">Platform / Inference</button>
          <button class="btn btn-sm preset-btn" type="button" data-name="Marcus Chen" data-company="JPMorganChase" data-role="VP AI Security &amp; Model Risk" data-link="">AI Security / Risk</button>
          <button class="btn btn-sm preset-btn" type="button" data-name="Priya Nair" data-company="Palantir" data-role="Forward-Deployed AI Architect" data-link="">Forward-Deployed</button>
          <button class="btn btn-sm preset-btn" type="button" data-name="David Morales" data-company="UnitedHealth Group" data-role="Chief AI Officer" data-link="">Executive / CAIO</button>
        </div>
      </div>

      <div class="tpl-grid" id="templateGrid"></div>
    </section>

    <!-- SECTION 3: SUBSTACK / MEDIUM LONG-FORM OUTLINE -->
    <section class="panel" id="sec-outline">
      <div class="panel-head">
        <div>
          <div class="panel-num">Section 03 · Long-Form Publishing</div>
          <h2>Substack / Medium Long-Form Launch Outline</h2>
          <p class="panel-sub">Structured 5-part empirical essay outline with inline keynote chart anchors and live CTA links.</p>
        </div>
        <div class="panel-actions">
          <button class="btn btn-sm" id="toggleRawMdBtn" type="button">Show Raw Markdown</button>
          <button class="btn btn-rust" id="copyOutlineBtn" type="button">Copy Markdown Outline</button>
        </div>
      </div>

      <div class="outline-list">
{outline_cards_html}
      </div>

      <textarea class="raw-md-box" id="rawOutlineBox" readonly aria-label="Raw Markdown Outline">{html.escape(parsed['substack_markdown'])}</textarea>
    </section>

    <!-- SECTION 4: QUICK-COPY LIVE URL BANK -->
    <section class="panel" id="sec-urlbank">
      <div class="panel-head">
        <div>
          <div class="panel-num">Section 04 · Verified Links</div>
          <h2>Quick-Copy Live URL Bank (9 Proof Repos &amp; All GitHub Pages Hubs)</h2>
          <p class="panel-sub">Filter by repository, track, or hub — every entry has a 1-click Copy URL action and direct live link.</p>
        </div>
        <div class="panel-actions">
          <button class="btn btn-rust btn-sm" id="copyAllUrlsBtn" type="button">Copy Full URL Index (MD)</button>
        </div>
      </div>

      <div class="bank-controls">
        <input class="bank-search" id="urlSearch" type="search" placeholder="Filter repos, tracks (JF04, NE02), demos, or hubs (F1000, trends, open-data, matcher)..." />
        <button class="filter-pill active" data-filter="all" type="button">All Assets</button>
        <button class="filter-pill" data-filter="repos" type="button">9 Proof Repos</button>
        <button class="filter-pill" data-filter="demos" type="button">9 Live Proof Demos</button>
        <button class="filter-pill" data-filter="portfolio" type="button">Portfolio &amp; Career Kit</button>
        <button class="filter-pill" data-filter="f1000" type="button">Fortune 1000 Hub</button>
        <button class="filter-pill" data-filter="allmarket" type="button">All-Market &amp; Startups</button>
      </div>

      <div id="urlBankContainer"></div>
    </section>

    <!-- FOOTER: WHAT THIS DOES NOT SHOW -->
    <footer class="boundary-footer" id="what-this-does-not-show">
      <div class="kicker">Explicit Evidence Boundary</div>
      <h2>What This Does Not Show</h2>
      <ul>
{boundary_items_html}
        <li><strong>Local-only publishing studio:</strong> This page runs 100% locally in your browser with zero external CDNs, zero telemetry, and zero outbound API calls. Clicking Copy places text on your local clipboard; it never auto-posts to LinkedIn, Substack, or email.</li>
      </ul>
      <div class="footer-links">
        <a href="../index.html">← Unified Portfolio Hub</a>
        <a href="00_state_of_production_ai_2026_keynote.html">16-Slide Master Keynote</a>
        <a href="taxonomy.html">90-Topic Taxonomy</a>
        <a href="../proofs.html">9-Repo Engineering Proofs</a>
        <a href="../career-kit/apply.html">Ready-to-Apply Command Center</a>
        <a href="DISTRIBUTION_KIT.md">Source Markdown (DISTRIBUTION_KIT.md)</a>
      </div>
    </footer>
  </main>

  <script>
  (function() {{
    const DATA = {data_json};
    const LINKEDIN_LIMIT = 3000;

    function escHtml(str) {{
      return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
    }}

    function copyText(text, btn, defaultLabel) {{
      const done = () => {{
        const prev = defaultLabel || btn.dataset.origLabel || btn.textContent;
        btn.dataset.origLabel = prev;
        btn.textContent = "Copied!";
        btn.classList.add("btn-copied");
        setTimeout(() => {{
          btn.textContent = prev;
          btn.classList.remove("btn-copied");
        }}, 1400);
      }};
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(text).then(done).catch(() => {{
          fallbackCopy(text);
          done();
        }});
      }} else {{
        fallbackCopy(text);
        done();
      }}
    }}

    function fallbackCopy(text) {{
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      try {{ document.execCommand("copy"); }} catch (_) {{}}
      document.body.removeChild(ta);
    }}

    // --- Theme Toggle ---
    const themeBtn = document.getElementById("themeBtn");
    const savedTheme = localStorage.getItem("signal_desk_theme") || "light";
    document.documentElement.setAttribute("data-theme", savedTheme);
    themeBtn.textContent = savedTheme === "dark" ? "Warm Paper" : "Dark Paper";
    themeBtn.addEventListener("click", () => {{
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("signal_desk_theme", next);
      themeBtn.textContent = next === "dark" ? "Warm Paper" : "Dark Paper";
    }});

    // --- Section 1: LinkedIn Editor & Character Meter ---
    const editor = document.getElementById("linkedinEditor");
    const charLabel = document.getElementById("charCountLabel");
    const meterFill = document.getElementById("charMeterFill");
    const meterRole = document.getElementById("charMeterRole");
    const copyPostBtn = document.getElementById("copyPostBtn");
    const resetPostBtn = document.getElementById("resetPostBtn");

    function updateCharMeter() {{
      const len = editor.value.length;
      const remaining = LINKEDIN_LIMIT - len;
      const pct = Math.min(100, (len / LINKEDIN_LIMIT) * 100);
      meterFill.style.width = pct.toFixed(1) + "%";
      meterRole.setAttribute("aria-valuenow", String(len));
      if (remaining >= 0) {{
        charLabel.textContent = len.toLocaleString() + " / 3,000 chars (" + remaining.toLocaleString() + " remaining)";
        charLabel.classList.remove("over-limit");
        meterFill.classList.remove("over-limit");
      }} else {{
        charLabel.textContent = len.toLocaleString() + " / 3,000 chars (" + Math.abs(remaining).toLocaleString() + " OVER limit)";
        charLabel.classList.add("over-limit");
        meterFill.classList.add("over-limit");
      }}
    }}

    editor.addEventListener("input", updateCharMeter);
    copyPostBtn.addEventListener("click", () => copyText(editor.value, copyPostBtn, "Copy LinkedIn Post"));
    resetPostBtn.addEventListener("click", () => {{
      editor.value = DATA.linkedinPost;
      updateCharMeter();
    }});
    updateCharMeter();

    // --- Section 2: Live Variable Personalizer ---
    const varName = document.getElementById("varName");
    const varCompany = document.getElementById("varCompany");
    const varRole = document.getElementById("varRole");
    const varLink = document.getElementById("varLink");
    const tplGrid = document.getElementById("templateGrid");
    const clearVarsBtn = document.getElementById("clearVarsBtn");
    const copyAllTplBtn = document.getElementById("copyAllTplBtn");

    function fillTemplatePlain(tpl) {{
      const nameVal = varName.value.trim() || "[Name]";
      const compVal = varCompany.value.trim() || "[Company]";
      const roleVal = varRole.value.trim() || "[Role]";
      const linkVal = varLink.value.trim() || tpl.default_url || "[Link]";
      return tpl.template
        .replace(/\\[Name\\]/g, nameVal)
        .replace(/\\[Company\\]/g, compVal)
        .replace(/\\[Role\\]/g, roleVal)
        .replace(/\\[Link\\]/g, linkVal);
    }}

    function fillTemplateHtml(tpl) {{
      const nRaw = varName.value.trim();
      const cRaw = varCompany.value.trim();
      const rRaw = varRole.value.trim();
      const lRaw = varLink.value.trim();

      const nHtml = nRaw
        ? '<span class="var-filled">' + escHtml(nRaw) + '</span>'
        : '<span class="var-placeholder">[Name]</span>';
      const cHtml = cRaw
        ? '<span class="var-filled">' + escHtml(cRaw) + '</span>'
        : '<span class="var-placeholder">[Company]</span>';
      const rHtml = rRaw
        ? '<span class="var-filled">' + escHtml(rRaw) + '</span>'
        : '<span class="var-placeholder">[Role]</span>';
      const lHtml = lRaw
        ? '<span class="var-filled">' + escHtml(lRaw) + '</span>'
        : `<a href="${{escHtml(tpl.default_url)}}" target="_blank" rel="noopener noreferrer">${{escHtml(tpl.default_url)}}</a>`;

      return escHtml(tpl.template)
        .replace(/\\[Name\\]/g, nHtml)
        .replace(/\\[Company\\]/g, cHtml)
        .replace(/\\[Role\\]/g, rHtml)
        .replace(/\\[Link\\]/g, lHtml);
    }}

    function renderTemplates() {{
      tplGrid.innerHTML = DATA.templates.map((tpl) => {{
        const plain = fillTemplatePlain(tpl);
        const words = plain.split(/\\s+/).filter(Boolean).length;
        return (
          '<article class="tpl-card">' +
            '<div class="tpl-head">' +
              '<div>' +
                '<div class="tpl-code">TEMPLATE ' + escHtml(tpl.code) + '</div>' +
                '<h3 class="tpl-title">' + escHtml(tpl.title) + '</h3>' +
              '</div>' +
              '<span class="track-chip">' + escHtml(tpl.tracks) + '</span>' +
            '</div>' +
            '<div class="tpl-body">' + fillTemplateHtml(tpl) + '</div>' +
            '<div class="tpl-foot">' +
              '<span>' + words + ' words · ' + plain.length + ' chars</span>' +
              '<button class="btn btn-rust btn-sm tpl-copy-btn" type="button" data-tpl-id="' + escHtml(tpl.id) + '">Copy Template ' + escHtml(tpl.code) + '</button>' +
            '</div>' +
          '</article>'
        );
      }}).join("");

      tplGrid.querySelectorAll(".tpl-copy-btn").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          const tpl = DATA.templates.find((t) => t.id === btn.dataset.tplId);
          if (tpl) {{
            copyText(fillTemplatePlain(tpl), btn, "Copy Template " + tpl.code);
          }}
        }});
      }});
    }}

    [varName, varCompany, varRole, varLink].forEach((inp) => {{
      inp.addEventListener("input", renderTemplates);
    }});

    document.querySelectorAll(".preset-btn").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        varName.value = btn.dataset.name || "";
        varCompany.value = btn.dataset.company || "";
        varRole.value = btn.dataset.role || "";
        varLink.value = btn.dataset.link || "";
        renderTemplates();
      }});
    }});

    clearVarsBtn.addEventListener("click", () => {{
      varName.value = "";
      varCompany.value = "";
      varRole.value = "";
      varLink.value = "";
      renderTemplates();
    }});

    copyAllTplBtn.addEventListener("click", () => {{
      const joined = DATA.templates.map((tpl) => {{
        return "### " + tpl.code + ". " + tpl.title + " (" + tpl.tracks + ")\\n" + fillTemplatePlain(tpl);
      }}).join("\\n\\n");
      copyText(joined, copyAllTplBtn, "Copy All 4 Templates");
    }});

    renderTemplates();

    // --- Section 3: Substack / Medium Outline ---
    const copyOutlineBtn = document.getElementById("copyOutlineBtn");
    const toggleRawMdBtn = document.getElementById("toggleRawMdBtn");
    const rawOutlineBox = document.getElementById("rawOutlineBox");

    copyOutlineBtn.addEventListener("click", () => {{
      copyText(DATA.substackMarkdown, copyOutlineBtn, "Copy Markdown Outline");
    }});

    toggleRawMdBtn.addEventListener("click", () => {{
      const isVisible = rawOutlineBox.classList.toggle("visible");
      toggleRawMdBtn.textContent = isVisible ? "Hide Raw Markdown" : "Show Raw Markdown";
    }});

    // --- Section 4: Quick-Copy Live URL Bank ---
    const urlSearch = document.getElementById("urlSearch");
    const filterPills = Array.from(document.querySelectorAll(".filter-pill"));
    const bankContainer = document.getElementById("urlBankContainer");
    const copyAllUrlsBtn = document.getElementById("copyAllUrlsBtn");
    let activeFilter = "all";

    function renderUrlBank() {{
      const q = urlSearch.value.trim().toLowerCase();
      let htmlParts = [];

      const showRepos = activeFilter === "all" || activeFilter === "repos";
      const filteredRepos = showRepos
        ? DATA.proofRepos.filter((r) => !q || JSON.stringify(r).toLowerCase().includes(q))
        : [];

      if (filteredRepos.length > 0) {{
        htmlParts.push(
          '<div class="bank-subhead">' +
            '<span>Standalone Public Proof Repositories</span>' +
            '<span>' + filteredRepos.length + ' / ' + DATA.proofRepos.length + ' repos</span>' +
          '</div>' +
          '<div class="url-grid">' +
          filteredRepos.map((r) => {{
            const tracksHtml = r.tracks.map((t) => '<span class="track-chip">' + escHtml(t) + '</span>').join("");
            return (
              '<article class="url-card">' +
                '<div class="url-card-top">' +
                  '<span class="url-title">' + escHtml(r.num) + '. ' + escHtml(r.name) + '</span>' +
                  '<span class="url-tag">Proof Repo</span>' +
                '</div>' +
                '<div class="url-tracks">' + tracksHtml + '</div>' +
                '<div class="url-note">' + escHtml(r.receipt) + '</div>' +
                '<div class="url-mono">' + escHtml(r.url) + '</div>' +
                '<div class="url-mono">Demo: ' + escHtml(r.demo_url) + '</div>' +
                '<div class="url-actions">' +
                  '<button class="btn btn-rust btn-sm url-copy-btn" type="button" data-url="' + escHtml(r.demo_url) + '" data-label="Copy Demo URL">Copy Demo URL</button>' +
                  `<a class="btn btn-sm" href="${{escHtml(r.demo_url)}}" target="_blank" rel="noopener noreferrer">Live Demo ↗</a>` +
                  '<button class="btn btn-sm url-copy-btn" type="button" data-url="' + escHtml(r.url) + '" data-label="Copy Repo URL">Copy Repo URL</button>' +
                  `<a class="btn btn-sm" href="${{escHtml(r.url)}}" target="_blank" rel="noopener noreferrer">Open Repo ↗</a>` +
                '</div>' +
              '</article>'
            );
          }}).join("") +
          '</div>'
        );
      }}

      const showHubs = activeFilter !== "repos";
      const filteredHubs = showHubs
        ? DATA.hubUrls.filter((h) => {{
            if (activeFilter !== "all" && h.group !== activeFilter) return false;
            if (!q) return true;
            return JSON.stringify(h).toLowerCase().includes(q);
          }})
        : [];

      if (filteredHubs.length > 0) {{
        htmlParts.push(
          '<div class="bank-subhead">' +
            '<span>Live GitHub Pages Hubs &amp; Interactive Assets</span>' +
            '<span>' + filteredHubs.length + ' / ' + DATA.hubUrls.length + ' pages</span>' +
          '</div>' +
          '<div class="url-grid">' +
          filteredHubs.map((h) => {{
            return (
              '<article class="url-card">' +
                '<div class="url-card-top">' +
                  '<span class="url-title">' + escHtml(h.title) + '</span>' +
                  '<span class="url-tag">' + escHtml(h.group_label) + '</span>' +
                '</div>' +
                '<div class="url-note">' + escHtml(h.note) + '</div>' +
                '<div class="url-mono">' + escHtml(h.url) + '</div>' +
                '<div class="url-actions">' +
                  '<button class="btn btn-rust btn-sm url-copy-btn" type="button" data-url="' + escHtml(h.url) + '" data-label="Copy URL">Copy URL</button>' +
                  `<a class="btn btn-sm" href="${{escHtml(h.url)}}" target="_blank" rel="noopener noreferrer">Open Live ↗</a>` +
                '</div>' +
              '</article>'
            );
          }}).join("") +
          '</div>'
        );
      }}

      if (htmlParts.length === 0) {{
        htmlParts.push('<p class="panel-sub">No matching repositories or live URLs for "' + escHtml(urlSearch.value.trim()) + '".</p>');
      }}

      bankContainer.innerHTML = htmlParts.join("");
      bankContainer.querySelectorAll(".url-copy-btn").forEach((btn) => {{
        btn.addEventListener("click", () => copyText(btn.dataset.url || "", btn, btn.dataset.label || "Copy URL"));
      }});
    }}

    urlSearch.addEventListener("input", renderUrlBank);
    filterPills.forEach((pill) => {{
      pill.addEventListener("click", () => {{
        activeFilter = pill.dataset.filter || "all";
        filterPills.forEach((p) => p.classList.toggle("active", p === pill));
        renderUrlBank();
      }});
    }});

    copyAllUrlsBtn.addEventListener("click", () => {{
      const lines = [
        "## Standalone Public Proof Repositories & Live Demos (9)",
        ...DATA.proofRepos.map((r) => "- " + r.name + " (" + r.tracks.join(", ") + "): Repo " + r.url + " | Demo " + r.demo_url),
        "",
        "## Live GitHub Pages Hubs & Interactive Tools (" + DATA.hubUrls.length + ")",
        ...DATA.hubUrls.map((h) => "- " + h.title + ": " + h.url),
      ];
      copyText(lines.join("\\n"), copyAllUrlsBtn, "Copy Full URL Index (MD)");
    }});

    renderUrlBank();
  }})();
  </script>
</body>
</html>
"""


def verify_generated_html(html_text: str) -> list[str]:
    """Enforce zero-CDN, zero-cliche, zero-green, LF-only invariants."""
    errors: list[str] = []
    if "\r\n" in html_text:
        errors.append("CRLF line endings detected")
    lower = html_text.lower()
    for cliche in BANNED_CLICHES:
        if cliche in lower:
            errors.append(f"Banned cliche found: {cliche}")
    for pat in EXTERNAL_CDN_PATTERNS:
        if re.search(pat, html_text, flags=re.IGNORECASE):
            errors.append(f"External CDN pattern matched: {pat}")
    for pat in GREEN_DISALLOWED_PATTERNS:
        m = re.search(pat, html_text, flags=re.IGNORECASE)
        if m:
            errors.append(f"Green color/token disallowed: {m.group(0)!r}")
    if "What This Does Not Show" not in html_text:
        errors.append("Missing explicit 'What This Does Not Show' section")
    return errors


def main() -> int:
    parsed = parse_distribution_kit(KIT_MD_PATH)
    html_out = build_html(parsed)
    errors = verify_generated_html(html_out)
    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    OUT_HTML_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_HTML_PATH.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(html_out)

    byte_len = len(html_out.encode("utf-8"))
    print(
        f"[OK] Wrote {OUT_HTML_PATH.relative_to(REPO_ROOT)} "
        f"({byte_len:,} bytes, zero-CDN, zero-cliche, zero-green, LF-only)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
