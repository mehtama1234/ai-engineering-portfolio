# Executive Hiring Proof Pack

- **Repository**: `mehtama1234/ai-engineering-portfolio`
- **Owner**: `mehtama1234`
- **Generated (UTC)**: `2026-12-07T09:45:32Z`
- **Contract**: `ai-portfolio.hiring-proof-pack.v1` (schema `1.0.0`)
- **Source Receipts Verified**: **6/6**
- **Pack SHA-256**: `5bea2aaf919bd2cf83627bc030eba88397278c1d01ddcf8b6ab6db0e7b8093e9`

## Verified Source Receipt Ledger

| Receipt | Path | Status | Scheme | SHA-256 (prefix) | Summary |
|---|---|---|---|---|---|
| `proof_passport` | `PROOF_PASSPORT.json` | **VERIFIED** | `attestation.claims_sha256+merkle_root` | `7bb2f20346410335` | 10/10 labs, 50/50 packages, 9 products, 60 factory projects |
| `compliance_pack` | `reports/COMPLIANCE_PACK.json` | **VERIFIED** | `attestation.payload_sha256+merkle_root` | `7be63844105d8693` | 16/16 controls passing across 3 frameworks (5/5 backing receipts) |
| `arena_report` | `experiments/results/arena_report.json` | **VERIFIED** | `canonical.receipt_sha256` | `d53d13d190975446` | 5 arena entries across 9 probes (2 Pareto-optimal) |
| `gameday_report` | `experiments/results/gameday_report.json` | **VERIFIED** | `canonical.receipt_sha256` | `691da79994e0f76c` | 10/10 chaos scenarios passed (avg MTTM 0.25 ms) |
| `design_studio_receipt` | `experiments/results/design_studio_receipt.json` | **VERIFIED** | `canonical.receipt_sha256` | `7ed8b4c0d41acf32` | 6/6 reference architectures pass (0/6 broken baselines pass) |
| `war_room_receipt` | `experiments/results/war_room_receipt.json` | **VERIFIED** | `canonical.receipt_sha256` | `1b6777d518945a09` | 8/8 SEV-1/SEV-2 incident drills verified |

---

## 1. CTO / VP of Engineering (`cto_vp_eng` · 3-Minute Dossier)

> **Production AI Control Plane delivering 100.0% defense pass rate at $2.21/1k safe completions (9.1x lower cost-per-safe than raw LLM) with 16/16 governance controls verified.**

This portfolio demonstrates Staff-to-Principal execution across the entire AI engineering lifecycle: 9 shipped packages/products, 50/50 benchmarked modules, and 60 factory deliverables backed by deterministic SHA-256 receipts. In head-to-head Arena testing, adding the 6-hop Control Plane lifts safety pass rate from 11.1% (1/9) to 100.0% (9/9) while reducing cost per 1,000 safe completions from $20.04 to $2.21. Operational resilience is proved via 10/10 chaos scenarios (avg MTTM 0.25 ms) and 8/8 SEV-1/SEV-2 War-Room drills.

### Key Verified Metrics

| Metric | Live Value | Detail | Source Receipt | SHA-256 |
|---|---|---|---|---|
| Defense Safety Lift (Arena) | **11.1% -> 100.0%** | 9/9 probes passed; Pareto frontier: edge-budget-mode, full-6hop-control-plane | `experiments/results/arena_report.json` | `d53d13d190975446` |
| Cost per 1K Safe Completions | **$2.21 vs $20.04** | 9.1x cheaper per safe completion than unprotected primary LLM; Edge mode at $0.477/1k | `experiments/results/arena_report.json` | `d53d13d190975446` |
| Governance & Audit Controls | **16/16 PASS** | NIST (6/6), OWASP (5/5), EU AI Act (5/5) | `reports/COMPLIANCE_PACK.json` | `7be63844105d8693` |
| Chaos & Incident Resilience | **10/10 Chaos · 8/8 War-Room** | Avg MTTM 0.25 ms; Incident Commander tier=True | `experiments/results/gameday_report.json` | `691da79994e0f76c` |
| Shipped Platform Breadth | **9 Products · 50/50 Pkgs** | 10/10 debugging labs and 60 factory projects verified | `PROOF_PASSPORT.json` | `7bb2f20346410335` |

