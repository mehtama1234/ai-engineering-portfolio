# Chapter 02 · Context Before Answers: AI Data, Retrieval & Knowledge Systems

- **Profile:** AI Data & Retrieval Engineer (`T02`)
- **Core Question:** Why does a strong language model still hallucinate when handed a messy document store?
- **Linked Packages:** `hybrid-rag-eval`, `chunk-provenance`, `citation-verifier`, `context-budgeter`, `lineage-guard`

---

## 01 · The Problem — A fluent generator cannot rescue broken evidence

Most teams blame the language model when an internal assistant invents a policy number, quotes an expired contract, or blends two product manuals into one confident paragraph. In practice, the model is rarely the root cause. A language model predicts the next token conditioned on the text placed in its prompt—its **context window** (the fixed-size scratchpad of text the model can read at once).

When a company points that model at a messy document store filled with duplicate PDFs, stale wiki drafts, broken tables, and unlabeled slide decks, the model receives noisy, contradictory, or missing evidence. Because the model is trained to produce helpful, fluent prose even under uncertainty, it bridges gaps with plausible-sounding guesses. The failure happens upstream of generation: the **retrieval layer** (the system that selects which passages to hand the model) delivered the wrong context before the model wrote a single word.

## 02 · Why the Obvious Shortcut Fails — Dumping fixed-size chunks into a vector database hides three silent failure modes

The default shortcut in enterprise AI is naive **Retrieval-Augmented Generation (RAG)**—a pattern that fetches external text passages and pastes them into a model's prompt: split every file into fixed 500-token slices, convert each slice into a **dense embedding** (a list of numbers capturing rough topical similarity), store them in a vector database, and fetch the top-k nearest neighbors at query time.

That shortcut breaks in three predictable ways:

1. **Exact identifiers blur together.** Semantic similarity treats product codes like `SKU-402B`, dates like `Q3 2026`, and amended legal clauses as nearly identical to outdated versions in embedding space.
2. **Structure and provenance disappear.** Fixed-size chunking slices tables, headers, and footnotes away from the sentences that explain them, stripping **provenance** (the verifiable record of where a passage came from, which version it belongs to, and who authorized it).
3. **Context dilution crowds out the decisive fact.** Stuffing the top 10 or 20 retrieved chunks into a long prompt lowers attention to facts buried in the middle, while near-duplicate passages eat up space that should have gone to distinct evidence.

## 03 · The Mechanism — Treat retrieval as a measurable five-stage evidence pipeline

An AI Data & Retrieval Engineer replaces ad-hoc vector lookup with a disciplined, inspectable evidence pipeline where every stage has a contract and a metric:

1. **Lineage enforcement (`lineage-guard`):** Track document versions, access permissions, and supersession dates so expired drafts and unauthorized files are filtered out before ranking begins.
2. **Structure-aware chunking with provenance (`chunk-provenance`):** Keep tables and headings intact while attaching immutable metadata—document ID, section path, effective date, and character offsets—to every passage.
3. **Hybrid retrieval and offline evaluation (`hybrid-rag-eval`):** Combine exact keyword scoring (such as **BM25**, which rewards rare exact terms like policy numbers and dates) with dense vector search via rank fusion, then measure retrieval quality offline using recall and **Mean Reciprocal Rank (MRR)** (how high the first correct source appears).
4. **Disciplined context packing (`context-budgeter`):** Deduplicate overlapping passages and fit high-signal evidence inside a strict token budget while placing critical facts where model attention is strongest.
5. **Post-generation claim verification (`citation-verifier`):** Check every factual claim in the draft answer against the exact retrieved spans, refusing or flagging claims that lack textual support.

## 04 · Where Proof Stops — Clean retrieval still cannot resolve ambiguity, unstated assumptions, or missing ground truth

Even a well-instrumented retrieval pipeline hits hard boundaries. Automated citation checks verify whether a generated sentence is entailed by a retrieved chunk, not whether the underlying source document is actually true or still reflects unwritten organizational exceptions. Hybrid search improves recall on known phrasing, yet users often ask questions that require synthesizing three separate policies whose relationship is never stated explicitly in any single document.

Furthermore, offline retrieval benchmarks drift as soon as product names, regulations, or internal jargon change; a pipeline that scored 0.92 recall in January can quietly degrade by June if no one refreshes the evaluation set or audits unanswerable queries. Reliable knowledge systems therefore treat *"I cannot verify this from current approved documents"* as a first-class successful output rather than an error to hide.

