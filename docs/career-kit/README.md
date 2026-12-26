# Target-Role Conversion Kit (`docs/career-kit/`)

A practical, evidence-grounded conversion kit built directly from our live **3-Way AI Job Market Intelligence Suite** (Startup ATS + Fortune 1000 Audit + All-Market Open Census). Instead of generic interview advice, each playbook targets one of the four highest-leverage technical AI job families in the 2026 market and maps its exact requirements to our verified flagship repositories.

## Empirical Grounding (December 26, 2026)

| Corpus | Live Scope | Key Compensation & Structure Signal | Live Atlas |
|---|---|---|---|
| **Startup ATS Universe** | `3,341` deduplicated baseline postings (`389` Ashby/Greenhouse/Lever boards) + `21,328` Wave 5 live ATS postings (`346` boards) | High concentration of agent harnesses, inference infra, and security tooling | [AI Market Intelligence Atlas](https://mehtama1234.github.io/ai-market-intelligence-atlas/) |
| **Fortune 1000 Live Audit** | `1,000 / 1,000` Fortune 1000 audited (`95` public JSON ATS boards, `129` live AI postings, `80` full JDs) | `$209,080` median USD base midpoint; **JF05 Inference & AI Platform** is #1 paid (`$246,150` median) | [Fortune 1000 AI Jobs](https://mehtama1234.github.io/fortune-1000-ai-jobs/) |
| **All-Market Open Census** | `4,254` live jobs scanned across `8` public APIs → `357` deduplicated AI postings (`100%` full JDs) across `246` employers | `$185,000` median USD base midpoint; `79.3%` single-role long tail; **JF09 Security & Safety** is #1 paid (`$247,500` median) | [All-Market AI Jobs](https://mehtama1234.github.io/all-market-ai-jobs/) · [17-Profile Master Atlas](https://github.com/mehtama1234/all-market-ai-jobs/blob/main/reports/MASTER_AI_JOB_PROFILES_ATLAS.md) |

---

## The 4 Target-Role Conversion Playbooks

| Playbook | Job Family | Market Signal | Observed USD Base | Primary Flagship Proof |
|---|---|---|---|---|
| **[JF05 · AI Platform & Inference](jf05_ai_platform_inference_playbook.md)** | Inference, Serving & AI Platform | **#1 highest-paid in Fortune 1000** (`9.3%` F1000, `5.9%` open market) | `$246,150` F1000 median (`$200k–$300k` senior/staff) | `inferlens-bench`, `ai-platform-mesh`, `dataforge-align` |
| **[JF09 · AI Security & Safety](jf09_ai_security_safety_playbook.md)** | Security, Safety & Model Risk | **#1 highest-paid in Open Market** (`8.4%` open market) | `$247,500` open-market median (`$180k–$375k` senior-to-VP) | `trustplane-firewall`, `clinical-audit-workbench`, `ai-platform-mesh` |
| **[JF04 · Agentic & Harness Engineer](jf04_agentic_harness_engineer_playbook.md)** | Agents & Autonomous Coding | **#2 fastest-growing in Open Market** (`15.1%` open market, `9.3%` F1000) | `$175k–$275k` senior harness tier (`$133,750` blended w/ low-code) | `ai-platform-mesh`, `vericite-rag`, `trustplane-firewall` |
| **[JF11 · Forward-Deployed AI Architect](jf11_forward_deployed_ai_architect_playbook.md)** | Forward-Deployed & AI Solutions / GTM | **#3 family in Open Market** (`14.0%` open market, `3.9%` F1000) | `$204,487` F1000 median · `$161,875` open market (+15–25% OTE) | `ai-platform-mesh`, `vericite-rag`, `clinical-audit-workbench` |

---

## Quick-Start: Which Playbook Should You Run First?

Use this 30-second filter before customizing a resume or booking a loop:

1. **You enjoy latency math, GPU economics, Kubernetes, and incident response** → Start with **[JF05 · AI Platform & Inference](jf05_ai_platform_inference_playbook.md)**. Lead with `inferlens-bench` (TTFT/ITL + KV-cache planning) and `ai-platform-mesh` (0-drop 503 failover + per-tenant FinOps caps).
2. **You enjoy adversarial thinking, AppSec/CloudSec, zero-trust proxies, and regulated compliance** → Start with **[JF09 · AI Security & Safety](jf09_ai_security_safety_playbook.md)**. Lead with `trustplane-firewall` (`ASR 100% -> 2.38%`, `FPR 0.00%`) and `clinical-audit-workbench` (HIPAA Safe Harbor + Merkle audit vault).
3. **You enjoy building bounded tool loops, MCP permissions, eval harnesses, and deterministic replay** → Start with **[JF04 · Agentic & Harness Engineer](jf04_agentic_harness_engineer_playbook.md)**. Lead with `ai-platform-mesh` (policy versioning + `replay_runs` trace diff) and `vericite-rag` (`Recall@5=0.9722`, calibrated abstention).
4. **You thrive in executive discovery, rapid 30-day customer proofs, and wiring AI into messy CRM/ERP/VPC stacks** → Start with **[JF11 · Forward-Deployed AI Architect](jf11_forward_deployed_ai_architect_playbook.md)**. Lead with `ai-platform-mesh` Embedded Mode (`POST /v1/mesh/ingest` + downloadable SHA-256 Proof Receipts + zero-leak BYOK).

---

## 7-Day Conversion Sprint Protocol

- **Day 1 — Resume & Signal Alignment:** Pick one playbook, rebuild your 1-page resume using its exact section order and bullet blueprints, and verify every linked repo has a green CI badge and reproducible 1-command local demo.
- **Day 2 — Live Demo Dry Run:** Boot `ai-platform-mesh` in Embedded Mode (`PLATFORM_MESH_MODE=embedded`) or your target standalone repo (`inferlens-bench`, `trustplane-firewall`, `vericite-rag`, `clinical-audit-workbench`, `dataforge-align`) and rehearse a 90-second screen-share walkthrough showing real telemetry, not slides.
- **Days 3–5 — War-Room & System-Design Drills:** Run all three timed 45-minute drills in your target playbook out loud (whiteboard + back-of-the-envelope numbers). Grade yourself strictly against the rubric; rewrite any weak answer until it hits every Strong-Hire signal.
- **Day 6 — Red-Flag Audit:** Walk through the playbook's failure-modes checklist against your resume bullets and verbal stories. Cut buzzwords, add concrete p95/cost/error numbers, and prepare crisp tradeoff explanations.
- **Day 7 — Targeted Outreach:** Send a 4-sentence note to hiring managers referencing their exact live role problem (e.g., KV-cache saturation, agent tool-permission leaks, or 30-day enterprise VPC deployment) with a direct link to one live proof artifact.