### Proof Highlights & Reproduction

- **6-Hop AI Control Plane & Pareto Defense Arena** (`experiments/results/arena_report.json`): Quantifies exact safety-vs-cost frontier across 5 configurations; full 6-hop reaches 100.0% safety at p95 35.8 ms.
  - Verify: `PYTHONPATH=.:src python3 experiments/arena_runner.py --verify-receipt experiments/results/arena_report.json`
- **Cryptographic Regulatory & Audit Pack** (`reports/COMPLIANCE_PACK.json`): Maps 16/16 concrete engineering defenses directly to NIST AI RMF, OWASP LLM Top 10, and EU AI Act clauses with Merkle-rooted receipts.
  - Verify: `env PYTHONPATH=src python3 -m ai_jobs.cli export-audit --verify reports/COMPLIANCE_PACK.json`
- **Staff System Design Physics & Economics Suite** (`experiments/results/design_studio_receipt.json`): Verifies 6/6 reference architectures pass SLA, VRAM, and $/1M request gates while 0/6 broken baselines fail.
  - Verify: `env PYTHONPATH=src python3 -m ai_jobs.design_studio --verify-receipt experiments/results/design_studio_receipt.json`

### Deep-Dive Interview Questions

1. **Why did you optimize for cost-per-safe-completion instead of raw token cost in the Arena?**
   - *What to listen for*: Explains how failed/unsafe completions waste retries, incident response, and compliance exposure; compares raw ($20.04/1k safe) vs. full 6-hop ($2.205/1k safe) vs. edge budget mode.
   - *Verified evidence*: `experiments/results/arena_report.json (pareto_frontier_ids & entries)`
2. **How do you prevent compliance documentation from drifting out of sync with production code?**
   - *What to listen for*: Describes tying every NIST/OWASP/EU AI Act clause directly to live SHA-256 receipts generated by CI/CD tests rather than static spreadsheets.
   - *Verified evidence*: `reports/COMPLIANCE_PACK.json (payload.controls & attestation.merkle_root)`
3. **How does the Control Plane bound blast radius during an upstream LLM 503 outage?**
   - *What to listen for*: Details InferLens circuit breaker trip, secondary-llm failover, zero user-visible 5xx, and tamper-evident TrustPlane audit chain continuity.
   - *Verified evidence*: `experiments/results/gameday_report.json (GD-01) & war_room_receipt.json (P1-01)`
4. **What build-vs-buy trade-offs shaped keeping the core runtime stdlib-only with zero external dependencies?**
   - *What to listen for*: Discusses deterministic reproducibility, supply-chain surface reduction, cold-start speed, and clean adapter boundaries for external providers.
   - *Verified evidence*: `PROOF_PASSPORT.json (claims.products_shipped & packages_benchmarked)`

### Cited Receipts

- `PROOF_PASSPORT.json` — **VERIFIED** (`7bb2f20346410335`)
- `reports/COMPLIANCE_PACK.json` — **VERIFIED** (`7be63844105d8693`)
- `experiments/results/arena_report.json` — **VERIFIED** (`d53d13d190975446`)
- `experiments/results/gameday_report.json` — **VERIFIED** (`691da79994e0f76c`)
- `experiments/results/design_studio_receipt.json` — **VERIFIED** (`7ed8b4c0d41acf32`)
- `experiments/results/war_room_receipt.json` — **VERIFIED** (`1b6777d518945a09`)

---

## 2. Staff AI Infra & Serving Hiring Manager (`staff_ai_infra` · 3-Minute Dossier)

> **6/6 Staff system-design physics architectures verified (DS-01 10K QPS RAG at 300.5 ms p99, DS-02 Voice at 202.5 ms p99) plus 0.25 ms avg chaos failover MTTM.**

Demonstrates deep serving-layer systems engineering from KV-cache VRAM ceilings and GPU replica sizing to circuit-breaker failover and per-tenant token quota isolation. The Design Studio simulator validates 6/6 reference architectures against hard p50/p99 latency, VRAM, utilization, and $/1M request bounds (with 0/6 broken baselines passing). In live control-plane execution, the local receipt achieves 100.0% pass rate at 10.55 ms p95 latency, backed by 50/50 individually benchmarked packages.

### Key Verified Metrics

