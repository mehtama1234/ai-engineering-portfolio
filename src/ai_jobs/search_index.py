"""Deterministic Site-Wide Search Index Generator & Verifier.

Indexes all 8 authoritative portfolio catalogs into ``site/assets/search-index.json``:
  1. 50 production Python packages (``factory/manifest.json``)
  2. 10 full-lifecycle plain-language chapters (``factory/manifest.json`` + optional ``content/chapters/chXX/chapter.json``)
  3. 10 broken-system production debugging labs (``labs/grade.py``)
  4. 9 flagship deployable products (``scripts/product_pages.py``)
  5. 8 P1 Incident War-Room drills (``src/ai_jobs/war_room.py``)
  6. 6 Staff AI System Design Studio challenges (``src/ai_jobs/design_studio.py``)
  7. 5 Multi-Agent DAG workflows (``src/ai_jobs/agent_debugger.py``)
  8. 32 interactive & editorial hub pages (including ``roofline.html``, ``rollout-lab.html``, ``quickstart.html``)

Zero external dependencies (Python 3.10+ stdlib only). Timestamp-free deterministic
output with canonical SHA-256 integrity hash (``index_sha256``).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

SEARCH_INDEX_PATH = REPO_ROOT / "site/assets/search-index.json"
SCHEMA_VERSION = "1.0.0"
CONTRACT = "ai-portfolio.search-index.v1"

EXPECTED_COUNTS: dict[str, int] = {
    "packages": 50,
    "chapters": 10,
    "labs": 10,
    "products": 9,
    "war_room": 8,
    "design_studio": 6,
    "agent_dags": 5,
    "pages": 59,
}

CATEGORY_TO_COUNT_KEY: dict[str, str] = {
    "package": "packages",
    "chapter": "chapters",
    "lab": "labs",
    "product": "products",
    "war_room": "war_room",
    "design_studio": "design_studio",
    "agent_dag": "agent_dags",
    "page": "pages",
}

HUB_PAGES: tuple[dict[str, Any], ...] = (
    # Primary & Interactive Studios (23)
    {
        "id": "index",
        "title": "Start — AI Jobs · Sense to Silicon",
        "subtitle": "Portfolio Home & Executive Overview",
        "summary": "Two-stream AI engineering platform: 50 zero-dependency packages, 10 plain-language chapters, 9 flagship products, and verified live receipts.",
        "href": "index.html",
        "tags": ["home", "start", "overview", "portfolio", "sense to silicon"],
    },
    {
        "id": "studio",
        "title": "Signal Desk v0.4 Studio — Interactive Workspace",
        "subtitle": "React + TypeScript Evidence Atlas, CnUnit Course Reader, Flow Control Plane & Systems Lab Bench",
        "summary": "Zero-CDN Signal Desk v0.4.0 Studio unifying the North Star Evidence Atlas, 10 interactive CnUnit chapters with live toys, 6-hop Flow Control Plane, 8-tab Systems Lab Bench, 50-package Bento gallery, P1 War-Room, and verifiable Proof Studio.",
        "href": "studio/index.html",
        "tags": ["studio", "signal desk", "atlas", "course", "flow", "labs", "bento", "war-room", "proof"],
    },
    {
        "id": "flagships",
        "title": "Playbook Flagships & 10-for-10 Ecosystem Explorer",
        "subtitle": "4-Step Live Platform Mesh Showcase & 10 Standalone Domain Repositories",
        "summary": "Plain-English flagship landing page showcasing the live six-service ai-platform-mesh screenshots, 10-for-10 hiring-market repository explorer, verified receipts, and honest scope boundaries.",
        "href": "flagships.html",
        "tags": ["flagships", "ecosystem", "mesh", "10-for-10", "showcase", "playbook"],
    },
    {
        "id": "deck",
        "title": "12-Slide Interactive Architecture & Proof Deck",
        "subtitle": "16:9 Archival Pitch Deck with Keyboard Navigation, Speaker Notes & PDF Export",
        "summary": "Twelve-slide interactive ink-and-paper presentation covering the 3,341-posting market signal, 5-gate cutaway architecture, TrustPlane, VeriCite, InferLens, Clinical Audit, DataForge, and honest scope boundaries.",
        "href": "deck.html",
        "tags": ["deck", "slides", "pitch", "presentation", "pdf", "architecture"],
    },
    {
        "id": "one-pager",
        "title": "1-Page Executive & Hiring Tear-Sheet",
        "subtitle": "Printable US-Letter Summary Across All 7 Core Repositories",
        "summary": "Single-page US-Letter executive brief summarizing the 30-second pitch, 5-gate architecture strip, verified test counts across 7 repositories, 10-for-10 ecosystem map, and honest scope boundaries.",
        "href": "one-pager.html",
        "tags": ["one-pager", "executive", "brief", "tear-sheet", "pdf", "hiring"],
    },
    {
        "id": "control-plane",
        "title": "Unified Production AI Control Plane",
        "subtitle": "6-Hop Security, Routing, Grounding & Governance Studio",
        "summary": "Interactive 6-hop AI control plane combining TrustPlane, InferLens, AgentBox, VeriCite, Gatekeeper, and PilotPulse with W3C tracing.",
        "href": "control-plane.html",
        "tags": ["control plane", "6-hop", "gateway", "firewall", "tracing", "chaos"],
    },
    {
        "id": "redteam",
        "title": "Adversarial Red-Team & Attack-Mutation Lab",
        "subtitle": "40-Probe OWASP LLM Security Campaign & Mutator",
        "summary": "Deterministic 40-probe adversarial campaign across 8 OWASP LLM attack families with before/after ASR heatmap and custom payload mutator.",
        "href": "redteam.html",
        "tags": ["redteam", "security", "owasp", "prompt injection", "asr", "jailbreak"],
    },
    {
        "id": "agent-debugger",
        "title": "Multi-Agent DAG Time-Machine & Fork-Replay",
        "subtitle": "Checkpointed State Snapshots & Policy Mutation Diff",
        "summary": "Inspect 5 multi-agent DAG workflows node-by-node, scrub checkpoints, fork-and-replay with mutated policies, and diff cost/latency outcomes.",
        "href": "agent-debugger.html",
        "tags": ["agents", "dag", "debugger", "time-machine", "fork-replay", "checkpoints"],
    },
    {
        "id": "briefings",
        "title": "Role-Tailored Hiring Briefings & Proof-Pack",
        "subtitle": "5 Executive Dossiers Linked to Signed Receipts",
        "summary": "Curated 3-minute dossiers for CTO, Staff Infra, AI Security, Applied AI Leads, and Recruiters with live SHA-256 receipt citations.",
        "href": "briefings.html",
        "tags": ["briefings", "hiring", "executive", "dossier", "cto", "recruiter", "proof pack"],
    },
    {
        "id": "arena",
        "title": "Head-to-Head Model & Defense Arena",
        "subtitle": "Pareto Cost-per-Safe-Completion Observatory",
        "summary": "Compare 4 defense and cost profiles with Wilson 95% confidence intervals, p95 latency, Pareto dominance, and head-to-head failure diffs.",
        "href": "arena.html",
        "tags": ["arena", "pareto", "benchmark", "defense", "cost", "safety"],
    },
    {
        "id": "design-studio",
        "title": "Staff AI System Design Simulator",
        "subtitle": "6 Principal-Level Physics & Economics Challenges",
        "summary": "Interactive architecture simulator computing VRAM/KV-cache ceilings, p50/p99 queueing latency, GPU count, unit economics, and SLA pass/fail.",
        "href": "design-studio.html",
        "tags": ["system design", "staff", "principal", "kv-cache", "vram", "sla", "simulator"],
    },
    {
        "id": "compliance",
        "title": "NIST / OWASP / EU AI Act Compliance Pack",
        "subtitle": "Cryptographically Linked Governance Control Matrix",
        "summary": "Filterable compliance mapping tying Control Plane hops, TrustPlane, AgentBox, VeriCite, and Gatekeeper directly to signed passing receipts.",
        "href": "compliance.html",
        "tags": ["compliance", "nist", "owasp", "eu ai act", "governance", "audit"],
    },
    {
        "id": "war-room",
        "title": "P1 Incident War-Room Flight Simulator",
        "subtitle": "8 SEV-1/SEV-2 Production AI Incident Drills",
        "summary": "Diagnose correlated W3C traces, apply JSON policy/config patches, and pass live canary validation across all 6 Control Plane hops.",
        "href": "war-room.html",
        "tags": ["war room", "incident", "sev-1", "p1", "on-call", "sre", "remediation"],
    },
    {
        "id": "career-os",
        "title": "Career OS & Role-to-Proof Gap Engine",
        "subtitle": "Job Description Skill Gap Matrix & 14-Day Sprint Plan",
        "summary": "Paste any AI Engineer job description to score skill gaps against the 389-company corpus and generate a 14-day lab and War-Room sprint.",
        "href": "career-os.html",
        "tags": ["career", "ats", "job description", "gap engine", "resume", "sprint"],
    },
    {
        "id": "lab-studio",
        "title": "Interactive In-Browser Python Lab Grader Studio",
        "subtitle": "10 Broken-System Production Debugging Labs",
        "summary": "Edit and grade all 10 broken-system debugging labs covering evals, RAG, agents, serving, post-training, safety, ROI, clinical, and robotics.",
        "href": "lab-studio.html",
        "tags": ["labs", "debugging", "python", "grader", "hands-on", "studio"],
    },
    {
        "id": "products",
        "title": "9 Flagship Deployable Products Hub",
        "subtitle": "Interactive Demos for Gatekeeper through LoopCraft",
        "summary": "Explore and run all 9 deployable AI engineering products wrapping the 50 zero-dependency packages with live and static scenario baselines.",
        "href": "products.html",
        "tags": ["products", "gatekeeper", "vericite", "agentbox", "inferlens", "trustplane"],
    },
    {
        "id": "sandbox",
        "title": "Interactive Package & Scenario Sandbox",
        "subtitle": "Browser Execution Playground for Core Primitives",
        "summary": "Run deterministic experiments across evaluation gates, retrieval provenance, KV-cache math, and policy checks directly in the browser.",
        "href": "sandbox.html",
        "tags": ["sandbox", "playground", "interactive", "demo"],
    },
    {
        "id": "leaderboard",
        "title": "Empirical AI Reliability Leaderboard",
        "subtitle": "9-Probe BYOK Benchmark & Signed Run Receipts",
        "summary": "Compare measured reliability pass rates, Wilson 95% CIs, and p50/p95 latency across local Control Plane and BYOK model receipts.",
        "href": "leaderboard.html",
        "tags": ["leaderboard", "benchmark", "byok", "empirical", "wilson", "receipts"],
    },
    {
        "id": "passport",
        "title": "Fork-and-Prove Skill Passport",
        "subtitle": "Merkle-Rooted Cryptographic Proof of Engineering",
        "summary": "Inspect the 11-leaf Merkle tree attesting 10/10 labs, 50/50 package benchmarks, 9/9 products, 10/10 chaos scenarios, and 8/8 War-Room drills.",
        "href": "passport.html",
        "tags": ["passport", "merkle", "proof", "badge", "attestation", "verification"],
    },
    {
        "id": "workbench",
        "title": "Local Engineering Workbench",
        "subtitle": "Interactive API & Pipeline Inspector",
        "summary": "Unified local workbench for running live control-plane requests, inspecting package outputs, and verifying repository health.",
        "href": "workbench.html",
        "tags": ["workbench", "local", "api", "inspector", "server"],
    },
    {
        "id": "interview",
        "title": "Staff & Principal AI Interview Prep Hub",
        "subtitle": "Scenario Drills, System Tradeoffs & Rubric Anchors",
        "summary": "Structured interview preparation grounded in real hiring demand, failure modes, and verifiable code artifacts across 10 AI roles.",
        "href": "interview.html",
        "tags": ["interview", "prep", "rubric", "staff", "questions"],
    },
    {
        "id": "packages",
        "title": "50 Zero-Dependency Python Packages Catalog",
        "subtitle": "Filterable Index of All 50 Production Libraries",
        "summary": "Browse all 50 stdlib-only Python packages grouped by chapter, hiring profile, and theme with benchmark status and acceptance commands.",
        "href": "packages.html",
        "tags": ["packages", "catalog", "python", "stdlib", "libraries"],
    },
    {
        "id": "pulse",
        "title": "AI Hiring Market Pulse",
        "subtitle": "3,341 Deduplicated Postings Across 389 Companies",
        "summary": "Empirical market intelligence tracking skill frequencies, company clusters, and theme velocity across the canonical hiring corpus.",
        "href": "pulse.html",
        "tags": ["pulse", "market", "hiring", "jobs", "postings", "trends"],
    },
    {
        "id": "architecture",
        "title": "Platform System Architecture",
        "subtitle": "Two-Stream Sense-to-Silicon Topology & Contracts",
        "summary": "Architectural blueprint showing how the 50 packages, 9 products, 6-hop control plane, and deterministic CI gates compose together.",
        "href": "architecture.html",
        "tags": ["architecture", "topology", "system", "diagram", "contracts"],
    },
    {
        "id": "ledger",
        "title": "Cryptographic Audit & Verification Ledger",
        "subtitle": "SHA-256 Receipts, Manifest Hashes & Integrity Checks",
        "summary": "Complete provenance ledger indexing every signed receipt, benchmark run, and build artifact with reproducible verification commands.",
        "href": "ledger.html",
        "tags": ["ledger", "audit", "sha256", "provenance", "integrity"],
    },
    {
        "id": "themes",
        "title": "15 Controlled AI Engineering Themes",
        "subtitle": "Market Taxonomy Mapping Hiring Demand to Code",
        "summary": "Explore all 15 controlled themes spanning evaluation, retrieval, agents, inference, security, clinical, robotics, and domain AI.",
        "href": "themes.html",
        "tags": ["themes", "taxonomy", "domains", "clusters"],
    },
    # Editorial & Deep Reads (7)
    {
        "id": "bridge",
        "title": "Market-to-Mechanism Bridge",
        "subtitle": "Connecting Hiring Demand Signals to First-Principles Code",
        "summary": "Explains how 3,341 real job postings map directly to the 10 chapters, 50 packages, and 9 deployable products without filler.",
        "href": "bridge.html",
        "tags": ["bridge", "editorial", "first-principles", "mapping"],
    },
    {
        "id": "deep-reads",
        "title": "Deep Technical Reads Index",
        "subtitle": "Long-Form First-Principles Engineering Monographs",
        "summary": "Curated index of deep technical essays on KV-cache memory physics, release eval gates, workflow ROI math, and live HTTP labs.",
        "href": "deep-reads.html",
        "tags": ["deep reads", "essays", "monographs", "technical writing"],
    },
    {
        "id": "deep-kv-cache-math",
        "title": "Deep Read: KV-Cache Math & Memory Bandwidth Physics",
        "subtitle": "Why 70B Serving Hits HBM Ceilings Before Compute",
        "summary": "First-principles derivation of KV-cache byte footprints, GQA savings, FP8/INT4 quantization, and batching SLO cliffs.",
        "href": "deep-kv-cache-math.html",
        "tags": ["kv-cache", "hbm", "memory", "gqa", "inference", "math"],
    },
    {
        "id": "deep-eval-gates",
        "title": "Deep Read: Release Eval Gates & Judge Calibration",
        "subtitle": "Preventing Silent Safety Regressions in CI/CD",
        "summary": "How locked holdouts, slice-level blocking, and Cohen's kappa judge calibration stop broken prompt updates before production.",
        "href": "deep-eval-gates.html",
        "tags": ["eval gates", "holdout", "kappa", "calibration", "ci/cd"],
    },
    {
        "id": "deep-workflow-roi",
        "title": "Deep Read: AI Workflow ROI & Rework Break-Even Math",
        "subtitle": "NPV, Human Review Overhead & Canary Economics",
        "summary": "Quantitative model for when an AI workflow actually saves money after accounting for verification time, rework, and tail errors.",
        "href": "deep-workflow-roi.html",
        "tags": ["roi", "npv", "rework", "economics", "product"],
    },
    {
        "id": "deep-live-http-lab",
        "title": "Deep Read: Live HTTP Control Plane Lab",
        "subtitle": "End-to-End W3C Tracing & Circuit Breaker Verification",
        "summary": "Walkthrough of live HTTP fault injection, circuit breaker failover, MCP permission enforcement, and signed telemetry receipts.",
        "href": "deep-live-http-lab.html",
        "tags": ["http", "live lab", "w3c", "tracing", "circuit breaker"],
    },
    {
        "id": "showcase",
        "title": "Engineering Showcase & Highlights",
        "subtitle": "Visual Tour of Flagship Capabilities & Proof Artifacts",
        "summary": "High-signal walkthrough of the portfolio's verified systems, interactive labs, and reproducible engineering benchmarks.",
        "href": "showcase.html",
        "tags": ["showcase", "highlights", "tour", "demo"],
    },
    # New v4 Interactive Hub Pages (3)
    {
        "id": "roofline",
        "title": "GPU Roofline & Diurnal Autoscaling Simulator",
        "subtitle": "6 Accelerators · FP16/FP8/INT4 · 24h Traffic Cost Curves",
        "summary": "Hardware-to-cloud inference simulator across H100, H200, B200, A100, L40S, and M3 Ultra computing arithmetic intensity, TTFT/ITL, KV-cache limits, and diurnal autoscaling.",
        "href": "roofline.html",
        "tags": ["roofline", "gpu", "h100", "h200", "b200", "autoscaling", "diurnal", "ttft", "itl"],
    },
    {
        "id": "rollout-lab",
        "title": "Release Regression Ledger & Canary Rollout Lab",
        "subtitle": "12-Release Eval Ledger · Welch t-Test Progressive Canary",
        "summary": "Longitudinal 12-release evaluation ledger (v1.0–v2.1) with progressive 1%→5%→25%→100% Welch t-test canary auto-promote and auto-rollback guardrails.",
        "href": "rollout-lab.html",
        "tags": ["rollout", "canary", "regression", "welch", "t-test", "release", "ledger"],
    },
    {
        "id": "quickstart",
        "title": "Quickstart & Self-Host Hub",
        "subtitle": "1-Click Docker Compose · ai-portfolio CLI · BYOK Bench · Skill Passport",
        "summary": "Copy-paste guide to self-host via Docker Compose, run all 9 ai-portfolio CLI commands, execute BYOK empirical benchmarks, and mint a Fork-and-Prove Skill Passport.",
        "href": "quickstart.html",
        "tags": ["quickstart", "self-host", "docker", "compose", "cli", "byok", "passport", "fork"],
    },
    # New v5 Interactive Hub Pages (3)
    {
        "id": "posttrain-lab",
        "title": "Post-Training, LoRA/QLoRA & DPO/GRPO Alignment Lab",
        "subtitle": "7B/32B/70B · SFT/LoRA/QLoRA/DPO/GRPO · VRAM & KL Drift",
        "summary": "Deterministic fine-tuning and RL alignment simulator modeling trainable parameters, FP32 vs 8-bit paged AdamW VRAM, activation checkpointing, KL reward-hacking drift, and GPU-hour cost.",
        "href": "posttrain-lab.html",
        "tags": ["posttrain", "lora", "qlora", "sft", "dpo", "grpo", "alignment", "vram", "kl"],
    },
    {
        "id": "rag-lab",
        "title": "Hybrid RAG Retrieval, Chunking & Reranker Diagnostics Lab",
        "subtitle": "24-Query Benchmark · BM25 · Dense · Hybrid RRF · Cross-Encoder",
        "summary": "Deterministic hybrid RAG retrieval benchmark and live query chunk-score inspector comparing BM25, Dense, Hybrid RRF, and Cross-Encoder Reranker across chunk size, overlap, and top-k.",
        "href": "rag-lab.html",
        "tags": ["rag", "retrieval", "bm25", "dense", "rrf", "reranker", "chunking", "ndcg", "mrr"],
    },
    {
        "id": "voice-lab",
        "title": "Real-Time Voice & Multimodal Turn-Taking Latency Lab",
        "subtitle": "5 Network Profiles · Mouth-to-Ear < 500ms · Barge-In & $/hr",
        "summary": "Deterministic voice-to-voice turn-taking latency simulator modeling VAD, streaming ASR, LLM TTFT, sentence-chunked TTS, WebRTC jitter, barge-in cancellation, and $/hour voice economics.",
        "href": "voice-lab.html",
        "tags": ["voice", "multimodal", "vad", "asr", "tts", "webrtc", "barge-in", "latency", "turn-taking"],
    },
    # New v6 Flagship Synthesis & Productization Pages (3)
    {
        "id": "command-center",
        "title": "Live Telemetry Command Center",
        "subtitle": "22 Signed Receipts · Merkle Root · Sense-to-Silicon System Map",
        "summary": "Aggregates and cryptographically verifies all 22 signed platform receipts into a SHA-256 Merkle-rooted snapshot with an interactive 5-layer Sense-to-Silicon System Map SVG.",
        "href": "command-center.html",
        "tags": ["command-center", "telemetry", "merkle", "receipts", "verification", "system-map", "health"],
    },
    {
        "id": "certification",
        "title": "Staff AI Engineering Practical Capstone Exam",
        "subtitle": "Timed 12-Challenge Exam · 6 Domains · Web Crypto SHA-256 Transcript",
        "summary": "Timed 12-challenge practical Staff AI Engineering capstone spanning Serving Roofline, Hybrid RAG, Post-Training/KL, Red-Team Defense, P1 Incident Patching, and Canary Rollout Statistics.",
        "href": "certification.html",
        "tags": ["certification", "capstone", "exam", "staff", "transcript", "scorecard", "grading"],
    },
    {
        "id": "interview-sim",
        "title": "Adaptive Staff AI Interview Loop Simulator",
        "subtitle": "4 Rounds · 12 Scenarios · Rubric Grading & Remediation Plan",
        "summary": "Deterministic 4-round Staff/Principal AI Engineering interview loop covering Serving/RAG/Edge Architecture Defense, Multi-Hop Incident Triage, Security/MCP/HIPAA Governance, and FinOps/Canary Rollout with rubric grading and direct chapter/lab remediation links.",
        "href": "interview-sim.html",
        "tags": ["interview", "interview-sim", "staff", "principal", "rubric", "remediation", "career", "architecture"],
    },
    {
        "id": "api-docs",
        "title": "API Explorer & Embeddable Profile Cards",
        "subtitle": "OpenAPI 3.1.0 · 51 Live Routes · Try-It Console · Light/Dark SVG Cards",
        "summary": "Zero-CDN interactive Swagger-style OpenAPI 3.1 API Explorer covering all 51 Workbench and Control Plane routes with Try-It execution, POSIX-safe cURL copy, and embeddable light/dark SVG profile cards.",
        "href": "api-docs.html",
        "tags": ["api", "openapi", "swagger", "explorer", "endpoints", "profile-card", "svg", "embed"],
    },
    # New v7 Distributed Training, Agent Memory & FinOps Labs (3)
    {
        "id": "cluster-lab",
        "title": "3D Distributed Training & Cluster Goodput Simulator",
        "subtitle": "DP/TP/PP/EP · FSDP/ZeRO-3 · 64..4,096 GPUs · MFU & Goodput",
        "summary": "Deterministic 3D parallelism and GPU cluster failure-recovery simulator modeling 70B/405B dense and MoE training across H100 SXM and B200 fleets with NVLink/InfiniBand bandwidth, checkpoint cadence, MTBF, MFU, effective goodput, and run cost.",
        "href": "cluster-lab.html",
        "tags": ["cluster", "distributed", "training", "fsdp", "zero3", "mfu", "goodput", "h100", "b200", "nvlink", "mtbf"],
    },
    {
        "id": "memory-lab",
        "title": "Long-Horizon Agent Memory & Context-Compaction Lab",
        "subtitle": "50-Turn Benchmark · 4 Architectures · Needle Recall & Prefix Cache",
        "summary": "Deterministic 50-turn multi-session agent memory benchmark comparing Raw Append, Sliding Window, Rolling Summary, and Hierarchical Episodic+Semantic Compaction across Early/Mid/Late needle recall, context drift, prefix cache hit rate, and token cost.",
        "href": "memory-lab.html",
        "tags": ["memory", "agent", "compaction", "context", "recall", "lost-in-the-middle", "prefix-cache", "drift"],
    },
    {
        "id": "finops-lab",
        "title": "Enterprise AI FinOps, API-vs-GPU Break-Even & Carbon Ledger",
        "subtitle": "12-Month Forecast · API vs GPU vs Hybrid · Gross Margin & gCO2e",
        "summary": "Deterministic 12-month enterprise AI FinOps and energy/carbon forecaster comparing API, Reserved Self-Hosted GPU, and Hybrid Model-Cascading across 4 workloads and US/EU grids with break-even QPS, gross-margin impact, semantic-cache savings, and kWh/gCO2e.",
        "href": "finops-lab.html",
        "tags": ["finops", "cost", "break-even", "gpu", "hybrid", "carbon", "energy", "margin", "cache", "cascading"],
    },
    # Next Frontier Technical Labs (3)
    {
        "id": "data-curation-lab",
        "title": "Synthetic Data, Deduplication & Distillation Collapse Lab",
        "subtitle": "MinHash/SimHash Dedup · Toxicity/PII Funnel · Gen 1..8 Model Collapse",
        "summary": "Deterministic data-curation and synthetic-collapse simulator modeling MinHash/SimHash deduplication ratios, toxicity/PII filtering yield, 70B-to-8B/3B distillation scaling laws, and recursive model-collapse perplexity curves across generations 1..8.",
        "href": "data-curation-lab.html",
        "tags": ["data-curation", "synthetic", "deduplication", "minhash", "simhash", "distillation", "model-collapse", "pii", "toxicity"],
    },
    {
        "id": "edge-quant-lab",
        "title": "On-Device Quantization & Edge NPU Deployment Lab",
        "subtitle": "FP16..Q2_K · 5 Edge Targets · RAM+KV Footprint, Tok/s & Thermal Verdict",
        "summary": "Deterministic edge quantization and NPU deployment simulator comparing FP16, INT8/Q8_0, AWQ-INT4, GPTQ-INT4, GGUF Q4_K_M, and Q2_K across Apple M4 Max, iPhone 16 Pro, Jetson Orin Nano, Snapdragon X Elite, and Raspberry Pi 5 for 1B..14B models.",
        "href": "edge-quant-lab.html",
        "tags": ["quantization", "edge", "npu", "gguf", "awq", "gptq", "int4", "int8", "on-device", "battery", "thermal", "oom"],
    },
    {
        "id": "ann-index-lab",
        "title": "Vector DB & ANN Index Internals Lab",
        "subtitle": "Flat · HNSW · IVF-PQ · DiskANN · 1M..100M Vectors & Filter Selectivity",
        "summary": "Deterministic ANN index internals simulator comparing Flat Brute-Force, HNSW, IVF-PQ, and DiskANN/Vamana across 1M..100M 1536-d vectors with Recall@10, QPS, p95 latency, RAM/SSD footprint, and pre-filter vs post-filter selectivity collapse.",
        "href": "ann-index-lab.html",
        "tags": ["vector-db", "ann", "hnsw", "ivf-pq", "diskann", "vamana", "recall", "qps", "selectivity", "filtering", "embeddings"],
    },
    # v9 Systems Frontier Labs (3)
    {
        "id": "specdecode-lab",
        "title": "Speculative Decoding, KV-Cache Compression & Constrained Grammar Lab",
        "subtitle": "Draft-Target · Medusa · EAGLE · H2O KV Eviction · JSON/CFG FSM Masks",
        "summary": "Deterministic speculative decoding and constrained grammar simulator comparing autoregressive baseline, draft-target, Medusa, EAGLE, and H2O KV eviction across 8B..405B models with exact acceptance-rate speedup, batch crossover, KV HBM savings, and zero-violation FSM bitmask overhead.",
        "href": "specdecode-lab.html",
        "tags": ["speculative-decoding", "medusa", "eagle", "kv-cache", "h2o", "grammar", "fsm", "json-schema", "latency", "throughput"],
    },
    {
        "id": "multiregion-lab",
        "title": "Multi-Region Active-Active AI Routing, Prefix-Cache Affinity & Fairness Lab",
        "subtitle": "5 Global GPU Regions · Prefix-Cache Hit Rate · DRF Fairness · EU Sovereignty",
        "summary": "Deterministic global AI traffic router comparing Nearest-Geo, Round-Robin, Prefix-Cache Affinity, Latency-SLO Hedged, and DRF Tenant-Fair Affinity across 5 GPU regions under brownouts, EU GDPR residency locks, and whale bursts.",
        "href": "multiregion-lab.html",
        "tags": ["multi-region", "routing", "prefix-cache", "affinity", "fairness", "drf", "jain", "gdpr", "sovereignty", "failover", "ttft"],
    },
    {
        "id": "toolbench-lab",
        "title": "Agentic Tool-Use Pass^k Reliability, Schema Fuzzing & Verifiable-Reward Lab",
        "subtitle": "pass@k vs pass^k · Schema Drift Fuzzing · Idempotency & Verifiable Rewards",
        "summary": "Deterministic agentic tool-use reliability simulator comparing zero-shot, stderr-retry, strict-schema FSM, idempotent sandbox verification, and verifiable-reward RL policies across 5 production workflows with pass@k vs pass^k divergence and duplicate side-effect risk.",
        "href": "toolbench-lab.html",
        "tags": ["tool-use", "pass-k", "tau-bench", "agents", "schema-fuzzing", "idempotency", "verifiable-rewards", "reliability", "rl"],
    },
    # v10 Systems Frontier Labs (3)
    {
        "id": "kernel-fusion-lab",
        "title": "GPU Kernel Fusion, FlashAttention-3 & PagedAttention Memory-Layout Lab",
        "subtitle": "Naive SDPA vs FA2 · FA3 FP8 Async · PagedAttention KV Fragmentation · RingAttention",
        "summary": "Deterministic GPU attention and memory-layout simulator modeling HBM bytes moved (O(N^2) vs O(N)), arithmetic intensity, TFLOPS/MFU, GQA KV reduction, and PagedAttention block fragmentation across H100, H200, B200, and L40S.",
        "href": "kernel-fusion-lab.html",
        "tags": ["flash-attention", "fa3", "paged-attention", "kernel-fusion", "sram", "hbm", "mfu", "gqa", "ring-attention", "fp8"],
    },
    {
        "id": "privacy-guardrails-lab",
        "title": "AI Safety Guardrails, Constitutional Classifiers & Privacy Budget (DP-SGD) Lab",
        "subtitle": "Constitutional Dual-Verifier · Tiered Guard · DP-SGD Epsilon · HIPAA/PCI/GDPR/ITAR",
        "summary": "Deterministic defense-in-depth safety and privacy simulator comparing regex filters, single judges, tiered fast-slow guards, constitutional dual-verifiers, and DP-SGD + TEE enclaves across 4 regulated domains and 4 threat profiles.",
        "href": "privacy-guardrails-lab.html",
        "tags": ["guardrails", "constitutional", "dp-sgd", "privacy", "pii", "hipaa", "gdpr", "jailbreak", "tee", "enclave"],
    },
    {
        "id": "eval-flywheel-lab",
        "title": "Continuous Eval Flywheel, LLM-as-Judge Calibration & Shadow-Traffic A/B Lab",
        "subtitle": "Cohen's Kappa · Statistical Power (1-beta) · Judge Bias · SPRT Auto-Stop",
        "summary": "Deterministic evaluation and release-gating simulator modeling manual vibe checks, single LLM judges, calibrated pairwise panels, golden rubrics + verifiers, and SPRT shadow A/B testing under verbosity, self-preference, and prompt drift.",
        "href": "eval-flywheel-lab.html",
        "tags": ["evals", "llm-as-judge", "cohen-kappa", "statistical-power", "ab-testing", "sprt", "bias", "calibration", "flywheel"],
    },
    # v11 Systems Frontier Labs (3)
    {
        "id": "moe-routing-lab",
        "title": "Mixture-of-Experts (MoE) Routing, All-to-All Dispatch & Expert Load-Balancing Lab",
        "subtitle": "Top-2 Aux-Loss · Aux-Loss-Free Bias · Expert Choice · DeepSeek Shared+Routed EP",
        "summary": "Deterministic MoE parallelism simulator modeling active/total FLOPs, All-to-All dispatch latency across NVLink5/NVLink4/IB-NDR/RoCE, expert load imbalance, dropped-token rate, and effective MFU across EP 1..64.",
        "href": "moe-routing-lab.html",
        "tags": ["moe", "mixture-of-experts", "all-to-all", "expert-parallel", "load-balancing", "nvlink", "deepseek", "mfu"],
    },
    {
        "id": "testtime-scaling-lab",
        "title": "Test-Time Compute Scaling, Verification Trees & Reasoning Budget Lab",
        "subtitle": "Best-of-N ORM · Majority Vote · PRM Beam Search · Adaptive Budget Forcing (R1)",
        "summary": "Deterministic test-time compute simulator comparing greedy 1-shot, Best-of-N, self-consistency, PRM tree search, and adaptive budget forcing across AIME, SWE-bench, Lean, and ARC with verifier reward-hacking saturation and iso-FLOP frontiers.",
        "href": "testtime-scaling-lab.html",
        "tags": ["test-time-compute", "reasoning", "prm", "orm", "best-of-n", "beam-search", "budget-forcing", "r1", "o1"],
    },
    {
        "id": "multimodal-vlm-lab",
        "title": "Multimodal Vision-Language Tokenization, Dynamic Resolution & Video-Stream Serving Lab",
        "subtitle": "Fixed ViT · AnyRes Tiled · Dynamic RoPE (Qwen2-VL) · Perceiver · Temporal Video Pooling",
        "summary": "Deterministic multimodal VLM serving simulator modeling visual patch counts, token merging, ViT encoder vs LLM prefill TTFT, visual KV-cache HBM footprint, OCR/detail retention, and 30fps video throughput across H100/L40S/A100/Orin.",
        "href": "multimodal-vlm-lab.html",
        "tags": ["multimodal", "vlm", "vision", "ocr", "video", "vit", "anyres", "qwen2-vl", "perceiver", "kv-cache"],
    },
    {
        "id": "tour",
        "title": "3-Minute Guided Tour",
        "subtitle": "Interactive 5-Step Walkthrough · Telemetry to Skill Passport",
        "summary": "Interactive 5-step guided tour walking through Live Telemetry Command Center, 6-Hop Control Plane & Chaos Game-Day, P1 Incident War-Room, GPU Roofline & Cluster Physics, and Cryptographic Skill Passport & Compliance Pack.",
        "href": "tour.html",
        "tags": ["tour", "walkthrough", "guided", "onboarding", "command-center", "control-plane", "war-room", "roofline", "passport"],
    },
)


def _normalize_keywords(parts: list[str]) -> str:
    cleaned = [p.strip() for p in parts if p and p.strip()]
    return " ".join(cleaned)


def _load_manifest_projects(repo_root: Path) -> list[dict[str, Any]]:
    manifest_path = repo_root / "factory/manifest.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return list(data.get("projects") or [])


def _index_packages(projects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    pkgs = [p for p in projects if p.get("track") == "package"]
    pkgs.sort(key=lambda p: (int(p.get("chapter", 0)), str(p.get("id", ""))))
    for p in pkgs:
        slug = str(p["slug"])
        module = str(p.get("module", slug.replace("-", "_")))
        chapter = int(p.get("chapter", 0))
        theme_id = str(p.get("theme_id", ""))
        profile = str(p.get("profile", ""))
        summary = str(p.get("summary", ""))
        owned_path = str(p.get("owned_path", f"packages/{slug}"))
        tags = [slug, module, theme_id, f"ch{chapter:02d}", owned_path]
        subtitle = f"Ch {chapter:02d} · {profile}"
        items.append(
            {
                "id": f"pkg:{slug}",
                "category": "package",
                "category_label": "Package",
                "title": slug,
                "subtitle": subtitle,
                "summary": summary,
                "href": "packages.html",
                "tags": tags,
                "keywords": _normalize_keywords([slug, module, theme_id, profile, summary, owned_path]),
            }
        )
    return items


def _index_chapters(projects: list[dict[str, Any]], repo_root: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    chapters = [p for p in projects if p.get("track") == "chapter"]
    chapters.sort(key=lambda c: int(c.get("chapter", 0)))
    for c in chapters:
        ch_num = int(c["chapter"])
        slug = str(c.get("slug", f"ch{ch_num:02d}"))
        title = str(c.get("title", slug))
        profile = str(c.get("profile", ""))
        theme_id = str(c.get("theme_id", ""))
        question = str(c.get("question", ""))
        summary = str(c.get("summary", ""))
        linked_pkgs: list[str] = []
        ch_json_path = repo_root / f"content/chapters/ch{ch_num:02d}/chapter.json"
        if ch_json_path.exists():
            try:
                ch_data = json.loads(ch_json_path.read_text(encoding="utf-8"))
                linked_pkgs = [str(x) for x in (ch_data.get("linked_packages") or [])]
                if not question and ch_data.get("question"):
                    question = str(ch_data["question"])
            except (OSError, json.JSONDecodeError):
                pass
        tags = [f"ch{ch_num:02d}", f"chapter-{ch_num:02d}", theme_id, slug, *linked_pkgs]
        subtitle = f"Chapter {ch_num:02d} · {profile}"
        items.append(
            {
                "id": f"ch:{ch_num:02d}",
                "category": "chapter",
                "category_label": "Chapter",
                "title": f"Ch {ch_num:02d}: {title}",
                "subtitle": subtitle,
                "summary": summary or question,
                "href": f"chapter-{ch_num:02d}.html",
                "tags": tags,
                "keywords": _normalize_keywords([title, profile, theme_id, question, summary, *linked_pkgs]),
            }
        )
    return items


def _index_labs() -> list[dict[str, Any]]:
    from labs.grade import LABS

    items: list[dict[str, Any]] = []
    for lab in LABS:
        tags = [lab.lab_id, f"ch{lab.chapter:02d}", *lab.packages]
        items.append(
            {
                "id": f"lab:{lab.lab_id}",
                "category": "lab",
                "category_label": "Lab",
                "title": f"{lab.lab_id.upper()}: {lab.title}",
                "subtitle": f"Ch {lab.chapter:02d} · {lab.profile}",
                "summary": lab.incident,
                "href": "lab-studio.html",
                "tags": tags,
                "keywords": _normalize_keywords([lab.lab_id, lab.title, lab.profile, lab.incident, *lab.packages]),
            }
        )
    return items


def _index_products() -> list[dict[str, Any]]:
    from scripts.product_pages import PRODUCT_SPECS

    items: list[dict[str, Any]] = []
    for spec in PRODUCT_SPECS:
        name = str(spec["name"])
        title = str(spec["title"])
        subtitle_raw = str(spec["subtitle"])
        domain = str(spec["domain"])
        chapter = str(spec["chapter"])
        summary = str(spec["summary"])
        tags = [name, domain, chapter, f"products/{name}"]
        items.append(
            {
                "id": f"prod:{name}",
                "category": "product",
                "category_label": "Product",
                "title": f"{title} — {subtitle_raw}",
                "subtitle": f"{domain} · {chapter}",
                "summary": summary,
                "href": "products.html",
                "tags": tags,
                "keywords": _normalize_keywords([name, title, subtitle_raw, domain, chapter, summary]),
            }
        )
    return items


def _index_war_room() -> list[dict[str, Any]]:
    from ai_jobs.war_room import INCIDENTS

    items: list[dict[str, Any]] = []
    for inc in INCIDENTS:
        inc_id = str(inc["id"])
        severity = str(inc.get("severity", "SEV-1"))
        title = str(inc["title"])
        hop = str(inc.get("affected_hop", ""))
        component = str(inc.get("component", ""))
        summary = str(inc.get("root_cause_note") or inc.get("alert_banner") or "")
        tags = [inc_id, severity, hop, component, "war-room", "incident"]
        items.append(
            {
                "id": f"war:{inc_id.lower()}",
                "category": "war_room",
                "category_label": "War Room",
                "title": f"{inc_id}: {title}",
                "subtitle": f"{severity} · {hop} ({component})",
                "summary": summary,
                "href": "war-room.html",
                "tags": tags,
                "keywords": _normalize_keywords([inc_id, severity, title, hop, component, summary]),
            }
        )
    return items


def _index_design_studio() -> list[dict[str, Any]]:
    from ai_jobs.design_studio import CHALLENGES

    items: list[dict[str, Any]] = []
    for ch in CHALLENGES:
        ch_id = str(ch["id"])
        title = str(ch["title"])
        domain = str(ch.get("domain", ""))
        summary = str(ch.get("scenario_brief", ""))
        tags = [ch_id, domain, "design-studio", "system-design"]
        items.append(
            {
                "id": f"ds:{ch_id.lower()}",
                "category": "design_studio",
                "category_label": "Design Studio",
                "title": f"{ch_id}: {title}",
                "subtitle": f"Staff Design Challenge · {domain}",
                "summary": summary,
                "href": "design-studio.html",
                "tags": tags,
                "keywords": _normalize_keywords([ch_id, title, domain, summary]),
            }
        )
    return items


def _index_agent_dags() -> list[dict[str, Any]]:
    from ai_jobs.agent_debugger import WORKFLOW_SPECS

    items: list[dict[str, Any]] = []
    for wf in WORKFLOW_SPECS:
        wf_id = str(wf["workflow_id"])
        title = str(wf["title"])
        domain = str(wf.get("domain", ""))
        tenant = str(wf.get("tenant", ""))
        summary = str(wf.get("description", ""))
        node_ids = [str(n.get("node_id", "")) for n in (wf.get("nodes") or []) if n.get("node_id")]
        tags = [wf_id, domain, tenant, "agent-dag", *node_ids]
        items.append(
            {
                "id": f"dag:{wf_id}",
                "category": "agent_dag",
                "category_label": "Agent DAG",
                "title": title,
                "subtitle": f"{domain} · {len(node_ids)} nodes ({' → '.join(node_ids)})",
                "summary": summary,
                "href": "agent-debugger.html",
                "tags": tags,
                "keywords": _normalize_keywords([wf_id, title, domain, tenant, summary, *node_ids]),
            }
        )
    return items


def _index_pages() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for page in HUB_PAGES:
        pid = str(page["id"])
        title = str(page["title"])
        subtitle = str(page["subtitle"])
        summary = str(page["summary"])
        href = str(page["href"])
        tags = [str(t) for t in (page.get("tags") or [])]
        items.append(
            {
                "id": f"page:{pid}",
                "category": "page",
                "category_label": "Hub Page",
                "title": title,
                "subtitle": subtitle,
                "summary": summary,
                "href": href,
                "tags": tags,
                "keywords": _normalize_keywords([pid, title, subtitle, summary, href, *tags]),
            }
        )
    return items


def compute_index_sha256(payload: dict[str, Any]) -> str:
    """Compute canonical SHA-256 over the payload excluding ``index_sha256``."""
    body = {k: v for k, v in payload.items() if k != "index_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def build_search_index(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    """Deterministically build the complete 8-category portfolio search index."""
    projects = _load_manifest_projects(repo_root)
    pages = _index_pages()
    products = _index_products()
    chapters = _index_chapters(projects, repo_root)
    labs = _index_labs()
    war_room = _index_war_room()
    design_studio = _index_design_studio()
    agent_dags = _index_agent_dags()
    packages = _index_packages(projects)

    items = [
        *pages,
        *products,
        *chapters,
        *labs,
        *war_room,
        *design_studio,
        *agent_dags,
        *packages,
    ]
    counts = {
        "packages": len(packages),
        "chapters": len(chapters),
        "labs": len(labs),
        "products": len(products),
        "war_room": len(war_room),
        "design_studio": len(design_studio),
        "agent_dags": len(agent_dags),
        "pages": len(pages),
        "total": len(items),
    }
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "contract": CONTRACT,
        "counts": counts,
        "items": items,
    }
    payload["index_sha256"] = compute_index_sha256(payload)
    return payload


def write_search_index(
    out_path: Path = SEARCH_INDEX_PATH,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Build and write ``search-index.json`` deterministically to ``out_path``."""
    payload = build_search_index(repo_root=repo_root)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    out_path.write_text(rendered, encoding="utf-8")
    return payload


