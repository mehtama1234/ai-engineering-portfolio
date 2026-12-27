# NE03 Conversion Playbook: AI Procurement, Vendor Risk & FinOps Lead

> **Target Track:** `NE03 · AI Procurement, Vendor Risk & FinOps`  
> **Core Mandate:** Control enterprise AI unit economics, GPU/token capacity commitments, and third-party vendor risk—negotiating multi-million-dollar compute and model contracts, enforcing per-tenant FinOps budgets and chargeback, eliminating shadow-AI spend, and holding vendors to auditable SLA, ZDR, and security benchmarks.

---

## 1. Exact Market Demand & Verified USD Base Band

Grounded in our December 26, 2026 live three-corpus sweep (`fortune-1000-ai-jobs`, `all-market-ai-jobs`, `ai-market-intelligence-atlas` + `MASTER_AI_JOB_PROFILES_ATLAS.md`):

- **Market Share:** Rapidly expanding Finance, Procurement, TPRM (Third-Party Risk Management), and Cloud/AI FinOps track across Fortune 1000 enterprises, hyperscale SaaS companies, banks, and AI-native scaleups whose token and GPU bills now rival or exceed core cloud compute spend.
- **Observed USD Base:** **`$145k–$240k` USD base band** (Senior AI FinOps / Strategic Sourcing Manager `$145k–$185k`; Principal / Director of AI Procurement, Capacity & FinOps `$185k–$240k+` plus bonus/equity).
- **Why Enterprises Pay a Premium:** Traditional SaaS procurement teams know per-seat licensing, not variable token burn, prompt-cache hit rates, KV-cache GPU utilization, provisioned-throughput (PTU) waste, or multi-hop agent cost explosions. A single poorly scoped agent loop or over-committed GPU reservation can waste `$1M–$5M/year`. Operators who combine FinOps telemetry, inference math, and hard-nosed vendor negotiation routinely deliver `5x–15x` their own compensation in Year-1 savings.
- **Verified Market Anchors & Employer Patterns:**
  - **Fortune 1000 Cloud & AI FinOps / IT Finance** — *Director / Principal AI FinOps & Capacity Planning* (token attribution, BU chargeback, GPU reservation utilization, gross-margin protection)
  - **Strategic Sourcing & AI Vendor Management** — *Senior Manager / Director, AI & Cloud Procurement* (frontier API committed-spend deals, NVIDIA/neocloud GPU capacity reservations, SaaS AI add-on rationalization)
  - **Third-Party Risk Management (TPRM) — AI Vendors** — *AI Vendor Risk Lead* (subprocessor chains, ZDR verification, SOC 2/ISO 42001, red-team evidence gating prior to PO approval)
- **Core FinOps, Capacity & TPRM Toolkit Required:** Token & GPU unit-economics modeling (`$/1M tokens`, `$/completed workflow`, prompt-cache & batch discounts, PTU vs. PAYG breakeven), inference capacity math (TTFT/ITL SLOs, KV-cache memory bounds, GPU MFU/utilization), multi-provider routing & arbitrage, FinOps Foundation FOCUS schema & BU showback/chargeback, SaaS AI seat-utilization auditing, and TPRM security/compliance gating (DPA/ZDR, subprocessor transparency, exit/portability clauses).

---

## 2. Tailored 1-Page Operator Resume Structure & Bullet Blueprints

### Recommended 1-Page Operator Layout
1. **Header (3 lines):** Name, Role Title (`Director / Principal · AI FinOps, Strategic Procurement & Vendor Risk`), Certifications (`FinOps Certified Practitioner / MBA`), Live Proof Studio URL (`https://mehtama1234.github.io/ai-engineering-portfolio/`), Email.
2. **Summary (2–3 lines max):** Lead with total AI/cloud spend governed, verified percentage cost reduction, and risk-gated vendor onboarding—turning opaque token and GPU bills into predictable, margin-positive unit economics.
3. **FinOps, Capacity & Vendor Risk Toolkit (3 compact lines):**
   - *AI FinOps & Unit Economics:* Per-tenant token attribution, BU chargeback/showback, hard spend caps, prompt-caching/batch/tiered-model arbitrage, gross-margin modeling.
   - *Capacity & Sourcing:* Frontier API committed-spend & PTU negotiations, H100/H200/B200 neocloud vs. hyperscaler TCO, GPU utilization/KV-cache planning, SaaS AI license rationalization.
   - *Vendor Risk (TPRM):* AI vendor intake scorecards, ZDR & subprocessor audits, cryptographic Proof Receipts, exit/portability SLAs, CISO/Legal PO release gates.
4. **Selected FinOps, Capacity & Governance Proof Systems (60% of page):** Map commercial savings and risk controls directly to `ai-platform-mesh`, `inferlens-bench`, `trustplane-firewall`, and `clinical-audit-workbench`.
5. **Education, Certifications & Verification Artifacts (10% of page):** Degree + FinOps/TPRM credentials + link to interactive FinOps/Capacity benchmarks and 31-receipt Command Center.