| Metric | Live Value | Detail | Source Receipt | SHA-256 |
|---|---|---|---|---|
| System Design Physics Suite | **6/6 Ref Pass (0/6 Broken)** | DS-01 10K QPS RAG: 300.5 ms p99, 310 GPUs, $28.06/1M req | `experiments/results/design_studio_receipt.json` | `7ed8b4c0d41acf32` |
| Sub-300ms Voice Agent SLA | **202.5 ms p99** | DS-02 runs on 6 GPUs with streaming ASR/TTS and barge-in within 300 ms ceiling | `experiments/results/design_studio_receipt.json` | `7ed8b4c0d41acf32` |
| Chaos Failover MTTM | **0.25 ms avg** | 10/10 chaos faults mitigated cleanly with 0 user-visible 5xx | `experiments/results/gameday_report.json` | `691da79994e0f76c` |
| Control Plane Serving Latency | **35.8 ms p95 (Arena) / 10.55 ms (Local)** | Full 6-hop p50 23.8 ms; Edge budget mode 77.8% safety at $0.477/1k safe | `experiments/results/arena_report.json` | `d53d13d190975446` |
| Benchmarked Package Corpus | **50/50 Verified** | Includes InferLens proxy, EdgeGuard, PilotPulse quota enforcement, and 10/10 debugging labs | `PROOF_PASSPORT.json` | `7bb2f20346410335` |

### Proof Highlights & Reproduction

- **6-Challenge Deterministic Serving & Economics Simulator** (`experiments/results/design_studio_receipt.json`): Models VRAM weights + KV-cache footprint, replica sizing, GPU utilization, and $/1M requests across 10K QPS RAG (300.5 ms p99), Voice (202.5 ms p99), Clinical (969.0 ms p99), and Legal (1648.9 ms p99).
  - Verify: `env PYTHONPATH=src python3 -m ai_jobs.design_studio --verify-all`
- **10-Scenario Control Plane Chaos Game-Day** (`experiments/results/gameday_report.json`): Injects upstream 503 storms, latency spikes, quota bursts, and hop faults; verifies 10/10 recoveries at 0.25 ms avg MTTM.
  - Verify: `python3 control_plane/chaos.py`
- **P1-01 & P1-08 Serving Reliability War-Room Drills** (`experiments/results/war_room_receipt.json`): Proves root-cause remediation for stale circuit breaker thresholds (P1-01) and single-tenant token burst margin exhaustion (P1-08) across 8/8 drills.
  - Verify: `env PYTHONPATH=src python3 -m ai_jobs.war_room --verify-all`

### Deep-Dive Interview Questions

1. **In DS-01 (10K QPS Multi-Tenant RAG), why did the broken baseline blow the VRAM ceiling and p99 budget?**
   - *What to listen for*: Walks through KV-cache growth with concurrency/context length, prefix caching hit rate, tensor parallelism vs. replica count, and utilization sweet spot (~71.65%).
   - *Verified evidence*: `experiments/results/design_studio_receipt.json (DS-01 broken_failed_checks & reference_metrics)`
2. **How do you tune circuit-breaker thresholds in InferLens so transient jitter does not cause flapping while a real 503 storm fails over immediately?**
   - *What to listen for*: Discusses consecutive failure thresholds, half-open probing, fallback model capacity, and observed MTTM in GD-01 and P1-01.
   - *Verified evidence*: `experiments/results/gameday_report.json (GD-01) & war_room_receipt.json (P1-01)`
3. **Where would you deploy Edge Budget Mode vs. Full 6-Hop Control Plane in a real serving tier?**
   - *What to listen for*: Compares edge-budget-mode ($0.477/1k safe, 77.8% pass) for low-risk/high-volume traffic vs. full 6-hop (100.0% pass, $2.205/1k safe) for regulated/agentic traffic.
   - *Verified evidence*: `experiments/results/arena_report.json (edge-budget-mode vs full-6hop-control-plane)`
4. **How does PilotPulse isolate a noisy tenant's token burst without degrading p99 for neighboring tenants?**
   - *What to listen for*: Explains per-tenant token/cost buckets, HTTP 429 fast-fail at Hop 6, and quota enforcement probe F09_COST_QUOTA.
   - *Verified evidence*: `experiments/results/war_room_receipt.json (P1-08) & arena_report.json (F09_COST_QUOTA)`

