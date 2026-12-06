# Forensic Integrity Audit Report — Milestone M1 (`auditor_m1`)

## Verdict
**`CLEAN`**

All 3 M1 flagship products (`products/gatekeeper`, `products/vericite`, `products/agentbox`) and all 15 wrapped packages passed independent static AST inspection, guardrail scanning, live `sys.modules` + `sys.setprofile` execution tracing, 15/15 differential input-mutation probes, and live pytest execution with **0 integrity violations**.

---

## 1. Genuine Package Delegation (15 / 15 Packages Verified)

Every wrapped package was verified via:
1. Manual code inspection of `_bootstrap.py` and `engine.py`.
2. Live `sys.modules[mod].__file__` resolution confirming strict origin under `packages/<slug>/src/<mod>/`.
3. Live `sys.setprofile` call-frame tracing confirming real code execution inside `packages/<slug>/src/` during both `run_workflow()`/`run_demo()` and `run_benchmark()`.
4. Differential input-mutation probes confirming that changing inputs genuinely changes return values from each underlying package.

| Product | Wrapped Package (`slug` -> `module`) | `__file__` under `packages/<slug>/src/` | Executed in `run_workflow` | Executed in `run_benchmark` | Differential Input Probe |
|---|---|---|---|---|---|
| `gatekeeper` | `eval-gate` -> `eval_gate` | PASS | PASS | PASS | `candidate_accuracy_shift=-0.5` lowered `exact_match_rate` & flipped decision |
| `gatekeeper` | `llm-judge-calib` -> `llm_judge_calib` | PASS | PASS | PASS | `judge_score_bias=-2` altered `quadratic_weighted_kappa` |
| `gatekeeper` | `trace-replay-diff` -> `trace_replay_diff` | PASS | PASS | PASS | `latency_multiplier=3.0` increased `p95_latency_delta_ms` |
| `gatekeeper` | `drift-sentinel` -> `drift_sentinel` | PASS | PASS | PASS | `drift_shift=250.0` increased `latency_psi` |
| `gatekeeper` | `redteam-harness` -> `redteam_harness` | PASS | PASS | PASS | `redteam_force_breach=True` flipped `passed` `True -> False` |
| `vericite` | `chunk-provenance` -> `chunk_provenance` | PASS | PASS | PASS | `tenant_id="audit-tenant-99"` changed `corpus_root` |
| `vericite` | `hybrid-rag-eval` -> `hybrid_rag_eval` | PASS | PASS | PASS | `rrf_k=3` changed top-hit RRF `score` |
| `vericite` | `context-budgeter` -> `context_budgeter` | PASS | PASS | PASS | `window_limit=180, reserve_output=60` increased `evicted_count`/`dropped_count` |
| `vericite` | `citation-verifier` -> `citation_verifier` | PASS | PASS | PASS | Contradictory `candidate_answer` triggered contradiction findings / lowered `grounded_ratio` |
| `vericite` | `lineage-guard` -> `lineage_guard` | PASS | PASS | PASS | `max_age_hours=0.1` flipped `allowed` `True -> False` |
| `agentbox` | `tool-contract-lint` -> `tool_contract_lint` | PASS | PASS | PASS | Malformed `contracts` flipped `passed` `True -> False` |
| `agentbox` | `agent-policy-box` -> `agent_policy_box` | PASS | PASS | PASS | `approve_writes=False` increased `denied_count` |
| `agentbox` | `mcp-perm-proxy` -> `mcp_perm_proxy` | PASS | PASS | PASS | Narrow `granted_scopes=["config:read"]` increased `denied_count` |
| `agentbox` | `idempotent-runner` -> `idempotent_runner` | PASS | PASS | PASS | `transient_failures=4, max_attempts=2` increased `failed_executions` |
| `agentbox` | `trajectory-scorer` -> `trajectory_scorer` | PASS | PASS | PASS | Exhausted retries lowered `overall_score` |

---

## 2. Zero External Runtime Dependencies

- **AST Import Audit (`products/{gatekeeper,vericite,agentbox}/src/**/*.py`)**:
  - Every `import` and `from ... import` resolves exclusively to Python 3.10+ stdlib (`sys.stdlib_module_names`), local product modules, or the product's 5 wrapped `packages/<slug>/src` modules. Zero third-party imports found.
- **`pyproject.toml` Inspection**:
  - `products/gatekeeper/pyproject.toml:11` — `dependencies = []`
  - `products/vericite/pyproject.toml:11` — `dependencies = []`
  - `products/agentbox/pyproject.toml:11` — `dependencies = []`

---

## 3. Test Integrity (`tests/test_{gatekeeper,vericite,agentbox}.py`)

- Zero mocks or stubs (`unittest.mock`, `MagicMock`, `patch`, `monkeypatch` absent across all 3 test suites).
- All 3 test suites exercise real engines, real input sensitivity overrides, real CLI invocations (`--demo`, `--bench`, `--export-report`), and real live `ThreadingHTTPServer` HTTP requests (`GET /`, `/api/health`, `/api/scenarios`, `/api/bench`, `POST /api/run` valid + malformed JSON + unknown scenario).
- Independent execution: `pytest -q products/gatekeeper/tests products/vericite/tests products/agentbox/tests` -> **`22 passed in 7.34s`**.

---

## 4. Guardrails & Write Ownership

- **Zero external CDN assets**: Regex scan for `<(link|script|img)\b[^>]+https?://` returned 0 matches across all files in `products/{gatekeeper,vericite,agentbox}/`.
- **Automatic light/dark theming**: All 3 `server.py` UIs define `site/kit/tokens.css`-compatible variables (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`) with `@media (prefers-color-scheme: dark)` and `:root[data-theme="dark"]` toggle.
- **Zero banned clichés**: Whole-word case-insensitive scan for `revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless` returned 0 matches across all `src/`, `data/`, and `README.md` files (only defined as assertion tuples in `tests/`).
- **Repository boundary**: No files modified by this audit; M1 product deliverables reside exclusively under `products/{gatekeeper,vericite,agentbox}/`.
