#!/usr/bin/env python3
"""Build the Live Ecosystem Map & Deterministic Verification Receipt.

Audits all local docs/**/*.html pages for zero external CDNs, zero banned
cliches, and strict LF line endings, verifies the canonical SHA-256 of
data/canonical/expansion.sqlite, and emits:
  - docs/ecosystem-status.html (zero-CDN Signal Desk Ink-and-Paper theme, zero green)
  - docs/ecosystem_receipt.json (deterministic local verification receipt, LF-only)
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
STATUS_HTML_PATH = DOCS_DIR / "ecosystem-status.html"
RECEIPT_JSON_PATH = DOCS_DIR / "ecosystem_receipt.json"
BROWSER_QA_RECEIPT_PATH = DOCS_DIR / "browser_qa_receipt.json"
EXPANSION_SQLITE_PATH = REPO_ROOT / "data" / "canonical" / "expansion.sqlite"
EXPECTED_EXPANSION_SQLITE_SHA256 = (
    "8a7f48965217673224aeae78ccdd8fce76746f4a915d877748116c3655bc095b"
)

SCHEMA_VERSION = "ai_engineering_portfolio.ecosystem_receipt.v1"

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

CENSUS_BREAKDOWN: dict[str, Any] = {
    "total_live_postings": 23893,
    "sources": [
        {
            "id": "startup-ats",
            "label": "Startup ATS Atlas",
            "repo": "ai-market-intelligence-atlas",
            "hub_url": "https://mehtama1234.github.io/ai-market-intelligence-atlas/",
            "postings": 21328,
            "share_pct": 89.26,
            "full_jds": None,
            "disclosed_salaries": None,
            "scope_note": "Wave 5 live postings across 670 AI startups and 389 ATS boards (3,341 baseline).",
            "bar_color": "var(--rust)",
        },
        {
            "id": "all-market",
            "label": "All-Market AI Jobs",
            "repo": "all-market-ai-jobs",
            "hub_url": "https://mehtama1234.github.io/all-market-ai-jobs/",
            "postings": 1362,
            "share_pct": 5.70,
            "full_jds": 1355,
            "disclosed_salaries": 375,
            "scope_note": "1,355 full JDs (99.49% coverage) and 375 disclosed salaries (27.53%).",
            "bar_color": "var(--ochre)",
        },
        {
            "id": "fortune-1000",
            "label": "Fortune 1000 AI Jobs",
            "repo": "fortune-1000-ai-jobs",
            "hub_url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/",
            "postings": 1203,
            "share_pct": 5.04,
            "full_jds": 1043,
            "disclosed_salaries": 307,
            "scope_note": "1,043 full JDs (86.70% coverage) and 307 disclosed salaries (25.52%) across 1,000 audited enterprises and 21 sectors.",
            "bar_color": "var(--slate)",
        },
    ],
}

GITHUB_PAGES_HUBS: list[dict[str, Any]] = [
    {
        "hub_id": "hub-01",
        "hub_num": "01",
        "name": "AI Engineering Portfolio Hub",
        "repo": "mehtama1234/ai-engineering-portfolio",
        "base_url": "https://mehtama1234.github.io/ai-engineering-portfolio/",
        "repo_url": "https://github.com/mehtama1234/ai-engineering-portfolio",
        "summary": "Unified command center, 136-slide keynote suite, 17-track career kit, apply packs, resume builder, application tracker, and 9-repo proofs.",
        "pages": [
            {
                "title": "Portfolio Hub",
                "href": "index.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/index.html",
                "kind": "Local Hub",
                "detail": "Unified entry point across 17 career playbooks, 3 empirical market hubs, and proof systems.",
            },
            {
                "title": "Flagship Keynote (HTML)",
                "href": "keynotes/00_state_of_production_ai_2026_keynote.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/00_state_of_production_ai_2026_keynote.html",
                "kind": "Keynote",
                "detail": "State of Production AI 2026 flagship interactive HTML deck (part of 136-slide series).",
            },
            {
                "title": "Flagship Keynote (PDF)",
                "href": "keynotes/00_state_of_production_ai_2026_keynote.pdf",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/00_state_of_production_ai_2026_keynote.pdf",
                "kind": "PDF Export",
                "detail": "Print-ready PDF export of the flagship State of Production AI 2026 keynote deck.",
            },
            {
                "title": "17-Track Taxonomy",
                "href": "keynotes/taxonomy.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/taxonomy.html",
                "kind": "Taxonomy",
                "detail": "12 technical (JF01-JF12) and 5 executive/public-sector (NE01-NE05) role taxonomy.",
            },
            {
                "title": "9-Repo Proofs",
                "href": "proofs.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/proofs.html",
                "kind": "Proofs",
                "detail": "Interactive showcase of all 9 standalone proof repos with track filters and boundaries.",
            },
            {
                "title": "Career Command Center",
                "href": "career-kit/index.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/index.html",
                "kind": "Career Kit",
                "detail": "60-second role matcher, 17 playbooks, 51 timed 45-minute drills, and printable sheets.",
            },
            {
                "title": "Apply Packs",
                "href": "career-kit/apply.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/apply.html",
                "kind": "Career Kit",
                "detail": "Ready-to-apply outreach packets, recruiter notes, and proof checklists for all 17 tracks.",
            },
            {
                "title": "Resume Builder",
                "href": "career-kit/resume-builder.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/resume-builder.html",
                "kind": "Career Kit",
                "detail": "1-page ATS-ready resume blueprint composer with print-to-PDF and JSON export.",
            },
            {
                "title": "Application Tracker",
                "href": "career-kit/tracker.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/tracker.html",
                "kind": "Career Kit",
                "detail": "Local-first pipeline tracker pre-seeded with target enterprises and outreach stages.",
            },
            {
                "title": "90-Second Pitch Coach",
                "href": "career-kit/pitch-coach.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/pitch-coach.html",
                "kind": "Career Kit",
                "detail": "Zero-CDN 90-second executive pitch and architecture walkthrough teleprompter for all 9 proof repos and 17 career tracks.",
            },
            {
                "title": "30/60/90 & System Design Memo Studio",
                "href": "career-kit/case-study-studio.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/case-study-studio.html",
                "kind": "Career Kit",
                "detail": "Print-ready 30/60/90-day execution plan and 1-page system design memo studio across all 17 tracks and 9 proof repos.",
            },
            {
                "title": "Launch & Distribution Studio",
                "href": "keynotes/distribution.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/distribution.html",
                "kind": "Distribution",
                "detail": "Ready-to-publish launch threads, executive outreach briefs, and verified ecosystem link kit.",
            },
            {
                "title": "1-Page Executive Sheet",
                "href": "executive-sheet.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/executive-sheet.html",
                "kind": "Print PDF",
                "detail": "Print-ready 1-page Letter/A4 executive summary of 23,893 postings, 17 tracks, and 9 proof repos.",
            },
            {
                "title": "Unified Ecosystem Search",
                "href": "search.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/search.html",
                "kind": "Search",
                "detail": "Zero-CDN instant search & quick-jump portal across live hubs, 9 proof repos, 17 tracks, 20 F1000 accounts, and 12 interview packs.",
            },
            {
                "title": "Unified Print & PDF Download Library (54 PDFs)",
                "href": "downloads.html",
                "live_url": "https://mehtama1234.github.io/ai-engineering-portfolio/docs/downloads.html",
                "kind": "Print Vault",
                "detail": "Zero-CDN catalog of all 54 print-ready US-Letter PDFs across 3 hubs: 5 executive decks/reports, 17 track resumes, 20 F1000 briefs, and 12 interview packs.",
            },
        ],
    },
    {
        "hub_id": "hub-02",
        "hub_num": "02",
        "name": "Fortune 1000 AI Jobs Hub",
        "repo": "mehtama1234/fortune-1000-ai-jobs",
        "base_url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/",
        "repo_url": "https://github.com/mehtama1234/fortune-1000-ai-jobs",
        "summary": "Public ATS audit of all 1,000 Fortune 1000 enterprises with 1,203 live AI postings (1,043 full JDs, 307 disclosed salaries).",
        "pages": [
            {
                "title": "F1000 Dashboard",
                "href": "https://mehtama1234.github.io/fortune-1000-ai-jobs/",
                "live_url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/",
                "kind": "Live Hub",
                "detail": "Enterprise AI hiring dashboard across all 1,000 Fortune 1000 companies and 1,203 live roles.",
            },
            {
                "title": "F1000 Target Briefs",
                "href": "https://mehtama1234.github.io/fortune-1000-ai-jobs/target-briefs.html",
                "live_url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/target-briefs.html",
                "kind": "Briefs",
                "detail": "20 flagship enterprise target briefs (422 live roles) mapping open AI roles, stack signals, and outreach angles.",
            },
            {
                "title": "F1000 21-Sector Matrix",
                "href": "https://mehtama1234.github.io/fortune-1000-ai-jobs/sectors.html",
                "live_url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/sectors.html",
                "kind": "Matrix",
                "detail": "Cross-sector breakdown of Fortune 1000 AI demand, JD coverage, and salary bands across 21 sectors.",
            },
            {
                "title": "1,000-Company Lookup",
                "href": "https://mehtama1234.github.io/fortune-1000-ai-jobs/company-lookup.html",
                "live_url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/company-lookup.html",
                "kind": "Lookup",
                "detail": "Instant lookup across all 1,000 audited Fortune 1000 enterprises with ATS status and open AI roles.",
            },
            {
                "title": "F1000 Hiring Trends",
                "href": "https://mehtama1234.github.io/fortune-1000-ai-jobs/trends.html",
                "live_url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/trends.html",
                "kind": "Trends",
                "detail": "Longitudinal Fortune 1000 AI hiring trends, sector velocity, and salary disclosure shifts.",
            },
            {
                "title": "F1000 Open Data & Feeds",
                "href": "https://mehtama1234.github.io/fortune-1000-ai-jobs/open-data.html",
                "live_url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/open-data.html",
                "kind": "Open Data",
                "detail": "Downloadable JSON/CSV datasets, field schemas, and SHA-256 checksums for the Fortune 1000 AI census.",
            },
            {
                "title": "F1000 Live Role Explorer",
                "href": "https://mehtama1234.github.io/fortune-1000-ai-jobs/roles.html",
                "live_url": "https://mehtama1234.github.io/fortune-1000-ai-jobs/roles.html",
                "kind": "Role Explorer",
                "detail": "Filterable explorer across all 1,203 live Fortune 1000 AI requisitions by company, sector, track, and salary range.",
            },
        ],
    },
    {
        "hub_id": "hub-03",
        "hub_num": "03",
        "name": "All-Market AI Jobs Hub",
        "repo": "mehtama1234/all-market-ai-jobs",
        "base_url": "https://mehtama1234.github.io/all-market-ai-jobs/",
        "repo_url": "https://github.com/mehtama1234/all-market-ai-jobs",
        "summary": "Cross-market AI hiring census covering 1,362 live AI postings (1,355 full JDs, 375 disclosed salaries) plus interactive interview, comp, and skills tools.",
        "pages": [
            {
                "title": "All-Market Atlas",
                "href": "https://mehtama1234.github.io/all-market-ai-jobs/",
                "live_url": "https://mehtama1234.github.io/all-market-ai-jobs/",
                "kind": "Live Hub",
                "detail": "Open-market census across public job APIs showing the 1,362-role AI demand landscape.",
            },
            {
                "title": "Interview Simulator",
                "href": "https://mehtama1234.github.io/all-market-ai-jobs/interviews.html",
                "live_url": "https://mehtama1234.github.io/all-market-ai-jobs/interviews.html",
                "kind": "Simulator",
                "detail": "12-track, 5-round interactive AI engineering interview simulator with grading rubrics.",
            },
            {
                "title": "Comp Benchmark",
                "href": "https://mehtama1234.github.io/all-market-ai-jobs/comp-benchmark.html",
                "live_url": "https://mehtama1234.github.io/all-market-ai-jobs/comp-benchmark.html",
                "kind": "Benchmark",
                "detail": "Zero-CDN compensation and offer benchmark calculator anchored to disclosed salary ranges.",
            },
            {
                "title": "Skills Matrix",
                "href": "https://mehtama1234.github.io/all-market-ai-jobs/skills-matrix.html",
                "live_url": "https://mehtama1234.github.io/all-market-ai-jobs/skills-matrix.html",
                "kind": "Matrix",
                "detail": "Empirical co-occurrence and frequency matrix of production AI skills across full JDs.",
            },
            {
                "title": "Profile-to-Live-Job Matcher",
                "href": "https://mehtama1234.github.io/all-market-ai-jobs/matcher.html",
                "live_url": "https://mehtama1234.github.io/all-market-ai-jobs/matcher.html",
                "kind": "Matcher",
                "detail": "Client-side skill and track matcher ranking live All-Market AI postings against your profile.",
            },
            {
                "title": "All-Market Hiring Trends",
                "href": "https://mehtama1234.github.io/all-market-ai-jobs/trends.html",
                "live_url": "https://mehtama1234.github.io/all-market-ai-jobs/trends.html",
                "kind": "Trends",
                "detail": "Longitudinal All-Market AI demand trends, track growth, and compensation movement.",
            },
            {
                "title": "All-Market Open Data & Feeds",
                "href": "https://mehtama1234.github.io/all-market-ai-jobs/open-data.html",
                "live_url": "https://mehtama1234.github.io/all-market-ai-jobs/open-data.html",
                "kind": "Open Data",
                "detail": "Downloadable JSON/CSV datasets, track rollups, and SHA-256 checksums for the All-Market AI census.",
            },
            {
                "title": "Cross-Census Comparison",
                "href": "https://mehtama1234.github.io/all-market-ai-jobs/cross-census.html",
                "live_url": "https://mehtama1234.github.io/all-market-ai-jobs/cross-census.html",
                "kind": "Cross-Census",
                "detail": "Unified side-by-side comparison across Startup ATS, Fortune 1000, and All-Market AI hiring censuses.",
            },
            {
                "title": "Offer & Comp Negotiation Workbench",
                "href": "https://mehtama1234.github.io/all-market-ai-jobs/negotiation.html",
                "live_url": "https://mehtama1234.github.io/all-market-ai-jobs/negotiation.html",
                "kind": "Negotiation",
                "detail": "Empirical compensation negotiation workbench anchored to disclosed AI salary bands across all tracks.",
            },
            {
                "title": "All-Market Employers Directory",
                "href": "https://mehtama1234.github.io/all-market-ai-jobs/employers.html",
                "live_url": "https://mehtama1234.github.io/all-market-ai-jobs/employers.html",
                "kind": "Directory",
                "detail": "Searchable directory of active All-Market AI employers ranked by role volume, track breadth, and salary coverage.",
            },
        ],
    },
    {
        "hub_id": "hub-04",
        "hub_num": "04",
        "name": "AI Market Intelligence Atlas",
        "repo": "mehtama1234/ai-market-intelligence-atlas",
        "base_url": "https://mehtama1234.github.io/ai-market-intelligence-atlas/",
        "repo_url": "https://github.com/mehtama1234/ai-market-intelligence-atlas",
        "summary": "Startup ATS intelligence universe covering 21,328 Wave 5 live postings across 670 AI startups, 389 ATS boards, 140 dossiers, 180 patents, and 120 papers.",
        "pages": [
            {
                "title": "Startup ATS Atlas",
                "href": "https://mehtama1234.github.io/ai-market-intelligence-atlas/",
                "live_url": "https://mehtama1234.github.io/ai-market-intelligence-atlas/",
                "kind": "Live Hub",
                "detail": "Interactive Startup ATS hiring atlas covering 21,328 live postings and company dossiers.",
            },
        ],
    },
    {
        "hub_id": "hub-05",
        "hub_num": "05",
        "name": "Interactive Proof Demos",
        "repo": "mehtama1234/triton-kernel-lab + 2",
        "base_url": "https://mehtama1234.github.io/triton-kernel-lab/",
        "repo_url": "https://github.com/mehtama1234?tab=repositories",
        "summary": "Standalone interactive GitHub Pages demos for GPU kernel rooflines (JF06), 4x4 INT8 systolic RTL (JF07), and CBF robotics safety replay (JF08).",
        "pages": [
            {
                "title": "JF06 Live Roofline Demo",
                "href": "https://mehtama1234.github.io/triton-kernel-lab/",
                "live_url": "https://mehtama1234.github.io/triton-kernel-lab/",
                "kind": "JF06 Demo",
                "detail": "Interactive H100/B200 roofline, fused RMSNorm (2.5x HBM), and FlashAttention (33.0x HBM) demo.",
            },
            {
                "title": "JF07 Live Systolic RTL Demo",
                "href": "https://mehtama1234.github.io/silicon-roofline-rtl/",
                "live_url": "https://mehtama1234.github.io/silicon-roofline-rtl/",
                "kind": "JF07 Demo",
                "detail": "Cycle-accurate 4x4 INT8 systolic array explorer and 7nm weight-stationary energy demo.",
            },
            {
                "title": "JF08 Live CBF Safety Replay",
                "href": "https://mehtama1234.github.io/physai-safety-sim/",
                "live_url": "https://mehtama1234.github.io/physai-safety-sim/",
                "kind": "JF08 Demo",
                "detail": "Interactive stopping-distance Control Barrier Function shield replay vs compounding failure law.",
            },
        ],
    },
]

PROOF_REPOS: list[dict[str, Any]] = [
    {
        "num": "01",
        "slug": "ai-platform-mesh",
        "live_demo_url": "https://mehtama1234.github.io/ai-platform-mesh/",
        "title": "AI Platform Mesh",
        "domain": "Multi-Tenant Control Plane & Agentic Runtime",
        "repo_url": "https://github.com/mehtama1234/ai-platform-mesh",
        "tracks": ["JF04", "JF05", "JF11", "NE01", "NE05"],
        "ci_receipt": "24/24 pre-release gates passing · 41 ms p95 routing · hard HTTP 429 spend caps · BYOK studio · SHA-256 Proof Receipts",
    },
    {
        "num": "02",
        "slug": "trustplane-firewall",
        "live_demo_url": "https://mehtama1234.github.io/trustplane-firewall/",
        "title": "TrustPlane Firewall",
        "domain": "Runtime Prompt-Injection & Policy Shield",
        "repo_url": "https://github.com/mehtama1234/trustplane-firewall",
        "tracks": ["JF09", "JF02", "NE02", "NE05"],
        "ci_receipt": "41/42 adversarial probes blocked · 1 explicit logged bypass · 64/64 deterministic tests passing",
    },
    {
        "num": "03",
        "slug": "inferlens-bench",
        "live_demo_url": "https://mehtama1234.github.io/inferlens-bench/",
        "title": "InferLens Bench",
        "domain": "Inference Roofline, KV-Cache & Failover Economics",
        "repo_url": "https://github.com/mehtama1234/inferlens-bench",
        "tracks": ["JF05", "JF06", "JF07", "NE03"],
        "ci_receipt": "Deterministic prefill/decode roofline · analytical KV-cache sizing · multi-region failover cost per 1M tokens",
    },
    {
        "num": "04",
        "slug": "vericite-rag",
        "live_demo_url": "https://mehtama1234.github.io/vericite-rag/",
        "title": "VeriCite RAG",
        "domain": "Citation-Verified Retrieval & Abstention",
        "repo_url": "https://github.com/mehtama1234/vericite-rag",
        "tracks": ["JF03", "JF10", "JF11", "NE02"],
        "ci_receipt": "Strict claim-to-source span verification · deterministic abstention + human escalation queue on low evidence",
    },
    {
        "num": "05",
        "slug": "clinical-audit-workbench",
        "live_demo_url": "https://mehtama1234.github.io/clinical-audit-workbench/",
        "title": "Clinical Audit Workbench",
        "domain": "HIPAA Safe Harbor & 21 CFR Part 11",
        "repo_url": "https://github.com/mehtama1234/clinical-audit-workbench",
        "tracks": ["JF10", "JF09", "NE02"],
        "ci_receipt": "HIPAA Safe Harbor identifier redaction · 21 CFR Part 11 hash-chained tamper-evident audit exports (synthetic fixtures)",
    },
    {
        "num": "06",
        "slug": "dataforge-align",
        "live_demo_url": "https://mehtama1234.github.io/dataforge-align/",
        "title": "DataForge Align",
        "domain": "Preference Data Curation & Controlled DPO Sweep",
        "repo_url": "https://github.com/mehtama1234/dataforge-align",
        "tracks": ["JF01", "JF02", "JF03"],
        "ci_receipt": "Controlled DPO ablation: uncleaned 81.25% -> cleaned 100.0% holdout accuracy (+18.75 pts) · 6x holdout loss reduction",
    },
    {
        "num": "07",
        "slug": "triton-kernel-lab",
        "title": "Triton Kernel Lab",
        "domain": "Fused GPU Kernels & H100/B200 Roofline",
        "repo_url": "https://github.com/mehtama1234/triton-kernel-lab",
        "live_demo_url": "https://mehtama1234.github.io/triton-kernel-lab/",
        "live_demo_label": "JF06 Live Roofline Demo",
        "tracks": ["JF06", "JF01", "JF05"],
        "ci_receipt": "@triton.jit fused RMSNorm (2.5x HBM reduction) · SRAM-tiled FlashAttention (33.0x HBM, max_abs_err < 1e-12) · H100/B200 roofline",
    },
    {
        "num": "08",
        "slug": "silicon-roofline-rtl",
        "title": "Silicon Roofline RTL",
        "domain": "Synthesizable SystemVerilog Systolic Array & 7nm Energy",
        "repo_url": "https://github.com/mehtama1234/silicon-roofline-rtl",
        "live_demo_url": "https://mehtama1234.github.io/silicon-roofline-rtl/",
        "live_demo_label": "JF07 Live Systolic RTL Demo",
        "tracks": ["JF07", "JF06", "NE03"],
        "ci_receipt": "Synthesizable 4x4 INT8 systolic array (mac_pe.sv, systolic_4x4.sv) · bit-exact verifier (0 bit mismatches) · 7nm 11.9x WS energy savings",
    },
    {
        "num": "09",
        "slug": "physai-safety-sim",
        "title": "PhysAI Safety Sim",
        "domain": "Control Barrier Function Shield & ROS2 Telemetry",
        "repo_url": "https://github.com/mehtama1234/physai-safety-sim",
        "live_demo_url": "https://mehtama1234.github.io/physai-safety-sim/",
        "live_demo_label": "JF08 Live CBF Safety Replay",
        "tracks": ["JF08", "NE05"],
        "ci_receipt": "Stopping-distance CBF safety shield: 100.0% (200/200) episode safety vs 0.95^20 = 35.85% compounding failure law · ROS2 JSONL telemetry",
    },
]


def compute_file_sha256_lower(path: Path) -> str:
    """Compute exact raw SHA-256 hex digest (lowercase) for any file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def audit_html_file(path: Path, repo_root: Path = REPO_ROOT) -> tuple[dict[str, Any], list[str]]:
    """Audit one HTML file under docs/ for LF endings, zero CDN, and zero cliches."""
    rel_path = path.relative_to(repo_root).as_posix()
    raw = path.read_bytes()
    lf_only = b"\r\n" not in raw
    normalized = raw.replace(b"\r\n", b"\n")
    text = normalized.decode("utf-8")
    lower_text = text.lower()

    errors: list[str] = []
    if not lf_only:
        errors.append(f"CRLF line endings detected in {rel_path}")
    if len(normalized) == 0:
        errors.append(f"Empty HTML file: {rel_path}")

    cdn_hits = [
        pat for pat in EXTERNAL_CDN_PATTERNS if re.search(pat, text, flags=re.IGNORECASE)
    ]
    if cdn_hits:
        errors.append(f"External CDN/script/link detected in {rel_path}: {cdn_hits}")

    cliche_hits = [word for word in BANNED_CLICHES if word in lower_text]
    if cliche_hits:
        errors.append(f"Banned cliches detected in {rel_path}: {cliche_hits}")

    entry = {
        "path": rel_path,
        "bytes": len(normalized),
        "sha256": hashlib.sha256(normalized).hexdigest(),
        "lf_only": lf_only,
        "zero_cdn": len(cdn_hits) == 0,
        "zero_cliches": len(cliche_hits) == 0,
    }
    return entry, errors


