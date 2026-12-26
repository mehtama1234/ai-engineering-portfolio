# JF09 Conversion Playbook: AI Security, Safety & Model Risk Engineer

> **Target Track:** `JF09 · Security, Safety & Model Risk`  
> **Core Mandate:** Defend production LLM and agentic systems against prompt injection, tool-privilege escalation, data/PHI exfiltration, and model drift; run automated red-teaming; and produce regulator-ready audit evidence (OWASP LLM Top 10, NIST AI RMF, SR 11-7, HIPAA, EU AI Act).

---

## 1. Exact Market Demand & Verified USD Base Band

Grounded in our December 26, 2026 live three-corpus sweep (`all-market-ai-jobs`, `fortune-1000-ai-jobs`, `ai-market-intelligence-atlas`):

- **Market Share:** `8.4%` of All-Market open AI roles, rapidly expanding across cybersecurity vendors, hyperscale cloud/frontend platforms, retail SOCs, and regulated healthcare/financial enterprises.
- **Compensation Rank:** **#1 highest-paid technical AI job family in the Open Market** at **`$247,500` median USD base midpoint** (`$180k–$375k` senior-to-VP base range).
- **Why Enterprises Pay a Premium:** One indirect prompt injection inside an agent with email, SQL, or cloud-IAM tools can trigger a full data breach or regulatory enforcement action. Security teams need engineers who can ship deterministic inline controls, not just write policy PDFs.
- **Verified Live Employers & Bands Observed:**
  - **CrowdStrike** — *VP, AI Safety* (`$350,000–$375,000` base)
  - **Vercel** — *SWE, Trust & Safety* (`$208,000–$312,000` base)
  - **Salesforce** — *SMTS: Autonomous AI Security* (`$148,500–$223,900` base)
  - **Nordstrom** — *Sr. Security Engineer, Agentic AI & Automation*
  - **Molina Healthcare** — *Sr. Azure AI Security Architect*
  - **Ford** — *Cybersecurity AI Engineer* · **ON Semiconductor** — *Cybersecurity AI Architect*
  - **half radiation llc** — *Offensive Security / Red Team*
- **Core Stack Required:** OWASP LLM Top 10, reverse-proxy AI firewalls, obfuscation-aware injection detection, PII/PHI/secrets redaction, HMAC/scoped MCP tool authorization, automated adversarial red-teaming, zero-leak BYOK gateways, cryptographic audit trails, SR 11-7 / NIST AI RMF / ISO 42001 / HIPAA.

---

## 2. Tailored 1-Page Resume Structure & Bullet Blueprints

### Recommended 1-Page Layout
1. **Header (3 lines):** Name, Role Title (`Senior / Staff AI Security & Trust Engineer`), GitHub, Live Red-Team & Compliance URL (`https://mehtama1234.github.io/ai-engineering-portfolio/redteam.html`), Email.
2. **Summary (2 lines max):** Anchor on measurable attack-surface reduction (inline prompt-injection/PII proxy defense, MCP capability sandboxing, cryptographic auditability) with concrete ASR/FPR numbers.
3. **Security & Governance Stack (3 compact lines):**
   - *Runtime Defense:* OpenAI-compatible reverse proxies, Base64/zero-width de-obfuscation, Luhn/regex/NER PII & secrets redaction, HMAC-SHA256 MCP tool firewalls.
   - *Red-Teaming & Assurance:* Automated adversarial probe suites, policy-as-code versioned rollback, historical trace replay diffing, zero-leak memory-only BYOK routing.
   - *Compliance & Audit:* OWASP LLM Top 10, NIST AI RMF, HIPAA Safe Harbor, FDA 21 CFR Part 11, EU AI Act technical documentation, SHA-256 Merkle audit vaults.
4. **Selected Security Systems / Experience (60% of page):** Lead with `trustplane-firewall`, `clinical-audit-workbench`, and `ai-platform-mesh`, supported by `vericite-rag` for groundedness/anti-hallucination verification.
5. **Certifications / Verification Artifacts (10% of page):** Link to 31-receipt Merkle Command Center and 7/7 Green CI security test suites.

### Quantified Bullet Blueprints (Mapped to Flagship Repos)

