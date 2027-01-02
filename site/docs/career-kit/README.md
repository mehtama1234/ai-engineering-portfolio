# Target-Role Conversion Kit (`docs/career-kit/`)

A practical, evidence-grounded conversion kit built directly from our live **3-Way AI Job Market Intelligence Suite** (Startup ATS + Fortune 1000 Audit + All-Market Open Census). Instead of generic interview advice, this kit covers **100% (`17 / 17`) of all AI career tracks** in the 2026 market—**12 technical AI job families (`JF01`–`JF12`)** plus **5 non-engineering, executive & public-sector tracks (`NE01`–`NE05`)**—and maps each role's exact requirements to our verified flagship repositories and market-intelligence proof artifacts.

> **Interactive Web Studio:** Open [`docs/career-kit/index.html`](index.html) (compiled zero-CDN via `python scripts/build_career_kit_web.py`) for the interactive **17-Track Career Command Center** featuring a **60-Second Role Matcher** (covering both technical and executive/governance tracks), category filter (`All 17` / `Technical JF01–JF12` / `Executive & Public Sector NE01–NE05`), salary/demand badges, 1-click Resume Blueprint copy, and a `localStorage`-persisted self-scoring interview drill checklist.

## Empirical Grounding (December 26, 2026)

| Corpus | Live Scope | Key Compensation & Structure Signal | Live Atlas |
|---|---|---|---|
| **Startup ATS Universe** | `3,341` deduplicated baseline postings (`389` Ashby/Greenhouse/Lever boards) + `21,328` Wave 5 live ATS postings (`346` boards) | High concentration of agent harnesses, inference infra, and security tooling | [AI Market Intelligence Atlas](https://mehtama1234.github.io/ai-market-intelligence-atlas/) |
| **Fortune 1000 Live Audit** | `1,000 / 1,000` Fortune 1000 audited (`95` public JSON ATS boards, `129` live AI postings, `80` full JDs) | `$209,080` median USD base midpoint; **JF05 Inference & AI Platform** is #1 paid (`$246,150` median) | [Fortune 1000 AI Jobs](https://mehtama1234.github.io/fortune-1000-ai-jobs/) |
| **All-Market Open Census** | `4,254` live jobs scanned across `8` public APIs → `357` deduplicated AI postings (`100%` full JDs) across `246` employers | `$185,000` median USD base midpoint; `79.3%` single-role long tail; **JF09 Security & Safety** is #1 paid (`$247,500` median) | [All-Market AI Jobs](https://mehtama1234.github.io/all-market-ai-jobs/) · [17-Profile Master Atlas](https://github.com/mehtama1234/all-market-ai-jobs/blob/main/reports/MASTER_AI_JOB_PROFILES_ATLAS.md) |

---

## All 12 / 12 Technical AI Target-Role Conversion Playbooks (`JF01`–`JF12`)

| Playbook | Job Family | Market Signal | Observed USD Base | Primary Flagship Proof |
|---|---|---|---|---|
| **[JF01 · Frontier Research & Pre-Training](jf01_frontier_research_pretraining_playbook.md)** | Frontier Research, Scaling & Pre-Training | Selective research track (Salesforce AI Research, Varian Foundation AI, FutureSearch, Mistral.ai) | `$160k–$313.7k` observed base (`$117.2k–$313.7k` band) | `dataforge-align`, `inferlens-bench`, `vericite-rag` |
| **[JF02 · Post-Training, RL & Evals](jf02_post_training_rl_evals_playbook.md)** | Post-Training, RLHF/DPO & Evaluation Systems | Specialist enterprise & frontier lab track (Varian RL/Sim, Salesforce Agent RL) | `$201,751` F1000 median (`$185k–$295k` senior/staff) | `dataforge-align`, `inferlens-bench` |
| **[JF03 · Applied AI & Grounded RAG](jf03_applied_ai_grounded_rag_playbook.md)** | Applied AI, Grounded RAG & Retrieval Systems | **#1 volume across all markets** (`66.7%` F1000, `38.9%` open market) | `$209,125` F1000 median · `$195,000` open market | `vericite-rag`, `ai-platform-mesh`, `clinical-audit-workbench` |
| **[JF04 · Agentic & Harness Engineer](jf04_agentic_harness_engineer_playbook.md)** | Agents & Autonomous Coding | **#2 fastest-growing in Open Market** (`15.1%` open market, `9.3%` F1000) | `$175k–$275k` senior harness tier (`$133,750` blended w/ low-code) | `ai-platform-mesh`, `vericite-rag`, `trustplane-firewall` |
| **[JF05 · AI Platform & Inference](jf05_ai_platform_inference_playbook.md)** | Inference, Serving & AI Platform | **#1 highest-paid in Fortune 1000** (`9.3%` F1000, `5.9%` open market) | `$246,150` F1000 median (`$200k–$300k` senior/staff) | `inferlens-bench`, `ai-platform-mesh`, `dataforge-align` |
| **[JF06 · GPU Kernels & Compilers](jf06_gpu_kernels_compilers_playbook.md)** | GPU Kernels, Compilers & Training Infra | High-barrier GPU compute & compiler specialty (NVIDIA CUDA, Nebius GPU Compute, Fireworks/Modular) | `$170k–$300k+` senior/staff base | `inferlens-bench`, `dataforge-align`, `ai-platform-mesh` |
| **[JF07 · AI Hardware & Custom Silicon](jf07_ai_hardware_silicon_playbook.md)** | AI Hardware, ASIC & Silicon Co-Design | Deep-moat silicon & accelerator track (NVIDIA, AMD, Broadcom, Google TPU, AWS Trainium, Groq) | `$190k–$300k+` senior/staff/principal base | `inferlens-bench`, `dataforge-align`, `ai-platform-mesh` |
| **[JF08 · Robotics & Physical AI](jf08_robotics_physical_ai_playbook.md)** | Robotics, Sim-to-Real & Physical AI | High-barrier physical autonomy (`7.3%` open market; Varian, Isar, Agile, Batch) | `$202,323` F1000 median (`$170k–$265k` senior/staff) | MuJoCo/ROS 2 sim-to-real & perception benchmarks, `inferlens-bench` |
| **[JF09 · AI Security & Safety](jf09_ai_security_safety_playbook.md)** | Security, Safety & Model Risk | **#1 highest-paid in Open Market** (`8.4%` open market) | `$247,500` open-market median (`$180k–$375k` senior-to-VP) | `trustplane-firewall`, `clinical-audit-workbench`, `ai-platform-mesh` |
| **[JF10 · Clinical & Regulated AI](jf10_clinical_regulated_ai_playbook.md)** | Clinical, Healthcare & Regulated AI | High-compliance healthcare vertical (Varian/Siemens, McKesson, Doctolib) | `$175k–$255k` senior-to-principal base | `clinical-audit-workbench`, `vericite-rag`, `trustplane-firewall` |
| **[JF11 · Forward-Deployed AI Architect](jf11_forward_deployed_ai_architect_playbook.md)** | Forward-Deployed & AI Solutions / GTM | **#3 family in Open Market** (`14.0%` open market, `3.9%` F1000) | `$204,487` F1000 median · `$161,875` open market (+15–25% OTE) | `ai-platform-mesh`, `vericite-rag`, `clinical-audit-workbench` |
| **[JF12 · AI Product, Design & Governance](jf12_ai_product_design_governance_playbook.md)** | AI Product, Trust UX & Governance Ops | Cross-functional leadership (Squarespace Staff PM, Clean Harbors Sr. Director, Marriott, Chubb, Ford) | `$155k–$299k+` Staff PM / Director base | `ai-platform-mesh`, `clinical-audit-workbench`, `vericite-rag`, `trustplane-firewall` |

---

## All 5 / 5 Non-Engineering, Executive & Public-Sector Playbooks (`NE01`–`NE05`)

| Playbook | Role Track | Market Signal | Observed USD Base | Primary Flagship Proof |
|---|---|---|---|---|
| **[NE01 · Chief AI Officer (CAIO) & Enterprise AI Strategy](ne01_chief_ai_officer_strategy_playbook.md)** | Executive AI Strategy, P&L & Board Governance | C-suite / SVP / PE Operating Partner enterprise transformation & OMB CAIO mandate | `$280k–$500k+` base (`$450k–$1.2M+` TC) | `ai-platform-mesh`, 3-Way Market Intelligence Suite, `inferlens-bench`, `clinical-audit-workbench` |
| **[NE02 · AI Legal, IP, Privacy & Regulatory Counsel](ne02_ai_legal_ip_privacy_counsel_playbook.md)** | AI Product Counsel, IP, Privacy & Regulatory | High-scarcity JD/AIGP track (EU AI Act, HIPAA, copyright/ZDR DPAs, AI-BOM) | `$200k–$360k` Senior Counsel to DGC base | `clinical-audit-workbench`, `ai-platform-mesh`, `dataforge-align`, `trustplane-firewall` |
| **[NE03 · AI Procurement, Vendor Risk & FinOps](ne03_ai_procurement_finops_capacity_playbook.md)** | AI FinOps, Strategic Sourcing & TPRM | High-leverage enterprise cost, GPU capacity & vendor-risk control (`5x–15x` ROI) | `$145k–$240k` Sr. Manager to Director base | `ai-platform-mesh`, `inferlens-bench`, `trustplane-firewall`, `clinical-audit-workbench` |
| **[NE04 · AI Workforce Enablement, Change Mgmt & UX Research](ne04_ai_workforce_enablement_ux_playbook.md)** | Workforce Transformation, Change & Human-AI UX | Enterprise adoption turnaround, automation-bias UX research & role upskilling | `$110k–$185k` Lead to Director base | 17-Track Conversion Studio, `vericite-rag`, `clinical-audit-workbench`, `trustplane-firewall` |
| **[NE05 · Public Sector, Cleared Defense & National Labs](ne05_public_sector_defense_national_labs_playbook.md)** | Sovereign AI, Cleared Defense, Federal & DOE Labs | Air-gapped IL4–IL6 / FedRAMP High ATO, OMB M-24-10, FAR/OTA & National Lab TEVV | `$130k–$300k+` GS-14/SES to Defense Tech Principal | `ai-platform-mesh`, `trustplane-firewall`, `vericite-rag`, `clinical-audit-workbench`, `inferlens-bench` |

---

## Quick-Start: Which Playbook Should You Run First?

Use the interactive **60-Second Role Matcher** in [`docs/career-kit/index.html`](index.html), or apply this quick filter before customizing a resume or booking a loop:

1. **You want frontier scaling laws, data mixtures, pre-training stability, and uncontaminated evals** → Start with **[JF01 · Frontier Research & Pre-Training](jf01_frontier_research_pretraining_playbook.md)**. Lead with `dataforge-align` and `inferlens-bench`.
2. **You enjoy DPO/RLVR post-training, data curation, leakage quarantine, and verifier design** → Start with **[JF02 · Post-Training, RL & Evals](jf02_post_training_rl_evals_playbook.md)**. Lead with `dataforge-align` (`81.25% -> 100.0%` DPO sweep, 8/13-gram quarantine) and `inferlens-bench`.
3. **You want the widest funnel across Fortune 1000 & startups (hybrid RAG, retrieval, grounding)** → Start with **[JF03 · Applied AI & Grounded RAG](jf03_applied_ai_grounded_rag_playbook.md)**. Lead with `vericite-rag` (`Recall@5=0.9722`, `MRR=1.0000`, calibrated abstention) and `ai-platform-mesh`.
4. **You enjoy building bounded tool loops, MCP permissions, eval harnesses, and deterministic replay** → Start with **[JF04 · Agentic & Harness Engineer](jf04_agentic_harness_engineer_playbook.md)**. Lead with `ai-platform-mesh` (policy versioning + `replay_runs` trace diff) and `vericite-rag`.
5. **You enjoy latency math, GPU economics, Kubernetes, and incident response** → Start with **[JF05 · AI Platform & Inference](jf05_ai_platform_inference_playbook.md)**. Lead with `inferlens-bench` (TTFT/ITL + KV-cache planning) and `ai-platform-mesh` (0-drop 503 failover + per-tenant FinOps caps).
6. **You write Triton/CUDA/CUTLASS kernels, debug NCCL collectives, and optimize `torch.compile`/MLIR** → Start with **[JF06 · GPU Kernels & Compilers](jf06_gpu_kernels_compilers_playbook.md)**. Lead with `inferlens-bench` roofline/bandwidth modeling and `dataforge-align`.
7. **You co-design AI accelerators, systolic arrays, HBM3e/UCIe fabrics, and MXFP4/FP8 numerics** → Start with **[JF07 · AI Hardware & Custom Silicon](jf07_ai_hardware_silicon_playbook.md)**. Lead with `inferlens-bench` workload rooflines and quantization envelopes.
8. **You enjoy MuJoCo physics, ROS 2 control loops, 3D perception, and sim-to-real verification** → Start with **[JF08 · Robotics & Physical AI](jf08_robotics_physical_ai_playbook.md)**. Lead with MuJoCo/ROS 2 perturbation gauntlets, ChArUco/PnP calibration, and edge latency budgeting.
9. **You enjoy adversarial thinking, AppSec/CloudSec, zero-trust proxies, and regulated compliance** → Start with **[JF09 · AI Security & Safety](jf09_ai_security_safety_playbook.md)**. Lead with `trustplane-firewall` (`ASR 100% -> 2.38%`, `FPR 0.00%`) and `clinical-audit-workbench` (HIPAA Safe Harbor + Merkle audit vault).
10. **You target healthcare, medtech, or regulated enterprise workflows (HIPAA, FDA 21 CFR Part 11, EU AI Act)** → Start with **[JF10 · Clinical & Regulated AI](jf10_clinical_regulated_ai_playbook.md)**. Lead with `clinical-audit-workbench`, `vericite-rag`, and `trustplane-firewall`.
11. **You thrive in executive discovery, rapid 30-day customer proofs, and wiring AI into messy CRM/ERP/VPC stacks** → Start with **[JF11 · Forward-Deployed AI Architect](jf11_forward_deployed_ai_architect_playbook.md)**. Lead with `ai-platform-mesh` Embedded Mode (`POST /v1/mesh/ingest` + downloadable SHA-256 Proof Receipts + zero-leak BYOK).
12. **You lead AI product strategy, probabilistic/citation UX, or enterprise AI governance & risk ops** → Start with **[JF12 · AI Product, Design & Governance](jf12_ai_product_design_governance_playbook.md)**. Lead with `ai-platform-mesh`, `clinical-audit-workbench`, and `vericite-rag`.
13. **You own enterprise AI P&L, board risk reporting, capital allocation, and build-vs-buy strategy** → Start with **[NE01 · Chief AI Officer (CAIO) & Enterprise AI Strategy](ne01_chief_ai_officer_strategy_playbook.md)**. Lead with `ai-platform-mesh`, the 3-Way Market Intelligence Suite, and `inferlens-bench`.
14. **You redline AI DPAs/BAAs, manage copyright/IP & open-weights licensing, and operationalize EU AI Act / HIPAA compliance** → Start with **[NE02 · AI Legal, IP, Privacy & Regulatory Counsel](ne02_ai_legal_ip_privacy_counsel_playbook.md)**. Lead with `clinical-audit-workbench`, `ai-platform-mesh`, and `dataforge-align`.
15. **You control runaway token/GPU spend, negotiate PTU/neocloud contracts, and gate third-party AI vendor risk (TPRM)** → Start with **[NE03 · AI Procurement, Vendor Risk & FinOps](ne03_ai_procurement_finops_capacity_playbook.md)**. Lead with `ai-platform-mesh` and `inferlens-bench`.
16. **You turn stalled AI rollouts into sustained frontline adoption, run automation-bias UX studies, and lead workforce transition** → Start with **[NE04 · AI Workforce Enablement, Change Mgmt & UX Research](ne04_ai_workforce_enablement_ux_playbook.md)**. Lead with the 17-Track Conversion Studio, `vericite-rag`, and `clinical-audit-workbench`.
17. **You deliver sovereign, air-gapped AI into FedRAMP High / DoD IL4–IL6 / National Lab environments and navigate FAR/OTA acquisition** → Start with **[NE05 · Public Sector, Cleared Defense & National Labs](ne05_public_sector_defense_national_labs_playbook.md)**. Lead with `ai-platform-mesh` (Embedded Mode), `trustplane-firewall`, and `clinical-audit-workbench`.

---

## 7-Day Conversion Sprint Protocol

- **Day 1 — Track Selection & Resume Alignment:** Open [`docs/career-kit/index.html`](index.html), run the **60-Second Role Matcher**, copy your target track's Resume Blueprint, rebuild your 1-page resume using its exact section order and bullet blueprints, and verify every linked repo has a green CI badge and reproducible 1-command local demo.
- **Day 2 — Live Demo Dry Run:** Boot `ai-platform-mesh` in Embedded Mode (`PLATFORM_MESH_MODE=embedded`) or your target standalone repo (`inferlens-bench`, `trustplane-firewall`, `vericite-rag`, `clinical-audit-workbench`, `dataforge-align`) and rehearse a 90-second screen-share walkthrough showing real telemetry, not slides.
- **Days 3–5 — War-Room & System-Design Drills:** Run all three timed 45-minute drills in your target playbook out loud (whiteboard + back-of-the-envelope numbers). Grade yourself strictly against the rubric in the interactive Command Center; rewrite any weak answer until it hits every Strong-Hire signal.
- **Day 6 — Red-Flag Audit:** Walk through the playbook's failure-modes checklist against your resume bullets and verbal stories. Cut buzzwords, add concrete p95/cost/error numbers, and prepare crisp tradeoff explanations.
- **Day 7 — Targeted Outreach:** Send a 4-sentence note to hiring managers referencing their exact live role problem (e.g., KV-cache saturation, agent tool-permission leaks, PHI audit trails, or 30-day enterprise VPC deployment) with a direct link to one live proof artifact.
