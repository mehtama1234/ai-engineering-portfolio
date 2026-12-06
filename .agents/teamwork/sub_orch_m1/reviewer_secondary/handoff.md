# Secondary Review Report — Milestone M1 (`gatekeeper`, `vericite`, `agentbox`)

**Verdict: APPROVE**

All three Milestone M1 products (`products/gatekeeper`, `products/vericite`, `products/agentbox`) satisfy every requirement in `ORIGINAL_REQUEST.md`, `PROJECT.md § Interface Contracts`, and `PROJECT.md § Global Guardrails`.

---

## 1. Canonical Layout Verification
All 9 required files exist in exact canonical paths for all 3 products (`find products/gatekeeper products/vericite products/agentbox -maxdepth 4`):
- `products/gatekeeper/`: `README.md`, `pyproject.toml`, `data/sample_scenarios.json`, `src/gatekeeper/{__init__,_bootstrap,engine,server,cli}.py`, `tests/test_gatekeeper.py`
- `products/vericite/`: `README.md`, `pyproject.toml`, `data/sample_scenarios.json`, `src/vericite/{__init__,_bootstrap,engine,server,cli}.py`, `tests/test_vericite.py`
- `products/agentbox/`: `README.md`, `pyproject.toml`, `data/sample_scenarios.json`, `src/agentbox/{__init__,_bootstrap,engine,server,cli}.py`, `tests/test_agentbox.py`

## 2. `pyproject.toml` Compliance
Verified via `tomllib` and manual inspection:
- `products/gatekeeper/pyproject.toml:1-14`: `requires = ["setuptools>=68"]`, `requires-python = ">=3.10"`, `dependencies = []`, `[project.scripts] gatekeeper = "gatekeeper.cli:main"`.
- `products/vericite/pyproject.toml:1-14`: `requires = ["setuptools>=68"]`, `requires-python = ">=3.10"`, `dependencies = []`, `[project.scripts] vericite = "vericite.cli:main"`.
- `products/agentbox/pyproject.toml:1-14`: `requires = ["setuptools>=68"]`, `requires-python = ">=3.10"`, `dependencies = []`, `[project.scripts] agentbox = "agentbox.cli:main"`.

## 3. `__init__.py` Public Exports
All three packages export `ProductEngine`, `run_demo`, `run_benchmark`, `create_server`, and `WRAPPED_PACKAGES`:
- `products/gatekeeper/src/gatekeeper/__init__.py:3-19`
- `products/vericite/src/vericite/__init__.py:5-17`
- `products/agentbox/src/agentbox/__init__.py:5-17`

## 4. `engine.py` Contract & Genuine Package Composition
- **Exact `WRAPPED_PACKAGES` tuples**:
  - `gatekeeper/_bootstrap.py:8-14`: `('eval-gate', 'llm-judge-calib', 'trace-replay-diff', 'drift-sentinel', 'redteam-harness')`
  - `vericite/_bootstrap.py:8-14`: `('hybrid-rag-eval', 'chunk-provenance', 'citation-verifier', 'context-budgeter', 'lineage-guard')`
  - `agentbox/_bootstrap.py:8-14`: `('agent-policy-box', 'tool-contract-lint', 'idempotent-runner', 'mcp-perm-proxy', 'trajectory-scorer')`
- **Real imports and real package calls (no mocks/facades)**:
  - `gatekeeper/engine.py:19-68`: imports and invokes `eval_gate` (`evaluate_release_gate`, `compute_slice_confidence_intervals`, `export_github_pr_summary`), `llm_judge_calib` (`calibrate_judge`, `diagnose_verbosity_bias`), `trace_replay_diff` (`compare_trace_suites`, `align_tool_calls_levenshtein`), `drift_sentinel` (`DriftSentinel`, `compare_numeric`, `compute_distribution_distances`), and `redteam_harness` (`RedTeamHarness`, `OwaspMapper`).
  - `vericite/engine.py:24-68`: imports and invokes `chunk_provenance` (`ProvenanceStore`, `CorpusMerkleTree`, `compute_corpus_root`, `verify_merkle_proof`), `hybrid_rag_eval` (`HybridRetriever`, `evaluate_method`, `run_benchmark`, `run_scale_benchmark`), `context_budgeter` (`allocate_budget`, `pack_with_eviction`), `citation_verifier` (`verify_answer`, `detect_contradictions`), and `lineage_guard` (`validate_slice`, `propagate_upstream_staleness`).
  - `agentbox/engine.py:15-57`: imports and invokes `tool_contract_lint` (`lint_contracts`, `check_draft2020_12_compatibility`), `agent_policy_box` (`PolicyBox`, `TokenBucketRateLimiter`), `mcp_perm_proxy` (`CapabilityProxy`, `ArgumentRedactor`), `idempotent_runner` (`IdempotentRunner`, `InMemoryStore`, `VirtualClock`, `compute_idempotency_key`), and `trajectory_scorer` (`score_trajectory`, `detect_oscillations`, `score_cost_weighted_efficiency`).