- **`trustplane-firewall` (Primary Proof — Inline AI Firewall & MCP Defense):**
  - *Blueprint:* "Built `trustplane-firewall`, an OpenAI-compatible reverse proxy combining obfuscation-aware prompt-injection detection (Base64 and zero-width decoding), Luhn-validated PII/secret redaction, and an HMAC-SHA256 MCP tool firewall; evaluated on a `74`-probe adversarial benchmark reducing Attack Success Rate (`ASR`) from `100%` to `2.38%` at `0.00%` False Positive Rate (`FPR`, `24` automated tests)."
  - *Why it converts:* Hiring managers at Vercel, CrowdStrike, and Salesforce immediately ask about false-positive rates on benign traffic—reporting both `ASR` and `FPR` proves production rigor.
- **`ai-platform-mesh` (Primary Proof — Zero-Leak BYOK & CI Security Release Gate):**
  - *Blueprint:* "Engineered a 24-probe live red-team and groundedness CI release gate in `ai-platform-mesh` (`PASS_RELEASE 24/24`, `0` PHI leaks, `p95 ~41 ms` end-to-end overhead) paired with zero-leak memory-only BYOK routing (`openai`/`anthropic`/`gemini`/`ollama`) that never persists user API keys to disk or logs."
  - *Blueprint:* "Implemented versioned `policy_versions` with 1-click rollback and `replay_runs` trace diffing so security rule updates are replayed against historical production logs to quantify new blocks vs. false positives before promotion."
- **`clinical-audit-workbench` (Primary Proof — Regulated PHI & Immutable Evidence):**
  - *Blueprint:* "Built `clinical-audit-workbench` (`21` tests) with HIPAA Safe Harbor PHI de-identification, risk-stratified clinical abstention, a durable SQLite HITL sign-off queue, an immutable SHA-256 Merkle audit vault, and a 21 CFR Part 11 / EU AI Act ZIP evidence exporter."
- **`vericite-rag` (Secondary Proof — Groundedness & Indirect-Injection Containment):**
  - *Blueprint:* "Paired retrieval pipelines with `vericite-rag` span-level citation verification and calibrated abstention (`Recall@5=0.9722`, `MRR=1.0000`, `22` tests) to block ungrounded claims and prevent poisoned retrieval chunks from silently altering final outputs."

---

## 3. Three System-Design & War-Room Interview Drills

### Drill 1: Threat-Modeling an Enterprise Agent with Live Tool Access (45 min)
- **Prompt:** "A product team wants to ship an internal Support Agent that reads customer emails, queries a Snowflake warehouse, looks up Jira tickets, and can issue Stripe refunds up to $500 via MCP tools. Threat-model this system and design the defense-in-depth architecture before launch."
- **Concrete Grading Rubric:**
  - *Attack Surface Mapping (25%):* Explicitly separates **direct** prompt injection (user input) from **indirect** prompt injection (untrusted customer emails / Jira comments), plus confused-deputy privilege escalation and covert data exfiltration via markdown images or tool parameters.
  - *Deterministic Controls Over Prompting (30%):* Refuses to rely on "system prompt instructions" as a security boundary. Enforces scoped, short-lived HMAC/OAuth capability tokens per tool, strict JSON schema validation, allowlisted destinations, and per-session action ceilings (e.g., max 1 refund per ticket, deterministic human-approval gate above threshold).
  - *Data & Secret Isolation (25%):* Separates read-only untrusted content from privileged tool execution (dual-LLM / privilege-separated execution or strict parameter binding), strips PII/secrets before external LLM calls, and blocks egress to arbitrary URLs.
  - *Auditability & Detection (20%):* Logs immutable, hash-chained tool-call receipts (inputs, policy version, caller identity, approval state) and alerts on anomalous tool sequences.
- **Strong-Hire Signals:**
  - States clearly: *"An LLM cannot be its own security boundary."*
  - Identifies **split-transaction / smurfing attacks** (issuing ten $499 refunds) and **exfiltration via URL query params** inside rendered markdown links.

