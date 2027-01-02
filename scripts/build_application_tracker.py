"""Deterministically generate docs/career-kit/tracker.html.

Builds a zero-CDN, Signal Desk Ink-and-Paper interactive Application & Outreach
Pipeline Tracker pre-seeded with all 20 flagship Fortune 1000 target enterprises,
their live role counts (422 roles), primary tracks, lead proof repos (covering all 9 public
proof repos), and direct links to F1000 target briefs & outreach packets.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

from build_all_track_apply_packs import GITHUB_OWNER, TRACKS  # noqa: E402

OUT_PATH = REPO_ROOT / "docs" / "career-kit" / "tracker.html"

F1000_PAGES_BASE = "https://mehtama1234.github.io/fortune-1000-ai-jobs"
F1000_BRIEF_BLOB_BASE = (
    "https://github.com/mehtama1234/fortune-1000-ai-jobs/blob/main/reports/target-briefs"
)

ALL_NINE_PROOF_REPOS: list[str] = [
    "ai-platform-mesh",
    "vericite-rag",
    "inferlens-bench",
    "dataforge-align",
    "trustplane-firewall",
    "clinical-audit-workbench",
    "triton-kernel-lab",
    "silicon-roofline-rtl",
    "physai-safety-sim",
]

PIPELINE_STAGES: list[str] = [
    "Target",
    "Outreach Sent",
    "Applied",
    "Screen",
    "Onsite",
    "Offer",
    "Closed",
]

SEED_APPLICATIONS: list[dict[str, object]] = [
    {
        "id": "f1000-booz-allen",
        "company": "Booz Allen Hamilton",
        "f1000_rank": 475,
        "sector": "Technology · IT Services",
        "live_roles": 66,
        "salary_bands": 0,
        "primary_track": "JF11",
        "tracks": ["JF11", "JF09", "JF04", "JF03", "NE05"],
        "focus": "Forward-Deployed, FedRAMP & Agents",
        "lead_repos": ["ai-platform-mesh", "trustplane-firewall"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/booz-allen-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-booz-allen-hamilton-holding",
        "role_title": "Lead Forward-Deployed AI / Agentic Systems Architect",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Lead with zero-CDN air-gapped architecture, Embedded Mode BYOK routing, and 41/42 prompt-injection firewall probes.",
        "is_seed": True,
    },
    {
        "id": "f1000-nvidia",
        "company": "Nvidia",
        "f1000_rank": 553,
        "sector": "Technology · Semiconductors",
        "live_roles": 64,
        "salary_bands": 0,
        "primary_track": "JF06",
        "tracks": ["JF06", "JF08", "JF05", "JF02"],
        "focus": "Kernels, Compilers, Physical AI & Inference",
        "lead_repos": [
            "triton-kernel-lab",
            "physai-safety-sim",
            "inferlens-bench",
            "dataforge-align",
        ],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/nvidia-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-nvidia",
        "role_title": "Senior GPU Kernel / Physical AI Inference Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Anchor on H100/B200 roofline (33.0x FlashAttention HBM reduction), CBF 100% safety envelope, and serving sizing.",
        "is_seed": True,
    },
    {
        "id": "f1000-hp",
        "company": "HP",
        "f1000_rank": 19,
        "sector": "Technology · Computers & Edge Systems",
        "live_roles": 30,
        "salary_bands": 6,
        "primary_track": "JF05",
        "tracks": ["JF05", "JF11", "JF04", "JF03"],
        "focus": "Edge Agentic Runtimes, Memory Systems & Applied ML",
        "lead_repos": ["ai-platform-mesh", "inferlens-bench"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/hp-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-hp",
        "role_title": "Principal AI Platform & Edge Inference Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Highlight 41 ms p95 control-plane latency, KV-cache memory pressure sizing, and single-container Embedded Mode.",
        "is_seed": True,
    },
    {
        "id": "f1000-state-street",
        "company": "State Street Corp.",
        "f1000_rank": 278,
        "sector": "Financials · Commercial Banks",
        "live_roles": 23,
        "salary_bands": 12,
        "primary_track": "JF09",
        "tracks": ["JF09", "JF05", "JF04", "JF03", "JF12"],
        "focus": "Model Risk, Serving & Financial AI",
        "lead_repos": ["trustplane-firewall", "vericite-rag"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/state-street-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-state-street-corp",
        "role_title": "VP / Officer — AI Model Risk & Grounded Agentic Systems",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Lead with SR 11-7 style model risk controls, explicit bypass logging (41/42 probes), and citation abstention.",
        "is_seed": True,
    },
    {
        "id": "f1000-adobe",
        "company": "Adobe Systems",
        "f1000_rank": 605,
        "sector": "Technology · Computer Software",
        "live_roles": 23,
        "salary_bands": 8,
        "primary_track": "JF02",
        "tracks": ["JF02", "JF09", "JF01", "JF03", "JF12"],
        "focus": "Frontier GenAI, Safety & Governance",
        "lead_repos": ["dataforge-align", "ai-platform-mesh"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/adobe-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-adobe-systems",
        "role_title": "Senior Post-Training Alignment & GenAI Safety Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Lead with DPO data-quality sweep (+18.75 pts holdout accuracy recovery, 6x lower loss) and 24/24 release gates.",
        "is_seed": True,
    },
    {
        "id": "f1000-mastercard",
        "company": "MasterCard",
        "f1000_rank": 308,
        "sector": "Business Services · Financial Data",
        "live_roles": 20,
        "salary_bands": 3,
        "primary_track": "JF05",
        "tracks": ["JF05", "JF09", "JF03"],
        "focus": "AI Platform, Graph ML & Fraud Governance",
        "lead_repos": ["ai-platform-mesh", "trustplane-firewall", "vericite-rag"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/mastercard-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-mastercard",
        "role_title": "Lead AI Platform & Fraud Governance Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Emphasize hard per-tenant FinOps spend caps (HTTP 429), runtime prompt-injection defense, and tamper-evident receipts.",
        "is_seed": True,
    },
    {
        "id": "f1000-micron",
        "company": "Micron Technology",
        "f1000_rank": 190,
        "sector": "Technology · Semiconductors",
        "live_roles": 20,
        "salary_bands": 0,
        "primary_track": "JF07",
        "tracks": ["JF07", "JF06", "JF09", "JF04", "JF03"],
        "focus": "Silicon Design, AI Security & Agentic Fab Ops",
        "lead_repos": ["silicon-roofline-rtl", "trustplane-firewall", "inferlens-bench"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/micron-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-micron-technology",
        "role_title": "AI Accelerator Architecture & HBM Systems Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Lead with bit-exact 4x4 INT8 systolic array RTL, 7nm energy balance (11.9x SRAM reuse savings), and HBM roofline bounds.",
        "is_seed": True,
    },
    {
        "id": "f1000-mckesson",
        "company": "McKesson",
        "f1000_rank": 11,
        "sector": "Wholesalers · Health Care",
        "live_roles": 18,
        "salary_bands": 8,
        "primary_track": "JF10",
        "tracks": ["JF10", "JF05", "JF04", "JF03"],
        "focus": "Health Care AI Lab, Agentic Ops & ML Engineering",
        "lead_repos": ["clinical-audit-workbench", "ai-platform-mesh", "vericite-rag"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/mckesson-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-mckesson",
        "role_title": "Lead Clinical AI & Healthcare Platform Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Lead with HIPAA Safe Harbor PHI redaction, 21 CFR Part 11 audit exports, and grounded RAG abstention/escalation.",
        "is_seed": True,
    },
    {
        "id": "f1000-capital-one",
        "company": "Capital One Financial",
        "f1000_rank": 126,
        "sector": "Financials · Commercial Banks",
        "live_roles": 17,
        "salary_bands": 13,
        "primary_track": "JF05",
        "tracks": ["JF05", "JF04", "JF03"],
        "focus": "AI Platform, Agents & Applied ML",
        "lead_repos": ["ai-platform-mesh", "vericite-rag"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/capital-one-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-capital-one-financial",
        "role_title": "Senior / Principal GenAI Platform & Agentic Systems Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Direct match for GenAI Platform Services (Agentic Systems): 24/24 release gates, 41 ms p95 latency, SHA-256 receipts.",
        "is_seed": True,
    },
    {
        "id": "f1000-general-mills",
        "company": "General Mills",
        "f1000_rank": 171,
        "sector": "Food, Beverages & Tobacco · Food Consumer Products",
        "live_roles": 16,
        "salary_bands": 3,
        "primary_track": "JF03",
        "tracks": ["JF03", "JF04", "JF05", "JF01"],
        "focus": "Agentic Commerce, Supply-Chain ML & Model Inference",
        "lead_repos": ["ai-platform-mesh", "inferlens-bench", "vericite-rag"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/general-mills-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-general-mills",
        "role_title": "Staff Data Scientist / Agentic Commerce & Inference ML Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Lead with deterministic multi-agent routing (41 ms p95), serving-cost sizing, and citation-checked retrieval for supply-chain ML.",
        "is_seed": True,
    },
    {
        "id": "f1000-varian",
        "company": "Varian Medical Systems",
        "f1000_rank": 745,
        "sector": "Health Care · Medical Products",
        "live_roles": 14,
        "salary_bands": 11,
        "primary_track": "JF10",
        "tracks": ["JF10", "JF08", "JF02", "JF03", "JF01"],
        "focus": "Clinical/Regulated AI, Robotics & Post-Training",
        "lead_repos": ["clinical-audit-workbench", "physai-safety-sim", "dataforge-align"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/varian-medical-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-varian-medical-systems",
        "role_title": "Senior Regulated Clinical AI & Safety Verification Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Unique intersection of clinical compliance (21 CFR Part 11), deterministic CBF safety envelopes, and clean DPO alignment.",
        "is_seed": True,
    },
    {
        "id": "f1000-intel",
        "company": "Intel",
        "f1000_rank": 52,
        "sector": "Technology · Semiconductors",
        "live_roles": 13,
        "salary_bands": 0,
        "primary_track": "JF06",
        "tracks": ["JF06", "JF07", "JF08", "JF05", "JF04", "JF03"],
        "focus": "Compilers, Physical AI/Robotics & Silicon Architecture",
        "lead_repos": ["silicon-roofline-rtl", "triton-kernel-lab", "physai-safety-sim"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/intel-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-intel",
        "role_title": "AI Compiler, Accelerator Architecture & Physical AI Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Show full software-hardware co-design stack: Triton fusion, SystemVerilog INT8 systolic array, and ROS2-ready CBF sim.",
        "is_seed": True,
    },
    {
        "id": "f1000-hartford",
        "company": "Hartford Financial Services Group",
        "f1000_rank": 160,
        "sector": "Financials · Insurance: Property and Casualty (Stock)",
        "live_roles": 13,
        "salary_bands": 6,
        "primary_track": "JF09",
        "tracks": ["JF09", "JF03", "JF04", "JF05", "JF02"],
        "focus": "Model Risk Governance, Agentic Insurance & Applied AI",
        "lead_repos": ["trustplane-firewall", "vericite-rag", "ai-platform-mesh"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/hartford-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-hartford-financial-services-group",
        "role_title": "Staff AI Governance, Model Risk & Agentic Systems Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Lead with runtime prompt-injection shield (64/64 tests), abstention-first underwriting RAG, and SR 11-7 style SHA-256 Proof Receipts.",
        "is_seed": True,
    },
    {
        "id": "f1000-chubb",
        "company": "Chubb",
        "f1000_rank": 215,
        "sector": "Financials · Insurance: Property and Casualty (Stock)",
        "live_roles": 13,
        "salary_bands": 0,
        "primary_track": "JF03",
        "tracks": ["JF03", "JF04", "JF12"],
        "focus": "Underwriting & Claims AI, Agentic Systems & AI Product",
        "lead_repos": ["vericite-rag", "trustplane-firewall", "ai-platform-mesh"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/chubb-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-chubb",
        "role_title": "Lead Underwriting & Claims Grounded AI Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Lead with citation-grounded retrieval engineered to abstain and escalate rather than fabricate policy or claims details.",
        "is_seed": True,
    },
    {
        "id": "f1000-visa",
        "company": "Visa",
        "f1000_rank": 238,
        "sector": "Business Services · Financial Data Services",
        "live_roles": 13,
        "salary_bands": 0,
        "primary_track": "JF11",
        "tracks": ["JF11", "JF03", "JF01"],
        "focus": "Forward-Deployed AI, Fraud ML & Research",
        "lead_repos": ["ai-platform-mesh", "trustplane-firewall", "inferlens-bench"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/visa-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-visa",
        "role_title": "Director / Principal Forward-Deployed AI & Fraud ML Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Anchor on single-container pilot control plane (41 ms p95 routing, per-tenant budget caps), payments firewall, and low-latency sizing.",
        "is_seed": True,
    },
    {
        "id": "f1000-coca-cola",
        "company": "Coca-Cola",
        "f1000_rank": 63,
        "sector": "Food, Beverages & Tobacco · Beverages",
        "live_roles": 12,
        "salary_bands": 0,
        "primary_track": "JF03",
        "tracks": ["JF03"],
        "focus": "Supply-Chain Data Science, AI Solutions & Applied ML",
        "lead_repos": ["ai-platform-mesh", "vericite-rag"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/coca-cola-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-coca-cola",
        "role_title": "Senior Manager / Lead Supply-Chain & Applied ML Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Emphasize multi-tenant FinOps spend caps (HTTP 429), 24/24 deterministic release gates, and citation-verified supply-chain RAG.",
        "is_seed": True,
    },
    {
        "id": "f1000-merck",
        "company": "Merck",
        "f1000_rank": 71,
        "sector": "Health Care · Pharmaceuticals",
        "live_roles": 12,
        "salary_bands": 0,
        "primary_track": "JF10",
        "tracks": ["JF10", "JF11", "JF04", "JF03", "JF01"],
        "focus": "Forward-Deployed Agentic Products & Pharma AI",
        "lead_repos": ["clinical-audit-workbench", "ai-platform-mesh", "vericite-rag"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/merck-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-merck",
        "role_title": "Forward-Deployed Pharma AI & Regulated RAG Architect",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Pair 30-day pilot studio (3-role human sign-off) with HIPAA/21 CFR Part 11 audit trails and citation-enforced RAG.",
        "is_seed": True,
    },
    {
        "id": "f1000-pall",
        "company": "Pall",
        "f1000_rank": 796,
        "sector": "Industrials · Industrial Machinery",
        "live_roles": 12,
        "salary_bands": 8,
        "primary_track": "JF05",
        "tracks": ["JF05", "JF10", "JF09", "JF11", "JF03", "JF01"],
        "focus": "AI Platform, Computational Bio/Protein Design & AI Security",
        "lead_repos": ["clinical-audit-workbench", "ai-platform-mesh", "trustplane-firewall"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/pall-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-pall",
        "role_title": "Staff AI Platform, Regulated Bio-AI & Security Architect",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Lead with HIPAA Safe Harbor & 21 CFR Part 11 tamper-evident audit exports, 24/24 release gates, and runtime prompt-injection defense.",
        "is_seed": True,
    },
    {
        "id": "f1000-equinix",
        "company": "Equinix",
        "f1000_rank": 884,
        "sector": "Telecommunications · Telecommunications",
        "live_roles": 12,
        "salary_bands": 0,
        "primary_track": "JF05",
        "tracks": ["JF05", "JF09", "JF02", "JF03"],
        "focus": "AI Infrastructure, Trust & Eval, and AI Security",
        "lead_repos": ["inferlens-bench", "trustplane-firewall", "ai-platform-mesh", "dataforge-align"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/equinix-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-equinix",
        "role_title": "Staff AI Infrastructure & Principal AI Security Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Anchor on multi-region LLM serving rooflines (inferlens-bench), 41/42 adversarial firewall blocks, and DPO alignment/eval sweeps.",
        "is_seed": True,
    },
    {
        "id": "f1000-honeywell",
        "company": "Honeywell International",
        "f1000_rank": 74,
        "sector": "Industrials · Electronics, Electrical Equip.",
        "live_roles": 11,
        "salary_bands": 0,
        "primary_track": "JF05",
        "tracks": ["JF05", "JF04", "JF03"],
        "focus": "Industrial Agentic AI Platform, Embedded ML & Ops",
        "lead_repos": ["ai-platform-mesh", "physai-safety-sim", "inferlens-bench"],
        "brief_url": f"{F1000_BRIEF_BLOB_BASE}/honeywell-brief.md",
        "outreach_url": f"{F1000_PAGES_BASE}/target-briefs.html#outreach-honeywell-international",
        "role_title": "Senior Industrial AI Platform & Agentic Systems Engineer",
        "stage": "Target",
        "contact": "",
        "interview_date": "",
        "comp_offer": "",
        "notes": "Pair multi-agent control plane (24/24 gates, SHA-256 receipts) with deterministic CBF safety verification and edge-to-cloud sizing.",
        "is_seed": True,
    },
]


def build_track_options() -> list[dict[str, str]]:
    return [{"id": str(t["id"]), "title": str(t["title"])} for t in TRACKS]


def render_html() -> str:
    seed_json = json.dumps(SEED_APPLICATIONS, ensure_ascii=False).replace("</", "<\\/")
    tracks_json = json.dumps(build_track_options(), ensure_ascii=False).replace("</", "<\\/")
    repos_json = json.dumps(ALL_NINE_PROOF_REPOS, ensure_ascii=False).replace("</", "<\\/")
    stages_json = json.dumps(PIPELINE_STAGES, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Application &amp; Outreach Pipeline Tracker · Signal Desk</title>
<style>
  :root {{
    --paper: #f3ede2;
    --paper-card: #faf6ee;
    --paper-deep: #ebe2d2;
    --ink: #1f1b18;
    --ink-muted: #5a5149;
    --rule: #d6cbb9;
    --rust: #9a4a22;
    --rust-dark: #783717;
    --rust-tint: #f4e6dc;
    --ochre: #8a5a19;
    --ochre-tint: #f5ebd8;
    --slate: #4a453f;
    --slate-tint: #e8e2d8;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font: 14.5px/1.5 Georgia, "Times New Roman", serif;
  }}
  a {{ color: var(--rust-dark); }}
  a:hover {{ color: var(--rust); }}

  .topbar {{
    max-width: 1380px;
    margin: 0 auto;
    padding: 20px 20px 14px;
    border-bottom: 2px solid var(--ink);
  }}
  .eyebrow {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--rust);
    margin-bottom: 6px;
  }}
  .topbar h1 {{
    margin: 0 0 6px;
    font-size: clamp(24px, 3vw, 34px);
    line-height: 1.15;
  }}
  .topbar p {{
    margin: 0 0 12px;
    color: var(--ink-muted);
    max-width: 900px;
  }}
  .nav-links {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    font: 600 12.5px/1.2 system-ui, -apple-system, sans-serif;
  }}
  .nav-links a {{
    color: var(--ink);
    text-decoration: none;
    border: 1px solid var(--rule);
    background: var(--paper-card);
    padding: 6px 10px;
  }}
  .nav-links a:hover {{ border-color: var(--rust); color: var(--rust); }}
  .nav-links a.active-nav {{
    background: var(--rust-tint);
    border-color: var(--rust);
    color: var(--rust-dark);
  }}

  .shell {{
    max-width: 1380px;
    margin: 0 auto;
    padding: 18px 20px 40px;
  }}

  .kpi-strip {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(128px, 1fr));
    gap: 10px;
    margin-bottom: 18px;
  }}
  .kpi-card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--ink);
    padding: 10px 12px;
    cursor: pointer;
    transition: border-color 0.15s ease;
  }}
  .kpi-card:hover {{ border-top-color: var(--rust); }}
  .kpi-card.active-stage {{
    background: var(--rust-tint);
    border-color: var(--rust);
    border-top-color: var(--rust-dark);
  }}
  .kpi-label {{
    font: 700 10.5px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--ink-muted);
  }}
  .kpi-value {{
    font: 700 22px/1.2 Georgia, "Times New Roman", serif;
    color: var(--ink);
    margin-top: 4px;
  }}
  .kpi-sub {{
    font: 11px/1.25 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
    margin-top: 2px;
  }}

  .toolbar {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--rust);
    padding: 14px 16px;
    margin-bottom: 18px;
  }}
  .toolbar-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: flex-end;
    justify-content: space-between;
  }}
  .filters {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    flex: 1 1 100%;
    min-width: 0;
    max-width: 100%;
  }}
  .filter-field {{
    display: flex;
    flex-direction: column;
    min-width: 0;
    max-width: 100%;
    flex: 1 1 160px;
  }}
  .filter-field label {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--ink-muted);
    margin-bottom: 4px;
  }}
  .filter-field input,
  .filter-field select {{
    width: 100%;
    max-width: 100%;
    min-width: 0;
    padding: 7px 9px;
    border: 1px solid var(--rule);
    background: #fff;
    color: var(--ink);
    font: 13px/1.35 system-ui, -apple-system, sans-serif;
  }}

  .actions-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }}
  .btn {{
    font: 600 12.5px/1 system-ui, -apple-system, sans-serif;
    padding: 8px 12px;
    border: 1px solid var(--ink);
    background: var(--paper);
    color: var(--ink);
    cursor: pointer;
    text-decoration: none;
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }}
  .btn:hover {{ border-color: var(--rust); color: var(--rust-dark); }}
  .btn.primary {{
    background: var(--rust);
    border-color: var(--rust);
    color: #fff;
  }}
  .btn.primary:hover {{
    background: var(--rust-dark);
    border-color: var(--rust-dark);
    color: #fff;
  }}
  .btn.subtle {{
    border-color: var(--rule);
    background: var(--paper-card);
    color: var(--ink-muted);
  }}
  .btn.subtle:hover {{ border-color: var(--rust); color: var(--rust-dark); }}
  .btn.small {{
    padding: 5px 8px;
    font-size: 11.5px;
  }}

  .status-banner {{
    margin-top: 10px;
    padding: 7px 10px;
    background: var(--rust-tint);
    border: 1px solid var(--rule);
    font: 12px/1.35 ui-monospace, SFMono-Regular, Menlo, monospace;
    color: var(--rust-dark);
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
  }}

  .add-drawer {{
    background: var(--paper-card);
    border: 1px solid var(--rust);
    padding: 16px;
    margin-bottom: 18px;
    display: none;
  }}
  .add-drawer.open {{ display: block; }}
  .add-drawer h2 {{
    margin: 0 0 12px;
    font: 700 13.5px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--rust-dark);
  }}
  .form-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(210px, 100%), 1fr));
    gap: 10px;
  }}
  .form-field {{
    display: flex;
    flex-direction: column;
    min-width: 0;
    max-width: 100%;
  }}
  .form-field.full {{ grid-column: 1 / -1; }}
  .form-field label {{
    font: 600 12px/1.3 system-ui, -apple-system, sans-serif;
    color: var(--ink);
    margin-bottom: 4px;
  }}
  .form-field input,
  .form-field select,
  .form-field textarea {{
    width: 100%;
    max-width: 100%;
    min-width: 0;
    padding: 7px 9px;
    border: 1px solid var(--rule);
    background: #fff;
    color: var(--ink);
    font: 13px/1.4 system-ui, -apple-system, sans-serif;
  }}
  .form-field textarea {{ min-height: 64px; resize: vertical; }}
  .repo-checks {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding: 8px;
    background: var(--paper);
    border: 1px solid var(--rule);
  }}
  .repo-checks label {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    margin: 0;
    font: 600 11.5px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    cursor: pointer;
  }}

  .cards-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(410px, 100%), 1fr));
    gap: 16px;
  }}
  @media (max-width: 520px) {{
    .cards-grid {{ grid-template-columns: minmax(0, 1fr); }}
    .stage-bar {{ grid-template-columns: minmax(0, 1fr); }}
  }}

  .app-card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--ink);
    padding: 15px 16px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    min-width: 0;
    max-width: 100%;
  }}
  .app-card[data-stage="Outreach Sent"],
  .app-card[data-stage="Applied"] {{
    border-top-color: var(--ochre);
  }}
  .app-card[data-stage="Screen"],
  .app-card[data-stage="Onsite"],
  .app-card[data-stage="Offer"] {{
    border-top-color: var(--rust);
  }}
  .app-card[data-stage="Closed"] {{
    border-top-color: var(--slate);
    opacity: 0.86;
  }}

  .card-head {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
    border-bottom: 1px solid var(--rule);
    padding-bottom: 9px;
  }}
  .company-meta {{
    font: 700 10.5px/1.25 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--ink-muted);
  }}
  .card-head h3 {{
    margin: 2px 0 3px;
    font-size: 19px;
    line-height: 1.2;
    color: var(--ink);
  }}
  .focus-line {{
    font: 12.5px/1.35 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
  }}
  .role-count-box {{
    text-align: right;
    flex-shrink: 0;
    background: var(--paper);
    border: 1px solid var(--rule);
    padding: 5px 8px;
  }}
  .role-count-num {{
    font: 700 17px/1.1 Georgia, "Times New Roman", serif;
    color: var(--rust-dark);
  }}
  .role-count-lbl {{
    font: 700 9.5px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
    color: var(--ink-muted);
  }}

  .pill-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }}
  .pill {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    padding: 3px 7px;
    border: 1px solid var(--rule);
    background: var(--paper);
    color: var(--ink);
    text-decoration: none;
  }}
  .pill.track-primary {{
    background: var(--rust-tint);
    border-color: var(--rust);
    color: var(--rust-dark);
  }}
  .pill.repo-pill {{
    background: #fff;
    border-color: var(--rule);
    color: var(--ink);
  }}
  .pill.repo-pill:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
  }}
  .pill.stage-badge {{
    background: var(--paper-deep);
    border-color: var(--ink);
    color: var(--ink);
  }}

  .stage-bar {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }}
  .inline-field {{
    display: flex;
    flex-direction: column;
    min-width: 0;
    max-width: 100%;
  }}
  .inline-field label {{
    font: 700 10px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--ink-muted);
    margin-bottom: 3px;
  }}
  .inline-field input,
  .inline-field select,
  .inline-field textarea {{
    width: 100%;
    max-width: 100%;
    min-width: 0;
    padding: 6px 8px;
    border: 1px solid var(--rule);
    background: #fff;
    color: var(--ink);
    font: 12.5px/1.35 system-ui, -apple-system, sans-serif;
  }}
  .inline-field textarea {{
    min-height: 54px;
    resize: vertical;
  }}

  .card-links {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    padding-top: 6px;
    border-top: 1px dashed var(--rule);
    align-items: center;
    justify-content: space-between;
  }}
  .card-links-left {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }}

  .empty-state {{
    background: var(--paper-card);
    border: 1px dashed var(--rust);
    padding: 28px 20px;
    text-align: center;
    color: var(--ink-muted);
    display: none;
  }}

  .footer-boundary {{
    margin-top: 28px;
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-left: 4px solid var(--rust);
    padding: 16px 18px;
  }}
  .footer-boundary h2 {{
    margin: 0 0 8px;
    font: 700 13px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--rust-dark);
  }}
  .footer-boundary ul {{
    margin: 0;
    padding-left: 18px;
    font: 13px/1.5 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
  }}
  .footer-boundary li {{ margin-bottom: 5px; }}
  .footer-boundary strong {{ color: var(--ink); }}

  @media print {{
    body {{ background: #fff; }}
    .toolbar, .add-drawer, .nav-links, .btn-delete {{ display: none !important; }}
    .cards-grid {{ grid-template-columns: 1fr 1fr; gap: 10px; }}
    .app-card {{ break-inside: avoid; }}
  }}
</style>
</head>
<body>
  <header class="topbar">
    <div class="eyebrow">Signal Desk · Career Command Center · Zero-CDN Local-First Pipeline</div>
    <h1>Application &amp; Outreach Pipeline Tracker</h1>
    <p>
      Pre-seeded with all 20 flagship Fortune 1000 target enterprises (422 live AI roles across all 9 public proof repos).
      Update pipeline stages, log hiring-manager outreach, track interview dates and offers, add custom targets, and export/import JSON or CSV — stored locally in your browser.
    </p>
    <nav class="nav-links" aria-label="Career Kit Navigation">
      <a href="../index.html">← Portfolio Hub</a>
      <a href="index.html">17-Track Career Kit</a>
      <a href="apply.html">Ready-to-Apply Packs</a>
      <a href="resume-builder.html">1-Page Resume Builder</a>
      <a href="tracker.html" class="active-nav">Application Tracker</a>
      <a href="{F1000_PAGES_BASE}/target-briefs.html" target="_blank" rel="noopener noreferrer">F1000 Target Briefs (20) ↗</a>
      <a href="https://mehtama1234.github.io/all-market-ai-jobs/interviews.html" target="_blank" rel="noopener noreferrer">12-Track Interview Packs ↗</a>
    </nav>
  </header>

  <main class="shell">
    <section class="kpi-strip" id="kpiStrip" aria-label="Pipeline Stage Summary"></section>

    <section class="toolbar" aria-label="Filter and Data Controls">
      <div class="toolbar-row">
        <div class="filters">
          <div class="filter-field">
            <label for="searchInput">Search</label>
            <input id="searchInput" type="search" placeholder="Company, role, repo, notes...">
          </div>
          <div class="filter-field">
            <label for="stageFilter">Pipeline Stage</label>
            <select id="stageFilter">
              <option value="ALL">All Stages</option>
            </select>
          </div>
          <div class="filter-field">
            <label for="trackFilter">Track (JF01–NE05)</label>
            <select id="trackFilter">
              <option value="ALL">All 17 Tracks</option>
            </select>
          </div>
          <div class="filter-field">
            <label for="repoFilter">Lead Proof Repo</label>
            <select id="repoFilter">
              <option value="ALL">All 9 Proof Repos</option>
            </select>
          </div>
        </div>
        <div class="actions-row">
          <button type="button" class="btn primary" id="toggleAddBtn">+ Add Target</button>
          <button type="button" class="btn" id="exportJsonBtn">Export JSON</button>
          <button type="button" class="btn" id="exportCsvBtn">Export CSV</button>
          <button type="button" class="btn" id="importBtn">Import JSON/CSV</button>
          <input type="file" id="importFileInput" accept=".json,.csv,application/json,text/csv" hidden>
          <button type="button" class="btn subtle" id="resetSeedBtn">Reset 20 Flagships</button>
        </div>
      </div>
      <div class="status-banner" id="statusBanner">
        <span id="statusText">Loaded 20 flagship Fortune 1000 targets. All edits persist automatically in localStorage.</span>
        <span id="visibleCountText">Showing 20 of 20 targets</span>
      </div>
    </section>

    <section class="add-drawer" id="addDrawer" aria-label="Add New Target Application">
      <h2>Add Custom Target Application</h2>
      <form id="addForm">
        <div class="form-grid">
          <div class="form-field">
            <label for="newCompany">Company *</label>
            <input id="newCompany" required placeholder="e.g. Anthropic, Databricks, Siemens">
          </div>
          <div class="form-field">
            <label for="newRole">Target Role Title *</label>
            <input id="newRole" required placeholder="e.g. Staff AI Platform Engineer">
          </div>
          <div class="form-field">
            <label for="newTrack">Primary Track</label>
            <select id="newTrack"></select>
          </div>
          <div class="form-field">
            <label for="newStage">Initial Stage</label>
            <select id="newStage"></select>
          </div>
          <div class="form-field">
            <label for="newSector">Sector / Segment</label>
            <input id="newSector" placeholder="e.g. AI Lab, Enterprise SaaS, Defense">
          </div>
          <div class="form-field">
            <label for="newLiveRoles">Open Roles Count</label>
            <input id="newLiveRoles" type="number" min="0" value="1">
          </div>
          <div class="form-field">
            <label for="newContact">Hiring Manager / Contact</label>
            <input id="newContact" placeholder="Name, title, or LinkedIn handle">
          </div>
          <div class="form-field">
            <label for="newInterviewDate">Next Interview / Follow-Up Date</label>
            <input id="newInterviewDate" type="date">
          </div>
          <div class="form-field">
            <label for="newComp">Comp / Offer Notes</label>
            <input id="newComp" placeholder="e.g. $225k-$260k base + equity">
          </div>
          <div class="form-field">
            <label for="newBriefUrl">Job Posting / Brief URL</label>
            <input id="newBriefUrl" type="url" placeholder="https://...">
          </div>
          <div class="form-field full">
            <label>Lead Proof Repos (Select Relevant Systems)</label>
            <div class="repo-checks" id="newRepoChecks"></div>
          </div>
          <div class="form-field full">
            <label for="newNotes">Outreach / Interview Notes</label>
            <textarea id="newNotes" placeholder="Key proof points, referral status, technical loop focus..."></textarea>
          </div>
        </div>
        <div class="actions-row" style="margin-top: 12px;">
          <button type="submit" class="btn primary">Save Target to Pipeline</button>
          <button type="button" class="btn subtle" id="cancelAddBtn">Cancel</button>
        </div>
      </form>
    </section>

    <section class="cards-grid" id="cardsGrid" aria-label="Tracked Applications"></section>
    <div class="empty-state" id="emptyState">
      No tracked applications match the current filters. Clear a filter or click <strong>+ Add Target</strong> to create a new entry.
    </div>

    <footer class="footer-boundary">
      <h2>What This Does Not Show</h2>
      <ul>
        <li><strong>Local browser state only:</strong> Pipeline edits, interview dates, notes, and custom entries are saved exclusively in your browser's <code>localStorage</code> with zero backend server, zero cloud sync, and zero third-party analytics. Export JSON or CSV to back up or transfer your pipeline across machines.</li>
        <li><strong>Public census snapshot, not private ATS feeds:</strong> Pre-seeded Fortune 1000 role counts (422 roles across the 20 flagship targets) reflect publicly observable requisitions captured in the empirical census snapshot, excluding confidential executive searches, internal-only transfers, or real-time requisition closures.</li>
        <li><strong>User-entered comp &amp; offer tracking:</strong> Compensation and offer fields are personal working notes entered by you and do not represent verified employer offers or binding compensation benchmarks.</li>
      </ul>
    </footer>
  </main>

<script>
(() => {{
  const STORAGE_KEY = "signal_desk_application_pipeline_v1";
  const GITHUB_OWNER = "{GITHUB_OWNER}";
  const STAGES = {stages_json};
  const TRACK_OPTIONS = {tracks_json};
  const ALL_REPOS = {repos_json};
  const SEED_APPS = {seed_json};

  const trackTitleById = Object.fromEntries(TRACK_OPTIONS.map(t => [t.id, t.title]));

  const elKpiStrip = document.getElementById("kpiStrip");
  const elCardsGrid = document.getElementById("cardsGrid");
  const elEmptyState = document.getElementById("emptyState");
  const elSearch = document.getElementById("searchInput");
  const elStageFilter = document.getElementById("stageFilter");
  const elTrackFilter = document.getElementById("trackFilter");
  const elRepoFilter = document.getElementById("repoFilter");
  const elStatusText = document.getElementById("statusText");
  const elVisibleCount = document.getElementById("visibleCountText");
  const elAddDrawer = document.getElementById("addDrawer");
  const elAddForm = document.getElementById("addForm");
  const elNewTrack = document.getElementById("newTrack");
  const elNewStage = document.getElementById("newStage");
  const elNewRepoChecks = document.getElementById("newRepoChecks");
  const elImportInput = document.getElementById("importFileInput");

  function cloneSeed() {{
    return JSON.parse(JSON.stringify(SEED_APPS));
  }}

  function loadApps() {{
    try {{
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return cloneSeed();
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed) || parsed.length === 0) return cloneSeed();
      return parsed;
    }} catch (_err) {{
      return cloneSeed();
    }}
  }}

  let apps = loadApps();

  function saveApps(msg) {{
    try {{
      localStorage.setItem(STORAGE_KEY, JSON.stringify(apps));
    }} catch (_err) {{
      // Ignore storage quota errors in restricted contexts.
    }}
    if (msg) elStatusText.textContent = msg;
  }}

  function escHtml(val) {{
    return String(val == null ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }}

  function populateStaticControls() {{
    STAGES.forEach(st => {{
      const opt1 = document.createElement("option");
      opt1.value = st;
      opt1.textContent = st;
      elStageFilter.appendChild(opt1);

      const opt2 = document.createElement("option");
      opt2.value = st;
      opt2.textContent = st;
      elNewStage.appendChild(opt2);
    }});

    TRACK_OPTIONS.forEach(tr => {{
      const opt1 = document.createElement("option");
      opt1.value = tr.id;
      opt1.textContent = `${{tr.id}} · ${{tr.title}}`;
      elTrackFilter.appendChild(opt1);

      const opt2 = document.createElement("option");
      opt2.value = tr.id;
      opt2.textContent = `${{tr.id}} · ${{tr.title}}`;
      elNewTrack.appendChild(opt2);
    }});

    ALL_REPOS.forEach(repo => {{
      const opt = document.createElement("option");
      opt.value = repo;
      opt.textContent = repo;
      elRepoFilter.appendChild(opt);

      const lbl = document.createElement("label");
      lbl.innerHTML = `<input type="checkbox" name="leadRepos" value="${{escHtml(repo)}}"> ${{escHtml(repo)}}`;
      elNewRepoChecks.appendChild(lbl);
    }});
  }}

  function renderKpis() {{
    const activeStage = elStageFilter.value;
    const totalRoles = apps.reduce((sum, a) => sum + (Number(a.live_roles) || 0), 0);
    const counts = Object.fromEntries(STAGES.map(s => [s, 0]));
    apps.forEach(a => {{
      if (counts[a.stage] !== undefined) counts[a.stage] += 1;
    }});

    const tiles = [
      {{ key: "ALL", label: "Total Tracked", value: apps.length, sub: `${{totalRoles}} live roles` }},
      ...STAGES.map(st => ({{
        key: st,
        label: st,
        value: counts[st] || 0,
        sub: st === "Offer" ? "Active offers" : (st === "Onsite" ? "Final loops" : "Pipeline stage"),
      }})),
    ];

    elKpiStrip.innerHTML = tiles.map(t => `
      <div class="kpi-card ${{activeStage === t.key ? "active-stage" : ""}}" data-kpi-stage="${{escHtml(t.key)}}" role="button" tabindex="0">
        <div class="kpi-label">${{escHtml(t.label)}}</div>
        <div class="kpi-value">${{t.value}}</div>
        <div class="kpi-sub">${{escHtml(t.sub)}}</div>
      </div>
    `).join("");

    elKpiStrip.querySelectorAll("[data-kpi-stage]").forEach(tile => {{
      const applyStage = () => {{
        elStageFilter.value = tile.getAttribute("data-kpi-stage") || "ALL";
        render();
      }};
      tile.addEventListener("click", applyStage);
      tile.addEventListener("keydown", ev => {{
        if (ev.key === "Enter" || ev.key === " ") {{
          ev.preventDefault();
          applyStage();
        }}
      }});
    }});
  }}

  function matchesFilters(app) {{
    const stageVal = elStageFilter.value;
    if (stageVal !== "ALL" && app.stage !== stageVal) return false;

    const trackVal = elTrackFilter.value;
    if (trackVal !== "ALL") {{
      const allTracks = [app.primary_track, ...(Array.isArray(app.tracks) ? app.tracks : [])];
      if (!allTracks.includes(trackVal)) return false;
    }}

    const repoVal = elRepoFilter.value;
    if (repoVal !== "ALL") {{
      const repos = Array.isArray(app.lead_repos) ? app.lead_repos : [];
      if (!repos.includes(repoVal)) return false;
    }}

    const q = elSearch.value.trim().toLowerCase();
    if (q) {{
      const hay = [
        app.company,
        app.sector,
        app.focus,
        app.role_title,
        app.primary_track,
        ...(app.tracks || []),
        ...(app.lead_repos || []),
        app.contact,
        app.comp_offer,
        app.notes,
      ].join(" ").toLowerCase();
      if (!hay.includes(q)) return false;
    }}

    return true;
  }}

  function renderCards() {{
    const filtered = apps.filter(matchesFilters);
    elVisibleCount.textContent = `Showing ${{filtered.length}} of ${{apps.length}} targets`;

    if (filtered.length === 0) {{
      elCardsGrid.innerHTML = "";
      elEmptyState.style.display = "block";
      return;
    }}
    elEmptyState.style.display = "none";

    elCardsGrid.innerHTML = filtered.map(app => {{
      const rankTag = app.f1000_rank ? `F1000 #${{app.f1000_rank}} · ` : "Custom Target · ";
      const tracks = Array.isArray(app.tracks) && app.tracks.length ? app.tracks : [app.primary_track].filter(Boolean);
      const repos = Array.isArray(app.lead_repos) ? app.lead_repos : [];
      const stageOpts = STAGES.map(s => `<option value="${{escHtml(s)}}"${{app.stage === s ? " selected" : ""}}>${{escHtml(s)}}</option>`).join("");
      const primaryTrackLower = (app.primary_track || "jf05").toLowerCase();

      return `
        <article class="app-card" data-id="${{escHtml(app.id)}}" data-stage="${{escHtml(app.stage)}}">
          <div class="card-head">
            <div>
              <div class="company-meta">${{escHtml(rankTag + (app.sector || "Enterprise AI"))}}</div>
              <h3>${{escHtml(app.company)}}</h3>
              <div class="focus-line">${{escHtml(app.focus || trackTitleById[app.primary_track] || "AI Engineering Target")}}</div>
            </div>
            <div class="role-count-box">
              <div class="role-count-num">${{Number(app.live_roles) || 0}}</div>
              <div class="role-count-lbl">Live Roles</div>
            </div>
          </div>

          <div class="pill-row" aria-label="Tracks and Lead Proof Repos">
            <span class="pill track-primary" title="${{escHtml(trackTitleById[app.primary_track] || "")}}">${{escHtml(app.primary_track || "JF05")}}</span>
            ${{tracks.filter(t => t !== app.primary_track).slice(0, 3).map(t => `<span class="pill">${{escHtml(t)}}</span>`).join("")}}
            ${{repos.map(r => `<a class="pill repo-pill" href="${{GITHUB_OWNER}}/${{escHtml(r)}}" target="_blank" rel="noopener noreferrer">${{escHtml(r)}} ↗</a>`).join("")}}
          </div>

          <div class="stage-bar">
            <div class="inline-field">
              <label>Pipeline Stage</label>
              <select data-field="stage">${{stageOpts}}</select>
            </div>
            <div class="inline-field">
              <label>Next Interview / Follow-Up</label>
              <input type="date" data-field="interview_date" value="${{escHtml(app.interview_date || "")}}">
            </div>
          </div>

          <div class="inline-field">
            <label>Target Role Title</label>
            <input type="text" data-field="role_title" value="${{escHtml(app.role_title || "")}}" placeholder="Role title...">
          </div>

          <div class="stage-bar">
            <div class="inline-field">
              <label>Hiring Manager / Contact</label>
              <input type="text" data-field="contact" value="${{escHtml(app.contact || "")}}" placeholder="Name or referral...">
            </div>
            <div class="inline-field">
              <label>Comp / Offer Notes</label>
              <input type="text" data-field="comp_offer" value="${{escHtml(app.comp_offer || "")}}" placeholder="e.g. $240k base + RSU">
            </div>
          </div>

          <div class="inline-field">
            <label>Outreach &amp; Interview Notes</label>
            <textarea data-field="notes" placeholder="Log outreach date, screen feedback, technical prep...">${{escHtml(app.notes || "")}}</textarea>
          </div>

          <div class="card-links">
            <div class="card-links-left">
              ${{app.brief_url ? `<a class="btn small" href="${{escHtml(app.brief_url)}}" target="_blank" rel="noopener noreferrer">F1000 Brief ↗</a>` : ""}}
              ${{app.outreach_url ? `<a class="btn small primary" href="${{escHtml(app.outreach_url)}}" target="_blank" rel="noopener noreferrer">Outreach Packet ↗</a>` : ""}}
              <a class="btn small subtle" href="apply-packs/${{escHtml(primaryTrackLower)}}_apply_pack.md">Track Pack</a>
              <a class="btn small subtle" href="resume-builder.html">Resume</a>
            </div>
            ${{!app.is_seed ? `<button type="button" class="btn small subtle btn-delete" data-delete-id="${{escHtml(app.id)}}">Remove</button>` : ""}}
          </div>
        </article>
      `;
    }}).join("");

    elCardsGrid.querySelectorAll(".app-card").forEach(card => {{
      const id = card.getAttribute("data-id");
      const record = apps.find(a => a.id === id);
      if (!record) return;

      card.querySelectorAll("[data-field]").forEach(ctrl => {{
        const field = ctrl.getAttribute("data-field");
        const handler = () => {{
          record[field] = ctrl.value;
          if (field === "stage") {{
            card.setAttribute("data-stage", ctrl.value);
            saveApps(`Updated ${{record.company}} stage → ${{ctrl.value}}.`);
            renderKpis();
            if (elStageFilter.value !== "ALL" && elStageFilter.value !== ctrl.value) {{
              renderCards();
            }}
          }} else {{
            saveApps(`Saved ${{record.company}} (${{field.replace("_", " ")}}).`);
          }}
        }};
        ctrl.addEventListener(ctrl.tagName === "SELECT" || ctrl.type === "date" ? "change" : "input", handler);
      }});

      const delBtn = card.querySelector("[data-delete-id]");
      if (delBtn) {{
        delBtn.addEventListener("click", () => {{
          apps = apps.filter(a => a.id !== id);
          saveApps(`Removed ${{record.company}} from pipeline.`);
          render();
        }});
      }}
    }});
  }}

  function render() {{
    renderKpis();
    renderCards();
  }}

  function downloadFile(filename, content, mimeType) {{
    const blob = new Blob([content], {{ type: mimeType }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }}

  function csvCell(val) {{
    const s = String(val == null ? "" : val);
    if (/[",\\n\\r]/.test(s)) {{
      return '"' + s.replace(/"/g, '""') + '"';
    }}
    return s;
  }}

  function exportCsv() {{
    const headers = [
      "id", "company", "f1000_rank", "sector", "live_roles", "primary_track",
      "tracks", "lead_repos", "role_title", "stage", "contact",
      "interview_date", "comp_offer", "notes", "brief_url", "outreach_url"
    ];
    const lines = [headers.join(",")];
    apps.forEach(a => {{
      const row = [
        a.id || "",
        a.company || "",
        a.f1000_rank || "",
        a.sector || "",
        a.live_roles ?? 0,
        a.primary_track || "",
        (a.tracks || []).join(";"),
        (a.lead_repos || []).join(";"),
        a.role_title || "",
        a.stage || "Target",
        a.contact || "",
        a.interview_date || "",
        a.comp_offer || "",
        a.notes || "",
        a.brief_url || "",
        a.outreach_url || "",
      ];
      lines.push(row.map(csvCell).join(","));
    }});
    downloadFile("signal-desk-application-pipeline.csv", lines.join("\\n") + "\\n", "text/csv;charset=utf-8");
    elStatusText.textContent = `Exported ${{apps.length}} targets to signal-desk-application-pipeline.csv.`;
  }}

  function parseCsv(text) {{
    const rows = [];
    let row = [];
    let cell = "";
    let inQuotes = false;
    for (let i = 0; i < text.length; i++) {{
      const ch = text[i];
      if (inQuotes) {{
        if (ch === '"' && text[i + 1] === '"') {{
          cell += '"';
          i++;
        }} else if (ch === '"') {{
          inQuotes = false;
        }} else {{
          cell += ch;
        }}
      }} else {{
        if (ch === '"') {{
          inQuotes = true;
        }} else if (ch === ",") {{
          row.push(cell);
          cell = "";
        }} else if (ch === "\\n" || ch === "\\r") {{
          if (ch === "\\r" && text[i + 1] === "\\n") i++;
          row.push(cell);
          if (row.some(c => c.trim() !== "")) rows.push(row);
          row = [];
          cell = "";
        }} else {{
          cell += ch;
        }}
      }}
    }}
    row.push(cell);
    if (row.some(c => c.trim() !== "")) rows.push(row);
    if (rows.length < 2) return [];
    const header = rows[0].map(h => h.trim());
    return rows.slice(1).map((r, idx) => {{
      const obj = {{}};
      header.forEach((h, i) => {{ obj[h] = (r[i] || "").trim(); }});
      return {{
        id: obj.id || `import-${{Date.now()}}-${{idx}}`,
        company: obj.company || "Imported Target",
        f1000_rank: obj.f1000_rank ? Number(obj.f1000_rank) : null,
        sector: obj.sector || "Enterprise AI",
        live_roles: Number(obj.live_roles) || 0,
        primary_track: obj.primary_track || "JF05",
        tracks: obj.tracks ? obj.tracks.split(";").map(s => s.trim()).filter(Boolean) : [obj.primary_track || "JF05"],
        lead_repos: obj.lead_repos ? obj.lead_repos.split(";").map(s => s.trim()).filter(Boolean) : [],
        role_title: obj.role_title || "",
        stage: STAGES.includes(obj.stage) ? obj.stage : "Target",
        contact: obj.contact || "",
        interview_date: obj.interview_date || "",
        comp_offer: obj.comp_offer || "",
        notes: obj.notes || "",
        brief_url: obj.brief_url || "",
        outreach_url: obj.outreach_url || "",
        is_seed: Boolean(obj.id && obj.id.startsWith("f1000-")),
      }};
    }});
  }}

  document.getElementById("toggleAddBtn").addEventListener("click", () => {{
    elAddDrawer.classList.toggle("open");
    if (elAddDrawer.classList.contains("open")) {{
      document.getElementById("newCompany").focus();
    }}
  }});

  document.getElementById("cancelAddBtn").addEventListener("click", () => {{
    elAddDrawer.classList.remove("open");
  }});

  elAddForm.addEventListener("submit", ev => {{
    ev.preventDefault();
    const company = document.getElementById("newCompany").value.trim();
    const roleTitle = document.getElementById("newRole").value.trim();
    if (!company || !roleTitle) return;
    const primaryTrack = elNewTrack.value || "JF05";
    const selectedRepos = Array.from(elNewRepoChecks.querySelectorAll('input[type="checkbox"]:checked')).map(cb => cb.value);

    const entry = {{
      id: `custom-${{Date.now()}}`,
      company,
      f1000_rank: null,
      sector: document.getElementById("newSector").value.trim() || "Custom Target",
      live_roles: Number(document.getElementById("newLiveRoles").value) || 1,
      salary_bands: 0,
      primary_track: primaryTrack,
      tracks: [primaryTrack],
      focus: trackTitleById[primaryTrack] || "AI Engineering",
      lead_repos: selectedRepos.length ? selectedRepos : ["ai-platform-mesh"],
      brief_url: document.getElementById("newBriefUrl").value.trim(),
      outreach_url: "",
      role_title: roleTitle,
      stage: elNewStage.value || "Target",
      contact: document.getElementById("newContact").value.trim(),
      interview_date: document.getElementById("newInterviewDate").value,
      comp_offer: document.getElementById("newComp").value.trim(),
      notes: document.getElementById("newNotes").value.trim(),
      is_seed: false,
    }};

    apps.unshift(entry);
    saveApps(`Added ${{company}} (${{entry.stage}}) to pipeline.`);
    elAddForm.reset();
    elAddDrawer.classList.remove("open");
    render();
  }});

  document.getElementById("exportJsonBtn").addEventListener("click", () => {{
    const payload = {{
      schema: "signal_desk.application_pipeline.v1",
      exported_at_utc: new Date().toISOString(),
      total_targets: apps.length,
      applications: apps,
    }};
    downloadFile("signal-desk-application-pipeline.json", JSON.stringify(payload, null, 2) + "\\n", "application/json");
    elStatusText.textContent = `Exported ${{apps.length}} targets to signal-desk-application-pipeline.json.`;
  }});

  document.getElementById("exportCsvBtn").addEventListener("click", exportCsv);

  document.getElementById("importBtn").addEventListener("click", () => {{
    elImportInput.value = "";
    elImportInput.click();
  }});

  elImportInput.addEventListener("change", async ev => {{
    const file = ev.target.files && ev.target.files[0];
    if (!file) return;
    const text = await file.text();
    try {{
      let imported = [];
      if (file.name.toLowerCase().endsWith(".csv") || (!text.trim().startsWith("{{") && !text.trim().startsWith("["))) {{
        imported = parseCsv(text);
      }} else {{
        const parsed = JSON.parse(text);
        imported = Array.isArray(parsed) ? parsed : (Array.isArray(parsed.applications) ? parsed.applications : []);
      }}
      if (!imported.length) {{
        elStatusText.textContent = "Import failed: file contained no valid application rows.";
        return;
      }}
      apps = imported.map((item, idx) => ({{
        id: item.id || `import-${{Date.now()}}-${{idx}}`,
        company: item.company || "Imported Target",
        f1000_rank: item.f1000_rank || null,
        sector: item.sector || "Enterprise AI",
        live_roles: Number(item.live_roles) || 0,
        primary_track: item.primary_track || "JF05",
        tracks: Array.isArray(item.tracks) ? item.tracks : [item.primary_track || "JF05"],
        focus: item.focus || trackTitleById[item.primary_track] || "",
        lead_repos: Array.isArray(item.lead_repos) ? item.lead_repos : [],
        brief_url: item.brief_url || "",
        outreach_url: item.outreach_url || "",
        role_title: item.role_title || "",
        stage: STAGES.includes(item.stage) ? item.stage : "Target",
        contact: item.contact || "",
        interview_date: item.interview_date || "",
        comp_offer: item.comp_offer || "",
        notes: item.notes || "",
        is_seed: Boolean(item.is_seed),
      }}));
      saveApps(`Imported ${{apps.length}} targets from ${{file.name}}.`);
      render();
    }} catch (_err) {{
      elStatusText.textContent = `Import error: could not parse ${{file.name}} as JSON or CSV.`;
    }}
  }});

  document.getElementById("resetSeedBtn").addEventListener("click", () => {{
    if (!window.confirm("Reset pipeline to all 20 flagship Fortune 1000 targets? Local edits will be overwritten.")) {{
      return;
    }}
    apps = cloneSeed();
    saveApps("Reset pipeline to all 20 flagship Fortune 1000 targets.");
    elSearch.value = "";
    elStageFilter.value = "ALL";
    elTrackFilter.value = "ALL";
    elRepoFilter.value = "ALL";
    render();
  }});

  [elSearch, elStageFilter, elTrackFilter, elRepoFilter].forEach(ctrl => {{
    ctrl.addEventListener(ctrl.tagName === "INPUT" ? "input" : "change", render);
  }});

  populateStaticControls();
  render();
}})();
</script>
</body>
</html>
"""


def main() -> int:
    html = render_html()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(html)
    print(f"[OK] Wrote {OUT_PATH.relative_to(REPO_ROOT)} ({len(html.encode('utf-8'))} bytes, LF)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