def check_zero_green(text: str, label: str) -> list[str]:
    """Verify the rendered Signal Desk HTML contains zero green hex codes or keywords."""
    errors: list[str] = []
    for pat in GREEN_DISALLOWED_PATTERNS:
        matches = re.findall(pat, text, flags=re.IGNORECASE)
        if matches:
            errors.append(f"Disallowed green token in {label}: {sorted(set(matches))}")
    return errors


def load_browser_qa_receipt(repo_root: Path = REPO_ROOT) -> dict[str, Any] | None:
    """Load docs/browser_qa_receipt.json if present on disk."""
    path = repo_root / "docs" / "browser_qa_receipt.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def audit_all_docs(repo_root: Path = REPO_ROOT) -> tuple[dict[str, Any], list[str]]:
    """Audit all docs/**/*.html files and data/canonical/expansion.sqlite."""
    docs_dir = repo_root / "docs"
    html_paths = sorted(docs_dir.rglob("*.html"), key=lambda p: p.relative_to(repo_root).as_posix())

    pages: list[dict[str, Any]] = []
    errors: list[str] = []

    for hpath in html_paths:
        entry, page_errors = audit_html_file(hpath, repo_root=repo_root)
        pages.append(entry)
        errors.extend(page_errors)

    sqlite_path = repo_root / "data" / "canonical" / "expansion.sqlite"
    if sqlite_path.is_file():
        actual_sha = compute_file_sha256_lower(sqlite_path)
    else:
        actual_sha = ""
    sqlite_ok = actual_sha == EXPECTED_EXPANSION_SQLITE_SHA256
    if not sqlite_ok:
        errors.append(
            "data/canonical/expansion.sqlite SHA-256 mismatch: "
            f"expected {EXPECTED_EXPANSION_SQLITE_SHA256}, got {actual_sha or 'MISSING'}"
        )

    total_pages = len(pages)
    zero_cdn_pass = sum(1 for p in pages if p["zero_cdn"])
    zero_cliches_pass = sum(1 for p in pages if p["zero_cliches"])
    lf_only_pass = sum(1 for p in pages if p["lf_only"])

    # Verify census arithmetic deterministically
    census_sum = sum(src["postings"] for src in CENSUS_BREAKDOWN["sources"])
    if census_sum != CENSUS_BREAKDOWN["total_live_postings"]:
        errors.append(
            f"Census sum mismatch: {census_sum} != {CENSUS_BREAKDOWN['total_live_postings']}"
        )

    browser_qa_raw = load_browser_qa_receipt(repo_root=repo_root)
    browser_qa_summary: dict[str, Any] | None = None
    if browser_qa_raw and isinstance(browser_qa_raw.get("summary"), dict):
        bqa_s = browser_qa_raw["summary"]
        browser_qa_summary = {
            "contract": browser_qa_raw.get("contract", ""),
            "engine": browser_qa_raw.get("engine", "playwright-chromium-headless"),
            "receipt_href": "browser_qa_receipt.json",
            "pages": int(bqa_s.get("pages", 0)),
            "viewports": int(bqa_s.get("viewports", 0)),
            "passed": int(bqa_s.get("passed", 0)),
            "overflows": int(bqa_s.get("overflows", 0)),
            "console_errors": int(bqa_s.get("console_errors", 0)),
            "page_errors": int(bqa_s.get("page_errors", 0)),
            "external_requests": int(bqa_s.get("external_requests", 0)),
            "all_passed": bool(bqa_s.get("all_passed", False)),
        }

    receipt: dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "local_audit_summary": {
            "docs_html_total": total_pages,
            "docs_html_zero_cdn_pass": zero_cdn_pass,
            "docs_html_zero_cliches_pass": zero_cliches_pass,
            "docs_html_lf_only_pass": lf_only_pass,
            "all_local_invariants_pass": (
                total_pages > 0
                and zero_cdn_pass == total_pages
                and zero_cliches_pass == total_pages
                and lf_only_pass == total_pages
                and sqlite_ok
                and len(errors) == 0
            ),
        },
        "expansion_sqlite": {
            "path": "data/canonical/expansion.sqlite",
            "expected_sha256": EXPECTED_EXPANSION_SQLITE_SHA256,
            "actual_sha256": actual_sha,
            "verified": sqlite_ok,
        },
        "browser_qa": browser_qa_summary,
        "census": CENSUS_BREAKDOWN,
        "hubs_count": len(GITHUB_PAGES_HUBS),
        "sitemap_destinations_count": sum(len(h["pages"]) for h in GITHUB_PAGES_HUBS),
        "proof_repositories_count": len(PROOF_REPOS),
        "hubs": GITHUB_PAGES_HUBS,
        "proof_repositories": PROOF_REPOS,
        "audited_pages": pages,
    }
    return receipt, errors


