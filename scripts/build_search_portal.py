#!/usr/bin/env python3
"""Build the Signal Desk Unified Ecosystem Search & Quick-Jump Portal.

Generates:
  - docs/ecosystem_search_index.json (deterministic structured index, LF-only)
  - docs/search.html (zero-CDN Signal Desk Ink-and-Paper portal, zero green, LF-only)

Indexes 80+ structured entries across 5 categories:
  1. Live Hubs & Tools (Portfolio, Fortune 1000, All-Market, Startup Atlas, 3 Proof Demos)
  2. Proof Repos (all 9 standalone public engineering proof repos with CI receipts)
  3. Career Tracks (all 17 tracks JF01-JF12, NE01-NE05 with Apply, Resume, and Pack links)
  4. Flagship F1000 Accounts (all 20 target enterprises with Brief & Lookup links)
  5. Interview Packs (all 12 JF01-JF12 packs linking to All-Market Interview Simulator)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
INDEX_JSON_PATH = DOCS_DIR / "ecosystem_search_index.json"
SEARCH_HTML_PATH = DOCS_DIR / "search.html"

SCHEMA_VERSION = "ai_engineering_portfolio.ecosystem_search_index.v1"

PORTFOLIO_LIVE_BASE = "https://mehtama1234.github.io/ai-engineering-portfolio/docs"
F1000_LIVE_BASE = "https://mehtama1234.github.io/fortune-1000-ai-jobs"
F1000_BRIEF_BASE = "https://github.com/mehtama1234/fortune-1000-ai-jobs/blob/main/reports/target-briefs"
ALL_MARKET_LIVE_BASE = "https://mehtama1234.github.io/all-market-ai-jobs"
STARTUP_ATLAS_LIVE_BASE = "https://mehtama1234.github.io/ai-market-intelligence-atlas"
GITHUB_OWNER = "https://github.com/mehtama1234"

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

QUICK_SUGGESTIONS: list[str] = [
    "CUDA",
    "HIPAA",
    "Nvidia",
    "salary",
    "JF08",
    "resume",
    "trends",
    "open data",
]

CATEGORIES: list[dict[str, str]] = [
    {"id": "all", "label": "All Categories"},
    {"id": "hubs", "label": "Live Hubs & Tools"},
    {"id": "repos", "label": "Proof Repos"},
    {"id": "tracks", "label": "Career Tracks"},
    {"id": "f1000", "label": "Flagship F1000"},
    {"id": "interviews", "label": "Interview Packs"},
]


def _make_entry(
    *,
    entry_id: str,
    category: str,
    badge: str,
    title: str,
    subtitle: str,
    summary: str,
    url: str,
    external: bool,
    tags: list[str],
    keywords: list[str],
    links: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "id": entry_id,
        "category": category,
        "badge": badge,
        "title": title,
        "subtitle": subtitle,
        "summary": summary,
        "url": url,
        "external": external,
        "tags": tags,
        "keywords": keywords,
        "links": links or [],
    }


def build_hub_entries() -> list[dict[str, Any]]:
    """All live hubs, local docs tools, open-data feeds, and 3 interactive proof demos."""
    raw_hubs: list[tuple[str, str, str, str, str, str, bool, list[str], list[str]]] = [
        # Portfolio Hub (Local + Live GitHub Pages)
        (
            "hub-portfolio-index",
            "Portfolio Hub",
            "AI Engineering Portfolio Hub",
            "docs/index.html · Unified Command Center",
            "Central entry point connecting 17 career playbooks, 23,893 empirical market postings, 136-slide keynote suite, and 9 standalone proof repositories.",
            "index.html",
            False,
            ["Portfolio", "Command Center", "Zero-CDN"],
            ["hub", "home", "index", "portfolio", "command center", "23893", "overview"],
        ),
        (
            "hub-portfolio-search",
            "Search Portal",
            "Unified Ecosystem Search & Quick-Jump Portal",
            "docs/search.html · Instant Client-Side Search",
            "Zero-CDN weighted search across all live hubs, 9 proof repos, 17 career tracks, 20 flagship F1000 accounts, and 12 technical interview packs.",
            "search.html",
            False,
            ["Search", "Quick-Jump", "Zero-CDN"],
            ["search", "find", "lookup", "portal", "index", "quick jump"],
        ),
        (
            "hub-portfolio-tour",
            "Recruiter Tour",
            "90-Second Recruiter Tour",
            "docs/tour.html · Executive Walkthrough",
            "Fast 90-second guided inspection of verified proof receipts, market data coverage, and track alignment for technical recruiters and hiring managers.",
            "tour.html",
            False,
            ["Recruiter", "Walkthrough", "90-Second"],
            ["tour", "recruiter", "hiring manager", "walkthrough", "fast"],
        ),
        (
            "hub-portfolio-exec-sheet",
            "Print PDF",
            "1-Page Executive Sheet",
            "docs/executive-sheet.html · Letter/A4 Print-Ready",
            "Single-page print-to-PDF summary of the 23,893-posting empirical census, 17 career tracks, and 9 standalone engineering proof repositories.",
            "executive-sheet.html",
            False,
            ["Executive", "Print PDF", "1-Pager"],
            ["executive", "one pager", "pdf", "print", "summary", "board", "sheet"],
        ),
        (
            "hub-portfolio-downloads",
            "PDF Library",
            "Unified Print & PDF Download Library (54 PDFs)",
            "docs/downloads.html · 54 US-Letter Print-Ready PDFs",
            "Zero-CDN searchable vault of all 54 print-ready US-Letter PDFs across the 3 hubs: 5 executive decks & reports, 17/17 track resume blueprints, 20/20 flagship F1000 briefs, and 12/12 5-round interview packs.",
            "downloads.html",
            False,
            ["54 PDFs", "Downloads", "US-Letter"],
            ["pdf", "downloads", "library", "print", "resumes", "briefs", "interview packs", "keynote", "executive", "54"],
        ),
        (
            "hub-portfolio-ecosystem-status",
            "Audit Receipt",
            "Live Ecosystem Map & Verification Receipt",
            "docs/ecosystem-status.html · SHA-256 Audit",
            "Deterministic local verification ledger auditing all docs HTML pages for zero CDN, zero cliches, LF line endings, and expansion.sqlite SHA-256 integrity.",
            "ecosystem-status.html",
            False,
            ["Verification", "SHA-256", "Sitemap"],
            ["status", "ecosystem", "receipt", "audit", "sha256", "sqlite", "sitemap", "manifest"],
        ),
        (
            "hub-portfolio-proofs",
            "Proofs",
            "9-Repo Engineering Proofs Showcase",
            "docs/proofs.html · Verified CI Receipts",
            "Interactive showcase of all 9 standalone proof repositories with track filters, verified CI numbers, live demo links, and explicit engineering boundaries.",
            "proofs.html",
            False,
            ["Proofs", "9 Repos", "CI Receipts"],
            ["proofs", "repositories", "repos", "ci", "receipts", "benchmarks", "boundaries"],
        ),
        (
            "hub-portfolio-evidence",
            "Evidence",
            "17-Track Evidence Proof Matrix",
            "docs/evidence.html · Role-to-Repo Mapping",
            "Maps all 17 career tracks (JF01-JF12 and NE01-NE05) to concrete repository artifacts, test suites, and verifiable engineering evidence.",
            "evidence.html",
            False,
            ["Evidence", "17 Tracks", "Matrix"],
            ["evidence", "matrix", "proofs", "mapping", "tracks", "verification"],
        ),
        (
            "hub-portfolio-architecture",
            "Architecture",
            "Flagship Architecture Walkthrough",
            "docs/architecture.html · System Design Deep-Dive",
            "Interactive technical walkthrough of the multi-tenant AI Platform Mesh control plane, routing, spend caps, BYOK isolation, and proof receipts.",
            "architecture.html",
            False,
            ["Architecture", "Control Plane", "Mesh"],
            ["architecture", "design", "mesh", "control plane", "byok", "routing", "429"],
        ),
        (
            "hub-portfolio-keynotes-index",
            "Keynotes",
            "Keynote Series Library (136 Slides)",
            "docs/keynotes/index.html · 11-Deck Suite",
            "Zero-CDN 136-slide executive and technical keynote library covering agents, security, inference, RAG, post-training, physical AI, GPU kernels, and sovereign AI.",
            "keynotes/index.html",
            False,
            ["Keynotes", "136 Slides", "Decks"],
            ["keynotes", "slides", "presentations", "decks", "136", "executive"],
        ),
        (
            "hub-portfolio-keynote-html",
            "Flagship Deck",
            "State of Production AI 2026 Flagship Keynote (HTML)",
            "docs/keynotes/00_state_of_production_ai_2026_keynote.html",
            "16-slide flagship interactive HTML deck synthesizing 23,893 live AI job postings, payroll hierarchy, FinOps caps, and 4-stakeholder governance.",
            "keynotes/00_state_of_production_ai_2026_keynote.html",
            False,
            ["Keynote", "2026", "HTML Deck"],
            ["flagship", "keynote", "state of production ai", "2026", "html", "slides"],
        ),
        (
            "hub-portfolio-keynote-pdf",
            "PDF Export",
            "State of Production AI 2026 Flagship Keynote (PDF)",
            "docs/keynotes/00_state_of_production_ai_2026_keynote.pdf",
            "Print-ready PDF export of the flagship State of Production AI 2026 executive keynote deck.",
            "keynotes/00_state_of_production_ai_2026_keynote.pdf",
            False,
            ["Keynote", "PDF", "Executive"],
            ["pdf", "keynote", "download", "print", "slides", "deck"],
        ),
        (
            "hub-portfolio-taxonomy",
            "Taxonomy",
            "17-Track & 90-Topic Interactive Taxonomy",
            "docs/keynotes/taxonomy.html · JF01-NE05",
            "Structured taxonomy across 12 technical tracks (JF01-JF12) and 5 executive, legal, FinOps, enablement, and public-sector tracks (NE01-NE05).",
            "keynotes/taxonomy.html",
            False,
            ["Taxonomy", "90 Topics", "17 Tracks"],
            ["taxonomy", "topics", "jf01", "ne05", "skills", "curriculum"],
        ),
        (
            "hub-portfolio-distribution",
            "Distribution",
            "Launch & Distribution Studio",
            "docs/keynotes/distribution.html · Outreach Kit",
            "Ready-to-publish launch threads, executive outreach notes, recruiter briefings, and verified ecosystem link kit.",
            "keynotes/distribution.html",
            False,
            ["Distribution", "Outreach", "Launch"],
            ["distribution", "launch", "outreach", "linkedin", "threads", "recruiter"],
        ),
        (
            "hub-portfolio-career-kit",
            "Career Kit",
            "17-Track Career Command Center",
            "docs/career-kit/index.html · Matcher & 51 Drills",
            "60-second role matcher, 17 full role playbooks, 51 timed 45-minute war-room drills with rubrics, and printable cheat sheets.",
            "career-kit/index.html",
            False,
            ["Career Kit", "51 Drills", "Role Matcher"],
            ["career", "matcher", "drills", "playbooks", "interview prep", "cheat sheet"],
        ),
        (
            "hub-portfolio-apply",
            "Apply Packs",
            "17-Track Ready-to-Apply Command Center",
            "docs/career-kit/apply.html · Outreach & Proof Checklists",
            "Role-specific outreach packets, recruiter notes, proof checklists, and direct Markdown downloads for all 17 career tracks.",
            "career-kit/apply.html",
            False,
            ["Apply Packs", "17 Tracks", "Outreach"],
            ["apply", "application", "outreach", "packets", "recruiter", "cover note"],
        ),
        (
            "hub-portfolio-resume",
            "Resume",
            "1-Page ATS-Ready Resume Builder",
            "docs/career-kit/resume-builder.html · Print-to-PDF & JSON",
            "Zero-CDN interactive 1-page resume blueprint composer pre-wired with verified proof receipts for all 17 tracks, print-to-PDF, and JSON export.",
            "career-kit/resume-builder.html",
            False,
            ["Resume", "ATS", "Print PDF"],
            ["resume", "cv", "ats", "builder", "blueprint", "pdf", "bullets"],
        ),
        (
            "hub-portfolio-tracker",
            "Tracker",
            "Application & Outreach Pipeline Tracker",
            "docs/career-kit/tracker.html · Local-First Pipeline",
            "Local-first application pipeline tracker pre-seeded with all 20 flagship Fortune 1000 target enterprises (422 live roles), JSON/CSV export, and stage tracking.",
            "career-kit/tracker.html",
            False,
            ["Tracker", "F1000", "Pipeline"],
            ["tracker", "pipeline", "crm", "applications", "stages", "csv", "outreach"],
        ),
        (
            "hub-portfolio-pitch-coach",
            "Pitch Coach",
            "90-Second Executive Pitch & Architecture Teleprompter",
            "docs/career-kit/pitch-coach.html · 9 Proof Repos + 17 Tracks",
            "Zero-CDN 90-second countdown teleprompter with live WPM pacing, copyable scripts, and 3 Staff/VP follow-up Q&As anchored in verified CI receipts for all 9 proof repos and 17 career tracks.",
            "career-kit/pitch-coach.html",
            False,
            ["Pitch Coach", "Teleprompter", "90-Second"],
            ["pitch", "teleprompter", "coach", "90 second", "walkthrough", "executive", "interview", "q&a", "wpm"],
        ),
        (
            "hub-portfolio-case-study-studio",
            "Memo Studio",
            "30/60/90-Day Execution Plan & System Design Memo Studio",
            "docs/career-kit/case-study-studio.html · 17 Tracks + 9 Proof Repos",
            "Zero-CDN print-ready 30/60/90-day execution plan and 1-page system design take-home memo studio with enterprise presets, failure-mode tables, US Letter/A4 PDF print, and Markdown export.",
            "career-kit/case-study-studio.html",
            False,
            ["30/60/90 Plan", "System Design", "Print PDF"],
            ["30/60/90", "case study", "system design", "memo", "take-home", "execution plan", "failure mode", "pdf", "markdown"],
        ),
        # Fortune 1000 AI Jobs Hub (7 live URLs)
        (
            "hub-f1000-dashboard",
            "F1000 Hub",
            "Fortune 1000 AI Jobs Dashboard",
            f"{F1000_LIVE_BASE}/ · 1,000 Audited Enterprises",
            "Public ATS audit of all 1,000 Fortune 1000 enterprises with 1,203 live AI postings, 1,043 full JDs (86.70%), and 307 disclosed salaries (25.52%).",
            f"{F1000_LIVE_BASE}/",
            True,
            ["Fortune 1000", "1,203 Roles", "Enterprise"],
            ["fortune 1000", "f1000", "enterprise", "dashboard", "jobs", "salary", "ats"],
        ),
        (
            "hub-f1000-briefs",
            "F1000 Briefs",
            "Fortune 1000 Flagship Target Briefs",
            f"{F1000_LIVE_BASE}/target-briefs.html · 20 Flagship Accounts",
            "Deep target briefs for all 20 flagship Fortune 1000 enterprises (422 live roles) mapping open AI roles, technical stack signals, proof repos, and tailored outreach angles.",
            f"{F1000_LIVE_BASE}/target-briefs.html",
            True,
            ["Fortune 1000", "Target Briefs", "Outreach"],
            ["target briefs", "f1000", "nvidia", "booz allen", "mckesson", "capital one", "visa", "general mills", "outreach"],
        ),
        (
            "hub-f1000-sectors",
            "F1000 Matrix",
            "Fortune 1000 21-Sector Opportunity Matrix",
            f"{F1000_LIVE_BASE}/sectors.html · 0 Opaque Sectors",
            "Cross-sector scorecard across all 21 Fortune 1000 industries showing AI hiring velocity, JD coverage, and disclosed salary distributions.",
            f"{F1000_LIVE_BASE}/sectors.html",
            True,
            ["Fortune 1000", "21 Sectors", "Scorecard"],
            ["sectors", "industries", "healthcare", "financials", "semiconductors", "matrix", "salary"],
        ),
        (
            "hub-f1000-lookup",
            "F1000 Lookup",
            "1,000-Company Fortune 1000 Lookup",
            f"{F1000_LIVE_BASE}/company-lookup.html · Instant Enterprise Lookup",
            "Instant lookup across all 1,000 audited Fortune 1000 companies with ATS platform status, open AI requisition counts, and sector tags.",
            f"{F1000_LIVE_BASE}/company-lookup.html",
            True,
            ["Fortune 1000", "1,000 Companies", "Lookup"],
            ["company lookup", "f1000", "search companies", "ats", "enterprise", "directory"],
        ),
        (
            "hub-f1000-trends",
            "F1000 Trends",
            "Fortune 1000 AI Hiring Trends",
            f"{F1000_LIVE_BASE}/trends.html · Longitudinal Velocity",
            "Longitudinal Fortune 1000 AI hiring trends, sector velocity shifts, track concentration, and salary disclosure movement.",
            f"{F1000_LIVE_BASE}/trends.html",
            True,
            ["Fortune 1000", "Trends", "Velocity"],
            ["trends", "hiring trends", "velocity", "f1000", "salary", "longitudinal", "growth"],
        ),
        (
            "hub-f1000-open-data",
            "Open Data",
            "Fortune 1000 Open Data & Feeds",
            f"{F1000_LIVE_BASE}/open-data.html · JSON/CSV & Checksums",
            "Downloadable public JSON and CSV census datasets, field schemas, and SHA-256 checksums for the Fortune 1000 AI hiring audit.",
            f"{F1000_LIVE_BASE}/open-data.html",
            True,
            ["Open Data", "Fortune 1000", "JSON / CSV"],
            ["open data", "dataset", "download", "csv", "json", "api", "f1000", "schema", "checksum"],
        ),
        (
            "hub-f1000-roles",
            "F1000 Roles",
            "Fortune 1000 Live AI Role Explorer",
            f"{F1000_LIVE_BASE}/roles.html · 1,203 Live Enterprise Postings",
            "Filterable explorer across all 1,203 live Fortune 1000 AI requisitions by company, sector, track (JF01-JF12), seniority, and disclosed salary range.",
            f"{F1000_LIVE_BASE}/roles.html",
            True,
            ["Fortune 1000", "Role Explorer", "1,203 Roles"],
            ["roles", "f1000 roles", "job explorer", "requisitions", "fortune 1000", "salary", "filter"],
        ),
        # All-Market AI Jobs Hub (10 live URLs)
        (
            "hub-allmarket-atlas",
            "All-Market Hub",
            "All-Market AI Jobs Atlas",
            f"{ALL_MARKET_LIVE_BASE}/ · 1,362 Live Roles",
            "Cross-market empirical AI hiring census covering 1,362 live AI postings with 1,355 full JDs (99.49%) and 375 disclosed salaries (27.53%).",
            f"{ALL_MARKET_LIVE_BASE}/",
            True,
            ["All-Market", "1,362 Roles", "99.49% Full JD"],
            ["all market", "jobs", "atlas", "census", "salary", "open market", "hiring"],
        ),
        (
            "hub-allmarket-interviews",
            "Simulator",
            "12-Track AI Engineering Interview Simulator",
            f"{ALL_MARKET_LIVE_BASE}/interviews.html · 5 Rounds x 12 Tracks",
            "Interactive 12-track (JF01-JF12), 5-round technical interview simulator grounded in real JD frequencies with explicit scoring rubrics.",
            f"{ALL_MARKET_LIVE_BASE}/interviews.html",
            True,
            ["Interviews", "12 Tracks", "5 Rounds"],
            ["interview", "simulator", "rubric", "practice", "questions", "jf01", "jf12", "prep"],
        ),
        (
            "hub-allmarket-comp",
            "Comp Benchmark",
            "AI Compensation & Offer Benchmark",
            f"{ALL_MARKET_LIVE_BASE}/comp-benchmark.html · Disclosed Salary Bands",
            "Zero-CDN compensation and offer benchmark calculator anchored to 682 disclosed salary bands across All-Market and Fortune 1000 AI postings.",
            f"{ALL_MARKET_LIVE_BASE}/comp-benchmark.html",
            True,
            ["Compensation", "Salary", "Benchmark"],
            ["salary", "compensation", "comp", "offer", "pay", "bands", "negotiation", "benchmark"],
        ),
        (
            "hub-allmarket-skills",
            "Skills Matrix",
            "Empirical AI Skills Co-Occurrence Matrix",
            f"{ALL_MARKET_LIVE_BASE}/skills-matrix.html · Full-JD Signal",
            "Empirical frequency and co-occurrence matrix of production AI tools, frameworks, and compliance skills extracted from full job descriptions.",
            f"{ALL_MARKET_LIVE_BASE}/skills-matrix.html",
            True,
            ["Skills", "Co-Occurrence", "Full JD"],
            ["skills", "matrix", "pytorch", "cuda", "rag", "kubernetes", "triton", "requirements"],
        ),
        (
            "hub-allmarket-matcher",
            "Job Matcher",
            "Profile-to-Live-Job Matcher",
            f"{ALL_MARKET_LIVE_BASE}/matcher.html · Client-Side Ranking",
            "Client-side skill and track matcher ranking live All-Market AI job postings against your technical background and target compensation.",
            f"{ALL_MARKET_LIVE_BASE}/matcher.html",
            True,
            ["Matcher", "Live Jobs", "Ranking"],
            ["matcher", "match", "profile", "jobs", "skills", "fit", "ranking"],
        ),
        (
            "hub-allmarket-trends",
            "All-Market Trends",
            "All-Market AI Hiring Trends",
            f"{ALL_MARKET_LIVE_BASE}/trends.html · Track & Comp Velocity",
            "Longitudinal All-Market AI demand trends, track growth rates, remote vs. hybrid mix, and disclosed salary movement.",
            f"{ALL_MARKET_LIVE_BASE}/trends.html",
            True,
            ["All-Market", "Trends", "Salary"],
            ["trends", "hiring trends", "all market", "growth", "salary", "velocity", "remote"],
        ),
        (
            "hub-allmarket-open-data",
            "Open Data",
            "All-Market Open Data & Feeds",
            f"{ALL_MARKET_LIVE_BASE}/open-data.html · JSON/CSV & Rollups",
            "Downloadable public JSON and CSV datasets, 12-track rollups, salary tables, and SHA-256 checksums for the All-Market AI hiring census.",
            f"{ALL_MARKET_LIVE_BASE}/open-data.html",
            True,
            ["Open Data", "All-Market", "JSON / CSV"],
            ["open data", "dataset", "download", "csv", "json", "salary", "all market", "feeds"],
        ),
        (
            "hub-allmarket-cross-census",
            "Cross-Census",
            "Cross-Census AI Market Comparison",
            f"{ALL_MARKET_LIVE_BASE}/cross-census.html · Startup vs F1000 vs Open Market",
            "Side-by-side empirical comparison of Startup ATS (21,328), Fortune 1000 (1,203), and All-Market (1,362) AI hiring demand, skill signals, and salary bands.",
            f"{ALL_MARKET_LIVE_BASE}/cross-census.html",
            True,
            ["Cross-Census", "23,893 Roles", "Comparison"],
            ["cross census", "comparison", "startup", "fortune 1000", "all market", "salary", "23893"],
        ),
        (
            "hub-allmarket-negotiation",
            "Negotiation",
            "AI Offer & Compensation Negotiation Workbench",
            f"{ALL_MARKET_LIVE_BASE}/negotiation.html · Offer Strategy & Counter-Offer Calculator",
            "Empirical offer evaluation and counter-offer negotiation workbench grounded in verified AI compensation bands across Startup, Fortune 1000, and Open-Market tracks.",
            f"{ALL_MARKET_LIVE_BASE}/negotiation.html",
            True,
            ["Negotiation", "Offer", "Compensation"],
            ["negotiation", "offer", "salary", "equity", "counter-offer", "comp", "total comp", "bands"],
        ),
        (
            "hub-allmarket-employers",
            "Employers",
            "All-Market AI Employers Directory",
            f"{ALL_MARKET_LIVE_BASE}/employers.html · Hiring Employer Profiles & Salary Coverage",
            "Searchable directory of active All-Market AI hiring employers ranked by live role volume, track breadth, remote/hybrid mix, and disclosed salary coverage.",
            f"{ALL_MARKET_LIVE_BASE}/employers.html",
            True,
            ["All-Market", "Employers", "Directory"],
            ["employers", "companies", "all market", "directory", "hiring", "salary", "remote"],
        ),
        # Startup ATS Atlas (1 live URL)
        (
            "hub-startup-atlas",
            "Startup Atlas",
            "AI Market Intelligence Atlas (Startup ATS)",
            f"{STARTUP_ATLAS_LIVE_BASE}/ · 21,328 Wave 5 Postings",
            "Startup ATS intelligence universe covering 21,328 Wave 5 live postings across 670 AI startups, 389 ATS boards, 140 dossiers, 180 patents, and 120 papers.",
            f"{STARTUP_ATLAS_LIVE_BASE}/",
            True,
            ["Startups", "21,328 Roles", "670 Companies"],
            ["startup", "atlas", "ats", "21328", "dossiers", "patents", "papers", "wave 5"],
        ),
        # Interactive Proof Demos (3 live URLs)
        (
            "hub-demo-triton",
            "JF06 Live Demo",
            "Triton Kernel Lab — Live H100/B200 Roofline Demo",
            "https://mehtama1234.github.io/triton-kernel-lab/",
            "Interactive H100 SXM5 / B200 SXM roofline explorer demonstrating fused RMSNorm (2.5x HBM reduction) and tiled FlashAttention (33.0x HBM reduction).",
            "https://mehtama1234.github.io/triton-kernel-lab/",
            True,
            ["JF06", "CUDA / Triton", "Live Demo"],
            ["triton", "cuda", "gpu", "kernel", "roofline", "h100", "b200", "flashattention", "rmsnorm", "demo"],
        ),
        (
            "hub-demo-silicon",
            "JF07 Live Demo",
            "Silicon Roofline RTL — Live 4x4 INT8 Systolic Array Demo",
            "https://mehtama1234.github.io/silicon-roofline-rtl/",
            "Cycle-accurate 4x4 INT8 systolic array wave-front explorer and 7nm weight-stationary SRAM energy-savings simulator (11.9x energy reduction).",
            "https://mehtama1234.github.io/silicon-roofline-rtl/",
            True,
            ["JF07", "SystemVerilog", "Live Demo"],
            ["silicon", "rtl", "systemverilog", "systolic", "int8", "asic", "7nm", "sram", "hardware", "demo"],
        ),
        (
            "hub-demo-physai",
            "JF08 Live Demo",
            "PhysAI Safety Sim — Live CBF Safety Shield Replay",
            "https://mehtama1234.github.io/physai-safety-sim/",
            "Interactive stopping-distance Control Barrier Function (CBF) safety shield replay comparing 100.0% (200/200) safety vs. 35.85% compounding failure law.",
            "https://mehtama1234.github.io/physai-safety-sim/",
            True,
            ["JF08", "Robotics / CBF", "Live Demo"],
            ["jf08", "robotics", "physical ai", "cbf", "control barrier", "ros2", "safety", "demo"],
        ),
    ]

    entries: list[dict[str, Any]] = []
    for eid, badge, title, subtitle, summary, url, ext, tags, keywords in raw_hubs:
        links: list[dict[str, Any]] = [
            {"label": "Open Page" if not ext else "Open Live Hub", "url": url, "external": ext}
        ]
        if not ext:
            links.append(
                {
                    "label": "Live GitHub Pages",
                    "url": f"{PORTFOLIO_LIVE_BASE}/{url}",
                    "external": True,
                }
            )
        entries.append(
            _make_entry(
                entry_id=eid,
                category="hubs",
                badge=badge,
                title=title,
                subtitle=subtitle,
                summary=summary,
                url=url,
                external=ext,
                tags=tags,
                keywords=keywords,
                links=links,
            )
        )
    return entries


def build_repo_entries() -> list[dict[str, Any]]:
    """All 9 standalone public engineering proof repos with verified receipts & track tags."""
    repos: list[dict[str, Any]] = [
        {
            "num": "01",
            "slug": "ai-platform-mesh",
        "live_demo_url": "https://mehtama1234.github.io/ai-platform-mesh/",
            "title": "AI Platform Mesh",
            "domain": "Multi-Tenant Control Plane & Agentic Runtime",
            "tracks": ["JF04", "JF05", "JF11", "NE01", "NE05"],
            "receipt": "24/24 pre-release gates passing · 41 ms p95 routing · hard HTTP 429 spend caps · zero-leak BYOK studio · SHA-256 Proof Receipts.",
            "keywords": ["control plane", "agents", "finops", "429", "byok", "multi-tenant", "pilot", "latency", "p95", "sha256"],
        },
        {
            "num": "02",
            "slug": "trustplane-firewall",
        "live_demo_url": "https://mehtama1234.github.io/trustplane-firewall/",
            "title": "TrustPlane Firewall",
            "domain": "Runtime Prompt-Injection & Policy Shield",
            "tracks": ["JF09", "JF02", "NE02", "NE05"],
            "receipt": "41/42 adversarial probes blocked · 1 explicit logged bypass · 64/64 deterministic tests passing.",
            "keywords": ["security", "firewall", "prompt injection", "red team", "guardrails", "owasp", "model risk", "sr 11-7", "safety"],
        },
        {
            "num": "03",
            "slug": "inferlens-bench",
        "live_demo_url": "https://mehtama1234.github.io/inferlens-bench/",
            "title": "InferLens Bench",
            "domain": "Inference Roofline, KV-Cache & Failover Economics",
            "tracks": ["JF05", "JF06", "JF07", "NE03"],
            "receipt": "Deterministic prefill/decode roofline · analytical KV-cache sizing · multi-region failover cost per 1M tokens.",
            "keywords": ["inference", "kv-cache", "roofline", "vllm", "sglang", "tensorrt", "finops", "latency", "serving", "failover", "tokens"],
        },
        {
            "num": "04",
            "slug": "vericite-rag",
        "live_demo_url": "https://mehtama1234.github.io/vericite-rag/",
            "title": "VeriCite RAG",
            "domain": "Citation-Verified Retrieval & Abstention",
            "tracks": ["JF03", "JF10", "JF11", "NE02"],
            "receipt": "Strict claim-to-source span verification · deterministic abstention + human escalation queue on low evidence.",
            "keywords": ["rag", "retrieval", "citations", "grounding", "abstention", "hallucination", "escalation", "provenance"],
        },
        {
            "num": "05",
            "slug": "clinical-audit-workbench",
        "live_demo_url": "https://mehtama1234.github.io/clinical-audit-workbench/",
            "title": "Clinical Audit Workbench",
            "domain": "HIPAA Safe Harbor & 21 CFR Part 11",
            "tracks": ["JF10", "JF09", "NE02"],
            "receipt": "HIPAA Safe Harbor identifier redaction · 21 CFR Part 11 hash-chained tamper-evident audit exports (synthetic fixtures).",
            "keywords": ["hipaa", "phi", "pii", "21 cfr part 11", "clinical", "healthcare", "fda", "audit", "redaction", "compliance", "pharma"],
        },
        {
            "num": "06",
            "slug": "dataforge-align",
        "live_demo_url": "https://mehtama1234.github.io/dataforge-align/",
            "title": "DataForge Align",
            "domain": "Preference Data Curation & Controlled DPO Sweep",
            "tracks": ["JF01", "JF02", "JF03"],
            "receipt": "Controlled DPO ablation: uncleaned 81.25% -> cleaned 100.0% holdout accuracy (+18.75 pts) · 6x holdout loss reduction.",
            "keywords": ["dpo", "rlhf", "grpo", "post-training", "alignment", "preference data", "curation", "ablation", "pytorch"],
        },
        {
            "num": "07",
            "slug": "triton-kernel-lab",
            "title": "Triton Kernel Lab",
            "domain": "Fused GPU Kernels & H100/B200 Roofline",
            "tracks": ["JF06", "JF01", "JF05"],
            "live_demo_url": "https://mehtama1234.github.io/triton-kernel-lab/",
            "receipt": "@triton.jit fused RMSNorm (2.5x HBM reduction) · SRAM-tiled FlashAttention (33.0x HBM, max_abs_err < 1e-12) · H100/B200 roofline.",
            "keywords": ["cuda", "triton", "gpu", "kernels", "flashattention", "rmsnorm", "h100", "b200", "hbm", "compiler", "roofline"],
        },
        {
            "num": "08",
            "slug": "silicon-roofline-rtl",
            "title": "Silicon Roofline RTL",
            "domain": "Synthesizable SystemVerilog Systolic Array & 7nm Energy",
            "tracks": ["JF07", "JF06", "NE03"],
            "live_demo_url": "https://mehtama1234.github.io/silicon-roofline-rtl/",
            "receipt": "Synthesizable 4x4 INT8 systolic array (mac_pe.sv, systolic_4x4.sv) · bit-exact verifier (0 bit mismatches) · 7nm 11.9x WS energy savings.",
            "keywords": ["systemverilog", "rtl", "silicon", "asic", "systolic", "int8", "hardware", "accelerator", "7nm", "sram", "ppa"],
        },
        {
            "num": "09",
            "slug": "physai-safety-sim",
            "title": "PhysAI Safety Sim",
            "domain": "Control Barrier Function Shield & ROS2 Telemetry",
            "tracks": ["JF08", "NE05"],
            "live_demo_url": "https://mehtama1234.github.io/physai-safety-sim/",
            "receipt": "Stopping-distance CBF safety shield: 100.0% (200/200) episode safety vs 0.95^20 = 35.85% compounding failure law · ROS2 JSONL telemetry.",
            "keywords": ["robotics", "physical ai", "cbf", "control barrier", "ros2", "kinematics", "safety", "sim-to-real", "jf08"],
        },
    ]

    entries: list[dict[str, Any]] = []
    for r in repos:
        repo_url = f"{GITHUB_OWNER}/{r['slug']}"
        links: list[dict[str, Any]] = [
            {"label": "GitHub Repo", "url": repo_url, "external": True},
            {"label": "Proofs Showcase", "url": "proofs.html", "external": False},
        ]
        if r.get("live_demo_url"):
            links.insert(
                0,
                {"label": "Live Demo", "url": str(r["live_demo_url"]), "external": True},
            )
        entries.append(
            _make_entry(
                entry_id=f"repo-{r['slug']}",
                category="repos",
                badge=f"PROOF {r['num']}",
                title=f"{r['title']} ({r['slug']})",
                subtitle=r["domain"],
                summary=r["receipt"],
                url=repo_url,
                external=True,
                tags=list(r["tracks"]),
                keywords=[r["slug"], r["title"].lower(), *r["tracks"], *r["keywords"]],
                links=links,
            )
        )
    return entries


def build_track_entries() -> list[dict[str, Any]]:
    """All 17 career tracks (JF01-JF12, NE01-NE05) with Apply, Resume, and Pack links."""
    tracks: list[tuple[str, str, str, list[str], list[str]]] = [
        (
            "JF01",
            "Frontier Research & Pre-Training",
            "AI Research & Pre-Training Systems Engineer | Data Quality, Scaling Laws & Alignment",
            ["dataforge-align", "triton-kernel-lab", "inferlens-bench"],
            ["pytorch", "pre-training", "scaling laws", "dpo", "rlhf", "flashattention", "cuda", "data curation", "synthetic data", "evals", "resume"],
        ),
        (
            "JF02",
            "Post-Training, RL & Alignment",
            "Post-Training & RL Alignment Engineer | Preference Data Curation, DPO/GRPO & Eval Harnesses",
            ["dataforge-align", "trustplane-firewall", "vericite-rag"],
            ["rlhf", "dpo", "grpo", "preference data", "reward modeling", "red-teaming", "regression evals", "alignment", "resume"],
        ),
        (
            "JF03",
            "Applied AI, RAG & Data Science",
            "Applied AI & Grounded RAG Engineer | Citation Verification, Abstention & Production Evals",
            ["vericite-rag", "ai-platform-mesh", "dataforge-align"],
            ["rag", "vector search", "citation verification", "python", "evals", "bedrock", "azure openai", "sql", "fastapi", "resume"],
        ),
        (
            "JF04",
            "Agents & Autonomous Coding",
            "Agentic Systems & Harness Engineer | Tool-Use Control Planes, Guardrails & Regression Gates",
            ["ai-platform-mesh", "trustplane-firewall", "vericite-rag"],
            ["agents", "agentic", "mcp", "tool use", "langgraph", "sandbox", "coding agents", "human-in-the-loop", "harness", "resume"],
        ),
        (
            "JF05",
            "Inference, Serving & AI Platform",
            "AI Platform & Inference Systems Engineer | Roofline Sizing, Tail Latency & Multi-Tenant FinOps",
            ["ai-platform-mesh", "inferlens-bench", "triton-kernel-lab"],
            ["vllm", "sglang", "tensorrt", "kv-cache", "continuous batching", "kubernetes", "finops", "p95", "latency", "roofline", "resume"],
        ),
        (
            "JF06",
            "GPU Kernels, Compilers & Training Infra",
            "GPU Kernel & AI Compiler Engineer | Triton Fusion, Tiled FlashAttention & HBM Roofline Modeling",
            ["triton-kernel-lab", "inferlens-bench", "silicon-roofline-rtl"],
            ["cuda", "triton", "kernel fusion", "flashattention", "mlir", "llvm", "hbm3e", "h100", "b200", "roofline", "distributed training", "resume"],
        ),
        (
            "JF07",
            "AI Hardware & Custom Silicon",
            "AI Hardware & Accelerator Architecture Engineer | SystemVerilog Systolic Arrays & Energy-Per-Op Modeling",
            ["silicon-roofline-rtl", "triton-kernel-lab", "inferlens-bench"],
            ["systemverilog", "rtl", "systolic array", "int8", "fp8", "hbm", "sram", "ppa", "asic", "accelerator", "silicon", "resume"],
        ),
        (
            "JF08",
            "Robotics & Physical AI",
            "Robotics & Physical AI Safety Engineer | Control Barrier Functions, Kinematics & Sim-to-Real Verification",
            ["physai-safety-sim", "inferlens-bench", "ai-platform-mesh"],
            ["robotics", "physical ai", "cbf", "control barrier functions", "sim-to-real", "kinematics", "ros2", "edge inference", "safety", "resume"],
        ),
        (
            "JF09",
            "Security, Safety & Model Risk",
            "AI Security & Model Risk Engineer | Runtime Prompt-Injection Firewalls, Red-Teaming & Audit Trails",
            ["trustplane-firewall", "clinical-audit-workbench", "ai-platform-mesh"],
            ["security", "prompt injection", "red-teaming", "sr 11-7", "model risk", "nist ai rmf", "owasp", "audit logging", "guardrails", "resume"],
        ),
        (
            "JF10",
            "Clinical, Bio & Regulated AI",
            "Clinical & Regulated AI Systems Engineer | HIPAA Safe Harbor, 21 CFR Part 11 & Grounded Clinical RAG",
            ["clinical-audit-workbench", "vericite-rag", "trustplane-firewall"],
            ["hipaa", "phi", "21 cfr part 11", "fda", "samd", "gxp", "hl7", "fhir", "clinical rag", "biomedical", "healthcare", "pharma", "resume"],
        ),
        (
            "JF11",
            "Forward-Deployed & AI Solutions/GTM",
            "Forward-Deployed AI Architect | 30-Day Enterprise Pilot Delivery, BYOK Security & Executive Proof",
            ["ai-platform-mesh", "vericite-rag", "trustplane-firewall"],
            ["forward deployed", "fde", "solutions architect", "enterprise pilots", "byok", "executive briefings", "erp", "crm", "gtm", "resume"],
        ),
        (
            "JF12",
            "AI Product, Design & Governance Ops",
            "AI Product & Governance Lead | Empirical Market Intelligence, Eval Gates & P&L-Backed Roadmaps",
            ["ai-platform-mesh", "vericite-rag", "trustplane-firewall"],
            ["product management", "ai pm", "eval-driven", "governance", "eu ai act", "nist ai rmf", "finops", "roadmap", "ux", "resume"],
        ),
        (
            "NE01",
            "Chief AI Officer & Executive Strategy",
            "AI Strategy & Transformation Executive | Consolidating Pilot Sprawl into P&L-Backed Systems",
            ["ai-platform-mesh", "inferlens-bench", "trustplane-firewall"],
            ["caio", "chief ai officer", "executive", "strategy", "board", "c-suite", "finops", "capex", "build vs buy", "operating model", "resume"],
        ),
        (
            "NE02",
            "AI Legal, IP & Privacy Governance (Technical Track)",
            "AI Privacy, Provenance & Compliance Systems Engineer | Technical Counterpart to Legal & IP Counsel",
            ["clinical-audit-workbench", "trustplane-firewall", "vericite-rag"],
            ["legal", "privacy", "hipaa", "gdpr", "ccpa", "eu ai act", "ip", "provenance", "compliance", "audit trails", "governance", "resume"],
        ),
        (
            "NE03",
            "AI Procurement, FinOps & Capacity Planning",
            "AI FinOps & Capacity Planning Lead | GPU Roofline Economics, Hard Spend Caps & Vendor Evaluation",
            ["inferlens-bench", "ai-platform-mesh", "triton-kernel-lab"],
            ["finops", "procurement", "gpu capacity", "token economics", "tco", "spend caps", "cloud commitments", "vendor benchmark", "resume"],
        ),
        (
            "NE04",
            "AI Workforce Enablement & Training",
            "AI Enablement & Technical Curriculum Lead | 17-Track Career OS, 51 Drills & 136-Slide Keynote Library",
            ["ai-engineering-portfolio", "all-market-ai-jobs", "ai-platform-mesh"],
            ["enablement", "training", "curriculum", "workshops", "adoption", "change management", "playbooks", "drills", "resume"],
        ),
        (
            "NE05",
            "Public Sector, Defense & National Labs AI",
            "Public Sector & Defense AI Systems Architect | Air-Gapped Zero-CDN Delivery, Audit Trails & Safety Envelopes",
            ["ai-platform-mesh", "trustplane-firewall", "physai-safety-sim"],
            ["public sector", "defense", "fedramp", "cmmc", "air-gapped", "zero-cdn", "national labs", "mission assurance", "sovereign", "resume"],
        ),
    ]

    entries: list[dict[str, Any]] = []
    for tid, title, headline, repos, keywords in tracks:
        slug = tid.lower()
        pack_rel = f"career-kit/apply-packs/{slug}_apply_pack.md"
        links: list[dict[str, Any]] = [
            {"label": "Apply Hub", "url": f"career-kit/apply.html?track={tid}", "external": False},
            {"label": "Resume Builder", "url": f"career-kit/resume-builder.html?track={tid}", "external": False},
            {"label": f"{tid} Pack (.md)", "url": pack_rel, "external": False},
            {"label": "Career Kit", "url": "career-kit/index.html", "external": False},
        ]
        entries.append(
            _make_entry(
                entry_id=f"track-{slug}",
                category="tracks",
                badge=tid,
                title=f"{tid} — {title}",
                subtitle=f"Lead Proof Repos: {', '.join(repos)}",
                summary=headline,
                url=f"career-kit/apply.html?track={tid}",
                external=False,
                tags=[tid, "Technical" if tid.startswith("JF") else "Exec / Non-Eng", *repos[:2]],
                keywords=[tid, slug, title.lower(), *repos, *keywords],
                links=links,
            )
        )
    return entries


def build_f1000_entries() -> list[dict[str, Any]]:
    """All 20 flagship Fortune 1000 target accounts linking to target-briefs.html & company-lookup.html."""
    accounts: list[dict[str, Any]] = [
        {
            "id": "f1000-booz-allen",
            "company": "Booz Allen Hamilton",
            "rank": 475,
            "sector": "Technology · IT Services",
            "roles": 66,
            "salary_bands": 0,
            "tracks": ["JF11", "JF09", "JF04", "JF03", "NE05"],
            "focus": "Forward-Deployed, FedRAMP & Agents",
            "repos": ["ai-platform-mesh", "trustplane-firewall"],
            "brief": "booz-allen-brief.md",
            "anchor": "outreach-booz-allen-hamilton-holding",
            "keywords": ["defense", "fedramp", "cmmc", "public sector", "consulting", "agents", "forward deployed"],
        },
        {
            "id": "f1000-nvidia",
            "company": "Nvidia",
            "rank": 553,
            "sector": "Technology · Semiconductors",
            "roles": 64,
            "salary_bands": 0,
            "tracks": ["JF06", "JF08", "JF05", "JF02"],
            "focus": "Kernels, Compilers, Physical AI & Inference",
            "repos": ["triton-kernel-lab", "physai-safety-sim", "inferlens-bench", "dataforge-align"],
            "brief": "nvidia-brief.md",
            "anchor": "outreach-nvidia",
            "keywords": ["nvidia", "cuda", "triton", "h100", "b200", "gpu", "robotics", "physical ai", "semiconductors", "kernels"],
        },
        {
            "id": "f1000-hp",
            "company": "HP",
            "rank": 19,
            "sector": "Technology · Computers & Edge Systems",
            "roles": 30,
            "salary_bands": 6,
            "tracks": ["JF05", "JF11", "JF04", "JF03"],
            "focus": "Edge Agentic Runtimes, Memory Systems & Applied ML",
            "repos": ["ai-platform-mesh", "inferlens-bench"],
            "brief": "hp-brief.md",
            "anchor": "outreach-hp",
            "keywords": ["hp", "edge", "pc", "inference", "kv-cache", "salary", "platform"],
        },
        {
            "id": "f1000-state-street",
            "company": "State Street Corp.",
            "rank": 278,
            "sector": "Financials · Commercial Banks",
            "roles": 23,
            "salary_bands": 12,
            "tracks": ["JF09", "JF05", "JF04", "JF03", "JF12"],
            "focus": "Model Risk, Serving & Financial AI",
            "repos": ["trustplane-firewall", "vericite-rag"],
            "brief": "state-street-brief.md",
            "anchor": "outreach-state-street-corp",
            "keywords": ["state street", "banking", "finance", "sr 11-7", "model risk", "salary", "governance", "rag"],
        },
        {
            "id": "f1000-adobe",
            "company": "Adobe Systems",
            "rank": 605,
            "sector": "Technology · Computer Software",
            "roles": 23,
            "salary_bands": 8,
            "tracks": ["JF02", "JF09", "JF01", "JF03", "JF12"],
            "focus": "Frontier GenAI, Safety & Governance",
            "repos": ["dataforge-align", "ai-platform-mesh"],
            "brief": "adobe-brief.md",
            "anchor": "outreach-adobe-systems",
            "keywords": ["adobe", "genai", "post-training", "dpo", "alignment", "safety", "salary", "software"],
        },
        {
            "id": "f1000-mastercard",
            "company": "MasterCard",
            "rank": 308,
            "sector": "Business Services · Financial Data",
            "roles": 20,
            "salary_bands": 3,
            "tracks": ["JF05", "JF09", "JF03"],
            "focus": "AI Platform, Graph ML & Fraud Governance",
            "repos": ["ai-platform-mesh", "trustplane-firewall", "vericite-rag"],
            "brief": "mastercard-brief.md",
            "anchor": "outreach-mastercard",
            "keywords": ["mastercard", "payments", "fraud", "fintech", "finops", "security", "salary"],
        },
        {
            "id": "f1000-micron",
            "company": "Micron Technology",
            "rank": 190,
            "sector": "Technology · Semiconductors",
            "roles": 20,
            "salary_bands": 0,
            "tracks": ["JF07", "JF06", "JF09", "JF04", "JF03"],
            "focus": "Silicon Design, AI Security & Agentic Fab Ops",
            "repos": ["silicon-roofline-rtl", "trustplane-firewall", "inferlens-bench"],
            "brief": "micron-brief.md",
            "anchor": "outreach-micron-technology",
            "keywords": ["micron", "hbm", "dram", "memory", "semiconductors", "silicon", "rtl", "fab"],
        },
        {
            "id": "f1000-mckesson",
            "company": "McKesson",
            "rank": 11,
            "sector": "Wholesalers · Health Care",
            "roles": 18,
            "salary_bands": 8,
            "tracks": ["JF10", "JF05", "JF04", "JF03"],
            "focus": "Health Care AI Lab, Agentic Ops & ML Engineering",
            "repos": ["clinical-audit-workbench", "ai-platform-mesh", "vericite-rag"],
            "brief": "mckesson-brief.md",
            "anchor": "outreach-mckesson",
            "keywords": ["mckesson", "healthcare", "clinical", "hipaa", "phi", "21 cfr part 11", "salary", "rag"],
        },
        {
            "id": "f1000-capital-one",
            "company": "Capital One Financial",
            "rank": 126,
            "sector": "Financials · Commercial Banks",
            "roles": 17,
            "salary_bands": 13,
            "tracks": ["JF05", "JF04", "JF03"],
            "focus": "AI Platform, Agents & Applied ML",
            "repos": ["ai-platform-mesh", "vericite-rag"],
            "brief": "capital-one-brief.md",
            "anchor": "outreach-capital-one-financial",
            "keywords": ["capital one", "banking", "finance", "genai platform", "agents", "salary", "rag"],
        },
        {
            "id": "f1000-general-mills",
            "company": "General Mills",
            "rank": 171,
            "sector": "Food, Beverages & Tobacco · Food Consumer Products",
            "roles": 16,
            "salary_bands": 3,
            "tracks": ["JF03", "JF04", "JF05", "JF01"],
            "focus": "Agentic Commerce, Supply-Chain ML & Model Inference",
            "repos": ["ai-platform-mesh", "inferlens-bench", "vericite-rag"],
            "brief": "general-mills-brief.md",
            "anchor": "outreach-general-mills",
            "keywords": ["general mills", "cpg", "supply chain", "agentic commerce", "mlops", "inference", "salary", "rag"],
        },
        {
            "id": "f1000-varian",
            "company": "Varian Medical Systems",
            "rank": 745,
            "sector": "Health Care · Medical Products",
            "roles": 14,
            "salary_bands": 11,
            "tracks": ["JF10", "JF08", "JF02", "JF03", "JF01"],
            "focus": "Clinical/Regulated AI, Robotics & Post-Training",
            "repos": ["clinical-audit-workbench", "physai-safety-sim", "dataforge-align"],
            "brief": "varian-medical-brief.md",
            "anchor": "outreach-varian-medical-systems",
            "keywords": ["varian", "medical", "clinical", "hipaa", "21 cfr part 11", "robotics", "cbf", "jf08", "salary"],
        },
        {
            "id": "f1000-intel",
            "company": "Intel",
            "rank": 52,
            "sector": "Technology · Semiconductors",
            "roles": 13,
            "salary_bands": 0,
            "tracks": ["JF06", "JF07", "JF08", "JF05", "JF04", "JF03"],
            "focus": "Compilers, Physical AI/Robotics & Silicon Architecture",
            "repos": ["silicon-roofline-rtl", "triton-kernel-lab", "physai-safety-sim"],
            "brief": "intel-brief.md",
            "anchor": "outreach-intel",
            "keywords": ["intel", "semiconductors", "compilers", "cuda", "triton", "silicon", "rtl", "robotics", "jf08"],
        },
        {
            "id": "f1000-hartford",
            "company": "Hartford Financial Services Group",
            "rank": 160,
            "sector": "Financials · Insurance: Property and Casualty (Stock)",
            "roles": 13,
            "salary_bands": 6,
            "tracks": ["JF09", "JF03", "JF04", "JF05", "JF02"],
            "focus": "Model Risk Governance, Agentic Insurance & Applied AI",
            "repos": ["trustplane-firewall", "vericite-rag", "ai-platform-mesh"],
            "brief": "hartford-brief.md",
            "anchor": "outreach-hartford-financial-services-group",
            "keywords": ["hartford", "insurance", "underwriting", "model risk", "sr 11-7", "governance", "salary", "agents"],
        },
        {
            "id": "f1000-chubb",
            "company": "Chubb",
            "rank": 215,
            "sector": "Financials · Insurance: Property and Casualty (Stock)",
            "roles": 13,
            "salary_bands": 0,
            "tracks": ["JF03", "JF04", "JF12"],
            "focus": "Underwriting & Claims AI, Agentic Systems & AI Product",
            "repos": ["vericite-rag", "trustplane-firewall", "ai-platform-mesh"],
            "brief": "chubb-brief.md",
            "anchor": "outreach-chubb",
            "keywords": ["chubb", "insurance", "underwriting", "claims", "abstention", "rag", "agents", "product"],
        },
        {
            "id": "f1000-visa",
            "company": "Visa",
            "rank": 238,
            "sector": "Business Services · Financial Data Services",
            "roles": 13,
            "salary_bands": 0,
            "tracks": ["JF11", "JF03", "JF01"],
            "focus": "Forward-Deployed AI, Fraud ML & Research",
            "repos": ["ai-platform-mesh", "trustplane-firewall", "inferlens-bench"],
            "brief": "visa-brief.md",
            "anchor": "outreach-visa",
            "keywords": ["visa", "payments", "fraud", "forward deployed", "fde", "fintech", "research", "inference"],
        },
        {
            "id": "f1000-coca-cola",
            "company": "Coca-Cola",
            "rank": 63,
            "sector": "Food, Beverages & Tobacco · Beverages",
            "roles": 12,
            "salary_bands": 0,
            "tracks": ["JF03"],
            "focus": "Supply-Chain Data Science, AI Solutions & Applied ML",
            "repos": ["ai-platform-mesh", "vericite-rag"],
            "brief": "coca-cola-brief.md",
            "anchor": "outreach-coca-cola",
            "keywords": ["coca-cola", "beverages", "cpg", "supply chain", "applied ml", "data science", "finops", "rag"],
        },
        {
            "id": "f1000-merck",
            "company": "Merck",
            "rank": 71,
            "sector": "Health Care · Pharmaceuticals",
            "roles": 12,
            "salary_bands": 0,
            "tracks": ["JF10", "JF11", "JF04", "JF03", "JF01"],
            "focus": "Forward-Deployed Agentic Products & Pharma AI",
            "repos": ["clinical-audit-workbench", "ai-platform-mesh", "vericite-rag"],
            "brief": "merck-brief.md",
            "anchor": "outreach-merck",
            "keywords": ["merck", "pharma", "clinical", "hipaa", "21 cfr part 11", "biomedical", "forward deployed", "rag"],
        },
        {
            "id": "f1000-pall",
            "company": "Pall",
            "rank": 796,
            "sector": "Industrials · Industrial Machinery",
            "roles": 12,
            "salary_bands": 8,
            "tracks": ["JF05", "JF10", "JF09", "JF11", "JF03", "JF01"],
            "focus": "AI Platform, Computational Bio/Protein Design & AI Security",
            "repos": ["clinical-audit-workbench", "ai-platform-mesh", "trustplane-firewall"],
            "brief": "pall-brief.md",
            "anchor": "outreach-pall",
            "keywords": ["pall", "bioinformatics", "protein design", "life sciences", "hipaa", "21 cfr part 11", "security", "salary"],
        },
        {
            "id": "f1000-equinix",
            "company": "Equinix",
            "rank": 884,
            "sector": "Telecommunications · Telecommunications",
            "roles": 12,
            "salary_bands": 0,
            "tracks": ["JF05", "JF09", "JF02", "JF03"],
            "focus": "AI Infrastructure, Trust & Eval, and AI Security",
            "repos": ["inferlens-bench", "trustplane-firewall", "ai-platform-mesh", "dataforge-align"],
            "brief": "equinix-brief.md",
            "anchor": "outreach-equinix",
            "keywords": ["equinix", "data center", "infrastructure", "serving", "roofline", "security", "evals", "telecom"],
        },
        {
            "id": "f1000-honeywell",
            "company": "Honeywell International",
            "rank": 74,
            "sector": "Industrials · Electronics, Electrical Equip.",
            "roles": 11,
            "salary_bands": 0,
            "tracks": ["JF05", "JF04", "JF03"],
            "focus": "Industrial Agentic AI Platform, Embedded ML & Ops",
            "repos": ["ai-platform-mesh", "physai-safety-sim", "inferlens-bench"],
            "brief": "honeywell-brief.md",
            "anchor": "outreach-honeywell-international",
            "keywords": ["honeywell", "industrials", "edge", "robotics", "physical ai", "cbf", "agents", "platform"],
        },
    ]

    entries: list[dict[str, Any]] = []
    for a in accounts:
        outreach_url = f"{F1000_LIVE_BASE}/target-briefs.html#{a['anchor']}"
        lookup_url = f"{F1000_LIVE_BASE}/company-lookup.html"
        brief_url = f"{F1000_BRIEF_BASE}/{a['brief']}"
        sal_note = (
            f"{a['salary_bands']} disclosed salary bands"
            if a["salary_bands"] > 0
            else "salary bands undisclosed in public ATS"
        )
        entries.append(
            _make_entry(
                entry_id=a["id"],
                category="f1000",
                badge=f"F1000 #{a['rank']}",
                title=a["company"],
                subtitle=f"{a['sector']} · {a['roles']} live AI roles ({sal_note})",
                summary=f"Focus: {a['focus']}. Lead Proof Repos: {', '.join(a['repos'])}.",
                url=outreach_url,
                external=True,
                tags=[f"{a['roles']} Roles", *a["tracks"][:3]],
                keywords=[
                    a["company"].lower(),
                    f"f1000 #{a['rank']}",
                    a["sector"].lower(),
                    *a["tracks"],
                    *a["repos"],
                    *a["keywords"],
                ],
                links=[
                    {"label": "Target Brief & Outreach", "url": outreach_url, "external": True},
                    {"label": "1,000-Company Lookup", "url": lookup_url, "external": True},
                    {"label": "Markdown Brief", "url": brief_url, "external": True},
                    {"label": "Pipeline Tracker", "url": "career-kit/tracker.html", "external": False},
                ],
            )
        )
    return entries


def build_interview_entries() -> list[dict[str, Any]]:
    """All 12 technical interview packs (JF01-JF12) linking to all-market-ai-jobs/interviews.html."""
    packs: list[tuple[str, str, str, list[str]]] = [
        (
            "JF01",
            "Frontier Research & Pre-Training Interview Pack",
            "5-round technical interview pack: scaling-law math, distributed pre-training systems, data mixture ablations, FlashAttention memory bounds, and research debugging.",
            ["pre-training", "scaling laws", "pytorch", "cuda", "flashattention", "ablation", "research"],
        ),
        (
            "JF02",
            "Post-Training, RL & Alignment Interview Pack",
            "5-round technical interview pack: DPO vs. PPO/GRPO loss derivation, reward hacking mitigation, preference data cleaning, and regression eval harness design.",
            ["post-training", "rlhf", "dpo", "grpo", "alignment", "reward model", "evals"],
        ),
        (
            "JF03",
            "Applied AI, RAG & Data Science Interview Pack",
            "5-round technical interview pack: hybrid retrieval architecture, citation span verification, abstention thresholds, latency/cost trade-offs, and offline-to-online evals.",
            ["rag", "retrieval", "citations", "abstention", "vector", "applied ai", "evals"],
        ),
        (
            "JF04",
            "Agents & Autonomous Coding Interview Pack",
            "5-round technical interview pack: tool-calling state machines, MCP sandboxing, loop termination & spend caps, regression gates, and human-in-the-loop sign-off.",
            ["agents", "coding agents", "mcp", "tool use", "sandbox", "guardrails", "harness"],
        ),
        (
            "JF05",
            "Inference, Serving & AI Platform Interview Pack",
            "5-round technical interview pack: prefill vs. decode rooflines, KV-cache memory sizing, continuous batching, multi-region failover, and p95/p99 tail latency budgets.",
            ["inference", "vllm", "sglang", "kv-cache", "serving", "kubernetes", "latency", "finops"],
        ),
        (
            "JF06",
            "GPU Kernels, Compilers & Training Infra Interview Pack",
            "5-round technical interview pack: CUDA/Triton memory coalescing, fused RMSNorm & SRAM-tiled FlashAttention, H100/B200 ridge points, and NCCL collective bottlenecks.",
            ["cuda", "triton", "gpu", "kernels", "compiler", "flashattention", "h100", "b200", "nccl"],
        ),
        (
            "JF07",
            "AI Hardware & Custom Silicon Interview Pack",
            "5-round technical interview pack: weight-stationary systolic array dataflow, INT8/FP8 quantization error, HBM vs. SRAM energy hierarchy, and cycle-accurate RTL verification.",
            ["silicon", "rtl", "systemverilog", "systolic", "int8", "asic", "hardware", "sram", "ppa"],
        ),
        (
            "JF08",
            "Robotics & Physical AI Interview Pack",
            "5-round technical interview pack: Control Barrier Function (CBF) safety shields, compounding multi-step error math, sim-to-real latency budgets, and ROS2 telemetry verification.",
            ["jf08", "robotics", "physical ai", "cbf", "control barrier", "ros2", "sim-to-real", "kinematics"],
        ),
        (
            "JF09",
            "Security, Safety & Model Risk Interview Pack",
            "5-round technical interview pack: indirect prompt-injection threat models, runtime firewall bypass analysis, SR 11-7 model risk governance, and tamper-evident audit logging.",
            ["security", "prompt injection", "firewall", "red-teaming", "sr 11-7", "model risk", "owasp", "safety"],
        ),
        (
            "JF10",
            "Clinical, Bio & Regulated AI Interview Pack",
            "5-round technical interview pack: HIPAA Safe Harbor de-identification, 21 CFR Part 11 hash-chained audit trails, clinical RAG abstention, and FDA SaMD validation boundaries.",
            ["hipaa", "phi", "21 cfr part 11", "clinical", "healthcare", "fda", "regulated", "pharma"],
        ),
        (
            "JF11",
            "Forward-Deployed & AI Solutions/GTM Interview Pack",
            "5-round technical interview pack: 30-day enterprise pilot scoping, zero-leak BYOK deployment, InfoSec/Legal/Finance objection handling, and legacy ERP/CRM integration.",
            ["forward deployed", "fde", "solutions architect", "pilots", "byok", "enterprise", "gtm"],
        ),
        (
            "JF12",
            "AI Product, Design & Governance Ops Interview Pack",
            "5-round technical interview pack: eval-driven PRDs, unit-economics pricing under token variance, EU AI Act / NIST AI RMF release gates, and UX for abstention/escalation.",
            ["product management", "ai pm", "governance", "evals", "eu ai act", "finops", "roadmap"],
        ),
    ]

    interviews_url = f"{ALL_MARKET_LIVE_BASE}/interviews.html"
    entries: list[dict[str, Any]] = []
    for tid, title, summary, keywords in packs:
        slug = tid.lower()
        entries.append(
            _make_entry(
                entry_id=f"interview-{slug}",
                category="interviews",
                badge=f"{tid} · 5 ROUNDS",
                title=title,
                subtitle="All-Market AI Jobs · Interactive Interview Simulator & Rubrics",
                summary=summary,
                url=interviews_url,
                external=True,
                tags=[tid, "5 Rounds", "Interview Pack"],
                keywords=["interview", "pack", "simulator", "rubric", "questions", tid, slug, *keywords],
                links=[
                    {"label": "Open Interview Simulator", "url": interviews_url, "external": True},
                    {"label": f"{tid} Apply Pack", "url": f"career-kit/apply.html?track={tid}", "external": False},
                    {"label": "51 Timed Drills", "url": "career-kit/index.html", "external": False},
                ],
            )
        )
    return entries


def build_index_payload() -> dict[str, Any]:
    entries = (
        build_hub_entries()
        + build_repo_entries()
        + build_track_entries()
        + build_f1000_entries()
        + build_interview_entries()
    )
    counts: dict[str, int] = {"all": len(entries)}
    for cat in CATEGORIES:
        cid = cat["id"]
        if cid != "all":
            counts[cid] = sum(1 for e in entries if e["category"] == cid)

    return {
        "schema": SCHEMA_VERSION,
        "total_entries": len(entries),
        "category_counts": counts,
        "quick_suggestions": QUICK_SUGGESTIONS,
        "categories": CATEGORIES,
        "entries": entries,
    }


def render_search_html(payload: dict[str, Any]) -> str:
    """Render docs/search.html in zero-CDN Signal Desk Ink-and-Paper theme (zero green)."""
    index_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    counts = payload["category_counts"]
    total = payload["total_entries"]

    suggestion_buttons = "\n          ".join(
        f'<button type="button" class="chip-btn" data-query="{q}">{q}</button>'
        for q in QUICK_SUGGESTIONS
    )

    category_buttons = "\n          ".join(
        f'<button type="button" class="cat-btn{" active" if c["id"] == "all" else ""}" '
        f'data-cat="{c["id"]}" aria-pressed="{"true" if c["id"] == "all" else "false"}">'
        f'<span>{c["label"]}</span> <span class="cat-count" data-count-for="{c["id"]}">{counts[c["id"]]}</span></button>'
        for c in CATEGORIES
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Unified Ecosystem Search &amp; Quick-Jump Portal · Signal Desk</title>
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
    --ochre: #8a5a18;
    --ochre-tint: #f5ecdc;
    --slate: #3b4252;
    --slate-tint: #e8e4dc;
  }}

  * {{ box-sizing: border-box; }}

  html, body {{
    margin: 0;
    padding: 0;
    background: var(--paper);
    color: var(--ink);
    font: 15px/1.55 Georgia, "Times New Roman", serif;
    -webkit-font-smoothing: antialiased;
  }}

  a {{
    color: var(--rust-dark);
    text-decoration: none;
  }}
  a:hover {{
    color: var(--rust);
    text-decoration: underline;
  }}

  code, .mono {{
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 12.5px;
  }}

  kbd {{
    display: inline-block;
    padding: 1px 6px;
    border: 1px solid var(--rule);
    border-bottom-width: 2px;
    background: var(--paper-subtle);
    color: var(--ink);
    font: 700 11px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }}

  .masthead {{
    max-width: 1320px;
    margin: 0 auto;
    padding: 26px 20px 18px;
    border-bottom: 2px solid var(--ink);
  }}

  .eyebrow {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--rust);
    margin-bottom: 6px;
  }}

  .masthead-row {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-end;
    gap: 16px;
  }}

  .masthead h1 {{
    margin: 0;
    font: 700 30px/1.15 Georgia, "Times New Roman", serif;
    letter-spacing: -0.015em;
  }}

  .masthead-sub {{
    margin: 8px 0 0;
    max-width: 82ch;
    color: var(--ink-muted);
    font-size: 15px;
  }}

  .nav-strip {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 14px;
  }}

  .nav-pill {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 6px 11px;
    background: var(--paper-card);
    border: 1px solid var(--rule);
    color: var(--ink);
    font: 600 12px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}
  .nav-pill:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
    text-decoration: none;
  }}
  .nav-pill.primary {{
    background: var(--rust);
    border-color: var(--rust);
    color: var(--paper-card);
  }}
  .nav-pill.primary:hover {{
    background: var(--rust-dark);
    color: var(--paper-card);
  }}

  .wrap {{
    max-width: 1320px;
    margin: 0 auto;
    padding: 22px 20px 56px;
    display: flex;
    flex-direction: column;
    gap: 24px;
  }}

  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 12px;
  }}

  .kpi-card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--rust);
    padding: 12px 14px;
  }}

  .kpi-label {{
    font: 700 10.5px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--ink-muted);
  }}

  .kpi-value {{
    font: 700 21px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink);
    margin: 5px 0 3px;
  }}

  .kpi-note {{
    font-size: 12.5px;
    color: var(--ink-muted);
  }}

  .search-panel {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-left: 4px solid var(--rust);
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }}

  .search-box-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
  }}

  .search-input-wrap {{
    position: relative;
    flex: 1 1 360px;
  }}

  .search-input {{
    width: 100%;
    padding: 12px 86px 12px 14px;
    background: var(--paper);
    border: 2px solid var(--ink);
    color: var(--ink);
    font: 600 15px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }}
  .search-input:focus {{
    outline: none;
    border-color: var(--rust);
    background: var(--paper-card);
  }}

  .search-clear-btn {{
    position: absolute;
    right: 8px;
    top: 50%;
    transform: translateY(-50%);
    padding: 5px 10px;
    background: var(--paper-subtle);
    border: 1px solid var(--rule);
    color: var(--ink);
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    cursor: pointer;
  }}
  .search-clear-btn:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
  }}

  .shortcut-hint {{
    font: 600 12px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
  }}

  .chips-row {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }}

  .chips-label {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--ink-muted);
    margin-right: 4px;
  }}

  .chip-btn {{
    padding: 5px 10px;
    background: var(--paper);
    border: 1px solid var(--rule);
    color: var(--ink);
    font: 600 12px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    cursor: pointer;
  }}
  .chip-btn:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
    background: var(--rust-tint);
  }}
  .chip-btn.active {{
    background: var(--rust);
    border-color: var(--rust);
    color: var(--paper-card);
  }}

  .cat-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding-top: 6px;
    border-top: 1px solid var(--rule);
  }}

  .cat-btn {{
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 7px 12px;
    background: var(--paper);
    border: 1px solid var(--rule);
    color: var(--ink);
    font: 700 12px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    cursor: pointer;
  }}
  .cat-btn:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
  }}
  .cat-btn.active {{
    background: var(--ink);
    border-color: var(--ink);
    color: var(--paper-card);
  }}

  .cat-count {{
    padding: 1px 6px;
    background: var(--paper-subtle);
    color: var(--ink);
    font-size: 11px;
  }}
  .cat-btn.active .cat-count {{
    background: var(--rust);
    color: var(--paper-card);
  }}

  .results-meta {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 10px;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--ink);
  }}

  .results-status {{
    font: 700 13px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink);
  }}

  .results-note {{
    font: 600 12px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
  }}

  .results-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px;
  }}

  .result-card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    padding: 15px 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  .result-card:hover {{
    border-color: var(--rust);
  }}

  .card-top {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
  }}

  .badge-group {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }}

  .cat-badge {{
    padding: 2px 7px;
    font: 700 10.5px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    border: 1px solid var(--rule);
    background: var(--paper-subtle);
    color: var(--ink);
  }}
  .cat-badge.cat-hubs {{ background: var(--rust-tint); border-color: var(--rust); color: var(--rust-dark); }}
  .cat-badge.cat-repos {{ background: var(--slate-tint); border-color: var(--slate); color: var(--slate); }}
  .cat-badge.cat-tracks {{ background: var(--ochre-tint); border-color: var(--ochre); color: var(--ochre); }}
  .cat-badge.cat-f1000 {{ background: var(--rust-tint); border-color: var(--rust-dark); color: var(--rust-dark); }}
  .cat-badge.cat-interviews {{ background: var(--paper-subtle); border-color: var(--ink); color: var(--ink); }}

  .item-badge {{
    font: 700 11px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--rust);
  }}

  .score-pill {{
    font: 600 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
  }}

  .result-card h3 {{
    margin: 0;
    font: 700 18px/1.25 Georgia, "Times New Roman", serif;
  }}

  .result-card h3 a {{
    color: var(--ink);
  }}
  .result-card h3 a:hover {{
    color: var(--rust);
  }}

  .card-sub {{
    font: 600 12px/1.35 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
    word-break: break-word;
  }}

  .card-summary {{
    margin: 0;
    font-size: 14.5px;
    color: var(--ink);
    flex: 1;
  }}

  .tag-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }}

  .tag-chip {{
    padding: 2px 7px;
    background: var(--paper);
    border: 1px solid var(--rule);
    color: var(--ink-muted);
    font: 600 11px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }}

  .link-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding-top: 8px;
    border-top: 1px dashed var(--rule);
  }}

  .jump-link {{
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 5px 10px;
    background: var(--paper);
    border: 1px solid var(--rule);
    color: var(--rust-dark);
    font: 700 11.5px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }}
  .jump-link:hover {{
    border-color: var(--rust);
    background: var(--rust-tint);
    text-decoration: none;
  }}
  .jump-link.primary-jump {{
    background: var(--rust);
    border-color: var(--rust);
    color: var(--paper-card);
  }}
  .jump-link.primary-jump:hover {{
    background: var(--rust-dark);
    color: var(--paper-card);
  }}

  .empty-state {{
    grid-column: 1 / -1;
    background: var(--paper-card);
    border: 1px dashed var(--rust);
    padding: 28px 20px;
    text-align: center;
    color: var(--ink-muted);
  }}

  .boundary-footer {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--ink);
    padding: 18px 20px;
  }}

  .boundary-footer h2 {{
    margin: 0 0 8px;
    font: 700 17px/1.25 Georgia, "Times New Roman", serif;
  }}

  .boundary-footer ul {{
    margin: 8px 0 0;
    padding-left: 20px;
    color: var(--ink-muted);
  }}

  .boundary-footer li {{
    margin-bottom: 6px;
  }}

  .foot-meta {{
    margin-top: 12px;
    padding-top: 10px;
    border-top: 1px solid var(--rule);
    font: 600 12px/1.4 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 10px;
  }}

  .foot-meta > *,
  code {{
    min-width: 0;
    max-width: 100%;
    overflow-wrap: anywhere;
    word-break: break-word;
  }}

  @media (max-width: 980px) {{
    .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .results-grid {{ grid-template-columns: minmax(0, 1fr); }}
  }}
</style>
</head>
<body>
  <header class="masthead">
    <div class="eyebrow">Signal Desk · Unified Ecosystem Search &amp; Quick-Jump Portal</div>
    <div class="masthead-row">
      <div>
        <h1>Ecosystem Search &amp; Quick-Jump</h1>
        <p class="masthead-sub">
          Instant zero-CDN client-side search across {total} structured destinations: all live GitHub Pages hubs and open-data feeds, all 9 proof repositories, all 17 career tracks (JF01–JF12, NE01–NE05), all 20 flagship Fortune 1000 target accounts, and all 12 technical interview packs.
        </p>
      </div>
      <div class="mono">Index: <code>ecosystem_search_index.json</code></div>
    </div>
    <nav class="nav-strip" aria-label="Portal Navigation">
      <a class="nav-pill primary" href="index.html">Portfolio Hub</a>
      <a class="nav-pill" href="proofs.html">9-Repo Proofs</a>
      <a class="nav-pill" href="executive-sheet.html">1-Page Executive Sheet</a>
      <a class="nav-pill" href="ecosystem-status.html">Ecosystem Status</a>
      <a class="nav-pill" href="career-kit/apply.html">17-Track Apply Packs</a>
      <a class="nav-pill" href="career-kit/resume-builder.html">Resume Builder</a>
      <a class="nav-pill" href="career-kit/tracker.html">F1000 Tracker</a>
    </nav>
  </header>

  <main class="wrap">
    <section class="kpi-grid" aria-label="Index Coverage Summary">
      <div class="kpi-card">
        <div class="kpi-label">Live Hubs &amp; Tools</div>
        <div class="kpi-value">{counts["hubs"]}</div>
        <div class="kpi-note">Portfolio, F1000, All-Market, Startup Atlas &amp; 3 Demos</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Proof Repos</div>
        <div class="kpi-value">{counts["repos"]}</div>
        <div class="kpi-note">Standalone repos with verified CI receipts</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Career Tracks</div>
        <div class="kpi-value">{counts["tracks"]}</div>
        <div class="kpi-note">JF01–JF12 technical + NE01–NE05 exec/public</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Flagship F1000</div>
        <div class="kpi-value">{counts["f1000"]}</div>
        <div class="kpi-note">422 live roles mapped to briefs &amp; lookup</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Interview Packs</div>
        <div class="kpi-value">{counts["interviews"]}</div>
        <div class="kpi-note">JF01–JF12 5-round simulator packs</div>
      </div>
    </section>

    <section class="search-panel" aria-label="Search Controls">
      <div class="search-box-row">
        <div class="search-input-wrap">
          <input
            id="searchInput"
            class="search-input"
            type="search"
            placeholder="Search hubs, repos, JF01-NE05 tracks, F1000 accounts, skills, or receipts..."
            autocomplete="off"
            aria-label="Search the AI Engineering Portfolio ecosystem"
          >
          <button id="clearBtn" class="search-clear-btn" type="button" aria-label="Clear search query">Clear</button>
        </div>
        <div class="shortcut-hint">Press <kbd>/</kbd> to focus · <kbd>Esc</kbd> to clear</div>
      </div>

      <div class="chips-row" id="quickChips" aria-label="Quick query suggestions">
        <span class="chips-label">Quick Queries:</span>
        {suggestion_buttons}
      </div>

      <div class="cat-bar" id="catBar" role="tablist" aria-label="Category filters">
        {category_buttons}
      </div>
    </section>

    <section aria-label="Search Results">
      <div class="results-meta">
        <div id="resultsStatus" class="results-status">Showing {total} of {total} indexed destinations</div>
        <div id="resultsNote" class="results-note">Weighted client-side match: exact ID/code &gt; title &gt; tags/keywords &gt; summary</div>
      </div>
      <div id="resultsGrid" class="results-grid" style="margin-top: 14px;"></div>
    </section>

    <footer class="boundary-footer" aria-label="What This Does Not Show">
      <h2>What This Does Not Show</h2>
      <ul>
        <li><strong>Static local index, not live API crawling:</strong> Results come from the deterministic snapshot in <code>docs/ecosystem_search_index.json</code> compiled at build time; this page makes zero runtime network calls, zero external CDN requests, and zero live GitHub or ATS API queries.</li>
        <li><strong>No private requisitions or unverified claims:</strong> Flagship Fortune 1000 role counts (422 roles across 20 accounts) and market census totals (23,893 postings) reflect publicly observable snapshot data, excluding confidential executive searches, internal-only transfers, or real-time closures.</li>
        <li><strong>Keyword weighted ranking, not LLM vector search:</strong> Matching is deterministic client-side token scoring over titles, track IDs, tags, and verified receipts so every query behaves identically offline and in air-gapped environments.</li>
      </ul>
      <div class="foot-meta">
        <span>Signal Desk Ink-and-Paper · Zero External CDNs · Deterministic LF Build</span>
        <span>Schema: <code>{SCHEMA_VERSION}</code> · <a href="ecosystem_search_index.json">Raw JSON Index</a></span>
      </div>
    </footer>
  </main>

<script>
(() => {{
  const INDEX = {index_json};
  const ENTRIES = INDEX.entries || [];
  const CAT_LABELS = {{
    hubs: "Live Hub / Tool",
    repos: "Proof Repo",
    tracks: "Career Track",
    f1000: "Flagship F1000",
    interviews: "Interview Pack"
  }};

  let activeCat = "all";
  let currentQuery = "";

  const inputEl = document.getElementById("searchInput");
  const clearBtn = document.getElementById("clearBtn");
  const catBar = document.getElementById("catBar");
  const quickChips = document.getElementById("quickChips");
  const resultsGrid = document.getElementById("resultsGrid");
  const resultsStatus = document.getElementById("resultsStatus");
  const resultsNote = document.getElementById("resultsNote");

  function esc(str) {{
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function scoreEntry(entry, rawQuery) {{
    const q = rawQuery.trim().toLowerCase();
    if (!q) return 1;

    const tokens = q.split(/\\s+/).filter(Boolean);
    const idLower = (entry.id || "").toLowerCase();
    const badgeLower = (entry.badge || "").toLowerCase();
    const titleLower = (entry.title || "").toLowerCase();
    const subLower = (entry.subtitle || "").toLowerCase();
    const sumLower = (entry.summary || "").toLowerCase();
    const tagsLower = (entry.tags || []).map((t) => String(t).toLowerCase());
    const kwLower = (entry.keywords || []).map((k) => String(k).toLowerCase());
    const fullHay = [idLower, badgeLower, titleLower, subLower, sumLower, tagsLower.join(" "), kwLower.join(" ")].join(" ");

    let score = 0;

    // Exact phrase bonuses
    if (idLower === q || badgeLower === q || titleLower === q) score += 120;
    else if (titleLower.includes(q)) score += 65;
    if (tagsLower.some((t) => t === q) || kwLower.some((k) => k === q)) score += 55;
    if (subLower.includes(q)) score += 28;
    if (sumLower.includes(q)) score += 20;

    // Multi-token weighted scoring
    let matchedTokens = 0;
    for (const tok of tokens) {{
      let tokScore = 0;
      if (badgeLower === tok || idLower === tok) tokScore += 45;
      else if (badgeLower.includes(tok) || idLower.includes(tok)) tokScore += 22;

      if (titleLower.includes(tok)) tokScore += 32;
      if (tagsLower.some((t) => t === tok)) tokScore += 28;
      else if (tagsLower.some((t) => t.includes(tok))) tokScore += 16;

      if (kwLower.some((k) => k === tok)) tokScore += 24;
      else if (kwLower.some((k) => k.includes(tok))) tokScore += 14;

      if (subLower.includes(tok)) tokScore += 12;
      if (sumLower.includes(tok)) tokScore += 8;

      if (tokScore > 0) {{
        matchedTokens += 1;
        score += tokScore;
      }}
    }}

    if (matchedTokens === 0) return 0;
    if (tokens.length > 1) {{
      if (matchedTokens === tokens.length) {{
        score += 35;
      }} else if (!fullHay.includes(q)) {{
        return 0;
      }}
    }}
    return score;
  }}

  function updateCategoryCounts(scoredAll) {{
    const counts = {{ all: scoredAll.length, hubs: 0, repos: 0, tracks: 0, f1000: 0, interviews: 0 }};
    for (const item of scoredAll) {{
      if (Object.prototype.hasOwnProperty.call(counts, item.entry.category)) {{
        counts[item.entry.category] += 1;
      }}
    }}
    document.querySelectorAll("[data-count-for]").forEach((el) => {{
      const cid = el.getAttribute("data-count-for");
      el.textContent = String(counts[cid] || 0);
    }});
  }}

  function syncChipHighlight() {{
    const qLower = currentQuery.trim().toLowerCase();
    quickChips.querySelectorAll(".chip-btn").forEach((btn) => {{
      const cq = (btn.getAttribute("data-query") || "").toLowerCase();
      btn.classList.toggle("active", qLower.length > 0 && cq === qLower);
    }});
  }}

  function render() {{
    const q = currentQuery.trim();
    const scoredAll = [];
    for (const entry of ENTRIES) {{
      const s = scoreEntry(entry, q);
      if (s > 0) {{
        scoredAll.push({{ entry, score: s }});
      }}
    }}

    if (q) {{
      scoredAll.sort((a, b) => b.score - a.score || a.entry.title.localeCompare(b.entry.title));
    }}

    updateCategoryCounts(scoredAll);
    syncChipHighlight();

    const visible = activeCat === "all"
      ? scoredAll
      : scoredAll.filter((item) => item.entry.category === activeCat);

    const catLabel = activeCat === "all" ? "all categories" : (CAT_LABELS[activeCat] || activeCat);
    if (q) {{
      resultsStatus.textContent = `Showing ${{visible.length}} match${{visible.length === 1 ? "" : "es"}} for "${{q}}" in ${{catLabel}} (${{scoredAll.length}} total across ecosystem)`;
      resultsNote.textContent = "Sorted by weighted relevance score";
    }} else {{
      resultsStatus.textContent = `Showing ${{visible.length}} of ${{ENTRIES.length}} indexed destinations (${{catLabel}})`;
      resultsNote.textContent = "Weighted client-side match: exact ID/code > title > tags/keywords > summary";
    }}

    if (!visible.length) {{
      resultsGrid.innerHTML = `<div class="empty-state"><strong>No ecosystem destinations match "${{esc(q)}}".</strong><div style="margin-top:6px;">Try clearing the category filter or clicking one of the quick queries above (e.g., CUDA, HIPAA, Nvidia, salary, JF08, resume, trends, open data).</div></div>`;
      return;
    }}

    resultsGrid.innerHTML = visible.map(({{ entry, score }}) => {{
      const targetAttr = entry.external ? ' target="_blank" rel="noopener noreferrer"' : "";
      const arrow = entry.external ? " &#8599;" : " &rarr;";
      const tagsHtml = (entry.tags || []).map((t) => `<span class="tag-chip">${{esc(t)}}</span>`).join("");
      const linksHtml = (entry.links || []).map((lnk, idx) => {{
        const lTarget = lnk.external ? ' target="_blank" rel="noopener noreferrer"' : "";
        const lArrow = lnk.external ? " &#8599;" : " &rarr;";
        const cls = idx === 0 ? "jump-link primary-jump" : "jump-link";
        return `<a class="${{cls}}" href="${{esc(lnk.url)}}"${{lTarget}}>${{esc(lnk.label)}}${{lArrow}}</a>`;
      }}).join("");
      const scoreHtml = q ? `<span class="score-pill">score ${{score}}</span>` : "";

      return `
        <article class="result-card" data-category="${{esc(entry.category)}}">
          <div class="card-top">
            <div class="badge-group">
              <span class="cat-badge cat-${{esc(entry.category)}}">${{esc(CAT_LABELS[entry.category] || entry.category)}}</span>
              <span class="item-badge">${{esc(entry.badge)}}</span>
            </div>
            ${{scoreHtml}}
          </div>
          <h3><a href="${{esc(entry.url)}}"${{targetAttr}}>${{esc(entry.title)}}${{arrow}}</a></h3>
          <div class="card-sub">${{esc(entry.subtitle)}}</div>
          <p class="card-summary">${{esc(entry.summary)}}</p>
          <div class="tag-row">${{tagsHtml}}</div>
          <div class="link-row">${{linksHtml}}</div>
        </article>`;
    }}).join("");
  }}

  inputEl.addEventListener("input", () => {{
    currentQuery = inputEl.value;
    render();
  }});

  clearBtn.addEventListener("click", () => {{
    currentQuery = "";
    inputEl.value = "";
    render();
    inputEl.focus();
  }});

  quickChips.addEventListener("click", (ev) => {{
    const btn = ev.target.closest("button[data-query]");
    if (!btn) return;
    currentQuery = btn.getAttribute("data-query") || "";
    inputEl.value = currentQuery;
    render();
    inputEl.focus();
  }});

  catBar.addEventListener("click", (ev) => {{
    const btn = ev.target.closest("button[data-cat]");
    if (!btn) return;
    activeCat = btn.getAttribute("data-cat") || "all";
    catBar.querySelectorAll(".cat-btn").forEach((b) => {{
      const isActive = b === btn;
      b.classList.toggle("active", isActive);
      b.setAttribute("aria-pressed", isActive ? "true" : "false");
    }});
    render();
  }});

  document.addEventListener("keydown", (ev) => {{
    const tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toLowerCase() : "";
    const inEditable = tag === "input" || tag === "textarea" || tag === "select" || (ev.target && ev.target.isContentEditable);

    if (ev.key === "/" && !inEditable && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {{
      ev.preventDefault();
      inputEl.focus();
      inputEl.select();
    }} else if (ev.key === "Escape") {{
      if (currentQuery || document.activeElement === inputEl) {{
        currentQuery = "";
        inputEl.value = "";
        render();
        inputEl.blur();
      }}
    }}
  }});

  // Hydrate optional ?q=...&cat=... URL params
  try {{
    const params = new URLSearchParams(window.location.search);
    const initQ = params.get("q");
    const initCat = params.get("cat");
    if (initQ) {{
      currentQuery = initQ;
      inputEl.value = initQ;
    }}
    if (initCat && Object.prototype.hasOwnProperty.call(CAT_LABELS, initCat)) {{
      activeCat = initCat;
      catBar.querySelectorAll(".cat-btn").forEach((b) => {{
        const isActive = b.getAttribute("data-cat") === activeCat;
        b.classList.toggle("active", isActive);
        b.setAttribute("aria-pressed", isActive ? "true" : "false");
      }});
    }}
  }} catch (_err) {{
    // Ignore malformed query strings
  }}

  render();
}})();
</script>
</body>
</html>
"""