def verify_search_index(data: dict[str, Any]) -> tuple[bool, list[str]]:
    """Validate structure, category counts, href hygiene, uniqueness, and SHA-256."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return False, ["search index payload must be a JSON object"]

    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"unexpected schema_version: {data.get('schema_version')!r}")
    if data.get("contract") != CONTRACT:
        errors.append(f"unexpected contract: {data.get('contract')!r}")

    recorded_sha = data.get("index_sha256")
    expected_sha = compute_index_sha256(data)
    if not isinstance(recorded_sha, str) or len(recorded_sha) != 64 or recorded_sha != expected_sha:
        errors.append(f"index_sha256 mismatch: recorded={recorded_sha!r} expected={expected_sha!r}")

    items = data.get("items")
    if not isinstance(items, list) or not items:
        errors.append("items must be a non-empty list")
        return False, errors

    seen_ids: set[str] = set()
    observed_counts: dict[str, int] = {k: 0 for k in EXPECTED_COUNTS}

    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"item[{idx}] is not an object")
            continue
        item_id = str(item.get("id") or "").strip()
        title = str(item.get("title") or "").strip()
        href = str(item.get("href") or "").strip()
        category = str(item.get("category") or "").strip()

        if not item_id:
            errors.append(f"item[{idx}] missing non-empty id")
        elif item_id in seen_ids:
            errors.append(f"duplicate item id: {item_id}")
        else:
            seen_ids.add(item_id)

        if not title:
            errors.append(f"item[{idx}] ({item_id}) missing non-empty title")

        if not href:
            errors.append(f"item[{idx}] ({item_id}) missing non-empty href")
        else:
            if href.startswith(("/", "http://", "https://")):
                errors.append(f"item[{idx}] ({item_id}) non-relative href: {href!r}")
            if "?" in href:
                errors.append(f"item[{idx}] ({item_id}) href must not contain query string: {href!r}")
            if not href.endswith(".html"):
                errors.append(f"item[{idx}] ({item_id}) href must end with .html: {href!r}")
            if ".." in href or not re.fullmatch(r"(?:[A-Za-z0-9_-]+/)?[A-Za-z0-9._-]+\.html", href):
                errors.append(f"item[{idx}] ({item_id}) invalid relative html href: {href!r}")

        count_key = CATEGORY_TO_COUNT_KEY.get(category)
        if count_key is None:
            errors.append(f"item[{idx}] ({item_id}) unknown category: {category!r}")
        else:
            observed_counts[count_key] += 1

    counts = data.get("counts")
    if not isinstance(counts, dict):
        errors.append("counts must be an object")
    else:
        for key, expected_min in EXPECTED_COUNTS.items():
            obs = observed_counts[key]
            rec = counts.get(key)
            if rec != obs:
                errors.append(f"counts[{key!r}]={rec!r} does not match observed={obs}")
            if obs != expected_min:
                errors.append(f"category {key!r} count={obs}, expected={expected_min}")
        expected_total = sum(EXPECTED_COUNTS.values())
        if counts.get("total") != len(items) or len(items) != expected_total:
            errors.append(
                f"total count mismatch: counts.total={counts.get('total')!r}, len(items)={len(items)}, expected={expected_total}"
            )

    return len(errors) == 0, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build or verify the deterministic site-wide Cmd+K search index."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=SEARCH_INDEX_PATH,
        help="Output path for generated search-index.json (default: site/assets/search-index.json)",
    )
    parser.add_argument(
        "--verify",
        type=Path,
        default=None,
        help="Verify an existing search-index.json file instead of writing a new one.",
    )
    args = parser.parse_args(argv)

    if args.verify is not None:
        if not args.verify.exists():
            print(f"FAIL: search index file not found: {args.verify}", file=sys.stderr)
            return 1
        try:
            data = json.loads(args.verify.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"FAIL: unable to parse {args.verify}: {exc}", file=sys.stderr)
            return 1
        ok, errs = verify_search_index(data)
        if not ok:
            print(f"FAIL: {args.verify} failed verification ({len(errs)} error(s)):", file=sys.stderr)
            for err in errs:
                print(f"  - {err}", file=sys.stderr)
            return 1
        c = data["counts"]
        print(
            f"OK: {args.verify} verified ({c['total']} items: "
            f"{c['packages']} packages, {c['chapters']} chapters, {c['labs']} labs, "
            f"{c['products']} products, {c['war_room']} war-room, "
            f"{c['design_studio']} design-studio, {c['agent_dags']} agent-dags, "
            f"{c['pages']} pages; sha256={data['index_sha256'][:16]}...)"
        )
        return 0

    payload = write_search_index(out_path=args.out)
    c = payload["counts"]
    print(
        f"Wrote {args.out} ({c['total']} items; sha256={payload['index_sha256'][:16]}...)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
