"""Deterministically generate docs/career-kit/case-study-studio.html.

Builds a zero-CDN, Signal Desk Ink-and-Paper 30/60/90-Day Execution Plan &
1-Page System Design Take-Home Memo Studio covering all 17 career tracks
(JF01-JF12, NE01-NE05) and all 9 standalone proof repos, with US Letter / A4
print-ready CSS, 1-click Copy Markdown / Download .md, and localStorage state.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

from build_all_track_apply_packs import GITHUB_OWNER, PORTFOLIO_BASE, TRACKS  # noqa: E402

OUT_PATH = REPO_ROOT / "docs" / "career-kit" / "case-study-studio.html"

COMPANY_PRESETS: list[dict[str, str]] = [
    {
        "id": "nvidia",
        "company": "Nvidia",
        "team": "Accelerated Computing & Inference Kernel Engineering",
        "recommended_track": "JF06",
        "context": "H100/B200 memory-bandwidth efficiency, Triton/TensorRT-LLM kernel fusion, and deterministic roofline validation.",
    },
    {
        "id": "capital-one",
        "company": "Capital One",
        "team": "Enterprise AI Platform, FinOps & Model Risk",
        "recommended_track": "JF05",
        "context": "Multi-tenant LLM routing under SR 11-7 governance, hard per-tenant spend caps, and zero-leak audit receipts.",
    },
    {
        "id": "booz-allen",
        "company": "Booz Allen",
        "team": "Mission AI, Defense & Air-Gapped Systems",
        "recommended_track": "NE05",
        "context": "Zero-CDN air-gapped deployment under FedRAMP/CMMC controls, prompt-injection defense, and deterministic safety envelopes.",
    },
    {
        "id": "varian",
        "company": "Varian Medical",
        "team": "Clinical AI, Regulated Workflows & Quality Systems",
        "recommended_track": "JF10",
        "context": "HIPAA Safe Harbor PHI redaction, 21 CFR Part 11 tamper-evident audit trails, and citation-verified clinical abstention.",
    },
    {
        "id": "state-street",
        "company": "State Street",
        "team": "AI Governance, Institutional FinOps & Research Platform",
        "recommended_track": "NE03",
        "context": "Institutional risk controls, GPU capacity TCO modeling, and citation-grounded research workflows with human sign-off.",
    },
    {
        "id": "visa",
        "company": "Visa",
        "team": "Applied AI, Trust & Low-Latency Risk Systems",
        "recommended_track": "JF09",
        "context": "Sub-50ms control-plane latency, inline adversarial prompt-injection shields, and cryptographic decision receipts.",
    },
]

PROOF_REPO_CATALOG: dict[str, dict[str, Any]] = {
    "ai-platform-mesh": {
        "slug": "ai-platform-mesh",
        "title": "AI Platform Mesh",
        "domain": "Multi-Tenant Control Plane & Agentic Runtime",
        "repo_url": f"{GITHUB_OWNER}/ai-platform-mesh",
        "demo_url": "https://mehtama1234.github.io/ai-platform-mesh/",
        "receipt": "24/24 pre-release gates, 41 ms p95 routing latency, hard HTTP 429 tenant spend caps, memory-only BYOK, SHA-256 Proof Receipts.",
        "failure_mode": "Runaway agent loops & unbudgeted tenant spend",
        "blast_radius": "Token bill spikes, silent policy drift, and un-auditable tool execution across shared tenants.",
        "control": "Pre-release 24-gate CI suite, inline HTTP 429 spend circuit breaker, 3-role human sign-off, and SHA-256 Proof Receipts.",
    },
    "trustplane-firewall": {
        "slug": "trustplane-firewall",
        "title": "TrustPlane Firewall",
        "domain": "Runtime Prompt-Injection & Policy Shield",
        "repo_url": f"{GITHUB_OWNER}/trustplane-firewall",
        "demo_url": "https://mehtama1234.github.io/trustplane-firewall/",
        "receipt": "41/42 adversarial probes blocked, 1 known bypass explicitly logged, 64/64 deterministic tests passing.",
        "failure_mode": "Indirect prompt injection & tool-call hijacking",
        "blast_radius": "Unauthorized data exfiltration, policy override, or unsafe downstream API execution.",
        "control": "Inline prompt-injection & policy shield with explicit residual-risk logging for defense-in-depth escalation.",
    },
    "inferlens-bench": {
        "slug": "inferlens-bench",
        "title": "InferLens Bench",
        "domain": "Inference Roofline, KV-Cache & Failover Economics",
        "repo_url": f"{GITHUB_OWNER}/inferlens-bench",
        "demo_url": "https://mehtama1234.github.io/inferlens-bench/",
        "receipt": "Deterministic prefill/decode roofline, exact KV-cache sizing, and multi-region failover cost per 1M tokens.",
        "failure_mode": "KV-cache OOM & tail-latency collapse under burst traffic",
        "blast_radius": "p99 latency breaches, dropped requests, and over-provisioned GPU fleet OpEx.",
        "control": "Analytical roofline + KV-cache memory envelope sizing and active-active vs. warm-standby failover TCO bounds.",
    },
    "vericite-rag": {
        "slug": "vericite-rag",
        "title": "VeriCite RAG",
        "domain": "Citation-Verified Retrieval & Abstention",
        "repo_url": f"{GITHUB_OWNER}/vericite-rag",
        "demo_url": "https://mehtama1234.github.io/vericite-rag/",
        "receipt": "Strict span-level citation verification with deterministic abstention and human-reviewer escalation packets.",
        "failure_mode": "Unsupported hallucinations presented with high confidence",
        "blast_radius": "Erroneous customer, legal, or clinical advice with zero source traceability.",
        "control": "Claim-to-span citation verifier that forces deterministic abstention and queues a structured human review packet.",
    },
    "clinical-audit-workbench": {
        "slug": "clinical-audit-workbench",
        "title": "Clinical Audit Workbench",
        "domain": "HIPAA Safe Harbor & 21 CFR Part 11",
        "repo_url": f"{GITHUB_OWNER}/clinical-audit-workbench",
        "demo_url": "https://mehtama1234.github.io/clinical-audit-workbench/",
        "receipt": "Deterministic HIPAA Safe Harbor PHI redaction + 21 CFR Part 11 hash-chained tamper-evident audit exports.",
        "failure_mode": "PHI/PII leakage & non-compliant audit logs",
        "blast_radius": "HIPAA breach exposure, failed GxP/FDA inspection, and inability to reconstruct model decisions.",
        "control": "Automated Safe Harbor identifier redaction paired with hash-chained 21 CFR Part 11 audit export bundles.",
    },
    "dataforge-align": {
        "slug": "dataforge-align",
        "title": "DataForge Align",
        "domain": "Preference Data Curation & Controlled DPO Sweep",
        "repo_url": f"{GITHUB_OWNER}/dataforge-align",
        "demo_url": "https://mehtama1234.github.io/dataforge-align/",
        "receipt": "Uncleaned pairs drop holdout accuracy 100% -> 81.25%; cleaning holds 100% (+18.75 pts) and cuts holdout loss 6x.",
        "failure_mode": "Noisy preference labels poisoning DPO/RLHF alignment",
        "blast_radius": "Silent model regression under stronger optimization, wasted GPU training hours, and reward hacking.",
        "control": "Deterministic preference-pair hygiene pipeline verified via controlled DPO ablation before cluster spend.",
    },
    "triton-kernel-lab": {
        "slug": "triton-kernel-lab",
        "title": "Triton Kernel Lab",
        "domain": "Fused GPU Kernels & H100/B200 Roofline",
        "repo_url": f"{GITHUB_OWNER}/triton-kernel-lab",
        "demo_url": "https://mehtama1234.github.io/triton-kernel-lab/",
        "receipt": "@triton.jit fused RMSNorm (2.5x HBM reduction) and SRAM-tiled FlashAttention (33.0x HBM reduction, max_abs_err < 1e-12).",
        "failure_mode": "HBM bandwidth starvation & numerical drift in custom kernels",
        "blast_radius": "Sub-20% GPU utilization, inflated training/inference cost, and NaN/precision divergence across sequences.",
        "control": "SRAM-tiled online-softmax fusion with bit/numerical equivalence gates (max_abs_err < 1e-12) and H100/B200 roofline checks.",
    },
    "silicon-roofline-rtl": {
        "slug": "silicon-roofline-rtl",
        "title": "Silicon Roofline RTL",
        "domain": "Synthesizable SystemVerilog Systolic Array & 7nm Energy",
        "repo_url": f"{GITHUB_OWNER}/silicon-roofline-rtl",
        "demo_url": "https://mehtama1234.github.io/silicon-roofline-rtl/",
        "receipt": "SystemVerilog 4x4 INT8 systolic array (mac_pe.sv, systolic_4x4.sv), 0 bit mismatches, 11.9x 7nm WS energy savings.",
        "failure_mode": "Off-chip DRAM energy bottleneck & signed INT8 accumulation bugs",
        "blast_radius": "Thermal throttling, missed PPA targets, and silent overflow on signed -128..127 edge cases.",
        "control": "Weight-stationary systolic dataflow verified cycle-for-cycle (0 bit mismatches) with 7nm energy-per-op accounting.",
    },
    "physai-safety-sim": {
        "slug": "physai-safety-sim",
        "title": "PhysAI Safety Sim",
        "domain": "Control Barrier Function Shield & ROS2 Telemetry",
        "repo_url": f"{GITHUB_OWNER}/physai-safety-sim",
        "demo_url": "https://mehtama1234.github.io/physai-safety-sim/",
        "receipt": "Stopping-distance CBF safety shield: 100.0% (200/200) episode safety vs. 0.95^20 = 35.85% compounding failure law.",
        "failure_mode": "Compounding per-step policy errors in closed-loop physical control",
        "blast_radius": "Constraint violations across 20-step horizons (64.15% unshielded failure rate) and unsafe actuator commands.",
        "control": "Deterministic stopping-distance Control Barrier Function (CBF) override with ROS2 JSONL intervention telemetry.",
    },
}

TRACK_BLUEPRINTS: dict[str, dict[str, Any]] = {
    "JF01": {
        "plan_30": [
            "Audit pre-training and preference data pipelines for duplicate, contaminated, and label-noisy shards before allocating cluster hours.",
            "Establish deterministic holdout eval gates and small-scale scaling-law ablations modeled on dataforge-align.",
            "Profile baseline attention and norm ops against H100/B200 HBM roofline bounds to locate memory-bound stalls.",
        ],
        "gate_30": "Zero unverified shards entering training runs; baseline data-hygiene and roofline telemetry signed off.",
        "plan_60": [
            "Deploy automated data-curation filters and fused kernel paths (RMSNorm 2.5x / FlashAttention 33.0x HBM reduction patterns) with numerical parity checks (max_abs_err < 1e-12).",
            "Wire automated checkpoint regression suites catching loss spikes and alignment drift before full-scale promotion.",
            "Publish cost-per-useful-token and MFU tracking dashboards separating compute spend from data-quality waste.",
        ],
        "gate_60": "Cleaned datasets and fused kernels pass numerical equivalence and holdout-loss reduction gates in CI.",
        "plan_90": [
            "Deliver executive P&L readouts tying data-curation ROI and kernel HBM savings to reduced GPU-hour burn.",
            "Lock in a recurring regression flywheel where every failed eval automatically generates a curated training-data fix.",
            "Hand off reproducible runbooks, SHA-256 dataset manifests, and clear model-capability boundaries.",
        ],
        "gate_90": "Repeatable pre-training & alignment release cadence with Finance and Research sign-off.",
        "design_thesis": "Maximize model quality per GPU-hour by enforcing deterministic data-hygiene gates before optimization and eliminating HBM bandwidth bottlenecks via SRAM-tiled kernel fusion.",
        "topology": "Raw Corpus -> Dedup & Preference Hygiene Gate (dataforge-align) -> Fused Triton/PyTorch Kernels (triton-kernel-lab) -> Holdout Eval & Roofline Telemetry (inferlens-bench).",
        "economics": "Target >15% effective GPU-hour reduction via HBM traffic cuts (2.5x-33.0x analytical kernel bounds) and 6x lower holdout loss from pre-training/DPO data cleaning.",
    },
    "JF02": {
        "plan_30": [
            "Audit existing RLHF/DPO/GRPO preference datasets for annotator contradictions, length bias, and reward-hacking artifacts.",
            "Stand up a deterministic red-team and prompt-injection regression harness modeled on trustplane-firewall (41/42 probe coverage + explicit bypass tracking).",
            "Baseline current model holdout accuracy, refusal calibration, and safety-vs-helpfulness tradeoffs.",
        ],
        "gate_30": "Verified preference-data quality baseline and reproducible adversarial eval suite running in CI.",
        "plan_60": [
            "Roll out automated preference-pair cleaning before every DPO/GRPO sweep, tracking holdout accuracy recovery (+18.75 pts pattern) and loss reduction (6x pattern).",
            "Integrate inline policy shields and citation-grounding checks so post-trained checkpoints cannot ship with silent safety regressions.",
            "Instrument per-run post-training GPU cost and annotation dollar efficiency.",
        ],
        "gate_60": "Every candidate checkpoint clears automated preference-eval, safety-probe, and unit-cost gates.",
        "plan_90": [
            "Convert production failure tickets and logged bypass cases into weekly DPO/GRPO training pairs and regression tests.",
            "Present quarterly alignment P&L and residual-risk ledger to Engineering, Safety, and Product leadership.",
            "Publish explicit capability and refusal boundaries for downstream enterprise consumers.",
        ],
        "gate_90": "Closed-loop post-training flywheel with zero unlogged safety regressions.",
        "design_thesis": "Treat preference data hygiene and adversarial regression testing as first-class release gates so stronger post-training optimization improves holdout generalization instead of amplifying label noise.",
        "topology": "Preference Pairs -> Automated Cleaning & Ablation (dataforge-align) -> DPO/GRPO Trainer -> Adversarial & Grounding Gate (trustplane-firewall, vericite-rag) -> Promotion.",
        "economics": "Prevent wasted RLHF/DPO cluster sweeps by catching noisy pairs pre-run; target 4x-6x holdout loss reduction per annotation dollar.",
    },
    "JF03": {
        "plan_30": [
            "Audit live retrieval corpora, chunking boundaries, and embedding freshness across high-value customer/internal workflows.",
            "Establish a golden Q&A evaluation set measuring citation precision, recall, and unsupported-claim rate.",
            "Baseline end-to-end latency, token cost per query, and failure modes where the system guesses instead of abstaining.",
        ],
        "gate_30": "Golden retrieval eval suite and baseline hallucination/cost metrics published in CI.",
        "plan_60": [
            "Enforce span-level citation verification and deterministic abstention with human-reviewer escalation packets (vericite-rag pattern).",
            "Route all RAG calls through a metered control plane with 24/24 pre-release gates and hard per-tenant spend caps (HTTP 429).",
            "Add preference-data curation to tune rerankers and prompt templates using real abstention logs.",
        ],
        "gate_60": "Zero uncited claims shipped to production; p95 control-plane overhead held near 41 ms with enforced budget caps.",
        "plan_90": [
            "Deliver P&L impact report mapping deflection accuracy, escalation turnaround, and cost-per-resolved-query.",
            "Automate weekly regression ingestion from human-escalated abstentions back into the corpus and eval suite.",
            "Document explicit domain boundaries so users know when the assistant will abstain.",
        ],
        "gate_90": "Grounded RAG system running with signed-off accuracy, FinOps caps, and weekly eval flywheel.",
        "design_thesis": "Replace unverified generative answers with a citation-bound retrieval pipeline that deterministically abstains and escalates when source evidence is incomplete.",
        "topology": "User Query -> Hybrid Retrieval -> Span Citation Verifier & Abstention Router (vericite-rag) -> Metered Control Plane & Spend Caps (ai-platform-mesh) -> Human Escalation Queue.",
        "economics": "Keep routing overhead <= 45 ms p95, enforce hard HTTP 429 tenant caps, and cut costly hallucination rework via deterministic abstention.",
    },
    "JF04": {
        "plan_30": [
            "Inventory all agent tool permissions, MCP connectors, retry loops, and unbounded token-spend paths.",
            "Deploy deterministic tool-call sandboxing and baseline 24-gate pre-release contract tests (ai-platform-mesh pattern).",
            "Run adversarial prompt-injection probes against tool-calling workflows to document baseline bypass risk.",
        ],
        "gate_30": "Complete tool-permission manifest, baseline eval harness, and documented injection risk profile.",
        "plan_60": [
            "Enforce hard per-tenant and per-session spend caps (HTTP 429), max-step circuit breakers, and inline prompt-injection shielding (trustplane-firewall 41/42 block pattern).",
            "Require 3-role human sign-off for high-impact write actions and emit downloadable SHA-256 Proof Receipts for every run.",
            "Bind agent research outputs to span-level citation verification before downstream execution.",
        ],
        "gate_60": "Zero unguarded write-tool paths; every agent release passes 24/24 gates and 64/64 firewall tests.",
        "plan_90": [
            "Turn production agent traces and near-misses into deterministic CI replay tests.",
            "Present P&L unit economics comparing autonomous task completion value against token, latency, and human-review cost.",
            "Finalize multi-team agent governance runbooks with InfoSec, Platform, and Product sign-off.",
        ],
        "gate_90": "Production agent harness operating under strict spend, latency, and audit-receipt guarantees.",
        "design_thesis": "Constrain autonomous agents inside a deterministic control plane with hard spend caps, inline prompt-injection shields, and cryptographic run receipts so tool execution stays auditable.",
        "topology": "Task Input -> Inline Firewall (trustplane-firewall) -> Tool Harness & Step/Spend Circuit Breaker (ai-platform-mesh) -> Citation/Schema Gate (vericite-rag) -> SHA-256 Receipt.",
        "economics": "Hard HTTP 429 session/tenant caps eliminate runaway loop spend; control-plane overhead stays near 41 ms p95.",
    },
    "JF05": {
        "plan_30": [
            "Profile current LLM serving clusters across prefill compute, decode HBM bandwidth, KV-cache utilization, and p95/p99 tail latency.",
            "Build an analytical roofline and KV-cache sizing baseline (inferlens-bench pattern) for every production model tier.",
            "Audit multi-tenant routing, rate limiting, and spend-attribution gaps across internal and external callers.",
        ],
        "gate_30": "Verified roofline & KV-cache capacity model plus per-tenant latency and cost telemetry.",
        "plan_60": [
            "Deploy deterministic control-plane routing with 41 ms p95 overhead, hard HTTP 429 tenant spend caps, and 24/24 pre-release gates (ai-platform-mesh).",
            "Optimize serving throughput with continuous batching, KV-cache budgeting, and fused kernel selection (triton-kernel-lab bounds).",
            "Validate active-active vs. warm-standby multi-region failover economics under synthetic burst loads.",
        ],
        "gate_60": "Serving platform meets p95/p99 SLOs under burst stress tests with zero runaway tenant bills.",
        "plan_90": [
            "Deliver quarterly FinOps & capacity P&L showing cost per 1M tokens, GPU utilization uplift, and failover readiness.",
            "Automate release-blocking latency and cost regression benchmarks in CI for every model or engine upgrade.",
            "Hand off self-service tenant onboarding with automated budget guardrails and SHA-256 release receipts.",
        ],
        "gate_90": "Predictable multi-tenant serving economics with Finance and SRE sign-off.",
        "design_thesis": "Stabilize tail latency and GPU OpEx by pairing analytical KV-cache/roofline capacity sizing with a hard-capped multi-tenant control plane.",
        "topology": "Tenant Request -> Budget & Policy Gate (ai-platform-mesh) -> Roofline-Sized Serving Pool (inferlens-bench) -> Fused Kernel Runtime (triton-kernel-lab) -> Failover Router.",
        "economics": "Quantify cost per 1M tokens across batch/sequence regimes; enforce hard HTTP 429 tenant budgets and right-size failover standby.",
    },
    "JF06": {
        "plan_30": [
            "Profile hot training and inference operators to separate compute-bound GEMMs from HBM-bandwidth-bound elementwise and attention ops.",
            "Build deterministic analytical roofline models for target H100/B200 accelerators (295.2 / 281.2 FLOPs/Byte ridges).",
            "Stand up bit/numerical equivalence test harnesses (max_abs_err < 1e-12 reference gates) before rewriting kernels.",
        ],
        "gate_30": "Operator bottleneck ranking, H100/B200 roofline sheet, and numerical parity CI harness live.",
        "plan_60": [
            "Ship fused @triton.jit kernels eliminating intermediate HBM round-trips (2.5x RMSNorm and 33.0x tiled FlashAttention HBM reduction patterns).",
            "Co-design quantization and memory layouts with serving/hardware teams using systolic-array energy and INT8 bounds (silicon-roofline-rtl).",
            "Integrate roofline and latency regression gates into inferlens-bench serving benchmarks.",
        ],
        "gate_60": "Fused kernels pass strict numerical equivalence in CI and deliver verified HBM traffic reductions.",
        "plan_90": [
            "Quantify cluster-wide GPU-hour and energy savings translated into annual compute P&L impact.",
            "Lock in automated kernel regression suites across sequence lengths, causal masks, and precision modes.",
            "Publish explicit hardware-profiling boundaries distinguishing analytical/CPU CI proofs from physical silicon Nsight traces.",
        ],
        "gate_90": "Production kernel library with automated numerical/roofline CI and FinOps impact sign-off.",
        "design_thesis": "Attack the HBM memory wall directly through SRAM-tiled operator fusion backed by deterministic numerical equivalence gates and H100/B200 roofline accounting.",
        "topology": "PyTorch/Compiler Graph -> Bottleneck Roofline Profiler (inferlens-bench) -> Fused Triton/CUDA Kernels (triton-kernel-lab) -> INT8/Energy Co-Design (silicon-roofline-rtl).",
        "economics": "Cut HBM traffic 2.5x-33.0x on memory-bound ops to unlock 4.5x+ analytical speedup headroom and lower cluster GPU count.",
    },
    "JF07": {
        "plan_30": [
            "Audit target workload operator mix, arithmetic intensity, and SRAM-vs-HBM data movement energy balance.",
            "Establish cycle-accurate golden Python reference models alongside synthesizable SystemVerilog building blocks (mac_pe.sv, systolic_4x4.sv pattern).",
            "Define signed INT8/FP8 edge-case verification vectors covering -128..127 saturation and overflow boundaries.",
        ],
        "gate_30": "Cycle-accurate golden reference model and 0-mismatch signed edge-case testbench running in CI.",
        "plan_60": [
            "Quantify weight-stationary vs. output-stationary dataflow energy savings (7nm 11.9x WS reuse pattern) against DRAM fetch cost.",
            "Co-verify software kernel tiling schedules (triton-kernel-lab) with hardware array dimensions and SRAM capacity.",
            "Model system-level serving throughput and TCO per watt via inferlens-bench.",
        ],
        "gate_60": "RTL modules pass 0-bit-mismatch wave-front verification and analytical PPA/energy targets.",
        "plan_90": [
            "Deliver architecture tradeoff memo translating energy-per-op and area projections into rack-level TCO and CapEx P&L.",
            "Automate RTL-to-software co-simulation regression gates on every microarchitecture change.",
            "Document explicit verification boundaries (functional RTL + analytical 7nm energy vs. foundry PDK sign-off/tape-out).",
        ],
        "gate_90": "Hardware-software co-design spec signed off by Architecture, Compiler, and Capacity teams.",
        "design_thesis": "Minimize energy-per-op by maximizing weight-stationary SRAM reuse inside a cycle-verified systolic dataflow co-designed with compiler tiling.",
        "topology": "Model Graph -> Tiling & Roofline Spec (triton-kernel-lab, inferlens-bench) -> Weight-Stationary Systolic RTL (silicon-roofline-rtl) -> 0-Mismatch Wave-Front Verifier.",
        "economics": "Exploit 100x HBM-vs-MAC energy ratio to achieve 11.9x architectural energy savings via local SRAM reuse.",
    },
    "JF08": {
        "plan_30": [
            "Audit closed-loop control horizons, actuator disturbance bounds, and compounding per-step policy failure probabilities (e.g., 0.95^20 = 35.85% unshielded survival).",
            "Stand up deterministic planar/kinematic simulation regression suites with structured ROS2 JSONL telemetry (physai-safety-sim pattern).",
            "Measure edge-inference latency budgets against closed-loop control frequency requirements.",
        ],
        "gate_30": "Deterministic safety-envelope simulator, ROS2 telemetry schema, and edge-latency baseline live in CI.",
        "plan_60": [
            "Deploy an inline stopping-distance Control Barrier Function (CBF) safety shield enforcing 100.0% (200/200) simulated constraint satisfaction under bounded noise.",
            "Pair edge-model sizing (inferlens-bench) with hard latency/compute budgets so safety overrides never miss control ticks.",
            "Route policy updates through pre-release regression gates and SHA-256 release receipts (ai-platform-mesh pattern).",
        ],
        "gate_60": "Zero constraint violations across 200-episode stress sweeps with deterministic intervention logging.",
        "plan_90": [
            "Deliver safety-case and unit-economics readout connecting reduced physical incidents and sim-to-real iteration speed to program P&L.",
            "Feed field/sim intervention JSONL logs back into policy training and weekly regression suites.",
            "Publish explicit sim-to-real boundaries distinguishing 2D/kinematic CI proofs from physical ISO 10218 hardware certification.",
        ],
        "gate_90": "Verified CBF safety shield and ROS2 telemetry flywheel signed off by Controls and Safety leads.",
        "design_thesis": "Eliminate compounding multi-step policy failures by placing a deterministic Control Barrier Function safety filter between learned policies and physical actuators.",
        "topology": "Sensor State -> Learned Policy (inferlens-bench edge budget) -> Stopping-Distance CBF Shield (physai-safety-sim) -> Actuator + ROS2 JSONL Audit Log (ai-platform-mesh).",
        "economics": "Prevent costly hardware damage and downtime by turning 35.85% unshielded 20-step survival into 100% shielded constraint satisfaction in sim.",
    },
    "JF09": {
        "plan_30": [
            "Map AI attack surfaces across prompt injection, indirect RAG poisoning, tool-call hijacking, and PII/secret egress.",
            "Deploy a deterministic adversarial probe suite (trustplane-firewall 41/42 block + explicit bypass logging, 64/64 tests).",
            "Audit existing logging for tamper-evidence, zero-leak key handling, and SR 11-7 / NIST AI RMF alignment.",
        ],
        "gate_30": "Baseline red-team scorecard, explicit residual-risk register, and audit-gap inventory signed off.",
        "plan_60": [
            "Place inline prompt-injection shields and HIPAA/PII redaction gates (clinical-audit-workbench pattern) ahead of production models.",
            "Enforce memory-only BYOK routing, hard spend caps (HTTP 429), and SHA-256 Proof Receipts (ai-platform-mesh).",
            "Require span-level citation verification on high-risk knowledge workflows to curb hallucination liability.",
        ],
        "gate_60": "Inline firewall, redaction, and tamper-evident audit exports pass 100% of CI security gates.",
        "plan_90": [
            "Operationalize a continuous red-team flywheel converting every new bypass into a permanent CI regression test.",
            "Deliver executive risk-reduction and incident-avoidance readout to InfoSec, Model Risk, and Legal.",
            "Document explicit boundaries separating deterministic CI security controls from formal SOC 2 Type II / pen-test attestation.",
        ],
        "gate_90": "Defense-in-depth AI security posture with documented residual risk and continuous red-team CI.",
        "design_thesis": "Treat model security as layered deterministic defense-in-depth: block known injection classes inline, log residual bypasses transparently, and emit tamper-evident audit receipts.",
        "topology": "Untrusted Input -> Prompt-Injection Shield (trustplane-firewall) -> PII Redaction & Audit Chain (clinical-audit-workbench) -> Zero-Leak Control Plane (ai-platform-mesh).",
        "economics": "Reduce security review cycles from months to days via automated 64-test probe suites and verifiable SHA-256 audit bundles.",
    },
    "JF10": {
        "plan_30": [
            "Audit clinical text and structured data flows for PHI exposure, HIPAA Safe Harbor gaps, and 21 CFR Part 11 traceability requirements.",
            "Establish synthetic clinical validation fixtures and deterministic de-identification tests (clinical-audit-workbench pattern).",
            "Baseline clinical RAG hallucination rates and define mandatory abstention thresholds with physician/clinical leads.",
        ],
        "gate_30": "Synthetic PHI redaction testbench, audit-chain schema, and clinical abstention thresholds approved.",
        "plan_60": [
            "Deploy automated HIPAA Safe Harbor redaction paired with hash-chained 21 CFR Part 11 tamper-evident audit exports.",
            "Enforce span-level citation verification and deterministic clinician escalation on incomplete evidence (vericite-rag).",
            "Layer runtime prompt-injection shielding (trustplane-firewall) and preference-data hygiene (dataforge-align) on clinical prompts.",
        ],
        "gate_60": "Zero unredacted synthetic PHI egress and 100% citation-or-abstain compliance in CI.",
        "plan_90": [
            "Deliver regulated-workflow ROI and audit-readiness dossier for Clinical Safety, Privacy Officer, and Quality teams.",
            "Establish a clinician-in-the-loop regression flywheel turning escalated abstentions into curated guideline updates.",
            "Maintain explicit boundaries: deterministic compliance-ready software patterns, not FDA 510(k)/De Novo clearance or live EHR PHI claims.",
        ],
        "gate_90": "Audit-ready clinical AI workflow with Quality, Privacy, and Clinical leadership sign-off.",
        "design_thesis": "Protect patient safety and regulatory compliance by combining deterministic HIPAA Safe Harbor redaction, 21 CFR Part 11 hash-chained audit logs, and strict clinical abstention.",
        "topology": "Clinical Note -> Safe Harbor Redaction (clinical-audit-workbench) -> Citation-Verified RAG & Abstention (vericite-rag) -> Firewall (trustplane-firewall) -> 21 CFR Part 11 Export.",
        "economics": "Compress compliance audit preparation time while preventing unverified clinical outputs through deterministic escalation.",
    },
    "JF11": {
        "plan_30": [
            "Run rapid customer discovery to isolate one P&L-relevant workflow and lock in a 30-day pilot success rubric with InfoSec, Legal, and Finance.",
            "Deploy a single-container Embedded Mode pilot studio with memory-only BYOK routing and zero-leak local ingest (ai-platform-mesh pattern).",
            "Stand up customer-corpus grounded retrieval with citation verification and explicit abstention (vericite-rag).",
        ],
        "gate_30": "Live customer-data pilot running in Embedded Mode with InfoSec BYOK sign-off and baseline eval score.",
        "plan_60": [
            "Wire inline prompt-injection shielding (trustplane-firewall) and PII/audit exports (clinical-audit-workbench) to clear enterprise security reviews.",
            "Enforce hard per-tenant spend caps (HTTP 429) and 3-role human sign-off workflows for production cutover.",
            "Package downloadable SHA-256 Proof Receipts and plain-English executive readouts for buyer stakeholders.",
        ],
        "gate_60": "Pilot clears 24/24 pre-release gates, security review, and unit-economics budget threshold.",
        "plan_90": [
            "Transition pilot into production SLA with a customer-specific regression flywheel and quarterly business review.",
            "Standardize repeatable integration blueprints so subsequent enterprise deployments drop from 90 days to 30 days.",
            "Document explicit scope boundaries distinguishing verified pilot architecture from commercial ARR guarantees.",
        ],
        "gate_90": "Production enterprise deployment with 4-stakeholder sign-off and repeatable delivery playbook.",
        "design_thesis": "Win enterprise production cutover in 30-60 days by delivering a zero-leak BYOK single-container pilot backed by citation grounding and cryptographic proof receipts.",
        "topology": "Customer Docs -> Embedded BYOK Control Plane (ai-platform-mesh) -> Grounded RAG (vericite-rag) -> Firewall & Audit Export (trustplane-firewall, clinical-audit-workbench).",
        "economics": "Eliminate 6-month pilot stall via single-container zero-leak deployment and hard per-tenant HTTP 429 spend caps.",
    },
    "JF12": {
        "plan_30": [
            "Audit active AI roadmap initiatives against empirical user demand, failure costs, and the 20/80 production readiness gap.",
            "Define release-blocking evaluation gates (quality, latency, safety, unit cost) modeled on ai-platform-mesh's 24/24 gate discipline.",
            "Align Engineering, Design, Legal, and Finance on a shared 1-page scorecard and abstention UX pattern.",
        ],
        "gate_30": "Prioritized AI roadmap with release-blocking eval rubrics and explicit kill-switch criteria.",
        "plan_60": [
            "Ship citation-verified UX patterns with graceful abstention and human-review escalation (vericite-rag).",
            "Embed 3-role human sign-off, inline safety shields (trustplane-firewall), and per-feature FinOps spend caps.",
            "Instrument user trust metrics: citation click-through, abstention acceptance, and edit distance.",
        ],
        "gate_60": "Every AI feature release ships with passing eval receipts, abstention UX, and Finance unit-cost sign-off.",
        "plan_90": [
            "Consolidate low-ROI pilot sprawl into a P&L-backed core platform with quarterly governance reviews.",
            "Turn user corrections and abstention escalations into automated product-eval regression suites.",
            "Publish transparent product boundaries and NIST AI RMF / EU AI Act governance artifacts.",
        ],
        "gate_90": "Eval-driven AI product operating model with measurable P&L impact and governance sign-off.",
        "design_thesis": "Ship trustworthy AI products by making evaluation gates, citation-grounded abstention UX, and per-feature unit economics mandatory release criteria.",
        "topology": "Product Spec -> 24-Gate Eval Rubric (ai-platform-mesh) -> Grounded Abstention UX (vericite-rag) -> Safety Shield (trustplane-firewall) -> P&L & Governance Telemetry.",
        "economics": "Retire negative-ROI pilots early; tie every shipped workflow to hard token caps and measurable user-time savings.",
    },
    "NE01": {
        "plan_30": [
            "Conduct an enterprise-wide AI inventory separating shadow/unmeasured pilots from P&L-backed production candidates.",
            "Establish a unified 4-stakeholder governance gate (Engineering, InfoSec, Legal, Finance) with explicit kill switches.",
            "Benchmark internal hiring and build-vs-buy strategy against empirical Fortune 1000 and open-market telemetry (23,893 roles).",
        ],
        "gate_30": "Board-ready AI portfolio audit, risk register, and consolidated top-3 P&L priorities.",
        "plan_60": [
            "Consolidate fragmented vendor/model integrations onto a shared control plane with hard per-tenant spend caps (ai-platform-mesh).",
            "Require analytical serving/TCO models (inferlens-bench) and inline prompt-injection shields (trustplane-firewall) before funding scale-up.",
            "Standardize downloadable SHA-256 Proof Receipts for every production AI release.",
        ],
        "gate_60": "Shared enterprise control plane live with FinOps caps, security gates, and zero unapproved shadow spend.",
        "plan_90": [
            "Deliver quarterly Board & C-Suite P&L scorecard showing verified ROI, cost-per-workflow, and residual-risk posture.",
            "Institutionalize a continuous eval and vendor-benchmarking flywheel to prevent model lock-in.",
            "Maintain clear executive boundaries separating verified internal telemetry from vendor marketing claims.",
        ],
        "gate_90": "Disciplined enterprise AI operating model with Board, CFO, and CISO sign-off.",
        "design_thesis": "Eliminate enterprise pilot sprawl by consolidating AI initiatives onto one metered control plane governed by hard FinOps caps, security shields, and 4-stakeholder kill switches.",
        "topology": "BU Use Cases -> Shared Control Plane & Spend Caps (ai-platform-mesh) -> TCO & Capacity Sizing (inferlens-bench) -> Security Gate (trustplane-firewall) -> Board P&L Receipt.",
        "economics": "Cut redundant vendor licenses and unbudgeted token burn via centralized HTTP 429 tenant caps and roofline TCO sizing.",
    },
    "NE02": {
        "plan_30": [
            "Partner with Legal, Privacy, and IP Counsel to map AI data lineage, third-party model terms, and PII/PHI ingress boundaries.",
            "Audit existing AI workflows for deterministic redaction, citation provenance, and tamper-evident audit logging.",
            "Establish an engineering-to-legal evidence contract separating technical compliance proofs from legal opinions.",
        ],
        "gate_30": "Data-lineage map, privacy risk inventory, and technical evidence schema agreed with Legal Counsel.",
        "plan_60": [
            "Deploy deterministic HIPAA/PII redaction and 21 CFR Part 11-style hash-chained audit exports (clinical-audit-workbench).",
            "Enforce inline prompt-injection shielding (trustplane-firewall) and span-level citation provenance with abstention (vericite-rag).",
            "Route external model calls through memory-only zero-leak BYOK controls with SHA-256 Proof Receipts (ai-platform-mesh).",
        ],
        "gate_60": "All high-risk AI workflows emit verifiable provenance, redaction, and tamper-evident audit bundles.",
        "plan_90": [
            "Automate EU AI Act, NIST AI RMF, and GDPR/CCPA technical evidence packs generated directly from CI.",
            "Establish a recurring Legal-Engineering review flywheel for new model onboarding and residual-risk sign-off.",
            "Reiterate explicit role boundary: technical privacy/provenance engineering partnering with Legal, not licensed JD counsel.",
        ],
        "gate_90": "Repeatable privacy & provenance engineering pipeline signed off by Privacy Officer and Legal.",
        "design_thesis": "Give Legal and Privacy teams machine-verifiable evidence by engineering deterministic PII redaction, citation provenance, and zero-leak BYOK audit trails directly into the runtime.",
        "topology": "Data Ingress -> Redaction & Hash-Chained Audit (clinical-audit-workbench) -> Firewall (trustplane-firewall) -> Citation Provenance (vericite-rag) -> Zero-Leak BYOK (ai-platform-mesh).",
        "economics": "Slash legal/privacy review bottlenecks by generating deterministic SHA-256 audit bundles automatically in CI.",
    },
    "NE03": {
        "plan_30": [
            "Audit total AI cloud, API token, and reserved GPU spend across business units, separating idle standby from productive inference.",
            "Build deterministic roofline, KV-cache, and failover unit-economics baselines (inferlens-bench pattern) for top workloads.",
            "Identify vendor lock-in clauses and unmonitored per-team token burn.",
        ],
        "gate_30": "Full AI spend attribution ledger and workload-level cost-per-1M-token baseline signed off with Finance.",
        "plan_60": [
            "Enforce hard runtime per-tenant spend caps (HTTP 429) and automated budget alerts via ai-platform-mesh.",
            "Benchmark model tiers and hardware options using analytical H100/B200 roofline (triton-kernel-lab) and 7nm energy-per-op (silicon-roofline-rtl) bounds.",
            "Right-size active-active vs. warm-standby failover commitments before renewing cloud reservations.",
        ],
        "gate_60": "Zero uncapped AI spend channels; procurement RFP rubric anchored in verified roofline TCO.",
        "plan_90": [
            "Deliver quarterly FinOps P&L readout quantifying unit-cost reductions, reservation utilization, and vendor savings.",
            "Automate CI cost-regression checks so prompt or model changes cannot silently double token spend.",
            "Publish explicit modeling boundaries distinguishing published hardware specs from private enterprise discount schedules.",
        ],
        "gate_90": "Predictable AI CapEx/OpEx forecasting with CFO, Procurement, and Platform sign-off.",
        "design_thesis": "Bring unit-economics discipline to AI procurement by combining analytical GPU roofline/KV-cache TCO models with hard runtime HTTP 429 spend caps.",
        "topology": "Workload Demand -> Roofline & Failover TCO Model (inferlens-bench) -> Hardware/Kernel Bounds (triton-kernel-lab, silicon-roofline-rtl) -> Runtime Spend Caps (ai-platform-mesh).",
        "economics": "Eliminate runaway token bills via hard HTTP 429 caps and right-size GPU commitments using exact KV-cache/roofline math.",
    },
    "NE04": {
        "plan_30": [
            "Audit workforce AI proficiency, shadow tool usage, and skill gaps across engineering and non-engineering job families.",
            "Map role-specific learning paths using the 17-Track Career Command Center taxonomy (JF01-JF12, NE01-NE05).",
            "Define plain-English adoption metrics focused on verified output quality and cycle-time savings rather than seat logins.",
        ],
        "gate_30": "Role-mapped AI competency rubric and baseline workflow-quality metrics approved by HR and Engineering.",
        "plan_60": [
            "Launch hands-on, zero-CDN interactive labs and role-tailored playbooks grounded in real production failure modes (ai-platform-mesh, vericite-rag, inferlens-bench).",
            "Train managers and leads on 4-stakeholder governance, citation verification, and safe prompt-engineering guardrails.",
            "Run structured 5-round technical and executive readiness drills with measurable pre/post rubrics.",
        ],
        "gate_60": "First cohort completes hands-on labs with verified eval-rubric scores and zero shadow-data incidents.",
        "plan_90": [
            "Publish quarterly enablement P&L linking training cohorts to measurable engineering/analyst productivity and lower error rates.",
            "Build a continuous curriculum flywheel updating labs whenever production incident patterns or models shift.",
            "Document explicit boundaries separating published self-paced curriculum artifacts from private enterprise LMS telemetry.",
        ],
        "gate_90": "Scalable enterprise AI enablement program with measurable quality-adjusted adoption.",
        "design_thesis": "Replace generic prompt-tip slide decks with role-specific, hands-on engineering and governance labs anchored in verified failure modes and plain-English rubrics.",
        "topology": "17-Track Role Taxonomy -> Hands-On Zero-CDN Labs (ai-platform-mesh, vericite-rag) -> FinOps & Roofline Literacy (inferlens-bench) -> Quality-Adjusted Adoption Metrics.",
        "economics": "Maximize AI license ROI by training teams to ship citation-grounded, budget-capped workflows instead of unverified drafts.",
    },
    "NE05": {
        "plan_30": [
            "Audit mission AI dependencies for external CDN leaks, outbound telemetry, and air-gap deployment blockers under FedRAMP/CMMC.",
            "Verify zero-CDN single-container execution and memory-only BYOK key isolation (ai-platform-mesh Embedded Mode).",
            "Baseline adversarial prompt-injection resilience (trustplane-firewall 41/42 probes) and physical/mission safety constraints.",
        ],
        "gate_30": "Air-gap readiness checklist, zero-CDN dependency audit, and baseline adversarial risk report complete.",
        "plan_60": [
            "Deploy hardened single-container AI workflows with inline prompt-injection shields, tamper-evident audit exports (clinical-audit-workbench), and SHA-256 Proof Receipts.",
            "Enforce deterministic Control Barrier Function safety envelopes (physai-safety-sim 100% 200/200 shielded pattern) on autonomous/physical mission loops.",
            "Validate strict offline reproducibility across all build, eval, and telemetry artifacts.",
        ],
        "gate_60": "100% offline/zero-CDN verification pass with tamper-evident logs and deterministic safety overrides.",
        "plan_90": [
            "Deliver mission-assurance evidence package accelerating Authorizing Official (AO) review and program sign-off.",
            "Establish an air-gapped CI regression flywheel ingesting red-team probes and safety interventions.",
            "Maintain explicit boundaries: verifies air-gap-ready zero-CDN software patterns in CI; makes no claim of an active government ATO or security clearance.",
        ],
        "gate_90": "Mission-ready air-gapped AI blueprint with InfoSec, Program, and Engineering sign-off.",
        "design_thesis": "Deliver mission-assurance AI for regulated and air-gapped environments using zero-CDN single-container runtimes, inline security shields, and deterministic safety envelopes.",
        "topology": "Air-Gapped Host -> Zero-CDN Control Plane (ai-platform-mesh) -> Inline Firewall & Hash Audit (trustplane-firewall, clinical-audit-workbench) -> CBF Safety Filter (physai-safety-sim).",
        "economics": "Reduce ATO/accreditation friction through deterministic offline artifacts, zero external CDN dependencies, and SHA-256 proof bundles.",
    },
}


def build_studio_payload() -> dict[str, Any]:
    """Assemble all 17 tracks, 9 proof repos, and 6 company presets."""
    tracks_out: list[dict[str, Any]] = []
    for t in TRACKS:
        tid = str(t["id"])
        bp = TRACK_BLUEPRINTS[tid]
        lead_raw = [str(r) for r in t["lead_repos"]]
        sec_raw = [str(r) for r in t["secondary_repos"]]

        # Resolve matched standalone proof repos (guarantee at least 2-3 from PROOF_REPO_CATALOG)
        matched_slugs: list[str] = []
        for slug in lead_raw + sec_raw:
            if slug in PROOF_REPO_CATALOG and slug not in matched_slugs:
                matched_slugs.append(slug)
        if tid == "NE04":
            for fallback in ("ai-platform-mesh", "vericite-rag", "inferlens-bench"):
                if fallback not in matched_slugs:
                    matched_slugs.append(fallback)

        tracks_out.append(
            {
                "id": tid,
                "group": "technical" if tid.startswith("JF") else "executive",
                "title": str(t["title"]),
                "headline": str(t["resume_headline"]),
                "lead_repos": lead_raw,
                "secondary_repos": sec_raw,
                "matched_proof_slugs": matched_slugs,
                "key_receipts": [str(r) for r in t["key_receipts"]],
                "keywords": [str(k) for k in t["keywords"]],
                "boundary": str(t["boundary"]),
                "plan_30": bp["plan_30"],
                "gate_30": bp["gate_30"],
                "plan_60": bp["plan_60"],
                "gate_60": bp["gate_60"],
                "plan_90": bp["plan_90"],
                "gate_90": bp["gate_90"],
                "design_thesis": bp["design_thesis"],
                "topology": bp["topology"],
                "economics": bp["economics"],
            }
        )

    return {
        "tracks": tracks_out,
        "proof_repos": PROOF_REPO_CATALOG,
        "presets": COMPANY_PRESETS,
        "github_owner": GITHUB_OWNER,
        "portfolio_base": PORTFOLIO_BASE,
    }


def render_html(payload: dict[str, Any]) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>30/60/90-Day Execution Plan &amp; System Design Memo Studio · Signal Desk</title>
<style id="pageSizeStyle">@page {{ size: letter; margin: 0.36in; }}</style>
<style>
  :root {{
    --paper: #f3ede2;
    --paper-card: #faf6ee;
    --paper-subtle: #ebe2d3;
    --ink: #1f1b18;
    --ink-muted: #5a5149;
    --rule: #d6cbb9;
    --rust: #9a4a22;
    --rust-dark: #783717;
    --rust-tint: #f4e6dc;
    --ochre: #8a5a18;
    --sheet-bg: #ffffff;
  }}

  * {{ box-sizing: border-box; }}

  body {{
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font: 14.5px/1.5 Georgia, "Times New Roman", serif;
  }}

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
    font-size: clamp(23px, 2.9vw, 33px);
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

  .workspace {{
    max-width: 1380px;
    margin: 0 auto;
    padding: 20px;
    display: grid;
    grid-template-columns: 410px minmax(0, 1fr);
    gap: 22px;
    align-items: start;
  }}
  @media (max-width: 1060px) {{
    .workspace {{ grid-template-columns: minmax(0, 1fr); padding: 12px; }}
  }}

  .panel {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--rust);
    padding: 16px;
    min-width: 0;
    max-width: 100%;
  }}
  .panel h2 {{
    margin: 14px 0 8px;
    font: 700 12.5px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--rust-dark);
  }}
  .panel h2:first-child {{ margin-top: 0; }}

  .field {{ margin-bottom: 11px; min-width: 0; max-width: 100%; }}
  .field label {{
    display: block;
    font: 600 12px/1.3 system-ui, -apple-system, sans-serif;
    color: var(--ink);
    margin-bottom: 4px;
  }}
  .field input,
  .field select,
  .field textarea {{
    width: 100%;
    max-width: 100%;
    min-width: 0;
    padding: 7px 9px;
    border: 1px solid var(--rule);
    background: #fff;
    color: var(--ink);
    font: 13.5px/1.4 system-ui, -apple-system, sans-serif;
  }}
  .field textarea {{
    resize: vertical;
    min-height: 64px;
  }}
  .field-row {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }}

  .preset-grid {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
    margin-bottom: 10px;
  }}
  .preset-btn {{
    font: 600 11.5px/1.2 system-ui, -apple-system, sans-serif;
    padding: 6px 6px;
    border: 1px solid var(--rule);
    background: var(--paper);
    color: var(--ink);
    cursor: pointer;
    text-align: center;
  }}
  .preset-btn:hover,
  .preset-btn.active {{
    border-color: var(--rust);
    background: var(--rust-tint);
    color: var(--rust-dark);
  }}

  .seg-group {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 6px;
    margin-bottom: 10px;
  }}
  .seg-btn {{
    font: 600 12px/1.25 system-ui, -apple-system, sans-serif;
    padding: 8px 8px;
    border: 1px solid var(--rule);
    background: var(--paper);
    color: var(--ink);
    cursor: pointer;
    text-align: center;
  }}
  .seg-btn.active {{
    background: var(--rust);
    border-color: var(--rust);
    color: #fff;
  }}

  .btn-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 10px;
  }}
  .btn {{
    font: 600 12.5px/1 system-ui, -apple-system, sans-serif;
    padding: 9px 11px;
    border: 1px solid var(--ink);
    background: var(--paper);
    color: var(--ink);
    cursor: pointer;
    text-decoration: none;
  }}
  .btn:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
  }}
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

  .status-bar {{
    font: 12px/1.35 ui-monospace, SFMono-Regular, Menlo, monospace;
    color: var(--rust-dark);
    background: var(--rust-tint);
    border: 1px solid var(--rule);
    padding: 7px 10px;
    margin-top: 10px;
    overflow-wrap: anywhere;
  }}

  .boundary-box {{
    margin-top: 14px;
    padding: 11px 12px;
    background: var(--paper);
    border: 1px dashed var(--rust);
    font: 12px/1.45 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
  }}
  .boundary-box strong {{ color: var(--ink); }}

  /* Preview Stage */
  .preview-stage {{
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
    min-width: 0;
    max-width: 100%;
  }}
  .preview-toolbar {{
    width: 100%;
    max-width: 8.5in;
    min-width: 0;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    padding: 10px 14px;
    background: var(--paper-card);
    border: 1px solid var(--rule);
    font: 600 12px/1.25 ui-monospace, SFMono-Regular, Menlo, monospace;
    color: var(--ink-muted);
  }}
  .preview-toolbar > * {{
    min-width: 0;
    max-width: 100%;
    overflow-wrap: anywhere;
  }}

  /* Printable 1-Page Executive Memo Sheet */
  .sheet {{
    width: 100%;
    max-width: 8.5in;
    min-width: 0;
    min-height: 10.6in;
    background: var(--sheet-bg);
    color: #1f1b18;
    border: 1px solid var(--rule);
    box-shadow: 0 4px 18px rgba(31, 27, 24, 0.08);
    padding: 0.44in 0.48in;
    font: 9.8pt/1.36 Georgia, "Times New Roman", serif;
  }}
  .sheet.a4 {{
    max-width: 210mm;
    min-height: 285mm;
  }}

  .m-header {{
    border-bottom: 1.5pt solid #1f1b18;
    padding-bottom: 6pt;
    margin-bottom: 8pt;
  }}
  .m-kicker {{
    font: 700 7.8pt/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #9a4a22;
    margin-bottom: 3pt;
  }}
  .m-title-row {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10pt;
    flex-wrap: wrap;
  }}
  .m-title {{
    margin: 0;
    font-size: 16.5pt;
    line-height: 1.15;
    color: #1f1b18;
  }}
  .m-badge {{
    font: 700 8pt/1 ui-monospace, SFMono-Regular, Menlo, monospace;
    color: #9a4a22;
    border: 1pt solid #9a4a22;
    padding: 2pt 5.5pt;
    text-transform: uppercase;
  }}
  .m-meta-grid {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 4pt 10pt;
    margin-top: 5pt;
    font: 8.4pt/1.3 system-ui, -apple-system, sans-serif;
    color: #4a433c;
  }}
  .m-meta-grid strong {{ color: #1f1b18; }}

  .m-sec {{ margin-bottom: 8pt; min-width: 0; max-width: 100%; overflow-x: auto; }}
  .m-sec-title {{
    margin: 0 0 4pt;
    padding-bottom: 2pt;
    border-bottom: 0.75pt solid #d6cbb9;
    font: 700 8.3pt/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #9a4a22;
  }}
  .m-prose {{
    margin: 0;
    font-size: 9.4pt;
    line-height: 1.38;
  }}

  .phase-grid {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 7pt;
  }}
  @media (max-width: 760px) {{
    .phase-grid {{ grid-template-columns: minmax(0, 1fr); }}
    .m-meta-grid {{ grid-template-columns: minmax(0, 1fr); }}
    .sheet, .sheet.a4 {{ padding: 16px; min-height: 0; }}
    .signoff-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .field-row {{ grid-template-columns: minmax(0, 1fr); }}
  }}
  .phase-card {{
    border: 0.75pt solid #d6cbb9;
    border-top: 2pt solid #9a4a22;
    background: #faf6ee;
    padding: 6pt 7pt;
    min-width: 0;
  }}
  .phase-head {{
    font: 700 8.2pt/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    color: #783717;
    text-transform: uppercase;
    margin-bottom: 4pt;
  }}
  .phase-list {{
    margin: 0 0 5pt;
    padding-left: 11pt;
    font-size: 8.5pt;
    line-height: 1.32;
  }}
  .phase-list li {{ margin-bottom: 2.5pt; }}
  .phase-gate {{
    border-top: 0.5pt dashed #c9bba6;
    padding-top: 3.5pt;
    font: 600 7.8pt/1.28 system-ui, -apple-system, sans-serif;
    color: #1f1b18;
  }}
  .phase-gate span {{ color: #9a4a22; text-transform: uppercase; }}

  .design-grid {{
    display: grid;
    grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
    gap: 8pt;
  }}
  @media (max-width: 760px) {{
    .design-grid {{ grid-template-columns: minmax(0, 1fr); }}
  }}
  .design-box {{
    border: 0.75pt solid #d6cbb9;
    background: #faf6ee;
    padding: 6pt 8pt;
    font-size: 8.8pt;
    line-height: 1.35;
    min-width: 0;
  }}
  .design-box strong {{
    display: block;
    font: 700 7.9pt/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    color: #783717;
    text-transform: uppercase;
    margin-bottom: 3pt;
  }}
  .topo-strip {{
    font: 600 8.2pt/1.35 ui-monospace, SFMono-Regular, Menlo, monospace;
    background: #f4e6dc;
    border: 0.75pt solid #d6cbb9;
    padding: 5pt 7pt;
    color: #1f1b18;
    margin-top: 4pt;
    overflow-wrap: anywhere;
    word-break: break-word;
  }}

  table.fm-table {{
    width: 100%;
    border-collapse: collapse;
    font: 8.1pt/1.28 system-ui, -apple-system, sans-serif;
  }}
  table.fm-table th {{
    text-align: left;
    background: #f3ede2;
    color: #1f1b18;
    border: 0.6pt solid #c9bba6;
    padding: 3.5pt 5pt;
    font: 700 7.4pt/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
  }}
  table.fm-table td {{
    border: 0.6pt solid #d6cbb9;
    padding: 3.5pt 5pt;
    vertical-align: top;
  }}
  .repo-tag {{
    font: 700 7.6pt/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    color: #9a4a22;
    white-space: nowrap;
  }}

  .signoff-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 6pt;
    font: 8pt/1.28 system-ui, -apple-system, sans-serif;
  }}
  .signoff-cell {{
    border: 0.6pt solid #d6cbb9;
    padding: 4.5pt 6pt;
    background: #faf6ee;
    min-width: 0;
  }}
  .signoff-cell strong {{
    display: block;
    font: 700 7.5pt/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    color: #783717;
    text-transform: uppercase;
    margin-bottom: 2pt;
  }}

  .m-boundary {{
    margin-top: 6pt;
    padding: 5pt 7pt;
    border: 0.75pt dashed #9a4a22;
    background: #faf6ee;
    font: 7.9pt/1.32 system-ui, -apple-system, sans-serif;
    color: #4a433c;
  }}
  .m-boundary strong {{ color: #1f1b18; }}

  .proof-strip {{
    max-width: 1380px;
    margin: 0 auto 24px;
    padding: 0 20px;
  }}
  .proof-strip-inner {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    padding: 14px 16px;
  }}
  .proof-strip h3 {{
    margin: 0 0 8px;
    font: 700 12px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--rust-dark);
  }}
  .proof-chips {{
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
    font: 600 11.5px/1.2 ui-monospace, SFMono-Regular, Menlo, monospace;
  }}
  .proof-chip {{
    border: 1px solid var(--rule);
    background: var(--paper);
    color: var(--ink);
    padding: 4px 8px;
    text-decoration: none;
  }}
  .proof-chip:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
  }}

  footer.desk-footer {{
    max-width: 1380px;
    margin: 8px auto 34px;
    padding: 14px 20px 0;
    border-top: 1px solid var(--rule);
    font: 12.5px/1.5 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
  }}

  @media print {{
    body {{
      background: #ffffff !important;
      color: #1f1b18 !important;
    }}
    .no-print {{
      display: none !important;
    }}
    .workspace {{
      display: block !important;
      max-width: none !important;
      padding: 0 !important;
      margin: 0 !important;
    }}
    .preview-stage {{
      display: block !important;
    }}
    .sheet, .sheet.a4 {{
      width: 100% !important;
      max-width: none !important;
      min-height: 0 !important;
      border: none !important;
      box-shadow: none !important;
      padding: 0 !important;
      margin: 0 !important;
    }}
    .phase-card, .design-box, .signoff-cell, .m-boundary {{
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }}
    a {{ color: #1f1b18 !important; text-decoration: none !important; }}
  }}
</style>
</head>
<body>

<header class="topbar no-print">
  <div class="eyebrow">Signal Desk · 17-Track Executive Memo Studio · Zero-CDN Print-to-PDF</div>
  <h1>30/60/90-Day Execution Plan &amp; System Design Memo Studio</h1>
  <p>Generate a print-ready 1-page executive memo for final-round interviews and hiring-manager take-homes across all 17 AI career tracks (<code>JF01</code>–<code>JF12</code>, <code>NE01</code>–<code>NE05</code>) and all 9 standalone proof repositories. Toggle between a 30/60/90-Day Execution Plan and a 1-Page System Design &amp; Risk Memo, customize company/team context, and export to PDF or Markdown.</p>
  <nav class="nav-links" aria-label="Career Kit Navigation">
    <a href="../index.html">Unified Hub</a>
    <a href="index.html">17-Track Career Command Center</a>
    <a href="apply.html">Ready-to-Apply Packs</a>
    <a href="resume-builder.html">1-Page Resume Builder</a>
    <a href="pitch-coach.html">90s Pitch Coach</a>
    <a class="active-nav" href="case-study-studio.html">30/60/90 &amp; Design Memo Studio</a>
    <a href="tracker.html">Application Tracker</a>
    <a href="../proofs.html">9-Repo Proofs</a>
  </nav>
</header>

<div class="workspace">
  <aside class="panel no-print" aria-label="Memo Studio Controls">
    <h2>1. Target Track &amp; Document Mode</h2>
    <div class="field">
      <label for="trackSelect">Target Career Track (All 17: JF01–JF12, NE01–NE05)</label>
      <select id="trackSelect"></select>
    </div>

    <div class="field">
      <label>Document Mode</label>
      <div class="seg-group" role="group" aria-label="Document Mode">
        <button type="button" class="seg-btn" id="modePlanBtn" data-mode="plan">30/60/90-Day Execution Plan</button>
        <button type="button" class="seg-btn" id="modeDesignBtn" data-mode="design">1-Page System Design &amp; Risk Memo</button>
      </div>
    </div>

    <div class="field-row">
      <div class="field">
        <label for="paperSelect">Paper Format</label>
        <select id="paperSelect">
          <option value="letter">US Letter (8.5 × 11 in)</option>
          <option value="a4">ISO A4 (210 × 297 mm)</option>
        </select>
      </div>
      <div class="field">
        <label for="authorInput">Prepared By</label>
        <input id="authorInput" type="text" placeholder="Principal AI Systems Candidate">
      </div>
    </div>

    <h2>2. Target Company &amp; Team Presets</h2>
    <div class="preset-grid" id="presetGrid" aria-label="Enterprise Quick Presets"></div>
    <div class="field">
      <label for="companyInput">Target Company</label>
      <input id="companyInput" type="text" placeholder="Nvidia">
    </div>
    <div class="field">
      <label for="teamInput">Target Team / Org</label>
      <input id="teamInput" type="text" placeholder="Accelerated Computing & Inference Kernel Engineering">
    </div>
    <div class="field">
      <label for="customNoteInput">Custom Executive Focus / Interview Prompt (Optional)</label>
      <textarea id="customNoteInput" placeholder="Add a specific hiring-manager prompt, SLA target, or stakeholder constraint..."></textarea>
    </div>

    <h2>3. Export &amp; Print Actions</h2>
    <div class="btn-row">
      <button type="button" class="btn primary" id="printBtn">Print / Save 1-Page PDF</button>
      <button type="button" class="btn" id="copyMdBtn">Copy Markdown</button>
      <button type="button" class="btn" id="downloadMdBtn">Download .md</button>
      <button type="button" class="btn" id="resetBtn">Reset Defaults</button>
    </div>
    <div class="status-bar" id="statusBar" role="status" aria-live="polite">Ready · State persisted locally in browser storage.</div>

    <div class="boundary-box">
      <strong>What This Does Not Show:</strong> This studio generates a structured pre-hire execution plan and system design memo anchored to public, CI-verified proof repositories. It does not claim access to proprietary internal telemetry, confidential company P&amp;L numbers, or production SLAs for any target employer listed in the quick presets.
    </div>
  </aside>

  <main class="preview-stage" aria-label="Printable 1-Page Memo Preview">
    <div class="preview-toolbar no-print">
      <span id="previewMeta">Track JF06 · 30/60/90-Day Execution Plan · US Letter</span>
      <span id="matchedRepoMeta">Matched Proofs: 3 repos</span>
    </div>
    <article class="sheet" id="memoSheet" aria-label="1-Page Executive Memo"></article>
  </main>
</div>

<section class="proof-strip no-print" aria-label="All 9 Standalone Proof Repositories">
  <div class="proof-strip-inner">
    <h3>All 9 Standalone Proof Repositories Indexed in This Studio</h3>
    <div class="proof-chips" id="allProofChips"></div>
  </div>
</section>

<footer class="desk-footer no-print">
  <strong>Signal Desk · Zero-CDN Local-First Career Kit</strong> — Generated deterministically by <code>scripts/build_case_study_studio.py</code>. All 17 tracks (<code>JF01</code>–<code>JF12</code>, <code>NE01</code>–<code>NE05</code>) and all 9 standalone proof repos are bundled inline with zero external CDN requests.
</footer>

<script>
(function () {{
  "use strict";

  const DATA = {data_json};
  const STORAGE_KEY = "signal_desk_case_study_studio_v1";

  const DEFAULT_STATE = {{
    trackId: "JF05",
    mode: "plan",
    paper: "letter",
    company: "Capital One",
    team: "Enterprise AI Platform, FinOps & Model Risk",
    author: "AI Systems & Architecture Candidate",
    customNote: ""
  }};

  const trackMap = {{}};
  DATA.tracks.forEach(function (t) {{ trackMap[t.id] = t; }});

  const els = {{
    trackSelect: document.getElementById("trackSelect"),
    modePlanBtn: document.getElementById("modePlanBtn"),
    modeDesignBtn: document.getElementById("modeDesignBtn"),
    paperSelect: document.getElementById("paperSelect"),
    authorInput: document.getElementById("authorInput"),
    presetGrid: document.getElementById("presetGrid"),
    companyInput: document.getElementById("companyInput"),
    teamInput: document.getElementById("teamInput"),
    customNoteInput: document.getElementById("customNoteInput"),
    printBtn: document.getElementById("printBtn"),
    copyMdBtn: document.getElementById("copyMdBtn"),
    downloadMdBtn: document.getElementById("downloadMdBtn"),
    resetBtn: document.getElementById("resetBtn"),
    statusBar: document.getElementById("statusBar"),
    previewMeta: document.getElementById("previewMeta"),
    matchedRepoMeta: document.getElementById("matchedRepoMeta"),
    memoSheet: document.getElementById("memoSheet"),
    pageSizeStyle: document.getElementById("pageSizeStyle"),
    allProofChips: document.getElementById("allProofChips")
  }};

  function loadState() {{
    try {{
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return Object.assign({{}}, DEFAULT_STATE);
      const parsed = JSON.parse(raw);
      const merged = Object.assign({{}}, DEFAULT_STATE, parsed);
      if (!trackMap[merged.trackId]) merged.trackId = DEFAULT_STATE.trackId;
      if (merged.mode !== "plan" && merged.mode !== "design") merged.mode = "plan";
      if (merged.paper !== "letter" && merged.paper !== "a4") merged.paper = "letter";
      return merged;
    }} catch (err) {{
      return Object.assign({{}}, DEFAULT_STATE);
    }}
  }}

  function saveState(st) {{
    try {{
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(st));
    }} catch (err) {{
      /* ignore storage quota or private-mode errors */
    }}
  }}

  function esc(str) {{
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function setStatus(msg) {{
    els.statusBar.textContent = msg;
  }}

  let state = loadState();

  function populateTrackSelect() {{
    const techGroup = document.createElement("optgroup");
    techGroup.label = "Technical Tracks (JF01–JF12)";
    const execGroup = document.createElement("optgroup");
    execGroup.label = "Executive & Non-Engineering Tracks (NE01–NE05)";

    DATA.tracks.forEach(function (t) {{
      const opt = document.createElement("option");
      opt.value = t.id;
      opt.textContent = t.id + " · " + t.title;
      if (t.group === "technical") {{
        techGroup.appendChild(opt);
      }} else {{
        execGroup.appendChild(opt);
      }}
    }});
    els.trackSelect.appendChild(techGroup);
    els.trackSelect.appendChild(execGroup);
  }}

  function populatePresets() {{
    els.presetGrid.innerHTML = "";
    DATA.presets.forEach(function (p) {{
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "preset-btn";
      btn.dataset.presetId = p.id;
      btn.textContent = p.company;
      btn.title = p.company + " — " + p.team + " (" + p.recommended_track + ")";
      btn.addEventListener("click", function () {{
        state.company = p.company;
        state.team = p.team;
        state.trackId = p.recommended_track;
        state.customNote = p.context;
        syncControlsFromState();
        saveState(state);
        render();
        setStatus("Loaded preset: " + p.company + " (" + p.recommended_track + ")");
      }});
      els.presetGrid.appendChild(btn);
    }});
  }}

  function populateProofChips() {{
    const slugs = Object.keys(DATA.proof_repos);
    els.allProofChips.innerHTML = slugs.map(function (slug) {{
      const r = DATA.proof_repos[slug];
      return '<a class="proof-chip" href="' + esc(r.demo_url) + '" target="_blank" rel="noopener noreferrer">' + esc(r.slug) + ' ↗</a>';
    }}).join("");
  }}

  function syncControlsFromState() {{
    els.trackSelect.value = state.trackId;
    els.paperSelect.value = state.paper;
    els.authorInput.value = state.author;
    els.companyInput.value = state.company;
    els.teamInput.value = state.team;
    els.customNoteInput.value = state.customNote;

    els.modePlanBtn.classList.toggle("active", state.mode === "plan");
    els.modeDesignBtn.classList.toggle("active", state.mode === "design");

    const presetButtons = els.presetGrid.querySelectorAll(".preset-btn");
    presetButtons.forEach(function (btn) {{
      const match = DATA.presets.find(function (p) {{ return p.id === btn.dataset.presetId; }});
      btn.classList.toggle("active", Boolean(match && match.company === state.company));
    }});
  }}

  function getMatchedRepos(track) {{
    return track.matched_proof_slugs
      .map(function (slug) {{ return DATA.proof_repos[slug]; }})
      .filter(Boolean);
  }}

  function buildFailureRowsHtml(repos) {{
    return repos.map(function (r) {{
      return (
        "<tr>" +
        "<td><strong>" + esc(r.failure_mode) + "</strong></td>" +
        "<td>" + esc(r.blast_radius) + "</td>" +
        '<td><span class="repo-tag">' + esc(r.slug) + '</span><br>' + esc(r.control) + '</td>' +
        "<td>" + esc(r.receipt) + "</td>" +
        "</tr>"
      );
    }}).join("");
  }}

  function render() {{
    const track = trackMap[state.trackId] || DATA.tracks[0];
    const repos = getMatchedRepos(track);
    const company = (state.company || "Target Enterprise").trim();
    const team = (state.team || track.title + " Team").trim();
    const author = (state.author || "AI Systems Candidate").trim();
    const customNote = (state.customNote || "").trim();
    const modeLabel = state.mode === "plan"
      ? "30/60/90-Day Execution Plan"
      : "1-Page System Design & Risk Memo";
    const paperLabel = state.paper === "a4" ? "ISO A4" : "US Letter";

    els.memoSheet.classList.toggle("a4", state.paper === "a4");
    els.pageSizeStyle.textContent = state.paper === "a4"
      ? "@page {{ size: A4; margin: 10mm; }}"
      : "@page {{ size: letter; margin: 0.36in; }}";

    els.previewMeta.textContent = "Track " + track.id + " · " + modeLabel + " · " + paperLabel;
    els.matchedRepoMeta.textContent = "Matched Proofs: " + repos.map(function (r) {{ return r.slug; }}).join(", ");

    let bodyHtml = "";
    if (state.mode === "plan") {{
      bodyHtml =
        '<section class="m-sec">' +
          '<h2 class="m-sec-title">Executive Mandate · ' + esc(company) + ' (' + esc(team) + ')</h2>' +
          '<p class="m-prose">' + esc(track.design_thesis) + (customNote ? " <strong>Target Focus:</strong> " + esc(customNote) : "") + '</p>' +
        '</section>' +
        '<section class="m-sec">' +
          '<h2 class="m-sec-title">30 / 60 / 90-Day Execution Milestones &amp; Exit Gates</h2>' +
          '<div class="phase-grid">' +
            '<div class="phase-card">' +
              '<div class="phase-head">Days 1–30 · Audit &amp; Baseline Gates</div>' +
              '<ul class="phase-list">' + track.plan_30.map(function (x) {{ return "<li>" + esc(x) + "</li>"; }}).join("") + '</ul>' +
              '<div class="phase-gate"><span>Day-30 Gate:</span> ' + esc(track.gate_30) + '</div>' +
            '</div>' +
            '<div class="phase-card">' +
              '<div class="phase-head">Days 31–60 · Guardrails &amp; Unit Economics</div>' +
              '<ul class="phase-list">' + track.plan_60.map(function (x) {{ return "<li>" + esc(x) + "</li>"; }}).join("") + '</ul>' +
              '<div class="phase-gate"><span>Day-60 Gate:</span> ' + esc(track.gate_60) + '</div>' +
            '</div>' +
            '<div class="phase-card">' +
              '<div class="phase-head">Days 61–90 · P&amp;L Sign-Off &amp; Flywheel</div>' +
              '<ul class="phase-list">' + track.plan_90.map(function (x) {{ return "<li>" + esc(x) + "</li>"; }}).join("") + '</ul>' +
              '<div class="phase-gate"><span>Day-90 Gate:</span> ' + esc(track.gate_90) + '</div>' +
            '</div>' +
          '</div>' +
        '</section>';
    }} else {{
      bodyHtml =
        '<section class="m-sec">' +
          '<h2 class="m-sec-title">System Design Thesis &amp; Reference Topology · ' + esc(company) + '</h2>' +
          '<p class="m-prose">' + esc(track.design_thesis) + (customNote ? " <strong>Design Constraint:</strong> " + esc(customNote) : "") + '</p>' +
          '<div class="topo-strip">FLOW: ' + esc(track.topology) + '</div>' +
        '</section>' +
        '<section class="m-sec">' +
          '<h2 class="m-sec-title">Unit Economics, SLO Envelope &amp; Rollout Discipline</h2>' +
          '<div class="design-grid">' +
            '<div class="design-box">' +
              '<strong>Unit Economics &amp; Capacity Envelope</strong>' +
              esc(track.economics) +
            '</div>' +
            '<div class="design-box">' +
              '<strong>Release &amp; Regression Contract</strong>' +
              'Day-30 Baseline: ' + esc(track.gate_30) + ' Day-60 Guardrail: ' + esc(track.gate_60) +
            '</div>' +
          '</div>' +
        '</section>' +
        '<section class="m-sec">' +
          '<h2 class="m-sec-title">4-Stakeholder Production Sign-Off Checklist</h2>' +
          '<div class="signoff-grid">' +
            '<div class="signoff-cell"><strong>Engineering</strong>Deterministic CI gates, latency SLOs, and replayable failure traces.</div>' +
            '<div class="signoff-cell"><strong>InfoSec</strong>Inline prompt-injection shield, zero-leak BYOK, and logged residual risk.</div>' +
            '<div class="signoff-cell"><strong>Legal / Privacy</strong>PII/PHI redaction, span citations, abstention policy, and audit chain.</div>' +
            '<div class="signoff-cell"><strong>Finance / FinOps</strong>Hard per-tenant HTTP 429 spend caps and roofline TCO attribution.</div>' +
          '</div>' +
        '</section>';
    }}

    const failureTableHtml =
      '<section class="m-sec">' +
        '<h2 class="m-sec-title">Architecture Failure-Mode &amp; Mitigation Matrix (Anchored to Verified Proof Repos)</h2>' +
        '<table class="fm-table">' +
          '<thead><tr>' +
            '<th style="width:20%;">Failure Mode</th>' +
            '<th style="width:23%;">Production Blast Radius</th>' +
            '<th style="width:30%;">Verified Proof-Repo Control</th>' +
            '<th style="width:27%;">Quantitative CI Receipt</th>' +
          '</tr></thead>' +
          '<tbody>' + buildFailureRowsHtml(repos) + '</tbody>' +
        '</table>' +
      '</section>';

    const boundaryHtml =
      '<div class="m-boundary">' +
        '<strong>What This Does Not Show:</strong> ' + esc(track.boundary) +
        ' This 1-page memo uses public CI-verified proof repositories (' + esc(repos.map(function (r) {{ return r.slug; }}).join(", ")) + ') as architectural blueprints for ' + esc(company) + '; it does not claim access to proprietary internal telemetry, non-public financial data, or pre-existing production deployment at ' + esc(company) + '.' +
      '</div>';

    els.memoSheet.innerHTML =
      '<header class="m-header">' +
        '<div class="m-kicker">Signal Desk Executive Brief · ' + esc(modeLabel) + '</div>' +
        '<div class="m-title-row">' +
          '<h1 class="m-title">' + esc(company) + ' — ' + esc(track.title) + '</h1>' +
          '<span class="m-badge">' + esc(track.id) + '</span>' +
        '</div>' +
        '<div class="m-meta-grid">' +
          '<div><strong>Team / Org:</strong> ' + esc(team) + '</div>' +
          '<div><strong>Prepared By:</strong> ' + esc(author) + '</div>' +
          '<div><strong>Proof Anchors:</strong> ' + esc(repos.map(function (r) {{ return r.slug; }}).join(", ")) + '</div>' +
        '</div>' +
      '</header>' +
      bodyHtml +
      failureTableHtml +
      boundaryHtml;
  }}

  function buildMarkdown() {{
    const track = trackMap[state.trackId] || DATA.tracks[0];
    const repos = getMatchedRepos(track);
    const company = (state.company || "Target Enterprise").trim();
    const team = (state.team || track.title + " Team").trim();
    const author = (state.author || "AI Systems Candidate").trim();
    const customNote = (state.customNote || "").trim();
    const modeLabel = state.mode === "plan"
      ? "30/60/90-Day Execution Plan"
      : "1-Page System Design & Risk Memo";

    const lines = [
      "# " + company + " — " + modeLabel + " (" + track.id + ": " + track.title + ")",
      "",
      "- **Target Team / Org:** " + team,
      "- **Prepared By:** " + author,
      "- **Matched Proof Repos:** " + repos.map(function (r) {{ return "`" + r.slug + "` (" + r.repo_url + ")"; }}).join(", "),
      "",
      "## Executive Thesis",
      "",
      track.design_thesis,
    ];

    if (customNote) {{
      lines.push("", "**Target Focus / Constraint:** " + customNote);
    }}

    if (state.mode === "plan") {{
      lines.push(
        "",
        "## Days 1–30: Audit & Baseline Gates",
        ""
      );
      track.plan_30.forEach(function (x) {{ lines.push("- " + x); }});
      lines.push("- **Day-30 Exit Gate:** " + track.gate_30);

      lines.push(
        "",
        "## Days 31–60: Production Guardrails & Unit Economics",
        ""
      );
      track.plan_60.forEach(function (x) {{ lines.push("- " + x); }});
      lines.push("- **Day-60 Exit Gate:** " + track.gate_60);

      lines.push(
        "",
        "## Days 61–90: P&L Sign-Off & Regression Flywheel",
        ""
      );
      track.plan_90.forEach(function (x) {{ lines.push("- " + x); }});
      lines.push("- **Day-90 Exit Gate:** " + track.gate_90);
    }} else {{
      lines.push(
        "",
        "## Reference System Topology",
        "",
        "`" + track.topology + "`",
        "",
        "## Unit Economics & Capacity Envelope",
        "",
        track.economics,
        "",
        "## 4-Stakeholder Sign-Off Checklist",
        "",
        "- **Engineering:** Deterministic CI gates, latency SLOs, and replayable failure traces.",
        "- **InfoSec:** Inline prompt-injection shield, zero-leak BYOK, and logged residual risk.",
        "- **Legal / Privacy:** PII/PHI redaction, span citations, abstention policy, and audit chain.",
        "- **Finance / FinOps:** Hard per-tenant HTTP 429 spend caps and roofline TCO attribution."
      );
    }}

    lines.push(
      "",
      "## Architecture Failure-Mode & Mitigation Matrix",
      "",
      "| Failure Mode | Production Blast Radius | Proof-Repo Control | Quantitative CI Receipt |",
      "| --- | --- | --- | --- |"
    );
    repos.forEach(function (r) {{
      lines.push(
        "| " + r.failure_mode + " | " + r.blast_radius + " | `" + r.slug + "`: " + r.control + " | " + r.receipt + " |"
      );
    }});

    lines.push(
      "",
      "## What This Does Not Show",
      "",
      track.boundary + " This memo uses public CI-verified proof repositories as architectural blueprints for " + company + " and does not claim access to proprietary internal telemetry or non-public financial data."
    );

    return lines.join("\\n") + "\\n";
  }}

  function bindEvents() {{
    els.trackSelect.addEventListener("change", function () {{
      state.trackId = els.trackSelect.value;
      saveState(state);
      render();
      setStatus("Switched to track " + state.trackId + ".");
    }});

    els.modePlanBtn.addEventListener("click", function () {{
      state.mode = "plan";
      syncControlsFromState();
      saveState(state);
      render();
      setStatus("Mode: 30/60/90-Day Execution Plan.");
    }});

    els.modeDesignBtn.addEventListener("click", function () {{
      state.mode = "design";
      syncControlsFromState();
      saveState(state);
      render();
      setStatus("Mode: 1-Page System Design & Risk Memo.");
    }});

    els.paperSelect.addEventListener("change", function () {{
      state.paper = els.paperSelect.value;
      saveState(state);
      render();
      setStatus("Paper format set to " + (state.paper === "a4" ? "ISO A4." : "US Letter."));
    }});

    [
      [els.authorInput, "author"],
      [els.companyInput, "company"],
      [els.teamInput, "team"],
      [els.customNoteInput, "customNote"]
    ].forEach(function (pair) {{
      pair[0].addEventListener("input", function () {{
        state[pair[1]] = pair[0].value;
        saveState(state);
        render();
      }});
    }});

    els.printBtn.addEventListener("click", function () {{
      setStatus("Opening print dialog for 1-page PDF export...");
      window.print();
    }});

    els.copyMdBtn.addEventListener("click", function () {{
      const md = buildMarkdown();
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(md).then(function () {{
          setStatus("Copied Markdown memo (" + md.length + " chars) to clipboard.");
        }}).catch(function () {{
          setStatus("Clipboard permission blocked; use Download .md instead.");
        }});
      }} else {{
        const ta = document.createElement("textarea");
        ta.value = md;
        document.body.appendChild(ta);
        ta.select();
        try {{
          document.execCommand("copy");
          setStatus("Copied Markdown memo (" + md.length + " chars) to clipboard.");
        }} catch (err) {{
          setStatus("Copy failed; use Download .md instead.");
        }}
        document.body.removeChild(ta);
      }}
    }});

    els.downloadMdBtn.addEventListener("click", function () {{
      const md = buildMarkdown();
      const slug = (state.company || "target").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "target";
      const suffix = state.mode === "plan" ? "30_60_90_plan" : "system_design_memo";
      const filename = state.trackId.toLowerCase() + "_" + slug + "_" + suffix + ".md";
      const blob = new Blob([md], {{ type: "text/markdown;charset=utf-8" }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(function () {{ URL.revokeObjectURL(url); }}, 500);
      setStatus("Downloaded " + filename + ".");
    }});

    els.resetBtn.addEventListener("click", function () {{
      state = Object.assign({{}}, DEFAULT_STATE);
      syncControlsFromState();
      saveState(state);
      render();
      setStatus("Reset studio controls to default values.");
    }});
  }}

  populateTrackSelect();
  populatePresets();
  populateProofChips();
  syncControlsFromState();
  bindEvents();
  render();
}})();
</script>
</body>
</html>
"""


def main() -> int:
    payload = build_studio_payload()
    html = render_html(payload)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(html, encoding="utf-8", newline="\n")
    print(f"Wrote {OUT_PATH.relative_to(REPO_ROOT)} ({len(html):,} bytes, {len(payload['tracks'])} tracks, {len(payload['proof_repos'])} proof repos)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