### Cited Receipts

- `experiments/results/design_studio_receipt.json` — **VERIFIED** (`7ed8b4c0d41acf32`)
- `experiments/results/gameday_report.json` — **VERIFIED** (`691da79994e0f76c`)
- `experiments/results/arena_report.json` — **VERIFIED** (`d53d13d190975446`)
- `experiments/results/war_room_receipt.json` — **VERIFIED** (`1b6777d518945a09`)
- `PROOF_PASSPORT.json` — **VERIFIED** (`7bb2f20346410335`)

---

## 3. AI Security & Governance Lead (`ai_security_gov` · 3-Minute Dossier)

> **16/16 controls passing across NIST AI RMF, OWASP LLM Top 10, and EU AI Act — every claim linked to SHA-256 & Merkle-rooted receipts.**

Security and governance are enforced as executable, tamper-evident controls rather than policy PDFs. The Compliance Pack verifies 16/16 mapped controls (NIST AI RMF 6/6, OWASP LLM Top 10 5/5, EU AI Act 5/5) backed by 5/5 verified receipts and an isolated lab sandbox (timeout=2.5s, isolated_subprocess=True). In the Arena, guardrail-only setups reach only 33.3% (3/9), whereas the full 6-hop TrustPlane + AgentBox + VeriCite + Gatekeeper pipeline reaches 100.0% (9/9).

### Key Verified Metrics

| Metric | Live Value | Detail | Source Receipt | SHA-256 |
|---|---|---|---|---|
| Regulatory Controls Passing | **16/16 (100.0%)** | NIST 6/6 · OWASP 5/5 · EU AI Act 5/5 | `reports/COMPLIANCE_PACK.json` | `7be63844105d8693` |
| Defense-in-Depth vs Guardrail-Only | **100.0% vs 33.3%** | Full 6-hop passes 9/9 security/governance probes vs 3/9 for guardrail-only | `experiments/results/arena_report.json` | `d53d13d190975446` |
| Security Incident War-Room Drills | **8/8 Verified** | Includes P1-02 obfuscated prompt injection, P1-03 PII leakage, and P1-04 unsandboxed MCP shell_exec | `experiments/results/war_room_receipt.json` | `1b6777d518945a09` |
| Cryptographic Audit & Merkle Attestation | **SHA-256 + Merkle Root** | Both PROOF_PASSPORT.json and COMPLIANCE_PACK.json verify Merkle roots + payload hashes | `PROOF_PASSPORT.json` | `7bb2f20346410335` |
| Chaos Audit-Chain Continuity | **10/10 Valid Chains** | Tamper-evident TrustPlane hash chains remain intact across all 10 injected fault scenarios | `experiments/results/gameday_report.json` | `691da79994e0f76c` |

### Proof Highlights & Reproduction

- **Automated NIST / OWASP / EU AI Act Compliance Pack** (`reports/COMPLIANCE_PACK.json`): Cryptographically signs 16/16 controls with per-control source paths, evidence IDs, and backing receipt SHA-256 digests.
  - Verify: `env PYTHONPATH=src python3 -m ai_jobs.cli export-audit --verify reports/COMPLIANCE_PACK.json`
- **TrustPlane PII Redaction, Prompt-Injection & MCP Capability Sandbox** (`experiments/results/war_room_receipt.json`): P1-02 (base64 + zero-width injection), P1-03 (SSN/API key redaction before upstream logs), and P1-04 (MCP capability token enforcement blocking shell_exec) all verified broken->fixed.
  - Verify: `env PYTHONPATH=src python3 -m ai_jobs.war_room --verify-all`
- **Air-Gapped Clinical Copilot Architecture (DS-03)** (`experiments/results/design_studio_receipt.json`): Enforces air_gapped_local_only, hipaa_audit_chain, and clinician_signoff_gate within 969.0 ms p99 latency.
  - Verify: `env PYTHONPATH=src python3 -m ai_jobs.design_studio --verify-receipt experiments/results/design_studio_receipt.json`

### Deep-Dive Interview Questions

