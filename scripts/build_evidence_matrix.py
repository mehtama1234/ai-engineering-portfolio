#!/usr/bin/env python3
"""Build the zero-CDN interactive 17-Track Portfolio-to-Evidence Proof Matrix at `docs/evidence.html`.

Maps all 17 AI career tracks (JF01-JF12 Technical + NE01-NE05 Executive & Public Sector)
to verified USD base bands, primary and secondary flagship proof repositories across all 9
ecosystem repos, concrete verifiable proof artifacts, and direct Career Command Center links.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
OUTPUT_HTML = DOCS_DIR / "evidence.html"

ECOSYSTEM_REPOS: dict[str, dict[str, str]] = {
    "ai-platform-mesh": {
        "name": "ai-platform-mesh",
        "kind": "Flagship System",
        "url": "https://github.com/mehtama1234/ai-platform-mesh",
        "summary": "6-service live HTTP mesh · SHA-256 receipts · policy replay diffs · 0-drop failover",
        "accent": "#38bdf8",
    },
    "vericite-rag": {
        "name": "vericite-rag",
        "kind": "Flagship System",
        "url": "https://github.com/mehtama1234/vericite-rag",
        "summary": "Hybrid BM25+dense retrieval · Recall@5=0.9722 · MRR=1.0000 · span citations",
        "accent": "#34d399",
    },
    "inferlens-bench": {
        "name": "inferlens-bench",
        "kind": "Flagship System",
        "url": "https://github.com/mehtama1234/inferlens-bench",
        "summary": "Async SSE TTFT/TPOT/ITL profiler · KV-cache & roofline planner · circuit breaker",
        "accent": "#f59e0b",
    },
    "dataforge-align": {
        "name": "dataforge-align",
        "kind": "Flagship System",
        "url": "https://github.com/mehtama1234/dataforge-align",
        "summary": "MinHash dedup · 8/13-gram leakage quarantine · DPO/LoRA eval gates (100% holdout)",
        "accent": "#a78bfa",
    },
    "trustplane-firewall": {
        "name": "trustplane-firewall",
        "kind": "Flagship System",
        "url": "https://github.com/mehtama1234/trustplane-firewall",
        "summary": "74-probe red-team · ASR 100%→2.38% · FPR 0.00% · PII/secret redaction · signed MCP tokens",
        "accent": "#f87171",
    },
    "clinical-audit-workbench": {
        "name": "clinical-audit-workbench",
        "kind": "Flagship System",
        "url": "https://github.com/mehtama1234/clinical-audit-workbench",
        "summary": "HIPAA Safe Harbor PHI redaction · HITL sign-off · Merkle audit vault · FDA/EU AI Act export",
        "accent": "#2dd4bf",
    },
    "ai-market-intelligence-atlas": {
        "name": "ai-market-intelligence-atlas",
        "kind": "Market Census",
        "url": "https://github.com/mehtama1234/ai-market-intelligence-atlas",
        "summary": "3,341 baseline + 21,328 Wave 5 live ATS postings · 389 startup boards · SQLite sweeps",
        "accent": "#60a5fa",
    },
    "fortune-1000-ai-jobs": {
        "name": "fortune-1000-ai-jobs",
        "kind": "Market Census",
        "url": "https://github.com/mehtama1234/fortune-1000-ai-jobs",
        "summary": "1,000/1,000 Fortune 1000 ATS audit · 95 public boards · $209,080 median USD base",
        "accent": "#4ade80",
    },
    "all-market-ai-jobs": {
        "name": "all-market-ai-jobs",
        "kind": "Market Census",
        "url": "https://github.com/mehtama1234/all-market-ai-jobs",
        "summary": "4,254 scanned → 357 AI roles across 8 APIs & 246 employers · 17-profile role taxonomy",
        "accent": "#fbbf24",
    },
}

EVIDENCE_TRACKS: list[dict[str, Any]] = [
    {
        "id": "JF01",
        "title": "Frontier Research & Pre-Training",
        "category": "technical",
        "category_label": "Technical",
        "usd_band": "$160k–$313.7k observed base",
        "market_signal": "Selective research track (Salesforce AI Research, Varian Foundation AI, FutureSearch)",
        "primary_repos": ["dataforge-align", "inferlens-bench"],
        "secondary_repos": ["vericite-rag", "ai-market-intelligence-atlas"],
        "artifacts": [
            "MinHash deduplication and 8/13-gram benchmark leakage quarantine reports",
            "Scaling/roofline arithmetic-intensity and KV-cache memory capacity models",
            "Reproducible holdout evaluation gates with deterministic seed tracking",
            "Live research-role hiring telemetry across 389 startup ATS boards",
        ],
        "playbook_file": "jf01_frontier_research_pretraining_playbook.md",
        "accent": "#c084fc",
    },
    {
        "id": "JF02",
        "title": "Post-Training, RL & Evals",
        "category": "technical",
        "category_label": "Technical",
        "usd_band": "$201,751 F1000 median ($185k–$295k)",
        "market_signal": "Specialist enterprise & frontier lab track (Varian RL/Sim, Salesforce Agent RL)",
        "primary_repos": ["dataforge-align", "inferlens-bench"],
        "secondary_repos": ["vericite-rag"],
        "artifacts": [
            "DPO/LoRA hyperparameter sweep logs lifting holdout accuracy 81.25% → 100.0%",
            "Preference-pair schema validator and 8/13-gram contamination quarantine",
            "Streaming TTFT/TPOT latency regression benchmarks across quantized checkpoints",
            "Deterministic verifier and grounded citation eval harness",
        ],
        "playbook_file": "jf02_post_training_rl_evals_playbook.md",
        "accent": "#a78bfa",
    },
    {
        "id": "JF03",
        "title": "Applied AI & Grounded RAG",
        "category": "technical",
        "category_label": "Technical",
        "usd_band": "$209,125 F1000 / $195,000 Open",
        "market_signal": "#1 volume across all markets (66.7% F1000 · 38.9% open market)",
        "primary_repos": ["vericite-rag", "ai-platform-mesh"],
        "secondary_repos": ["clinical-audit-workbench", "fortune-1000-ai-jobs"],
        "artifacts": [
            "Hybrid BM25 + dense retrieval benchmark achieving Recall@5 = 0.9722 and MRR = 1.0000",
            "Character-span citation grounding with calibrated abstention on missing evidence",
            "End-to-end 6-service HTTP mesh with downloadable SHA-256 cryptographic audit receipts",
            "Fortune 1000 live ATS SQLite sweep proving 66.7% applied-RAG hiring share",
        ],
        "playbook_file": "jf03_applied_ai_grounded_rag_playbook.md",
        "accent": "#38bdf8",
    },
    {
        "id": "JF04",
        "title": "Agentic & Harness Engineer",
        "category": "technical",
        "category_label": "Technical",
        "usd_band": "$175k–$275k senior harness tier",
        "market_signal": "#2 fastest-growing in Open Market (15.1% open · 9.3% F1000)",
        "primary_repos": ["ai-platform-mesh", "trustplane-firewall"],
        "secondary_repos": ["vericite-rag", "ai-market-intelligence-atlas"],
        "artifacts": [
            "Versioned policy rollback and deterministic replay_runs trace diffs",
            "Signed capability tokens gating MCP tool calls with zero-trust enforcement",
            "24/24 CI verification gate across bounded multi-service agent loops",
            "Startup ATS sweep tracking agent-harness demand across 21,328 Wave 5 postings",
        ],
        "playbook_file": "jf04_agentic_harness_engineer_playbook.md",
        "accent": "#34d399",
    },
    {
        "id": "JF05",
        "title": "AI Platform & Inference",
        "category": "technical",
        "category_label": "Technical",
        "usd_band": "$246,150 F1000 median (#1 Paid F1000)",
        "market_signal": "9.3% F1000 · 5.9% open market · highest F1000 base median",
        "primary_repos": ["inferlens-bench", "ai-platform-mesh"],
        "secondary_repos": ["dataforge-align", "fortune-1000-ai-jobs"],
        "artifacts": [
            "Async SSE TTFT, TPOT, and inter-token latency (ITL) concurrency profiler",
            "KV-cache sizing, batching, and GPU roofline capacity planner",
            "0-drop 503 circuit-breaker failover routing with per-tenant FinOps spend caps",
            "Fortune 1000 compensation audit verifying $246,150 median platform base",
        ],
        "playbook_file": "jf05_ai_platform_inference_playbook.md",
        "accent": "#f59e0b",
    },
    {
        "id": "JF06",
        "title": "GPU Kernels & Compilers",
        "category": "technical",
        "category_label": "Technical",
        "usd_band": "$170k–$300k+ senior/staff base",
        "market_signal": "High-barrier GPU compute & compiler specialty (NVIDIA, Nebius, Modular)",
        "primary_repos": ["inferlens-bench", "dataforge-align"],
        "secondary_repos": ["ai-platform-mesh"],
        "artifacts": [
            "Roofline FLOPs-to-HBM bandwidth bottleneck and KV-cache occupancy models",
            "Streaming TTFT/TPOT latency envelopes across batch sizes and sequence lengths",
            "Reproducible post-training quantization and DPO/LoRA evaluation gates",
            "Production serving telemetry and automated latency regression CI checks",
        ],
        "playbook_file": "jf06_gpu_kernels_compilers_playbook.md",
        "accent": "#fb923c",
    },
    {
        "id": "JF07",
        "title": "AI Hardware & Custom Silicon",
        "category": "technical",
        "category_label": "Technical",
        "usd_band": "$190k–$300k+ senior/principal base",
        "market_signal": "Deep-moat silicon & accelerator track (NVIDIA, AMD, Broadcom, TPU, Trainium)",
        "primary_repos": ["inferlens-bench", "dataforge-align"],
        "secondary_repos": ["ai-platform-mesh"],
        "artifacts": [
            "Workload roofline modeling for prefill compute-bound vs. decode memory-bound regimes",
            "KV-cache and HBM capacity sizing across FP8/INT4 quantization budgets",
            "End-to-end serving throughput and TTFT/TPOT SLO verification harness",
            "Eval-gated accuracy vs. quantization tradeoff benchmarks",
        ],
        "playbook_file": "jf07_ai_hardware_silicon_playbook.md",
        "accent": "#facc15",
    },
    {
        "id": "JF08",
        "title": "Robotics & Physical AI",
        "category": "technical",
        "category_label": "Technical",
        "usd_band": "$202,323 F1000 median ($170k–$265k)",
        "market_signal": "7.3% open market (Varian, Isar, Agile, physical autonomy teams)",
        "primary_repos": ["inferlens-bench", "ai-platform-mesh"],
        "secondary_repos": ["all-market-ai-jobs"],
        "artifacts": [
            "Real-time edge inference latency budgeting (TTFT/TPOT p95/p99 envelopes)",
            "Circuit-breaker failover and deterministic replay traces for safety-critical loops",
            "Multi-API open-market SQLite census quantifying 7.3% physical-AI role demand",
            "Reproducible verification harness architecture for staged sim-to-real validation",
        ],
        "playbook_file": "jf08_robotics_physical_ai_playbook.md",
        "accent": "#fb7185",
    },
    {
        "id": "JF09",
        "title": "AI Security & Safety",
        "category": "technical",
        "category_label": "Technical",
        "usd_band": "$247,500 Open median (#1 Paid Open)",
        "market_signal": "8.4% open market · $180k–$375k senior-to-VP band",
        "primary_repos": ["trustplane-firewall", "clinical-audit-workbench"],
        "secondary_repos": ["ai-platform-mesh", "all-market-ai-jobs"],
        "artifacts": [
            "74-probe adversarial red-team suite reducing ASR 100% → 2.38% at 0.00% FPR",
            "OpenAI-compatible security proxy blocking obfuscated prompt injections & redacting PII/secrets",
            "Signed capability tokens for MCP tool authorization and Merkle-chained audit vault",
            "Open-market census confirming #1 paid status at $247,500 median base",
        ],
        "playbook_file": "jf09_ai_security_safety_playbook.md",
        "accent": "#f87171",
    },
    {
        "id": "JF10",
        "title": "Clinical & Regulated AI",
        "category": "technical",
        "category_label": "Technical",
        "usd_band": "$175k–$255k senior-to-principal base",
        "market_signal": "High-compliance healthcare vertical (Varian/Siemens, McKesson, Doctolib)",
        "primary_repos": ["clinical-audit-workbench", "vericite-rag"],
        "secondary_repos": ["trustplane-firewall"],
        "artifacts": [
            "HIPAA Safe Harbor 18-identifier PHI redaction pipeline with verification tests",
            "Risk-stratified abstention and clinician human-in-the-loop (HITL) sign-off queue",
            "Tamper-evident Merkle audit vault exporting FDA 21 CFR Part 11 & EU AI Act packets",
            "Span-cited clinical retrieval preventing unsupported medical claims",
        ],
        "playbook_file": "jf10_clinical_regulated_ai_playbook.md",
        "accent": "#2dd4bf",
    },
    {
        "id": "JF11",
        "title": "Forward-Deployed AI Architect",
        "category": "technical",
        "category_label": "Technical",
        "usd_band": "$204,487 F1000 / $161,875 Open (+OTE)",
        "market_signal": "#3 family in Open Market (14.0% open · 3.9% F1000)",
        "primary_repos": ["ai-platform-mesh", "vericite-rag"],
        "secondary_repos": ["clinical-audit-workbench", "fortune-1000-ai-jobs", "all-market-ai-jobs"],
        "artifacts": [
            "Single-command Embedded Mode VPC deployment with POST /v1/mesh/ingest",
            "Downloadable SHA-256 cryptographic Proof Receipts for customer sign-off",
            "Zero-leak BYOK routing with per-tenant budget caps and policy replay diffs",
            "Live multi-ATS SQLite sweeps benchmarking enterprise and open-market buyer stacks",
        ],
        "playbook_file": "jf11_forward_deployed_ai_architect_playbook.md",
        "accent": "#60a5fa",
    },
    {
        "id": "JF12",
        "title": "AI Product, Design & Governance",
        "category": "technical",
        "category_label": "Technical",
        "usd_band": "$155k–$299k+ Staff PM / Director",
        "market_signal": "Cross-functional leadership (Squarespace Staff PM, Clean Harbors, Marriott, Chubb)",
        "primary_repos": ["ai-platform-mesh", "clinical-audit-workbench"],
        "secondary_repos": ["vericite-rag", "trustplane-firewall", "ai-market-intelligence-atlas", "fortune-1000-ai-jobs"],
        "artifacts": [
            "Citation-first and calibrated-abstention trust UX backed by Recall@5=0.9722 retrieval",
            "Versioned policy rollout and replay diff evidence for AI governance committees",
            "EU AI Act / NIST AI RMF compliance export bundles and red-team safety scorecards",
            "Empirical market-sizing across 24,669 startup + Fortune 1000 live postings",
        ],
        "playbook_file": "jf12_ai_product_design_governance_playbook.md",
        "accent": "#818cf8",
    },
    {
        "id": "NE01",
        "title": "Chief AI Officer (CAIO) & Enterprise AI Strategy",
        "category": "executive_public",
        "category_label": "Executive & Public Sector",
        "usd_band": "$280k–$500k+ base ($450k–$1.2M+ TC)",
        "market_signal": "C-suite / SVP / PE Operating Partner transformation & OMB CAIO mandate",
        "primary_repos": ["ai-platform-mesh", "fortune-1000-ai-jobs"],
        "secondary_repos": ["ai-market-intelligence-atlas", "all-market-ai-jobs", "inferlens-bench", "clinical-audit-workbench"],
        "artifacts": [
            "3-way empirical hiring census (1,000 Fortune 1000 + 670 startups + 246 open employers)",
            "Paved-road enterprise mesh with cryptographic audit receipts and tenant spend controls",
            "Build-vs-buy GPU TCO and TTFT/TPOT capacity models from inferlens-bench",
            "Board-ready regulated risk governance via Merkle audit exports",
        ],
        "playbook_file": "ne01_chief_ai_officer_strategy_playbook.md",
        "accent": "#f472b6",
    },
    {
        "id": "NE02",
        "title": "AI Legal, IP, Privacy & Regulatory Counsel",
        "category": "executive_public",
        "category_label": "Executive & Public Sector",
        "usd_band": "$200k–$360k Senior Counsel to DGC",
        "market_signal": "High-scarcity JD/AIGP track (EU AI Act, HIPAA, copyright/ZDR DPAs, AI-BOM)",
        "primary_repos": ["clinical-audit-workbench", "dataforge-align"],
        "secondary_repos": ["ai-platform-mesh", "trustplane-firewall"],
        "artifacts": [
            "HIPAA Safe Harbor PHI redaction and FDA 21 CFR Part 11 / EU AI Act Merkle audit exports",
            "Training-data provenance, MinHash dedup, and 8/13-gram leakage quarantine logs",
            "Cryptographic SHA-256 execution receipts and policy-version replay diffs for discovery",
            "PII/secret redaction proxy enforcing Zero Data Retention (ZDR) contractual boundaries",
        ],
        "playbook_file": "ne02_ai_legal_ip_privacy_counsel_playbook.md",
        "accent": "#e879f9",
    },
    {
        "id": "NE03",
        "title": "AI Procurement, Vendor Risk & FinOps",
        "category": "executive_public",
        "category_label": "Executive & Public Sector",
        "usd_band": "$145k–$240k Sr. Manager to Director",
        "market_signal": "High-leverage token cost, GPU capacity & TPRM control (5x–15x ROI)",
        "primary_repos": ["ai-platform-mesh", "inferlens-bench"],
        "secondary_repos": ["trustplane-firewall", "clinical-audit-workbench", "fortune-1000-ai-jobs"],
        "artifacts": [
            "Per-tenant token/USD FinOps budget enforcement with automated throttling receipts",
            "TTFT/TPOT and KV-cache sizing benchmarks for PTU vs. neocloud GPU contract modeling",
            "74-probe vendor security red-team gate and TPRM compliance evidence vault",
            "Fortune 1000 live ATS audit benchmarking enterprise vendor & talent economics",
        ],
        "playbook_file": "ne03_ai_procurement_finops_capacity_playbook.md",
        "accent": "#fbbf24",
    },
    {
        "id": "NE04",
        "title": "AI Workforce Enablement, Change Mgmt & UX Research",
        "category": "executive_public",
        "category_label": "Executive & Public Sector",
        "usd_band": "$110k–$185k Lead to Director",
        "market_signal": "Enterprise adoption turnaround, automation-bias UX research & upskilling",
        "primary_repos": ["vericite-rag", "clinical-audit-workbench"],
        "secondary_repos": ["trustplane-firewall", "ai-market-intelligence-atlas", "all-market-ai-jobs"],
        "artifacts": [
            "Inline span-citation and calibrated-abstention UI patterns reducing automation bias",
            "Clinician HITL sign-off queue workflows measuring human-AI override calibration",
            "Zero-CDN 17-track role conversion curriculum grounded in live multi-ATS SQLite sweeps",
            "Safe-guardrail feedback telemetry from trustplane-firewall at 0.00% false-positive rate",
        ],
        "playbook_file": "ne04_ai_workforce_enablement_ux_playbook.md",
        "accent": "#22d3ee",
    },
    {
        "id": "NE05",
        "title": "Public Sector, Cleared Defense & National Labs",
        "category": "executive_public",
        "category_label": "Executive & Public Sector",
        "usd_band": "$130k–$300k+ GS-14/SES to Defense Principal",
        "market_signal": "Air-gapped IL4–IL6 / FedRAMP High ATO, OMB M-24-10, FAR/OTA & National Lab TEVV",
        "primary_repos": ["ai-platform-mesh", "trustplane-firewall"],
        "secondary_repos": ["vericite-rag", "clinical-audit-workbench", "inferlens-bench", "all-market-ai-jobs"],
        "artifacts": [
            "Air-gapped Embedded Mode deployment with zero external CDNs and SHA-256 audit receipts",
            "74-probe prompt-injection firewall (ASR 100%→2.38%) and signed MCP capability tokens",
            "Tamper-evident Merkle audit vault and deterministic policy replay diffs for cATO/TEVV",
            "Self-hosted TTFT/TPOT inference benchmarks and open-market sovereign AI census",
        ],
        "playbook_file": "ne05_public_sector_defense_national_labs_playbook.md",
        "accent": "#4ade80",
    },
]


def compute_repo_counts() -> dict[str, int]:
    counts: dict[str, int] = {name: 0 for name in ECOSYSTEM_REPOS}
    for track in EVIDENCE_TRACKS:
        seen = set(track["primary_repos"]) | set(track["secondary_repos"])
        for repo_name in seen:
            if repo_name in counts:
                counts[repo_name] += 1
    return counts


def render_repo_strip(repo_counts: dict[str, int]) -> str:
    chips: list[str] = []
    for name, meta in ECOSYSTEM_REPOS.items():
        count = repo_counts.get(name, 0)
        chips.append(
            f"""
        <div class="repo-chip-card" data-repo-chip="{html.escape(name)}">
          <div class="repo-chip-top">
            <span class="repo-kind" style="border-left: 3px solid {meta['accent']}">{html.escape(meta['kind'])}</span>
            <span class="repo-count">{count} / 17 tracks</span>
          </div>
          <div class="repo-chip-name">
            <a href="{html.escape(meta['url'])}" target="_blank" rel="noopener noreferrer"><code>{html.escape(name)}</code> ↗</a>
          </div>
          <p class="repo-chip-desc">{html.escape(meta['summary'])}</p>
          <button type="button" class="btn btn-sm repo-filter-btn" data-select-repo="{html.escape(name)}">Filter matrix by repo</button>
        </div>"""
        )
    return "\n".join(chips)


def render_repo_options(repo_counts: dict[str, int]) -> str:
    options = ['<option value="all">All 9 Ecosystem Repositories (17 tracks)</option>']
    for name, meta in ECOSYSTEM_REPOS.items():
        count = repo_counts.get(name, 0)
        options.append(
            f'<option value="{html.escape(name)}">{html.escape(name)} — {html.escape(meta["kind"])} ({count} tracks)</option>'
        )
    return "\n            ".join(options)


def render_html() -> str:
    repo_counts = compute_repo_counts()
    tech_count = sum(1 for t in EVIDENCE_TRACKS if t["category"] == "technical")
    exec_count = sum(1 for t in EVIDENCE_TRACKS if t["category"] == "executive_public")
    total_count = len(EVIDENCE_TRACKS)
    total_artifacts = sum(len(t["artifacts"]) for t in EVIDENCE_TRACKS)

    tracks_json = json.dumps(EVIDENCE_TRACKS, ensure_ascii=False).replace("</", "<\\/")
    repos_json = json.dumps(ECOSYSTEM_REPOS, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>17-Track Portfolio-to-Evidence Proof Matrix · AI Engineering Portfolio</title>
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
      --purple: #c084fc;
      --purple-soft: rgba(192, 132, 252, 0.14);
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
      --purple: #7c3aed;
      --purple-soft: rgba(124, 58, 237, 0.10);
      --shadow: 0 8px 24px rgba(15, 23, 42, 0.08);
    }}

    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      background: var(--bg);
      color: var(--text);
      font-family: var(--font-sans);
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
    }}

    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}

    code {{
      font-family: var(--font-mono);
      font-size: 0.88em;
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      padding: 0.1em 0.38em;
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
    .btn-sm {{ padding: 0.32rem 0.65rem; font-size: 0.76rem; }}

    .container {{
      max-width: 1360px;
      margin: 0 auto;
      padding: 1.5rem 1.5rem 3.5rem;
      display: flex;
      flex-direction: column;
      gap: 1.5rem;
    }}

    .hero {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 1.5rem 1.75rem;
      box-shadow: var(--shadow);
    }}

    .hero-eyebrow {{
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
      padding: 0.18rem 0.65rem;
      margin-bottom: 0.7rem;
    }}

    .hero h2 {{
      margin: 0 0 0.5rem;
      font-size: 1.68rem;
      line-height: 1.22;
      letter-spacing: -0.02em;
    }}

    .hero p {{
      margin: 0;
      color: var(--text-muted);
      font-size: 0.96rem;
      max-width: 82ch;
    }}

    .stat-strip {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 0.75rem;
      margin-top: 1.25rem;
      padding-top: 1.15rem;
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
      font-size: 1.04rem;
      font-weight: 700;
      margin-top: 0.16rem;
    }}

    .section-header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 0.6rem;
      margin-bottom: 0.8rem;
    }}

    .section-header h2 {{
      margin: 0;
      font-size: 1.15rem;
      letter-spacing: -0.01em;
    }}

    .section-header .hint {{
      font-size: 0.8rem;
      color: var(--text-muted);
      font-family: var(--font-mono);
    }}

    /* Filter Toolbar */
    .filter-bar {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 1rem 1.2rem;
      box-shadow: var(--shadow);
      display: flex;
      flex-direction: column;
      gap: 0.85rem;
    }}

    .filter-row {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
    }}

    .cat-group {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
    }}

    .cat-btn {{
      padding: 0.42rem 0.78rem;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--bg-subtle);
      color: var(--text-muted);
      font-family: var(--font-sans);
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.14s ease;
    }}

    .cat-btn:hover {{ border-color: var(--accent); color: var(--text); }}
    .cat-btn.active {{
      background: var(--accent-soft);
      border-color: var(--accent);
      color: var(--accent);
    }}

    .controls-right {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.6rem;
      flex: 1;
      justify-content: flex-end;
    }}

    .control-select, .control-input {{
      background: var(--bg-subtle);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 0.45rem 0.75rem;
      font-family: var(--font-sans);
      font-size: 0.82rem;
      outline: none;
      transition: border-color 0.15s ease;
    }}

    .control-select {{ min-width: 240px; cursor: pointer; }}
    .control-input {{ min-width: 240px; flex: 1; max-width: 340px; }}
    .control-select:focus, .control-input:focus {{ border-color: var(--accent); }}

    .results-meta {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.6rem;
      font-size: 0.8rem;
      color: var(--text-muted);
      font-family: var(--font-mono);
      padding-top: 0.55rem;
      border-top: 1px solid var(--border);
    }}

    /* Matrix Cards */
    .matrix-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 1rem;
    }}

    .track-card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 1.15rem 1.25rem;
      box-shadow: var(--shadow);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 0.75rem;
    }}

    .track-top {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.45rem;
    }}

    .track-id-pill {{
      font-family: var(--font-mono);
      font-size: 0.76rem;
      font-weight: 700;
      padding: 0.16rem 0.52rem;
      border-radius: 6px;
      background: var(--bg-elev);
      border: 1px solid var(--border);
    }}

    .cat-tag {{
      font-family: var(--font-mono);
      font-size: 0.71rem;
      font-weight: 700;
      padding: 0.15rem 0.5rem;
      border-radius: 999px;
      border: 1px solid var(--border);
    }}

    .cat-tag.technical {{
      color: var(--accent);
      background: var(--accent-soft);
      border-color: var(--accent);
    }}

    .cat-tag.executive_public {{
      color: var(--purple);
      background: var(--purple-soft);
      border-color: var(--purple);
    }}

    .track-title {{
      margin: 0.25rem 0 0.2rem;
      font-size: 1.06rem;
      line-height: 1.28;
    }}

    .track-signal {{
      margin: 0;
      font-size: 0.82rem;
      color: var(--text-muted);
    }}

    .usd-band {{
      display: inline-flex;
      align-items: center;
      gap: 0.4rem;
      font-family: var(--font-mono);
      font-size: 0.78rem;
      font-weight: 700;
      color: var(--green);
      background: var(--green-soft);
      border: 1px solid var(--green);
      border-radius: 8px;
      padding: 0.26rem 0.6rem;
      width: fit-content;
    }}

    .repo-block {{
      display: flex;
      flex-direction: column;
      gap: 0.42rem;
    }}

    .repo-row {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.4rem;
    }}

    .repo-row-label {{
      font-family: var(--font-mono);
      font-size: 0.7rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--text-muted);
      min-width: 72px;
    }}

    .repo-link-pill {{
      display: inline-flex;
      align-items: center;
      gap: 0.28rem;
      font-family: var(--font-mono);
      font-size: 0.74rem;
      font-weight: 600;
      padding: 0.18rem 0.5rem;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--bg-subtle);
      color: var(--text);
      transition: border-color 0.14s ease;
    }}

    .repo-link-pill.primary {{
      border-color: var(--accent);
      background: var(--accent-soft);
      color: var(--accent);
    }}

    .repo-link-pill:hover {{
      border-color: var(--green);
      text-decoration: none;
    }}

    .artifact-list {{
      margin: 0;
      padding-left: 1.1rem;
      font-size: 0.84rem;
      color: var(--text);
    }}

    .artifact-list li {{
      margin-bottom: 0.28rem;
    }}

    .track-foot {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
      padding-top: 0.65rem;
      border-top: 1px solid var(--border);
    }}

    /* Ecosystem Repo Coverage Grid */
    .repo-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 0.9rem;
    }}

    .repo-chip-card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 0.95rem 1.05rem;
      box-shadow: var(--shadow);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 0.45rem;
    }}

    .repo-chip-card.active-repo {{
      border-color: var(--accent);
      box-shadow: 0 0 0 2px var(--accent-soft);
    }}

    .repo-chip-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.4rem;
    }}

    .repo-kind {{
      font-family: var(--font-mono);
      font-size: 0.7rem;
      font-weight: 700;
      padding: 0.12rem 0.45rem;
      border-radius: 5px;
      background: var(--bg-elev);
      border: 1px solid var(--border);
    }}

    .repo-count {{
      font-family: var(--font-mono);
      font-size: 0.72rem;
      color: var(--green);
      font-weight: 700;
    }}

    .repo-chip-name {{
      font-size: 0.92rem;
      font-weight: 700;
    }}

    .repo-chip-desc {{
      margin: 0;
      font-size: 0.8rem;
      color: var(--text-muted);
      flex: 1;
    }}

    .empty-state {{
      background: var(--bg-card);
      border: 1px dashed var(--border);
      border-radius: 14px;
      padding: 2rem;
      text-align: center;
      color: var(--text-muted);
      grid-column: 1 / -1;
    }}

    footer {{
      border-top: 1px solid var(--border);
      padding-top: 1.2rem;
      font-size: 0.82rem;
      color: var(--text-muted);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 0.75rem;
    }}

    @media (max-width: 1020px) {{
      .stat-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .matrix-grid {{ grid-template-columns: 1fr; }}
      .repo-grid {{ grid-template-columns: 1fr; }}
      .controls-right {{ justify-content: flex-start; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <span class="brand-dot" aria-hidden="true"></span>
      <div>
        <h1>17-Track Portfolio-to-Evidence Proof Matrix</h1>
        <div class="sub">Signal Desk · {total_count} Career Tracks ({tech_count} JF + {exec_count} NE) · 9 Ecosystem Repos · {total_artifacts} Verifiable Artifacts</div>
      </div>
    </div>
    <nav class="topbar-actions" aria-label="Primary Navigation">
      <a class="nav-link" href="index.html">← Portfolio Hub</a>
      <a class="nav-link" href="career-kit/index.html">17-Track Career Kit</a>
      <a class="nav-link" href="#ecosystem-repos">9 Ecosystem Repos</a>
      <button id="themeToggle" class="btn btn-sm" type="button" aria-label="Toggle light and dark theme">Light Mode</button>
    </nav>
  </header>

  <main class="container">
    <section class="hero">
      <span class="hero-eyebrow">Auditable Evidence Traceability · Zero External CDNs</span>
      <h2>Every 2026 AI Career Track Mapped to Live Repositories &amp; Proof Artifacts</h2>
      <p>
        Filter all {total_count} AI career tracks (<code>JF01</code>–<code>JF12</code> Technical and <code>NE01</code>–<code>NE05</code>
        Executive &amp; Public Sector) by role category, flagship repository, or concrete capability—from SHA-256 audit receipts,
        policy replay diffs, and TTFT/TPOT latency benchmarks to DPO/LoRA eval gates, HIPAA Safe Harbor PHI redaction,
        and live multi-ATS SQLite sweeps.
      </p>
      <div class="stat-strip">
        <div class="stat-box">
          <div class="stat-label">Mapped Career Tracks</div>
          <div class="stat-value">{total_count} / 17 ({tech_count} Tech + {exec_count} Exec)</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Linked Ecosystem Repos</div>
          <div class="stat-value">9 Live GitHub Repositories</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Verifiable Proof Artifacts</div>
          <div class="stat-value">{total_artifacts} Concrete Capabilities</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Empirical Market Grounding</div>
          <div class="stat-value">F1000 · Startup · Open ATS</div>
        </div>
      </div>
    </section>

    <section aria-label="Interactive Matrix Filters">
      <div class="filter-bar">
        <div class="filter-row">
          <div class="cat-group" role="group" aria-label="Category filter">
            <button type="button" class="cat-btn active" data-category-filter="all">All 17</button>
            <button type="button" class="cat-btn" data-category-filter="technical">Technical ({tech_count})</button>
            <button type="button" class="cat-btn" data-category-filter="executive_public">Executive &amp; Public Sector ({exec_count})</button>
          </div>
          <div class="controls-right">
            <label for="repoFilter" class="sr-only" style="position:absolute;width:1px;height:1px;overflow:hidden;">Filter by repository</label>
            <select id="repoFilter" class="control-select" aria-label="Filter by Flagship Repository">
              {render_repo_options(repo_counts)}
            </select>
            <label for="keywordSearch" class="sr-only" style="position:absolute;width:1px;height:1px;overflow:hidden;">Keyword search</label>
            <input id="keywordSearch" class="control-input" type="search" placeholder="Search track, artifact, HIPAA, TTFT, DPO, MCP..." aria-label="Search tracks and proof artifacts" />
            <button id="resetFiltersBtn" class="btn btn-sm" type="button">Reset Filters</button>
          </div>
        </div>
        <div class="results-meta">
          <span id="resultsCount">Showing 17 of 17 career tracks</span>
          <span>Click any track's Career Kit button to jump directly to its playbook &amp; drills</span>
        </div>
      </div>
    </section>

    <section aria-label="17-Track Proof Matrix">
      <div class="section-header">
        <h2>1. Interactive 17-Track Proof Matrix</h2>
        <span class="hint">Primary + Secondary Repos · Verified USD Base Bands · Concrete Artifacts</span>
      </div>
      <div id="matrixGrid" class="matrix-grid"></div>
    </section>

    <section id="ecosystem-repos" aria-label="9 Ecosystem Repositories">
      <div class="section-header">
        <h2>2. Nine Ecosystem Proof Repositories</h2>
        <span class="hint">6 Flagship Engineering Systems + 3 Live Market Intelligence Censuses</span>
      </div>
      <div class="repo-grid">
        {render_repo_strip(repo_counts)}
      </div>
    </section>

    <footer>
      <span>AI Engineering Portfolio · 17-Track Portfolio-to-Evidence Proof Matrix (<code>docs/evidence.html</code>)</span>
      <span><a href="index.html">Portfolio Hub</a> · <a href="career-kit/index.html">Career Command Center</a> · Zero external CDNs</span>
    </footer>
  </main>

  <script id="evidence-tracks-data" type="application/json">{tracks_json}</script>
  <script id="ecosystem-repos-data" type="application/json">{repos_json}</script>
  <script>
    (() => {{
      const TRACKS = JSON.parse(document.getElementById("evidence-tracks-data").textContent);
      const REPOS = JSON.parse(document.getElementById("ecosystem-repos-data").textContent);
      const THEME_KEY = "portfolio_docs_hub_theme";
      const ACTIVE_TRACK_KEY = "career_kit_active_track";

      let activeCategory = "all";
      let activeRepo = "all";
      let searchQuery = "";

      const themeToggle = document.getElementById("themeToggle");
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

      const matrixGrid = document.getElementById("matrixGrid");
      const resultsCount = document.getElementById("resultsCount");
      const repoFilter = document.getElementById("repoFilter");
      const keywordSearch = document.getElementById("keywordSearch");
      const resetFiltersBtn = document.getElementById("resetFiltersBtn");

      function esc(str) {{
        return String(str)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;");
      }}

      function renderRepoPills(repoNames, isPrimary) {{
        return repoNames
          .map((name) => {{
            const meta = REPOS[name];
            if (!meta) return "";
            const cls = isPrimary ? "repo-link-pill primary" : "repo-link-pill";
            return `<a class="${{cls}}" href="${{esc(meta.url)}}" target="_blank" rel="noopener noreferrer">${{esc(name)}} ↗</a>`;
          }})
          .join("");
      }}

      function matchesFilters(track) {{
        if (activeCategory !== "all" && track.category !== activeCategory) {{
          return false;
        }}
        if (activeRepo !== "all") {{
          const allRepos = [...track.primary_repos, ...track.secondary_repos];
          if (!allRepos.includes(activeRepo)) return false;
        }}
        if (searchQuery) {{
          const haystack = [
            track.id,
            track.title,
            track.category_label,
            track.usd_band,
            track.market_signal,
            ...track.primary_repos,
            ...track.secondary_repos,
            ...track.artifacts,
          ]
            .join(" ")
            .toLowerCase();
          if (!haystack.includes(searchQuery)) return false;
        }}
        return true;
      }}

      function syncRepoCardHighlights() {{
        document.querySelectorAll("[data-repo-chip]").forEach((card) => {{
          card.classList.toggle("active-repo", card.dataset.repoChip === activeRepo);
        }});
      }}

      function renderMatrix() {{
        const visible = TRACKS.filter(matchesFilters);
        resultsCount.textContent = `Showing ${{visible.length}} of ${{TRACKS.length}} career tracks`;
        syncRepoCardHighlights();

        if (!visible.length) {{
          matrixGrid.innerHTML = `
            <div class="empty-state">
              <p><strong>No career tracks match your current filter combination.</strong></p>
              <p>Try clearing the keyword search or switching back to All 17 tracks and All 9 repositories.</p>
            </div>
          `;
          return;
        }}

        matrixGrid.innerHTML = visible
          .map((t) => {{
            const artifactsHtml = t.artifacts.map((a) => `<li>${{esc(a)}}</li>`).join("");
            return `
              <article class="track-card" data-track-card="${{esc(t.id)}}">
                <div>
                  <div class="track-top">
                    <span class="track-id-pill" style="border-left: 3px solid ${{esc(t.accent)}}">${{esc(t.id)}}</span>
                    <span class="cat-tag ${{esc(t.category)}}">${{esc(t.category_label)}}</span>
                  </div>
                  <h3 class="track-title">${{esc(t.title)}}</h3>
                  <p class="track-signal">${{esc(t.market_signal)}}</p>
                </div>

                <div class="usd-band">USD Base: ${{esc(t.usd_band)}}</div>

                <div class="repo-block">
                  <div class="repo-row">
                    <span class="repo-row-label">Primary</span>
                    ${{renderRepoPills(t.primary_repos, true)}}
                  </div>
                  <div class="repo-row">
                    <span class="repo-row-label">Secondary</span>
                    ${{renderRepoPills(t.secondary_repos, false)}}
                  </div>
                </div>

                <ul class="artifact-list">
                  ${{artifactsHtml}}
                </ul>

                <div class="track-foot">
                  <a class="btn btn-primary btn-sm" href="career-kit/index.html#${{esc(t.id)}}" data-open-track="${{esc(t.id)}}">Open ${{esc(t.id)}} in Career Kit →</a>
                  <a class="btn btn-sm" href="career-kit/${{esc(t.playbook_file)}}">Markdown Playbook</a>
                </div>
              </article>
            `;
          }})
          .join("");

        matrixGrid.querySelectorAll("[data-open-track]").forEach((link) => {{
          link.addEventListener("click", () => {{
            try {{
              localStorage.setItem(ACTIVE_TRACK_KEY, link.dataset.openTrack);
            }} catch (_) {{}}
          }});
        }});
      }}

      document.querySelectorAll("[data-category-filter]").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          activeCategory = btn.dataset.categoryFilter;
          document.querySelectorAll("[data-category-filter]").forEach((b) => b.classList.toggle("active", b === btn));
          renderMatrix();
        }});
      }});

      repoFilter.addEventListener("change", () => {{
        activeRepo = repoFilter.value;
        renderMatrix();
      }});

      keywordSearch.addEventListener("input", () => {{
        searchQuery = keywordSearch.value.trim().toLowerCase();
        renderMatrix();
      }});

      document.querySelectorAll("[data-select-repo]").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          const repoName = btn.dataset.selectRepo;
          activeRepo = activeRepo === repoName ? "all" : repoName;
          repoFilter.value = activeRepo;
          renderMatrix();
          matrixGrid.scrollIntoView({{ behavior: "smooth", block: "start" }});
        }});
      }});

      resetFiltersBtn.addEventListener("click", () => {{
        activeCategory = "all";
        activeRepo = "all";
        searchQuery = "";
        repoFilter.value = "all";
        keywordSearch.value = "";
        document.querySelectorAll("[data-category-filter]").forEach((b) => {{
          b.classList.toggle("active", b.dataset.categoryFilter === "all");
        }});
        renderMatrix();
      }});

      renderMatrix();
    }})();
  </script>
</body>
</html>
"""


def main() -> None:
    html_doc = render_html()
    OUTPUT_HTML.write_text(html_doc, encoding="utf-8")
    print(f"Wrote {OUTPUT_HTML} ({len(html_doc):,} bytes) with {len(EVIDENCE_TRACKS)} tracks and {len(ECOSYSTEM_REPOS)} repos.")


if __name__ == "__main__":
    main()