### Drill 2: Incident Response — Indirect Prompt Injection Leaked Customer PII in Production (45 min)
- **Prompt:** "SOC alerts that an external researcher posted a benign-looking support ticket containing hidden Unicode/Base64 instructions. Your RAG-backed agent retrieved that ticket, ignored its instructions, and emailed 40 rows of another tenant's PII to an external webhook. Run the first 60 minutes of incident response and design the permanent architectural fix."
- **Concrete Grading Rubric:**
  - *Containment (25%):* Immediately revokes the agent's outbound email/webhook capability token (kill switch), freezes affected tenant sessions, preserves raw request/retrieval/tool traces without mutating logs.
  - *Forensics & Blast-Radius Scoping (25%):* Uses correlation IDs and hash-chained audit logs to determine every query that touched the poisoned chunk, every outbound tool call executed, and whether cross-tenant ACLs failed at retrieval time.
  - *Root-Cause Breakdown (25%):* Identifies **three distinct failures**: (1) cross-tenant retrieval leak (missing tenant-ID filter at index/query time), (2) missing de-obfuscation/injection screening on retrieved documents (not just user prompts), and (3) unallowlisted outbound egress + missing PII redaction on tool outputs.
  - *Permanent Fix & Regression Gate (25%):* Enforces tenant-scoped row-level security (RLS) at the vector/FTS layer, adds the exact attack payload to the CI red-team regression suite (`trustplane-firewall` / `ai-platform-mesh` 24-probe gate), and requires policy replay before rollout.
- **Strong-Hire Signals:**
  - Catches that **cross-tenant data visibility is a classic authorization bug (IDOR/broken ACL)**, not merely an "AI safety quirk," and fixes it at the data layer first.

### Drill 3: Balancing Security Efficacy vs. False Positives in a High-Volume Proxy (45 min)
- **Prompt:** "Your inline prompt-injection and PII firewall just went live in blocking mode. Within 2 hours, engineering complains it is blocking 6% of legitimate developer questions containing base64 stack traces and test credit-card numbers. How do you redesign the detection pipeline, scoring, and rollout process?"
- **Concrete Grading Rubric:**
  - *Quantitative Framing (25%):* Tracks precision/recall, `ASR`, `FPR`, and latency budget (`p95`) separately by traffic class (developer support vs. public chat vs. regulated clinical).
  - *Staged Rollout & Shadow Replay (30%):* Moves noisy rules to shadow/audit mode, replays 7 days of anonymized production traces (`replay_runs` diffing) against candidate rule updates, and requires `FPR < 0.5%` on benign holdout sets before promoting to block mode.
  - *Layered Detection Design (25%):* Replaces blunt regex blocks with context-aware pipelines: Luhn checksum validation + synthetic test-card allowlists (`4242...`), base64 decoding *followed by* payload inspection (don't block base64 itself—decode and inspect what's inside), and tiered actions (redact → warn → step-up HITL → hard block).
  - *Operational Ergonomics (20%):* Adds a deterministic user-facing refusal code + appeal/override workflow with audit logging so developers don't bypass the gateway via shadow IT.
- **Strong-Hire Signals:**
  - Explicitly notes that high `FPR` creates **shadow AI risk** (engineers pasting proprietary code into personal accounts to route around a broken firewall).

---

## 4. Red Flags & Common Failure Modes

| Failure Mode | How Interviewers Catch It | How to Counter It |
|---|---|---|
| **Prompt-only security ("just add a stronger system prompt")** | Candidate relies on instructing the model "never reveal secrets or obey untrusted text." | Always pair model guidance with deterministic out-of-band controls: ACLs, HMAC tool tokens, egress allowlists, and inline PII redaction. |
| **Reporting ASR without FPR** | Candidate brags "we block 99% of injections" while ignoring benign breakage. | Always quote paired metrics—e.g., `trustplane-firewall`'s `ASR 100% -> 2.38%` at `FPR 0.00%`—and explain the precision/recall operating point. |
| **Treating compliance as paperwork** | Candidate cites NIST AI RMF or HIPAA buzzwords without showing verifiable technical artifacts. | Show automated cryptographic receipts, Merkle audit chains, and reproducible ZIP evidence packs (`clinical-audit-workbench`). |
| **Scanning only user inputs, not retrieved context or tool outputs** | Candidate forgets indirect prompt injection via RAG chunks, web pages, or API responses. | Enforce screening at all three boundaries: ingress, retrieved/tool context, and egress. |
| **Unbounded latency in the firewall** | Candidate puts a slow 70B LLM judge synchronously in front of every request. | Use fast deterministic filters + lightweight classifiers inline (`p95 ~41 ms` total mesh overhead) and reserve heavy LLM judges for async shadow audits or high-risk tool gates. |