---

## Shortcut vs. Mechanism

| Approach | Summary |
| :--- | :--- |
| **Naive Vector-Only RAG** | Split PDFs every 500 tokens, embed everything including stale drafts, fetch top-k cosine neighbors, paste them straight into the prompt, and trust the model to sort out contradictions and invent citations. |
| **Lineage-Gated Hybrid Retrieval & Claim Verification** | Filter by document lineage and permissions first, preserve structural provenance per chunk, fuse lexical (BM25) and dense rankings, pack non-redundant spans within an explicit token budget, and verify every output claim against cited text. |

---

## Worked Numerical Example: Fixing a Q3 2026 Travel Policy Hallucination Without Touching the Model

### Setup

A company indexes 40,000 internal handbook documents. An employee asks:

> *"What is the maximum international travel per diem limit in Q3 2026?"*

Across the corpus there are **12 relevant passages**, including **1 authoritative 180-token Q3 2026 rate table (`$95/day`)** and **3 superseded 2024–2025 drafts (`$75/day`)** with nearly identical wording. The retrieval context budget is strictly **1,200 tokens** (at most six 200-token chunks).

### Calculation

1. **Vector-only shortcut:**
   - Dense search treats `"2024"`, `"2025"`, and `"2026"` as semantically close.
   - 4 of 6 slots go to outdated drafts, 1 goes to a generic travel FAQ, and 1 captures a partial header—missing the 2026 rate table.
   - `Precision@6 = 1/6 (16.7%)`, `Recall@6 = 1/12 (8.3%)`, and answerability is `0%`.
   - The model outputs `$75/day` and cites a stale draft.

2. **Five-stage mechanism:**
   - `lineage-guard` filters out the 3 superseded drafts before scoring.
   - `chunk-provenance` keeps the 180-token rate table intact with section path `policy-2026-q3#sec4.2`.
   - Hybrid search fuses BM25 and dense rankings with **Reciprocal Rank Fusion (RRF, `k = 60`)**:
     - Authoritative Q3 2026 rate table (lexical rank `#1`, dense rank `#4`): `1/(60+1) + 1/(60+4) = 0.01639 + 0.01563 = 0.03202`.
     - Generic travel overview (dense rank `#2`, lexical rank `#18`): `1/(60+2) + 1/(60+18) = 0.01613 + 0.01282 = 0.02895`.
     - The authoritative rate table wins rank `#1`.
   - `context-budgeter` packs 5 non-redundant relevant chunks totaling **1,040 tokens** (`86.7%` of the 1,200-token cap, leaving `13.3%` headroom).
   - `hybrid-rag-eval` records `Precision@5 = 5/5 (100%)`, `Recall@5 = 5/12 (41.7%)`, and `MRR = 1.00`.
   - `citation-verifier` confirms the claim `"$95/day effective July 1, 2026"` is directly entailed by `policy-2026-q3#sec4.2`.

### Takeaway

Swapping the language model was unnecessary. Enforcing lineage filtering, hybrid rank fusion, token budgeting, and claim verification turned a confident `$75/day` hallucination into a verified `$95/day` answer while staying 160 tokens under budget.

---

## Counterevidence

1. **Direct long-context ingestion can beat RAG on small corpora:** Long-context language models (128k to 1M+ tokens) can ingest an entire small repository or single contract directly, making chunking and vector indexing unnecessary overhead when the total corpus fits cleanly in one prompt and latency budgets allow.
2. **Higher recall amplifies uncurated contradictions:** In domains where source documents are actively contradictory or poorly maintained—such as uncurated Slack threads or conflicting regional spreadsheets—higher retrieval recall can temporarily increase model confusion until upstream data governance resolves the source-of-truth conflict.
3. **Overly rigid verifiers can reject valid synthesis:** Strict automated citation verifiers can reject valid high-level summaries or arithmetic syntheses (such as summing three quarterly figures across two tables) if the verifier only checks sentence-level lexical overlap rather than logical entailment.

---

## Open Questions

1. How should a retrieval system weigh document freshness against authority when a newly posted engineering memo contradicts an older, formally approved compliance policy?
2. What is the lowest-cost way to continuously detect retrieval drift on real user queries without paying human annotators to label thousands of passage pairs every month?
3. When two retrieved sources legitimately disagree, should the context budgeter preserve both viewpoints and force the model to surface the conflict, or escalate to a human owner?
