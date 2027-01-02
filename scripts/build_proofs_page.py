"""Deterministically generate docs/proofs.html.

Builds the zero-CDN Signal Desk Ink-and-Paper 9-Repo Engineering Proofs &
Verified Receipts Showcase with interactive track filter pills (All 9,
JF01-JF12, NE01-NE05), real-time search, per-repo and showcase-level
"What This Does Not Show" boundaries, and cross-hub navigation.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = REPO_ROOT / "docs" / "proofs.html"
GITHUB_BASE = "https://github.com/mehtama1234"

TRACK_META: list[dict[str, str]] = [
    {"id": "JF01", "group": "technical", "title": "Frontier Research & Pretraining"},
    {"id": "JF02", "group": "technical", "title": "Post-Training, RL & Evals"},
    {"id": "JF03", "group": "technical", "title": "Applied AI & Grounded RAG"},
    {"id": "JF04", "group": "technical", "title": "Agentic Harness Engineer"},
    {"id": "JF05", "group": "technical", "title": "AI Platform & Inference"},
    {"id": "JF06", "group": "technical", "title": "GPU Kernels & Compilers"},
    {"id": "JF07", "group": "technical", "title": "AI Hardware & Silicon"},
    {"id": "JF08", "group": "technical", "title": "Robotics & Physical AI"},
    {"id": "JF09", "group": "technical", "title": "AI Security & Safety"},
    {"id": "JF10", "group": "technical", "title": "Clinical & Regulated AI"},
    {"id": "JF11", "group": "technical", "title": "Forward Deployed AI Architect"},
    {"id": "JF12", "group": "technical", "title": "AI Product, Design & Governance"},
    {"id": "NE01", "group": "executive", "title": "Chief AI Officer & Strategy"},
    {"id": "NE02", "group": "executive", "title": "AI Legal, IP & Privacy Counsel"},
    {"id": "NE03", "group": "executive", "title": "AI Procurement, FinOps & Capacity"},
    {"id": "NE04", "group": "executive", "title": "AI Workforce Enablement & UX"},
    {"id": "NE05", "group": "executive", "title": "Public Sector, Defense & National Labs"},
]

PROOF_REPOS: list[dict[str, Any]] = [
    {
        "num": "01",
        "slug": "ai-platform-mesh",
        "demo_url": "https://mehtama1234.github.io/ai-platform-mesh/",
        "title": "AI Platform Mesh",
        "domain": "Multi-Tenant Control Plane & Agentic Runtime",
        "tracks": ["JF04", "JF05", "JF11", "NE01", "NE05"],
        "headline": (
            "Production-style multi-tenant AI control plane enforcing 24/24 pre-release "
            "gates, 41 ms p95 routing latency, hard tenant spend caps (HTTP 429), an "
            "Embedded Mode BYOK studio, and SHA-256 Proof Receipts."
        ),
        "metrics": [
            {"label": "Pre-Release Gates", "value": "24 / 24 passing"},
            {"label": "Routing Latency", "value": "41 ms p95"},
            {"label": "Spend Enforcement", "value": "Hard HTTP 429 cap"},
            {"label": "Audit Artifact", "value": "SHA-256 Proof Receipts"},
        ],
        "receipts": [
            "24/24 automated pre-release verification gates covering policy, routing, and schema contracts.",
            "41 ms p95 control-plane latency measured under deterministic load harness.",
            "Hard per-tenant spend caps returning HTTP 429 before upstream token budget overrun.",
            "Embedded Mode BYOK studio allowing local key execution without server-side key retention.",
            "Cryptographic SHA-256 Proof Receipts emitted for every evaluated run and release bundle.",
        ],
        "not_shown": (
            "Does not show live multi-region Kubernetes cluster traffic at petabyte scale "
            "or third-party SOC 2 Type II auditor attestation; latency and spend caps are "
            "verified in deterministic local/CI harnesses."
        ),
    },
    {
        "num": "02",
        "slug": "trustplane-firewall",
        "demo_url": "https://mehtama1234.github.io/trustplane-firewall/",
        "title": "TrustPlane Firewall",
        "domain": "Runtime Prompt-Injection & Policy Shield",
        "tracks": ["JF09", "JF02", "NE02", "NE05"],
        "headline": (
            "Runtime prompt-injection shield blocking 41/42 adversarial probes while "
            "explicitly logging its 1 known bypass case across a 64/64 deterministic test suite."
        ),
        "metrics": [
            {"label": "Adversarial Block Rate", "value": "41 / 42 probes"},
            {"label": "Known Bypass Logged", "value": "1 explicit case"},
            {"label": "Test Suite", "value": "64 / 64 passing"},
            {"label": "Enforcement Layer", "value": "Inline runtime gate"},
        ],
        "receipts": [
            "Blocks 41/42 adversarial prompt-injection and policy-evasion probes in CI.",
            "Explicitly documents and logs its 1 known bypass case instead of hiding residual risk.",
            "64/64 unit and regression tests validating deterministic classification and audit logging.",
        ],
        "not_shown": (
            "Does not claim 100% immunity against adaptive zero-day jailbreaks or multimodal "
            "steganographic payloads; the 1 logged bypass demonstrates why defense-in-depth "
            "remains mandatory."
        ),
    },
    {
        "num": "03",
        "slug": "inferlens-bench",
        "demo_url": "https://mehtama1234.github.io/inferlens-bench/",
        "title": "InferLens Bench",
        "domain": "Inference Roofline, KV-Cache & Failover Economics",
        "tracks": ["JF05", "JF06", "JF07", "NE03"],
        "headline": (
            "Deterministic serving roofline, KV-cache memory sizing, and multi-region "
            "failover unit-economics bench for capacity and FinOps planning."
        ),
        "metrics": [
            {"label": "Roofline Model", "value": "Compute vs HBM"},
            {"label": "Memory Sizing", "value": "KV-cache analytical"},
            {"label": "Resilience Model", "value": "Multi-region failover"},
            {"label": "Unit Economics", "value": "Cost per 1M tokens"},
        ],
        "receipts": [
            "Deterministic serving roofline separating prefill compute bounds from decode memory bandwidth.",
            "Exact KV-cache memory sizing across batch size, sequence length, GQA heads, and precision.",
            "Multi-region failover unit-economics calculator modeling active-active vs warm-standby cost.",
        ],
        "not_shown": (
            "Does not replace live GPU cluster telemetry from vLLM/TensorRT-LLM under real "
            "customer burst distributions or negotiated cloud enterprise discount schedules."
        ),
    },
    {
        "num": "04",
        "slug": "vericite-rag",
        "demo_url": "https://mehtama1234.github.io/vericite-rag/",
        "title": "VeriCite RAG",
        "domain": "Citation-Verified Retrieval & Abstention",
        "tracks": ["JF03", "JF10", "JF11", "NE02"],
        "headline": (
            "Citation-verified retrieval pipeline engineered to abstain and escalate to a "
            "human reviewer whenever supporting evidence is incomplete or conflicting."
        ),
        "metrics": [
            {"label": "Grounding Policy", "value": "Strict span citations"},
            {"label": "Low-Evidence Action", "value": "Abstain + escalate"},
            {"label": "Escalation Target", "value": "Human reviewer queue"},
            {"label": "Verification", "value": "Deterministic checks"},
        ],
        "receipts": [
            "Enforces claim-to-source span verification before emitting an answer.",
            "Triggers deterministic abstention when retrieved context lacks required evidence coverage.",
            "Packages structured escalation packets for human reviewer sign-off on incomplete queries.",
        ],
        "not_shown": (
            "Does not guarantee legal or medical correctness on unindexed private corpora "
            "or replace qualified human domain review when escalation is triggered."
        ),
    },
    {
        "num": "05",
        "slug": "clinical-audit-workbench",
        "demo_url": "https://mehtama1234.github.io/clinical-audit-workbench/",
        "title": "Clinical Audit Workbench",
        "domain": "HIPAA Safe Harbor & 21 CFR Part 11",
        "tracks": ["JF10", "JF09", "NE02"],
        "headline": (
            "HIPAA Safe Harbor de-identification workflow paired with 21 CFR Part 11 "
            "tamper-evident audit exports for regulated clinical AI pipelines."
        ),
        "metrics": [
            {"label": "Privacy Standard", "value": "HIPAA Safe Harbor"},
            {"label": "Audit Compliance", "value": "21 CFR Part 11"},
            {"label": "Integrity Check", "value": "Tamper-evident export"},
            {"label": "Data Fixture", "value": "Synthetic clinical set"},
        ],
        "receipts": [
            "Automated HIPAA Safe Harbor identifier redaction across structured and free-text notes.",
            "21 CFR Part 11-aligned tamper-evident audit export bundle with hash-chained records.",
            "Reproducible verification tests confirming redaction completeness and chain integrity.",
        ],
        "not_shown": (
            "Does not process live patient PHI, constitute FDA clearance, or substitute for "
            "hospital IRB / institutional privacy officer sign-off; all tests use synthetic records."
        ),
    },
    {
        "num": "06",
        "slug": "dataforge-align",
        "demo_url": "https://mehtama1234.github.io/dataforge-align/",
        "title": "DataForge Align",
        "domain": "Preference Data Curation & Controlled DPO Sweep",
        "tracks": ["JF01", "JF02", "JF03"],
        "headline": (
            "Controlled DPO sweep proving uncleaned preference pairs drop holdout accuracy "
            "from 100% to 81.25% while cleaning holds 100% (+18.75 pts) and cuts holdout loss 6x."
        ),
        "metrics": [
            {"label": "Uncleaned Holdout", "value": "81.25% accuracy"},
            {"label": "Cleaned Holdout", "value": "100.0% (+18.75 pts)"},
            {"label": "Holdout Loss", "value": "6x reduction"},
            {"label": "Experiment Type", "value": "Controlled DPO sweep"},
        ],
        "receipts": [
            "Controlled Direct Preference Optimization (DPO) ablation isolating label-noise impact.",
            "Uncleaned preference pairs degrade holdout accuracy from 100% down to 81.25%.",
            "DataForge cleaning pipeline restores 100% holdout accuracy (+18.75 percentage points) and cuts holdout loss 6x.",
        ],
        "not_shown": (
            "Does not claim 100% accuracy transfers identically to 70B+ frontier-scale open-ended "
            "human preference benchmarks; it is a controlled causal ablation isolating data hygiene."
        ),
    },
    {
        "num": "07",
        "slug": "triton-kernel-lab",
        "title": "Triton Kernel Lab",
        "domain": "Fused GPU Kernels & H100/B200 Roofline",
        "demo_url": "https://mehtama1234.github.io/triton-kernel-lab/",
        "tracks": ["JF06", "JF01", "JF05"],
        "headline": (
            "@triton.jit fused RMSNorm (2.5x HBM reduction) and SRAM-tiled FlashAttention "
            "(33.0x HBM reduction, max_abs_err < 1e-12) paired with an H100/B200 roofline model."
        ),
        "metrics": [
            {"label": "Fused RMSNorm", "value": "2.5x HBM reduction"},
            {"label": "FlashAttention", "value": "33.0x HBM reduction"},
            {"label": "Numerical Error", "value": "max_abs_err < 1e-12"},
            {"label": "Roofline Targets", "value": "H100 / B200"},
        ],
        "receipts": [
            "@triton.jit fused RMSNorm kernel cutting HBM traffic 2.5x by eliminating intermediate writes.",
            "SRAM-tiled FlashAttention achieving 33.0x HBM traffic reduction with max_abs_err < 1e-12 against reference.",
            "Analytical H100 and B200 roofline model mapping arithmetic intensity against tensor-core throughput.",
        ],
        "not_shown": (
            "Does not include physical B200 silicon wall-clock profiling across multi-node NVLink "
            "fabrics; numerical verification and HBM traffic reductions are proven deterministically."
        ),
    },
    {
        "num": "08",
        "slug": "silicon-roofline-rtl",
        "title": "Silicon Roofline RTL",
        "domain": "Synthesizable SystemVerilog Systolic Array & 7nm Energy",
        "demo_url": "https://mehtama1234.github.io/silicon-roofline-rtl/",
        "tracks": ["JF07", "JF06", "NE03"],
        "headline": (
            "Synthesizable SystemVerilog 4x4 INT8 systolic array (mac_pe.sv, systolic_4x4.sv) "
            "with a bit-exact Python verifier (0 bit mismatches) and 7nm 11.9x weight-stationary energy savings."
        ),
        "metrics": [
            {"label": "RTL Architecture", "value": "4x4 INT8 systolic"},
            {"label": "HDL Modules", "value": "mac_pe.sv, systolic_4x4.sv"},
            {"label": "Verification", "value": "0 bit mismatches"},
            {"label": "7nm Energy Model", "value": "11.9x WS savings"},
        ],
        "receipts": [
            "Synthesizable SystemVerilog 4x4 INT8 systolic array implemented in mac_pe.sv and systolic_4x4.sv.",
            "Bit-exact cycle-accurate Python verifier confirming 0 bit mismatches across matrix workloads.",
            "7nm architectural energy model demonstrating 11.9x weight-stationary dataflow energy savings over naive DRAM fetch.",
        ],
        "not_shown": (
            "Does not include post-place-and-route GDSII tape-out, foundry PDK timing sign-off, "
            "or measured bench power on fabricated silicon."
        ),
    },
    {
        "num": "09",
        "slug": "physai-safety-sim",
        "title": "PhysAI Safety Sim",
        "domain": "Control Barrier Function Shield & ROS2 Telemetry",
        "demo_url": "https://mehtama1234.github.io/physai-safety-sim/",
        "tracks": ["JF08", "NE05"],
        "headline": (
            "Deterministic stopping-distance Control Barrier Function (CBF) safety shield "
            "achieving 100.0% (200/200) episode safety vs 0.95^20 = 35.85% compounding failure law "
            "with ROS2 JSONL telemetry."
        ),
        "metrics": [
            {"label": "Shielded Safety", "value": "100.0% (200 / 200)"},
            {"label": "Unshielded Law", "value": "0.95^20 = 35.85%"},
            {"label": "Safety Filter", "value": "Stopping-distance CBF"},
            {"label": "Telemetry Format", "value": "ROS2 JSONL stream"},
        ],
        "receipts": [
            "Deterministic stopping-distance Control Barrier Function (CBF) safety filter overriding unsafe actions.",
            "100.0% (200/200) episode safety rate compared against the 0.95^20 = 35.85% compounding failure law.",
            "Structured ROS2-compatible JSONL telemetry logging state, barrier margin, and intervention events.",
        ],
        "not_shown": (
            "Does not show physical robot actuator wear, sensor-noise field trials on real hardware, "
            "or ISO 10218 / DO-178C safety certification."
        ),
    },
]


def render_html() -> str:
    repos_json = json.dumps(PROOF_REPOS, ensure_ascii=False).replace("</", "<\\/")
    tracks_json = json.dumps(TRACK_META, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>9-Repo Engineering Proofs &amp; Verified Receipts · Signal Desk</title>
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

  code {{
    font: 13px/1.4 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    background: var(--paper-subtle);
    border: 1px solid var(--rule);
    padding: 1px 5px;
    border-radius: 2px;
  }}

  .topbar {{
    max-width: 1320px;
    margin: 0 auto;
    padding: 24px 20px 16px;
    border-bottom: 2px solid var(--ink);
  }}

  .eyebrow {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--rust);
    margin-bottom: 6px;
  }}

  .topbar h1 {{
    margin: 0 0 8px;
    font-size: clamp(25px, 3.2vw, 36px);
    line-height: 1.15;
    letter-spacing: -0.01em;
  }}

  .topbar-sub {{
    margin: 0 0 14px;
    color: var(--ink-muted);
    max-width: 900px;
    font-size: 15px;
  }}

  .nav-links {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    font: 600 12.5px/1.2 system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  }}

  .nav-links a {{
    color: var(--ink);
    text-decoration: none;
    border: 1px solid var(--rule);
    background: var(--paper-card);
    padding: 6px 11px;
    transition: border-color 0.14s ease, color 0.14s ease;
  }}

  .nav-links a:hover {{
    border-color: var(--rust);
    color: var(--rust);
    text-decoration: none;
  }}

  .nav-links a.active-nav {{
    background: var(--rust-tint);
    border-color: var(--rust);
    color: var(--rust-dark);
  }}

  .container {{
    max-width: 1320px;
    margin: 0 auto;
    padding: 22px 20px 48px;
  }}

  .ledger-strip {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
    margin-bottom: 22px;
  }}

  .ledger-card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--rust);
    padding: 14px 16px;
  }}

  .ledger-label {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--ink-muted);
    margin-bottom: 5px;
  }}

  .ledger-value {{
    font: 700 20px/1.2 Georgia, "Times New Roman", serif;
    color: var(--ink);
    margin-bottom: 4px;
  }}

  .ledger-note {{
    font: 12px/1.4 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
  }}

  .controls-panel {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    padding: 16px 18px;
    margin-bottom: 22px;
  }}

  .search-row {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    margin-bottom: 14px;
  }}

  .search-input {{
    flex: 1 1 320px;
    padding: 9px 12px;
    border: 1px solid var(--rule);
    background: #fffdf9;
    color: var(--ink);
    font: 14px/1.35 system-ui, -apple-system, sans-serif;
  }}

  .search-input:focus {{
    outline: 2px solid var(--rust);
    outline-offset: -1px;
  }}

  .btn {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    padding: 7px 12px;
    border: 1px solid var(--rule);
    background: var(--paper-subtle);
    color: var(--ink);
    font: 600 12.5px/1.2 system-ui, -apple-system, sans-serif;
    cursor: pointer;
    text-decoration: none;
  }}

  .btn:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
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

  .match-status {{
    font: 700 12px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--rust-dark);
    margin-left: auto;
  }}

  .pill-group-label {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--ink-muted);
    margin: 10px 0 6px;
  }}

  .pill-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }}

  .track-pill {{
    border: 1px solid var(--rule);
    background: var(--paper);
    color: var(--ink);
    padding: 5px 9px;
    font: 600 12px/1.15 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    cursor: pointer;
    transition: all 0.12s ease;
  }}

  .track-pill:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
  }}

  .track-pill.active {{
    background: var(--rust);
    border-color: var(--rust);
    color: #faf6ee;
  }}

  .track-pill.zero-count {{
    opacity: 0.68;
  }}

  .track-pill .pill-count {{
    opacity: 0.78;
    margin-left: 3px;
    font-weight: 400;
  }}

  .active-filter-banner {{
    display: none;
    margin-top: 12px;
    padding: 9px 12px;
    background: var(--rust-tint);
    border-left: 3px solid var(--rust);
    font: 13px/1.45 system-ui, -apple-system, sans-serif;
    color: var(--ink);
  }}

  .active-filter-banner.visible {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }}

  .repo-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 18px;
  }}

  .repo-card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--ink);
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}

  .repo-card-head {{
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
    border-bottom: 1px solid var(--rule);
    padding-bottom: 10px;
  }}

  .repo-num {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--rust);
    letter-spacing: 0.1em;
    text-transform: uppercase;
  }}

  .repo-title {{
    margin: 3px 0 2px;
    font-size: 20px;
    line-height: 1.2;
  }}

  .repo-slug {{
    font: 600 12.5px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
  }}

  .repo-domain {{
    font: 600 11.5px/1.3 system-ui, -apple-system, sans-serif;
    color: var(--slate);
    text-align: right;
    max-width: 210px;
  }}

  .repo-tracks {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }}

  .card-track-tag {{
    border: 1px solid var(--rule);
    background: var(--paper);
    color: var(--rust-dark);
    padding: 3px 7px;
    font: 700 11px/1.15 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    cursor: pointer;
  }}

  .card-track-tag:hover {{
    border-color: var(--rust);
    background: var(--rust-tint);
  }}

  .repo-headline {{
    margin: 0;
    font-size: 14.5px;
    color: var(--ink);
  }}

  .metric-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }}

  .metric-box {{
    background: var(--paper);
    border: 1px solid var(--rule);
    padding: 8px 10px;
  }}

  .metric-label {{
    font: 700 10px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--ink-muted);
  }}

  .metric-val {{
    font: 700 13.5px/1.3 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink);
    margin-top: 2px;
  }}

  .receipt-list {{
    margin: 0;
    padding-left: 18px;
    font: 13.5px/1.48 system-ui, -apple-system, sans-serif;
    color: var(--ink);
  }}

  .receipt-list li {{
    margin-bottom: 4px;
  }}

  .boundary-box {{
    margin-top: auto;
    background: var(--ochre-tint);
    border: 1px solid var(--rule);
    border-left: 3px solid var(--ochre);
    padding: 10px 12px;
    font: 12.5px/1.45 system-ui, -apple-system, sans-serif;
    color: var(--ink);
  }}

  .boundary-box strong {{
    display: block;
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--rust-dark);
    margin-bottom: 4px;
  }}

  .card-actions {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding-top: 4px;
  }}

  .empty-state {{
    grid-column: 1 / -1;
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-left: 4px solid var(--rust);
    padding: 20px;
    font: 14px/1.5 system-ui, -apple-system, sans-serif;
  }}

  .empty-state h3 {{
    margin: 0 0 6px;
    font: 700 18px/1.25 Georgia, "Times New Roman", serif;
  }}

  .global-boundary {{
    margin-top: 28px;
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--rust);
    padding: 20px 22px;
  }}

  .global-boundary h2 {{
    margin: 0 0 8px;
    font-size: 20px;
    color: var(--rust-dark);
  }}

  .global-boundary p {{
    margin: 0 0 10px;
    color: var(--ink);
  }}

  .global-boundary ul {{
    margin: 0;
    padding-left: 20px;
    font: 14px/1.55 system-ui, -apple-system, sans-serif;
    color: var(--ink);
  }}

  .global-boundary li {{
    margin-bottom: 5px;
  }}

  footer {{
    max-width: 1320px;
    margin: 0 auto;
    padding: 18px 20px 36px;
    border-top: 1px solid var(--rule);
    font: 12.5px/1.5 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 10px;
  }}

  @media (max-width: 980px) {{
    .ledger-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .repo-grid {{ grid-template-columns: 1fr; }}
  }}

  @media (max-width: 600px) {{
    .ledger-strip {{ grid-template-columns: 1fr; }}
    .metric-grid {{ grid-template-columns: 1fr; }}
  }}

  @media print {{
    body {{ background: #ffffff; }}
    .controls-panel, .card-actions, .nav-links, .print-hide {{ display: none !important; }}
    .repo-card, .ledger-card, .global-boundary {{
      break-inside: avoid;
      background: #ffffff;
      border-color: #999999;
    }}
  }}
</style>
</head>
<body>
  <header class="topbar">
    <div class="eyebrow">Signal Desk · Verified Engineering Receipts · Zero External CDNs</div>
    <h1>9-Repo Engineering Proofs &amp; Verified Receipts Showcase</h1>
    <p class="topbar-sub">
      Nine standalone public repositories under <code>github.com/mehtama1234</code>, each built
      to demonstrate a concrete AI systems, silicon, safety, or compliance invariant with reproducible
      CI receipts and an explicit scope boundary.
    </p>
    <nav class="nav-links" aria-label="Portfolio and Market Hub Navigation">
      <a href="index.html">Portfolio Hub</a>
      <a href="proofs.html" class="active-nav">9-Repo Proofs</a>
      <a href="career-kit/apply.html">Ready-to-Apply Packs</a>
      <a href="career-kit/resume-builder.html">1-Page Resume Builder</a>
      <a href="career-kit/tracker.html">Application Tracker</a>
      <a href="https://mehtama1234.github.io/fortune-1000-ai-jobs/target-briefs.html" target="_blank" rel="noopener noreferrer">F1000 Target Briefs &#8599;</a>
      <a href="https://mehtama1234.github.io/all-market-ai-jobs/interviews.html" target="_blank" rel="noopener noreferrer">Interview Intelligence &#8599;</a>
      <a href="https://mehtama1234.github.io/all-market-ai-jobs/comp-benchmark.html" target="_blank" rel="noopener noreferrer">Comp Benchmarks &#8599;</a>
    </nav>
  </header>

  <main class="container">
    <section class="ledger-strip" aria-label="Showcase Summary Metrics">
      <div class="ledger-card">
        <div class="ledger-label">Standalone Public Repos</div>
        <div class="ledger-value">9 Proof Systems</div>
        <div class="ledger-note">Public source under <code>mehtama1234/*</code> with CI tests</div>
      </div>
      <div class="ledger-card">
        <div class="ledger-label">Track Coverage</div>
        <div class="ledger-value">15 / 17 Tracks Anchored</div>
        <div class="ledger-note">JF01–JF11, NE01–NE03, NE05 direct; JF12 &amp; NE04 via Career Kit</div>
      </div>
      <div class="ledger-card">
        <div class="ledger-label">Quantitative Receipts</div>
        <div class="ledger-value">Latency · HBM · RTL · CBF</div>
        <div class="ledger-note">41 ms p95, 33.0x HBM, 0 bit mismatches, 200/200 CBF safety</div>
      </div>
      <div class="ledger-card">
        <div class="ledger-label">Scope Discipline</div>
        <div class="ledger-value">9 + 1 Explicit Boundaries</div>
        <div class="ledger-note">Every repo states what it does not show alongside its receipts</div>
      </div>
    </section>

    <section class="controls-panel" aria-label="Filter and Search Repositories">
      <div class="search-row">
        <input
          id="searchInput"
          class="search-input"
          type="search"
          placeholder="Search repos, tracks, or receipts (e.g. JF06, 41 ms, Triton, HIPAA, CBF, systolic, DPO)..."
          aria-label="Search proof repositories"
        >
        <button id="resetBtn" class="btn" type="button">Reset Filters</button>
        <button id="printBtn" class="btn print-hide" type="button">Print Brief</button>
        <span id="matchStatus" class="match-status">Showing 9 of 9 repositories</span>
      </div>

      <div class="pill-group-label">Filter by Career Track (All 9 · Technical JF01–JF12 · Executive &amp; Public Sector NE01–NE05)</div>
      <div id="pillRowAll" class="pill-row" role="group" aria-label="Track Filter Pills"></div>

      <div id="activeFilterBanner" class="active-filter-banner" aria-live="polite"></div>
    </section>

    <section id="repoGrid" class="repo-grid" aria-label="9 Engineering Proof Repositories"></section>

    <section class="global-boundary" aria-labelledby="global-boundary-title">
      <h2 id="global-boundary-title">What This Does Not Show</h2>
      <p>
        These nine standalone repositories are deterministic engineering proofs designed for rapid technical
        inspection. They deliberately do <strong>not</strong> claim the following:
      </p>
      <ul>
        <li>
          <strong>Not live multi-region production traffic or audited compliance certifications:</strong>
          Control-plane latency (41 ms p95), HTTP 429 spend enforcement, HIPAA Safe Harbor redaction, and
          21 CFR Part 11 audit exports are verified in deterministic local/CI harnesses using synthetic fixtures,
          not live patient PHI or third-party SOC 2 / FDA audits.
        </li>
        <li>
          <strong>Not fabricated silicon or physical robot hardware field trials:</strong>
          The SystemVerilog 4x4 INT8 systolic array (<code>mac_pe.sv</code>, <code>systolic_4x4.sv</code>)
          and stopping-distance CBF safety shield are verified via bit-exact simulation and deterministic
          200-episode runs rather than taped-out 7nm GDSII chips or live physical actuators.
        </li>
        <li>
          <strong>Not universal zero-failure guarantees:</strong>
          <code>trustplane-firewall</code> explicitly logs its 1 known bypass case (41/42 probes blocked),
          and <code>vericite-rag</code> abstains and escalates to a human reviewer when evidence is incomplete.
        </li>
        <li>
          <strong>Governance and enablement tracks (JF12, NE04):</strong>
          Product/governance (<code>JF12</code>) and workforce enablement (<code>NE04</code>) rely on
          cross-cutting playbooks and market intelligence in <a href="career-kit/apply.html">Ready-to-Apply Packs</a>
          rather than a single standalone kernel or hardware repository.
        </li>
      </ul>
    </section>
  </main>

  <footer>
    <span>AI Engineering Portfolio · Signal Desk 9-Repo Proofs Showcase (<code>docs/proofs.html</code>)</span>
    <span>
      <a href="index.html">Portfolio Hub</a> ·
      <a href="career-kit/apply.html">Ready-to-Apply Packs</a> ·
      <a href="career-kit/resume-builder.html">Resume Builder</a> ·
      <a href="career-kit/tracker.html">Application Tracker</a>
    </span>
  </footer>

<script>
(function () {{
  const GITHUB_BASE = "{GITHUB_BASE}";
  const TRACKS = {tracks_json};
  const REPOS = {repos_json};

  const trackTitleById = Object.fromEntries(TRACKS.map(t => [t.id, t.title]));
  const repoCountByTrack = {{}};
  for (const t of TRACKS) {{
    repoCountByTrack[t.id] = REPOS.filter(r => r.tracks.includes(t.id)).length;
  }}

  let activeTrack = "ALL";
  let searchQuery = "";

  const pillRow = document.getElementById("pillRowAll");
  const repoGrid = document.getElementById("repoGrid");
  const searchInput = document.getElementById("searchInput");
  const resetBtn = document.getElementById("resetBtn");
  const printBtn = document.getElementById("printBtn");
  const matchStatus = document.getElementById("matchStatus");
  const activeFilterBanner = document.getElementById("activeFilterBanner");

  function esc(str) {{
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function renderPills() {{
    const pills = [
      `<button type="button" class="track-pill ${{activeTrack === "ALL" ? "active" : ""}}" data-track="ALL" title="Show all 9 engineering proof repositories">All 9</button>`
    ];
    for (const t of TRACKS) {{
      const count = repoCountByTrack[t.id] || 0;
      const isActive = activeTrack === t.id ? "active" : "";
      const zeroClass = count === 0 ? "zero-count" : "";
      pills.push(
        `<button type="button" class="track-pill ${{isActive}} ${{zeroClass}}" data-track="${{esc(t.id)}}" title="${{esc(t.id)}}: ${{esc(t.title)}} (${{count}} repos)">${{esc(t.id)}}<span class="pill-count">&middot;${{count}}</span></button>`
      );
    }}
    pillRow.innerHTML = pills.join("");
  }}

  function matchesFilter(repo) {{
    if (activeTrack !== "ALL" && !repo.tracks.includes(activeTrack)) {{
      return false;
    }}
    if (!searchQuery) return true;
    const haystack = [
      repo.slug,
      repo.title,
      repo.domain,
      repo.headline,
      repo.not_shown,
      repo.tracks.join(" "),
      repo.tracks.map(tid => trackTitleById[tid] || "").join(" "),
      repo.metrics.map(m => `${{m.label}} ${{m.value}}`).join(" "),
      repo.receipts.join(" ")
    ].join(" ").toLowerCase();
    return haystack.includes(searchQuery);
  }}

  function renderBanner(filteredCount) {{
    if (activeTrack === "ALL" && !searchQuery) {{
      activeFilterBanner.className = "active-filter-banner";
      activeFilterBanner.innerHTML = "";
      return;
    }}
    const parts = [];
    if (activeTrack !== "ALL") {{
      parts.push(`<strong>${{esc(activeTrack)}}</strong> (${{esc(trackTitleById[activeTrack] || "")}})`);
    }}
    if (searchQuery) {{
      parts.push(`query <code>${{esc(searchQuery)}}</code>`);
    }}
    activeFilterBanner.className = "active-filter-banner visible";
    activeFilterBanner.innerHTML = `
      <span>Filtered by ${{parts.join(" + ")}} &mdash; <strong>${{filteredCount}}</strong> matching ${{filteredCount === 1 ? "repository" : "repositories"}}.</span>
      <a href="career-kit/apply.html">Open Ready-to-Apply Packs &rarr;</a>
    `;
  }}

  function renderRepos() {{
    const filtered = REPOS.filter(matchesFilter);
    matchStatus.textContent = `Showing ${{filtered.length}} of ${{REPOS.length}} repositories`;
    renderBanner(filtered.length);

    if (filtered.length === 0) {{
      const trackNote = activeTrack !== "ALL"
        ? `Track <strong>${{esc(activeTrack)}} (${{esc(trackTitleById[activeTrack] || "")}})</strong> is anchored by cross-cutting governance and enablement playbooks in <a href="career-kit/apply.html">Ready-to-Apply Packs</a> rather than a single standalone code repository.`
        : `No repositories matched <code>${{esc(searchQuery)}}</code>.`;
      repoGrid.innerHTML = `
        <div class="empty-state">
          <h3>No Direct Proof Repository Matched</h3>
          <p>${{trackNote}}</p>
          <p><button type="button" class="btn btn-rust" id="emptyResetBtn">Show All 9 Repositories</button></p>
        </div>
      `;
      const emptyResetBtn = document.getElementById("emptyResetBtn");
      if (emptyResetBtn) {{
        emptyResetBtn.addEventListener("click", resetFilters);
      }}
      return;
    }}

    repoGrid.innerHTML = filtered.map(repo => {{
      const url = `${{GITHUB_BASE}}/${{repo.slug}}`;
      const trackTags = repo.tracks.map(tid =>
        `<button type="button" class="card-track-tag" data-track="${{esc(tid)}}" title="Filter by ${{esc(tid)}}: ${{esc(trackTitleById[tid] || "")}}">${{esc(tid)}}</button>`
      ).join("");
      const metricsHtml = repo.metrics.map(m => `
        <div class="metric-box">
          <div class="metric-label">${{esc(m.label)}}</div>
          <div class="metric-val">${{esc(m.value)}}</div>
        </div>
      `).join("");
      const receiptsHtml = repo.receipts.map(r => `<li>${{esc(r)}}</li>`).join("");
      const copyPayload = `${{repo.slug}} (${{repo.tracks.join(", ")}}) — ${{repo.headline}} Repo: ${{url}}${{repo.demo_url ? ` Demo: ${{repo.demo_url}}` : ""}}`;
      const demoAction = repo.demo_url
        ? `<a class="btn" href="${{esc(repo.demo_url)}}" target="_blank" rel="noopener noreferrer">Live Interactive Demo &#8599;</a>`
        : "";

      return `
        <article class="repo-card" data-slug="${{esc(repo.slug)}}">
          <div class="repo-card-head">
            <div>
              <div class="repo-num">Proof ${{esc(repo.num)}}</div>
              <h2 class="repo-title"><a href="${{esc(url)}}" target="_blank" rel="noopener noreferrer">${{esc(repo.title)}}</a></h2>
              <div class="repo-slug">mehtama1234/${{esc(repo.slug)}}</div>
            </div>
            <div class="repo-domain">${{esc(repo.domain)}}</div>
          </div>

          <div class="repo-tracks" aria-label="Aligned Career Tracks">${{trackTags}}</div>

          <p class="repo-headline">${{esc(repo.headline)}}</p>

          <div class="metric-grid">${{metricsHtml}}</div>

          <ul class="receipt-list">${{receiptsHtml}}</ul>

          <div class="boundary-box">
            <strong>What This Does Not Show</strong>
            ${{esc(repo.not_shown)}}
          </div>

          <div class="card-actions">
            <a class="btn btn-rust" href="${{esc(url)}}" target="_blank" rel="noopener noreferrer">Open GitHub Repo &#8599;</a>
            ${{demoAction}}
            <button type="button" class="btn copy-receipt-btn" data-copy="${{esc(copyPayload)}}">Copy Receipt</button>
          </div>
        </article>
      `;
    }}).join("");
  }}

  function setTrack(trackId) {{
    activeTrack = trackId;
    renderPills();
    renderRepos();
  }}

  function resetFilters() {{
    activeTrack = "ALL";
    searchQuery = "";
    searchInput.value = "";
    renderPills();
    renderRepos();
  }}

  pillRow.addEventListener("click", (e) => {{
    const btn = e.target.closest("[data-track]");
    if (!btn) return;
    setTrack(btn.getAttribute("data-track"));
  }});

  repoGrid.addEventListener("click", (e) => {{
    const tagBtn = e.target.closest(".card-track-tag");
    if (tagBtn) {{
      setTrack(tagBtn.getAttribute("data-track"));
      window.scrollTo({{ top: 0, behavior: "smooth" }});
      return;
    }}
    const copyBtn = e.target.closest(".copy-receipt-btn");
    if (copyBtn) {{
      const text = copyBtn.getAttribute("data-copy") || "";
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(text).then(() => {{
          const orig = copyBtn.textContent;
          copyBtn.textContent = "Copied";
          setTimeout(() => {{ copyBtn.textContent = orig; }}, 1400);
        }}).catch(() => {{}});
      }}
    }}
  }});

  searchInput.addEventListener("input", () => {{
    searchQuery = searchInput.value.trim().toLowerCase();
    renderRepos();
  }});

  resetBtn.addEventListener("click", resetFilters);
  printBtn.addEventListener("click", () => window.print());

  renderPills();
  renderRepos();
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
    print(f"[OK] Wrote {OUT_PATH.relative_to(REPO_ROOT)} ({len(html.encode('utf-8'))} bytes, LF-only)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