def render_ecosystem_html(receipt: dict[str, Any]) -> str:
    """Render docs/ecosystem-status.html in zero-CDN Signal Desk Ink-and-Paper theme."""
    summary = receipt["local_audit_summary"]
    sqlite_info = receipt["expansion_sqlite"]
    total_pages = summary["docs_html_total"]
    zero_cdn_pass = summary["docs_html_zero_cdn_pass"]
    zero_cliches_pass = summary["docs_html_zero_cliches_pass"]
    lf_only_pass = summary["docs_html_lf_only_pass"]
    all_pass = summary["all_local_invariants_pass"]
    sqlite_short = f"{sqlite_info['actual_sha256'][:12]}...{sqlite_info['actual_sha256'][-8:]}"

    bqa = receipt.get("browser_qa") or {}
    bqa_available = bool(bqa)
    bqa_pages = int(bqa.get("pages", 0))
    bqa_viewports = int(bqa.get("viewports", 0))
    bqa_passed = int(bqa.get("passed", 0))
    bqa_overflows = int(bqa.get("overflows", 0))
    bqa_console_errors = int(bqa.get("console_errors", 0))
    bqa_page_errors = int(bqa.get("page_errors", 0))
    bqa_total_errors = bqa_console_errors + bqa_page_errors
    bqa_ext = int(bqa.get("external_requests", 0))
    bqa_all_passed = bool(bqa.get("all_passed", False))
    bqa_kpi_value = f"{bqa_passed} / {bqa_viewports} PASS" if bqa_available else "NOT RUN"
    bqa_kpi_note = (
        f"Playwright Chromium · {bqa_overflows} overflows · {bqa_total_errors} console/page errors · {bqa_ext} ext req · "
        '<a href="browser_qa_receipt.json">JSON Receipt</a>'
        if bqa_available
        else 'Run <code>python3 scripts/verify_new_docs_browser.py</code>'
    )
    bqa_badge_class = "badge-ok" if (bqa_available and bqa_all_passed) else "badge-fail"
    bqa_badge_text = (
        f"{bqa_passed}/{bqa_viewports} PASS"
        if (bqa_available and bqa_all_passed)
        else ("FAIL" if bqa_available else "PENDING")
    )

    hubs_json = json.dumps(GITHUB_PAGES_HUBS, ensure_ascii=False).replace("</", "<\\/")
    repos_json = json.dumps(PROOF_REPOS, ensure_ascii=False).replace("</", "<\\/")

    # Build static census bars and rows
    census_rows_html: list[str] = []
    for src in CENSUS_BREAKDOWN["sources"]:
        jds_cell = (
            f"{src['full_jds']:,} ({src['full_jds'] / src['postings'] * 100:.2f}%)"
            if src["full_jds"] is not None
            else "ATS metadata"
        )
        sal_cell = (
            f"{src['disclosed_salaries']:,} ({src['disclosed_salaries'] / src['postings'] * 100:.2f}%)"
            if src["disclosed_salaries"] is not None
            else "Board-level"
        )
        census_rows_html.append(
            f"""          <tr>
            <td><strong><a href="{html.escape(src['hub_url'])}" target="_blank" rel="noopener noreferrer">{html.escape(src['label'])}</a></strong><div class="cell-sub">{html.escape(src['repo'])}</div></td>
            <td class="num"><strong>{src['postings']:,}</strong></td>
            <td class="num">{src['share_pct']:.2f}%</td>
            <td class="num">{jds_cell}</td>
            <td class="num">{sal_cell}</td>
            <td>{html.escape(src['scope_note'])}</td>
          </tr>"""
        )

    census_bars_html: list[str] = []
    for src in CENSUS_BREAKDOWN["sources"]:
        bar_width = max(src["share_pct"], 4.0)
        census_bars_html.append(
            f"""        <div class="bar-row">
          <div class="bar-meta">
            <span><strong>{html.escape(src['label'])}</strong> · <code>{html.escape(src['repo'])}</code></span>
            <span class="mono">{src['postings']:,} postings ({src['share_pct']:.2f}%)</span>
          </div>
          <div class="bar-track" aria-hidden="true">
            <div class="bar-fill" style="width: {bar_width:.2f}%; background: {src['bar_color']};"></div>
          </div>
        </div>"""
        )

    audit_rows_html: list[str] = []
    for page in receipt["audited_pages"]:
        sha_short = page["sha256"][:16]
        audit_rows_html.append(
            f"""          <tr>
            <td><code>{html.escape(page['path'])}</code></td>
            <td class="num mono">{page['bytes']:,}</td>
            <td class="mono">{sha_short}...</td>
            <td class="center"><span class="badge {'badge-ok' if page['lf_only'] else 'badge-fail'}">{'PASS' if page['lf_only'] else 'FAIL'}</span></td>
            <td class="center"><span class="badge {'badge-ok' if page['zero_cdn'] else 'badge-fail'}">{'PASS' if page['zero_cdn'] else 'FAIL'}</span></td>
            <td class="center"><span class="badge {'badge-ok' if page['zero_cliches'] else 'badge-fail'}">{'PASS' if page['zero_cliches'] else 'FAIL'}</span></td>
          </tr>"""
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Live Ecosystem Map &amp; Verification Receipt · Signal Desk</title>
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

  code {{
    background: var(--paper-subtle);
    border: 1px solid var(--rule);
    padding: 1px 5px;
    border-radius: 2px;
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
    max-width: 78ch;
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
    padding: 24px 20px 56px;
    display: flex;
    flex-direction: column;
    gap: 32px;
  }}

  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
  }}

  .kpi-card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--rust);
    padding: 14px 15px;
  }}

  .kpi-label {{
    font: 700 10.5px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--ink-muted);
  }}

  .kpi-value {{
    font: 700 22px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink);
    margin: 6px 0 4px;
  }}

  .kpi-note {{
    font-size: 12.5px;
    color: var(--ink-muted);
  }}

  .section-head {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 12px;
    padding-bottom: 10px;
    border-bottom: 1px solid var(--ink);
    margin-bottom: 16px;
  }}

  .section-head h2 {{
    margin: 0;
    font: 700 22px/1.2 Georgia, "Times New Roman", serif;
  }}

  .section-kicker {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.09em;
    color: var(--rust);
  }}

  .controls {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 14px;
  }}

  .filter-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }}

  .filter-btn {{
    cursor: pointer;
    padding: 6px 10px;
    background: var(--paper-card);
    border: 1px solid var(--rule);
    color: var(--ink);
    font: 600 11.5px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}
  .filter-btn:hover {{
    border-color: var(--rust);
  }}
  .filter-btn.active {{
    background: var(--ink);
    border-color: var(--ink);
    color: var(--paper-card);
  }}

  .search-input {{
    min-width: 240px;
    padding: 7px 11px;
    background: var(--paper-card);
    border: 1px solid var(--rule);
    color: var(--ink);
    font: 13px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }}
  .search-input:focus {{
    outline: 2px solid var(--rust);
    outline-offset: -1px;
  }}

  .hub-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
  }}

  .hub-card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    padding: 18px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}

  .hub-top {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
    border-bottom: 1px solid var(--rule);
    padding-bottom: 10px;
  }}

  .hub-tag {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--rust);
    text-transform: uppercase;
    letter-spacing: 0.08em;
  }}

  .hub-card h3 {{
    margin: 4px 0 4px;
    font: 700 18px/1.25 Georgia, "Times New Roman", serif;
  }}

  .hub-desc {{
    margin: 0;
    font-size: 13.5px;
    color: var(--ink-muted);
  }}

  .page-list {{
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}

  .page-item {{
    padding: 9px 11px;
    background: var(--paper);
    border: 1px solid var(--rule);
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
  }}

  .page-item-title {{
    font-weight: 700;
    font-size: 14px;
  }}

  .page-item-detail {{
    font-size: 12.5px;
    color: var(--ink-muted);
    margin-top: 2px;
  }}

  .kind-chip {{
    flex-shrink: 0;
    padding: 2px 7px;
    background: var(--rust-tint);
    border: 1px solid var(--rule);
    color: var(--rust-dark);
    font: 700 10.5px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
  }}

  .repo-grid {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px;
  }}

  .repo-card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-left: 4px solid var(--rust);
    padding: 15px;
    display: flex;
    flex-direction: column;
    gap: 9px;
  }}

  .repo-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 8px;
  }}

  .repo-num {{
    font: 700 11px/1 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--rust);
  }}

  .repo-card h3 {{
    margin: 2px 0 0;
    font: 700 16.5px/1.25 Georgia, "Times New Roman", serif;
  }}

  .repo-domain {{
    font-size: 12.5px;
    color: var(--ink-muted);
  }}

  .repo-receipt {{
    margin: 0;
    padding: 8px 10px;
    background: var(--paper);
    border: 1px solid var(--rule);
    font-size: 12.5px;
    line-height: 1.45;
  }}

  .track-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
    margin-top: auto;
  }}

  .track-chip {{
    padding: 2px 6px;
    background: var(--ochre-tint);
    border: 1px solid var(--rule);
    color: var(--ink);
    font: 700 10.5px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }}

  .panel {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    padding: 18px;
  }}

  .bars {{
    display: flex;
    flex-direction: column;
    gap: 12px;
    margin-bottom: 18px;
  }}

  .bar-meta {{
    display: flex;
    justify-content: space-between;
    gap: 10px;
    font-size: 13.5px;
    margin-bottom: 4px;
  }}

  .bar-track {{
    height: 12px;
    background: var(--paper-subtle);
    border: 1px solid var(--rule);
    overflow: hidden;
  }}

  .bar-fill {{
    height: 100%;
  }}

  .table-wrap {{
    overflow-x: auto;
  }}

  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13.5px;
  }}

  th, td {{
    text-align: left;
    padding: 9px 10px;
    border-bottom: 1px solid var(--rule);
    vertical-align: top;
  }}

  th {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--ink-muted);
    background: var(--paper-subtle);
    border-bottom: 2px solid var(--ink);
  }}

  td.num, th.num {{
    text-align: right;
    white-space: nowrap;
  }}

  td.center, th.center {{
    text-align: center;
    white-space: nowrap;
  }}

  .cell-sub {{
    font: 11.5px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
    margin-top: 2px;
  }}

  .badge {{
    display: inline-block;
    padding: 2px 7px;
    font: 700 10.5px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    border: 1px solid var(--rule);
  }}

  .badge-ok {{
    background: var(--rust-tint);
    color: var(--rust-dark);
    border-color: var(--rust);
  }}

  .badge-fail {{
    background: var(--ink);
    color: var(--paper-card);
    border-color: var(--ink);
  }}

  .receipt-banner {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 12px 14px;
    background: var(--paper);
    border: 1px solid var(--rule);
    border-left: 4px solid var(--ochre);
    margin-bottom: 14px;
  }}

  .receipt-banner > *,
  .footer-meta > * {{
    min-width: 0;
    max-width: 100%;
    overflow-wrap: anywhere;
    word-break: break-word;
  }}

  code, .mono {{
    overflow-wrap: anywhere;
    word-break: break-word;
  }}

  .boundary-box {{
    background: var(--paper-card);
    border: 2px solid var(--ink);
    border-left: 6px solid var(--rust);
    padding: 20px 22px;
  }}

  .boundary-box h2 {{
    margin: 0 0 10px;
    font: 700 19px/1.2 Georgia, "Times New Roman", serif;
  }}

  .boundary-box ul {{
    margin: 0;
    padding-left: 20px;
    display: flex;
    flex-direction: column;
    gap: 7px;
    font-size: 14px;
  }}

  .footer-meta {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 10px;
    margin-top: 14px;
    padding-top: 12px;
    border-top: 1px solid var(--rule);
    font: 12px/1.4 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
  }}

  details summary {{
    cursor: pointer;
    font: 700 12.5px/1.4 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--rust-dark);
    padding: 6px 0;
  }}

  .empty-state {{
    padding: 18px;
    background: var(--paper-card);
    border: 1px dashed var(--rule);
    color: var(--ink-muted);
    font-style: italic;
  }}

  @media (max-width: 1080px) {{
    .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .repo-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  }}

  @media (max-width: 760px) {{
    .kpi-grid {{ grid-template-columns: minmax(0, 1fr); }}
    .hub-grid {{ grid-template-columns: minmax(0, 1fr); }}
    .repo-grid {{ grid-template-columns: minmax(0, 1fr); }}
    .masthead h1 {{ font-size: 24px; }}
  }}
