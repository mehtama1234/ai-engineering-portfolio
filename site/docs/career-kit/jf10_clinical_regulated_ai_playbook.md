# JF10 Conversion Playbook: Clinical, Healthcare & Regulated AI Engineer

> **Target Track:** `JF10 · Clinical, Healthcare & Regulated AI`  
> **Core Mandate:** Build high-reliability clinical and regulated AI workflows—HIPAA Safe Harbor PHI de-identification, risk-stratified clinical abstention, human-in-the-loop (HITL) clinician sign-off queues, immutable SHA-256 Merkle audit vaults, and FDA 21 CFR Part 11 / EU AI Act evidence packs—that pass hospital InfoSec, IRB/legal, and regulatory audits.

---

## 1. Exact Market Demand & Verified USD Base Band

Grounded in our December 26, 2026 live three-corpus sweep (`fortune-1000-ai-jobs`, `all-market-ai-jobs`, `ai-market-intelligence-atlas`):

- **Market Share:** High-barrier regulated vertical spanning Fortune 1000 healthcare/medtech, clinical SaaS, and European digital health platforms where general-purpose AI engineers frequently stall on HIPAA, BAA, and FDA/MDR compliance.
- **Observed USD Base:** **`$175,000–$255,000` USD base band** across senior-to-principal clinical AI, healthcare ML platform, and regulated AI architecture roles.
- **Why Enterprises Pay a Premium:** In healthcare and life sciences, a single unredacted PHI leak triggers federal breach notification and fines, while an overconfident hallucinated dosage or contraindication creates immediate patient-safety liability. Buyers need engineers who encode clinical safety, abstention, and auditability directly into software architecture.
- **Verified Live Employers & Bands Observed:**
  - **Varian / Siemens Healthineers** — *Senior/Staff Clinical AI & Oncology Systems Engineer* (`$185,000–$245,000` base)
  - **McKesson** — *Director / Principal, Clinical AI & Automation* (`$195,000–$255,000` base)
  - **Doctolib** — *Senior / Staff Clinical AI Engineer (Healthcare Workflows)*
  - **Molina Healthcare** — *Sr. Azure AI Security & Clinical Platform Architect*
  - **UnitedHealth / Optum** · **Epic** · **Abridge** · **Tempus** · **CVS Health**
- **Core Stack Required:** Python, FastAPI, HL7 FHIR / EHR integration patterns, HIPAA Safe Harbor 18-identifier PHI de-identification, risk-stratified abstention, durable HITL review queues (SQLite/PostgreSQL), immutable SHA-256 Merkle audit chains, FDA 21 CFR Part 11 electronic signatures/audit trails, EU AI Act Annex IV technical documentation, BAA/VPC isolation, and grounded RAG (`vericite-rag`).

---

## 2. Tailored 1-Page Resume Structure & Bullet Blueprints

### Recommended 1-Page Layout
1. **Header (3 lines):** Name, Role Title (`Senior Clinical & Regulated AI Systems Engineer`), GitHub, Live Compliance & Audit Workbench URL (`https://mehtama1234.github.io/ai-engineering-portfolio/compliance.html`), Email.
2. **Summary (2 lines max):** Lead with deterministic PHI de-identification (HIPAA Safe Harbor), risk-stratified clinical abstention, durable HITL sign-off queues, and regulator-ready cryptographic audit packs (21 CFR Part 11 / EU AI Act).
3. **Clinical & Regulated AI Stack (3 compact lines):**
   - *Privacy & Boundary Defense:* HIPAA Safe Harbor 18-identifier redaction, Luhn/regex/NER PHI scrubbing, zero-leak memory-only BYOK/VPC routing, HMAC MCP tool firewalls.
   - *Clinical Grounding & HITL:* Hybrid BM25 + dense RRF retrieval, span-level citation verification, risk-stratified abstention, durable SQLite/PostgreSQL clinician sign-off queues.
   - *Regulatory Assurance:* FDA 21 CFR Part 11 audit trails, EU AI Act Annex IV evidence packs, SHA-256 Merkle audit vaults, versioned `policy_versions` rollback, CI safety release gates.
4. **Selected Regulated & Clinical Systems (60% of page):** Lead with `clinical-audit-workbench`, `vericite-rag`, and `trustplane-firewall`, backed by `ai-platform-mesh` for zero-leak VPC/BYOK control plane and CI release gates.
5. **Education & Verification Artifacts (10% of page):** Degree + link to 31-receipt Merkle Command Center, Compliance Workbench, and 7/7 Green CI repos.

### Quantified Bullet Blueprints (Mapped to Flagship Repos)