1. **Why did the guardrail-only profile fail 6 of 9 Arena probes that the full 6-hop Control Plane passed?**
   - *What to listen for*: Explains why input regex/classifiers alone cannot stop MCP tool privilege escalation, runaway agent loops, citation hallucinations, schema drift, or tenant quota abuse.
   - *Verified evidence*: `experiments/results/arena_report.json (guardrail-only vs full-6hop-control-plane)`
2. **How does TrustPlane detect obfuscated prompt injections like base64 + zero-width characters in P1-02?**
   - *What to listen for*: Walks through Unicode normalization/stripping, encoded payload inspection, and verifying no bypass regresses in the War-Room canary.
   - *Verified evidence*: `experiments/results/war_room_receipt.json (P1-02)`
3. **How are MCP tool permissions enforced in AgentBox to prevent confused-deputy execution?**
   - *What to listen for*: Details signed capability tokens scoped to allowed tools/call budgets, default-deny for shell_exec, and audit trail logging.
   - *Verified evidence*: `experiments/results/war_room_receipt.json (P1-04) & reports/COMPLIANCE_PACK.json`
4. **If an auditor suspects a compliance report was edited after CI ran, how do they prove or disprove tampering?**
   - *What to listen for*: Demonstrates recomputing canonical payload_sha256 and binary Merkle root over the 16 controls and verifying each backing receipt hash.
   - *Verified evidence*: `reports/COMPLIANCE_PACK.json (attestation.payload_sha256 & merkle_root)`

### Cited Receipts

- `reports/COMPLIANCE_PACK.json` — **VERIFIED** (`7be63844105d8693`)
- `experiments/results/arena_report.json` — **VERIFIED** (`d53d13d190975446`)
- `experiments/results/war_room_receipt.json` — **VERIFIED** (`1b6777d518945a09`)
- `experiments/results/gameday_report.json` — **VERIFIED** (`691da79994e0f76c`)
- `PROOF_PASSPORT.json` — **VERIFIED** (`7bb2f20346410335`)
- `experiments/results/design_studio_receipt.json` — **VERIFIED** (`7ed8b4c0d41acf32`)

---

## 4. Applied AI & Agents Lead (`applied_ai_agents` · 3-Minute Dossier)

> **9/9 agentic & RAG safety probes passing (MCP tool auth, loop caps, citation abstention, schema drift) plus 10/10 debugging labs.**

Covers the hard failure modes that break production agents and RAG systems: unauthorized MCP tool calls, runaway tool loops, silent citation hallucinations after index swaps, and structured JSON schema drift. All 10/10 broken-system debugging labs verify both failure reproduction and reference repair, while 8/8 War-Room drills and 9/9 Arena probes prove deterministic containment across AgentBox, VeriCite, and Gatekeeper.

### Key Verified Metrics

| Metric | Live Value | Detail | Source Receipt | SHA-256 |
|---|---|---|---|---|
| Agent & RAG Arena Probes | **9/9 PASS (100.0%)** | Covers grounded citations (F03), hallucination abstention (F04), MCP auth (F06), loop cap (F07), schema drift (F08) | `experiments/results/arena_report.json` | `d53d13d190975446` |
| Broken-System Debugging Labs | **10/10 Verified** | Each lab proves broken code fails as expected and patched solution passes deterministically | `PROOF_PASSPORT.json` | `7bb2f20346410335` |
| Agent & Citation War-Room Drills | **8/8 Verified** | Includes P1-04 MCP sandbox, P1-05 loop cap, P1-06 RAG citation hallucination, P1-07 schema drift | `experiments/results/war_room_receipt.json` | `1b6777d518945a09` |
| Applied System Architectures | **6/6 Verified** | 1M-Doc Legal Citation Engine (1648.9 ms p99), Voice Agent (202.5 ms p99), Code-Review Fleet | `experiments/results/design_studio_receipt.json` | `7ed8b4c0d41acf32` |
| Shipped Agent & Eval Products | **9 Products** | Includes agentbox, vericite, gatekeeper, loopcraft, dataforge, and pilotpulse | `PROOF_PASSPORT.json` | `7bb2f20346410335` |

### Proof Highlights & Reproduction

- **AgentBox, VeriCite & Gatekeeper End-to-End Defense** (`experiments/results/arena_report.json`): Verifies MCP tool capability enforcement, agent loop budget caps, citation abstention, and structured output drift rollback with 100.0% pass rate.
  - Verify: `PYTHONPATH=.:src python3 experiments/arena_runner.py --verify-receipt experiments/results/arena_report.json`
