#!/usr/bin/env python3
"""Build the Signal Desk Unified Print & PDF Download Library (docs/downloads.html).

Reads docs/career-kit/pdfs/pdf_manifest.json and builds a zero-CDN, responsive,
Signal Desk Ink-and-Paper HTML library cataloging all 54 print-ready US-Letter
PDFs across the 3 live hubs:
  - Executive Decks & Reports (5)
  - 17/17 Track Resume Blueprints (JF01-JF12, NE01-NE05)
  - 20/20 Flagship F1000 Target-Company Briefs
  - 12/12 5-Round Technical Interview Prep Packs (JF01-JF12)
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
PDF_MANIFEST_PATH = DOCS_DIR / "career-kit" / "pdfs" / "pdf_manifest.json"
KEYNOTE_PDF_PATH = DOCS_DIR / "keynotes" / "00_state_of_production_ai_2026_keynote.pdf"
OUTPUT_HTML_PATH = DOCS_DIR / "downloads.html"

PORTFOLIO_LIVE_BASE = "https://mehtama1234.github.io/ai-engineering-portfolio/docs"
F1000_LIVE_BASE = "https://mehtama1234.github.io/fortune-1000-ai-jobs"
ALL_MARKET_LIVE_BASE = "https://mehtama1234.github.io/all-market-ai-jobs"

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

CATEGORIES: list[dict[str, str]] = [
    {"id": "all", "label": "All PDFs"},
    {"id": "executive", "label": "Executive Decks & Reports"},
    {"id": "resumes", "label": "Track Resume Blueprints"},
    {"id": "f1000", "label": "F1000 Target Briefs"},
    {"id": "interviews", "label": "5-Round Interview Packs"},
]

TRACK_META: dict[str, dict[str, Any]] = {
    "JF01": {
        "title": "Frontier Research & Pre-Training",
        "group": "Technical",
        "summary": "1-page US-Letter ATS resume blueprint for pre-training systems, scaling laws, distributed training, and data mixture ablations.",
        "tags": ["JF01", "Pre-Training", "PyTorch", "Scaling"],
    },
    "JF02": {
        "title": "Post-Training, RL & Alignment",
        "group": "Technical",
        "summary": "1-page US-Letter ATS resume blueprint for DPO/GRPO alignment, preference data curation, reward modeling, and eval harnesses.",
        "tags": ["JF02", "Post-Training", "DPO", "RLHF"],
    },
    "JF03": {
        "title": "Applied AI, RAG & Data Science",
        "group": "Technical",
        "summary": "1-page US-Letter ATS resume blueprint for citation-verified RAG, hybrid retrieval, deterministic abstention, and production evals.",
        "tags": ["JF03", "RAG", "Citations", "Applied AI"],
    },
    "JF04": {
        "title": "Agents & Autonomous Coding",
        "group": "Technical",
        "summary": "1-page US-Letter ATS resume blueprint for tool-calling state machines, MCP sandboxing, spend caps, and coding agent harnesses.",
        "tags": ["JF04", "Agents", "MCP", "Harness"],
    },
    "JF05": {
        "title": "Inference, Serving & AI Platform",
        "group": "Technical",
        "summary": "1-page US-Letter ATS resume blueprint for roofline sizing, KV-cache budgets, multi-tenant control planes, and p95/p99 latency.",
        "tags": ["JF05", "Inference", "vLLM", "Platform"],
    },
    "JF06": {
        "title": "GPU Kernels, Compilers & Training Infra",
        "group": "Technical",
        "summary": "1-page US-Letter ATS resume blueprint for CUDA/Triton kernel fusion, SRAM-tiled FlashAttention, and H100/B200 HBM optimization.",
        "tags": ["JF06", "CUDA", "Triton", "Kernels"],
    },
    "JF07": {
        "title": "AI Hardware & Custom Silicon",
        "group": "Technical",
        "summary": "1-page US-Letter ATS resume blueprint for synthesizable SystemVerilog systolic arrays, INT8/FP8 quantization, and 7nm energy modeling.",
        "tags": ["JF07", "SystemVerilog", "RTL", "Silicon"],
    },
    "JF08": {
        "title": "Robotics & Physical AI",
        "group": "Technical",
        "summary": "1-page US-Letter ATS resume blueprint for Control Barrier Function safety shields, ROS2 telemetry, and sim-to-real latency budgets.",
        "tags": ["JF08", "Robotics", "CBF", "ROS2"],
    },
    "JF09": {
        "title": "Security, Safety & Model Risk",
        "group": "Technical",
        "summary": "1-page US-Letter ATS resume blueprint for runtime prompt-injection firewalls, red-teaming, SR 11-7 governance, and audit trails.",
        "tags": ["JF09", "Security", "Firewall", "SR 11-7"],
    },
    "JF10": {
        "title": "Clinical, Bio & Regulated AI",
        "group": "Technical",
        "summary": "1-page US-Letter ATS resume blueprint for HIPAA Safe Harbor de-identification, 21 CFR Part 11 hash-chained audits, and clinical RAG.",
        "tags": ["JF10", "HIPAA", "21 CFR Part 11", "Clinical"],
    },
    "JF11": {
        "title": "Forward-Deployed & AI Solutions/GTM",
        "group": "Technical",
        "summary": "1-page US-Letter ATS resume blueprint for 30-day enterprise pilots, zero-leak BYOK deployments, and executive architecture delivery.",
        "tags": ["JF11", "Forward-Deployed", "BYOK", "Enterprise"],
    },
    "JF12": {
        "title": "AI Product, Design & Governance Ops",
        "group": "Technical",
        "summary": "1-page US-Letter ATS resume blueprint for eval-driven PRDs, token unit economics, EU AI Act release gates, and abstention UX.",
        "tags": ["JF12", "AI Product", "Governance", "FinOps"],
    },
    "NE01": {
        "title": "Chief AI Officer & Executive Strategy",
        "group": "Executive / Public Sector",
        "summary": "1-page US-Letter executive resume blueprint for consolidating pilot sprawl into P&L-backed production AI operating models.",
        "tags": ["NE01", "CAIO", "Strategy", "Board"],
    },
    "NE02": {
        "title": "AI Legal, IP & Privacy Governance",
        "group": "Executive / Public Sector",
        "summary": "1-page US-Letter resume blueprint for AI privacy, provenance, HIPAA/GDPR/EU AI Act controls, and technical legal counsel alignment.",
        "tags": ["NE02", "Legal", "Privacy", "Compliance"],
    },
    "NE03": {
        "title": "AI Procurement, FinOps & Capacity Planning",
        "group": "Executive / Public Sector",
        "summary": "1-page US-Letter resume blueprint for GPU roofline economics, hard spend caps, token TCO modeling, and cloud vendor evaluation.",
        "tags": ["NE03", "FinOps", "Procurement", "TCO"],
    },
    "NE04": {
        "title": "AI Workforce Enablement & Training",
        "group": "Executive / Public Sector",
        "summary": "1-page US-Letter resume blueprint for enterprise AI curriculum design, 17-track role playbooks, and hands-on engineering drills.",
        "tags": ["NE04", "Enablement", "Curriculum", "Training"],
    },
    "NE05": {
        "title": "Public Sector, Defense & National Labs AI",
        "group": "Executive / Public Sector",
        "summary": "1-page US-Letter resume blueprint for air-gapped zero-CDN delivery, FedRAMP/CMMC controls, audit trails, and safety envelopes.",
        "tags": ["NE05", "Public Sector", "Defense", "FedRAMP"],
    },
}

F1000_BRIEFS: list[dict[str, Any]] = [
    {
        "slug": "nvidia",
        "company": "Nvidia",
        "rank": 553,
        "sector": "Technology · Semiconductors",
        "roles": 64,
        "tracks": ["JF06", "JF08", "JF05", "JF02"],
        "focus": "GPU kernels, compilers, physical AI/robotics, and high-throughput inference serving.",
    },
    {
        "slug": "booz-allen",
        "company": "Booz Allen Hamilton",
        "rank": 475,
        "sector": "Technology · IT Services",
        "roles": 66,
        "tracks": ["JF11", "JF09", "JF04", "NE05"],
        "focus": "Forward-deployed enterprise AI, FedRAMP/public-sector delivery, and agentic workflows.",
    },
    {
        "slug": "state-street",
        "company": "State Street Corp.",
        "rank": 278,
        "sector": "Financials · Commercial Banks",
        "roles": 23,
        "tracks": ["JF09", "JF05", "JF04", "JF03"],
        "focus": "SR 11-7 model risk governance, institutional financial AI serving, and grounded RAG.",
    },
    {
        "slug": "adobe",
        "company": "Adobe Systems",
        "rank": 605,
        "sector": "Technology · Computer Software",
        "roles": 23,
        "tracks": ["JF02", "JF09", "JF01", "JF12"],
        "focus": "Frontier generative AI post-training, safety guardrails, and content governance.",
    },
    {
        "slug": "capital-one",
        "company": "Capital One Financial",
        "rank": 126,
        "sector": "Financials · Commercial Banks",
        "roles": 17,
        "tracks": ["JF05", "JF04", "JF03"],
        "focus": "Multi-tenant GenAI platform engineering, agentic banking systems, and applied ML.",
    },
    {
        "slug": "varian-medical",
        "company": "Varian Medical Systems",
        "rank": 745,
        "sector": "Health Care · Medical Products",
        "roles": 14,
        "tracks": ["JF10", "JF08", "JF02", "JF03"],
        "focus": "Clinical/regulated AI compliance, medical robotics safety, and domain post-training.",
    },
    {
        "slug": "hp",
        "company": "HP",
        "rank": 19,
        "sector": "Technology · Computers & Edge Systems",
        "roles": 30,
        "tracks": ["JF05", "JF11", "JF04", "JF03"],
        "focus": "Edge agentic runtimes, KV-cache memory budgets, and enterprise AI systems.",
    },
    {
        "slug": "mastercard",
        "company": "MasterCard",
        "rank": 308,
        "sector": "Business Services · Financial Data",
        "roles": 20,
        "tracks": ["JF05", "JF09", "JF03"],
        "focus": "Real-time AI platform infrastructure, fraud governance, and financial FinOps.",
    },
    {
        "slug": "micron",
        "company": "Micron Technology",
        "rank": 190,
        "sector": "Technology · Semiconductors",
        "roles": 20,
        "tracks": ["JF07", "JF06", "JF09", "JF04"],
        "focus": "HBM/memory silicon architecture, AI security, and agentic semiconductor fab ops.",
    },
    {
        "slug": "mckesson",
        "company": "McKesson",
        "rank": 11,
        "sector": "Wholesalers · Health Care",
        "roles": 18,
        "tracks": ["JF10", "JF05", "JF04", "JF03"],
        "focus": "Health Care AI Lab, HIPAA-safe agentic operations, and clinical ML engineering.",
    },
    {
        "slug": "intel",
        "company": "Intel",
        "rank": 52,
        "sector": "Technology · Semiconductors",
        "roles": 13,
        "tracks": ["JF06", "JF07", "JF08", "JF05"],
        "focus": "AI compilers, accelerator silicon architecture, and physical AI/robotics stacks.",
    },
    {
        "slug": "merck",
        "company": "Merck",
        "rank": 71,
        "sector": "Health Care · Pharmaceuticals",
        "roles": 12,
        "tracks": ["JF10", "JF11", "JF04", "JF03"],
        "focus": "Forward-deployed pharma AI products, 21 CFR Part 11 audits, and biomedical RAG.",
    },
    {
        "slug": "general-mills",
        "company": "General Mills",
        "rank": 171,
        "sector": "Food, Beverages & Tobacco · Consumer Products",
        "roles": 16,
        "tracks": ["JF03", "JF04", "JF05", "JF01"],
        "focus": "Agentic commerce, supply-chain ML forecasting, and production model inference.",
    },
    {
        "slug": "hartford",
        "company": "Hartford Financial Services Group",
        "rank": 160,
        "sector": "Financials · Property & Casualty Insurance",
        "roles": 13,
        "tracks": ["JF09", "JF03", "JF04", "JF05"],
        "focus": "Insurance model risk governance, underwriting AI, and agentic workflow controls.",
    },
    {
        "slug": "chubb",
        "company": "Chubb",
        "rank": 215,
        "sector": "Financials · Property & Casualty Insurance",
        "roles": 13,
        "tracks": ["JF03", "JF04", "JF12"],
        "focus": "Claims & underwriting RAG with strict abstention, agentic systems, and AI product.",
    },
    {
        "slug": "visa",
        "company": "Visa",
        "rank": 238,
        "sector": "Business Services · Financial Data Services",
        "roles": 13,
        "tracks": ["JF11", "JF03", "JF01"],
        "focus": "Forward-deployed payments AI, real-time fraud ML, and applied AI research.",
    },
    {
        "slug": "coca-cola",
        "company": "Coca-Cola",
        "rank": 63,
        "sector": "Food, Beverages & Tobacco · Beverages",
        "roles": 12,
        "tracks": ["JF03", "JF05"],
        "focus": "Global supply-chain data science, AI solutions engineering, and FinOps controls.",
    },
    {
        "slug": "pall",
        "company": "Pall",
        "rank": 796,
        "sector": "Industrials · Industrial Machinery",
        "roles": 12,
        "tracks": ["JF05", "JF10", "JF09", "JF11"],
        "focus": "Life-sciences AI platform, computational bio/protein design, and AI security.",
    },
    {
        "slug": "equinix",
        "company": "Equinix",
        "rank": 884,
        "sector": "Telecommunications · Data Center Infra",
        "roles": 12,
        "tracks": ["JF05", "JF09", "JF02", "JF03"],
        "focus": "Data-center AI infrastructure, inference rooflines, trust/evals, and AI security.",
    },
    {
        "slug": "honeywell",
        "company": "Honeywell International",
        "rank": 74,
        "sector": "Industrials · Electronics & Electrical Equip.",
        "roles": 11,
        "tracks": ["JF05", "JF04", "JF03"],
        "focus": "Industrial agentic AI platforms, embedded edge ML, and safety-critical operations.",
    },
]

INTERVIEW_PACKS: list[tuple[str, str, str, list[str]]] = [
    (
        "JF01",
        "Frontier Research & Pre-Training",
        "5-round printable prep pack: scaling-law math, distributed pre-training systems, data mixture ablations, FlashAttention memory bounds, and research debugging.",
        ["JF01", "5 Rounds", "Pre-Training", "Scaling Laws"],
    ),
    (
        "JF02",
        "Post-Training, RL & Alignment",
        "5-round printable prep pack: DPO vs. PPO/GRPO loss derivation, reward hacking mitigation, preference data cleaning, and regression eval harness design.",
        ["JF02", "5 Rounds", "DPO", "Alignment"],
    ),
    (
        "JF03",
        "Applied AI, RAG & Data Science",
        "5-round printable prep pack: hybrid retrieval architecture, citation span verification, abstention thresholds, latency/cost trade-offs, and offline-to-online evals.",
        ["JF03", "5 Rounds", "RAG", "Citations"],
    ),
    (
        "JF04",
        "Agents & Autonomous Coding",
        "5-round printable prep pack: tool-calling state machines, MCP sandboxing, loop termination & spend caps, regression gates, and human-in-the-loop sign-off.",
        ["JF04", "5 Rounds", "Agents", "MCP"],
    ),
    (
        "JF05",
        "Inference, Serving & AI Platform",
        "5-round printable prep pack: prefill vs. decode rooflines, KV-cache memory sizing, continuous batching, multi-region failover, and p95/p99 latency budgets.",
        ["JF05", "5 Rounds", "Inference", "vLLM"],
    ),
    (
        "JF06",
        "GPU Kernels, Compilers & Training Infra",
        "5-round printable prep pack: CUDA/Triton memory coalescing, fused RMSNorm & SRAM-tiled FlashAttention, H100/B200 ridge points, and NCCL collectives.",
        ["JF06", "5 Rounds", "CUDA", "Triton"],
    ),
    (
        "JF07",
        "AI Hardware & Custom Silicon",
        "5-round printable prep pack: weight-stationary systolic array dataflow, INT8/FP8 quantization error, HBM vs. SRAM energy hierarchy, and cycle-accurate RTL verification.",
        ["JF07", "5 Rounds", "SystemVerilog", "Silicon"],
    ),
    (
        "JF08",
        "Robotics & Physical AI",
        "5-round printable prep pack: Control Barrier Function safety shields, compounding multi-step error math, sim-to-real latency budgets, and ROS2 telemetry.",
        ["JF08", "5 Rounds", "Robotics", "CBF"],
    ),
    (
        "JF09",
        "Security, Safety & Model Risk",
        "5-round printable prep pack: indirect prompt-injection threat models, runtime firewall bypass analysis, SR 11-7 model risk governance, and audit logging.",
        ["JF09", "5 Rounds", "Security", "SR 11-7"],
    ),
    (
        "JF10",
        "Clinical, Bio & Regulated AI",
        "5-round printable prep pack: HIPAA Safe Harbor de-identification, 21 CFR Part 11 hash-chained audit trails, clinical RAG abstention, and FDA SaMD validation.",
        ["JF10", "5 Rounds", "HIPAA", "Clinical"],
    ),
    (
        "JF11",
        "Forward-Deployed & AI Solutions/GTM",
        "5-round printable prep pack: 30-day enterprise pilot scoping, zero-leak BYOK deployment, InfoSec/Legal/Finance objection handling, and ERP/CRM integration.",
        ["JF11", "5 Rounds", "Forward-Deployed", "BYOK"],
    ),
    (
        "JF12",
        "AI Product, Design & Governance Ops",
        "5-round printable prep pack: eval-driven PRDs, unit-economics pricing under token variance, EU AI Act / NIST AI RMF release gates, and abstention UX.",
        ["JF12", "5 Rounds", "AI Product", "Governance"],
    ),
]


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def _format_kb(num_bytes: int | None) -> str:
    if not num_bytes or num_bytes <= 0:
        return "US-Letter PDF"
    return f"{num_bytes / 1024.0:.1f} KB"


def load_pdf_manifest(manifest_path: Path = PDF_MANIFEST_PATH) -> dict[str, Any]:
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing PDF manifest: {manifest_path}")
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def build_catalog(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    manifest_by_filename: dict[str, dict[str, Any]] = {
        entry["filename"]: entry for entry in manifest.get("pdfs", [])
    }

    items: list[dict[str, Any]] = []

    # 1. Executive Decks & Reports (5)
    keynote_bytes = KEYNOTE_PDF_PATH.stat().st_size if KEYNOTE_PDF_PATH.is_file() else None
    keynote_sha = _sha256_file(KEYNOTE_PDF_PATH) if KEYNOTE_PDF_PATH.is_file() else ""
    exec_sheet_meta = manifest_by_filename.get("EXECUTIVE_PORTFOLIO_SHEET_2027.pdf", {})

    executive_items: list[dict[str, Any]] = [
        {
            "id": "exec-flagship-keynote",
            "category": "executive",
            "badge": "EXEC 01 · DECK",
            "hub": "Portfolio Hub",
            "title": "State of Production AI 2026 Flagship Keynote (16 Slides)",
            "filename": "00_state_of_production_ai_2026_keynote.pdf",
            "href": "keynotes/00_state_of_production_ai_2026_keynote.pdf",
            "canonical_url": f"{PORTFOLIO_LIVE_BASE}/keynotes/00_state_of_production_ai_2026_keynote.pdf",
            "external": False,
            "size_label": _format_kb(keynote_bytes),
            "sha256_short": keynote_sha[:12] if keynote_sha else "",
            "summary": "16-slide print-ready flagship keynote synthesizing 23,893 live AI postings, payroll hierarchy, FinOps caps, and 4-stakeholder governance.",
            "tags": ["Keynote", "16 Slides", "Portfolio Hub", "Local PDF"],
            "source_href": "keynotes/00_state_of_production_ai_2026_keynote.html",
            "source_label": "HTML Deck",
        },
        {
            "id": "exec-portfolio-sheet",
            "category": "executive",
            "badge": "EXEC 02 · 1-PAGER",
            "hub": "Portfolio Hub",
            "title": "1-Page Executive Portfolio Sheet (2027)",
            "filename": "EXECUTIVE_PORTFOLIO_SHEET_2027.pdf",
            "href": "EXECUTIVE_PORTFOLIO_SHEET_2027.pdf",
            "canonical_url": f"{PORTFOLIO_LIVE_BASE}/EXECUTIVE_PORTFOLIO_SHEET_2027.pdf",
            "external": False,
            "size_label": _format_kb(exec_sheet_meta.get("bytes")),
            "sha256_short": str(exec_sheet_meta.get("sha256", ""))[:12],
            "summary": "Single-page US-Letter executive summary of the 23,893-posting census, 17 career tracks, and 9 standalone engineering proof repositories.",
            "tags": ["Executive", "1-Pager", "Portfolio Hub", "Local PDF"],
            "source_href": "executive-sheet.html",
            "source_label": "HTML Sheet",
        },
        {
            "id": "exec-f1000-briefing",
            "category": "executive",
            "badge": "EXEC 03 · F1000",
            "hub": "Fortune 1000 Hub",
            "title": "Fortune 1000 AI Hiring Executive Briefing (2027)",
            "filename": "F1000_EXECUTIVE_BRIEFING_2027.pdf",
            "href": f"{F1000_LIVE_BASE}/F1000_EXECUTIVE_BRIEFING_2027.pdf",
            "canonical_url": f"{F1000_LIVE_BASE}/F1000_EXECUTIVE_BRIEFING_2027.pdf",
            "external": True,
            "size_label": "US-Letter PDF",
            "sha256_short": "",
            "summary": "Board-ready Fortune 1000 AI hiring report covering all 1,000 audited enterprises, 1,203 live postings, 21 sectors, and 307 salary bands.",
            "tags": ["Fortune 1000", "21 Sectors", "Executive", "Remote PDF"],
            "source_href": f"{F1000_LIVE_BASE}/",
            "source_label": "F1000 Hub",
        },
        {
            "id": "exec-all-market-digest",
            "category": "executive",
            "badge": "EXEC 04 · PULSE",
            "hub": "All-Market Hub",
            "title": "All-Market AI Jobs Pulse Digest (2027)",
            "filename": "ALL_MARKET_PULSE_DIGEST_2027.pdf",
            "href": f"{ALL_MARKET_LIVE_BASE}/ALL_MARKET_PULSE_DIGEST_2027.pdf",
            "canonical_url": f"{ALL_MARKET_LIVE_BASE}/ALL_MARKET_PULSE_DIGEST_2027.pdf",
            "external": True,
            "size_label": "US-Letter PDF",
            "sha256_short": "",
            "summary": "Printable market digest across 1,362 live open-market AI postings (99.49% full JD coverage) and 375 disclosed compensation ranges.",
            "tags": ["All-Market", "Pulse Digest", "Salaries", "Remote PDF"],
            "source_href": f"{ALL_MARKET_LIVE_BASE}/",
            "source_label": "All-Market Hub",
        },
        {
            "id": "exec-cross-census",
            "category": "executive",
            "badge": "EXEC 05 · CENSUS",
            "hub": "All-Market Hub",
            "title": "Cross-Census AI Labor Market Report (2027)",
            "filename": "CROSS_CENSUS_REPORT_2027.pdf",
            "href": f"{ALL_MARKET_LIVE_BASE}/CROSS_CENSUS_REPORT_2027.pdf",
            "canonical_url": f"{ALL_MARKET_LIVE_BASE}/CROSS_CENSUS_REPORT_2027.pdf",
            "external": True,
            "size_label": "US-Letter PDF",
            "sha256_short": "",
            "summary": "Comparative cross-census synthesis contrasting 21,328 Startup ATS roles, 1,203 Fortune 1000 roles, and 1,362 All-Market roles.",
            "tags": ["Cross-Census", "23,893 Roles", "Benchmarks", "Remote PDF"],
            "source_href": f"{ALL_MARKET_LIVE_BASE}/cross-census.html",
            "source_label": "Cross-Census HTML",
        },
    ]
    items.extend(executive_items)

    # 2. 17/17 Track Resume Blueprints (read directly from pdf_manifest.json)
    resume_entries = [
        entry
        for entry in manifest.get("pdfs", [])
        if str(entry.get("path", "")).startswith("docs/career-kit/pdfs/")
    ]
    for entry in resume_entries:
        filename = str(entry["filename"])
        track_id = filename.split("_", 1)[0].upper()
        meta = TRACK_META.get(
            track_id,
            {
                "title": filename.replace("_Resume.pdf", "").replace("_", " "),
                "group": "Career Track",
                "summary": f"1-page US-Letter ATS resume blueprint for track {track_id}.",
                "tags": [track_id, "Resume"],
            },
        )
        rel_href = f"career-kit/pdfs/{filename}"
        items.append(
            {
                "id": f"resume-{track_id.lower()}",
                "category": "resumes",
                "badge": f"{track_id} · RESUME",
                "hub": "Portfolio Hub",
                "title": f"{track_id} — {meta['title']} Resume Blueprint",
                "filename": filename,
                "href": rel_href,
                "canonical_url": f"{PORTFOLIO_LIVE_BASE}/{rel_href}",
                "external": False,
                "size_label": _format_kb(entry.get("bytes")),
                "sha256_short": str(entry.get("sha256", ""))[:12],
                "summary": meta["summary"],
                "tags": [meta["group"], *meta["tags"]],
                "source_href": f"career-kit/resume-builder.html?track={track_id}",
                "source_label": "Customize in Builder",
            }
        )

    # 3. 20/20 Flagship F1000 Target-Company Briefs
    for idx, acct in enumerate(F1000_BRIEFS, start=1):
        slug = acct["slug"]
        filename = f"{slug}_brief_2027.pdf"
        url = f"{F1000_LIVE_BASE}/briefs/{filename}"
        items.append(
            {
                "id": f"f1000-{slug}",
                "category": "f1000",
                "badge": f"F1000 #{acct['rank']} · BRIEF {idx:02d}",
                "hub": "Fortune 1000 Hub",
                "title": f"{acct['company']} — Target-Company AI Brief (2027)",
                "filename": filename,
                "href": url,
                "canonical_url": url,
                "external": True,
                "size_label": "US-Letter PDF",
                "sha256_short": "",
                "summary": f"{acct['sector']} ({acct['roles']} live AI roles). Focus: {acct['focus']}",
                "tags": [f"{acct['roles']} Roles", *acct["tracks"][:3]],
                "source_href": f"{F1000_LIVE_BASE}/target-briefs.html",
                "source_label": "F1000 Briefs Hub",
            }
        )

    # 4. 12/12 5-Round Technical Interview Prep Packs (JF01-JF12)
    for tid, title, summary, tags in INTERVIEW_PACKS:
        filename = f"{tid}_interview_pack_2027.pdf"
        url = f"{ALL_MARKET_LIVE_BASE}/interview-pdfs/{filename}"
        items.append(
            {
                "id": f"interview-{tid.lower()}",
                "category": "interviews",
                "badge": f"{tid} · 5 ROUNDS",
                "hub": "All-Market Hub",
                "title": f"{tid} — {title} 5-Round Interview Pack",
                "filename": filename,
                "href": url,
                "canonical_url": url,
                "external": True,
                "size_label": "US-Letter PDF",
                "sha256_short": "",
                "summary": summary,
                "tags": tags,
                "source_href": f"{ALL_MARKET_LIVE_BASE}/interviews.html",
                "source_label": "Interview Simulator",
            }
        )

    return items


def render_downloads_html(items: list[dict[str, Any]]) -> str:
    counts = {
        "all": len(items),
        "executive": sum(1 for i in items if i["category"] == "executive"),
        "resumes": sum(1 for i in items if i["category"] == "resumes"),
        "f1000": sum(1 for i in items if i["category"] == "f1000"),
        "interviews": sum(1 for i in items if i["category"] == "interviews"),
    }

    if counts["all"] != 54 or counts["executive"] != 5 or counts["resumes"] != 17 or counts["f1000"] != 20 or counts["interviews"] != 12:
        raise ValueError(f"Expected 54 PDFs (5/17/20/12), got {counts}")

    catalog_json = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")

    cat_buttons = "\n          ".join(
        f'<button type="button" class="cat-btn{" active" if c["id"] == "all" else ""}" '
        f'data-cat="{c["id"]}" aria-pressed="{"true" if c["id"] == "all" else "false"}">'
        f'<span>{c["label"]}</span> <span class="cat-count" data-count-for="{c["id"]}">{counts[c["id"]]}</span></button>'
        for c in CATEGORIES
    )

    quick_chips = "\n          ".join(
        f'<button type="button" class="chip-btn" data-query="{q}">{q}</button>'
        for q in ("Keynote", "JF06", "NE01", "Nvidia", "HIPAA", "FinOps", "Robotics", "F1000")
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Unified Print &amp; PDF Download Library (54 PDFs) · Signal Desk</title>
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
    overflow-x: clip;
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
    background: var(--paper-card);
    border-bottom: 2px solid var(--ink);
    padding: 18px 20px 16px;
  }}

  .masthead-inner {{
    max-width: 1320px;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}

  .masthead-top {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 14px;
  }}

  .eyebrow {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    letter-spacing: 0.11em;
    text-transform: uppercase;
    color: var(--rust);
    margin-bottom: 5px;
  }}

  h1 {{
    margin: 0;
    font: 700 clamp(24px, 3vw, 34px)/1.14 Georgia, "Times New Roman", serif;
    letter-spacing: -0.015em;
    color: var(--ink);
  }}

  .subtitle {{
    margin: 6px 0 0;
    max-width: 78ch;
    color: var(--ink-muted);
    font-size: 15px;
  }}

  .nav-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding-top: 10px;
    border-top: 1px solid var(--rule);
  }}

  .nav-pill {{
    display: inline-flex;
    align-items: center;
    padding: 5px 10px;
    background: var(--paper);
    border: 1px solid var(--rule);
    color: var(--ink);
    font: 600 12px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    max-width: 100%;
    overflow-wrap: anywhere;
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
    gap: 22px;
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
    min-width: 0;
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
    margin: 5px 0 3px;
  }}

  .kpi-note {{
    font-size: 12.5px;
    color: var(--ink-muted);
  }}

  .control-panel {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-left: 4px solid var(--rust);
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    gap: 14px;
    min-width: 0;
  }}

  .search-box-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
  }}

  .search-input-wrap {{
    position: relative;
    flex: 1 1 260px;
    min-width: 0;
  }}

  .search-input {{
    width: 100%;
    padding: 12px 78px 12px 14px;
    background: var(--paper);
    border: 2px solid var(--ink);
    color: var(--ink);
    font: 600 14.5px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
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
    padding-top: 8px;
    border-top: 1px solid var(--rule);
  }}

  .cat-btn {{
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 7px 11px;
    background: var(--paper);
    border: 1px solid var(--rule);
    color: var(--ink);
    font: 700 12px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    cursor: pointer;
    max-width: 100%;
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

  .pdf-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px;
  }}

  .pdf-card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    padding: 15px 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-width: 0;
  }}
  .pdf-card:hover {{
    border-color: var(--rust);
  }}

  .card-top {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    min-width: 0;
  }}

  .badge-group {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    min-width: 0;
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
  .cat-badge.cat-executive {{ background: var(--rust-tint); border-color: var(--rust); color: var(--rust-dark); }}
  .cat-badge.cat-resumes {{ background: var(--ochre-tint); border-color: var(--ochre); color: var(--ochre); }}
  .cat-badge.cat-f1000 {{ background: var(--slate-tint); border-color: var(--slate); color: var(--slate); }}
  .cat-badge.cat-interviews {{ background: var(--paper-subtle); border-color: var(--ink); color: var(--ink); }}

  .item-badge {{
    font: 700 11px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--rust);
  }}

  .meta-pill {{
    font: 600 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
  }}

  .pdf-card h3 {{
    margin: 0;
    font: 700 17.5px/1.25 Georgia, "Times New Roman", serif;
    overflow-wrap: anywhere;
  }}

  .pdf-card h3 a {{
    color: var(--ink);
  }}
  .pdf-card h3 a:hover {{
    color: var(--rust);
  }}

  .card-file {{
    font: 600 11.5px/1.35 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
    overflow-wrap: anywhere;
    word-break: break-word;
  }}

  .card-summary {{
    margin: 0;
    font-size: 14.5px;
    color: var(--ink);
    flex: 1;
    overflow-wrap: anywhere;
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

  .action-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding-top: 9px;
    border-top: 1px dashed var(--rule);
    align-items: center;
  }}

  .action-btn {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 6px 11px;
    background: var(--paper);
    border: 1px solid var(--rule);
    color: var(--rust-dark);
    font: 700 11.5px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    cursor: pointer;
    max-width: 100%;
    overflow-wrap: anywhere;
  }}
  .action-btn:hover {{
    border-color: var(--rust);
    background: var(--rust-tint);
    text-decoration: none;
  }}
  .action-btn.primary-dl {{
    background: var(--rust);
    border-color: var(--rust);
    color: var(--paper-card);
  }}
  .action-btn.primary-dl:hover {{
    background: var(--rust-dark);
    color: var(--paper-card);
  }}
  .action-btn.copied {{
    background: var(--ink);
    border-color: var(--ink);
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
    min-width: 0;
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
    .pdf-grid {{ grid-template-columns: minmax(0, 1fr); }}
  }}

  @media (max-width: 560px) {{
    .masthead {{ padding: 14px 12px 12px; }}
    .wrap {{ padding: 16px 12px 42px; }}
    .control-panel {{ padding: 14px 12px; }}
    .kpi-grid {{ grid-template-columns: minmax(0, 1fr); }}
    .pdf-card {{ padding: 13px 12px; }}
  }}
</style>
</head>
<body>
  <header class="masthead">
    <div class="masthead-inner">
      <div class="masthead-top">
        <div>
          <div class="eyebrow">Signal Desk · Print &amp; PDF Distribution Vault</div>
          <h1>Unified Print &amp; PDF Download Library</h1>
          <p class="subtitle">
            All 54 print-ready US-Letter PDFs across the 3 live hubs: 5 executive decks &amp; market reports,
            17/17 track-tailored ATS resume blueprints (JF01–JF12, NE01–NE05), 20/20 flagship Fortune 1000
            target-company briefs, and 12/12 5-round technical interview prep packs.
          </p>
        </div>
      </div>
      <nav class="nav-bar" aria-label="Signal Desk Navigation">
        <a class="nav-pill primary" href="index.html">Portfolio Hub</a>
        <a class="nav-pill" href="executive-sheet.html">1-Page Executive Sheet</a>
        <a class="nav-pill" href="proofs.html">9-Repo Proofs</a>
        <a class="nav-pill" href="search.html">Ecosystem Search</a>
        <a class="nav-pill" href="career-kit/apply.html">Apply Packs</a>
        <a class="nav-pill" href="career-kit/resume-builder.html">Resume Builder</a>
        <a class="nav-pill" href="ecosystem-status.html">Ecosystem Status</a>
      </nav>
    </div>
  </header>

  <main class="wrap">
    <section class="kpi-grid" aria-label="PDF Vault Totals">
      <div class="kpi-card">
        <div class="kpi-label">Total Print PDFs</div>
        <div class="kpi-value">{counts["all"]}</div>
        <div class="kpi-note">US-Letter print-ready across 3 hubs</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Executive Decks &amp; Reports</div>
        <div class="kpi-value">{counts["executive"]}</div>
        <div class="kpi-note">Keynote, 1-Pager, F1000, Pulse, Census</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Track Resume Blueprints</div>
        <div class="kpi-value">{counts["resumes"]}/17</div>
        <div class="kpi-note">JF01–JF12 &amp; NE01–NE05 (SHA-256)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">F1000 Target Briefs</div>
        <div class="kpi-value">{counts["f1000"]}/20</div>
        <div class="kpi-note">Flagship enterprise outreach PDFs</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Interview Prep Packs</div>
        <div class="kpi-value">{counts["interviews"]}/12</div>
        <div class="kpi-note">5-round technical rubrics (JF01–JF12)</div>
      </div>
    </section>

    <section class="control-panel" aria-label="Filter and Search PDFs">
      <div class="search-box-row">
        <div class="search-input-wrap">
          <input
            id="pdfSearch"
            class="search-input"
            type="search"
            placeholder="Search 54 PDFs by track (JF06, NE01), company (Nvidia, Visa), topic (HIPAA, FinOps)..."
            aria-label="Search 54 print-ready PDFs"
            autocomplete="off"
          >
          <button id="clearSearch" class="search-clear-btn" type="button">Clear</button>
        </div>
        <div class="shortcut-hint">Press <kbd>/</kbd> to focus · <kbd>Esc</kbd> to clear</div>
      </div>

      <div class="chips-row" aria-label="Quick filter tags">
        <span class="chips-label">Quick Filters:</span>
        {quick_chips}
      </div>

      <div class="cat-bar" role="group" aria-label="PDF Categories">
        {cat_buttons}
      </div>
    </section>

    <section aria-label="PDF Catalog Results">
      <div class="results-meta">
        <div id="resultsStatus" class="results-status">Showing 54 of 54 print-ready PDFs</div>
        <div class="results-note">Direct Download PDF + Copy Direct Canonical URL on every item</div>
      </div>
      <div id="pdfGrid" class="pdf-grid" aria-live="polite"></div>
    </section>

    <footer class="boundary-footer">
      <h2>What This Does Not Show</h2>
      <ul>
        <li>
          <strong>No external CDN dependencies or third-party PDF viewers:</strong> This library renders
          entirely offline with zero external scripts, fonts, or stylesheets. Local Portfolio Hub PDFs
          (19 files) are served directly from <code>docs/</code>; Fortune 1000 (21 files) and All-Market
          (14 files) PDFs link directly to their canonical GitHub Pages static endpoints.
        </li>
        <li>
          <strong>Static print snapshots, not live ATS feeds:</strong> Every PDF is a deterministic
          US-Letter export generated from the verified census snapshot (23,893 live postings across
          Startup ATS, Fortune 1000, and All-Market hubs). Check the interactive hubs for live filters
          and source JSON/CSV feeds.
        </li>
        <li>
          <strong>Templates require personalization before submission:</strong> The 17 track resume
          blueprints are structural ATS-ready proofs; use the interactive
          <a href="career-kit/resume-builder.html">Resume Builder</a> to tailor metrics and contact
          details before sending to an employer.
        </li>
      </ul>
      <div class="foot-meta">
        <span>Manifest Source: <code>docs/career-kit/pdfs/pdf_manifest.json</code> · 54 Print-Ready US-Letter PDFs</span>
        <span>Theme: Signal Desk Ink-and-Paper · Zero External CDNs · LF-Only</span>
      </div>
    </footer>
  </main>

<script>
(function () {{
  "use strict";

  var CATALOG = {catalog_json};
  var activeCategory = "all";
  var searchQuery = "";

  var gridEl = document.getElementById("pdfGrid");
  var statusEl = document.getElementById("resultsStatus");
  var searchInput = document.getElementById("pdfSearch");
  var clearBtn = document.getElementById("clearSearch");
  var catButtons = Array.prototype.slice.call(document.querySelectorAll(".cat-btn"));
  var chipButtons = Array.prototype.slice.call(document.querySelectorAll(".chip-btn"));

  var CAT_LABELS = {{
    executive: "Executive Deck / Report",
    resumes: "Track Resume PDF",
    f1000: "F1000 Target Brief",
    interviews: "5-Round Interview Pack"
  }};

  function escapeHtml(str) {{
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }}

  function matchesItem(item, tokens) {{
    if (tokens.length === 0) return true;
    var haystack = [
      item.title,
      item.badge,
      item.hub,
      item.filename,
      item.summary,
      item.canonical_url,
      (item.tags || []).join(" ")
    ].join(" ").toLowerCase();
    for (var i = 0; i < tokens.length; i++) {{
      if (haystack.indexOf(tokens[i]) === -1) return false;
    }}
    return true;
  }}

  function copyText(text, btn) {{
    var onDone = function () {{
      var orig = btn.getAttribute("data-orig") || "Copy Direct URL";
      btn.textContent = "Copied URL";
      btn.classList.add("copied");
      setTimeout(function () {{
        btn.textContent = orig;
        btn.classList.remove("copied");
      }}, 1600);
    }};
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(text).then(onDone, function () {{
        fallbackCopy(text, onDone);
      }});
    }} else {{
      fallbackCopy(text, onDone);
    }}
  }}

  function fallbackCopy(text, cb) {{
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.top = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    try {{ document.execCommand("copy"); }} catch (e) {{}}
    document.body.removeChild(ta);
    cb();
  }}

  function updateCategoryCounts(tokens) {{
    var counts = {{ all: 0, executive: 0, resumes: 0, f1000: 0, interviews: 0 }};
    for (var i = 0; i < CATALOG.length; i++) {{
      var item = CATALOG[i];
      if (matchesItem(item, tokens)) {{
        counts.all += 1;
        counts[item.category] = (counts[item.category] || 0) + 1;
      }}
    }}
    Object.keys(counts).forEach(function (cid) {{
      var el = document.querySelector('[data-count-for="' + cid + '"]');
      if (el) el.textContent = String(counts[cid]);
    }});
  }}

  function render() {{
    var q = searchQuery.trim().toLowerCase();
    var tokens = q ? q.split(/\\s+/).filter(Boolean) : [];
    updateCategoryCounts(tokens);

    var filtered = CATALOG.filter(function (item) {{
      if (activeCategory !== "all" && item.category !== activeCategory) return false;
      return matchesItem(item, tokens);
    }});

    statusEl.textContent =
      "Showing " + filtered.length + " of " + CATALOG.length + " print-ready PDFs" +
      (activeCategory !== "all" ? " · Filter: " + (CAT_LABELS[activeCategory] || activeCategory) : "") +
      (q ? ' · Query: "' + searchQuery.trim() + '"' : "");

    if (filtered.length === 0) {{
      gridEl.innerHTML =
        '<div class="empty-state">' +
        '<strong>No matching PDFs found.</strong> Clear the search box or switch back to All PDFs.' +
        '</div>';
      return;
    }}

    var htmlParts = filtered.map(function (item) {{
      var tagsHtml = (item.tags || []).map(function (t) {{
        return '<span class="tag-chip">' + escapeHtml(t) + '</span>';
      }}).join("");

      var shaBit = item.sha256_short ? (" · sha256:" + escapeHtml(item.sha256_short)) : "";
      var dlAttrs = item.external
        ? 'target="_blank" rel="noopener"'
        : `download="${{escapeHtml(item.filename)}}"`;
      var sourceAttrs = item.source_href && item.source_href.indexOf("http") === 0
        ? 'target="_blank" rel="noopener"'
        : "";
      var sourceBtn = item.source_href
        ? `<a class="action-btn" href="${{escapeHtml(item.source_href)}}" ${{sourceAttrs}}>${{escapeHtml(item.source_label || "Open Source")}}</a>`
        : "";

      return (
        `<article class="pdf-card" data-category="${{escapeHtml(item.category)}}">` +
          `<div class="card-top">` +
            `<div class="badge-group">` +
              `<span class="cat-badge cat-${{escapeHtml(item.category)}}">${{escapeHtml(CAT_LABELS[item.category] || item.category)}}</span>` +
              `<span class="item-badge">${{escapeHtml(item.badge)}}</span>` +
            `</div>` +
            `<span class="meta-pill">${{escapeHtml(item.hub)}} · ${{escapeHtml(item.size_label)}}</span>` +
          `</div>` +
          `<h3><a href="${{escapeHtml(item.href)}}" ${{dlAttrs}}>${{escapeHtml(item.title)}}</a></h3>` +
          `<div class="card-file">${{escapeHtml(item.filename)}}${{shaBit}}</div>` +
          `<p class="card-summary">${{escapeHtml(item.summary)}}</p>` +
          `<div class="tag-row">${{tagsHtml}}</div>` +
          `<div class="action-row">` +
            `<a class="action-btn primary-dl" href="${{escapeHtml(item.href)}}" ${{dlAttrs}}>Download PDF</a>` +
            `<button type="button" class="action-btn copy-url-btn" data-url="${{escapeHtml(item.canonical_url)}}" data-orig="Copy Direct URL">Copy Direct URL</button>` +
            `${{sourceBtn}}` +
          `</div>` +
        `</article>`
      );
    }});

    gridEl.innerHTML = htmlParts.join("");
  }}

  gridEl.addEventListener("click", function (ev) {{
    var btn = ev.target.closest(".copy-url-btn");
    if (!btn) return;
    var url = btn.getAttribute("data-url");
    if (url) copyText(url, btn);
  }});

  catButtons.forEach(function (btn) {{
    btn.addEventListener("click", function () {{
      activeCategory = btn.getAttribute("data-cat") || "all";
      catButtons.forEach(function (b) {{
        var isActive = b === btn;
        b.classList.toggle("active", isActive);
        b.setAttribute("aria-pressed", isActive ? "true" : "false");
      }});
      render();
    }});
  }});

  chipButtons.forEach(function (btn) {{
    btn.addEventListener("click", function () {{
      var q = btn.getAttribute("data-query") || "";
      if (searchQuery.trim().toLowerCase() === q.toLowerCase()) {{
        searchQuery = "";
      }} else {{
        searchQuery = q;
      }}
      searchInput.value = searchQuery;
      chipButtons.forEach(function (b) {{
        b.classList.toggle("active", b.getAttribute("data-query").toLowerCase() === searchQuery.trim().toLowerCase());
      }});
      render();
    }});
  }});

  searchInput.addEventListener("input", function () {{
    searchQuery = searchInput.value;
    chipButtons.forEach(function (b) {{
      b.classList.toggle("active", b.getAttribute("data-query").toLowerCase() === searchQuery.trim().toLowerCase());
    }});
    render();
  }});

  clearBtn.addEventListener("click", function () {{
    searchQuery = "";
    searchInput.value = "";
    chipButtons.forEach(function (b) {{ b.classList.remove("active"); }});
    searchInput.focus();
    render();
  }});

  document.addEventListener("keydown", function (ev) {{
    if (ev.key === "/" && document.activeElement !== searchInput) {{
      ev.preventDefault();
      searchInput.focus();
    }} else if (ev.key === "Escape" && document.activeElement === searchInput) {{
      searchQuery = "";
      searchInput.value = "";
      chipButtons.forEach(function (b) {{ b.classList.remove("active"); }});
      render();
    }}
  }});

  render();
}})();
</script>
</body>
</html>
"""


