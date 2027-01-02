# JF04 Conversion Playbook: Agentic & Harness Engineer

> **Target Track:** `JF04 · Agents & Autonomous Coding`  
> **Core Mandate:** Build reliable multi-step tool-using AI agents, execution sandboxes, context/memory managers, MCP permission proxies, and deterministic trajectory evaluation harnesses that take real actions inside production software, SOCs, or ERPs without looping, hallucinating, or blowing up token budgets.

---

## 1. Exact Market Demand & Verified USD Base Band

Grounded in our December 26, 2026 live three-corpus sweep (`all-market-ai-jobs`, `fortune-1000-ai-jobs`, `ai-market-intelligence-atlas`):

- **Market Share:** **`15.1%` of All-Market open AI roles (#2 largest and fastest-growing family!)** and `9.3%` of Fortune 1000 AI roles.
- **Bimodal Compensation Reality (Critical Distinction):**
  - Overall blended open-market median is `$133,750` because low-code workflow admin roles (`n8n` / `Zapier` / `$100k–$140k`) share the "AI Agent" keyword.
  - **Production Agent / Harness Engineers earn `$175,000–$275,000` USD base**—do not position yourself as a no-code glue builder. Position yourself as a **systems & harness engineer** who owns determinism, sandboxing, and evals.
- **Verified Live Employers & Bands Observed:**
  - **TRM Labs** — *AI Agent Engineer* (`$200,000–$275,000` base)
  - **Clera** — *Founding Harness Engineer*
  - **Joulent** — *AI Engineer, Company Brain* (`$175,000–$230,000` base)
  - **McKesson** — *Director, AI Automation & Agentic Solutions*
  - **Bayer / Monsanto** — *SAP BTP Development Architect – AI & Agentic*
  - **Nordstrom** — *Sr. Security Engineer, Agentic AI & Automation* · **Honeywell** · **Chubb**
- **Core Stack Required:** Python, TypeScript, Anthropic Claude / Claude Code, MCP (Model Context Protocol), LangGraph / custom state machines, tool sandboxing, idempotent execution, deterministic trajectory replay, context compaction, and enterprise connectors (SAP BTP, ServiceNow, Slack, Jira, SQL).

---

## 2. Tailored 1-Page Resume Structure & Bullet Blueprints

### Recommended 1-Page Layout
1. **Header (3 lines):** Name, Role Title (`Senior Agentic Systems & Harness Engineer`), GitHub, Live Agent Control Plane URL (`https://mehtama1234.github.io/ai-engineering-portfolio/control-plane.html`), Email.
2. **Summary (2 lines max):** Emphasize bounded multi-step tool orchestration, deterministic trajectory replay, MCP capability enforcement, and eval-gated CI—explicitly separating yourself from brittle prompt-chaining demos.
3. **Agent & Harness Stack (3 compact lines):**
   - *Agent Runtime & Protocols:* Python, TypeScript, MCP (Model Context Protocol), bounded state-machine loops, idempotency keys, circuit breakers, context budgeting.
   - *Retrieval & Verification:* Hybrid BM25 + dense RRF search, span-level citation verification, calibrated abstention, tool-contract linting.
   - *Evals, Replay & Ops:* Deterministic trace replay diffs, versioned policy rollback, CI release gates, per-tenant token/step budgets, FastAPI/SQLite/Postgres.
4. **Selected Agentic & Harness Systems (60% of page):** Lead with `ai-platform-mesh`, `vericite-rag`, and `trustplane-firewall` (HMAC MCP proxy), plus `dataforge-align` for trajectory/preference tuning.
5. **Verification Artifacts (10% of page):** Link to 6-Hop Control Plane, Agent DAG Debugger, and 7/7 Green CI repos.

### Quantified Bullet Blueprints (Mapped to Flagship Repos)

- **`ai-platform-mesh` (Primary Proof — Agent Control Plane, Replay & Release Gates):**
  - *Blueprint:* "Built `ai-platform-mesh` (`93+` tests, 7/7 Green CI), a 6-service agentic control plane with versioned `policy_versions` rollback, `replay_runs` historical trajectory diffing, per-tenant token/spend caps, and a live 24-probe CI release gate (`PASS_RELEASE 24/24`, `0` PHI leaks, `p95 ~41 ms`)."
  - *Blueprint:* "Shipped single-container Embedded Mode (`PLATFORM_MESH_MODE=embedded`) with `POST /v1/mesh/ingest`, downloadable SHA-256 Proof Receipts (JSON/HTML), and `0` dropped requests under mid-load HTTP `503` failover."
- **`trustplane-firewall` (Primary Proof — MCP Tool Permission & Loop Boundary):**
  - *Blueprint:* "Engineered an HMAC-SHA256 MCP tool firewall and obfuscation-aware injection shield (`trustplane-firewall`, `24` tests), enforcing strict tool allowlists, parameter schema checks, and payload defense (`ASR 100% -> 2.38%`, `FPR 0.00%` on a `74`-probe suite)."
- **`vericite-rag` (Primary Proof — Grounded Agent Memory & Abstention):**
  - *Blueprint:* "Built `vericite-rag` (FastAPI + SQLite FTS5 BM25 + SVD dense hybrid retrieval with RRF, span-level citation verifier, and calibrated abstention; `Recall@5=0.9722`, `MRR=1.0000`, `22` tests) to anchor agent research steps in verifiable evidence and force abstention when context is insufficient."
- **`dataforge-align` (Secondary Proof — Eval Hygiene & Post-Training):**
  - *Blueprint:* "Created `dataforge-align` (`21` tests) with MinHash/LSH deduplication, 8/13-gram benchmark leakage quarantine, and DPO beta sweeps (`81.25% -> 100.0%` holdout win-rate) to turn production agent failure traces into clean fine-tuning datasets."

---

## 3. Three System-Design & War-Room Interview Drills

### Drill 1: Designing a Bounded, Idempotent Agent Harness for Financial/ERP Operations (45 min)
- **Prompt:** "Design an agent harness that reconciles vendor invoices across SAP, Slack, and email. It must read PDFs, query ERP tables, ask finance managers for approval in Slack when variance > $1,000, and post approved journal entries. How do you guarantee zero duplicate postings, bounded cost, and resumability after crashes?"
- **Concrete Grading Rubric:**
  - *State Machine & Checkpointing (25%):* Uses durable step-level persistence (Postgres/SQLite state table) so a crash at step 4 resumes from step 4 without re-running steps 1–3; treats human-in-the-loop Slack approval as an async pause/resume state, not a blocked thread.
  - *Idempotency & Side-Effect Safety (25%):* Attaches deterministic idempotency keys (`hash(tenant_id, invoice_id, action_type, amount)`) to every mutating tool call; separates read-only tools from write/commit tools with explicit pre-commit dry-run validation.
  - *Loop & Budget Bounds (25%):* Enforces hard ceilings on max steps, max wall-clock time, max tokens/dollars per run, and repeated-tool-call cycle detection (breaking out to escalation rather than burning $40 retrying a 400 error).
  - *Context Management (25%):* Compacts large ERP tool outputs into structured summaries + pointer IDs rather than dumping raw 50 KB JSON payloads into the prompt window on every turn.
- **Strong-Hire Signals:**
  - Explicitly contrasts **optimistic retries** (safe for transient 429/503 network errors on reads) with **strictly gated retries** (requiring idempotency verification on ERP writes).
  - Proposes a **deterministic mock-tool replay harness** so every production bug becomes a permanent unit test without burning live API calls.

### Drill 2: Building a Trajectory Evaluation & Regression Harness for an Autonomous Coding Agent (45 min)
- **Prompt:** "Your team's coding agent solves 68% of internal bug tickets today. Every time someone tweaks the system prompt, swaps Claude/GPT versions, or adds a new MCP tool, unseen regressions pop up in production. Design the evaluation harness and CI promotion gate."
- **Concrete Grading Rubric:**
  - *Multi-Layer Grading (30%):* Grades both **final outcome** (unit tests pass, linter/typecheck clean, no forbidden file edits) and **trajectory efficiency** (tool-call count, token cost, recovery from tool errors, zero unauthorized commands).
  - *Variance & Flakiness Control (25%):* Accounts for LLM non-determinism via `pass@k` / `pass^k` metrics (especially `pass^3` for reliability-critical workflows), pinned container images, and seeded mock repositories.
  - *Failure Taxonomy & Diffing (25%):* Automatically buckets regressions (tool-schema error, context overflow, infinite loop, wrong file edit, test hallucination) and surfaces side-by-side trajectory diffs (`replay_runs` style) on every PR.
  - *Cost & Latency Tiering (20%):* Runs a fast, cheap 20-task smoke suite on every PR (< 3 min) and the full 200-task stratified suite nightly / pre-release.
- **Strong-Hire Signals:**
  - Explains why **`pass@1` alone hides catastrophic flakiness** and uses `pass^k` (all `k` runs succeed) to measure enterprise production readiness.
  - Warns against **eval contamination** (overfitting prompts to the 20 smoke tasks) and maintains a rotating private holdout set.

### Drill 3: War-Room — Agent Suddenly Started Burning 5x Tokens and Hitting Max-Step Timeouts (45 min)
- **Prompt:** "After yesterday's release, your customer-ops agent's average token spend per ticket jumped from 14k to 72k tokens, and 22% of runs now terminate at the 15-step limit without resolving the ticket. Nothing changed in the base model version. Diagnose and fix it."
- **Concrete Grading Rubric:**
  - *Trace Inspection First (30%):* Pulls failed trajectory logs immediately to inspect step-by-step tool inputs/outputs, token growth curve per turn, and exact error messages returned by tools.
  - *Common Root Causes Checked (35%):* (1) A downstream API changed its schema or pagination, returning a giant unfiltered payload or opaque 400 error that the agent retries 12 times; (2) A new MCP tool has an ambiguous description causing tool-selection thrashing; (3) Context compaction broke, re-sending full conversation + raw JSON on every turn.
  - *Surgical Fix (20%):* Tightens tool output schemas (hard byte/row caps + structured actionable error messages telling the model *how* to recover), adds duplicate-call circuit breaking (stop after 2 identical failing calls), and pins tool contracts via contract linting.
  - *Postmortem Guardrail (15%):* Adds a token-per-ticket and step-count regression alert + CI budget assertion so future tool changes cannot ship silently.
- **Strong-Hire Signals:**
  - Points out that **tool error messages are part of the agent's prompt**—an unhelpful `"500 Internal Server Error"` triggers blind retry loops, whereas a structured `"400: date must be YYYY-MM-DD; max range 30 days"` lets the agent self-correct in 1 step.

---

## 4. Red Flags & Common Failure Modes

| Failure Mode | How Interviewers Catch It | How to Counter It |
|---|---|---|
| **Framework-first, systems-last** | Candidate answers every design question by naming LangChain/CrewAI/AutoGen wrappers without explaining state, retries, or failure handling. | Describe the underlying state machine, tool contract, checkpoint store, and circuit breaker first; treat orchestration libraries as swappable plumbing. |
| **Multi-agent sprawl without justification** | Candidate proposes 6 specialized "personas" (Manager, Researcher, Critic, Writer…) for a single-loop workflow. | Default to a single well-tooled agent with clean context isolation; add subagents only when context windows, permissions, or parallel fan-out genuinely require separation. |
| **No determinism or replay story** | Candidate says "we manually eyeball 10 outputs before shipping." | Show automated trajectory replay diffs (`ai-platform-mesh` `replay_runs`) and CI release gates (`PASS_RELEASE 24/24`). |
| **Unbounded tool outputs** | Candidate pipes raw SQL tables or HTML pages directly into the LLM context. | Enforce strict per-tool output truncation, schema projection, and pagination cursors in the harness layer. |
| **Ignoring low-code vs. harness positioning** | Resume reads like a Zapier/n8n workflow builder, anchoring comp to `$120k`. | Lead with production Python/TypeScript runtime engineering, MCP security (`trustplane-firewall`), hybrid retrieval (`vericite-rag`), and CI eval harnesses. |