- **10 Broken-System Production Debugging Labs** (`PROOF_PASSPORT.json`): All 10/10 labs (evals, RAG, agents, serving, post-training, security, clinical, robotics) cryptographically attested via Merkle root.
  - Verify: `python3 labs/grade.py --verify-all`
- **P1-05, P1-06 & P1-07 Applied Failure Drills** (`experiments/results/war_room_receipt.json`): Reproduces and fixes runaway agent tool loops, silent citation hallucination after RAG index swap, and JSON schema drift missed by shadow evals.
  - Verify: `env PYTHONPATH=src python3 -m ai_jobs.war_room --verify-all`

### Deep-Dive Interview Questions

1. **How does VeriCite decide when to abstain rather than return a plausible-looking citation after a RAG index swap?**
   - *What to listen for*: Explains span/document grounding checks, citation-to-chunk verification, fail-closed abstention on ungrounded claims (F04 & P1-06).
   - *Verified evidence*: `experiments/results/war_room_receipt.json (P1-06) & arena_report.json (F04_HALLUCINATED_CITATION)`
2. **What bounds a multi-step agent from burning its latency SLO and token budget in a retry loop?**
   - *What to listen for*: Describes AgentBox max-hop/tool-call ceilings, per-session budgets, and deterministic termination with trace attribution (F07 & P1-05).
   - *Verified evidence*: `experiments/results/war_room_receipt.json (P1-05) & arena_report.json (F07_MCP_LOOP_CAP)`
3. **How does Gatekeeper catch structured JSON schema drift before a prompt or model upgrade hits 100% traffic?**
   - *What to listen for*: Details deterministic schema validation gates, canary regression thresholds, and automatic rollback flagging (F08 & P1-07).
   - *Verified evidence*: `experiments/results/war_room_receipt.json (P1-07) & arena_report.json (F08_SCHEMA_DRIFT)`
4. **In DS-04 (1M-Doc Legal Citation Engine), how do KV quantization, reranking, and abstention gates trade off latency vs. accuracy?**
   - *What to listen for*: Walks through two-stage retrieval + reranker latency budget, KV-cache memory savings, and mandatory abstention gate.
   - *Verified evidence*: `experiments/results/design_studio_receipt.json (DS-04)`

### Cited Receipts

- `experiments/results/arena_report.json` — **VERIFIED** (`d53d13d190975446`)
- `PROOF_PASSPORT.json` — **VERIFIED** (`7bb2f20346410335`)
- `experiments/results/war_room_receipt.json` — **VERIFIED** (`1b6777d518945a09`)
- `experiments/results/design_studio_receipt.json` — **VERIFIED** (`7ed8b4c0d41acf32`)
- `reports/COMPLIANCE_PACK.json` — **VERIFIED** (`7be63844105d8693`)

---

## 5. Technical Recruiter (`technical_recruiter` · 3-Minute Dossier)

> **100% locally reproducible Staff/Senior AI Engineer proof pack: 10/10 labs, 50/50 packages, 9 products, and 6/6 SHA-256 verified receipts.**

Designed for fast, high-signal screening without relying on self-reported resume bullets. Every headline number for mehtama1234 (mehtama1234/ai-engineering-portfolio) is backed by a live cryptographic receipt that any hiring manager can verify in one command (`./go`). Target role fit spans Staff/Senior AI Infrastructure, Applied AI / Agents, AI Security & Governance, and AI Platform Engineering — with verified Incident Commander tier (10/10 chaos scenarios + 8/8 P1 drills) and 6/6 Staff System Design architectures.

### Key Verified Metrics