def audit_generated_html(html_text: str) -> list[str]:
    errors: list[str] = []
    if "\r\n" in html_text:
        errors.append("CRLF line endings detected")
    lower = html_text.lower()
    for cliche in BANNED_CLICHES:
        if cliche in lower:
            errors.append(f"Banned cliche detected: {cliche}")
    for pat in EXTERNAL_CDN_PATTERNS:
        if re.search(pat, html_text, flags=re.IGNORECASE):
            errors.append(f"External CDN pattern matched: {pat}")
    for pat in GREEN_DISALLOWED_PATTERNS:
        if re.search(pat, html_text, flags=re.IGNORECASE):
            errors.append(f"Disallowed green color/keyword matched: {pat}")
    if "what this does not show" not in lower:
        errors.append("Missing explicit 'What This Does Not Show' boundary section")
    return errors


def main() -> int:
    manifest = load_pdf_manifest()
    catalog = build_catalog(manifest)
    html_text = render_downloads_html(catalog).replace("\r\n", "\n")

    errors = audit_generated_html(html_text)
    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    OUTPUT_HTML_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_HTML_PATH.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(html_text)

    print(
        f"[OK] Wrote {OUTPUT_HTML_PATH.relative_to(REPO_ROOT)} "
        f"({len(catalog)} PDFs: 5 executive, 17 resumes, 20 F1000 briefs, 12 interview packs; "
        f"{len(html_text.encode('utf-8'))} bytes, LF-only, zero-CDN, zero-green)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
