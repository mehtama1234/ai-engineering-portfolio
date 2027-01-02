# T02 — AI data, retrieval, and knowledge systems

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T02-C`

## What people in this area actually do

These roles turn changing, permissioned organizational information into evidence that an application can find and use. The work includes source discovery, ingestion, parsing and structure preservation, metadata and access-control modeling, deduplication, chunking or document segmentation, lexical and semantic indexing, ranking and reranking, freshness and deletion handling, citation/answer evaluation, and operational monitoring. It also includes deciding when a normal database query, a filter, or a curated API is safer and simpler than retrieval augmented generation (RAG).

The repository's existing RAG and data-platform notes emphasize ingestion quality, context budgets, citations, freshness, lineage, distributed pipelines, and failure analysis. The job evidence should be read at the responsibility level: a posting that says “vector database” does not by itself establish that semantic retrieval is the right design or that a production knowledge system exists.

## The simplest sensible approach

Start with a structured source and a deterministic query when the question is known, the data is tabular, permissions are explicit, and correctness is testable. Add full-text search when users need keyword, phrase, field, or relevance lookup over documents. Add semantic retrieval when vocabulary mismatch or natural-language intent prevents lexical search from finding relevant material. Add hybrid retrieval and reranking only when a judged query set shows that the additional complexity improves the decision that matters.

RAG is not a single model. It is a pipeline: ingest and normalize sources; create searchable representations; retrieve candidates; optionally rerank or filter them; pass selected evidence to a generator; require citations or structured support; and evaluate retrieval and answer quality separately.

## Representative approaches

### Structured query and full-text search

Database queries are strongest for exact entities, joins, aggregations, permissions, and transactional truth. PostgreSQL's full-text search can identify natural-language documents and rank them by relevance, while BM25-style lexical retrieval is effective for exact terms, names, identifiers, and rare phrases.

**Example:** “Which open incidents owned by team X exceeded 24 hours?” should normally be a filtered query over authoritative incident records.  
**Failure case:** a keyword query misses “vehicle” when the document says “automobile,” or returns a stale copied page because freshness is not modeled.

### Dense semantic retrieval

Embedding-based retrieval maps queries and passages into a vector space and retrieves by similarity. It helps when the query and evidence use different words or when intent is expressed conversationally. It can blur exact identifiers, numbers, negation, temporal qualifiers, and access boundaries. Embedding quality is therefore only one part of system quality; document structure, chunk boundaries, metadata filters, and evaluation matter.

### Hybrid retrieval and reranking

Hybrid systems combine lexical and semantic candidates, then normalize or fuse rankings and optionally apply a cross-encoder or other reranker. OpenSearch documents both score-based normalization and rank-based reciprocal rank fusion (RRF), and explicitly recommends optimizing the combination on a query set with judgments rather than assuming one weighting works everywhere. This is a practical pattern because lexical retrieval protects exact-match behavior while semantic retrieval covers paraphrase and vocabulary mismatch.

The strongest current evidence is conditional rather than universal. A recent text-and-table benchmark reports that hybrid retrieval plus neural reranking performed best on its financial QA setting, while BM25 beat dense retrieval for some precise financial documents. That result supports measuring the local workload; it does not establish a universal ranking of retrieval methods.

**Failure case:** combining scores from incompatible distributions without calibration changes the ranking for arbitrary numerical reasons. Rank fusion can be more robust to score-scale mismatch, but it still depends on candidate depth, judgments, and domain fit.

### Query expansion and adaptive retrieval

HyDE, multi-query, decomposition, and adaptive retrieval can improve recall on ambiguous questions, but they add latency, cost, and new failure modes. They can expand a precise query into plausible but wrong terms, multiply access-control checks, or retrieve more distractors. Use them when a measured miss pattern justifies them, not as a default “agentic” layer.

## What changes the evidence a system can find

- **Ingestion and parsing:** OCR errors, lost tables, broken headings, and missing page boundaries can make the right source effectively undiscoverable.
- **Document structure:** preserving title, section, table, figure, version, author, and effective date improves filtering and citation. Fixed-size chunks are simple but can split definitions from conditions.
- **Lexical versus semantic representation:** lexical search favors exact terms and identifiers; dense search favors conceptual similarity. Sparse neural representations occupy a middle ground but still require workload evaluation.
- **Ranking:** top-k retrieval is not enough if relevant evidence is buried, duplicates consume the context window, or a reranker optimizes a proxy unrelated to answer correctness.
- **Freshness:** indexes need incremental updates, tombstones/deletions, effective-date logic, and tests for stale answers. “The model knows it” is not a freshness guarantee.
- **Access control:** authorization must be enforced at retrieval and document delivery, not only in the final prompt. Metadata filters, tenant boundaries, and audit trails are part of the evidence contract.
- **Answer generation:** a fluent answer can be unsupported even when retrieval found the right passage. Evaluate retrieval recall/precision, citation correctness, faithfulness, and task success separately.

## What works reliably in practice

1. Establish a database/API baseline and a lexical-search baseline before adding embeddings.
2. Build a judged query set with normal, ambiguous, exact-identifier, temporal, multilingual, permissioned, and adversarial cases.
3. Preserve document IDs, versions, source locations, permissions, timestamps, and chunk lineage through every stage.
4. Compare retrieval recall and ranking metrics separately from answer correctness and citation support.
5. Tune chunking, candidate depth, fusion, reranking, and context budget on development queries; keep a locked holdout.
6. Test access-control leakage, deletion propagation, stale documents, duplicate evidence, table/figure handling, and prompt injection in retrieved content.
7. Prefer a direct database query when the information is structured and the query can be expressed safely and deterministically.

## Practitioner skill map and comparison frame

Retrieval practitioners need data modeling, search relevance, access-control reasoning, evaluation design, and enough application knowledge to identify the evidence a user actually needs. They should be able to trace a cited answer back to a versioned source location and explain whether a miss came from parsing, chunking, indexing, ranking, filtering, freshness, or generation.

Compare retrieval approaches on the same judged queries and the same authority/freshness rules. Report recall at the candidate stage, ranking quality, citation support, answer correctness, latency, cost, and permission violations separately. A lexical baseline may be the best answer for identifiers and exact policy language; dense retrieval may help paraphrases; hybrid retrieval may improve coverage but costs more to tune and operate. “Best retrieval” without a query distribution and source policy is not a meaningful conclusion.

**Worked example:** for an incident database, a SQL query should produce the authoritative count, while full-text search can locate related postmortems and semantic retrieval can surface differently worded symptoms. A generated summary should cite those records and show their effective dates. It should not replace the transactional query with an approximate passage.

**Diagnostic failure case:** the answer cites a plausible document, but the document was superseded and the current policy is elsewhere. Trace the miss through effective-date filtering, deletion/tombstone propagation, ranking, and citation selection; do not solve a freshness failure by increasing the context window.

## Evidence comparison snapshot

| Approach | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| Structured query | Known entities, joins, totals, permissions, and transactional state | Exact result, constraint correctness, freshness | A simpler authoritative path for structured questions | Natural-language discovery over messy documents |
| Lexical/BM25 | Exact terms, names, identifiers, rare phrases | Recall/ranking on judged queries | Strong baseline and exact-match protection | Robust paraphrase coverage by itself |
| Dense retrieval | Vocabulary mismatch and natural-language intent | Candidate recall/ranking, then answer/citation support | Semantic coverage when embeddings fit the domain | Correctness, freshness, or authorization automatically |
| Hybrid plus reranking | Mixed exact and semantic queries with a judged set | Fused ranking, end-to-end answer/citation quality | Conditional gains when local evidence supports the added complexity | A universal weighting or vector-store advantage |

## What fails in real use

- Treating embeddings as a substitute for source quality or authorization.
- Reporting answer quality without measuring whether the correct evidence was retrieved.
- Using synthetic “needle” tests as the only long-context or retrieval test.
- Mixing document versions and silently returning obsolete policy or product information.
- Chunking tables, code, legal clauses, or procedures without preserving their relationships.
- Optimizing a reranker on one benchmark and assuming the ordering transfers to another domain.
- Letting retrieved instructions override the application's tool and permission policy.
- Using a vector database for joins, exact totals, or transactional state that belongs in a database.

## What the current repository demonstrates

The repository has existing notes and tests for RAG, data/platform engineering, retrieval infrastructure, search/context/agent crosswalks, and evidence-preserving job analysis. Those artifacts demonstrate that retrieval quality, citations, freshness, lineage, and evaluation are recognized as separate concerns. They do not, without inspecting a traceable independent run, establish that one chunking strategy, embedding model, or hybrid weighting is best.

## Reading path and open questions

- Read `tutorials/notes/rag-and-context-engineering.md` and `tutorials/notes/ai-data-and-platform-engineering.md`.
- Read the [RAG evaluation survey](https://arxiv.org/abs/2405.07437) for retrieval-versus-generation metrics and benchmark limits.
- Compare the [OpenSearch hybrid-search documentation](https://docs.opensearch.org/latest/vector-search/ai-search/hybrid-search/) with its [BM25 documentation](https://docs.opensearch.org/latest/search-plugins/keyword-search/) and [hybrid optimization guidance](https://docs.opensearch.org/latest/search-plugins/search-relevance/optimize-hybrid-search/).
- Read [PostgreSQL full-text search](https://www.postgresql.org/docs/current/textsearch.html) before reaching for a vector store.
- Treat [From BM25 to Corrective RAG](https://arxiv.org/abs/2604.01733) as a workload-specific comparison, not a universal leaderboard.

Open questions include how to evaluate freshness and permission correctness at scale, how to preserve tables and multimodal evidence, how much reranking improves end-to-end outcomes per unit cost, and how to create realistic held-out queries without leaking the corpus or tuning process.

## Claims requiring ledger support

- `T02-C01`: Structured queries are simpler and stronger for structured, permissioned, transactional questions. **Label:** systems practice synthesis.
- `T02-C02`: Hybrid retrieval can protect exact-match behavior while improving semantic coverage, but weights and candidate depth require local judgments. **Label:** official documentation plus primary benchmark evidence.
- `T02-C03`: Retrieval and answer generation need separate evaluation because finding evidence does not prove an answer is supported. **Label:** RAG evaluation literature plus systems inference.
- `T02-C04`: Freshness, lineage, and access controls change what evidence a system can legitimately find. **Label:** repository evidence plus architecture practice.