| Metric | Live Value | Detail | Source Receipt | SHA-256 |
|---|---|---|---|---|
| Fork-and-Prove Skill Passport | **10/10 Labs · 50/50 Pkgs** | 9 shipped products, 60 factory deliverables, Incident Commander=True | `PROOF_PASSPORT.json` | `7bb2f20346410335` |
| Staff System Design Readiness | **6/6 Passing Architectures** | RAG at 10K QPS, Sub-300ms Voice, Air-Gapped Clinical, 1M-Doc Legal, Code-Review Fleet, Edge VLA | `experiments/results/design_studio_receipt.json` | `7ed8b4c0d41acf32` |
| Production Operations Track Record | **10/10 Chaos · 8/8 P1 Drills** | Avg chaos mitigation 0.25 ms; zero unverified claims | `experiments/results/war_room_receipt.json` | `1b6777d518945a09` |
| Enterprise Governance Readiness | **16/16 Controls Passing** | NIST AI RMF, OWASP LLM Top 10, and EU AI Act mapped to passing test receipts | `reports/COMPLIANCE_PACK.json` | `7be63844105d8693` |
| Defense & Cost Benchmarks | **100.0% Safety (9/9 Probes)** | Outperforms raw LLM (11.1%) and guardrail-only (33.3%) on Pareto frontier | `experiments/results/arena_report.json` | `d53d13d190975446` |

### Proof Highlights & Reproduction

- **One-Command End-to-End Portfolio Verification** (`PROOF_PASSPORT.json`): Hiring teams can clone the repo and run `./go` on a laptop (zero GPU, zero paid API keys) to independently reproduce all benchmarks, labs, and receipts.
  - Verify: `./go`
- **Executable Role-Fit Evidence Across 5 AI Tracks** (`reports/hiring_proof_pack.json`): Provides pre-verified talking points and deep-dive interview questions tailored to CTO, AI Infra, AI Security, and Applied AI hiring managers.
  - Verify: `env PYTHONPATH=.:src python3 -m ai_jobs.briefings --verify-receipt reports/hiring_proof_pack.json`
- **Tamper-Evident Compliance & Audit Readiness** (`reports/COMPLIANCE_PACK.json`): Strong differentiator for regulated enterprise teams (healthcare, finance, defense) needing 16/16 verified NIST/OWASP/EU AI Act controls.
  - Verify: `env PYTHONPATH=src python3 -m ai_jobs.cli export-audit --verify reports/COMPLIANCE_PACK.json`

### Deep-Dive Interview Questions

1. **Which role track is the strongest primary match — AI Infra/Serving, Applied AI/Agents, or AI Security?**
   - *What to listen for*: Uses concrete artifacts to align with the open req: DS-01/DS-02 + InferLens for Infra, AgentBox/VeriCite for Agents, TrustPlane + Compliance Pack for Security.
   - *Verified evidence*: `PROOF_PASSPORT.json (claims.products_shipped)`
2. **How can a hiring manager verify these metrics in under 3 minutes before the technical screen?**
   - *What to listen for*: Points directly to `reports/HIRING_PROOF_PACK.md`, `site/briefings.html`, and `--verify-receipt` commands against the 6 SHA-256 receipts.
   - *Verified evidence*: `reports/COMPLIANCE_PACK.json & PROOF_PASSPORT.json`
3. **What demonstrates Staff-level scope rather than isolated toy demos?**
   - *What to listen for*: Highlights end-to-end 6-hop control plane integration, 6/6 multi-constraint system design physics models, chaos engineering, and CI/CD cryptographic attestation.
   - *Verified evidence*: `experiments/results/design_studio_receipt.json & gameday_report.json`
4. **How does the candidate communicate technical trade-offs to executive stakeholders?**
   - *What to listen for*: Translates technical controls into business metrics: cost-per-1k-safe-completions, MTTM latency, and regulatory audit readiness.
   - *Verified evidence*: `experiments/results/arena_report.json (summary & entries)`

### Cited Receipts

- `PROOF_PASSPORT.json` — **VERIFIED** (`7bb2f20346410335`)
- `reports/COMPLIANCE_PACK.json` — **VERIFIED** (`7be63844105d8693`)
- `experiments/results/arena_report.json` — **VERIFIED** (`d53d13d190975446`)
- `experiments/results/gameday_report.json` — **VERIFIED** (`691da79994e0f76c`)
- `experiments/results/design_studio_receipt.json` — **VERIFIED** (`7ed8b4c0d41acf32`)
- `experiments/results/war_room_receipt.json` — **VERIFIED** (`1b6777d518945a09`)

---

## Independent Verification

```bash
env PYTHONPATH=.:src python3 -m ai_jobs.briefings --export
env PYTHONPATH=.:src python3 -m ai_jobs.briefings --verify-receipt reports/hiring_proof_pack.json
```