def validate_output(html_text: str, json_text: str) -> list[str]:
    errors: list[str] = []
    for label, text in (("docs/search.html", html_text), ("docs/ecosystem_search_index.json", json_text)):
        if "\r\n" in text:
            errors.append(f"CRLF detected in {label}")
        lower = text.lower()
        cliches = [w for w in BANNED_CLICHES if w in lower]
        if cliches:
            errors.append(f"Banned cliches in {label}: {cliches}")

    for pat in EXTERNAL_CDN_PATTERNS:
        if re.search(pat, html_text, flags=re.IGNORECASE):
            errors.append(f"External CDN pattern matched in docs/search.html: {pat}")

    for pat in GREEN_DISALLOWED_PATTERNS:
        matches = re.findall(pat, html_text, flags=re.IGNORECASE)
        if matches:
            errors.append(f"Disallowed green token in docs/search.html: {sorted(set(matches))}")

    if "what this does not show" not in html_text.lower():
        errors.append("Missing explicit 'What This Does Not Show' boundary in docs/search.html")

    return errors


def write_lf_text(path: Path, content: str) -> None:
    normalized = content.replace("\r\n", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(normalized)


def main() -> int:
    payload = build_index_payload()
    if payload["total_entries"] < 60:
        print(f"[FAIL] Expected >= 60 indexed entries, got {payload['total_entries']}", file=sys.stderr)
        return 1

    json_text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    html_text = render_search_html(payload)

    errors = validate_output(html_text, json_text)
    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    write_lf_text(INDEX_JSON_PATH, json_text)
    write_lf_text(SEARCH_HTML_PATH, html_text)

    counts = payload["category_counts"]
    print(
        f"[OK] Built {INDEX_JSON_PATH.relative_to(REPO_ROOT)} and {SEARCH_HTML_PATH.relative_to(REPO_ROOT)}: "
        f"{payload['total_entries']} entries "
        f"(hubs={counts['hubs']}, repos={counts['repos']}, tracks={counts['tracks']}, "
        f"f1000={counts['f1000']}, interviews={counts['interviews']})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
