# Milestone M1 — Primary Review Handoff (`reviewer_primary`)

## Verdict: REQUEST_CHANGES

`products/gatekeeper` passes every functional, CLI, HTTP, test, and guardrail requirement.
`products/vericite` and `products/agentbox` fail the `--bench` / `GET /api/bench` contract check (`packages_benchmarked == 5`): both return a `list[str]` of 5 package slugs instead of the integer `5`.

---

## Blocking Findings (Must Fix)

### 1. `products/vericite`: `run_benchmark()` returns `packages_benchmarked` as `list[str]` instead of `int` `5`
- **Source**: `products/vericite/src/vericite/engine.py:776`
  ```python
  "packages_benchmarked": list(self.wrapped_packages),
  ```
- **Observed**:
  - `PYTHONPATH=products/vericite/src python3 -m vericite.cli --bench` → `"packages_benchmarked": ["hybrid-rag-eval", "chunk-provenance", "citation-verifier", "context-budgeter", "lineage-guard"]` (`type=list`), failing `packages_benchmarked == 5`.
  - `GET /api/bench` returns the same payload.
- **Required Fix**:
  1. In `products/vericite/src/vericite/engine.py:776`, set `"packages_benchmarked": len(results)` (i.e. `5`, matching `gatekeeper/engine.py:687`) and optionally include `"wrapped_packages": list(self.wrapped_packages)`.
  2. Update `products/vericite/src/vericite/server.py:642`, which currently assumes `data.packages_benchmarked` is an array:
     ```javascript
     decisionSub.textContent = "Total elapsed: " + data.elapsed_ms + " ms across " + (data.packages_benchmarked || []).length + " packages";
     ```
     Update it to use `data.packages_benchmarked` directly (e.g., `data.packages_benchmarked ?? 0`).
  3. Update `products/vericite/tests/test_vericite.py:176, 204, 322` to assert `bench["packages_benchmarked"] == 5` (and `set(bench["results"].keys()) == set(WRAPPED_PACKAGES)`).

### 2. `products/agentbox`: `run_benchmark()` returns `packages_benchmarked` as `list[str]` instead of `int` `5`
- **Source**: `products/agentbox/src/agentbox/engine.py:659`
  ```python
  "packages_benchmarked": list(self.wrapped_packages),
  ```
- **Observed**:
  - `PYTHONPATH=products/agentbox/src python3 -m agentbox.cli --bench` → `"packages_benchmarked": ["agent-policy-box", "tool-contract-lint", "idempotent-runner", "mcp-perm-proxy", "trajectory-scorer"]` (`type=list`), failing `packages_benchmarked == 5`.
  - `GET /api/bench` returns the same payload.
- **Required Fix**:
  1. In `products/agentbox/src/agentbox/engine.py:659`, set `"packages_benchmarked": len(self.wrapped_packages)` (i.e. `5`) and optionally include `"wrapped_packages": list(self.wrapped_packages)`.
  2. In `products/agentbox/tests/test_agentbox.py:131, 147, 243`, assert `packages_benchmarked == 5` (in addition to `package_count == 5` if retained).

---

## Verification Evidence & Exact Command Outputs

### 1. Target-Scoped & Bare Pytest
- Command:
  ```bash
  PYTHONPATH=products/gatekeeper/src pytest -q products/gatekeeper/tests && \
  PYTHONPATH=products/vericite/src pytest -q products/vericite/tests && \
  PYTHONPATH=products/agentbox/src pytest -q products/agentbox/tests
  ```
  Output (exit 0):
  ```text
  .........                                                                [100%]
  9 passed in 1.65s
  .......                                                                  [100%]
  7 passed in 1.56s
  ......                                                                   [100%]
  6 passed in 2.13s
  ```
- Command:
  ```bash
  pytest -q products/gatekeeper/tests products/vericite/tests products/agentbox/tests
  ```
  Output (exit 0):
  ```text
  ......................                                                   [100%]
  22 passed in 4.22s
  ```

### 2. CLI Checks (`--demo`, `--bench`, `--export-report`)
- **`gatekeeper`**:
  - `--demo`: exit 0, valid JSON, `product=gatekeeper`, `status=ok`, 5 stages (`eval-gate`, `llm-judge-calib`, `trace-replay-diff`, `drift-sentinel`, `redteam-harness`).
  - `--bench`: exit 0, valid JSON, `packages_benchmarked=5` (`int`), `elapsed_ms=94.72`.
  - `--export-report /tmp/rev_gatekeeper.json`: exit 0, valid JSON written and removed.
