# Worker Handoff: `products/vericite` (VeriCite — Multi-Tenant Grounded Knowledge Engine)

## Status
COMPLETE — All 9 files created strictly inside `products/vericite/`, all 5 wrapped packages genuinely invoked end-to-end, all pytest and CLI checks passing.

## Files Created
- `products/vericite/pyproject.toml`
- `products/vericite/README.md`
- `products/vericite/data/sample_scenarios.json`
- `products/vericite/src/vericite/__init__.py`
- `products/vericite/src/vericite/_bootstrap.py`
- `products/vericite/src/vericite/engine.py`
- `products/vericite/src/vericite/server.py`
- `products/vericite/src/vericite/cli.py`
- `products/vericite/tests/test_vericite.py`

## Wrapped Packages & Real API Calls (`engine.py`)
`WRAPPED_PACKAGES = ("hybrid-rag-eval", "chunk-provenance", "citation-verifier", "context-budgeter", "lineage-guard")`

1. **`chunk-provenance` (`chunk_provenance`)**:
   - `ProvenanceStore`, `DocumentInput`, `ChunkingConfig`, `store.ingest(...)`, `store.verify_lineage(...)`, `store.get_active_chunks(...)`, `CorpusMerkleTree.from_store(...)`, `compute_corpus_root(...)`, `verify_merkle_proof(...)`.
   - Benchmark: `chunk_provenance.cli.run_benchmark(num_docs=10, paragraphs_per_doc=5)`.
2. **`hybrid-rag-eval` (`hybrid_rag_eval`)**:
   - `Document`, `QueryCase`, `HybridRetriever`, `retriever.search_hybrid(...)`, `evaluate_method("hybrid_rrf", ...)`, `hybrid_rag_eval.run_benchmark(...)`.
   - Benchmark: `hybrid_rag_eval.run_scale_benchmark(num_docs=60, num_queries=6, dim=8, seed=42)`.
3. **`context-budgeter` (`context_budgeter`)**:
   - `BudgetConfig`, `SectionQuota`, `ContextItem`, `allocate_budget(...)`, `pack_with_eviction(..., pin_static_system_prefix=True)`, graceful fallback on `BudgetOverflowError`.
   - Benchmark: `context_budgeter.run_benchmark(num_items=120, rounds=2, window_limit=1200)`.
4. **`citation-verifier` (`citation_verifier`)**:
   - `SourceSpan`, `VerificationConfig`, `verify_answer(...)`, `detect_contradictions(...)` per cited claim against packed retrieval spans.
   - Benchmark: `citation_verifier.run_benchmark(num_claims=60, num_spans=20, seed=42)`.
5. **`lineage-guard` (`lineage_guard`)**:
   - `ColumnSpec`, `SchemaContract`, `ProvenanceNode`, `FreshnessPolicy`, `DatasetSlice`, `validate_slice(...)`, `propagate_upstream_staleness(...)`.
   - Benchmark: `lineage_guard.run_benchmark(num_layers=10, width=6, num_columns=20)`.

## Sample Scenarios (`data/sample_scenarios.json`)
- `tenant_grounded_pass` (`acme-cloud`) -> `decision="pass"` (fresh lineage, 0 evictions, `grounded_ratio=1.0`, 0 contradictions)
- `budget_tight_warn` (`northwind-fin`) -> `decision="warn"` (tight `window_limit=240` triggers priority-queue eviction/truncation while keeping top citations grounded and lineage fresh)
- `stale_contradicted_block` (`helios-bio`) -> `decision="block"` (96-hour stale upstream source node blocked by `lineage-guard` + numeric contradictions caught by `citation-verifier`)

## Guardrails Verified
- Zero external runtime dependencies (`dependencies = []`, Python 3.10+ stdlib only).
- Zero external CDN assets in `server.py` HTML.
- Automatic light/dark theming via `site/kit/tokens.css`-compatible CSS variables (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`) with `@media (prefers-color-scheme: dark)` and `[data-theme="dark"]` manual toggle.
- Zero banned clichés (`revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`) verified by automated test assertions against both HTML and README.

## Verification Commands & Exact Outputs
Run from `/home/antigravity/mehtama1234/ai-engineering-portfolio`:

1. `PYTHONPATH=products/vericite/src pytest -q products/vericite/tests`
   ```text
   .......                                                                  [100%]
   7 passed in 1.98s
   ```
2. `pytest -q products/vericite/tests`
   ```text
   .......                                                                  [100%]
   7 passed in 2.20s
   ```
3. `PYTHONPATH=products/vericite/src python3 -m vericite.cli --demo`
   - Valid JSON output, exit code `0`: `product="vericite"`, `status="ok"`, `decision="pass"`, `wrapped_packages` length 5.
4. `PYTHONPATH=products/vericite/src python3 -m vericite.cli --bench`
   - Valid JSON output, exit code `0`: `product="vericite"`, `status="ok"`, `packages_benchmarked` length 5, `elapsed_ms=172.605`.
5. `PYTHONPATH=products/vericite/src python3 -m vericite.cli --export-report /tmp/vericite_report.json && rm -f /tmp/vericite_report.json`
   ```text
   {"exported": "/tmp/vericite_report.json", "decision": "pass"}
   ```