</style>
</head>
<body>
  <header class="masthead">
    <div class="eyebrow">Signal Desk · Deterministic Verification Receipt &amp; Live Ecosystem Map</div>
    <div class="masthead-row">
      <div>
        <h1>AI Engineering Ecosystem Status &amp; Verification Receipt</h1>
        <p class="masthead-sub">
          Complete sitemap across all {len(GITHUB_PAGES_HUBS)} GitHub Pages hubs, all {len(PROOF_REPOS)} standalone public proof repositories,
          the 23,893-posting empirical census, and local SHA-256 integrity checks for <code>docs/**/*.html</code>
          and <code>data/canonical/expansion.sqlite</code>.
        </p>
      </div>
      <div>
        <a class="nav-pill primary" href="ecosystem_receipt.json">View JSON Receipt</a>
      </div>
    </div>
    <nav class="nav-strip" aria-label="Ecosystem Navigation">
      <a class="nav-pill" href="index.html">Portfolio Hub</a>
      <a class="nav-pill" href="proofs.html">9-Repo Proofs</a>
      <a class="nav-pill" href="career-kit/index.html">Career Command Center</a>
      <a class="nav-pill" href="keynotes/index.html">Keynotes (136 Slides)</a>
      <a class="nav-pill" href="#sitemap">{len(GITHUB_PAGES_HUBS)}-Hub Sitemap</a>
      <a class="nav-pill" href="#proof-repos">9 Proof Repos</a>
      <a class="nav-pill" href="#census">23,893 Census</a>
      <a class="nav-pill" href="#local-audit">Local Audit Ledger</a>
      <a class="nav-pill" href="#not-shown">What This Does Not Show</a>
    </nav>
  </header>

  <main class="wrap">
    <section class="kpi-grid" aria-label="Verification Summary">
      <div class="kpi-card">
        <div class="kpi-label">GitHub Pages Hubs</div>
        <div class="kpi-value">{len(GITHUB_PAGES_HUBS)} Hubs · {sum(len(h['pages']) for h in GITHUB_PAGES_HUBS)} Pages</div>
        <div class="kpi-note">Portfolio, F1000, All-Market, Startup ATS, Proof Demos</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Standalone Proof Repos</div>
        <div class="kpi-value">{len(PROOF_REPOS)} / {len(PROOF_REPOS)} Public</div>
        <div class="kpi-note">CI-verified receipts mapped across JF01–NE05</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Live Postings Census</div>
        <div class="kpi-value">{CENSUS_BREAKDOWN['total_live_postings']:,}</div>
        <div class="kpi-note">21,328 Startup + 1,203 F1000 + 1,362 All-Market</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Local Docs Audit</div>
        <div class="kpi-value">{zero_cdn_pass} / {total_pages} PASS</div>
        <div class="kpi-note">Zero CDN · Zero banned phrasing · {lf_only_pass}/{total_pages} LF-only</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Canonical SQLite Lock</div>
        <div class="kpi-value">{'VERIFIED' if sqlite_info['verified'] else 'MISMATCH'}</div>
        <div class="kpi-note"><code>{sqlite_short}</code></div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Browser QA Receipt</div>
        <div class="kpi-value">{bqa_kpi_value}</div>
        <div class="kpi-note">{bqa_kpi_note}</div>
      </div>
    </section>

    <section id="sitemap">
      <div class="section-head">
        <div>
          <div class="section-kicker">Section 01 · Live Sitemap</div>
          <h2>All {len(GITHUB_PAGES_HUBS)} GitHub Pages Hubs &amp; Core Destinations</h2>
        </div>
        <div class="mono">{len(GITHUB_PAGES_HUBS)} Hubs · {sum(len(h['pages']) for h in GITHUB_PAGES_HUBS)} Linked Destinations</div>
      </div>
      <div class="controls">
        <div class="filter-bar" id="hubFilterBar" role="group" aria-label="Filter hubs">
          <button type="button" class="filter-btn active" data-hub="all">All {len(GITHUB_PAGES_HUBS)} Hubs</button>
          <button type="button" class="filter-btn" data-hub="hub-01">01 · Portfolio</button>
          <button type="button" class="filter-btn" data-hub="hub-02">02 · Fortune 1000</button>
          <button type="button" class="filter-btn" data-hub="hub-03">03 · All-Market</button>
          <button type="button" class="filter-btn" data-hub="hub-04">04 · Startup ATS</button>
          <button type="button" class="filter-btn" data-hub="hub-05">05 · Proof Demos</button>
        </div>
        <input id="sitemapSearch" class="search-input" type="search" placeholder="Filter sitemap pages or repos..." aria-label="Filter sitemap pages">
      </div>
      <div id="hubGrid" class="hub-grid"></div>
    </section>

    <section id="proof-repos">
      <div class="section-head">
        <div>
          <div class="section-kicker">Section 02 · Engineering Proofs</div>
          <h2>All 9 Standalone Public Proof Repositories</h2>
        </div>
        <div class="mono">CI-Verified Receipts · Mapped to 17 Tracks</div>
      </div>
      <div class="controls">
        <div class="filter-bar" id="trackFilterBar" role="group" aria-label="Filter proof repos by track">
          <button type="button" class="filter-btn active" data-track="ALL">All 9 Repos</button>
          <button type="button" class="filter-btn" data-track="JF01">JF01</button>
          <button type="button" class="filter-btn" data-track="JF02">JF02</button>
          <button type="button" class="filter-btn" data-track="JF03">JF03</button>
          <button type="button" class="filter-btn" data-track="JF04">JF04</button>
          <button type="button" class="filter-btn" data-track="JF05">JF05</button>
          <button type="button" class="filter-btn" data-track="JF06">JF06</button>
          <button type="button" class="filter-btn" data-track="JF07">JF07</button>
          <button type="button" class="filter-btn" data-track="JF08">JF08</button>
          <button type="button" class="filter-btn" data-track="JF09">JF09</button>
          <button type="button" class="filter-btn" data-track="JF10">JF10</button>
          <button type="button" class="filter-btn" data-track="JF11">JF11</button>
          <button type="button" class="filter-btn" data-track="NE01">NE01</button>
          <button type="button" class="filter-btn" data-track="NE02">NE02</button>
          <button type="button" class="filter-btn" data-track="NE03">NE03</button>
          <button type="button" class="filter-btn" data-track="NE05">NE05</button>
        </div>
        <input id="repoSearch" class="search-input" type="search" placeholder="Filter proof repos or receipts..." aria-label="Filter proof repositories">
      </div>
      <div id="repoGrid" class="repo-grid"></div>
    </section>

    <section id="census">
      <div class="section-head">
        <div>
          <div class="section-kicker">Section 03 · Empirical Demand</div>
          <h2>Updated 23,893 Live Postings Census Breakdown</h2>
        </div>
        <div class="mono">21,328 + 1,203 + 1,362 = 23,893 Live Postings</div>
      </div>
      <div class="panel">
        <div class="bars">
{chr(10).join(census_bars_html)}
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Census Hub</th>
                <th class="num">Live Postings</th>
                <th class="num">Share</th>
                <th class="num">Full JDs</th>
                <th class="num">Disclosed Salaries</th>
                <th>Coverage Notes</th>
              </tr>
            </thead>
            <tbody>
{chr(10).join(census_rows_html)}
              <tr>
                <td><strong>Combined Ecosystem Total</strong></td>
                <td class="num"><strong>23,893</strong></td>
                <td class="num"><strong>100.00%</strong></td>
                <td class="num"><strong>2,398 enriched JDs</strong></td>
                <td class="num"><strong>682 salaries</strong></td>
                <td>Deterministic sum across Startup ATS (21,328), Fortune 1000 (1,203), and All-Market (1,362).</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <section id="local-audit">
      <div class="section-head">
        <div>
          <div class="section-kicker">Section 04 · Deterministic Receipt</div>
          <h2>Local Docs &amp; Canonical Database Audit Ledger</h2>
        </div>
        <div class="mono">{'ALL LOCAL INVARIANTS PASS' if all_pass else 'INVARIANT FAILURE'}</div>
      </div>
      <div class="panel">
        <div class="receipt-banner">
          <div>
            <strong>Canonical Database Lock:</strong> <code>data/canonical/expansion.sqlite</code><br>
            <span class="mono">SHA-256: {html.escape(sqlite_info['actual_sha256'])}</span>
          </div>
          <div>
            <span class="badge {'badge-ok' if sqlite_info['verified'] else 'badge-fail'}">{'SHA-256 MATCH' if sqlite_info['verified'] else 'SHA-256 MISMATCH'}</span>
          </div>
        </div>
        <div class="receipt-banner">
          <div>
            <strong>Live Browser QA Receipt:</strong> <a href="browser_qa_receipt.json"><code>docs/browser_qa_receipt.json</code></a><br>
            <span class="mono">{bqa_passed}/{bqa_viewports} Playwright Chromium renders PASS ({bqa_pages} pages · Desktop 1280x800 &amp; Mobile 390x844 · {bqa_overflows} overflows · {bqa_console_errors} console / {bqa_page_errors} page errors · {bqa_ext} external requests)</span>
          </div>
          <div>
            <span class="badge {bqa_badge_class}">{bqa_badge_text}</span>
          </div>
        </div>
        <p style="margin: 0 0 12px; font-size: 14px; color: var(--ink-muted);">
          Generated locally by <code>python3 scripts/build_ecosystem_status.py</code>. Audited <strong>{total_pages}</strong> HTML files
          under <code>docs/**/*.html</code>: <strong>{zero_cdn_pass}/{total_pages}</strong> zero external CDNs,
          <strong>{zero_cliches_pass}/{total_pages}</strong> zero banned phrasing, and <strong>{lf_only_pass}/{total_pages}</strong>
          strict LF line endings. Machine-readable receipts saved at <a href="ecosystem_receipt.json"><code>docs/ecosystem_receipt.json</code></a>
          and <a href="browser_qa_receipt.json"><code>docs/browser_qa_receipt.json</code></a>.
        </p>
        <details open>
          <summary>Inspect All {total_pages} Audited docs/**/*.html Receipts</summary>
          <div class="table-wrap" style="margin-top: 10px;">
            <table>
              <thead>
                <tr>
                  <th>Relative Path</th>
                  <th class="num">Bytes (LF)</th>
                  <th>SHA-256 Prefix</th>
                  <th class="center">LF Only</th>
                  <th class="center">Zero CDN</th>
                  <th class="center">Zero Banned</th>
                </tr>
              </thead>
              <tbody>
{chr(10).join(audit_rows_html)}
              </tbody>
            </table>
          </div>
        </details>
      </div>
    </section>

    <footer id="not-shown" class="boundary-box" aria-label="What This Does Not Show">
      <div class="eyebrow">Explicit Verification Boundary</div>
      <h2>What This Does Not Show</h2>
      <ul>
        <li><strong>No live HTTP uptime or CDN polling:</strong> This receipt is computed deterministically from local files in <code>ai-engineering-portfolio</code>; it does not make network calls at build or view time to verify live GitHub Pages HTTP 200 responses, DNS, or TLS certificates.</li>
        <li><strong>No remote CI re-execution of external repos:</strong> The 9 standalone proof repository summaries reflect recorded CI-verified receipts from each repository and are not re-executed dynamically when this static HTML page loads.</li>
        <li><strong>Point-in-time hiring census:</strong> The 23,893 live postings breakdown (21,328 Startup ATS + 1,203 Fortune 1000 + 1,362 All-Market) represents empirical snapshots from each hub's latest ingestion sweep, not guaranteed real-time seat availability today.</li>
        <li><strong>No third-party compliance or safety certification:</strong> Local integrity checks validate static web hygiene and database immutability only; they do not constitute SOC 2, HIPAA, FDA, or ISO safety sign-off.</li>
      </ul>
      <div class="footer-meta">
        <span>Schema: <code>{SCHEMA_VERSION}</code></span>
        <span>Theme: Signal Desk Ink-and-Paper (Zero External CDNs)</span>
        <span>Receipt: <a href="ecosystem_receipt.json">docs/ecosystem_receipt.json</a></span>
        <span>Browser QA: <a href="browser_qa_receipt.json">docs/browser_qa_receipt.json</a></span>
      </div>
    </footer>
  </main>