### Quantified Bullet Blueprints (Mapped to Portfolio & Telemetry Proof Artifacts)

- **`ai-platform-mesh` (Primary Proof — Per-Tenant FinOps Spend Caps, Chargeback & Multi-Provider Arbitrage):**
  - *Blueprint:* "Enforced real-time AI FinOps governance via `ai-platform-mesh` (`93+` tests, `PASS_RELEASE 24/24`), implementing per-tenant token spend caps, automated cost attribution, zero-drop 503 multi-provider failover (preserving vendor negotiating leverage), and downloadable SHA-256 Proof Receipts for TPRM and audit sign-off."
  - *Why it converts:* Proves you don't just analyze stale monthly CSV invoices—you build real-time budget circuit breakers and vendor-portability controls into the AI gateway.
- **`inferlens-bench` (Primary Proof — GPU Capacity Right-Sizing & PTU vs. Self-Hosted TCO):**
  - *Blueprint:* "Built quantitative inference capacity and TCO models grounded in `inferlens-bench`, sizing TTFT/ITL latency envelopes, KV-cache memory utilization, and quantization throughput curves to prevent GPU over-provisioning and validate PTU vs. PAYG breakeven points."
- **`trustplane-firewall` (Secondary Proof — TPRM Security Gating for Third-Party AI Vendors):**
  - *Blueprint:* "Established objective TPRM security acceptance benchmarks using `trustplane-firewall` (`24` tests, `ASR 100% -> 2.38%`, `FPR 0.00%`), requiring prospective AI SaaS and agent vendors to pass empirical prompt-injection and PII-leakage tests before PO release."
- **`clinical-audit-workbench` (Secondary Proof — Regulated Vendor Compliance & Auditability):**
  - *Blueprint:* "Standardized regulated AI vendor onboarding checklists on `clinical-audit-workbench` controls (HIPAA Safe Harbor de-ID + tamper-evident Merkle audit trails), cutting Legal/InfoSec TPRM review cycles while verifying contractual ZDR and data-residency compliance."

---

## 3. Three Executive, Case & FinOps/Procurement Interview Drills

### Drill 1: Stopping a Runaway `$6M/Year` Enterprise Token & Agent Spend Spike (45 min)
- **Prompt:** "Your company's monthly LLM API bill jumped from `$120k` to `$510k` in 90 days—putting the annual run rate at `$6.1M` against a `$2.2M` budget—while product gross margin dropped 600 bps. Engineering says 'usage is growing.' Diagnose the spend spike, implement immediate cost controls without breaking production SLAs, and design the permanent FinOps operating model."
- **Concrete Grading Rubric:**
  - *Granular Cost Attribution & Root-Cause Triage (30%):* Breaks down spend by tenant, feature, model tier, prompt vs. completion token ratio, and retry/loop multipliers—isolating common culprits (unbounded agent loops, sending 40k-token uncached system prompts on every call, routing simple classification to frontier reasoning models, or silent 429/503 retry storms).
  - *Immediate 30-Day Engineering & FinOps Levers (30%):* Deploys tiered model routing (frontier models only for complex reasoning; small/distilled models for extraction/routing), enables prompt caching and async batch APIs (50% discount on non-interactive jobs), caps agent max-steps/tokens, and installs per-tenant spend caps and anomaly circuit breakers (`ai-platform-mesh` pattern).
  - *Unit-Economics & Gross-Margin Restoration (20%):* Shifts KPIs from raw monthly spend to **`$/completed workflow`** and **AI COGS % of ARR**; sets gross-margin guardrails per customer tier so heavy power users cannot invert unit economics.
  - *Chargeback & Budget Governance (20%):* Implements FOCUS-aligned BU showback in Month 1 and hard BU chargeback + automated Slack/PagerDuty spend alerts (50% / 80% / 100% cap) in Month 2.
- **Strong-Hire Signals:**
  - Checks **input-to-output token ratios, cache hit rate, and agent retry counts** before asking vendors for a volume discount—knowing architectural waste often accounts for 40–65% of runaway AI bills.

