# JF11 Conversion Playbook: Forward-Deployed AI Architect & Solutions Engineer

> **Target Track:** `JF11 · Forward-Deployed & AI Solutions / GTM Engineering`  
> **Core Mandate:** Embed directly with enterprise buyers to scope high-ROI AI workflows, wire LLMs and agents into messy CRM/ERP/VPC environments, ship a verifiable production proof in 30–90 days, clear InfoSec/procurement gates, and feed field gaps back to core product engineering.

---

## 1. Exact Market Demand & Verified USD Base Band

Grounded in our December 26, 2026 live three-corpus sweep (`all-market-ai-jobs`, `fortune-1000-ai-jobs`, `ai-market-intelligence-atlas`):

- **Market Share:** **`14.0%` of All-Market open AI roles (#3 largest family!)** and `3.9%` of Fortune 1000 AI roles—the primary bridge between AI platform vendors/consultancies and traditional enterprises.
- **Observed USD Base:** **`$204,487` Fortune 1000 median base** (`$161,875` open-market median base), frequently paired with **`+15%–25%` variable/OTE** tied to production deployments and expansion.
- **Why Enterprises Hire Aggressively Here:** Most enterprises are stuck in "pilot purgatory." They don't need another slide deck—they need an engineer who can sit with a VP of Ops on Monday, connect to Snowflake/Salesforce/VPC by Wednesday, pass InfoSec review by Week 3, and prove measurable dollar ROI by Day 60.
- **Verified Live Employers & Bands Observed:**
  - **Salesforce** — *Expert Agent Builder, Forward Deployed Engineering* (`$157,600–$287,900` base); *FDE Senior* (`$148,500–$223,900` base)
  - **Provectus** — *Sr. FDE AI Architect (Claude, AWS)* (`$180,000–$250,000` base)
  - **Camunda** — *AI Process FDE* (`$131,100–$211,400` base)
  - **CDW** — *Principal Solutions Engineer* (`$164,000–$231,100` base)
  - **Insight Enterprises** · **Chooch AI** · **Theodo** · **SFEIR** · **Capco** · **adesso**
- **Core Stack Required:** Python, TypeScript, REST/GraphQL, SSO/OIDC/RBAC, VPC/PrivateLink networking, Anthropic Claude / AWS Bedrock / Azure OpenAI, Salesforce/SAP/ServiceNow/Snowflake connectors, live executive demos, ROI modeling, and InfoSec/DPA objection handling.

---

## 2. Tailored 1-Page Resume Structure & Bullet Blueprints

### Recommended 1-Page Layout
1. **Header (3 lines):** Name, Role Title (`Senior Forward-Deployed AI Architect`), GitHub, Live Interactive Studio & Executive One-Pager (`https://mehtama1234.github.io/ai-engineering-portfolio/one-pager.html`), Email.
2. **Summary (2 lines max):** Lead with time-to-production (30–90 day enterprise deployments), VPC/InfoSec readiness (zero-leak BYOK, audit receipts), and business-metric ownership (deflection rate, handle-time reduction, cost-per-case).
3. **Enterprise Deployment Stack (3 compact lines):**
   - *Cloud & Integration:* AWS Bedrock, Azure OpenAI, Anthropic Claude, FastAPI/TypeScript, REST/GraphQL, SSO/OIDC RBAC, Docker/Cloud Run/VPC deployment.
   - *Grounded AI & Governance:* Hybrid RAG with citation verification, HIPAA/PII redaction, zero-leak BYOK gateways, SHA-256 audit receipts, per-tenant FinOps metering.
   - *Customer & GTM Execution:* Executive discovery, 45-minute live customer-document prototyping, InfoSec/CISO architecture reviews, build-vs.-buy TCO modeling.
4. **Selected Deployable Systems / Field Engagements (60% of page):** Lead with `ai-platform-mesh` (Embedded Mode + Upload Your Own Document + Proof Receipts), `vericite-rag`, and `clinical-audit-workbench` (regulated buyer proof), backed by `inferlens-bench` for TCO/capacity sizing.
5. **Executive & Technical Assets (10% of page):** Link to 12-slide interactive architecture deck, 1-page executive tear-sheet, and live GitHub Pages showcases.

### Quantified Bullet Blueprints (Mapped to Flagship Repos)

- **`ai-platform-mesh` (Primary Proof — Instant Customer Demo & InfoSec Clearance):**
  - *Blueprint:* "Built `ai-platform-mesh` with single-container Embedded Mode (`PLATFORM_MESH_MODE=embedded`) for 1-command Fly.io / Render / Cloud Run customer pilots, live `POST /v1/mesh/ingest` ('Upload Your Own Document') workflows, downloadable SHA-256 Proof Receipts (JSON/HTML), and zero-leak memory-only BYOK LLM routing (`openai`/`anthropic`/`gemini`/`ollama`) that passes enterprise InfoSec reviews with zero persisted credentials."
  - *Blueprint:* "Automated pre-deployment assurance via a 24-probe red-team and groundedness release gate (`PASS_RELEASE 24/24`, `0` PHI leaks, `p95 ~41 ms`) plus per-tenant FinOps spend caps and CSV/JSON chargeback ledgers (`93+` tests, 7/7 Green CI)."
- **`vericite-rag` (Primary Proof — Customer Document Groundedness):**
  - *Blueprint:* "Delivered `vericite-rag` (FastAPI + SQLite FTS5 BM25 + SVD dense hybrid retrieval with RRF, span-level citation verification, and calibrated abstention; `Recall@5=0.9722`, `MRR=1.0000`, `22` tests) to eliminate unverified answers in high-stakes enterprise knowledge workflows."
- **`clinical-audit-workbench` (Primary Proof — Regulated Vertical Deployment):**
  - *Blueprint:* "Architected `clinical-audit-workbench` (`21` tests) featuring HIPAA Safe Harbor PHI de-identification, risk-stratified abstention, a durable SQLite human-in-the-loop sign-off queue, and 21 CFR Part 11 / EU AI Act ZIP audit exports—unblocking healthcare and life-sciences procurement cycles."
- **`inferlens-bench` (Secondary Proof — Buyer TCO & Latency Sizing):**
  - *Blueprint:* "Used `inferlens-bench` (`20` tests) to model customer TTFT/ITL SLOs, GPU/API cost curves, and multi-provider failover tradeoffs during pre-sales architecture scoping."

---

## 3. Three Customer-Facing & System-Design Interview Drills

### Drill 1: Ambiguous Executive Discovery & 30-Day Pilot Scoping (45 min)
- **Prompt:** "Role-play: I am the VP of Claims Operations at a Fortune 500 insurer. We have 1,400 adjusters spending 18 minutes per claim reading PDFs, policy docs, and repair estimates. Our CEO wants 'Agentic AI' in production by end of quarter, but Legal is terrified of hallucinations and IT says our core claims system has no modern API. Scope our 30-day pilot."
- **Concrete Grading Rubric:**
  - *Discovery & Narrowing (25%):* Asks sharp clarifying questions first—baseline error rate, which 20% of claim types drive 80% of volume, read-only vs. write-back requirements, and who owns sign-off (Ops + InfoSec + Legal). Refuses to boil the ocean.
  - *Pragmatic Wedge Architecture (25%):* Proposes a **human-in-the-loop (HITL) decision-support wedge** for Phase 1 (auto-extract + grounded citations + confidence score + 1-click adjuster approve/edit) rather than autonomous payout, sidestepping legacy write-API blockers while proving measurable handle-time savings.
  - *De-Risking Legal & InfoSec (25%):* Brings concrete controls to the table on Day 1: VPC/Bedrock or zero-leak BYOK, PII redaction, span-level citations (`vericite-rag` pattern), calibrated abstention on low-confidence claims, and downloadable SHA-256 audit receipts.
  - *Success Criteria & Exit Gate (25%):* Defines a written 30-day scorecard before writing code (e.g., 50-claim golden eval set graded by senior adjusters, citation accuracy >= 98%, median handle time reduced >= 35%, InfoSec sign-off complete).
- **Strong-Hire Signals:**
  - Explicitly asks **"What happens when the model is wrong?"** and designs the adjuster override UX + audit trail before discussing model selection.
  - Translates technical metrics (`Recall@5`, `p95 latency`) into P&L terms (`minutes saved per claim * claim volume * loaded adjuster hourly rate`).

### Drill 2: Live 45-Minute Rapid Prototype & Customer-Doc Walkthrough (45 min)
- **Prompt:** "Here is a messy 12-page customer SOP PDF and a CSV of 30 support tickets. In 45 minutes, build and demo a working prototype that ingests the SOP, answers incoming tickets with exact section citations, refuses out-of-scope questions, and logs token cost per ticket."
- **Concrete Grading Rubric:**
  - *Time-Boxed Execution (25%):* Gets an end-to-end vertical slice working by minute 20 (ingest → hybrid search → cited answer → JSON receipt) before polishing UI or edge cases.
  - *Groundedness & Abstention (30%):* Explicitly demonstrates **both** a valid in-scope ticket (with exact quoted span + section ID) and an adversarial/out-of-scope ticket where the system cleanly abstains instead of guessing.
  - *Production Awareness (25%):* Shows structured error handling, latency/token cost per request, and zero hardcoded API keys (environment or memory-only BYOK).
  - *Executive Storytelling (20%):* Closes with a 3-minute layman-readable demo framed around buyer outcomes, followed by an honest list of what is mocked today vs. what hardens in Weeks 2–4 (SSO, VPC peering, CI evals).
- **Strong-Hire Signals:**
  - Never fakes an answer or hides a failure during the live demo; shows the raw retrieval chunks and abstention threshold live so technical evaluators trust the prototype.

### Drill 3: Handling Hostile CISO & Procurement Architecture Objections (45 min)
- **Prompt:** "You are pitching a $400k annual AI deployment to a bank's CISO and Enterprise Architect. They hit you with four blockers: (1) 'Will our data train the vendor's model?', (2) 'Our data cannot leave our AWS VPC', (3) 'How do we prove to regulators why the AI gave answer X six months ago?', and (4) 'How do we stop one rogue team from burning $50k in tokens over a weekend?'"
- **Concrete Grading Rubric:**
  - *Blocker 1 — Data Retention (25%):* Distinguishes zero-data-retention (ZDR) enterprise agreements, Bedrock/Azure private endpoints, and memory-only BYOK gateways; confirms zero training on customer payloads and zero secret persistence.
  - *Blocker 2 — VPC Residency (25%):* Draws a clean VPC deployment topology (PrivateLink / VPC endpoints, single-container deployable runtime inside customer cloud, outbound egress allowlist, KMS customer-managed encryption keys).
  - *Blocker 3 — 6-Month Audit Reproducibility (25%):* Specifies immutable receipts recording exact prompt hash, retrieved chunk hashes, model/checkpoint ID, `policy_version`, and SHA-256 Merkle chain (`clinical-audit-workbench` / `ai-platform-mesh` pattern) exportable as a regulator ZIP pack.
  - *Blocker 4 — Runaway Spend Control (25%):* Shows hard per-tenant/per-BU token and dollar caps enforced at the gateway layer, real-time alerts at 50%/80%/100%, and automated fallback to a cheaper model or graceful 429 throttle.
- **Strong-Hire Signals:**
  - Answers every CISO question with **verifiable engineering artifacts** (architecture diagram, live receipt JSON, CI test log) rather than vague sales assurances ("our platform is compliant").

---

## 4. Red Flags & Common Failure Modes

| Failure Mode | How Interviewers Catch It | How to Counter It |
|---|---|---|
| **Demo-ware that dies on customer data** | Candidate shows pre-canned happy-path prompts that break when the interviewer uploads a real PDF. | Build every demo around live `Upload Your Own Document` ingestion (`ai-platform-mesh`) with explicit abstention on missing evidence. |
| **Over-engineering Week 1** | Candidate proposes a 6-month fine-tuning + custom Kubernetes cluster roadmap for a 30-day pilot. | Start with hybrid RAG + prompt/policy controls + managed VPC inference in Week 1; graduate to fine-tuning (`dataforge-align`) or self-hosted vLLM (`inferlens-bench`) only when evals or unit economics prove the need. |
| **Hand-waving InfoSec & procurement** | Candidate says "our security team will handle the questionnaire later." | Lead proactively with VPC residency, PII redaction, zero-leak BYOK, and cryptographic audit receipts during the first architecture call. |
| **Forgetting the product feedback loop** | Candidate behaves like a one-off custom agency writing throwaway client scripts. | Explain how field workarounds (e.g., an SAP connector or new red-team probe) are generalized into reusable platform primitives and fed back to core engineering. |
| **Talking only to engineers—or only to executives** | Candidate either drowns a VP in embedding dimensions or fails a Staff Engineer's VPC/auth whiteboard. | Practice dual-altitude delivery: open with a 2-minute business ROI + risk summary, then drop cleanly into exact APIs, latency numbers, and security boundaries when asked. |