- **`clinical-audit-workbench` (Primary Proof — HIPAA Safe Harbor, HITL Queue & Merkle Vault):**
  - *Blueprint:* "Built `clinical-audit-workbench` (`21` automated tests), a regulated clinical decision-support and governance workbench featuring deterministic HIPAA Safe Harbor PHI de-identification, risk-stratified clinical abstention, a durable SQLite clinician HITL sign-off queue, an immutable SHA-256 Merkle audit vault, and 1-click FDA 21 CFR Part 11 / EU AI Act ZIP evidence pack exports."
  - *Why it converts:* Proves you ship concrete, inspectable regulatory software primitives—not slide-deck compliance promises.
- **`vericite-rag` (Primary Proof — Clinical Guideline Grounding & Abstention):**
  - *Blueprint:* "Engineered `vericite-rag` (`22` tests, `Recall@5=0.9722`, `MRR=1.0000`) with hybrid BM25 + dense RRF search, span-level citation verification, and calibrated abstention to anchor clinical summaries in exact formulary/guideline clauses and abstain when evidence is absent or conflicting."
- **`trustplane-firewall` (Primary Proof — Inline PHI Redaction & Injection Shield):**
  - *Blueprint:* "Deployed `trustplane-firewall` (`24` tests), an OpenAI-compatible reverse proxy enforcing inline obfuscation-aware prompt-injection defense and Luhn/regex PII/PHI scrubbing (`ASR 100% -> 2.38%`, `FPR 0.00%` on a `74`-probe adversarial suite)."
- **`ai-platform-mesh` (Secondary Proof — Zero-PHI-Leak CI Gate & Versioned Policy Audit):**
  - *Blueprint:* "Hardened `ai-platform-mesh` (`93+` tests, `PASS_RELEASE 24/24`, `0` PHI leaks, `p95 ~41 ms`) with memory-only BYOK routing, `policy_versions` immutable change history, and `replay_runs` regression diffing for hospital InfoSec clearance."

---

## 3. Three System-Design & War-Room Interview Drills

### Drill 1: Designing a HIPAA-Compliant Clinical Chart-Summarization & Prior-Auth Assistant (45 min)
- **Prompt:** "A 14-hospital network wants an AI assistant that reads unstructured EHR clinical notes, lab results, and payer policies to draft prior-authorization packets for nurses to review. Design the architecture so it passes Hospital InfoSec, prevents PHI leakage to external model logs, handles missing/ambiguous evidence safely, and produces FDA/payer-auditable sign-off records."
- **Concrete Grading Rubric:**
  - *PHI Boundary & De-Identification (30%):* Enforces VPC-isolated inference (BAA-covered Bedrock/Azure or on-prem vLLM) AND defense-in-depth Safe Harbor PHI de-identification/tokenization (`clinical-audit-workbench` + `trustplane-firewall`) before any non-BAA boundary; zero raw PHI in application logs, metrics, or traces.
  - *Clinical Grounding & Risk-Stratified Abstention (25%):* Uses hybrid retrieval (`vericite-rag`) with exact span citations back to EHR note timestamps and payer policy clauses; routes high-risk/ambiguous cases (e.g., oncology dosing, conflicting lab values, missing pathology) to explicit abstention / mandatory specialist review.
  - *Durable HITL & 21 CFR Part 11 Auditability (25%):* Implements a durable clinician review queue capturing reviewer ID, role, timestamp, diff between AI draft and clinician-edited final text, reason code for overrides, and an append-only SHA-256 Merkle audit chain.
  - *Change Control & Validation (20%):* Treats prompt, retrieval index, and model checkpoint updates as versioned software releases (`policy_versions` + `replay_runs`) requiring clinical QA sign-off on a golden chart set before promotion.
- **Strong-Hire Signals:**
  - Explicitly notes **automation bias** (busy clinicians rubber-stamping AI drafts) and designs the HITL UI to highlight low-confidence fields, missing criteria, and clickable source spans rather than presenting a wall of polished prose.
  - Separates **SaMD (Software as a Medical Device)** diagnostic claims from **clinical decision support / administrative drafting** scope, explaining how wording and workflow design affect FDA regulatory classification.