<script>
(function () {{
  const HUBS = {hubs_json};
  const REPOS = {repos_json};

  let activeHub = "all";
  let activeTrack = "ALL";

  function esc(str) {{
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function renderHubs() {{
    const grid = document.getElementById("hubGrid");
    const q = (document.getElementById("sitemapSearch").value || "").trim().toLowerCase();
    const filteredHubs = HUBS.filter((h) => activeHub === "all" || h.hub_id === activeHub);

    const cards = [];
    for (const hub of filteredHubs) {{
      const pages = hub.pages.filter((p) => {{
        if (!q) return true;
        const hay = (hub.name + " " + hub.repo + " " + p.title + " " + p.kind + " " + p.detail + " " + p.live_url).toLowerCase();
        return hay.includes(q);
      }});
      if (!pages.length) continue;

      const items = pages.map((p) => {{
        const isExternal = /^https?:\\/\\//.test(p.href);
        const targetAttr = isExternal ? ' target="_blank" rel="noopener noreferrer"' : "";
        const arrow = isExternal ? " &#8599;" : " &#8594;";
        return `
          <li class="page-item">
            <div>
              <div class="page-item-title"><a href="${{esc(p.href)}}"${{targetAttr}}>${{esc(p.title)}}${{arrow}}</a></div>
              <div class="page-item-detail">${{esc(p.detail)}}</div>
            </div>
            <span class="kind-chip">${{esc(p.kind)}}</span>
          </li>`;
      }}).join("");

      cards.push(`
        <article class="hub-card">
          <div class="hub-top">
            <div>
              <div class="hub-tag">Hub ${{esc(hub.hub_num)}} · ${{esc(hub.repo)}}</div>
              <h3>${{esc(hub.name)}}</h3>
              <p class="hub-desc">${{esc(hub.summary)}}</p>
            </div>
            <a class="nav-pill" href="${{esc(hub.repo_url)}}" target="_blank" rel="noopener noreferrer">Repo &#8599;</a>
          </div>
          <ul class="page-list">${{items}}</ul>
        </article>`);
    }}

    grid.innerHTML = cards.length
      ? cards.join("")
      : '<div class="empty-state">No sitemap destinations match the current filter.</div>';
  }}

  function renderRepos() {{
    const grid = document.getElementById("repoGrid");
    const q = (document.getElementById("repoSearch").value || "").trim().toLowerCase();

    const filtered = REPOS.filter((r) => {{
      const trackOk = activeTrack === "ALL" || r.tracks.includes(activeTrack);
      if (!trackOk) return false;
      if (!q) return true;
      const hay = (r.slug + " " + r.title + " " + r.domain + " " + r.ci_receipt + " " + r.tracks.join(" ")).toLowerCase();
      return hay.includes(q);
    }});

    grid.innerHTML = filtered.length
      ? filtered.map((r) => `
          <article class="repo-card">
            <div class="repo-head">
              <div>
                <div class="repo-num">PROOF ${{esc(r.num)}} · <code>${{esc(r.slug)}}</code></div>
                <h3><a href="${{esc(r.repo_url)}}" target="_blank" rel="noopener noreferrer">${{esc(r.title)}} &#8599;</a></h3>
              </div>
              ${{r.live_demo_url ? `<a class="nav-pill" href="${{esc(r.live_demo_url)}}" target="_blank" rel="noopener noreferrer">${{esc(r.live_demo_label || "Live Demo")}} &#8599;</a>` : ""}}
            </div>
            <div class="repo-domain">${{esc(r.domain)}}</div>
            <p class="repo-receipt"><strong>CI Receipt:</strong> ${{esc(r.ci_receipt)}}</p>
            <div class="track-row">
              ${{r.tracks.map((t) => `<span class="track-chip">${{esc(t)}}</span>`).join("")}}
            </div>
          </article>`).join("")
      : '<div class="empty-state">No proof repositories match the current track or search query.</div>';
  }}

  document.getElementById("hubFilterBar").addEventListener("click", (ev) => {{
    const btn = ev.target.closest("button[data-hub]");
    if (!btn) return;
    activeHub = btn.getAttribute("data-hub");
    document.querySelectorAll("#hubFilterBar .filter-btn").forEach((b) => {{
      b.classList.toggle("active", b === btn);
    }});
    renderHubs();
  }});

  document.getElementById("trackFilterBar").addEventListener("click", (ev) => {{
    const btn = ev.target.closest("button[data-track]");
    if (!btn) return;
    activeTrack = btn.getAttribute("data-track");
    document.querySelectorAll("#trackFilterBar .filter-btn").forEach((b) => {{
      b.classList.toggle("active", b === btn);
    }});
    renderRepos();
  }});

  document.getElementById("sitemapSearch").addEventListener("input", renderHubs);
  document.getElementById("repoSearch").addEventListener("input", renderRepos);

  renderHubs();
  renderRepos();
}})();
</script>
</body>
</html>
"""


def write_lf_text(path: Path, content: str) -> None:
    """Write UTF-8 text strictly with LF line endings."""
    normalized = content.replace("\r\n", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(normalized)


def main() -> int:
    # Pass 1: audit existing docs/**/*.html and render initial ecosystem-status.html
    initial_receipt, initial_errors = audit_all_docs()
    if initial_errors:
        for err in initial_errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    html_pass1 = render_ecosystem_html(initial_receipt)
    write_lf_text(STATUS_HTML_PATH, html_pass1)

    # Pass 2: audit including newly written docs/ecosystem-status.html, then re-render
    # so the page's own displayed count and ledger include docs/ecosystem-status.html itself.
    mid_receipt, mid_errors = audit_all_docs()
    if mid_errors:
        for err in mid_errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    html_final = render_ecosystem_html(mid_receipt)
    green_errors = check_zero_green(html_final, "docs/ecosystem-status.html")
    if green_errors:
        for err in green_errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    write_lf_text(STATUS_HTML_PATH, html_final)

    # Pass 3: compute final deterministic receipt matching exact bytes on disk
    final_receipt, final_errors = audit_all_docs()
    if final_errors:
        for err in final_errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    # Also ensure docs/ecosystem_receipt.json itself has zero banned cliches
    receipt_json = json.dumps(final_receipt, indent=2, ensure_ascii=False) + "\n"
    lower_json = receipt_json.lower()
    json_cliches = [w for w in BANNED_CLICHES if w in lower_json]
    if json_cliches:
        print(f"[FAIL] Banned cliches in ecosystem_receipt.json: {json_cliches}", file=sys.stderr)
        return 1

    write_lf_text(RECEIPT_JSON_PATH, receipt_json)

    summary = final_receipt["local_audit_summary"]
    print(
        f"[OK] Built {STATUS_HTML_PATH.relative_to(REPO_ROOT)} and "
        f"{RECEIPT_JSON_PATH.relative_to(REPO_ROOT)}: "
        f"{summary['docs_html_total']} docs/**/*.html audited "
        f"(zero_cdn={summary['docs_html_zero_cdn_pass']}, "
        f"zero_cliches={summary['docs_html_zero_cliches_pass']}, "
        f"lf_only={summary['docs_html_lf_only_pass']}), "
        f"expansion.sqlite SHA-256 verified."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
