#!/usr/bin/env python3
"""Build the zero-CDN interactive 6-System Flagship Architecture & Control Plane Walkthrough at `docs/architecture.html`.

Presents:
- Inline SVG End-to-End Enterprise AI Control Plane Architecture Diagram
- Interactive Click-a-Node Inspector across all 6 flagship systems
- System-by-System Invariant & Failure-Mode Matrix
- Signal Desk aesthetic (light/dark toggle via localStorage, responsive layout, @media print friendly)
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
OUTPUT_HTML = DOCS_DIR / "architecture.html"

SYSTEMS: list[dict[str, Any]] = [
    {
        "id": "trustplane-firewall",
        "name": "trustplane-firewall",
        "stage": "Hop 1 · Ingress Security & BYOK Gateway",
        "short_role": "Prompt-Injection / PII / Zero-Leak BYOK Gateway",
        "repo_url": "https://github.com/mehtama1234/trustplane-firewall",
        "accent": "#f87171",
        "proof": "74-probe red-team · ASR 100% → 2.38% · FPR 0.00%",
        "plain_english": (
            "Sits in front of every LLM and tool call as an OpenAI-compatible security proxy. "
            "It catches obfuscated prompt injections, strips PII and API secrets before payloads leave "
            "the boundary, enforces zero-leak Bring-Your-Own-Key (BYOK) isolation, and requires signed "
            "permission tokens before any MCP tool can execute."
        ),
        "invariants": [
            "Zero raw PII, credentials, or tenant BYOK secrets may cross egress to upstream model providers.",
            "Every MCP tool invocation must carry a cryptographically signed, scope-bounded capability token.",
            "Attack Success Rate (ASR) stays <= 2.5% on the 74-probe adversarial suite with 0.00% benign false positives.",
            "Fail-closed ingress: malformed or policy-violating payloads terminate with a deterministic block receipt.",
        ],
        "failure_mode_blocked": (
            "Indirect prompt injection, base64/homoglyph jailbreaks, secret exfiltration, and unauthorized tool execution."
        ),
        "core_invariant": "Zero-leak egress + signed capability tokens + <=2.5% ASR at 0.00% FPR",
        "job_families": [
            "JF09 · AI Security & Safety",
            "JF04 · Agentic Harness Engineer",
            "NE02 · AI Legal, IP & Privacy Counsel",
            "NE05 · Public Sector & Defense",
        ],
    },
    {
        "id": "ai-platform-mesh",
        "name": "ai-platform-mesh",
        "stage": "Hop 2 · 6-Hop Enterprise Control Plane",
        "short_role": "Tenant Routing, Policy Replay Diff, FinOps & 24-Probe CI Gate",
        "repo_url": "https://github.com/mehtama1234/ai-platform-mesh",
        "accent": "#38bdf8",
        "proof": "6-service live HTTP mesh · 24/24 CI gate · SHA-256 receipts",
        "plain_english": (
            "Acts as the central traffic controller connecting all six AI services over live HTTP. "
            "It routes each tenant request to the right backend, simulates policy changes with replay diffs "
            "before rollout, enforces per-tenant FinOps spend caps, blocks bad releases with a 24-probe CI gate, "
            "and emits tamper-evident SHA-256 execution receipts."
        ),
        "invariants": [
            "Zero-drop automatic failover when a downstream retrieval or inference backend degrades or times out.",
            "Hard per-tenant token and USD spend caps enforced synchronously before dispatch.",
            "Every policy update must pass offline replay diffing and the 24-probe CI release gate before promotion.",
            "Every completed request emits a reproducible SHA-256 execution receipt linking prompt, policy version, and route.",
        ],
        "failure_mode_blocked": (
            "Silent policy regressions, runaway multi-tenant token spend, cascading backend outages, and unaudited routing drift."
        ),
        "core_invariant": "24/24 CI release gate + hard per-tenant spend caps + SHA-256 receipts",
        "job_families": [
            "JF05 · AI Platform & Inference",
            "JF11 · Forward Deployed AI Architect",
            "JF12 · AI Product & Governance",
            "NE01 · Chief AI Officer & Strategy",
            "NE03 · AI Procurement & FinOps",
        ],
    },
    {
        "id": "vericite-rag",
        "name": "vericite-rag",
        "stage": "Hop 3A · Grounded Hybrid Retrieval",
        "short_role": "Hybrid BM25+Dense Retrieval & Sentence-Level Citation Verification",
        "repo_url": "https://github.com/mehtama1234/vericite-rag",
        "accent": "#34d399",
        "proof": "Recall@5 = 0.9722 · MRR = 1.0000 · span-level citations",
        "plain_english": (
            "Combines exact keyword search (BM25) with dense vector search to pull the exact source passages "
            "needed to answer a question. Before returning text to the user, it verifies every claim against "
            "character-span citations and abstains cleanly when supporting evidence is missing."
        ),
        "invariants": [
            "Every factual sentence in the response must map to at least one verified character-span citation.",
            "Mandatory abstention when retrieval confidence or evidence support falls below the calibrated threshold.",
            "Retrieval quality locked at Recall@5 >= 0.95 and MRR >= 0.95 on regression benchmarks.",
            "Deterministic index versioning so any historical citation can be re-verified against its exact corpus snapshot.",
        ],
        "failure_mode_blocked": (
            "Unsupported hallucinations, fabricated citations, stale corpus drift, and overconfident answers on unanswerable queries."
        ),
        "core_invariant": "Sentence-level span verification + calibrated abstention + Recall@5 >= 0.95",
        "job_families": [
            "JF03 · Applied AI & Grounded RAG",
            "JF04 · Agentic Harness Engineer",
            "JF11 · Forward Deployed AI Architect",
            "NE04 · AI Workforce Enablement",
        ],
    },
    {
        "id": "clinical-audit-workbench",
        "name": "clinical-audit-workbench",
        "stage": "Hop 3B · Regulated Clinical & PHI Audit",
        "short_role": "HIPAA Safe Harbor PHI De-ID, HITL Sign-Off & Merkle Audit Receipts",
        "repo_url": "https://github.com/mehtama1234/clinical-audit-workbench",
        "accent": "#2dd4bf",
        "proof": "HIPAA Safe Harbor · HITL sign-off · Merkle audit vault",
        "plain_english": (
            "Handles high-stakes healthcare and regulated workflows where a wrong answer can harm a patient "
            "or violate federal compliance. It strips HIPAA Safe Harbor identifiers, routes high-risk outputs "
            "to a clinician human-in-the-loop (HITL) sign-off queue, and seals every decision in a Merkle-tree "
            "audit vault ready for FDA 21 CFR Part 11 and EU AI Act inspection."
        ),
        "invariants": [
            "All 18 HIPAA Safe Harbor PHI identifier classes are redacted and audited prior to downstream logging.",
            "High-risk clinical assertions cannot auto-release; they block in a clinician HITL sign-off queue.",
            "Every clinical decision appends to a tamper-evident Merkle hash chain exportable as an audit receipt.",
            "Risk-stratified abstention escalates ambiguous patient records instead of emitting unverified guidance.",
        ],
        "failure_mode_blocked": (
            "PHI leakage into logs or prompts, unreviewed high-risk clinical advice, and unverifiable regulatory audit trails."
        ),
        "core_invariant": "18-class HIPAA Safe Harbor de-ID + mandatory HITL gate + Merkle audit chain",
        "job_families": [
            "JF10 · Clinical & Regulated AI",
            "JF09 · AI Security & Safety",
            "NE02 · AI Legal, IP & Privacy Counsel",
            "NE05 · Public Sector & Defense",
        ],
    },
    {
        "id": "inferlens-bench",
        "name": "inferlens-bench",
        "stage": "Hop 4 · Inference Serving & Benchmarking",
        "short_role": "TTFT/TPOT/Quantization Serving & Multi-Cloud Inference Benchmarks",
        "repo_url": "https://github.com/mehtama1234/inferlens-bench",
        "accent": "#f59e0b",
        "proof": "Async SSE TTFT/ITL profiler · KV-cache & roofline planner",
        "plain_english": (
            "Measures real streaming inference speed—Time to First Token (TTFT), Time Per Output Token (TPOT), "
            "and Inter-Token Latency (ITL)—across quantized checkpoints and multi-cloud endpoints. It models "
            "GPU roofline bottlenecks and KV-cache capacity, and trips a circuit breaker to route around slow "
            "or failing model servers."
        ),
        "invariants": [
            "Continuous p50/p95/p99 TTFT and TPOT telemetry captured over async SSE streams under realistic concurrency.",
            "KV-cache memory budget and hardware roofline limits verified before promoting batch or context-length changes.",
            "Circuit breaker trips deterministically when tail latency or error rates breach SLO thresholds.",
            "Quantization trade-offs (FP16 vs INT8/FP8/INT4) benchmarked side-by-side for both latency and accuracy.",
        ],
        "failure_mode_blocked": (
            "Tail-latency spikes, GPU OOM crashes from KV-cache exhaustion, silent throughput regressions, and unhealthy cloud endpoints."
        ),
        "core_invariant": "p95 TTFT/TPOT SLO enforcement + KV-cache capacity bounds + circuit breaker",
        "job_families": [
            "JF05 · AI Platform & Inference",
            "JF06 · GPU Kernels & Compilers",
            "JF07 · AI Hardware & Silicon",
            "JF08 · Robotics & Physical AI",
            "NE03 · AI Procurement & FinOps",
        ],
    },
    {
        "id": "dataforge-align",
        "name": "dataforge-align",
        "stage": "Offline Loop · Post-Training & Eval Gates",
        "short_role": "Preference Curation, DPO/LoRA Post-Training & Regression-Blocking Eval Gates",
        "repo_url": "https://github.com/mehtama1234/dataforge-align",
        "accent": "#a78bfa",
        "proof": "MinHash dedup · 8/13-gram quarantine · DPO sweep 100% holdout",
        "plain_english": (
            "Turns production traces and audited human corrections into clean, leak-free post-training datasets. "
            "It removes near-duplicates with MinHash, quarantines 8-gram and 13-gram benchmark contamination, "
            "runs reproducible DPO/LoRA alignment sweeps, and blocks any checkpoint that fails holdout eval gates "
            "from reaching the serving fleet."
        ),
        "invariants": [
            "MinHash near-duplicate removal and 8/13-gram benchmark leakage quarantine run on every dataset build.",
            "Preference pairs must pass strict schema, label-balance, and length-bias validation before training.",
            "Every DPO/LoRA sweep records deterministic seeds, hyperparameters, and holdout accuracy metrics.",
            "Regression-blocking eval gate prevents any candidate checkpoint from shipping unless holdout targets pass.",
        ],
        "failure_mode_blocked": (
            "Benchmark contamination, inflated offline scores, reward hacking on noisy preference pairs, and silent model regressions."
        ),
        "core_invariant": "8/13-gram leakage quarantine + schema-validated DPO sweeps + regression-blocking eval gate",
        "job_families": [
            "JF01 · Frontier Research & Pre-Training",
            "JF02 · Post-Training, RL & Evals",
            "JF03 · Applied AI & Grounded RAG",
            "JF12 · AI Product & Governance",
        ],
    },
]


def render_selector_pills() -> str:
    pills: list[str] = []
    for idx, sys in enumerate(SYSTEMS):
        active_cls = " active" if idx == 0 else ""
        pills.append(
            f'<button class="sys-pill{active_cls}" type="button" data-system="{html.escape(sys["id"])}" '
            f'style="--node-accent: {sys["accent"]}" aria-pressed="{"true" if idx == 0 else "false"}">'
            f'<span class="pill-dot" style="background:{sys["accent"]}"></span>'
            f'<code>{html.escape(sys["name"])}</code>'
            f"</button>"
        )
    return "\n        ".join(pills)


def render_matrix_rows() -> str:
    rows: list[str] = []
    for sys in SYSTEMS:
        jf_tags = " ".join(
            f'<span class="jf-chip">{html.escape(jf.split(" · ")[0])}</span>'
            for jf in sys["job_families"]
        )
        rows.append(
            f"""          <tr data-row-system="{html.escape(sys['id'])}">
            <td>
              <div class="table-sys">
                <span class="pill-dot" style="background:{sys['accent']}"></span>
                <div>
                  <a href="{html.escape(sys['repo_url'])}" target="_blank" rel="noopener noreferrer"><code>{html.escape(sys['name'])}</code></a>
                  <div class="table-stage">{html.escape(sys['stage'])}</div>
                </div>
              </div>
            </td>
            <td>{html.escape(sys['core_invariant'])}</td>
            <td>{html.escape(sys['failure_mode_blocked'])}</td>
            <td><span class="proof-chip">{html.escape(sys['proof'])}</span></td>
            <td><div class="jf-row">{jf_tags}</div></td>
          </tr>"""
        )
    return "\n".join(rows)


def render_html() -> str:
    systems_json = json.dumps(SYSTEMS, ensure_ascii=False)
    selector_pills = render_selector_pills()
    matrix_rows = render_matrix_rows()

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>6-System Flagship Architecture &amp; Control Plane Walkthrough · AI Engineering Portfolio</title>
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
      background: var(--accent);
      box-shadow: 0 0 0 4px var(--accent-soft);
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
      font-size: 0.76rem;
      font-weight: 700;
      color: var(--green);
      background: var(--green-soft);
      border: 1px solid var(--green);
      border-radius: 999px;
      padding: 0.2rem 0.65rem;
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

    .section-header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 0.6rem;
      margin-bottom: 0.75rem;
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

    .diagram-card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 1.25rem;
      box-shadow: var(--shadow);
    }}

    .svg-wrap {{
      width: 100%;
      overflow-x: auto;
      border-radius: 12px;
      background: var(--bg-elev);
      border: 1px solid var(--border);
      padding: 0.75rem;
    }}

    svg.arch-svg {{
      width: 100%;
      min-width: 860px;
      height: auto;
      display: block;
    }}

    .arch-node {{
      cursor: pointer;
      transition: transform 0.15s ease, opacity 0.15s ease;
    }}

    .arch-node:hover .node-box {{
      stroke-width: 2.6;
      filter: brightness(1.06);
    }}

    .arch-node.active .node-box {{
      stroke-width: 3.2;
    }}

    .arch-node.active .node-glow {{
      opacity: 0.22;
    }}

    .node-glow {{
      opacity: 0;
      transition: opacity 0.18s ease;
    }}

    .pill-bar {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      margin-top: 1rem;
    }}

    .sys-pill {{
      display: inline-flex;
      align-items: center;
      gap: 0.45rem;
      padding: 0.42rem 0.75rem;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--bg-subtle);
      color: var(--text);
      font-family: var(--font-sans);
      font-size: 0.82rem;
      font-weight: 600;
      cursor: pointer;
      transition: border-color 0.15s ease, background 0.15s ease, transform 0.12s ease;
    }}

    .sys-pill code {{
      background: transparent;
      border: none;
      padding: 0;
      font-size: 0.84rem;
      color: inherit;
    }}

    .sys-pill:hover {{
      border-color: var(--node-accent, var(--accent));
      transform: translateY(-1px);
    }}

    .sys-pill.active {{
      border-color: var(--node-accent, var(--accent));
      background: var(--bg-elev);
      box-shadow: 0 0 0 2px var(--accent-soft);
    }}

    .pill-dot {{
      width: 9px;
      height: 9px;
      border-radius: 999px;
      display: inline-block;
      flex-shrink: 0;
    }}

    .inspector-card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent);
      border-radius: 16px;
      padding: 1.4rem 1.6rem;
      box-shadow: var(--shadow);
      display: grid;
      grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
      gap: 1.35rem;
    }}

    .inspector-top {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.55rem;
      margin-bottom: 0.45rem;
    }}

    .stage-pill {{
      font-family: var(--font-mono);
      font-size: 0.74rem;
      font-weight: 700;
      padding: 0.18rem 0.55rem;
      border-radius: 6px;
      background: var(--bg-subtle);
      border: 1px solid var(--border);
    }}

    .proof-chip {{
      font-family: var(--font-mono);
      font-size: 0.74rem;
      color: var(--green);
      background: var(--green-soft);
      border: 1px solid var(--green);
      border-radius: 6px;
      padding: 0.18rem 0.52rem;
      display: inline-block;
    }}

    .inspector-title {{
      margin: 0.2rem 0 0.55rem;
      font-size: 1.35rem;
      letter-spacing: -0.015em;
    }}

    .inspector-label {{
      font-family: var(--font-mono);
      font-size: 0.73rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-muted);
      margin: 0.9rem 0 0.35rem;
    }}

    .inspector-plain {{
      margin: 0;
      font-size: 0.94rem;
      color: var(--text);
    }}

    .inv-list {{
      margin: 0;
      padding-left: 1.15rem;
      font-size: 0.88rem;
      color: var(--text);
    }}

    .inv-list li {{
      margin-bottom: 0.38rem;
    }}

    .failure-box {{
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 0.75rem 0.9rem;
      font-size: 0.86rem;
      color: var(--text-muted);
    }}

    .jf-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
    }}

    .jf-chip {{
      font-family: var(--font-mono);
      font-size: 0.74rem;
      font-weight: 600;
      padding: 0.18rem 0.5rem;
      border-radius: 6px;
      background: var(--accent-soft);
      border: 1px solid var(--accent);
      color: var(--text);
    }}

    .inspector-actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.55rem;
      margin-top: 1.1rem;
    }}

    .table-card {{
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 1.25rem;
      box-shadow: var(--shadow);
      overflow-x: auto;
    }}

    table {{
      width: 100%;
      border-collapse: collapse;
      min-width: 820px;
      font-size: 0.86rem;
    }}

    th {{
      text-align: left;
      font-family: var(--font-mono);
      font-size: 0.74rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--text-muted);
      border-bottom: 1px solid var(--border);
      padding: 0.7rem 0.65rem;
      background: var(--bg-subtle);
    }}

    td {{
      padding: 0.78rem 0.65rem;
      border-bottom: 1px solid var(--border);
      vertical-align: top;
    }}

    tbody tr {{
      cursor: pointer;
      transition: background 0.12s ease;
    }}

    tbody tr:hover {{
      background: var(--bg-subtle);
    }}

    tbody tr.active-row {{
      background: var(--accent-soft);
    }}

    .table-sys {{
      display: flex;
      align-items: flex-start;
      gap: 0.5rem;
    }}

    .table-stage {{
      font-size: 0.74rem;
      color: var(--text-muted);
      margin-top: 0.18rem;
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

    @media (max-width: 960px) {{
      .inspector-card {{
        grid-template-columns: 1fr;
      }}
    }}

    @media print {{
      .topbar, .pill-bar, .inspector-actions, #themeToggle {{
        display: none !important;
      }}
      body, .hero, .diagram-card, .inspector-card, .table-card {{
        background: #ffffff !important;
        color: #0f172a !important;
        box-shadow: none !important;
        border-color: #cbd5e1 !important;
      }}
      .container {{
        max-width: 100%;
        padding: 0.5rem;
      }}
      svg.arch-svg {{
        min-width: 0;
      }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <span class="brand-dot" aria-hidden="true"></span>
      <div>
        <h1>Flagship Architecture &amp; Control Plane Walkthrough</h1>
        <div class="sub">Zero-CDN Signal Desk · 6 Standalone Systems · End-to-End Request &amp; Offline Eval Loop</div>
      </div>
    </div>
    <nav class="topbar-actions" aria-label="Architecture Walkthrough Navigation">
      <a class="nav-link" href="index.html">← Portfolio Hub</a>
      <a class="nav-link" href="evidence.html">17-Track Evidence Matrix</a>
      <a class="nav-link" href="career-kit/index.html">17-Track Career Kit</a>
      <button id="printBtn" class="btn btn-sm" type="button">Print Diagram</button>
      <button id="themeToggle" class="btn btn-sm" type="button" aria-label="Toggle light and dark theme">Light Mode</button>
    </nav>
  </header>

  <main class="container">
    <section class="hero">
      <span class="hero-eyebrow">End-to-End Enterprise AI Control Plane · Click Any Node to Inspect</span>
      <h2>How Six Standalone AI Infrastructure Systems Form One Production Control Plane</h2>
      <p>
        Trace a single enterprise request from ingress security screening through multi-tenant routing,
        grounded citation verification, HIPAA clinical audit sign-off, and streaming GPU serving—plus the
        offline post-training loop that turns audited traces into leak-free DPO checkpoints.
      </p>
    </section>

    <section aria-labelledby="diagram-heading">
      <div class="section-header">
        <h2 id="diagram-heading">1. End-to-End Request Flow &amp; Offline Alignment Loop</h2>
        <span class="hint">Click any system box in the SVG or any pill below</span>
      </div>
      <div class="diagram-card">
        <div class="svg-wrap">
          <svg class="arch-svg" viewBox="0 0 1120 430" role="img" aria-label="Enterprise AI Control Plane Architecture Diagram across 6 flagship systems">
            <defs>
              <marker id="arrowAccent" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--accent)" />
              </marker>
              <marker id="arrowPurple" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#a78bfa" />
              </marker>
            </defs>

            <!-- Background lane bands -->
            <rect x="14" y="14" width="1092" height="250" rx="14" fill="var(--bg-subtle)" fill-opacity="0.45" stroke="var(--border)" stroke-dasharray="4 4" />
            <text x="30" y="36" fill="var(--text-muted)" font-family="var(--font-mono)" font-size="11" font-weight="700">ONLINE REQUEST PATH (SYNC HTTP + STREAMING SSE + SHA-256 RECEIPTS)</text>

            <rect x="14" y="282" width="1092" height="134" rx="14" fill="var(--bg-subtle)" fill-opacity="0.35" stroke="var(--border)" stroke-dasharray="4 4" />
            <text x="30" y="304" fill="var(--text-muted)" font-family="var(--font-mono)" font-size="11" font-weight="700">OFFLINE POST-TRAINING &amp; REGRESSION-BLOCKING EVAL LOOP</text>

            <!-- Client Ingress Badge -->
            <rect x="28" y="114" width="92" height="62" rx="10" fill="var(--bg-card)" stroke="var(--border)" stroke-width="1.5" />
            <text x="74" y="141" text-anchor="middle" fill="var(--text)" font-family="var(--font-sans)" font-size="12" font-weight="700">Client /</text>
            <text x="74" y="158" text-anchor="middle" fill="var(--text-muted)" font-family="var(--font-mono)" font-size="10">Tenant API</text>

            <!-- Flow Arrows: Online Path -->
            <line x1="120" y1="145" x2="152" y2="145" stroke="var(--accent)" stroke-width="2.2" marker-end="url(#arrowAccent)" />
            <line x1="354" y1="145" x2="390" y2="145" stroke="var(--accent)" stroke-width="2.2" marker-end="url(#arrowAccent)" />

            <!-- Branch from Mesh to VeriCite & Clinical -->
            <path d="M 602 126 C 622 126, 620 96, 642 96" fill="none" stroke="var(--accent)" stroke-width="2.2" marker-end="url(#arrowAccent)" />
            <path d="M 602 164 C 622 164, 620 198, 642 198" fill="none" stroke="var(--accent)" stroke-width="2.2" marker-end="url(#arrowAccent)" />

            <!-- Merge from VeriCite & Clinical to InferLens -->
            <path d="M 856 96 C 878 96, 876 126, 896 126" fill="none" stroke="var(--accent)" stroke-width="2.2" marker-end="url(#arrowAccent)" />
            <path d="M 856 198 C 878 198, 876 164, 896 164" fill="none" stroke="var(--accent)" stroke-width="2.2" marker-end="url(#arrowAccent)" />

            <!-- Offline Feedback Arrows -->
            <path d="M 498 206 L 498 318" fill="none" stroke="#a78bfa" stroke-width="2" stroke-dasharray="5 4" marker-end="url(#arrowPurple)" />
            <text x="506" y="254" fill="var(--text-muted)" font-family="var(--font-mono)" font-size="10">audited traces &amp; receipts</text>

            <path d="M 748 240 L 748 358 L 690 358" fill="none" stroke="#a78bfa" stroke-width="2" stroke-dasharray="5 4" marker-end="url(#arrowPurple)" />
            <text x="756" y="274" fill="var(--text-muted)" font-family="var(--font-mono)" font-size="10">HITL corrections</text>

            <path d="M 684 374 L 994 374 L 994 210" fill="none" stroke="#a78bfa" stroke-width="2.2" marker-end="url(#arrowPurple)" />
            <text x="838" y="366" text-anchor="middle" fill="var(--text-muted)" font-family="var(--font-mono)" font-size="10">eval-gated DPO/LoRA checkpoint promotion</text>

            <!-- NODE 1: trustplane-firewall -->
            <g class="arch-node active" data-system="trustplane-firewall" tabindex="0" role="button" aria-label="Inspect trustplane-firewall">
              <rect class="node-glow" x="150" y="84" width="208" height="122" rx="14" fill="#f87171" />
              <rect class="node-box" x="156" y="90" width="196" height="110" rx="12" fill="var(--bg-card)" stroke="#f87171" stroke-width="2" />
              <text x="170" y="112" fill="#f87171" font-family="var(--font-mono)" font-size="10" font-weight="700">HOP 1 · INGRESS SECURITY</text>
              <text x="170" y="134" fill="var(--text)" font-family="var(--font-mono)" font-size="13" font-weight="700">trustplane-firewall</text>
              <text x="170" y="154" fill="var(--text-muted)" font-family="var(--font-sans)" font-size="11">Prompt-Injection &amp; PII Redaction</text>
              <text x="170" y="170" fill="var(--text-muted)" font-family="var(--font-sans)" font-size="11">Zero-Leak BYOK · Signed MCP</text>
              <text x="170" y="190" fill="var(--green)" font-family="var(--font-mono)" font-size="10">ASR 2.38% · FPR 0.00%</text>
            </g>

            <!-- NODE 2: ai-platform-mesh -->
            <g class="arch-node" data-system="ai-platform-mesh" tabindex="0" role="button" aria-label="Inspect ai-platform-mesh">
              <rect class="node-glow" x="388" y="84" width="218" height="122" rx="14" fill="#38bdf8" />
              <rect class="node-box" x="394" y="90" width="206" height="110" rx="12" fill="var(--bg-card)" stroke="#38bdf8" stroke-width="2" />
              <text x="408" y="112" fill="#38bdf8" font-family="var(--font-mono)" font-size="10" font-weight="700">HOP 2 · CONTROL PLANE</text>
              <text x="408" y="134" fill="var(--text)" font-family="var(--font-mono)" font-size="13" font-weight="700">ai-platform-mesh</text>
              <text x="408" y="154" fill="var(--text-muted)" font-family="var(--font-sans)" font-size="11">Tenant Routing · Replay Diff</text>
              <text x="408" y="170" fill="var(--text-muted)" font-family="var(--font-sans)" font-size="11">FinOps Caps · 24-Probe CI Gate</text>
              <text x="408" y="190" fill="var(--green)" font-family="var(--font-mono)" font-size="10">6-Hop HTTP · SHA-256 Receipts</text>
            </g>

            <!-- NODE 3A: vericite-rag -->
            <g class="arch-node" data-system="vericite-rag" tabindex="0" role="button" aria-label="Inspect vericite-rag">
              <rect class="node-glow" x="640" y="48" width="220" height="94" rx="14" fill="#34d399" />
              <rect class="node-box" x="646" y="54" width="208" height="82" rx="12" fill="var(--bg-card)" stroke="#34d399" stroke-width="2" />
              <text x="660" y="73" fill="#34d399" font-family="var(--font-mono)" font-size="10" font-weight="700">HOP 3A · GROUNDED RAG</text>
              <text x="660" y="93" fill="var(--text)" font-family="var(--font-mono)" font-size="13" font-weight="700">vericite-rag</text>
              <text x="660" y="110" fill="var(--text-muted)" font-family="var(--font-sans)" font-size="11">Hybrid Retrieval · Span Citations</text>
              <text x="660" y="126" fill="var(--green)" font-family="var(--font-mono)" font-size="10">Recall@5 0.9722 · MRR 1.00</text>
            </g>

            <!-- NODE 3B: clinical-audit-workbench -->
            <g class="arch-node" data-system="clinical-audit-workbench" tabindex="0" role="button" aria-label="Inspect clinical-audit-workbench">
              <rect class="node-glow" x="640" y="150" width="220" height="94" rx="14" fill="#2dd4bf" />
              <rect class="node-box" x="646" y="156" width="208" height="82" rx="12" fill="var(--bg-card)" stroke="#2dd4bf" stroke-width="2" />
              <text x="660" y="175" fill="#2dd4bf" font-family="var(--font-mono)" font-size="10" font-weight="700">HOP 3B · CLINICAL AUDIT</text>
              <text x="660" y="195" fill="var(--text)" font-family="var(--font-mono)" font-size="12.5" font-weight="700">clinical-audit-workbench</text>
              <text x="660" y="212" fill="var(--text-muted)" font-family="var(--font-sans)" font-size="11">HIPAA De-ID · HITL · Merkle Vault</text>
              <text x="660" y="228" fill="var(--green)" font-family="var(--font-mono)" font-size="10">FDA 21 CFR 11 / EU AI Act</text>
            </g>

            <!-- NODE 4: inferlens-bench -->
            <g class="arch-node" data-system="inferlens-bench" tabindex="0" role="button" aria-label="Inspect inferlens-bench">
              <rect class="node-glow" x="894" y="84" width="202" height="122" rx="14" fill="#f59e0b" />
              <rect class="node-box" x="900" y="90" width="190" height="110" rx="12" fill="var(--bg-card)" stroke="#f59e0b" stroke-width="2" />
              <text x="914" y="112" fill="#f59e0b" font-family="var(--font-mono)" font-size="10" font-weight="700">HOP 4 · SERVING &amp; BENCH</text>
              <text x="914" y="134" fill="var(--text)" font-family="var(--font-mono)" font-size="13" font-weight="700">inferlens-bench</text>
              <text x="914" y="154" fill="var(--text-muted)" font-family="var(--font-sans)" font-size="11">TTFT / TPOT / Quantization</text>
              <text x="914" y="170" fill="var(--text-muted)" font-family="var(--font-sans)" font-size="11">Multi-Cloud · Circuit Breaker</text>
              <text x="914" y="190" fill="var(--green)" font-family="var(--font-mono)" font-size="10">KV-Cache &amp; Roofline Planner</text>
            </g>

            <!-- NODE 5: dataforge-align -->
            <g class="arch-node" data-system="dataforge-align" tabindex="0" role="button" aria-label="Inspect dataforge-align">
              <rect class="node-glow" x="308" y="314" width="380" height="88" rx="14" fill="#a78bfa" />
              <rect class="node-box" x="314" y="320" width="368" height="76" rx="12" fill="var(--bg-card)" stroke="#a78bfa" stroke-width="2" />
              <text x="330" y="340" fill="#a78bfa" font-family="var(--font-mono)" font-size="10" font-weight="700">OFFLINE ALIGNMENT &amp; RELEASE GATE</text>
              <text x="330" y="361" fill="var(--text)" font-family="var(--font-mono)" font-size="13.5" font-weight="700">dataforge-align</text>
              <text x="478" y="361" fill="var(--green)" font-family="var(--font-mono)" font-size="10.5">DPO Sweep 100% Holdout</text>
              <text x="330" y="381" fill="var(--text-muted)" font-family="var(--font-sans)" font-size="11">MinHash Dedup · 8/13-Gram Leakage Quarantine · DPO/LoRA Eval Gates</text>
            </g>
          </svg>
        </div>

        <div class="pill-bar" role="tablist" aria-label="Select flagship system">
        {selector_pills}
        </div>
      </div>
    </section>

    <section aria-labelledby="inspector-heading">
      <div class="section-header">
        <h2 id="inspector-heading">2. Click-a-Node System Inspector</h2>
        <span class="hint">Live detail view synchronized with diagram &amp; matrix</span>
      </div>
      <div id="inspectorCard" class="inspector-card" aria-live="polite">
        <div>
          <div class="inspector-top">
            <span id="inspStage" class="stage-pill"></span>
            <span id="inspProof" class="proof-chip"></span>
          </div>
          <h3 id="inspTitle" class="inspector-title"></h3>
          <div class="inspector-label">Problem Solved in Plain English</div>
          <p id="inspPlain" class="inspector-plain"></p>

          <div class="inspector-label">Primary Failure Modes Blocked</div>
          <div id="inspFailure" class="failure-box"></div>

          <div class="inspector-actions">
            <a id="inspRepoLink" class="btn btn-primary btn-sm" href="#" target="_blank" rel="noopener noreferrer">Open GitHub Repository ↗</a>
            <a class="btn btn-sm" href="career-kit/index.html">Open 17-Track Career Kit →</a>
            <a class="btn btn-sm" href="evidence.html">View Evidence Matrix →</a>
          </div>
        </div>
        <div>
          <div class="inspector-label" style="margin-top: 0;">Production Invariants Enforced</div>
          <ul id="inspInvariants" class="inv-list"></ul>

          <div class="inspector-label">Mapped AI Job Families</div>
          <div id="inspJobFamilies" class="jf-row"></div>
        </div>
      </div>
    </section>

    <section aria-labelledby="matrix-heading">
      <div class="section-header">
        <h2 id="matrix-heading">3. System-by-System Invariant &amp; Failure-Mode Matrix</h2>
        <span class="hint">Click any row to inspect that system above</span>
      </div>
      <div class="table-card">
        <table>
          <thead>
            <tr>
              <th>System &amp; Stage</th>
              <th>Core Production Invariant</th>
              <th>Failure Modes Blocked</th>
              <th>Verification Proof</th>
              <th>Job Families</th>
            </tr>
          </thead>
          <tbody>
{matrix_rows}
          </tbody>
        </table>
      </div>
    </section>

    <footer>
      <span>AI Engineering Portfolio · 6-System Flagship Architecture Walkthrough (<code>docs/architecture.html</code>)</span>
      <span>
        <a href="index.html">Portfolio Hub</a> ·
        <a href="evidence.html">17-Track Evidence Matrix</a> ·
        <a href="career-kit/index.html">17-Track Career Command Center</a>
      </span>
    </footer>
  </main>

  <script>
    (() => {{
      const SYSTEMS = {systems_json};
      const byId = Object.fromEntries(SYSTEMS.map((s) => [s.id, s]));

      const inspectorCard = document.getElementById("inspectorCard");
      const inspStage = document.getElementById("inspStage");
      const inspProof = document.getElementById("inspProof");
      const inspTitle = document.getElementById("inspTitle");
      const inspPlain = document.getElementById("inspPlain");
      const inspFailure = document.getElementById("inspFailure");
      const inspInvariants = document.getElementById("inspInvariants");
      const inspJobFamilies = document.getElementById("inspJobFamilies");
      const inspRepoLink = document.getElementById("inspRepoLink");

      const svgNodes = Array.from(document.querySelectorAll(".arch-node[data-system]"));
      const pills = Array.from(document.querySelectorAll(".sys-pill[data-system]"));
      const rows = Array.from(document.querySelectorAll("tr[data-row-system]"));

      function selectSystem(id) {{
        const sys = byId[id] || SYSTEMS[0];
        inspectorCard.style.borderLeftColor = sys.accent;
        inspStage.textContent = sys.stage;
        inspProof.textContent = sys.proof;
        inspTitle.innerHTML = "";
        const codeEl = document.createElement("code");
        codeEl.textContent = sys.name;
        inspTitle.appendChild(codeEl);
        inspTitle.appendChild(document.createTextNode(" — " + sys.short_role));
        inspPlain.textContent = sys.plain_english;
        inspFailure.textContent = sys.failure_mode_blocked;
        inspRepoLink.href = sys.repo_url;

        inspInvariants.innerHTML = "";
        for (const item of sys.invariants) {{
          const li = document.createElement("li");
          li.textContent = item;
          inspInvariants.appendChild(li);
        }}

        inspJobFamilies.innerHTML = "";
        for (const jf of sys.job_families) {{
          const span = document.createElement("span");
          span.className = "jf-chip";
          span.textContent = jf;
          inspJobFamilies.appendChild(span);
        }}

        for (const node of svgNodes) {{
          node.classList.toggle("active", node.dataset.system === sys.id);
        }}
        for (const pill of pills) {{
          const isActive = pill.dataset.system === sys.id;
          pill.classList.toggle("active", isActive);
          pill.setAttribute("aria-pressed", isActive ? "true" : "false");
        }}
        for (const row of rows) {{
          row.classList.toggle("active-row", row.dataset.rowSystem === sys.id);
        }}
      }}

      for (const node of svgNodes) {{
        node.addEventListener("click", () => selectSystem(node.dataset.system));
        node.addEventListener("keydown", (e) => {{
          if (e.key === "Enter" || e.key === " ") {{
            e.preventDefault();
            selectSystem(node.dataset.system);
          }}
        }});
      }}

      for (const pill of pills) {{
        pill.addEventListener("click", () => selectSystem(pill.dataset.system));
      }}

      for (const row of rows) {{
        row.addEventListener("click", (e) => {{
          if (e.target.closest("a")) return;
          selectSystem(row.dataset.rowSystem);
          inspectorCard.scrollIntoView({{ behavior: "smooth", block: "nearest" }});
        }});
      }}

      selectSystem(SYSTEMS[0].id);

      const printBtn = document.getElementById("printBtn");
      printBtn.addEventListener("click", () => window.print());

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
    html_doc = render_html()
    OUTPUT_HTML.write_text(html_doc, encoding="utf-8")
    print(f"Wrote {OUTPUT_HTML} ({len(html_doc):,} bytes) covering {len(SYSTEMS)} flagship systems.")


if __name__ == "__main__":
    main()