### Drill 2: War-Room — Audit Found Unredacted Patient MRNs in Trace Logs and a Silent Policy Regression (45 min)
- **Prompt:** "During a quarterly compliance audit, InfoSec discovers two issues: (1) patient Medical Record Numbers (MRNs) and dates of birth appeared in debug telemetry for 6 days after a new ingestion connector shipped, and (2) an automated prompt update silently lowered the abstention threshold on pediatric dosing queries. Lead the incident response and systemic remediation."
- **Concrete Grading Rubric:**
  - *Containment & Breach Protocol (25%):* Immediately disables verbose payload logging, snapshots affected log partitions for legal/privacy forensics (without spreading PHI further), rolls back the prompt via `policy_versions`, and notifies Privacy/Compliance Officer within internal SLA for HIPAA breach risk assessment.
  - *Root-Cause Analysis (25%):* Identifies (1) missing centralized egress/log scrubbing middleware (new connector bypassed the redaction proxy) and (2) un-gated prompt edits shipped without a risk-stratified clinical regression suite.
  - *Architectural Hardening (30%):* Enforces **architectural chokepoints**—every LLM call and log sink must traverse the PHI redaction proxy (`trustplane-firewall` / `clinical-audit-workbench` Safe Harbor scrubber) with structured log allowlists (log hashes/IDs, never raw note text); enforces immutable `policy_versions` with mandatory CI `PASS_RELEASE` + clinical-safety holdout approval.
  - *Evidence & Regulator Readiness (20%):* Generates a signed post-incident evidence pack documenting exact exposure window, affected record count, Merkle-verified remediation timestamp, and new automated regression tests blocking MRN/DOB leaks (`0` PHI leaks verified in CI).
- **Strong-Hire Signals:**
  - Insists on **allowlist-based telemetry** (only explicitly non-PHI fields like `request_id`, `latency_ms`, `policy_version`, `chunk_sha256` may be logged) rather than relying solely on regex denylists to clean free-text debug logs.

### Drill 3: Designing an FDA 21 CFR Part 11 & EU AI Act Evidence Pack Pipeline (45 min)
- **Prompt:** "Your medical-device AI subsidiary (similar to Varian/Siemens Healthineers) is preparing for an external regulatory audit covering both US FDA 21 CFR Part 11 and EU AI Act high-risk technical documentation. Engineering currently has scattered Jira tickets, MLflow runs, and raw Postgres logs. Design the automated compliance-evidence pipeline."
- **Concrete Grading Rubric:**
  - *Traceability Matrix (25%):* Links every production decision back to a complete lineage tuple: `(input_hash, retrieved_guideline_hashes, model_checkpoint_sha, policy_version, abstention_score, clinician_signoff_id, timestamp)`.
  - *Tamper-Evidence & Electronic Signatures (30%):* Stores audit records in an append-only ledger chained via SHA-256 Merkle roots (`clinical-audit-workbench` pattern), with authenticated clinician sign-offs binding identity, timestamp, and intent (Approve/Modify/Reject) per 21 CFR Part 11.
  - *Automated Continuous Compliance (25%):* Generates deterministic, self-contained ZIP evidence packs (manifest, Merkle proof verification script, CI test/red-team results, model card, subgroup performance metrics, and change-control log) directly from CI/production APIs.
  - *Subgroup & Drift Monitoring (20%):* Tracks calibration, abstention rate, and clinician override rate stratified by site, modality, and patient demographic subgroup to surface post-market drift early.
- **Strong-Hire Signals:**
  - Emphasizes **clinician override rate** as the highest-signal live clinical safety metric—a sudden spike in overrides on a specific site or CPT code often reveals EHR formatting drift weeks before formal incident reports arrive.

---

## 4. Red Flags & Common Failure Modes

| Failure Mode | How Interviewers Catch It | How to Counter It |
|---|---|---|
| **Treating HIPAA as "just sign a BAA"** | Candidate assumes a cloud BAA solves privacy, ignoring raw PHI leaking into Datadog/Sentry logs, prompt caches, or eval exports. | Enforce allowlist-only telemetry, Safe Harbor PHI scrubbing (`clinical-audit-workbench`), and zero-PHI-leak CI assertions (`ai-platform-mesh`). |
| **Uniform abstention across all risk tiers** | Candidate uses one flat confidence threshold for administrative scheduling and oncology medication questions alike. | Implement **risk-stratified abstention**: stricter thresholds and mandatory clinician HITL sign-off for high-acuity clinical categories. |
| **Ignoring automation bias in HITL UX** | Candidate adds a generic "Approve" button without inline citations, diffs, or uncertainty highlights. | Surface exact quoted source spans (`vericite-rag`), highlight missing evidence explicitly, and log clinician edit diffs and override reasons. |
| **Mutable audit logs** | Candidate stores review events in a normal writable SQL table where rows can be silently updated or deleted. | Use append-only tables anchored by a SHA-256 Merkle audit chain and exportable verification packs (`clinical-audit-workbench`). |
| **Unversioned prompt/model changes in prod** | Candidate lets product managers tweak clinical prompts live without regression testing or change-control logs. | Require Git-backed `policy_versions`, `replay_runs` shadow evaluation on golden clinical charts, and recorded approval before promotion. |
