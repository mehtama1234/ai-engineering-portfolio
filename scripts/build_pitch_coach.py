#!/usr/bin/env python3
"""Deterministically generate docs/career-kit/pitch-coach.html.

Builds the zero-CDN Signal Desk 90-Second Executive Pitch & Architecture
Walkthrough Teleprompter covering:
  - All 9 standalone proof repositories (deep technical walkthroughs)
  - All 17 career tracks (JF01-JF12 technical + NE01-NE05 executive/public-sector)
  - Interactive 90-second countdown teleprompter (Start / Pause / Reset, live WPM,
    rust #9a4a22 elapsed progress bar, font-size toggle, 1-click Copy Script)
  - 3 tough Staff/VP follow-up questions per repo/track with expandable plain-English
    answers anchored in verified CI receipts and explicit honest caveats
  - Explicit "What This Does Not Show" boundary section and cross-hub navigation

Theme: Signal Desk Ink-and-Paper (#f3ede2 paper, #faf6ee card, #1f1b18 ink,
#9a4a22 rust, zero green, zero external CDNs, zero banned cliches, LF-only).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = REPO_ROOT / "docs" / "career-kit" / "pitch-coach.html"
GITHUB_BASE = "https://github.com/mehtama1234"

BANNED_CLICHES: tuple[str, ...] = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)

GREEN_DISALLOWED_PATTERNS: tuple[str, ...] = (
    r"#(?:0[0-9a-f][89a-f][0-9a-f][0-9a-f]{2}|[0-3][0-9a-f][a-f][0-9a-f][0-9a-f]{2})",
    r"#(?:34d399|10b981|059669|22c55e|16a34a|4ade80|86efac|15803d|166534|2e7d32|1b5e20|00ff00|008000)",
    r"\b(?:green|lime|emerald|forestgreen|seagreen|mediumseagreen|limegreen|lightgreen|darkgreen)\b",
)

PROOF_REPOS_PITCHES: list[dict[str, Any]] = [
    {
        "id": "ai-platform-mesh",
        "num": "01",
        "title": "AI Platform Mesh",
        "subtitle": "Multi-Tenant Control Plane & Agentic Runtime",
        "tracks": ["JF04", "JF05", "JF11", "NE01", "NE05"],
        "repo_url": f"{GITHUB_BASE}/ai-platform-mesh",
        "demo_url": "https://mehtama1234.github.io/ai-platform-mesh/",
        "receipt_strip": [
            "24/24 pre-release CI gates",
            "41 ms p95 routing latency",
            "Hard HTTP 429 spend caps",
            "Zero-leak BYOK + SHA-256 Receipts",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Problem & Framing",
                "text": (
                    "Enterprise AI teams rarely fail because the base model cannot answer a prompt. "
                    "They stall in pilot sprawl because every business unit wires its own API keys, "
                    "skips spend limits, and ships without release gates. I built ai-platform-mesh "
                    "as a single multi-tenant control plane that puts routing, policy checks, cost "
                    "ceilings, and audit receipts behind one deterministic runtime."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Architecture & Verified Receipts",
                "text": (
                    "Every request enters through versioned policy evaluation and per-tenant budget "
                    "accounting before any upstream model call executes. In deterministic CI load "
                    "testing, control-plane routing holds 41 ms p95 latency, enforces hard HTTP 429 "
                    "budget cutoffs before a tenant can overrun its cap, and passes 24 out of 24 "
                    "automated pre-release gates covering schema contracts, failover, and policy "
                    "rollback. For fast enterprise pilots, Embedded Mode runs in a single container "
                    "with memory-only Bring-Your-Own-Key execution, a three-role human sign-off "
                    "workflow, and downloadable SHA-256 Proof Receipts for every evaluated run."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Executive Close",
                "text": (
                    "To be explicit about scope: those numbers come from deterministic local and CI "
                    "harnesses, not petabyte multi-region Kubernetes traffic or a third-party SOC 2 "
                    "audit. What it proves is that I engineer the exact control-plane invariants—"
                    "hard spend stops, rollbackable policy, and cryptographic receipts—that let "
                    "InfoSec, Finance, and Engineering move a pilot into production."
                ),
            },
        ],
        "boundary": (
            "Does not show live multi-region Kubernetes cluster traffic at petabyte scale "
            "or third-party SOC 2 Type II auditor attestation; latency and spend caps are "
            "verified in deterministic local/CI harnesses."
        ),
        "qa": [
            {
                "q": "How do you prevent a tenant from burning through its monthly budget during a sudden retry storm?",
                "a": (
                    "Budget accounting runs synchronously on the control-plane ingress path before "
                    "dispatching upstream. Once a tenant's accrued spend reaches its configured cap, "
                    "the gateway short-circuits with HTTP 429 rather than logging an asynchronous "
                    "alert after the invoice lands."
                ),
                "receipt": "Hard HTTP 429 per-tenant spend enforcement verified inside the 24/24 pre-release CI gate suite.",
                "caveat": "In a distributed multi-region deployment, enforcing strict global caps without latency spikes would require regional token-bucket leases backed by Redis or Spanner rather than a single-node store.",
            },
            {
                "q": "Why does Embedded Mode use memory-only BYOK instead of a standard encrypted database table?",
                "a": (
                    "During 30-day enterprise pilots, InfoSec review frequently stalls on credential "
                    "custody. Keeping tenant keys strictly in process memory for the request session "
                    "eliminates persistence-at-rest risk while still letting stakeholders test live "
                    "documents and export SHA-256 Proof Receipts."
                ),
                "receipt": "Zero-leak memory-only BYOK path and SHA-256 receipt emitter verified across 24/24 CI checks.",
                "caveat": "Memory-only BYOK is designed for pilot isolation and single-container demos; long-lived production services should integrate with customer KMS or HashiCorp Vault.",
            },
            {
                "q": "Is 41 ms p95 control-plane overhead acceptable for streaming LLM inference?",
                "a": (
                    "For most enterprise RAG and agent workflows where time-to-first-token is 300 to "
                    "1,200 ms, 41 ms p95 for policy evaluation, budget check, and audit hashing is "
                    "well within budget. For ultra-low-latency voice or real-time control loops, I "
                    "would move non-blocking audit hashing off the hot path."
                ),
                "receipt": "41 ms p95 routing latency measured under the deterministic local/CI load harness.",
                "caveat": "Measured in local CI without real WAN TLS handshakes or multi-zone network hops.",
            },
        ],
    },
    {
        "id": "trustplane-firewall",
        "num": "02",
        "title": "TrustPlane Firewall",
        "subtitle": "Runtime Prompt-Injection & Policy Shield",
        "tracks": ["JF09", "JF02", "NE02", "NE05"],
        "repo_url": f"{GITHUB_BASE}/trustplane-firewall",
        "demo_url": "https://mehtama1234.github.io/trustplane-firewall/",
        "receipt_strip": [
            "41/42 adversarial probes blocked",
            "1 explicit logged bypass case",
            "64/64 deterministic tests",
            "Inline OpenAI-compatible gate",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Problem & Framing",
                "text": (
                    "When you give an LLM access to internal tools or customer data, system prompts "
                    "are not a security boundary. Any untrusted document can carry an indirect "
                    "prompt injection that hijacks tool execution or exfiltrates secrets. I built "
                    "trustplane-firewall as an inline OpenAI-compatible runtime proxy that inspects "
                    "prompts, redacts PII and secrets, and gates tool permissions before execution."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Architecture & Verified Receipts",
                "text": (
                    "Requests pass through layered deterministic normalization, obfuscation "
                    "decoding, policy classification, and signed tool-permission checks. Across "
                    "its adversarial test suite, TrustPlane blocks 41 out of 42 red-team probes "
                    "while holding 0.00% false-positive rate on clean traffic and passing 64 out "
                    "of 64 deterministic unit and regression tests. Just as important: instead of "
                    "claiming 100% immunity, the repository explicitly logs its 1 known bypass case "
                    "in CI so security reviewers see residual risk directly in the audit trail."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Executive Close",
                "text": (
                    "This does not claim immunity against adaptive zero-day jailbreaks or "
                    "multimodal steganography. In fact, documenting the 1 logged bypass is the "
                    "exact proof of why runtime firewalls must pair with least-privilege tool "
                    "tokens and human approval gates. It shows I build AI security like a "
                    "realistic risk engineer, not a vendor selling magic."
                ),
            },
        ],
        "boundary": (
            "Does not claim 100% immunity against adaptive zero-day jailbreaks or multimodal "
            "steganographic payloads; the 1 logged bypass demonstrates why defense-in-depth "
            "remains mandatory."
        ),
        "qa": [
            {
                "q": "Why leave 1 known bypass open in your test suite instead of patching a regex to hit 42/42?",
                "a": (
                    "Hardcoding a rule to chase a 100% benchmark score creates false confidence and "
                    "often spikes false positives on legitimate user prompts. Keeping the 1 known "
                    "bypass explicitly logged forces the surrounding architecture—least-privilege "
                    "tool tokens and egress caps—to carry real defense-in-depth."
                ),
                "receipt": "41/42 adversarial probes blocked, 1 explicit logged bypass, 64/64 deterministic tests passing.",
                "caveat": "Adaptive human red-teamers will always discover novel encodings beyond a static 42-probe fixture.",
            },
            {
                "q": "How do you defend against indirect prompt injection hidden inside retrieved RAG documents?",
                "a": (
                    "TrustPlane treats retrieved context as untrusted data rather than trusted "
                    "instructions, screens payloads after decoding obfuscation layers, and requires "
                    "signed permission scopes before any downstream MCP or function call can run."
                ),
                "receipt": "Deterministic normalization, secret/PII redaction, and tool-scope checks verified in the 64-test suite.",
                "caveat": "Text-only screening does not inspect raw images or audio streams for multimodal steganographic payloads.",
            },
            {
                "q": "How do you keep security false positives from breaking real customer workflows?",
                "a": (
                    "Every new rule is gated against a benign regression corpus so legitimate "
                    "engineering, legal, and clinical prompts are not blocked. High-ambiguity cases "
                    "can route to audit-only or human-review escalation instead of silent drops."
                ),
                "receipt": "0.00% false-positive rate verified on the benign fixture set in CI.",
                "caveat": "Real enterprise traffic has domain jargon that requires shadow-mode calibration before enforcing hard blocks.",
            },
        ],
    },
    {
        "id": "inferlens-bench",
        "num": "03",
        "title": "InferLens Bench",
        "subtitle": "Inference Roofline, KV-Cache & Failover Economics",
        "tracks": ["JF05", "JF06", "JF07", "NE03"],
        "repo_url": f"{GITHUB_BASE}/inferlens-bench",
        "demo_url": "https://mehtama1234.github.io/inferlens-bench/",
        "receipt_strip": [
            "Prefill vs decode roofline",
            "Analytical KV-cache sizing",
            "Multi-region failover model",
            "Cost per 1M tokens economics",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Problem & Framing",
                "text": (
                    "Most LLM serving budgets blow up for two predictable reasons: teams buy GPUs "
                    "based on peak FLOPs when token decode is actually memory-bandwidth bound, and "
                    "they forget to price KV-cache growth and multi-region failover. I built "
                    "inferlens-bench to turn hardware specs and workload shapes into deterministic "
                    "latency, memory, and cost-per-million-token plans."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Architecture & Verified Receipts",
                "text": (
                    "InferLens separates prefill compute bounds from decode HBM bandwidth bounds "
                    "using an analytical roofline engine, then computes exact KV-cache memory "
                    "footprints across batch size, sequence length, GQA head count, and quantization "
                    "precision. On the serving side, it includes an async SSE time-to-first-token "
                    "and inter-token-latency profiler paired with a circuit-breaker router and a "
                    "multi-region failover unit-economics model comparing active-active against "
                    "warm-standby capacity."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Executive Close",
                "text": (
                    "To be clear on boundaries: this is an analytical planner and deterministic "
                    "profiler, not live multi-cluster vLLM telemetry under negotiated cloud "
                    "enterprise discounts. It gives infrastructure and FinOps leaders a transparent "
                    "baseline before signing seven-figure GPU commitments, and shows I connect "
                    "kernel physics directly to unit economics."
                ),
            },
        ],
        "boundary": (
            "Does not replace live GPU cluster telemetry from vLLM/TensorRT-LLM under real "
            "customer burst distributions or negotiated cloud enterprise discount schedules."
        ),
        "qa": [
            {
                "q": "Why separate prefill and decode rooflines instead of reporting a single tokens-per-second number?",
                "a": (
                    "Prefill processes prompt tokens in parallel and is typically compute-bound, "
                    "whereas autoregressive decode streams model weights and KV-cache from HBM for "
                    "every generated token and is bandwidth-bound. Collapsing them hides whether "
                    "you need more FLOPs, more HBM bandwidth, or disaggregated serving."
                ),
                "receipt": "Deterministic prefill/decode roofline separation and analytical KV-cache sizing verified in CI.",
                "caveat": "Real engines like vLLM or SGLang add scheduling overhead, prefix-cache hit variance, and CUDA graph launch effects.",
            },
            {
                "q": "What happens to your KV-cache math when context lengths jump from 8K to 128K?",
                "a": (
                    "KV-cache grows linearly with sequence length and concurrency, quickly crowding "
                    "out batch size and pushing decode into lower GPU utilization. InferLens models "
                    "GQA compression and FP8/INT8 KV quantization so teams see the exact concurrency "
                    "cliff before production traffic hits it."
                ),
                "receipt": "Exact KV-cache memory equations parameterized by layers, GQA heads, sequence length, batch, and bytes-per-element.",
                "caveat": "Does not benchmark accuracy degradation from aggressive KV quantization on task-specific evals.",
            },
            {
                "q": "How do you justify warm-standby vs active-active multi-region failover to a CFO?",
                "a": (
                    "Active-active doubles baseline idle GPU burn unless both regions carry live "
                    "traffic, while warm-standby trades a measured cold-start window for lower "
                    "steady-state cost per million tokens. InferLens puts both options side by side "
                    "with explicit SLA and dollar-per-million-token tradeoffs."
                ),
                "receipt": "Multi-region failover unit-economics calculator modeling cost per 1M tokens across topologies.",
                "caveat": "Uses published list-price cloud GPU rates rather than private reserved-instance enterprise contracts.",
            },
        ],
    },
    {
        "id": "vericite-rag",
        "num": "04",
        "title": "VeriCite RAG",
        "subtitle": "Citation-Verified Retrieval & Abstention",
        "tracks": ["JF03", "JF10", "JF11", "NE02"],
        "repo_url": f"{GITHUB_BASE}/vericite-rag",
        "demo_url": "https://mehtama1234.github.io/vericite-rag/",
        "receipt_strip": [
            "Recall@5 = 0.9722 · MRR = 1.0000",
            "Strict claim-to-source spans",
            "Deterministic abstention gate",
            "Human escalation queue",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Problem & Framing",
                "text": (
                    "Standard RAG demos look impressive until a model cites a real document while "
                    "quietly inventing a number that is not in the passage. In legal, clinical, or "
                    "financial workflows, a confident hallucination is far worse than saying 'I do "
                    "not have enough evidence.' I built vericite-rag to make citation verification "
                    "and abstention first-class system invariants."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Architecture & Verified Receipts",
                "text": (
                    "VeriCite combines hybrid keyword and dense retrieval—reaching Recall@5 of "
                    "0.9722 and MRR of 1.0000 on its evaluation benchmark—with a strict "
                    "claim-to-source span verifier. Every factual claim must map to an exact "
                    "supporting span in the retrieved corpus before an answer is released. When "
                    "evidence coverage falls below threshold or sources conflict, the pipeline "
                    "deterministically abstains and packages a structured escalation ticket for a "
                    "human reviewer instead of guessing."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Executive Close",
                "text": (
                    "This does not guarantee medical or legal correctness on unindexed private "
                    "corpora, and it never replaces qualified human judgment when escalation fires. "
                    "What it proves is an engineering architecture that treats abstention as a "
                    "measurable safety feature—reducing liability before an ungrounded claim ever "
                    "reaches an end user."
                ),
            },
        ],
        "boundary": (
            "Does not guarantee legal or medical correctness on unindexed private corpora "
            "or replace qualified human domain review when escalation is triggered."
        ),
        "qa": [
            {
                "q": "How does VeriCite catch a model that cites a real paragraph but distorts the conclusion?",
                "a": (
                    "Citation presence alone is not enough. VeriCite checks claim-level entailment "
                    "and exact span grounding against the retrieved text; if a claim lacks span "
                    "support or contradicts the passage, the gate blocks emission and triggers "
                    "abstention."
                ),
                "receipt": "Strict claim-to-source span verification and deterministic abstention verified in CI.",
                "caveat": "Subtle domain-specific inference or implicit negation in complex legal/clinical prose still benefits from human review.",
            },
            {
                "q": "If your abstention threshold is too strict, won't users abandon the tool because it refuses too often?",
                "a": (
                    "That is why abstention is tracked alongside Recall@5 and escalation volume as "
                    "a tunable precision-recall tradeoff. High-stakes regulated workflows accept "
                    "higher abstention rates, while internal search can relax thresholds and log "
                    "low-confidence spans for corpus gap analysis."
                ),
                "receipt": "Recall@5 = 0.9722 and MRR = 1.0000 on the curated hybrid retrieval benchmark plus structured escalation packets.",
                "caveat": "Optimal abstention thresholds must be calibrated on each customer's real query distribution.",
            },
            {
                "q": "Why use hybrid keyword plus dense retrieval instead of pure embeddings?",
                "a": (
                    "Dense embeddings capture semantic paraphrases but routinely miss exact SKU "
                    "codes, statute numbers, drug dosages, and policy IDs. Hybrid retrieval fuses "
                    "lexical exactness with semantic recall so exact identifiers stay at rank 1."
                ),
                "receipt": "Hybrid lexical + dense pipeline achieving MRR = 1.0000 on the benchmark suite.",
                "caveat": "Curated local benchmark corpora are cleaner than unnormalized enterprise PDF dumps with OCR noise.",
            },
        ],
    },
    {
        "id": "clinical-audit-workbench",
        "num": "05",
        "title": "Clinical Audit Workbench",
        "subtitle": "HIPAA Safe Harbor & 21 CFR Part 11",
        "tracks": ["JF10", "JF09", "NE02"],
        "repo_url": f"{GITHUB_BASE}/clinical-audit-workbench",
        "demo_url": "https://mehtama1234.github.io/clinical-audit-workbench/",
        "receipt_strip": [
            "HIPAA Safe Harbor redaction",
            "21 CFR Part 11 audit exports",
            "Hash-chained tamper vault",
            "Synthetic clinical fixtures",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Problem & Framing",
                "text": (
                    "Healthcare and life-sciences AI deployments rarely fail on model accuracy "
                    "alone; they fail compliance review when PHI leaks into prompts or when an "
                    "auditor asks who approved a clinical summary six months ago. I built "
                    "clinical-audit-workbench to demonstrate deterministic PHI de-identification, "
                    "clinician sign-off queues, and tamper-evident audit exports."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Architecture & Verified Receipts",
                "text": (
                    "Incoming structured and free-text clinical notes pass through automated HIPAA "
                    "Safe Harbor identifier redaction before downstream inference. High-risk "
                    "outputs route into a risk-stratified human-in-the-loop clinician sign-off "
                    "queue rather than auto-publishing. Every redaction event, model decision, "
                    "and reviewer sign-off is written into a hash-chained Merkle audit vault "
                    "aligned with FDA 21 CFR Part 11 and EU AI Act traceability requirements, "
                    "with reproducible CI tests proving redaction completeness and chain integrity."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Executive Close",
                "text": (
                    "To state the boundary clearly: all fixtures are synthetic clinical records. "
                    "This repository does not process live patient PHI, does not claim FDA 510(k) "
                    "clearance, and never substitutes for hospital IRB or Privacy Officer sign-off. "
                    "It shows I can translate regulatory text into verifiable, audit-ready code."
                ),
            },
        ],
        "boundary": (
            "Does not process live patient PHI, constitute FDA clearance, or substitute for "
            "hospital IRB / institutional privacy officer sign-off; all tests use synthetic records."
        ),
        "qa": [
            {
                "q": "How do you prove an audit log was not edited retroactively before an FDA inspection?",
                "a": (
                    "Each audit record includes the cryptographic hash of the previous record in a "
                    "hash-chained export bundle. Modifying or deleting any historical entry breaks "
                    "downstream chain verification immediately during export validation."
                ),
                "receipt": "21 CFR Part 11 hash-chained tamper-evident audit export verified in CI tests.",
                "caveat": "In production, root hashes should also be anchored to an external WORM store or signed by an HSM to prevent full-chain rewrite by a compromised admin.",
            },
            {
                "q": "Regex-based PHI redaction misses messy clinical shorthand. How do you handle residual leakage?",
                "a": (
                    "Safe Harbor deterministic rules catch structured identifiers reliably, and "
                    "the workbench pairs them with conservative risk stratification and human "
                    "review queues rather than treating automated redaction as infallible."
                ),
                "receipt": "Automated HIPAA Safe Harbor identifier redaction verified on structured and free-text synthetic notes.",
                "caveat": "Real hospital EHR notes contain idiosyncratic abbreviations and rare identifiers that require domain-tuned NER plus institutional Privacy Officer audit.",
            },
            {
                "q": "What separates this software pattern from actual FDA SaMD clearance?",
                "a": (
                    "FDA Software as a Medical Device clearance requires a Quality Management "
                    "System, clinical validation studies on real patient cohorts, intended-use "
                    "labeling, and formal regulatory submission. This repo supplies the technical "
                    "traceability and redaction controls that support that process."
                ),
                "receipt": "Explicit synthetic-fixture boundary and reproducible compliance verification tests.",
                "caveat": "No live PHI, clinical trial data, or formal FDA 510(k)/De Novo clearance is claimed.",
            },
        ],
    },
    {
        "id": "dataforge-align",
        "num": "06",
        "title": "DataForge Align",
        "subtitle": "Preference Data Curation & Controlled DPO Sweep",
        "tracks": ["JF01", "JF02", "JF03"],
        "repo_url": f"{GITHUB_BASE}/dataforge-align",
        "demo_url": "https://mehtama1234.github.io/dataforge-align/",
        "receipt_strip": [
            "Uncleaned 81.25% -> Cleaned 100.0%",
            "+18.75 pts holdout recovery",
            "6x holdout loss reduction",
            "MinHash dedup + 8/13-gram quarantine",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Problem & Framing",
                "text": (
                    "Post-training teams often spend weeks tuning DPO beta schedules or learning "
                    "rates when the real bottleneck is silently flipped preference labels and "
                    "benchmark leakage in their dataset. I built dataforge-align to isolate the "
                    "causal impact of preference-data hygiene before optimization ever starts."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Architecture & Verified Receipts",
                "text": (
                    "DataForge runs MinHash near-duplicate removal, 8- and 13-gram benchmark "
                    "contamination quarantine, and preference-pair consistency checks before "
                    "running a controlled Direct Preference Optimization sweep. The ablation "
                    "receipt is stark: under stronger optimization, uncleaned preference pairs "
                    "degrade holdout accuracy from 100% down to 81.25%. Running the exact same "
                    "DPO sweep on the cleaned corpus holds 100.0% holdout accuracy—a +18.75-point "
                    "recovery—while cutting holdout loss by 6x."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Executive Close",
                "text": (
                    "I am careful not to overclaim: a controlled causal ablation does not mean "
                    "100% accuracy transfers identically to 70B-parameter open-ended human "
                    "preference benchmarks. What it proves is scientific discipline—quarantining "
                    "leakage and measuring data quality before burning GPU hours."
                ),
            },
        ],
        "boundary": (
            "Does not claim 100% accuracy transfers identically to 70B+ frontier-scale open-ended "
            "human preference benchmarks; it is a controlled causal ablation isolating data hygiene."
        ),
        "qa": [
            {
                "q": "Why did stronger optimization make the uncleaned DPO run perform worse on holdout?",
                "a": (
                    "With noisy or flipped preference pairs, stronger optimization fits the label "
                    "noise instead of the true preference boundary. As training steps increase, the "
                    "policy memorizes contradictions and holdout accuracy drops from 100% to 81.25%."
                ),
                "receipt": "Controlled DPO sweep: uncleaned 81.25% vs cleaned 100.0% holdout accuracy (+18.75 pts) and 6x lower holdout loss.",
                "caveat": "Small-scale controlled sweep isolates label noise cleanly; large-scale RLHF also faces reward hacking and distribution shift.",
            },
            {
                "q": "Why quarantine both 8-gram and 13-gram overlaps instead of exact string matching?",
                "a": (
                    "Exact string matching misses lightly paraphrased or reformatted evaluation "
                    "questions. Combining MinHash near-deduplication with 8-gram and 13-gram "
                    "contamination checks catches partial eval leakage before training starts."
                ),
                "receipt": "MinHash dedup + 8/13-gram benchmark quarantine integrated ahead of the DPO sweep.",
                "caveat": "N-gram matching cannot catch semantic rewrites in another language without embedding-based contamination checks.",
            },
            {
                "q": "How would you scale this curation pipeline to tens of millions of preference pairs?",
                "a": (
                    "The stages decompose cleanly for distributed execution: LSH-banded MinHash "
                    "dedup and n-gram bloom filters run in Spark or Ray Data, followed by "
                    "stratified judge-disagreement sampling to prioritize human relabeling."
                ),
                "receipt": "Modular deterministic curation stages verified in local CI.",
                "caveat": "Current repo runs deterministically on local CPU fixtures rather than a distributed Ray/Spark cluster.",
            },
        ],
    },
    {
        "id": "triton-kernel-lab",
        "num": "07",
        "title": "Triton Kernel Lab",
        "subtitle": "Fused GPU Kernels & H100/B200 Roofline",
        "tracks": ["JF06", "JF01", "JF05"],
        "repo_url": f"{GITHUB_BASE}/triton-kernel-lab",
        "demo_url": "https://mehtama1234.github.io/triton-kernel-lab/",
        "receipt_strip": [
            "Fused RMSNorm: 2.5x HBM cut",
            "FlashAttention: 33.0x HBM cut",
            "max_abs_err < 1e-12",
            "H100 / B200 roofline model",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Problem & Framing",
                "text": (
                    "Modern GPUs starve on memory bandwidth far more often than they starve on "
                    "tensor-core math. Naive PyTorch ops bounce intermediate tensors back and "
                    "forth to HBM, wasting the majority of wall-clock time. I built "
                    "triton-kernel-lab to prove kernel fusion, SRAM tiling, and roofline physics "
                    "with exact numerical verification."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Architecture & Verified Receipts",
                "text": (
                    "The repository implements a @triton.jit fused RMSNorm kernel that eliminates "
                    "intermediate HBM writes for a 2.5x HBM traffic reduction, alongside an "
                    "SRAM-tiled online-softmax FlashAttention implementation achieving a 33.0x HBM "
                    "traffic reduction with max_abs_err below 1e-12 against the reference for both "
                    "causal and non-causal masks. It pairs those kernels with an analytical H100 "
                    "SXM5 (295.2 FLOPs/Byte ridge) and B200 SXM (281.2 FLOPs/Byte ridge) roofline "
                    "model and a live interactive browser roofline explorer."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Executive Close",
                "text": (
                    "Being completely transparent: CPU CI verifies numerical equivalence and HBM "
                    "traffic math, not physical B200 silicon wall-clock Nsight Compute warp "
                    "occupancy across multi-node NVLink. What it demonstrates is first-principles "
                    "mastery of arithmetic intensity, online softmax stability, and memory-hierarchy "
                    "optimization."
                ),
            },
        ],
        "boundary": (
            "Does not include physical B200 silicon wall-clock profiling across multi-node NVLink "
            "fabrics; numerical verification and HBM traffic reductions are proven deterministically."
        ),
        "qa": [
            {
                "q": "How does online softmax in FlashAttention avoid materializing the N-by-N attention matrix in HBM?",
                "a": (
                    "Instead of computing all QK^T scores into HBM before normalizing, each tile "
                    "stays in on-chip SRAM while tracking running row maxima and rescaling the "
                    "running denominator and output accumulator as new K/V blocks stream in."
                ),
                "receipt": "SRAM-tiled FlashAttention achieving 33.0x HBM reduction with max_abs_err < 1e-12 (causal & non-causal).",
                "caveat": "FP16/BF16 hardware execution introduces higher rounding variance than FP64 reference validation.",
            },
            {
                "q": "Why does fused RMSNorm cut HBM traffic by 2.5x rather than 10x?",
                "a": (
                    "Unfused RMSNorm reads and writes intermediate squared, mean, and normalized "
                    "tensors across multiple kernel launches. Fusing them reduces memory movement "
                    "to a single read of inputs/weights and a single write of output—bounded by "
                    "the minimum compulsory HBM traffic, which yields 2.5x."
                ),
                "receipt": "@triton.jit fused RMSNorm verified at 2.5x HBM traffic reduction.",
                "caveat": "Actual wall-clock speedup depends on hidden dimension, batch size, and L2 cache residency on physical GPUs.",
            },
            {
                "q": "What is the first thing you would profile when moving these kernels onto physical H100 or B200 hardware?",
                "a": (
                    "I would run Nsight Compute to inspect achieved HBM throughput versus peak, "
                    "shared-memory bank conflicts, register spilling, and warp stall reasons—"
                    "then autotune block sizes (BLOCK_M, BLOCK_N, num_warps, num_stages) for the "
                    "target SM architecture."
                ),
                "receipt": "H100 SXM5 (295.2 FLOPs/Byte) and B200 SXM (281.2 FLOPs/Byte) roofline models verified in CI.",
                "caveat": "CPU CI cannot execute physical CUDA warps or measure real Nsight Compute counters.",
            },
        ],
    },
    {
        "id": "silicon-roofline-rtl",
        "num": "08",
        "title": "Silicon Roofline RTL",
        "subtitle": "Synthesizable SystemVerilog Systolic Array & 7nm Energy",
        "tracks": ["JF07", "JF06", "NE03"],
        "repo_url": f"{GITHUB_BASE}/silicon-roofline-rtl",
        "demo_url": "https://mehtama1234.github.io/silicon-roofline-rtl/",
        "receipt_strip": [
            "4x4 INT8 systolic RTL (.sv)",
            "0 bit mismatches verifier",
            "7nm 11.9x WS energy savings",
            "Live wave-front demo",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Problem & Framing",
                "text": (
                    "At 7nm process nodes, fetching a weight from off-chip DRAM costs roughly "
                    "100x more energy than performing an INT8 multiply-accumulate. That single "
                    "physical law is why AI accelerators exist. I built silicon-roofline-rtl to "
                    "implement a synthesizable systolic array in SystemVerilog and verify both "
                    "cycle-accurate wave-front behavior and dataflow energy economics."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Architecture & Verified Receipts",
                "text": (
                    "The hardware design consists of a synthesizable INT8 weight-stationary MAC "
                    "processing element (mac_pe.sv) tiled into a 4x4 systolic array "
                    "(systolic_4x4.sv) with skewed activation ingress and partial-sum accumulation. "
                    "A cycle-accurate Python wave-front verifier confirms 0 bit mismatches across "
                    "signed -128 to 127 edge cases. Paired with a 7nm-class architectural energy "
                    "model, it proves 11.9x energy savings from weight-stationary SRAM reuse "
                    "compared to naive DRAM fetching—all inspectable in a live browser demo."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Executive Close",
                "text": (
                    "To keep boundaries exact: this repository verifies RTL functional wave-fronts "
                    "and analytical 7nm energy balance; it does not include foundry PDK synthesis, "
                    "place-and-route timing closure, or GDSII tape-out. It proves I can bridge "
                    "software rooflines all the way down to cycle-accurate hardware dataflows."
                ),
            },
        ],
        "boundary": (
            "Does not include post-place-and-route GDSII tape-out, foundry PDK timing sign-off, "
            "or measured bench power on fabricated silicon."
        ),
        "qa": [
            {
                "q": "Why choose a weight-stationary dataflow instead of output-stationary for this 4x4 array?",
                "a": (
                    "In matrix-heavy inference where weights are reused across many activation "
                    "vectors, pinning weights inside each PE register avoids repeated SRAM and "
                    "DRAM fetches. The 7nm energy model quantifies this directly at 11.9x energy "
                    "savings over naive DRAM fetches."
                ),
                "receipt": "Synthesizable mac_pe.sv + systolic_4x4.sv + 7nm energy model proving 11.9x weight-stationary savings.",
                "caveat": "For batch-size-1 autoregressive decode where weight reuse is low, output-stationary or hybrid dataflows can be more effective.",
            },
            {
                "q": "How do you prevent signed INT8 overflow during accumulation inside the PE?",
                "a": (
                    "Each MAC PE multiplies signed 8-bit inputs into a wider signed accumulator "
                    "width so repeated worst-case -128 * -128 products cannot wrap around. The "
                    "bit-exact verifier explicitly tests signed -128..127 boundary vectors."
                ),
                "receipt": "Bit-exact cycle-accurate verifier confirming 0 bit mismatches across signed -128..127 edge cases.",
                "caveat": "Quantization rescaling and saturation rounding at array egress depend on the target model's post-accumulation quantization scheme.",
            },
            {
                "q": "What is required to take systolic_4x4.sv from functional verification to physical silicon?",
                "a": (
                    "You need foundry PDK standard-cell synthesis, static timing analysis closure "
                    "at target clock frequency, clock-tree synthesis, floorplanning with SRAM "
                    "macros, power-grid IR-drop analysis, and DFT scan-chain insertion."
                ),
                "receipt": "Synthesizable SystemVerilog RTL verified functionally against the cycle-accurate reference.",
                "caveat": "No foundry PDK, STA sign-off, or fabricated bench power measurements are included in this open repo.",
            },
        ],
    },
    {
        "id": "physai-safety-sim",
        "num": "09",
        "title": "PhysAI Safety Sim",
        "subtitle": "Control Barrier Function Shield & ROS2 Telemetry",
        "tracks": ["JF08", "NE05"],
        "repo_url": f"{GITHUB_BASE}/physai-safety-sim",
        "demo_url": "https://mehtama1234.github.io/physai-safety-sim/",
        "receipt_strip": [
            "100.0% (200/200) episode safety",
            "vs 0.95^20 = 35.85% failure law",
            "Stopping-distance CBF shield",
            "ROS2 JSONL telemetry stream",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Problem & Framing",
                "text": (
                    "A learned robotics policy that is 95% reliable per step sounds solid until "
                    "you run a 20-step episode: 0.95 to the 20th power is only 35.85% episode "
                    "safety. In physical AI, you cannot rely on neural policy probabilities alone "
                    "to avoid collisions. I built physai-safety-sim to wrap learned policies in a "
                    "deterministic mathematical safety shield."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Architecture & Verified Receipts",
                "text": (
                    "At every control step, the nominal policy command passes through a "
                    "stopping-distance Control Barrier Function filter that computes exact "
                    "braking margins under bounded actuator noise. Whenever a proposed action "
                    "would violate the forward-invariant safety envelope, the CBF shield projects "
                    "it to the closest safe control command. Across 200 simulated episodes with "
                    "5% per-step policy spikes, the shielded controller achieves 100.0% (200 out "
                    "of 200) constraint satisfaction versus the 35.85% unshielded compounding law, "
                    "emitting ROS2-compatible JSONL telemetry for every intervention."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Executive Close",
                "text": (
                    "To be explicit about scope: this runs deterministic 2D planar kinematics with "
                    "bounded disturbance noise—not 6-DOF rigid-body contact physics or ISO 10218 "
                    "hardware certification. It demonstrates how I combine learned policies with "
                    "deterministic control-theoretic envelopes and auditable ROS2 telemetry."
                ),
            },
        ],
        "boundary": (
            "Does not show physical robot actuator wear, sensor-noise field trials on real hardware, "
            "or ISO 10218 / DO-178C safety certification."
        ),
        "qa": [
            {
                "q": "If your CBF shield guarantees 100% safety, why doesn't it just freeze the robot in place?",
                "a": (
                    "The CBF filter acts as a minimum-intervention projection: when the nominal "
                    "policy is inside the safe stopping-distance envelope, the command passes "
                    "through untouched. It only clips or brakes along the boundary needed to "
                    "preserve forward invariance."
                ),
                "receipt": "100.0% (200/200) episode safety under bounded actuator noise and 5% per-step policy spikes.",
                "caveat": "In cluttered 3D environments with moving obstacles, naive CBFs can still hit local deadlocks unless paired with a higher-level planner.",
            },
            {
                "q": "What breaks a Control Barrier Function shield in real-world sim-to-real deployment?",
                "a": (
                    "Unmodeled actuator latency, tire/surface friction drops that invalidate the "
                    "braking-distance bound, and perception state-estimation errors. In real "
                    "hardware, you must inflate the barrier margin using worst-case latency and "
                    "state-uncertainty bounds."
                ),
                "receipt": "Explicit bounded-disturbance stopping-distance formulation with ROS2 JSONL intervention telemetry.",
                "caveat": "Current simulation is 2D planar kinematics, not 6-DOF contact dynamics or physical actuator hardware.",
            },
            {
                "q": "Why emit ROS2-compatible JSONL telemetry from a deterministic simulator?",
                "a": (
                    "Robotics teams need the exact same audit schema in simulation and on hardware "
                    "so regression pipelines can replay barrier margins, intervention counts, and "
                    "near-miss events without rewriting log parsers."
                ),
                "receipt": "Deterministic ROS2 JSONL trajectory export (reports/sample_trajectory.jsonl) verified in CI.",
                "caveat": "JSONL offline replay is complementary to, not a replacement for, live DDS/ROS2 bag recording at real-time control rates.",
            },
        ],
    },
]

TRACK_PITCHES: list[dict[str, Any]] = [
    {
        "id": "JF01",
        "group": "technical",
        "title": "Frontier Research & Pre-Training",
        "subtitle": "AI Research & Pre-Training Systems Engineer | Data Quality, Scaling Laws & Alignment",
        "lead_repos": ["dataforge-align", "triton-kernel-lab"],
        "secondary_repos": ["inferlens-bench"],
        "receipt_strip": [
            "DPO +18.75 pts / 6x lower loss",
            "FlashAttention 33.0x HBM cut",
            "max_abs_err < 1e-12",
            "23,893-role market census",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "Frontier pre-training and research teams do not just need ideas on a "
                    "whiteboard; they need engineers who treat data hygiene, kernel efficiency, "
                    "and ablations as deterministic systems. My work focuses on eliminating silent "
                    "data corruption and memory-bandwidth bottlenecks before training runs burn "
                    "compute."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "Two standalone proof repos anchor this track. In dataforge-align, I built a "
                    "MinHash deduplication and 8/13-gram contamination quarantine pipeline and "
                    "ran a controlled DPO sweep proving uncleaned preference pairs drop holdout "
                    "accuracy from 100% to 81.25%, while cleaning restores 100.0% (+18.75 points) "
                    "and cuts holdout loss 6x. In triton-kernel-lab, I implemented fused RMSNorm "
                    "(2.5x HBM reduction) and SRAM-tiled FlashAttention (33.0x HBM reduction, "
                    "max_abs_err below 1e-12) alongside H100 and B200 roofline models."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "I am transparent about scope: these CI receipts verify controlled alignment "
                    "ablations and numerical kernel equivalence on local harnesses, not "
                    "multi-thousand-GPU frontier pre-training runs. What I bring to your research "
                    "team is rigorous ablation design, clean data pipelines, and roofline-aware "
                    "systems execution."
                ),
            },
        ],
        "boundary": (
            "CI receipts verify deterministic CPU/small-scale alignment sweeps and kernel "
            "numerical equivalence, not multi-thousand-GPU frontier pre-training runs."
        ),
        "qa": [
            {
                "q": "When a scaling run plateaus earlier than predicted, what do you inspect first?",
                "a": (
                    "Data mixture quality and near-duplicate/contamination ratios first, followed "
                    "by gradient norm spikes, precision-loss hotspots, and dataloader throughput. "
                    "In dataforge-align, noisy labels alone cost 18.75 points of holdout accuracy "
                    "even with identical optimizer settings."
                ),
                "receipt": "dataforge-align controlled ablation: 81.25% uncleaned vs 100.0% cleaned holdout accuracy, 6x lower loss.",
                "caveat": "Large-scale pre-training plateaus can also stem from learning-rate schedule mismatch or token-budget under-training.",
            },
            {
                "q": "How do you validate a custom fused kernel before letting it touch a multi-day training run?",
                "a": (
                    "Bitwise or tight-tolerance numerical equivalence against an FP64 reference "
                    "across edge shapes, causal/non-causal masks, and backward gradients, followed "
                    "by memory-traffic verification against the hardware roofline."
                ),
                "receipt": "triton-kernel-lab FlashAttention verified at max_abs_err < 1e-12 across causal and non-causal masks.",
                "caveat": "Physical GPU runs also require BF16/FP8 drift tests and Nsight Compute profiling on target silicon.",
            },
            {
                "q": "Why invest in contamination quarantine if web-scale corpora are already deduplicated?",
                "a": (
                    "Document-level deduplication misses n-gram overlap with evaluation suites "
                    "embedded inside blog posts or papers. Quarantining 8- and 13-gram matches "
                    "protects benchmark integrity so scaling curves reflect real generalization."
                ),
                "receipt": "MinHash dedup + 8/13-gram quarantine pipeline verified in dataforge-align CI.",
                "caveat": "N-gram quarantine should be paired with semantic contamination checks for translated or paraphrased evals.",
            },
        ],
    },
    {
        "id": "JF02",
        "group": "technical",
        "title": "Post-Training, RL & Alignment",
        "subtitle": "Post-Training & RL Alignment Engineer | Preference Data Curation, DPO/GRPO & Eval Harnesses",
        "lead_repos": ["dataforge-align", "trustplane-firewall"],
        "secondary_repos": ["vericite-rag"],
        "receipt_strip": [
            "DPO +18.75 pts / 6x loss cut",
            "41/42 red-team probes blocked",
            "64/64 deterministic eval tests",
            "37 JF02 full-JD benchmarks",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "Post-training is where a capable base model becomes either a trustworthy "
                    "product or a brittle demo. Most alignment regressions trace back to noisy "
                    "preference pairs and weak adversarial evals. I specialize in preference-data "
                    "curation, reproducible DPO ablations, and red-team regression harnesses."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "In dataforge-align, I proved via controlled DPO sweep that uncleaned "
                    "preference pairs drop holdout accuracy to 81.25% under stronger optimization, "
                    "whereas cleaning holds 100.0% (+18.75 points) and cuts holdout loss 6x. To "
                    "verify runtime safety behavior after alignment, I built trustplane-firewall, "
                    "blocking 41 out of 42 adversarial prompt-injection probes with 64 out of 64 "
                    "passing tests and explicitly logging its 1 known bypass case so residual risk "
                    "is never hidden."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To stay grounded: these repos verify controlled post-training sweeps and "
                    "deterministic eval harnesses, not multi-node RLHF cluster runs. They show I "
                    "build clean data loops, honest red-team gates, and reproducible alignment "
                    "experiments that ship without silent regressions."
                ),
            },
        ],
        "boundary": (
            "Demonstrates controlled post-training data-quality sweeps and deterministic "
            "evaluation harnesses rather than large-scale multi-node RLHF cluster runs."
        ),
        "qa": [
            {
                "q": "How do you diagnose reward hacking vs preference-label noise during post-training?",
                "a": (
                    "I separate them with held-out preference pairs audited for label agreement "
                    "plus out-of-distribution behavioral probes. Label noise hurts clean holdout "
                    "loss directly, whereas reward hacking inflates proxy reward while degrading "
                    "human or rubric-graded outputs."
                ),
                "receipt": "dataforge-align isolates label noise with a 6x holdout loss reduction on cleaned pairs.",
                "caveat": "Open-ended RLHF/GRPO runs also require KL-divergence monitoring and human spot audits.",
            },
            {
                "q": "Why log a known safety bypass openly instead of tuning the classifier until the suite is 100%?",
                "a": (
                    "Overfitting to a fixed red-team suite creates illusionary safety and triggers "
                    "over-refusal on benign tasks. Logging the 1 known bypass in trustplane-firewall "
                    "forces engineering to pair alignment with runtime policy boundaries."
                ),
                "receipt": "trustplane-firewall: 41/42 probes blocked, 1 explicit logged bypass, 64/64 tests.",
                "caveat": "Static probe suites must be refreshed continuously against adaptive jailbreaks.",
            },
            {
                "q": "How do you prevent alignment tuning from increasing hallucinations on factual queries?",
                "a": (
                    "Pair preference optimization with grounded abstention evals like vericite-rag "
                    "so the model is rewarded for refusing when evidence is missing instead of "
                    "fabricating fluent answers."
                ),
                "receipt": "vericite-rag span-verified citation and deterministic abstention gate.",
                "caveat": "Balancing helpfulness against abstention requires task-specific calibration with product owners.",
            },
        ],
    },
    {
        "id": "JF03",
        "group": "technical",
        "title": "Applied AI, RAG & Data Science",
        "subtitle": "Applied AI & Grounded RAG Engineer | Citation Verification, Abstention & Production Evals",
        "lead_repos": ["vericite-rag", "ai-platform-mesh"],
        "secondary_repos": ["dataforge-align"],
        "receipt_strip": [
            "Recall@5 = 0.9722 · MRR = 1.0000",
            "Claim-to-source abstention gate",
            "24/24 gates · 41 ms p95 routing",
            "23,893-role empirical pipeline",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "Most applied AI projects die between a flashy RAG notebook and reliable "
                    "production usage because nobody measures retrieval recall, verifies citations, "
                    "or caps token spend. I build grounded RAG and data pipelines where every "
                    "claim is span-verified and every release passes deterministic eval gates."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "In vericite-rag, I built a hybrid lexical-plus-dense retrieval engine "
                    "achieving Recall@5 of 0.9722 and MRR of 1.0000, paired with a strict "
                    "claim-to-source verifier that deterministically abstains and escalates to a "
                    "human reviewer when evidence is missing. In ai-platform-mesh, I wrapped "
                    "production workflows in 24/24 pre-release gates, 41 ms p95 routing, and hard "
                    "HTTP 429 budget caps. Across my market intelligence repos, I also built "
                    "reproducible SQLite and JSON/CSV pipelines spanning 23,893 live postings."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To be clear: these metrics are verified on curated local and CI corpora "
                    "rather than proprietary customer production traffic. What they prove is that "
                    "I ship measurable, auditable applied AI—not prompt wrappers that silently "
                    "hallucinate."
                ),
            },
        ],
        "boundary": (
            "Verified on curated local/CI corpora and deterministic regression suites, "
            "not proprietary customer production traffic."
        ),
        "qa": [
            {
                "q": "When a RAG system returns a wrong answer, how do you tell if retrieval or generation failed?",
                "a": (
                    "Decompose evaluation into retrieval metrics (Recall@k, MRR) and generation "
                    "grounding (claim-to-source span verification). If the gold passage is missing "
                    "from top-k, fix chunking or hybrid retrieval; if it is present, tighten the "
                    "verifier and abstention threshold."
                ),
                "receipt": "vericite-rag separates Recall@5 (0.9722) and MRR (1.0000) from span-level citation checks.",
                "caveat": "Real enterprise PDFs often require table/OCR parsing fixes before retrieval tuning helps.",
            },
            {
                "q": "How do you keep applied AI token costs predictable as usage grows?",
                "a": (
                    "Enforce hard per-tenant budget limits at the gateway (HTTP 429) and route "
                    "routine extraction or classification tasks to smaller models while reserving "
                    "frontier models for complex synthesis."
                ),
                "receipt": "ai-platform-mesh enforces hard HTTP 429 spend caps and 41 ms p95 routing in CI.",
                "caveat": "Routing policies require ongoing quality evals so cheaper tiers do not silently degrade accuracy.",
            },
            {
                "q": "What makes your data pipelines trustworthy for executive reporting?",
                "a": (
                    "Deterministic schemas, SHA-256 verification receipts, and explicit separation "
                    "between full-JD verified metrics and metadata-only records—never interpolating "
                    "missing salary or coverage numbers."
                ),
                "receipt": "23,893-posting empirical census with SHA-256 receipts and explicit JD/salary denominators.",
                "caveat": "Public ATS feeds reflect listed roles at crawl time and do not capture private internal transfers.",
            },
        ],
    },
    {
        "id": "JF04",
        "group": "technical",
        "title": "Agents & Autonomous Coding",
        "subtitle": "Agentic Systems & Harness Engineer | Tool-Use Control Planes, Guardrails & Regression Gates",
        "lead_repos": ["ai-platform-mesh", "trustplane-firewall"],
        "secondary_repos": ["vericite-rag"],
        "receipt_strip": [
            "24/24 agent control-plane gates",
            "41 ms p95 · hard HTTP 429 caps",
            "41/42 injection probes blocked",
            "SHA-256 Proof Receipts",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "Autonomous agents fail in production for one reason: teams focus on the "
                    "prompt loop and neglect the harness. Without spend caps, tool-permission "
                    "boundaries, and regression gates, a single retry loop or prompt injection "
                    "can burn budgets or corrupt state. I engineer deterministic agent harnesses."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "In ai-platform-mesh, I built a multi-tenant agent control plane enforcing "
                    "24 out of 24 pre-release regression gates, 41 ms p95 routing latency, hard "
                    "HTTP 429 spend caps, three-role human sign-off, and downloadable SHA-256 "
                    "Proof Receipts for every run. In trustplane-firewall, I added runtime "
                    "prompt-injection and signed tool-permission gating blocking 41 out of 42 "
                    "adversarial probes across 64 passing tests—while explicitly logging its 1 "
                    "known bypass."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To be clear on scope: these receipts verify deterministic control-plane "
                    "routing, spend stops, and guardrail tests in CI rather than commercial SaaS "
                    "ARR. They prove I build the exact harness discipline—sandboxing, budgets, "
                    "and auditability—that makes autonomous agents safe to deploy."
                ),
            },
        ],
        "boundary": (
            "Verifies deterministic control-plane routing, spend caps, and guardrail tests in CI "
            "rather than commercial multi-tenant SaaS ARR."
        ),
        "qa": [
            {
                "q": "How do you stop an autonomous coding or tool-use agent from entering an infinite retry loop?",
                "a": (
                    "Enforce hard step ceilings, wall-clock timeouts, and synchronous HTTP 429 "
                    "budget caps at the control plane—not inside the LLM prompt—so the runtime "
                    "terminates cleanly and emits a receipt when limits are hit."
                ),
                "receipt": "ai-platform-mesh hard HTTP 429 spend caps and 24/24 pre-release control-plane gates.",
                "caveat": "Step limits must be tuned per workflow so complex legitimate refactors are not cut off prematurely.",
            },
            {
                "q": "How do you secure MCP tool calls when an agent reads untrusted external repositories or emails?",
                "a": (
                    "Separate read-only context from state-mutating tools via signed least-privilege "
                    "permission tokens, screen inputs through trustplane-firewall, and require "
                    "human sign-off before irreversible write or external-send actions."
                ),
                "receipt": "trustplane-firewall signed tool-permission checks and 41/42 injection blocks (64/64 tests).",
                "caveat": "Prompt-injection screening reduces risk but never replaces OS/container sandboxing for code execution.",
            },
            {
                "q": "How do you regression-test non-deterministic agent trajectories in CI?",
                "a": (
                    "Test the harness invariants deterministically—schema contracts, budget cutoffs, "
                    "tool-permission blocks, and policy rollbacks—and run pinned-seed or rubric "
                    "eval suites for multi-step task completion."
                ),
                "receipt": "24/24 deterministic pre-release gates in ai-platform-mesh + SHA-256 Proof Receipts.",
                "caveat": "Live upstream model version drifts still require periodic scheduled eval runs beyond PR CI.",
            },
        ],
    },
    {
        "id": "JF05",
        "group": "technical",
        "title": "Inference, Serving & AI Platform",
        "subtitle": "AI Platform & Inference Systems Engineer | Roofline Sizing, Tail Latency & Multi-Tenant FinOps",
        "lead_repos": ["ai-platform-mesh", "inferlens-bench"],
        "secondary_repos": ["triton-kernel-lab"],
        "receipt_strip": [
            "41 ms p95 · HTTP 429 spend caps",
            "Prefill/decode roofline planner",
            "KV-cache & failover economics",
            "33.0x FlashAttention HBM cut",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "Running LLMs at scale is a coupled latency, memory, and unit-economics "
                    "problem. Teams overspend when they ignore KV-cache pressure and suffer "
                    "outages when they skip circuit breakers and per-tenant quotas. I build "
                    "AI platform and inference tooling that connects hardware rooflines directly "
                    "to serving SLAs."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "In ai-platform-mesh, I built a multi-tenant control plane holding 41 ms p95 "
                    "routing latency, enforcing hard HTTP 429 spend caps, and passing 24/24 "
                    "pre-release gates. In inferlens-bench, I engineered a deterministic serving "
                    "roofline and KV-cache memory planner alongside an async SSE TTFT/ITL "
                    "profiler, circuit-breaker routing, and multi-region failover cost modeling "
                    "per million tokens. In triton-kernel-lab, I backed those serving assumptions "
                    "with H100/B200 roofline analysis and 33.0x FlashAttention HBM reduction."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To be exact on scope: these measure local control-plane latency and "
                    "analytical serving models rather than live multi-cluster GPU production "
                    "traffic. They demonstrate end-to-end platform rigor—from KV-cache sizing "
                    "and failover math to hard tenant FinOps controls."
                ),
            },
        ],
        "boundary": (
            "Measures local control-plane latency and analytical serving/roofline models "
            "rather than live multi-cluster production GPU traffic."
        ),
        "qa": [
            {
                "q": "When p99 time-to-first-token spikes under load, what are the top three causes you check?",
                "a": (
                    "First, prefill queueing caused by long prompts blocking decode batches; "
                    "second, KV-cache eviction and recomputation under high concurrency; third, "
                    "upstream endpoint degradation without circuit-breaker failover."
                ),
                "receipt": "inferlens-bench async SSE TTFT/ITL profiler, KV-cache sizing, and circuit-breaker router.",
                "caveat": "Production clusters also experience network saturation, PCIe/NVLink contention, and autoscaler cold-start lag.",
            },
            {
                "q": "How do you prevent one noisy enterprise tenant from starving shared GPU capacity?",
                "a": (
                    "Combine per-tenant rate and token-budget caps (hard HTTP 429) at the control "
                    "plane with priority-tiered queues and isolated capacity pools for Tier-1 SLAs."
                ),
                "receipt": "ai-platform-mesh per-tenant HTTP 429 caps and 41 ms p95 routing verified in CI.",
                "caveat": "Distributed multi-region quota enforcement requires low-latency shared state or local lease allocation.",
            },
            {
                "q": "How do you decide between upgrading GPUs vs optimizing serving configuration?",
                "a": (
                    "Plot the workload on the prefill/decode roofline first. If decode is HBM "
                    "bandwidth bound, FP8 KV-cache quantization, prefix caching, or higher-bandwidth "
                    "HBM3e GPUs move the needle far more than adding peak FLOPs."
                ),
                "receipt": "inferlens-bench roofline + triton-kernel-lab H100/B200 ridge analysis.",
                "caveat": "Analytical rooflines guide hypotheses; final cluster sizing must be validated with real burst replay.",
            },
        ],
    },
    {
        "id": "JF06",
        "group": "technical",
        "title": "GPU Kernels, Compilers & Training Infra",
        "subtitle": "GPU Kernel & AI Compiler Engineer | Triton Fusion, Tiled FlashAttention & HBM Roofline Modeling",
        "lead_repos": ["triton-kernel-lab", "inferlens-bench"],
        "secondary_repos": ["silicon-roofline-rtl"],
        "receipt_strip": [
            "Fused RMSNorm: 2.5x HBM cut",
            "FlashAttention: 33.0x HBM cut",
            "H100 (295.2) / B200 (281.2) ridge",
            "4x4 INT8 systolic verifier",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "At frontier model scale, every unnecessary HBM round-trip translates directly "
                    "into idle tensor cores and wasted cluster capex. I work at the intersection "
                    "of GPU kernel fusion, SRAM tiling, and hardware roofline modeling so memory "
                    "movement stops being the hidden tax."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "In triton-kernel-lab, I implemented a @triton.jit fused RMSNorm cutting HBM "
                    "traffic 2.5x and an SRAM-tiled online-softmax FlashAttention achieving a "
                    "33.0x HBM reduction with max_abs_err below 1e-12 across both causal and "
                    "non-causal masks. I paired those with H100 SXM5 (295.2 FLOPs/Byte ridge) and "
                    "B200 SXM (281.2 FLOPs/Byte ridge) analytical rooflines. To verify hardware "
                    "co-design downwards, silicon-roofline-rtl implements a bit-exact 4x4 INT8 "
                    "systolic array confirming the 100x HBM-vs-MAC energy ratio."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To be exact: CPU CI proves numerical equivalence and analytical roofline "
                    "bounds, while live Nsight Compute warp occupancy requires physical H100/B200 "
                    "hardware. What I bring is clean kernel architecture, rigorous numerical "
                    "testing, and deep memory-hierarchy intuition."
                ),
            },
        ],
        "boundary": (
            "CPU CI verifies bit/numerical equivalence and analytical roofline models; live "
            "Nsight Compute warp occupancy requires physical NVIDIA H100/B200 GPUs."
        ),
        "qa": [
            {
                "q": "When does kernel fusion stop helping and actually hurt GPU performance?",
                "a": (
                    "When fusing too many ops inflates per-thread register usage or shared-memory "
                    "footprint enough to collapse SM occupancy or cause register spills to local "
                    "memory. Fusion only wins while working sets stay comfortably inside SRAM "
                    "and register budgets."
                ),
                "receipt": "triton-kernel-lab fused RMSNorm (2.5x HBM) and SRAM-tiled FlashAttention (33.0x HBM).",
                "caveat": "Exact register-spill thresholds depend on the compiler backend (PTX/SASS) and SM generation.",
            },
            {
                "q": "Why does the B200 SXM have a slightly lower ridge point (281.2) than H100 SXM5 (295.2)?",
                "a": (
                    "Because HBM3e bandwidth scaled slightly faster than dense FP16/BF16 tensor "
                    "FLOPs between those specs, lowering the arithmetic intensity needed to reach "
                    "compute saturation—which directly helps memory-bound decode and attention."
                ),
                "receipt": "H100 SXM5 (295.2 FLOPs/Byte) and B200 SXM (281.2 FLOPs/Byte) roofline models in triton-kernel-lab.",
                "caveat": "FP4/FP8 sparse modes shift effective ridge points upward significantly on Blackwell.",
            },
            {
                "q": "How do you debug a subtle numerical mismatch between a tiled Triton kernel and PyTorch?",
                "a": (
                    "Isolate with deterministic FP64/FP32 inputs on minimal tile sizes, verify "
                    "mask boundary conditions and online-softmax rescaling factors step by step, "
                    "and assert max_abs_err against a pure reference before testing BF16."
                ),
                "receipt": "max_abs_err < 1e-12 verified for both causal and non-causal FlashAttention in CI.",
                "caveat": "Hardware tensor-core accumulation order in BF16/FP8 still requires tolerance-based verification.",
            },
        ],
    },
    {
        "id": "JF07",
        "group": "technical",
        "title": "AI Hardware & Custom Silicon",
        "subtitle": "AI Hardware & Accelerator Architecture Engineer | SystemVerilog Systolic Arrays & Energy-Per-Op Modeling",
        "lead_repos": ["silicon-roofline-rtl", "triton-kernel-lab"],
        "secondary_repos": ["inferlens-bench"],
        "receipt_strip": [
            "mac_pe.sv & systolic_4x4.sv",
            "0 bit mismatches (-128..127)",
            "7nm 11.9x WS energy savings",
            "H100/B200 co-design roofline",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "AI accelerator architecture is fundamentally an energy-per-bit-moved problem. "
                    "At 7nm, off-chip DRAM access costs roughly 100x more energy than an INT8 "
                    "MAC. I bridge software rooflines and synthesizable RTL so accelerator "
                    "dataflows match real LLM memory hierarchies."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "In silicon-roofline-rtl, I authored a synthesizable SystemVerilog INT8 "
                    "weight-stationary MAC processing element (mac_pe.sv) and 4x4 systolic array "
                    "(systolic_4x4.sv), validated by a cycle-accurate Python wave-front verifier "
                    "with 0 bit mismatches across signed -128 to 127 edge cases. Its 7nm-class "
                    "energy model proves 11.9x energy savings from weight-stationary SRAM reuse "
                    "over naive DRAM fetch. Upstairs, triton-kernel-lab and inferlens-bench tie "
                    "those hardware bounds back to H100/B200 kernels and KV-cache sizing."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "I keep engineering boundaries clear: this verifies RTL functional wave-fronts "
                    "and analytical 7nm energy balance, not foundry PDK synthesis, STA timing "
                    "closure, or tape-out silicon. It shows I can co-design across both RTL "
                    "dataflows and ML software stacks."
                ),
            },
        ],
        "boundary": (
            "Verifies RTL functional wave-front behavior and analytical 7nm energy balance, "
            "not foundry PDK synthesis, place-and-route STA closure, or tape-out silicon."
        ),
        "qa": [
            {
                "q": "Where does a 4x4 systolic array bottleneck when you scale it up to a 128x128 accelerator?",
                "a": (
                    "SRAM banking bandwidth at the array edges, activation skew-buffer area, and "
                    "under-utilization on skinny matrix shapes (like small-batch decode) where "
                    "most PEs sit idle unless you support sub-array partitioning."
                ),
                "receipt": "Cycle-accurate 4x4 INT8 systolic wave-front RTL and verifier (0 bit mismatches).",
                "caveat": "Large arrays also face physical routing congestion and clock-skew challenges not modeled in a 4x4 functional RTL block.",
            },
            {
                "q": "How do you trade off on-chip SRAM capacity against HBM bandwidth in an inference ASIC?",
                "a": (
                    "Use the roofline and energy-per-op model together: size on-chip SRAM to hold "
                    "active tiles and KV-cache working sets so weights stay stationary, while "
                    "provisioning enough HBM bandwidth to keep decode from stalling during "
                    "low-batch token generation."
                ),
                "receipt": "7nm 11.9x weight-stationary SRAM energy savings model + inferlens-bench KV-cache sizing.",
                "caveat": "Real area/PPA budgets require foundry SRAM compiler macros to price die area and leakage power.",
            },
            {
                "q": "How do you verify RTL changes rapidly alongside ML compiler teams?",
                "a": (
                    "Maintain a bit-exact cycle-accurate Python golden model in CI so architectural "
                    "and compiler changes run fast regression checks before expensive RTL "
                    "simulation or synthesis runs."
                ),
                "receipt": "Bit-exact Python wave-front verifier confirming 0 bit mismatches across signed -128..127 edge cases.",
                "caveat": "Golden Python models verify functional bit-exactness, not physical timing, reset-domain crossings, or power gating.",
            },
        ],
    },
    {
        "id": "JF08",
        "group": "technical",
        "title": "Robotics & Physical AI",
        "subtitle": "Robotics & Physical AI Safety Engineer | Control Barrier Functions, Kinematics & Sim-to-Real Verification",
        "lead_repos": ["physai-safety-sim", "inferlens-bench"],
        "secondary_repos": ["ai-platform-mesh"],
        "receipt_strip": [
            "100.0% (200/200) CBF safety",
            "vs 0.95^20 = 35.85% failure law",
            "ROS2 JSONL telemetry stream",
            "Edge inference latency sizing",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "In physical AI, a 95% reliable learned policy fails almost two-thirds of the "
                    "time over a 20-step horizon because errors compound: 0.95 to the 20th is just "
                    "35.85%. I focus on wrapping learned policies in deterministic safety "
                    "envelopes and low-latency edge inference budgets."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "In physai-safety-sim, I engineered a deterministic stopping-distance Control "
                    "Barrier Function safety shield that overrides unsafe policy spikes under "
                    "bounded actuator noise. Across 200 simulated episodes with 5% per-step policy "
                    "errors, the shielded controller hits 100.0% (200/200) constraint satisfaction "
                    "versus the 35.85% unshielded compounding failure law, while exporting "
                    "ROS2-compatible JSONL telemetry for deterministic replay. In inferlens-bench, "
                    "I pair that with edge inference latency and KV-cache sizing for closed-loop "
                    "control budgets."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To be explicit: this runs deterministic 2D planar kinematics with bounded "
                    "disturbance noise, not 6-DOF rigid-body contact simulation or ISO 10218 "
                    "hardware certification. It proves I pair modern AI policies with formal "
                    "control-theoretic safety and auditable ROS2 telemetry."
                ),
            },
        ],
        "boundary": (
            "Runs deterministic 2D planar kinematics with bounded disturbance noise; not 6-DOF "
            "rigid-body contact simulation or ISO 10218 physical hardware certification."
        ),
        "qa": [
            {
                "q": "How do you bridge the gap between a 2D kinematic CBF shield and a real 6-DOF manipulator or mobile robot?",
                "a": (
                    "Keep the same forward-invariance architecture, but replace the 2D braking "
                    "model with conservative dynamics bounds, actuator-delay compensation, and "
                    "perception-uncertainty inflation—validated progressively in 6-DOF physics "
                    "simulators before hardware-in-the-loop trials."
                ),
                "receipt": "Deterministic stopping-distance CBF achieving 200/200 (100.0%) episode safety under bounded noise.",
                "caveat": "Real-world friction drops, unmodeled contact forces, and sensor dropouts require hardware-level E-stops beneath any software shield.",
            },
            {
                "q": "How do you budget VLM or VLA inference latency inside a real-time control loop?",
                "a": (
                    "Decouple slow high-level semantic planning (5-10 Hz) from a fast low-level "
                    "tracking and CBF safety loop (100+ Hz), using roofline and KV-cache sizing "
                    "so worst-case tail latency never starves the safety controller."
                ),
                "receipt": "physai-safety-sim deterministic shield + inferlens-bench edge latency sizing.",
                "caveat": "On-robot thermal throttling can shift edge GPU latency unless profiled under sustained load.",
            },
            {
                "q": "What telemetry do you require to debug a near-miss in field robotics?",
                "a": (
                    "Synchronized state estimates, nominal policy command, CBF-projected safe "
                    "command, and signed barrier margin per tick—which is exactly what "
                    "physai-safety-sim writes to its ROS2 JSONL stream."
                ),
                "receipt": "ROS2-compatible JSONL telemetry (reports/sample_trajectory.jsonl) verified in CI.",
                "caveat": "High-rate vision/LiDAR sensor streams require binary rosbag/MCAP storage alongside JSONL decision logs.",
            },
        ],
    },
    {
        "id": "JF09",
        "group": "technical",
        "title": "Security, Safety & Model Risk",
        "subtitle": "AI Security & Model Risk Engineer | Runtime Prompt-Injection Firewalls, Red-Teaming & Audit Trails",
        "lead_repos": ["trustplane-firewall", "clinical-audit-workbench"],
        "secondary_repos": ["ai-platform-mesh", "vericite-rag"],
        "receipt_strip": [
            "41/42 adversarial probes blocked",
            "1 explicit logged bypass (64/64 tests)",
            "HIPAA + 21 CFR Part 11 vault",
            "Zero-leak BYOK + SHA-256 Receipts",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "AI security and model-risk teams have to protect production systems without "
                    "selling fantasy 100% guarantees. I build layered runtime defenses—prompt "
                    "firewalls, signed tool permissions, PII redaction, and cryptographic audit "
                    "trails—that satisfy OWASP LLM, NIST AI RMF, and SR 11-7 scrutiny."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "In trustplane-firewall, I built an inline runtime shield blocking 41 out of "
                    "42 adversarial prompt-injection probes with 0.00% false-positive rate across "
                    "64 passing tests—while explicitly logging its 1 known bypass case to prove "
                    "layered defense. In clinical-audit-workbench, I implemented deterministic "
                    "HIPAA Safe Harbor redaction and hash-chained 21 CFR Part 11 audit exports. "
                    "In ai-platform-mesh, I enforced memory-only zero-leak BYOK routing and "
                    "SHA-256 Proof Receipts."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To state the boundary clearly: these repos verify deterministic red-team "
                    "suites and tamper-evident audit exports in CI, not formal SOC 2 Type II or "
                    "third-party pentest certification. They show I engineer realistic, auditable "
                    "defense-in-depth for enterprise AI."
                ),
            },
        ],
        "boundary": (
            "Verifies deterministic adversarial probe suites and tamper-evident audit exports "
            "in CI, not formal SOC 2 Type II or third-party penetration-test certification."
        ),
        "qa": [
            {
                "q": "How do you explain residual AI security risk to a CISO or Model Risk Committee?",
                "a": (
                    "Show measured block rates alongside known bypasses, then show the compensating "
                    "controls—least-privilege tool scopes, hard budget caps, and tamper-evident "
                    "logs—that bound blast radius when a novel injection slips through."
                ),
                "receipt": "trustplane-firewall logs 41/42 blocks + 1 explicit bypass; ai-platform-mesh enforces HTTP 429 and SHA-256 receipts.",
                "caveat": "Model risk committees also require periodic third-party red-teaming on live production endpoints.",
            },
            {
                "q": "How do you prevent secrets or customer PII from leaking into third-party model providers?",
                "a": (
                    "Run deterministic redaction (like Safe Harbor / secret scanners) on the "
                    "egress proxy before prompts leave the trust boundary, and keep tenant API "
                    "keys memory-only via BYOK isolation."
                ),
                "receipt": "trustplane-firewall secret/PII redaction + clinical-audit-workbench Safe Harbor + zero-leak BYOK.",
                "caveat": "Free-text secrets with custom formats require organization-specific entropy and pattern tuning.",
            },
            {
                "q": "What makes an AI audit trail hold up under SR 11-7 or EU AI Act review?",
                "a": (
                    "Immutability and lineage: hash-chained records capturing prompt/policy "
                    "version, retrieved citation spans, guardrail verdict, and human sign-off "
                    "identity."
                ),
                "receipt": "21 CFR Part 11 hash-chained exports in clinical-audit-workbench + SHA-256 Proof Receipts in ai-platform-mesh.",
                "caveat": "Organizational governance also requires formal policy ownership, retention schedules, and WORM storage.",
            },
        ],
    },
    {
        "id": "JF10",
        "group": "technical",
        "title": "Clinical, Bio & Regulated AI",
        "subtitle": "Clinical & Regulated AI Systems Engineer | HIPAA Safe Harbor, 21 CFR Part 11 & Grounded Clinical RAG",
        "lead_repos": ["clinical-audit-workbench", "vericite-rag"],
        "secondary_repos": ["trustplane-firewall", "dataforge-align"],
        "receipt_strip": [
            "HIPAA Safe Harbor redaction",
            "21 CFR Part 11 Merkle exports",
            "Span-verified clinical RAG",
            "Clinician abstention + escalation",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "In healthcare and biopharma, an AI system that cannot prove PHI protection, "
                    "citation provenance, and clinician oversight never leaves the sandbox. I "
                    "build regulated AI pipelines designed from day one around HIPAA Safe Harbor, "
                    "21 CFR Part 11 traceability, and mandatory abstention."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "In clinical-audit-workbench, I built automated HIPAA Safe Harbor identifier "
                    "redaction paired with risk-stratified clinician sign-off queues and "
                    "hash-chained 21 CFR Part 11 tamper-evident audit exports. In vericite-rag, "
                    "I engineered hybrid retrieval (Recall@5 0.9722, MRR 1.0000) with strict "
                    "claim-to-source span verification that deterministically abstains and "
                    "escalates to a human reviewer whenever evidence is incomplete or conflicting."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "I state regulatory boundaries explicitly: all test fixtures are synthetic, "
                    "and these repos demonstrate compliance-ready software patterns—not FDA "
                    "510(k)/De Novo clearance or live hospital EHR deployment. They prove I speak "
                    "both ML systems and regulated quality assurance."
                ),
            },
        ],
        "boundary": (
            "Demonstrates deterministic compliance-ready software patterns and audit exports, "
            "not FDA 510(k)/De Novo clearance or live hospital EHR deployment."
        ),
        "qa": [
            {
                "q": "Why is deterministic abstention mandatory in clinical RAG compared to consumer search?",
                "a": (
                    "In clinical decision support, a fluent unsupported claim creates direct "
                    "patient-safety and malpractice risk. Abstaining and routing to a clinician "
                    "with the exact retrieved evidence gap is the only safe default."
                ),
                "receipt": "vericite-rag strict span verification + deterministic abstention + human escalation queue.",
                "caveat": "Escalation volume must be monitored to prevent clinician alert fatigue.",
            },
            {
                "q": "How do your audit exports support 21 CFR Part 11 electronic record integrity?",
                "a": (
                    "Every redaction, model output, and human sign-off is timestamped, attributed, "
                    "and hash-chained so any post-hoc tampering invalidates the export bundle."
                ),
                "receipt": "clinical-audit-workbench hash-chained 21 CFR Part 11 audit exports verified on synthetic fixtures.",
                "caveat": "Full Part 11 compliance in production also requires validated identity management, SOPs, and IQ/OQ/PQ validation.",
            },
            {
                "q": "How would you integrate this workbench with hospital HL7/FHIR EHR systems?",
                "a": (
                    "Place a dedicated FHIR ingress adapter ahead of the Safe Harbor redaction "
                    "stage, run inference on de-identified payloads, and write clinician-approved "
                    "summaries back via audited FHIR DocumentReference endpoints."
                ),
                "receipt": "Modular redaction, HITL sign-off, and audit vault stages in clinical-audit-workbench.",
                "caveat": "Live EHR integration requires hospital BAA, IRB/Privacy Officer review, and Epic/Cerner sandbox testing.",
            },
        ],
    },
    {
        "id": "JF11",
        "group": "technical",
        "title": "Forward-Deployed & AI Solutions/GTM",
        "subtitle": "Forward-Deployed AI Architect | 30-Day Enterprise Pilot Delivery, BYOK Security & Executive Proof",
        "lead_repos": ["ai-platform-mesh", "vericite-rag"],
        "secondary_repos": ["trustplane-firewall", "clinical-audit-workbench"],
        "receipt_strip": [
            "Single-container BYOK pilot studio",
            "3-role sign-off + SHA-256 Receipts",
            "1,000/1,000 F1000 audited",
            "16-slide exec keynote (HTML/PDF)",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "Forward-deployed AI deals stall when engineering shows a generic demo while "
                    "InfoSec, Legal, and Finance each hold a veto. I specialize in compressing "
                    "enterprise pilots into 30 days by shipping single-container BYOK proof "
                    "systems with built-in governance and executive-ready receipts."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "In ai-platform-mesh, I built Embedded Mode: a single-container pilot studio "
                    "supporting live customer-document ingest, memory-only BYOK routing, hard "
                    "HTTP 429 budget caps, three-role human sign-off, and downloadable SHA-256 "
                    "Proof Receipts across 24/24 CI gates. Paired with vericite-rag for "
                    "citation-verified answers and my Fortune 1000 census auditing 1,000 out of "
                    "1,000 enterprises with 12 custom target briefs and a 16-slide executive "
                    "keynote, I connect technical delivery directly to C-suite sign-off."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To be direct: this demonstrates single-container pilot architecture and "
                    "empirical enterprise market intelligence rather than closed commercial SaaS "
                    "ARR. It proves I can walk into a Fortune 1000 account, unblock InfoSec on "
                    "day one, and deliver a verifiable pilot."
                ),
            },
        ],
        "boundary": (
            "Demonstrates single-container pilot architecture and empirical enterprise hiring "
            "intelligence rather than closed commercial enterprise ARR."
        ),
        "qa": [
            {
                "q": "A Fortune 500 CISO refuses to send proprietary documents to your SaaS cloud. How do you save the 30-day pilot?",
                "a": (
                    "Deploy Embedded Mode inside their VPC as a single zero-CDN container with "
                    "memory-only BYOK routing so credentials and documents never leave their "
                    "network, while emitting SHA-256 Proof Receipts for their audit team."
                ),
                "receipt": "ai-platform-mesh single-container Embedded Mode + zero-leak BYOK + SHA-256 Proof Receipts.",
                "caveat": "Enterprise VPC deployment still requires customer container registry scanning and firewall egress approval.",
            },
            {
                "q": "How do you prevent a pilot from getting stuck in endless 'proof-of-concept purgatory'?",
                "a": (
                    "Define exit criteria before day one: retrieval accuracy (like VeriCite span "
                    "grounding), latency/spend ceilings (HTTP 429), and a three-role sign-off "
                    "from Engineering, InfoSec, and Finance."
                ),
                "receipt": "ai-platform-mesh 3-role human sign-off workflow + 24/24 pre-release gates.",
                "caveat": "Commercial conversion also depends on executive sponsor budget ownership beyond technical sign-off.",
            },
            {
                "q": "How do you tailor technical discovery for a specific Fortune 1000 enterprise?",
                "a": (
                    "Audit their public ATS stack signals, regulatory exposure, and open AI roles "
                    "ahead of the call—as I did across all 1,000 Fortune 1000 companies and 12 "
                    "flagship target briefs—so the first architecture review hits their real pain."
                ),
                "receipt": "1,000/1,000 Fortune 1000 audited enterprises, 0 opaque sectors, 12 custom target briefs.",
                "caveat": "Public ATS postings reveal hiring priorities, not internal legacy ERP/mainframe integration quirks.",
            },
        ],
    },
    {
        "id": "JF12",
        "group": "technical",
        "title": "AI Product, Design & Governance Ops",
        "subtitle": "AI Product & Governance Lead | Empirical Market Intelligence, Eval Gates & P&L-Backed Roadmaps",
        "lead_repos": ["ai-platform-mesh", "vericite-rag"],
        "secondary_repos": ["trustplane-firewall"],
        "receipt_strip": [
            "23,893-posting market census",
            "136-slide keynote + 90-topic map",
            "24/24 quality/cost/safety gates",
            "21-sector F1000 scorecard (0 opaque)",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "AI product management is no longer just writing PRDs; it is designing eval "
                    "gates, abstention UX, and governance workflows that survive Finance and "
                    "Legal review. I combine empirical market intelligence with hands-on "
                    "eval-driven engineering."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "On the market side, I built an empirical census across 23,893 live AI "
                    "postings, a 21-sector Fortune 1000 opportunity scorecard with 0 opaque "
                    "sectors, a 90-topic interactive taxonomy, and a 136-slide zero-CDN executive "
                    "keynote library. On the product-systems side, ai-platform-mesh enforces "
                    "24/24 quality, cost, and safety gates with three-role human sign-off, while "
                    "vericite-rag designs abstention and human escalation directly into the user "
                    "experience."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To be transparent: this portfolio reflects public job-market telemetry and "
                    "reference governance workflows rather than proprietary product P&L metrics. "
                    "It proves I can own an AI roadmap from empirical market discovery all the "
                    "way to measurable launch gates."
                ),
            },
        ],
        "boundary": (
            "Presents empirical job-market telemetry and reference governance workflows rather "
            "than proprietary enterprise product revenue metrics."
        ),
        "qa": [
            {
                "q": "How do you decide when an AI feature is actually ready to ship to customers?",
                "a": (
                    "Replace subjective 'vibe checks' with explicit launch gates: retrieval/eval "
                    "accuracy thresholds, abstention behavior on missing evidence, hard per-tenant "
                    "spend caps, and red-team regression passes."
                ),
                "receipt": "ai-platform-mesh 24/24 pre-release gates + vericite-rag abstention + trustplane-firewall red-team suite.",
                "caveat": "Launch thresholds must still be calibrated against customer tolerance for latency and refusal rates.",
            },
            {
                "q": "How should UX handle AI uncertainty without eroding user trust?",
                "a": (
                    "Show exact inline source spans when grounded, abstain transparently when "
                    "evidence is incomplete, and give users a one-click escalation path to a "
                    "human reviewer instead of hiding low confidence behind fluent prose."
                ),
                "receipt": "vericite-rag claim-to-source span citations and structured human escalation queue.",
                "caveat": "Requires user research in each domain to calibrate how much citation detail helps versus clutters the screen.",
            },
            {
                "q": "How do you prioritize an enterprise AI roadmap when every department wants a copilot?",
                "a": (
                    "Rank opportunities by empirical demand, unit-economics viability (cost per "
                    "1M tokens vs value), and governance readiness—just like the 21-sector "
                    "Fortune 1000 opportunity scorecard."
                ),
                "receipt": "21-sector Fortune 1000 scorecard (17 High Signal, 4 Emerging, 0 Opaque) across 23,893 postings.",
                "caveat": "Internal enterprise prioritization also requires proprietary unit-cost and adoption telemetry.",
            },
        ],
    },
    {
        "id": "NE01",
        "group": "executive",
        "title": "Chief AI Officer & Executive Strategy",
        "subtitle": "AI Strategy & Transformation Executive | Consolidating Pilot Sprawl into P&L-Backed Systems",
        "lead_repos": ["ai-platform-mesh", "inferlens-bench"],
        "secondary_repos": ["trustplane-firewall"],
        "receipt_strip": [
            "1,000/1,000 F1000 audited",
            "23,893-posting empirical census",
            "16-slide C-suite keynote (PDF)",
            "9 standalone CI-verified proofs",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "Most enterprises do not have an AI innovation shortage—they have a pilot "
                    "sprawl and governance crisis. Boards are asking why AI spend is rising while "
                    "P&L impact stays flat. I help leadership consolidate fragmented pilots into "
                    "governed, unit-economics-backed production platforms."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "I backed this operating model with hard evidence: an audit of 100% of the "
                    "Fortune 1000 (1,203 live AI roles across 264 hiring enterprises, 0 opaque "
                    "sectors) inside a 23,893-posting empirical census, synthesized into a "
                    "16-slide executive keynote covering the 20/80 Iceberg Rule, payroll "
                    "hierarchy, FinOps caps, and 4-stakeholder kill switches. Rather than stopping "
                    "at strategy decks, I built 9 standalone public proof repos—including "
                    "ai-platform-mesh, inferlens-bench, and trustplane-firewall—separating "
                    "verified CI receipts from vendor hype."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To be clear: these artifacts reflect public market intelligence and "
                    "open-source reference architectures, not confidential corporate P&L "
                    "statements. They show I can lead both the boardroom capital-allocation "
                    "conversation and the technical architecture review."
                ),
            },
        ],
        "boundary": (
            "Reflects public market intelligence and open-source architectural blueprints, "
            "not confidential corporate P&L statements."
        ),
        "qa": [
            {
                "q": "How do you kill 70% of internal AI pilots in 90 days without causing a political revolt?",
                "a": (
                    "Apply uniform, objective graduation gates across every business unit: a "
                    "named P&L owner, hard FinOps spend cap, grounded eval threshold, and "
                    "InfoSec/Legal sign-off. Pilots that cannot clear the gate consolidate onto "
                    "the shared platform instead of dying by executive whim."
                ),
                "receipt": "ai-platform-mesh 24/24 gates, 3-role sign-off, and 16-slide keynote 4-stakeholder governance model.",
                "caveat": "Real organizational change still requires CEO/CFO backing and clear budget reallocation incentives.",
            },
            {
                "q": "How do you frame Build vs. Buy for a CFO skeptical of custom AI engineering?",
                "a": (
                    "Buy commodity foundation models and standard SaaS where differentiation is "
                    "low; build the thin control plane, eval harness, and proprietary data "
                    "grounding layer so you keep vendor portability and hard cost caps."
                ),
                "receipt": "inferlens-bench unit-economics modeling + ai-platform-mesh vendor-agnostic routing & HTTP 429 caps.",
                "caveat": "Exact build-vs-buy breakeven depends on internal engineering headcount costs and negotiated vendor volume.",
            },
            {
                "q": "What separates your executive strategy from a typical management consulting deck?",
                "a": (
                    "Every strategic claim is anchored in public empirical data (23,893 postings, "
                    "1,000/1,000 Fortune 1000 companies) and working, CI-verified code with "
                    "explicit 'What This Does Not Show' boundaries."
                ),
                "receipt": "9 standalone CI-verified proof repos + 23,893-posting census + deterministic SHA-256 verification ledger.",
                "caveat": "Enterprise execution requires adapting these reference patterns to existing legacy IT and procurement cycles.",
            },
        ],
    },
    {
        "id": "NE02",
        "group": "executive",
        "title": "AI Legal, IP & Privacy Governance (Technical Track)",
        "subtitle": "AI Privacy, Provenance & Compliance Systems Engineer | Technical Counterpart to Legal & IP Counsel",
        "lead_repos": ["clinical-audit-workbench", "trustplane-firewall"],
        "secondary_repos": ["vericite-rag", "ai-platform-mesh"],
        "receipt_strip": [
            "HIPAA Safe Harbor redaction",
            "21 CFR Part 11 hash-chained logs",
            "Citation provenance + abstention",
            "Zero-leak BYOK + SHA-256 Receipts",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "Legal, privacy, and IP teams cannot govern AI systems through policy memos "
                    "alone—they need a technical counterpart who translates HIPAA, GDPR, EU AI "
                    "Act, and provenance requirements directly into enforceable runtime controls. "
                    "That is the exact bridge I engineer."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "In clinical-audit-workbench, I built deterministic HIPAA Safe Harbor PII/PHI "
                    "redaction and hash-chained 21 CFR Part 11 tamper-evident audit exports. In "
                    "vericite-rag, I enforced exact claim-to-source citation provenance and "
                    "mandatory abstention to curb hallucination liability. In trustplane-firewall "
                    "and ai-platform-mesh, I implemented runtime policy enforcement (41/42 probes "
                    "blocked, 1 logged bypass), memory-only zero-leak BYOK routing, and "
                    "cryptographic SHA-256 Proof Receipts."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "One critical boundary up front: I target technical AI privacy, provenance, "
                    "and compliance engineering roles partnering with Legal—not licensed attorney "
                    "or bar-admitted counsel roles. I give General Counsel teams verifiable "
                    "engineering controls instead of unprovable assurances."
                ),
            },
        ],
        "boundary": (
            "IMPORTANT: Targets technical AI privacy, provenance, and compliance engineering "
            "roles partnering with Legal — NOT licensed attorney / JD bar-admitted counsel roles."
        ),
        "qa": [
            {
                "q": "How do you translate an EU AI Act or GDPR requirement into a concrete engineering gate?",
                "a": (
                    "Map each legal obligation to a testable runtime artifact: data minimization "
                    "becomes automated PII/PHI redaction, traceability becomes hash-chained audit "
                    "exports, and human oversight becomes a mandatory HITL sign-off queue."
                ),
                "receipt": "clinical-audit-workbench Safe Harbor redaction + HITL sign-off + 21 CFR Part 11 hash-chained exports.",
                "caveat": "Legal interpretation of statutory obligations must always be signed off by licensed counsel.",
            },
            {
                "q": "How do you reduce IP and hallucination liability when employees use generative AI on contracts or reports?",
                "a": (
                    "Require span-verified citations against approved internal corpora via "
                    "vericite-rag, block ungrounded claims through deterministic abstention, and "
                    "prevent data retention at third-party APIs via zero-leak BYOK controls."
                ),
                "receipt": "vericite-rag span citations + abstention; ai-platform-mesh memory-only BYOK.",
                "caveat": "Contractual zero-data-retention (ZDR) agreements with model vendors are still legally required.",
            },
            {
                "q": "How do you prove to an external regulator that a specific AI decision was audited?",
                "a": (
                    "Export the SHA-256 Proof Receipt and hash-chained audit log showing exact "
                    "input redaction, retrieved source spans, policy version, and human reviewer "
                    "sign-off timestamp."
                ),
                "receipt": "SHA-256 Proof Receipts in ai-platform-mesh + Merkle audit vault in clinical-audit-workbench.",
                "caveat": "Production regulatory readiness also requires institutional record-retention policies and external audit validation.",
            },
        ],
    },
    {
        "id": "NE03",
        "group": "executive",
        "title": "AI Procurement, FinOps & Capacity Planning",
        "subtitle": "AI FinOps & Capacity Planning Lead | GPU Roofline Economics, Hard Spend Caps & Vendor Evaluation",
        "lead_repos": ["inferlens-bench", "ai-platform-mesh"],
        "secondary_repos": ["triton-kernel-lab", "silicon-roofline-rtl"],
        "receipt_strip": [
            "Cost per 1M tokens & failover",
            "Hard HTTP 429 tenant spend caps",
            "H100/B200 HBM roofline bounds",
            "7nm 11.9x energy-per-op model",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "Enterprise AI procurement fails when teams negotiate GPU commitments or "
                    "token contracts using vendor marketing slides instead of workload physics. "
                    "I combine hardware roofline modeling, serving unit economics, and hard "
                    "runtime spend caps so AI capacity plans stay aligned with real budgets."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "In inferlens-bench, I built a deterministic serving roofline, KV-cache "
                    "memory sizing engine, and multi-region failover cost calculator modeling "
                    "cost per million tokens across active-active and warm-standby topologies. "
                    "In ai-platform-mesh, I enforced hard per-tenant FinOps spend caps at runtime "
                    "via HTTP 429 before overruns hit the invoice. In triton-kernel-lab and "
                    "silicon-roofline-rtl, I grounded vendor hardware claims in H100/B200 HBM "
                    "bandwidth bounds and 7nm energy-per-op physics."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To be transparent: these models use published hardware specifications and "
                    "analytical unit economics rather than private negotiated enterprise cloud "
                    "discount schedules. They give procurement and FinOps leaders an independent, "
                    "math-backed baseline before signing multi-year commitments."
                ),
            },
        ],
        "boundary": (
            "Uses published hardware specs and analytical unit-economics models rather than "
            "negotiated private enterprise cloud discount schedules."
        ),
        "qa": [
            {
                "q": "How do you challenge a cloud or GPU vendor pitching a bigger cluster than your workload needs?",
                "a": (
                    "Run the actual prompt/output token distribution and concurrency targets "
                    "through inferlens-bench to show exact KV-cache utilization and roofline "
                    "saturation—exposing whether you are paying for idle FLOPs when you only "
                    "need HBM bandwidth or prefix caching."
                ),
                "receipt": "inferlens-bench roofline + KV-cache sizing + cost-per-1M-token failover model.",
                "caveat": "Final procurement sizing should validate analytical estimates against a 48-hour representative load replay.",
            },
            {
                "q": "How do you stop departmental shadow-AI spend from blowing the quarterly cloud budget?",
                "a": (
                    "Route all departments through a unified control plane with per-tenant "
                    "chargeback tags and hard HTTP 429 spend ceilings, rather than relying on "
                    "end-of-month billing alerts."
                ),
                "receipt": "ai-platform-mesh hard HTTP 429 per-tenant spend caps verified in CI.",
                "caveat": "Governance must also block direct corporate-card SaaS signups outside the approved gateway.",
            },
            {
                "q": "Why does a FinOps lead need to understand HBM bandwidth and 7nm energy physics?",
                "a": (
                    "Because GPU TCO is driven by utilization and power/cooling per generated "
                    "token. Understanding why HBM bandwidth—not peak TFLOPs—caps decode "
                    "throughput prevents multimillion-dollar hardware mis-sizing."
                ),
                "receipt": "triton-kernel-lab H100/B200 ridge models + silicon-roofline-rtl 7nm 11.9x energy model.",
                "caveat": "Total cost of ownership also includes networking, staffing, and depreciation schedules beyond chip energy.",
            },
        ],
    },
    {
        "id": "NE04",
        "group": "executive",
        "title": "AI Workforce Enablement & Training",
        "subtitle": "AI Enablement & Technical Curriculum Lead | 17-Track Career OS, 51 Drills & 136-Slide Keynote Library",
        "lead_repos": ["ai-engineering-portfolio", "all-market-ai-jobs"],
        "secondary_repos": ["ai-platform-mesh"],
        "receipt_strip": [
            "17-track Career OS + 51 drills",
            "136-slide zero-CDN keynote suite",
            "12 live JD-backed interview packs",
            "23,893-posting empirical base",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "Most enterprise AI training fails because it hands every employee the same "
                    "generic prompt-engineering webinar. Engineers need kernel and eval rigor; "
                    "executives, legal, and FinOps teams need governance and unit economics. I "
                    "build role-specific, hands-on AI enablement curricula grounded in live "
                    "market data."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "Across ai-engineering-portfolio and all-market-ai-jobs, I built a complete "
                    "17-track Career Command Center spanning 12 technical and 5 executive tracks, "
                    "51 timed 45-minute war-room drills with scoring rubrics, a 90-topic "
                    "interactive taxonomy, 12 live JD-backed 5-round interview packs grounded in "
                    "23,893 real postings, and a 136-slide zero-CDN keynote library—all written "
                    "in plain English with zero marketing cliches and backed by 9 runnable proof "
                    "repositories."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To be clear on boundaries: this demonstrates published open curriculum and "
                    "interactive self-paced labs rather than enterprise-wide LMS completion "
                    "telemetry. It proves I can upskill both technical and non-technical "
                    "organizations with verifiable, role-tailored rigor."
                ),
            },
        ],
        "boundary": (
            "Demonstrates published open curriculum and interactive self-paced labs rather "
            "than enterprise-wide LMS completion telemetry."
        ),
        "qa": [
            {
                "q": "How do you measure whether an enterprise AI training program actually changed engineering behavior?",
                "a": (
                    "Track applied capability, not slide completion: rubric-scored 45-minute "
                    "architecture drills, PR adoption of eval/guardrail templates, and reduction "
                    "in unverified pilot deployments."
                ),
                "receipt": "51 timed 45-minute rubric-scored drills + 17 role playbooks + 9 runnable proof repos.",
                "caveat": "Enterprise rollout requires integrating these rubrics with internal engineering metrics and LMS tracking.",
            },
            {
                "q": "How do you teach deep technical topics like FlashAttention or CBF safety to executives without losing accuracy?",
                "a": (
                    "Anchor every concept in a plain-English physical or economic law—such as "
                    "memory-bandwidth bottlenecks driving GPU spend or 0.95^20 compounding "
                    "failure driving safety shields—with zero jargon or banned cliches."
                ),
                "receipt": "136-slide zero-CDN keynote suite passing automated zero-cliche CI checks.",
                "caveat": "Live workshops still benefit from customizing case studies to each company's own product lines.",
            },
            {
                "q": "Why build the entire curriculum as zero-CDN, local-first HTML instead of a SaaS slide deck?",
                "a": (
                    "Regulated enterprises, banks, and defense teams often block external CDNs "
                    "and third-party SaaS trackers. Zero-CDN local-first HTML runs cleanly in "
                    "air-gapped or restricted corporate networks on day one."
                ),
                "receipt": "100% zero-CDN, LF-only HTML verified across the entire docs/ suite.",
                "caveat": "Organizations that require centralized completion reporting will still wrap these assets in SCORM/xAPI.",
            },
        ],
    },
    {
        "id": "NE05",
        "group": "executive",
        "title": "Public Sector, Defense & National Labs AI",
        "subtitle": "Public Sector & Defense AI Systems Architect | Air-Gapped Zero-CDN Delivery, Audit Trails & Safety Envelopes",
        "lead_repos": ["ai-platform-mesh", "trustplane-firewall"],
        "secondary_repos": ["physai-safety-sim", "clinical-audit-workbench"],
        "receipt_strip": [
            "Zero-CDN air-gap-ready delivery",
            "41/42 probes blocked + SHA-256",
            "100% (200/200) CBF safety shield",
            "F1000 defense hiring census",
        ],
        "beats": [
            {
                "window": "0:00 - 0:20",
                "label": "Hook & Positioning",
                "text": (
                    "Public-sector, defense, and national-lab AI deployments fail immediately if "
                    "they depend on external CDNs, leak credentials outside the enclave, or lack "
                    "verifiable audit trails. I architect zero-CDN, single-container AI systems "
                    "with deterministic safety envelopes and cryptographic receipts."
                ),
            },
            {
                "window": "0:20 - 1:05",
                "label": "Proof Systems & Receipts",
                "text": (
                    "Every page across my 136-slide keynote suite and Career OS is strictly "
                    "zero-CDN and air-gap friendly. In ai-platform-mesh, Embedded Mode runs in "
                    "a single container with memory-only BYOK routing, hard spend caps, and "
                    "SHA-256 Proof Receipts across 24/24 CI gates. For mission assurance, "
                    "trustplane-firewall blocks 41/42 adversarial probes while logging its 1 "
                    "bypass, and physai-safety-sim enforces a 100.0% (200/200) Control Barrier "
                    "Function safety envelope—aligned with defense demand patterns like Booz "
                    "Allen Hamilton's 66 live AI roles under FedRAMP/CMMC mandates."
                ),
            },
            {
                "window": "1:05 - 1:30",
                "label": "Boundary & Close",
                "text": (
                    "To state boundaries with total clarity: these repos verify air-gap-ready "
                    "zero-CDN artifacts and deterministic safety/audit patterns in CI; I do not "
                    "claim an active government ATO or security clearance. They prove I build "
                    "mission-aligned architecture that respects enclave constraints from line one."
                ),
            },
        ],
        "boundary": (
            "Verifies air-gap-ready zero-CDN artifacts and deterministic safety/audit patterns "
            "in CI; does not hold an active government ATO or security clearance claim."
        ),
        "qa": [
            {
                "q": "Why does zero-CDN matter so much for FedRAMP, CMMC, or air-gapped national lab enclaves?",
                "a": (
                    "External CDN script or font calls fail inside air-gapped networks and create "
                    "unapproved supply-chain egress paths. Enforcing zero-CDN via automated CI "
                    "gates guarantees every dashboard, keynote, and tool runs offline cleanly."
                ),
                "receipt": "Automated zero-CDN CI verification across all docs/**/*.html pages and single-container Embedded Mode.",
                "caveat": "Air-gapped deployment also requires offline container image mirroring, SBOM generation, and enclave accreditation.",
            },
            {
                "q": "How do your proof systems support NIST AI RMF and mission-assurance auditability?",
                "a": (
                    "By pairing inline adversarial screening (trustplane-firewall) and formal "
                    "physical safety envelopes (physai-safety-sim) with SHA-256 Proof Receipts "
                    "and hash-chained audit logs that survive post-incident review."
                ),
                "receipt": "41/42 probes blocked, 200/200 CBF episode safety, SHA-256 Proof Receipts, and hash-chained audit exports.",
                "caveat": "Formal Authority to Operate (ATO) requires agency-specific RMF control inheritance and independent assessor review.",
            },
            {
                "q": "How do you prevent unverified vendor claims from entering defense AI acquisitions?",
                "a": (
                    "Require deterministic test harnesses, explicit 'What This Does Not Show' "
                    "boundaries, and reproducible SHA-256 verification receipts before moving any "
                    "capability from lab evaluation to operational pilot."
                ),
                "receipt": "Deterministic verification ledger + explicit boundary disclosures on all 9 proof repos.",
                "caveat": "Operational defense acquisition also requires formal red-team T&E on classified or mission-specific datasets.",
            },
        ],
    },
]


def validate_payload() -> list[str]:
    """Verify data completeness and strict invariants before rendering."""
    errors: list[str] = []
    if len(PROOF_REPOS_PITCHES) != 9:
        errors.append(f"Expected 9 proof repos, got {len(PROOF_REPOS_PITCHES)}")
    if len(TRACK_PITCHES) != 17:
        errors.append(f"Expected 17 career tracks, got {len(TRACK_PITCHES)}")

    for item in PROOF_REPOS_PITCHES + TRACK_PITCHES:
        item_id = item["id"]
        if len(item["beats"]) != 3:
            errors.append(f"{item_id}: expected 3 timed beats, got {len(item['beats'])}")
        if len(item["qa"]) != 3:
            errors.append(f"{item_id}: expected 3 follow-up Q&As, got {len(item['qa'])}")
        if not item.get("boundary"):
            errors.append(f"{item_id}: missing explicit boundary")
    return errors


def validate_rendered_html(html_text: str) -> list[str]:
    """Verify zero CDN, zero banned cliches, zero green, LF-only, and boundary text."""
    errors: list[str] = []
    if "\r\n" in html_text:
        errors.append("CRLF line endings detected in rendered HTML")

    lower = html_text.lower()
    for cliche in BANNED_CLICHES:
        if cliche in lower:
            errors.append(f"Banned cliche detected: {cliche}")

    cdn_patterns = (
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
    for pat in cdn_patterns:
        if re.search(pat, html_text, flags=re.IGNORECASE):
            errors.append(f"External CDN/asset pattern matched: {pat}")

    for pat in GREEN_DISALLOWED_PATTERNS:
        matches = re.findall(pat, html_text, flags=re.IGNORECASE)
        if matches:
            errors.append(f"Disallowed green token matched: {sorted(set(matches))}")

    if "what this does not show" not in lower:
        errors.append("Missing explicit 'What This Does Not Show' boundary section")

    return errors


def render_html() -> str:
    repos_json = json.dumps(PROOF_REPOS_PITCHES, ensure_ascii=False).replace("</", "<\\/")
    tracks_json = json.dumps(TRACK_PITCHES, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>90-Second Executive Pitch &amp; Architecture Teleprompter · Signal Desk</title>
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
  }}

  .topbar {{
    max-width: 1360px;
    margin: 0 auto;
    padding: 22px 20px 16px;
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
    margin: 0 0 6px;
    font-size: clamp(24px, 3vw, 34px);
    line-height: 1.15;
    letter-spacing: -0.015em;
  }}

  .topbar-sub {{
    margin: 0 0 14px;
    color: var(--ink-muted);
    max-width: 82ch;
    font-size: 15px;
  }}

  .nav-links {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    font: 600 12px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}

  .nav-links a {{
    color: var(--ink);
    background: var(--paper-card);
    border: 1px solid var(--rule);
    padding: 6px 10px;
    text-decoration: none;
  }}

  .nav-links a:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
    text-decoration: none;
  }}

  .nav-links a.active-nav {{
    background: var(--rust);
    border-color: var(--rust);
    color: var(--paper-card);
  }}

  .shell {{
    max-width: 1360px;
    margin: 0 auto;
    padding: 20px 20px 48px;
    display: grid;
    grid-template-columns: 330px minmax(0, 1fr);
    gap: 22px;
    align-items: start;
  }}

  @media (max-width: 1020px) {{
    .shell {{ grid-template-columns: 1fr; }}
  }}

  .sidebar {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--rust);
    padding: 15px;
    position: sticky;
    top: 16px;
  }}

  @media (max-width: 1020px) {{
    .sidebar {{ position: static; }}
  }}

  .mode-toggle {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
    margin-bottom: 12px;
  }}

  .mode-btn {{
    padding: 9px 8px;
    border: 1px solid var(--rule);
    background: var(--paper);
    color: var(--ink);
    font: 700 12px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    cursor: pointer;
    text-align: center;
  }}

  .mode-btn:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
  }}

  .mode-btn.active {{
    background: var(--rust);
    border-color: var(--rust);
    color: var(--paper-card);
  }}

  .filter-input {{
    width: 100%;
    padding: 8px 10px;
    border: 1px solid var(--rule);
    background: #fff;
    color: var(--ink);
    font: 13.5px/1.3 system-ui, -apple-system, sans-serif;
    margin-bottom: 10px;
  }}

  .filter-input:focus {{
    outline: 2px solid var(--rust);
    outline-offset: -1px;
  }}

  .track-subfilter {{
    display: flex;
    gap: 6px;
    margin-bottom: 10px;
  }}

  .subfilter-btn {{
    flex: 1;
    padding: 5px 6px;
    border: 1px solid var(--rule);
    background: var(--paper);
    color: var(--ink-muted);
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    cursor: pointer;
  }}

  .subfilter-btn.active {{
    background: var(--rust-tint);
    border-color: var(--rust);
    color: var(--rust-dark);
  }}

  .item-list {{
    display: flex;
    flex-direction: column;
    gap: 6px;
    max-height: 66vh;
    overflow-y: auto;
    padding-right: 2px;
  }}

  .item-btn {{
    width: 100%;
    text-align: left;
    padding: 9px 10px;
    border: 1px solid var(--rule);
    background: var(--paper);
    color: var(--ink);
    cursor: pointer;
    transition: border-color 0.12s ease, background 0.12s ease;
  }}

  .item-btn:hover {{
    border-color: var(--rust);
  }}

  .item-btn.active {{
    background: var(--rust-tint);
    border-color: var(--rust);
    border-left: 4px solid var(--rust);
  }}

  .item-btn-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    margin-bottom: 3px;
  }}

  .item-code {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--rust-dark);
    background: var(--paper-card);
    border: 1px solid var(--rule);
    padding: 1px 6px;
  }}

  .item-title {{
    font: 700 13.5px/1.25 Georgia, "Times New Roman", serif;
    color: var(--ink);
  }}

  .item-sub {{
    font: 11.5px/1.35 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
    margin-top: 2px;
  }}

  .main {{
    display: flex;
    flex-direction: column;
    gap: 18px;
    min-width: 0;
  }}

  .card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    padding: 18px 20px;
  }}

  .card-accent {{
    border-top: 3px solid var(--rust);
  }}

  .item-header-top {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
  }}

  .item-header h2 {{
    margin: 4px 0 4px;
    font-size: clamp(20px, 2.3vw, 27px);
    line-height: 1.2;
  }}

  .item-header-sub {{
    margin: 0;
    color: var(--ink-muted);
    font-size: 14.5px;
  }}

  .header-links {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }}

  .receipt-strip {{
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
    margin-top: 12px;
    padding-top: 12px;
    border-top: 1px solid var(--rule);
  }}

  .receipt-pill {{
    font: 600 11.5px/1.25 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    background: var(--paper-subtle);
    border: 1px solid var(--rule);
    color: var(--ink);
    padding: 4px 8px;
  }}

  .receipt-pill.rust {{
    background: var(--rust-tint);
    border-color: var(--rust);
    color: var(--rust-dark);
  }}

  /* Teleprompter Control Bar */
  .timer-bar {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-top: 3px solid var(--ink);
    padding: 15px 18px;
  }}

  .timer-top {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 12px;
  }}

  .timer-readout {{
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 14px;
  }}

  .clock {{
    font: 700 32px/1 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink);
    letter-spacing: -0.02em;
  }}

  .clock.overtime {{
    color: var(--rust);
  }}

  .metric-chip {{
    font: 600 12px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    background: var(--paper);
    border: 1px solid var(--rule);
    padding: 5px 8px;
    color: var(--ink-muted);
  }}

  .metric-chip strong {{
    color: var(--ink);
  }}

  .timer-controls {{
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
    align-items: center;
  }}

  .btn {{
    font: 600 12.5px/1.1 system-ui, -apple-system, sans-serif;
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

  .btn:hover {{
    border-color: var(--rust);
    color: var(--rust-dark);
    text-decoration: none;
  }}

  .btn.primary {{
    background: var(--rust);
    border-color: var(--rust);
    color: var(--paper-card);
  }}

  .btn.primary:hover {{
    background: var(--rust-dark);
    border-color: var(--rust-dark);
    color: var(--paper-card);
  }}

  .btn.small {{
    padding: 6px 9px;
    font-size: 11.5px;
    border-color: var(--rule);
  }}

  .btn.active-size {{
    background: var(--rust-tint);
    border-color: var(--rust);
    color: var(--rust-dark);
  }}

  .progress-wrap {{
    margin-top: 6px;
  }}

  .progress-track {{
    width: 100%;
    height: 11px;
    background: var(--paper-subtle);
    border: 1px solid var(--rule);
    overflow: hidden;
    position: relative;
  }}

  .progress-fill {{
    height: 100%;
    width: 0%;
    background: #9a4a22;
    transition: width 0.2s linear;
  }}

  .progress-marks {{
    display: flex;
    justify-content: space-between;
    font: 600 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
    margin-top: 5px;
  }}

  .status-line {{
    margin-top: 8px;
    font: 12px/1.35 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--rust-dark);
    min-height: 18px;
  }}

  /* Teleprompter Script Beats */
  .script-head {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 14px;
    padding-bottom: 10px;
    border-bottom: 1px solid var(--rule);
  }}

  .script-head h3 {{
    margin: 0;
    font: 700 13px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--rust-dark);
  }}

  .font-controls {{
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
  }}

  .font-label {{
    font: 600 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
    margin-right: 4px;
    text-transform: uppercase;
  }}

  .script-stage {{
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}

  .script-stage.size-sm .beat-text {{ font-size: 15px; line-height: 1.55; }}
  .script-stage.size-md .beat-text {{ font-size: 18px; line-height: 1.62; }}
  .script-stage.size-lg .beat-text {{ font-size: 22px; line-height: 1.58; }}
  .script-stage.size-xl .beat-text {{ font-size: 26px; line-height: 1.5; }}

  .beat-box {{
    background: var(--paper);
    border: 1px solid var(--rule);
    border-left: 4px solid var(--rule);
    padding: 13px 15px;
    transition: border-color 0.15s ease, background 0.15s ease;
  }}

  .beat-box.active-beat {{
    border-left-color: var(--rust);
    border-color: var(--rust);
    background: #fffdf9;
  }}

  .beat-meta {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 6px;
    font: 700 11.5px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--rust-dark);
  }}

  .beat-text {{
    margin: 0;
    color: var(--ink);
  }}

  .inline-boundary {{
    margin-top: 14px;
    padding: 11px 13px;
    background: var(--paper);
    border: 1px dashed var(--rust);
    font: 13px/1.5 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
  }}

  .inline-boundary strong {{
    color: var(--ink);
  }}

  /* Q&A Section */
  .qa-head {{
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 12px;
    padding-bottom: 10px;
    border-bottom: 1px solid var(--rule);
  }}

  .qa-head h3 {{
    margin: 0;
    font: 700 13px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--rust-dark);
  }}

  .qa-list {{
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}

  details.qa-item {{
    background: var(--paper);
    border: 1px solid var(--rule);
    padding: 0;
  }}

  details.qa-item[open] {{
    border-color: var(--rust);
    background: #fffdf9;
  }}

  details.qa-item summary {{
    padding: 12px 14px;
    cursor: pointer;
    font: 700 14.5px/1.4 Georgia, "Times New Roman", serif;
    color: var(--ink);
    list-style: none;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
  }}

  details.qa-item summary::-webkit-details-marker {{ display: none; }}

  .qa-num {{
    font: 700 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--rust-dark);
    background: var(--rust-tint);
    border: 1px solid var(--rust);
    padding: 2px 6px;
    flex-shrink: 0;
    margin-top: 2px;
  }}

  .qa-toggle-hint {{
    font: 600 11px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    color: var(--ink-muted);
    flex-shrink: 0;
    margin-top: 3px;
  }}

  .qa-body {{
    padding: 0 14px 14px 14px;
    border-top: 1px solid var(--rule);
  }}

  .qa-answer {{
    margin: 11px 0 10px;
    font-size: 14.5px;
    line-height: 1.58;
    color: var(--ink);
  }}

  .qa-meta-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }}

  @media (max-width: 720px) {{
    .qa-meta-grid {{ grid-template-columns: 1fr; }}
  }}

  .qa-box {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    padding: 9px 11px;
    font: 12.5px/1.45 system-ui, -apple-system, sans-serif;
    color: var(--ink-muted);
  }}

  .qa-box strong {{
    display: block;
    font: 700 10.5px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--rust-dark);
    margin-bottom: 4px;
  }}

  .boundary-footer {{
    max-width: 1360px;
    margin: 0 auto 40px;
    padding: 0 20px;
  }}

  .boundary-footer-card {{
    background: var(--paper-card);
    border: 1px solid var(--rule);
    border-left: 4px solid var(--rust);
    padding: 16px 20px;
  }}

  .boundary-footer-card h2 {{
    margin: 0 0 8px;
    font: 700 13px/1.2 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--rust-dark);
  }}

  .boundary-footer-card p {{
    margin: 0 0 8px;
    font-size: 13.8px;
    color: var(--ink-muted);
  }}

  .boundary-footer-card p:last-child {{
    margin-bottom: 0;
  }}
</style>
</head>
<body>
  <header class="topbar">
    <div class="eyebrow">Signal Desk · Zero-CDN Executive Pitch &amp; Architecture Teleprompter</div>
    <h1>90-Second Executive Pitch &amp; Architecture Walkthrough Coach</h1>
    <p class="topbar-sub">
      Rehearse crisp 90-second technical walkthroughs across all 9 standalone proof repositories and
      tailored executive positioning pitches across all 17 career tracks (JF01–JF12, NE01–NE05),
      complete with live WPM pacing and 3 tough Staff/VP follow-up Q&amp;As anchored in verified CI receipts.
    </p>
    <nav class="nav-links" aria-label="Career Kit and Portfolio Navigation">
      <a href="../index.html">Portfolio Hub</a>
      <a href="index.html">Career Command Center</a>
      <a href="apply.html">Apply Packs</a>
      <a href="resume-builder.html">Resume Builder</a>
      <a href="tracker.html">Application Tracker</a>
      <a href="../proofs.html">9-Repo Proofs</a>
      <a href="pitch-coach.html" class="active-nav" aria-current="page">90s Pitch Coach</a>
    </nav>
  </header>

  <main class="shell">
    <aside class="sidebar" aria-label="Mode and Script Selector">
      <div class="mode-toggle" role="tablist" aria-label="Pitch Mode">
        <button id="modeReposBtn" class="mode-btn active" type="button" role="tab" aria-selected="true">9 Proof Repos</button>
        <button id="modeTracksBtn" class="mode-btn" type="button" role="tab" aria-selected="false">17 Career Tracks</button>
      </div>

      <div id="trackSubfilter" class="track-subfilter" hidden>
        <button class="subfilter-btn active" type="button" data-group="all">All 17</button>
        <button class="subfilter-btn" type="button" data-group="technical">JF01–JF12</button>
        <button class="subfilter-btn" type="button" data-group="executive">NE01–NE05</button>
      </div>

      <input id="filterInput" class="filter-input" type="search" placeholder="Filter by repo, track ID, or keyword..." aria-label="Filter scripts">
      <div id="itemList" class="item-list" role="listbox" aria-label="Available scripts"></div>
    </aside>

    <section class="main">
      <article class="card card-accent item-header">
        <div class="item-header-top">
          <div>
            <div id="activeEyebrow" class="eyebrow">PROOF 01 · STANDALONE REPO WALKTHROUGH</div>
            <h2 id="activeTitle">AI Platform Mesh</h2>
            <p id="activeSubtitle" class="item-header-sub">Multi-Tenant Control Plane &amp; Agentic Runtime</p>
          </div>
          <div id="headerLinks" class="header-links"></div>
        </div>
        <div id="receiptStrip" class="receipt-strip"></div>
      </article>

      <section class="timer-bar" aria-label="90-Second Teleprompter Timer">
        <div class="timer-top">
          <div class="timer-readout">
            <div id="timerClock" class="clock" aria-live="polite">01:30</div>
            <span class="metric-chip">Words: <strong id="wordCount">0</strong></span>
            <span class="metric-chip">Target: <strong id="targetWpm">0 WPM</strong></span>
            <span class="metric-chip">Live Pace: <strong id="liveWpm">-- WPM</strong></span>
          </div>
          <div class="timer-controls">
            <button id="startPauseBtn" class="btn primary" type="button">Start 90s Timer</button>
            <button id="resetBtn" class="btn" type="button">Reset</button>
            <button id="copyScriptBtn" class="btn" type="button">Copy Script</button>
          </div>
        </div>
        <div class="progress-wrap">
          <div class="progress-track" role="progressbar" aria-valuemin="0" aria-valuemax="90" aria-valuenow="0" aria-label="Elapsed 90-second progress">
            <div id="progressFill" class="progress-fill"></div>
          </div>
          <div class="progress-marks">
            <span>0:00 Opening</span>
            <span>0:20 Architecture &amp; Receipts</span>
            <span>1:05 Boundary &amp; Close</span>
            <span>1:30 Finish</span>
          </div>
        </div>
        <div id="statusLine" class="status-line" aria-live="polite">Ready. Press Start (or Space) to rehearse your 90-second pitch.</div>
      </section>

      <article class="card">
        <div class="script-head">
          <h3>90-Second Teleprompter Script</h3>
          <div class="font-controls" role="group" aria-label="Teleprompter font size">
            <span class="font-label">Font Size:</span>
            <button class="btn small" type="button" data-size="size-sm">Compact</button>
            <button class="btn small active-size" type="button" data-size="size-md">Standard</button>
            <button class="btn small" type="button" data-size="size-lg">Large</button>
            <button class="btn small" type="button" data-size="size-xl">XL</button>
          </div>
        </div>
        <div id="scriptStage" class="script-stage size-md"></div>
        <div id="inlineBoundary" class="inline-boundary"></div>
      </article>

      <article class="card">
        <div class="qa-head">
          <h3>3 Tough Staff / VP Follow-Up Questions</h3>
          <div class="timer-controls">
            <button id="expandAllBtn" class="btn small" type="button">Expand All</button>
            <button id="collapseAllBtn" class="btn small" type="button">Collapse All</button>
          </div>
        </div>
        <div id="qaList" class="qa-list"></div>
      </article>
    </section>
  </main>

  <footer class="boundary-footer">
    <div class="boundary-footer-card">
      <h2>What This Does Not Show</h2>
      <p>
        <strong>Scope Boundary:</strong> This teleprompter rehearses architecture walkthroughs and
        career-track positioning anchored strictly to verified local/CI receipts and public hiring
        censuses (23,893 postings across Startups, 100% of the Fortune 1000, and All-Market APIs).
        It does not claim proprietary enterprise production traffic, closed commercial ARR, SOC 2
        Type II or FDA clearance, fabricated 7nm silicon tape-out, or an active government ATO.
      </p>
      <p>
        <strong>Zero-CDN Local-First Delivery:</strong> All data, timing logic, and scripts execute
        entirely offline inside your browser with zero external CDNs, zero telemetry, and zero
        third-party dependencies.
      </p>
    </div>
  </footer>

<script>
(() => {{
  const PROOF_REPOS = {repos_json};
  const CAREER_TRACKS = {tracks_json};
  const TOTAL_SECONDS = 90;

  let mode = "repos";
  let trackGroup = "all";
  let activeId = PROOF_REPOS[0].id;
  let elapsedSec = 0;
  let running = false;
  let timerHandle = null;
  let fontSizeClass = "size-md";

  const modeReposBtn = document.getElementById("modeReposBtn");
  const modeTracksBtn = document.getElementById("modeTracksBtn");
  const trackSubfilter = document.getElementById("trackSubfilter");
  const filterInput = document.getElementById("filterInput");
  const itemList = document.getElementById("itemList");

  const activeEyebrow = document.getElementById("activeEyebrow");
  const activeTitle = document.getElementById("activeTitle");
  const activeSubtitle = document.getElementById("activeSubtitle");
  const headerLinks = document.getElementById("headerLinks");
  const receiptStrip = document.getElementById("receiptStrip");

  const timerClock = document.getElementById("timerClock");
  const wordCountEl = document.getElementById("wordCount");
  const targetWpmEl = document.getElementById("targetWpm");
  const liveWpmEl = document.getElementById("liveWpm");
  const progressFill = document.getElementById("progressFill");
  const progressTrack = document.querySelector(".progress-track");
  const startPauseBtn = document.getElementById("startPauseBtn");
  const resetBtn = document.getElementById("resetBtn");
  const copyScriptBtn = document.getElementById("copyScriptBtn");
  const statusLine = document.getElementById("statusLine");

  const scriptStage = document.getElementById("scriptStage");
  const inlineBoundary = document.getElementById("inlineBoundary");
  const qaList = document.getElementById("qaList");
  const expandAllBtn = document.getElementById("expandAllBtn");
  const collapseAllBtn = document.getElementById("collapseAllBtn");

  function escapeHtml(str) {{
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }}

  function getActiveCollection() {{
    return mode === "repos" ? PROOF_REPOS : CAREER_TRACKS;
  }}

  function getActiveItem() {{
    const list = getActiveCollection();
    return list.find((item) => item.id === activeId) || list[0];
  }}

  function getScriptText(item) {{
    return item.beats.map((b) => b.text).join(" ");
  }}

  function countWords(text) {{
    const parts = text.trim().split(/\\s+/).filter(Boolean);
    return parts.length;
  }}

  function formatClock(remainingSec) {{
    const abs = Math.abs(Math.round(remainingSec));
    const mins = Math.floor(abs / 60);
    const secs = abs % 60;
    const prefix = remainingSec < 0 ? "-" : "";
    return prefix + String(mins).padStart(2, "0") + ":" + String(secs).padStart(2, "0");
  }}

  function stopTimer() {{
    running = false;
    if (timerHandle !== null) {{
      clearInterval(timerHandle);
      timerHandle = null;
    }}
    startPauseBtn.textContent = elapsedSec > 0 ? "Resume Timer" : "Start 90s Timer";
  }}

  function resetTimer(silent) {{
    stopTimer();
    elapsedSec = 0;
    updateTimerDisplay();
    if (!silent) {{
      statusLine.textContent = "Timer reset to 01:30. Ready to rehearse.";
    }}
  }}

  function highlightCurrentBeat() {{
    const beatNodes = scriptStage.querySelectorAll(".beat-box");
    beatNodes.forEach((node, idx) => {{
      let isActive = false;
      if (elapsedSec > 0 || running) {{
        if (idx === 0 && elapsedSec < 20) isActive = true;
        else if (idx === 1 && elapsedSec >= 20 && elapsedSec < 65) isActive = true;
        else if (idx === 2 && elapsedSec >= 65) isActive = true;
      }}
      node.classList.toggle("active-beat", isActive);
    }});
  }}

  function updateTimerDisplay() {{
    const item = getActiveItem();
    const words = countWords(getScriptText(item));
    const targetWpm = Math.round((words / TOTAL_SECONDS) * 60);
    const remaining = TOTAL_SECONDS - elapsedSec;
    const pct = Math.min(100, (elapsedSec / TOTAL_SECONDS) * 100);

    wordCountEl.textContent = String(words);
    targetWpmEl.textContent = targetWpm + " WPM";
    timerClock.textContent = formatClock(remaining);
    timerClock.classList.toggle("overtime", remaining < 0);
    progressFill.style.width = pct.toFixed(1) + "%";
    if (progressTrack) {{
      progressTrack.setAttribute("aria-valuenow", String(Math.min(TOTAL_SECONDS, Math.round(elapsedSec))));
    }}

    if (elapsedSec >= 3) {{
      const estWordsRead = Math.min(words, Math.round((elapsedSec / TOTAL_SECONDS) * words));
      const paceWpm = Math.round((estWordsRead / elapsedSec) * 60);
      liveWpmEl.textContent = paceWpm + " WPM";
    }} else {{
      liveWpmEl.textContent = "-- WPM";
    }}

    highlightCurrentBeat();
  }}

  function toggleStartPause() {{
    if (running) {{
      stopTimer();
      statusLine.textContent = "Paused at " + Math.round(elapsedSec) + "s elapsed.";
      return;
    }}
    running = true;
    startPauseBtn.textContent = "Pause Timer";
    statusLine.textContent = "Teleprompter running — hit Beat 2 at 0:20 and Boundary Close at 1:05.";
    timerHandle = setInterval(() => {{
      elapsedSec += 0.25;
      updateTimerDisplay();
      if (Math.abs(elapsedSec - TOTAL_SECONDS) < 0.01) {{
        statusLine.textContent = "01:30 reached — wrap your executive close cleanly.";
      }}
    }}, 250);
  }}

  function renderSidebar() {{
    const q = (filterInput.value || "").trim().toLowerCase();
    const list = getActiveCollection().filter((item) => {{
      if (mode === "tracks" && trackGroup !== "all" && item.group !== trackGroup) {{
        return false;
      }}
      if (!q) return true;
      const haystack = [
        item.id,
        item.title,
        item.subtitle,
        ...(item.tracks || []),
        ...(item.lead_repos || []),
        ...(item.receipt_strip || []),
      ].join(" ").toLowerCase();
      return haystack.includes(q);
    }});

    if (list.length === 0) {{
      itemList.innerHTML = '<div class="item-sub" style="padding:10px;">No matching scripts. Clear filter to see all items.</div>';
      return;
    }}

    itemList.innerHTML = list.map((item) => {{
      const isSelected = item.id === activeId;
      const codeLabel = mode === "repos" ? "PROOF " + item.num : item.id;
      const metaRight = mode === "repos"
        ? (item.tracks || []).slice(0, 3).join(" · ")
        : (item.group === "technical" ? "Technical" : "Executive");
      return (
        '<button type="button" class="item-btn' + (isSelected ? " active" : "") + '" data-id="' + escapeHtml(item.id) + '" role="option" aria-selected="' + (isSelected ? "true" : "false") + '">' +
          '<div class="item-btn-top">' +
            '<span class="item-code">' + escapeHtml(codeLabel) + '</span>' +
            '<span class="item-sub">' + escapeHtml(metaRight) + '</span>' +
          '</div>' +
          '<div class="item-title">' + escapeHtml(item.title) + '</div>' +
          '<div class="item-sub">' + escapeHtml(item.subtitle) + '</div>' +
        '</button>'
      );
    }}).join("");

    itemList.querySelectorAll(".item-btn").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        activeId = btn.getAttribute("data-id");
        resetTimer(true);
        renderAll();
        statusLine.textContent = "Loaded " + getActiveItem().title + ". Ready to rehearse.";
      }});
    }});
  }}

  function renderMain() {{
    const item = getActiveItem();
    if (mode === "repos") {{
      activeEyebrow.textContent = "PROOF " + item.num + " · STANDALONE REPO WALKTHROUGH (" + item.id + ")";
      activeTitle.textContent = item.title;
      activeSubtitle.textContent = item.subtitle;
      headerLinks.innerHTML =
        '<a class="btn small primary" href="' + escapeHtml(item.demo_url) + '" target="_blank" rel="noopener noreferrer">Live Demo</a>' +
        '<a class="btn small" href="' + escapeHtml(item.repo_url) + '" target="_blank" rel="noopener noreferrer">GitHub Repo</a>' +
        '<a class="btn small" href="../proofs.html">All 9 Proofs</a>';
    }} else {{
      const groupLabel = item.group === "technical" ? "TECHNICAL TRACK" : "EXECUTIVE / PUBLIC-SECTOR TRACK";
      activeEyebrow.textContent = item.id + " · " + groupLabel + " 90-SECOND POSITIONING";
      activeTitle.textContent = item.id + " — " + item.title;
      activeSubtitle.textContent = item.subtitle;
      headerLinks.innerHTML =
        '<a class="btn small primary" href="apply.html?track=' + escapeHtml(item.id) + '">Apply Pack</a>' +
        '<a class="btn small" href="resume-builder.html?track=' + escapeHtml(item.id) + '">Resume Builder</a>' +
        '<a class="btn small" href="index.html">Playbook &amp; Drills</a>';
    }}

    const pills = item.receipt_strip.map((r, i) =>
      '<span class="receipt-pill' + (i === 0 ? " rust" : "") + '">' + escapeHtml(r) + '</span>'
    );
    if (mode === "repos" && item.tracks) {{
      pills.push('<span class="receipt-pill">Tracks: ' + escapeHtml(item.tracks.join(", ")) + '</span>');
    }} else if (mode === "tracks" && item.lead_repos) {{
      pills.push('<span class="receipt-pill">Lead Repos: ' + escapeHtml(item.lead_repos.join(", ")) + '</span>');
    }}
    receiptStrip.innerHTML = pills.join("");

    scriptStage.className = "script-stage " + fontSizeClass;
    scriptStage.innerHTML = item.beats.map((beat, idx) =>
      '<div class="beat-box" data-beat="' + idx + '">' +
        '<div class="beat-meta">' +
          '<span>Beat ' + (idx + 1) + ' · ' + escapeHtml(beat.label) + '</span>' +
          '<span>' + escapeHtml(beat.window) + '</span>' +
        '</div>' +
        '<p class="beat-text">' + escapeHtml(beat.text) + '</p>' +
      '</div>'
    ).join("");

    inlineBoundary.innerHTML =
      "<strong>What This Does Not Show (" + escapeHtml(item.id) + "):</strong> " +
      escapeHtml(item.boundary);

    qaList.innerHTML = item.qa.map((entry, idx) =>
      '<details class="qa-item">' +
        '<summary>' +
          '<span class="qa-num">Q' + (idx + 1) + '</span>' +
          '<span style="flex:1;">' + escapeHtml(entry.q) + '</span>' +
          '<span class="qa-toggle-hint">Expand</span>' +
        '</summary>' +
        '<div class="qa-body">' +
          '<p class="qa-answer">' + escapeHtml(entry.a) + '</p>' +
          '<div class="qa-meta-grid">' +
            '<div class="qa-box"><strong>Verified CI Receipt</strong>' + escapeHtml(entry.receipt) + '</div>' +
            '<div class="qa-box"><strong>Honest Engineering Caveat</strong>' + escapeHtml(entry.caveat) + '</div>' +
          '</div>' +
        '</div>' +
      '</details>'
    ).join("");

    updateTimerDisplay();
  }}

  function renderAll() {{
    modeReposBtn.classList.toggle("active", mode === "repos");
    modeReposBtn.setAttribute("aria-selected", mode === "repos" ? "true" : "false");
    modeTracksBtn.classList.toggle("active", mode === "tracks");
    modeTracksBtn.setAttribute("aria-selected", mode === "tracks" ? "true" : "false");
    trackSubfilter.hidden = mode !== "tracks";
    renderSidebar();
    renderMain();
  }}

  function copyCurrentScript() {{
    const item = getActiveItem();
    const lines = [
      (mode === "repos" ? "PROOF " + item.num + " — " : item.id + " — ") + item.title,
      item.subtitle,
      "",
      ...item.beats.map((b) => "[" + b.window + " · " + b.label + "]\\n" + b.text),
      "",
      "What This Does Not Show: " + item.boundary,
    ];
    const payload = lines.join("\\n\\n");
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(payload).then(() => {{
        statusLine.textContent = "Copied 90-second script (" + countWords(getScriptText(item)) + " words) to clipboard.";
      }}).catch(() => {{
        fallbackCopy(payload);
      }});
    }} else {{
      fallbackCopy(payload);
    }}
  }}

  function fallbackCopy(text) {{
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    try {{
      document.execCommand("copy");
      statusLine.textContent = "Copied 90-second script to clipboard.";
    }} catch (_) {{
      statusLine.textContent = "Copy failed in this browser context; select script text manually.";
    }}
    document.body.removeChild(ta);
  }}

  modeReposBtn.addEventListener("click", () => {{
    if (mode === "repos") return;
    mode = "repos";
    activeId = PROOF_REPOS[0].id;
    filterInput.value = "";
    resetTimer(true);
    renderAll();
  }});

  modeTracksBtn.addEventListener("click", () => {{
    if (mode === "tracks") return;
    mode = "tracks";
    activeId = CAREER_TRACKS[0].id;
    filterInput.value = "";
    resetTimer(true);
    renderAll();
  }});

  trackSubfilter.querySelectorAll(".subfilter-btn").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      trackGroup = btn.getAttribute("data-group") || "all";
      trackSubfilter.querySelectorAll(".subfilter-btn").forEach((b) => {{
        b.classList.toggle("active", b === btn);
      }});
      renderSidebar();
    }});
  }});

  filterInput.addEventListener("input", renderSidebar);
  startPauseBtn.addEventListener("click", toggleStartPause);
  resetBtn.addEventListener("click", () => resetTimer(false));
  copyScriptBtn.addEventListener("click", copyCurrentScript);

  document.querySelectorAll("[data-size]").forEach((btn) => {{
    btn.addEventListener("click", () => {{
      fontSizeClass = btn.getAttribute("data-size") || "size-md";
      document.querySelectorAll("[data-size]").forEach((b) => {{
        b.classList.toggle("active-size", b === btn);
      }});
      scriptStage.className = "script-stage " + fontSizeClass;
    }});
  }});

  expandAllBtn.addEventListener("click", () => {{
    qaList.querySelectorAll("details.qa-item").forEach((d) => {{ d.open = true; }});
  }});

  collapseAllBtn.addEventListener("click", () => {{
    qaList.querySelectorAll("details.qa-item").forEach((d) => {{ d.open = false; }});
  }});

  document.addEventListener("keydown", (e) => {{
    const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : "";
    if (tag === "input" || tag === "textarea" || tag === "select") return;
    if (e.code === "Space") {{
      e.preventDefault();
      toggleStartPause();
    }} else if (e.key === "r" || e.key === "R") {{
      resetTimer(false);
    }}
  }});

  // Support deep linking via ?mode=tracks&id=JF06 or ?track=JF06 or ?repo=ai-platform-mesh
  const params = new URLSearchParams(window.location.search);
  const qTrack = params.get("track");
  const qRepo = params.get("repo");
  const qMode = params.get("mode");
  const qId = params.get("id");
  if (qTrack && CAREER_TRACKS.some((t) => t.id.toLowerCase() === qTrack.toLowerCase())) {{
    mode = "tracks";
    activeId = CAREER_TRACKS.find((t) => t.id.toLowerCase() === qTrack.toLowerCase()).id;
  }} else if (qRepo && PROOF_REPOS.some((r) => r.id.toLowerCase() === qRepo.toLowerCase())) {{
    mode = "repos";
    activeId = PROOF_REPOS.find((r) => r.id.toLowerCase() === qRepo.toLowerCase()).id;
  }} else if (qMode === "tracks") {{
    mode = "tracks";
    activeId = (qId && CAREER_TRACKS.some((t) => t.id === qId)) ? qId : CAREER_TRACKS[0].id;
  }} else if (qMode === "repos" && qId && PROOF_REPOS.some((r) => r.id === qId)) {{
    mode = "repos";
    activeId = qId;
  }}

  renderAll();
}})();
</script>
</body>
</html>
"""


def main() -> int:
    payload_errors = validate_payload()
    if payload_errors:
        for err in payload_errors:
            print(f"[FAIL] Payload: {err}", file=sys.stderr)
        return 1

    html_text = render_html()
    html_errors = validate_rendered_html(html_text)
    if html_errors:
        for err in html_errors:
            print(f"[FAIL] HTML: {err}", file=sys.stderr)
        return 1

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(html_text)

    print(
        f"[OK] Wrote {OUT_PATH.relative_to(REPO_ROOT)}: "
        f"{len(PROOF_REPOS_PITCHES)} proof repos, {len(TRACK_PITCHES)} career tracks, "
        f"{len(html_text.encode('utf-8')):,} bytes (zero-CDN, zero-green, LF-only)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