### Drill 2: Negotiating a `$10M` Multi-Year GPU Capacity & Frontier API Commitment (45 min)
- **Prompt:** "Your enterprise needs to lock in 24 months of inference and fine-tuning capacity. Cloud Provider A offers `$10M` in Provisioned Throughput Units (PTUs) with a rigid 2-year use-it-or-lose-it floor; Neocloud B offers reserved H200 bare-metal clusters 38% cheaper per GPU-hour but weaker regional failover and no SOC 2 Type II yet; Frontier API Vendor C offers PAYG + 20% volume discount. Structure the sourcing strategy and negotiation playbook."
- **Concrete Grading Rubric:**
  - *Workload Segmentation & Utilization Math (30%):* Separates predictable 24/7 baseline traffic (ideal for reserved/PTU commitments at `>=70%` utilization) from spiky/burst traffic (kept on PAYG/serverless) and offline batch/training jobs (ideal for spot or cheaper neocloud capacity)—verifying GPU sizing with `inferlens-bench` KV-cache and throughput math.
  - *Risk-Adjusted TCO & TPRM Gating (25%):* Discounts Neocloud B's 38% headline savings by engineering ops burden, egress fees, failover risk, and SOC 2 gap (requiring SOC 2 remediation or restricting it strictly to non-PII batch/synthetic workloads until certified).
  - *Negotiation Levers & Anti-Lock-In Clauses (25%):* Uses multi-provider gateway portability (`ai-platform-mesh` 0-drop failover) as credible BATNA; negotiates **fungible committed spend** (convertible across model generations as prices drop 50–80%/yr), quarterly true-down/rollover bands, price-protection MFN clauses, and 12-month renewal gates instead of rigid 24-month PTU floors.
  - *Executive Approval & Scenario Modeling (20%):* Presents CFO with Bear / Base / Bull demand scenarios showing downside stranded-capacity risk under each contract structure.
- **Strong-Hire Signals:**
  - Explicitly models **inference price deflation** (frontier token prices falling rapidly year-over-year) and refuses to lock fixed per-token rates or rigid PTU SKUs for 24 months without fungibility.

### Drill 3: TPRM & Shadow-AI Vendor Rationalization Across 18 Overlapping AI Tools (45 min)
- **Prompt:** "Procurement discovers 18 different AI SaaS tools expensed across Sales, Legal, HR, and Engineering (`$2.4M/yr` combined)—including 4 overlapping meeting-transcription bots, 3 coding assistants, and 2 unvetted document-chat startups with unclear data-retention policies. Run a 60-day TPRM and vendor-consolidation program."
- **Concrete Grading Rubric:**
  - *Risk-First Triage & Shadow-AI Containment (30%):* Immediately flags tools ingesting regulated data (PII, PHI, source code, customer contracts) without signed DPAs/ZDR; revokes unvetted OAuth/SSO tokens where risk is critical while providing an approved paved-road alternative so staff do not revert to personal accounts.
  - *Utilization & Value Audit (25%):* Pulls 90-day active-seat and task-completion telemetry across all 18 tools (exposing typical 35–60% shelfware in AI seat add-ons), consolidating down to 1 enterprise-standard tool per category.
  - *Standardized AI TPRM Scorecard (25%):* Enforces a 5-point mandatory PO gate: (1) contractual ZDR + no-training clause, (2) full subprocessor disclosure, (3) empirical security/prompt-injection test results (`trustplane-firewall` benchmark), (4) immutable audit log export (`ai-platform-mesh` / SIEM integration), and (5) clean data-deletion & exit portability SLA.
  - *Savings Reinvestment & Renewal Calendar (20%):* Captures 30–45% hard savings from shelfware elimination and enterprise-tier consolidation, and institutes a quarterly renewal review tied to real adoption telemetry.
- **Strong-Hire Signals:**
  - Audits **active weekly usage vs. paid seats** on bundled SaaS AI add-ons (which often have `<20%` real utilization) before renewing enterprise-wide seat licenses.

---

## 4. Red Flags & Common Failure Modes

| Failure Mode | How Interviewers Catch It | How to Counter It |
|---|---|---|
| **Managing AI spend via monthly invoices instead of telemetry** | Candidate discovers a runaway agent loop 35 days after the fact when the cloud bill arrives. | Enforce real-time per-tenant spend caps, token telemetry, and automated circuit breakers inside the AI gateway (`ai-platform-mesh`). |
| **Buying 2–3 year fixed-SKU PTU/GPU commitments blindly** | Candidate locks in fixed token rates or oversized GPU clusters without modeling utilization or rapid model price deflation. | Right-size baseline vs. burst with `inferlens-bench` capacity math, cap commitments at `<=65%` of proven baseline, and mandate fungible spend across model generations. |
| **Approving enterprise-wide AI seat add-ons without adoption proof** | Candidate buys 5,000 copilot seats at `$30–$50/seat/mo` (`$1.8M–$3M/yr`) when only 15% of staff actively use them. | Start with a 90-day measured pilot, require `>=60%` weekly active usage and workflow cycle-time lift, and reclaim idle seats every 30 days. |
| **Checkbox TPRM that misses subprocessor chains** | Candidate accepts a vendor's SOC 2 badge without checking which third-party LLM APIs receive customer prompts or whether ZDR is enabled downstream. | Audit the full subprocessor chain, verify contractual ZDR end-to-end, and require empirical security/PII test evidence (`trustplane-firewall`). |
| **Optimizing unit price while ignoring gross margin** | Candidate negotiates a 15% token discount while an uncached multi-agent workflow burns 8x more tokens per customer task. | Optimize architecture first (tiered routing, prompt caching, bounded tool loops), then negotiate committed-spend discounts on the clean baseline. |