- **`vericite`**:
  - `--demo`: exit 0, valid JSON, `product=vericite`, `status=ok`, 5 stages (`chunk_provenance`, `citation_verifier`, `context_budgeter`, `hybrid_rag_eval`, `lineage_guard`).
  - `--bench`: exit 0, valid JSON, **FAIL**: `packages_benchmarked=['hybrid-rag-eval', 'chunk-provenance', 'citation-verifier', 'context-budgeter', 'lineage-guard']` (`list`, expected `5`).
  - `--export-report /tmp/rev_vericite.json`: exit 0, valid JSON written and removed.
- **`agentbox`**:
  - `--demo`: exit 0, valid JSON, `product=agentbox`, `status=ok`, 5 stages (`agent_policy_box`, `idempotent_runner`, `mcp_perm_proxy`, `tool_contract_lint`, `trajectory_scorer`).
  - `--bench`: exit 0, valid JSON, **FAIL**: `packages_benchmarked=['agent-policy-box', 'tool-contract-lint', 'idempotent-runner', 'mcp-perm-proxy', 'trajectory-scorer']` (`list`, expected `5`).
  - `--export-report /tmp/rev_agentbox.json`: exit 0, valid JSON written and removed.

### 3. Live HTTP Server Checks (`create_server("127.0.0.1", 0)`)
- **`gatekeeper`** (PASS):
  - `GET /`: `200 text/html; charset=utf-8` (17,410 bytes)
  - `GET /api/health`: `200`, `{'status': 'ok', 'product': 'gatekeeper', 'wrapped_packages': [...5], 'package_count': 5}`
  - `GET /api/scenarios`: `200`, `count=3`
  - `POST /api/run` (valid `{}`): `200`, `stages=5`
  - `POST /api/run` (invalid `{invalid json`): `400`, graceful JSON error
  - `GET /api/bench`: `200`, `packages_benchmarked=5`
- **`vericite`** (FAIL on `/api/bench` type):
  - `GET /`: `200 text/html; charset=utf-8` (20,229 bytes)
  - `GET /api/health`: `200`, `{'package_count': 5, 'product': 'vericite', 'status': 'ok', 'wrapped_packages': [...5]}`
  - `GET /api/scenarios`: `200`, `count=3`
  - `POST /api/run` (valid `{}`): `200`, `stages=5`
  - `POST /api/run` (invalid `{invalid json`): `400`, graceful JSON error
  - `GET /api/bench`: `200`, **FAIL**: `packages_benchmarked` is `list[str]` instead of `5`
- **`agentbox`** (FAIL on `/api/bench` type):
  - `GET /`: `200 text/html; charset=utf-8` (19,538 bytes)
  - `GET /api/health`: `200`, `{'package_count': 5, 'product': 'agentbox', 'status': 'ok', 'wrapped_packages': [...5]}`
  - `GET /api/scenarios`: `200`, `count=3`
  - `POST /api/run` (valid `{}`): `200`, `stages=5`
  - `POST /api/run` (invalid `{invalid json`): `400`, graceful JSON error
  - `GET /api/bench`: `200`, **FAIL**: `packages_benchmarked` is `list[str]` instead of `5`

### 4. Architecture, Guardrails & Ownership Checks (PASS)
- **Canonical layout & exports**: All 3 products have `README.md`, `pyproject.toml` (`dependencies = []`, `requires-python = ">=3.10"`, console script), `data/sample_scenarios.json`, `src/<name>/{__init__,_bootstrap,engine,server,cli}.py`, `tests/test_<name>.py`. All 5 required `__init__.py` exports (`ProductEngine`, `run_demo`, `run_benchmark`, `create_server`, `WRAPPED_PACKAGES` as `tuple`) are present.
- **Real package composition**: All 5 wrapped packages are genuinely imported and invoked in each `engine.py` (0 missing imports, no mocks/facades).
- **Guardrails**:
  - Zero external CDN assets in `<link>`/`<script>`/`<img>`.
  - Zero banned clichés in any HTML, README, or source code (matches only inside test assertion lists).
  - All 11 `site/kit/tokens.css` CSS variables present in all 3 `server.py` files with `@media (prefers-color-scheme: dark)` + `[data-theme="dark"]` and 0 hardcoded non-token hex colors.
- **Git status / M1 ownership**:
  ```text
   M experiments/results/live_summary.json
  ?? .agents/
  ?? PROJECT.md
  ?? TEST_INFRA.md
  ?? TEST_READY.md
  ?? products/
  ?? tests/e2e_products/
  ```
  Note: `experiments/results/live_summary.json` has timestamp `2026-12-05T23:01:46Z` (pre-existing baseline run before M1 started); `.agents/`, `PROJECT.md`, `TEST_INFRA.md`, `TEST_READY.md`, `tests/e2e_products/` belong to coordination / E2E track. No stray edits by M1 outside `products/gatekeeper/`, `products/vericite/`, `products/agentbox/`.
