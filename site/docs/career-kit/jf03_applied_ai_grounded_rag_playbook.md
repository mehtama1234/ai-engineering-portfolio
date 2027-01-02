# JF03 Conversion Playbook: Applied AI & Grounded RAG Engineer

> **Target Track:** `JF03 · Applied AI, Grounded RAG & Retrieval Systems`  
> **Core Mandate:** Ship production LLM features anchored in verifiable enterprise data—hybrid retrieval (BM25 + dense + reranking), document ingestion pipelines, span-level citation verification, calibrated abstention, and automated groundedness evals—so enterprise answers stay accurate, fast, and auditable at scale.

---

## 1. Exact Market Demand & Verified USD Base Band

Grounded in our December 26, 2026 live three-corpus sweep (`fortune-1000-ai-jobs`, `all-market-ai-jobs`, `ai-market-intelligence-atlas`):

- **Market Share:** **`66.7%` of Fortune 1000 AI roles and `38.9%` of All-Market open AI roles (#1 highest-volume AI job family across every market corpus!).**
- **Observed USD Base:** **`$209,125` Fortune 1000 median USD base midpoint** and **`$195,000` Open Market median USD base midpoint** (`$165k–$260k` typical senior/staff range, excluding equity/bonus).
- **Why Enterprises Hire at Peak Volume Here:** Every enterprise has thousands of internal PDFs, SOPs, SQL tables, and knowledge bases that standard base models cannot see. Hiring managers are tired of naive "chunk + cosine similarity" demos that hallucinate citations; they pay top-of-band for engineers who treat retrieval, abstention, and evals as deterministic software systems.
- **Verified Live Employers & Bands Observed:**
  - **Capital One** — *Principal / Lead Applied AI Engineer* (`$195,000–$250,000` base)
  - **Salesforce** — *SMTS, Applied AI & Enterprise Search* (`$178,000–$265,000` base)
  - **Intuit** — *Staff Applied AI Engineer (RAG & Knowledge)* (`$198,000–$268,000` base)
  - **JPMorgan Chase** — *VP, Applied AI & Document Intelligence*
  - **Atlassian** — *Sr. Applied AI Engineer, Search & Grounding*
  - **McKesson** · **Honeywell** · **ServiceNow** · **Bloomberg**
- **Core Stack Required:** Python, FastAPI, PostgreSQL/pgvector, SQLite FTS5, OpenSearch/Elasticsearch, BM25 + dense embeddings + Reciprocal Rank Fusion (RRF), cross-encoder rerankers, layout-aware PDF/table parsing, span-level citation verification, calibrated abstention, OpenTelemetry, and CI groundedness regression suites.

---

## 2. Tailored 1-Page Resume Structure & Bullet Blueprints

### Recommended 1-Page Layout
1. **Header (3 lines):** Name, Role Title (`Senior / Staff Applied AI & Grounded RAG Engineer`), GitHub, Live RAG & Retrieval Lab URL (`https://mehtama1234.github.io/ai-engineering-portfolio/rag.html`), Email.
2. **Summary (2 lines max):** Anchor on measurable retrieval quality (`Recall@5`, `MRR`), span-level citation verification, calibrated abstention, and sub-50 ms control-plane overhead across production document pipelines.
3. **Applied AI & Retrieval Stack (3 compact lines):**
   - *Retrieval & Indexing:* Hybrid BM25 (FTS5/OpenSearch) + dense vector search (pgvector/FAISS/SVD), Reciprocal Rank Fusion (RRF), cross-encoder reranking, layout-aware chunking, metadata/ACL filtering.
   - *Grounding & Evals:* Span-level citation verification, calibrated abstention thresholds, faithfulness/groundedness CI gates, golden Q&A datasets, deterministic trace replay diffs.
   - *Backend & Ops:* Python, FastAPI, SQLite/PostgreSQL, Docker, async SSE streaming, per-tenant token FinOps, zero-leak BYOK routing, GitHub Actions CI.
4. **Selected Production Systems / Experience (60% of page):** Lead with `vericite-rag` and `ai-platform-mesh`, backed by `clinical-audit-workbench` for regulated high-stakes abstention and `trustplane-firewall` for indirect-injection defense on retrieved chunks.
5. **Education & Verification Artifacts (10% of page):** Degree + link to 31-receipt Command Center and 7/7 Green CI repos.

### Quantified Bullet Blueprints (Mapped to Flagship Repos)

- **`vericite-rag` (Primary Proof — Hybrid Retrieval, Citation Verification & Abstention):**
  - *Blueprint:* "Built `vericite-rag`, a grounded RAG service combining SQLite FTS5 BM25 lexical search with SVD dense embeddings via Reciprocal Rank Fusion (RRF), span-level citation verification, and calibrated abstention; achieved `Recall@5=0.9722` and `MRR=1.0000` across `22` automated test suites."
  - *Why it converts:* Directly separates you from naive vector-only wrappers by proving lexical+dense fusion, exact span verification, and explicit abstention when evidence is missing.
- **`ai-platform-mesh` (Primary Proof — Production Ingestion, Replay & CI Groundedness Gate):**
  - *Blueprint:* "Engineered `ai-platform-mesh` (`93+` tests, 7/7 Green CI), a 6-service AI control plane with live `POST /v1/mesh/ingest` document ingestion, `policy_versions` 1-click rollback, `replay_runs` trace diffing, and a 24-probe groundedness + safety CI gate (`PASS_RELEASE 24/24`, `p95 ~41 ms` gateway overhead, `0` dropped requests under HTTP `503` failover)."
  - *Blueprint:* "Implemented per-tenant token FinOps caps, CSV/JSON usage ledgers, and downloadable SHA-256 Proof Receipts (JSON/HTML) linking every generated claim back to exact ingested chunk hashes."
- **`clinical-audit-workbench` (Secondary Proof — High-Stakes Regulated Grounding):**
  - *Blueprint:* "Built `clinical-audit-workbench` (`21` tests) pairing HIPAA Safe Harbor PHI de-identification with risk-stratified clinical abstention, a durable SQLite human-in-the-loop sign-off queue, and SHA-256 Merkle audit trails for high-liability document workflows."
- **`trustplane-firewall` (Secondary Proof — Poisoned-Chunk Defense):**
  - *Blueprint:* "Integrated `trustplane-firewall` (`24` tests, `ASR 100% -> 2.38%`, `FPR 0.00%`) to screen retrieved RAG chunks for obfuscated indirect prompt injections before context assembly."

---

## 3. Three System-Design & War-Room Interview Drills

### Drill 1: Designing a Multi-Tenant Enterprise Knowledge Engine Over 5M Heterogeneous Docs (45 min)
- **Prompt:** "Design a grounded Q&A platform over 5 million internal Confluence pages, PDFs with financial tables, and Jira tickets for 25,000 employees. Strict requirements: row-level document ACLs (users must never see snippets from restricted docs), exact inline citations, abstention when docs conflict or lack evidence, and p95 end-to-end TTFT < 1.2 s."
- **Concrete Grading Rubric:**
  - *Ingestion & Structural Chunking (25%):* Handles PDF tables, headings, and incremental updates (content-hash dedup + tombstone deletes) without splitting tables mid-row; preserves parent-section hierarchy and exact character offsets for span citations.
  - *Hybrid Retrieval & ACL Pre-Filtering (30%):* Combines BM25 (exact SKUs, error codes, acronyms) with dense embeddings via RRF + cross-encoder reranking; enforces ACLs via **pre-filtering** at index query time (never post-filtering after top-k retrieval, which leaks existence or starves recall).
  - *Grounding, Conflict Resolution & Abstention (25%):* Verifies every claim against retrieved spans, detects contradicting timestamps/versions (preferring authoritative/latest policy), and abstains cleanly when calibrated confidence drops below threshold.
  - *Latency & Eval Architecture (20%):* Budgets latency across embedding (`~20 ms`), parallel BM25+vector (`~80 ms`), rerank (`~120 ms`), and LLM TTFT (`~600 ms`); defines offline `Recall@k`/`MRR` + online citation-precision telemetry.
- **Strong-Hire Signals:**
  - Explicitly distinguishes **retrieval failure** (gold chunk never entered top-k) from **generation failure** (gold chunk was retrieved, but model ignored or misquoted it) and measures both independently.
  - Calls out **stale ACL propagation** (e.g., an employee leaves an M&A team) and proposes short-TTL group-membership tokens checked at query time.

### Drill 2: War-Room — Groundedness Dropped 14% After Switching Embedding Models & Chunk Sizes (45 min)
- **Prompt:** "Last night's release upgraded your dense encoder and shrunk chunks from 1,000 to 256 tokens to save prompt costs. Today, support escalations spiked: the assistant either says 'I don't know' on valid policy questions or cites the wrong subsection. Diagnose and recover."
- **Concrete Grading Rubric:**
  - *Immediate Decomposition (25%):* Splits metrics into `Recall@5`, `MRR`, abstention rate, and citation-match accuracy on a stratified golden query set before touching prompts.
  - *Root-Cause Isolation (35%):* Identifies three classic regressions: (1) 256-token chunks severed table headers and section titles from body rows, destroying semantic context; (2) index/query embedding mismatch or uncalibrated similarity scores broke the fixed abstention threshold; (3) lexical acronyms lost weight when dense score distribution shifted in fusion.
  - *Surgical Fix (25%):* Implements **small-to-big (parent-child) retrieval** (index small chunks with prepended document/section headers for precision, return parent window for generation), uses rank-based RRF (immune to raw score scale drift), and recalibrates the abstention threshold on a validation split.
  - *CI Prevention Gate (15%):* Adds an automated `vericite-rag` + `replay_runs` CI gate blocking any embedding, chunker, or reranker PR if `Recall@5`, `MRR`, or calibrated abstention regresses beyond tolerance.
- **Strong-Hire Signals:**
  - Notes that **cosine-similarity thresholds are not portable across embedding models**—switching encoders requires re-calibrating abstention thresholds or normalizing scores via a held-out calibration set.

### Drill 3: Handling Unanswerable Queries, Conflicting Docs & Citation Hallucinations (45 min)
- **Prompt:** "Legal audited 200 answers from your HR/Compliance RAG assistant. 11% had plausible-looking `[Doc 3]` citations where Doc 3 didn't actually support the claim, and 8% confidently answered questions about a 2026 policy that does not exist in the corpus. Redesign the verification and abstention layer."
- **Concrete Grading Rubric:**
  - *Deterministic Span Verification (30%):* Moves beyond trusting model-emitted `[1]` brackets; requires quoted spans or sentence-level NLI/entailment + lexical overlap verification against exact retrieved chunk offsets (`vericite-rag` pattern).
  - *Calibrated Abstention Pipeline (30%):* Combines pre-generation retrieval-score/reranker-logit gating (fast-fail abstention without paying LLM decode cost) with post-generation claim verification that strips or abstains on unsupported claims.
  - *Temporal & Authority Ranking (20%):* Adds metadata-aware authority weights (e.g., signed Policy PDF > Slack thread) and effective-date filtering so superseded 2023 drafts cannot override 2026 policy.
  - *Evaluation Benchmark (20%):* Builds a dedicated **negative/unanswerable slice** (25–30% of eval queries) measuring **False-Answer Rate on Unanswerables** alongside **False-Abstention Rate on Answerables** (precision-recall curve).
- **Strong-Hire Signals:**
  - Frames citation verification as a **two-sided calibration problem**—a naive verifier that abstains on 40% of valid queries kills product adoption just as badly as one that hallucinates.

---

## 4. Red Flags & Common Failure Modes

| Failure Mode | How Interviewers Catch It | How to Counter It |
|---|---|---|
| **Vector-only tunnel vision** | Candidate uses pure cosine similarity and fails on exact part numbers, error codes, or legal clause IDs. | Default to hybrid BM25 + dense retrieval fused with Reciprocal Rank Fusion (RRF) and cross-encoder reranking (`vericite-rag`). |
| **Evaluating end-to-end only ("vibe checks")** | Candidate cannot tell whether a bad answer came from chunking, retrieval, reranking, or the LLM. | Instrument retrieval (`Recall@5`, `MRR`, `NDCG@10`) and generation (`citation precision`, `abstention calibration`) as separate CI metrics. |
| **Post-filtering ACLs after top-k** | Candidate fetches top-10 vectors globally, then drops unauthorized docs—leaving 0 results for restricted users. | Enforce tenant and RBAC metadata predicates **inside** the index query (pre-filtering) and test cross-tenant isolation in CI. |
| **Ignoring unanswerable queries in evals** | Eval suite contains only answerable questions, hiding a 40% hallucination rate on out-of-scope prompts. | Reserve 25–30% of every golden suite for unanswerable, outdated, and conflicting-doc queries, measuring calibrated abstention explicitly. |
| **Trusting raw `[1]` citations** | Candidate assumes because the model output `[1]`, the cited chunk actually entails the claim. | Run deterministic span/offset verification and NLI entailment checks post-generation (`vericite-rag` + SHA-256 Proof Receipts). |