- **All 9 scenarios verified end-to-end (zero-PII datasets)**:
  - `gatekeeper`: `release_pass -> pass`, `latency_drift_warn -> warn`, `safety_regression_block -> block`
  - `vericite`: `tenant_grounded_pass -> pass`, `budget_tight_warn -> warn`, `stale_contradicted_block -> block`
  - `agentbox`: `bounded_deploy_pass -> pass`, `retry_escalation_warn -> warn`, `policy_firewall_block -> block`
- **Benchmark & workflow JSON contract**: Every `run_workflow()` returns `product`, `status`, `decision`, `wrapped_packages`, `stages`, `summary`. Every `run_benchmark()` returns `product`, `elapsed_ms`, `packages_benchmarked`, `results` and executes real underlying package benchmarks.

## 5. `server.py` UI & API Guardrails
Verified via code inspection and live `ThreadingHTTPServer` requests on ephemeral ports:
- **CSS Tokens & Dual Light/Dark Theming**:
  - `gatekeeper/server.py:23-88`, `vericite/server.py:21-86`, `agentbox/server.py:21-93` all define the full `site/kit/tokens.css`-compatible palette (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`) with both `@media (prefers-color-scheme: dark)` (`:root:not([data-theme="light"])`) and `:root[data-theme="dark"]` manual toggle.
  - Zero hardcoded hex colors outside CSS variable definition blocks (`[]` for all 3 products).
- **Zero External CDN Assets**: Regex scan `<(?:link|script|img)\b[^>]*\b(?:href|src)\s*=\s*["']https?://` returned 0 hits across all files and live HTML responses.
- **Responsive Zero-Overflow CSS**:
  - `gatekeeper/server.py:90-98,160-170`: `overflow-x: hidden`, `grid-template-columns: minmax(0, 360px) minmax(0, 1fr)`, `@media (max-width: 860px)` single-column collapse (`minmax(0, 1fr)`).
  - `vericite/server.py:92-100,174-185`: `overflow-x: hidden`, `grid-template-columns: minmax(0, 380px) minmax(0, 1fr)`, `@media (max-width: 860px)` single-column collapse.
  - `agentbox/server.py:95-104,173-193`: `max-width: 100%; overflow-x: hidden`, `grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr)`, `@media (max-width: 860px)` and `@media (max-width: 540px)` single-column collapse.
- **Live HTTP API & Graceful `400` Error Handling**:
  - `GET /` -> `200 text/html; charset=utf-8`
  - `GET /api/health` -> `200 application/json` (`status: "ok"`, `product`, `wrapped_packages`, `package_count: 5`)
  - `GET /api/scenarios` -> `200 application/json`
  - `GET /api/bench` -> `200 application/json`
  - `POST /api/run` -> `200 application/json` on valid payloads; `400 application/json` on malformed JSON (`{not valid json`), non-object JSON (`[1, 2, 3]`), unknown `scenario_id`, invalid `scenario_id` type (`12345`), and invalid parameter types (`latency_multiplier: "fast"`, `candidate_accuracy_shift: true`, `window_limit: -5`, `rrf_k: true`, `max_calls: "many"`, `approve_writes: "yes"`, `granted_scopes: "not-a-list"`).

## 6. Zero Banned Clichés
Whole-word case-insensitive regex scan for `revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless` across all non-test files (README, docstrings, Python, JSON, HTML) in all 3 products returned **0 matches**.

## 7. Command Outputs Summary
- `pytest -v products/gatekeeper products/vericite products/agentbox`: **22 passed in 4.19s** (exit code 0).
- CLI checks (`--demo`, `--bench`, `--export-report <tmp>/report.json`) for all 3 products: **all exit code 0 with valid JSON**.
- `data/sample_scenarios.json` PII check: **0 emails, 0 SSNs** across all 3 datasets.

## Non-Blocking Observations (Informational Only)
1. `packages_benchmarked` type in `run_benchmark()`: `gatekeeper/engine.py:687` returns an `int` (`5`), whereas `vericite/engine.py:776` and `agentbox/engine.py:659` return a `list[str]` of the 5 slugs. Both satisfy `PROJECT.md § 2` (which only requires the `packages_benchmarked` key), so this is non-blocking.
2. All 3 `server.py` files use `overflow-x: hidden` on `html, body` (which prevents horizontal overflow cleanly, though `overflow-x: clip` is an alternative if sticky positioning is ever added).
