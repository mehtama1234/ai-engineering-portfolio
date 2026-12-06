# Whole-Project Forensic Integrity Audit — Milestone M5 (`auditor_m5`)

## Verdict: **CLEAN**

All 9 flagship products, all 50 wrapped packages, `site/products.html`, `scripts/product_pages.py`, `src/ai_jobs/workbench_server.py`, `tests/e2e_products/`, `tests/test_products_hub.py`, all 9 `products/*/tests/test_*.py`, and all modified repository files passed independent whole-project forensic inspection with **zero integrity violations**.

---

## 1. Genuine Delegation of All 50 Packages (AST + Runtime Verification)
- **Coverage**: `50/50` packages from `packages/` are wrapped across the 9 products (`50` total entries, `50` unique, `0` missing, `0` extra):
  - `products/gatekeeper` (5): `eval-gate`, `llm-judge-calib`, `trace-replay-diff`, `drift-sentinel`, `redteam-harness`
  - `products/vericite` (5): `hybrid-rag-eval`, `chunk-provenance`, `citation-verifier`, `context-budgeter`, `lineage-guard`
  - `products/agentbox` (5): `agent-policy-box`, `tool-contract-lint`, `idempotent-runner`, `mcp-perm-proxy`, `trajectory-scorer`
  - `products/inferlens` (5): `kv-cache-planner`, `batch-slo-sim`, `quant-tradeoff-lab`, `routing-fallback-sim`, `serving-cost-model`
  - `products/trustplane` (10): `prompt-inject-shield`, `pii-redaction-gate`, `model-card-auditor`, `policy-as-tests`, `incident-runbook-gen`, `clinical-hitl-gate`, `consent-lineage-kit`, `safety-case-builder`, `regulated-audit-pack`, `triage-abstention-lab`
  - `products/dataforge` (5): `pref-pair-auditor`, `dpo-rlhf-sim`, `synth-data-filter`, `leakage-detector`, `ablation-ledger`
  - `products/pilotpulse` (5): `workflow-roi-calc`, `adoption-rework-sim`, `ai-prd-scorer`, `rollout-gatekeeper`, `tco-build-vs-buy`
  - `products/edgeguard` (5): `sim2real-envelope`, `sensor-fault-abort`, `accel-roofline-calc`, `edge-thermal-budget`, `fleet-telemetry-pack`
  - `products/loopcraft` (5): `voice-turn-latency`, `bio-assay-loop`, `grid-forecast-dispatch`, `ats-skill-mapper`, `portfolio-proof-cli`
- **AST Call Verification**: Every `products/<name>/src/<name>/engine.py` imports and invokes real classes and functions from every single one of its wrapped packages (including module-alias calls verified in `dataforge`, `inferlens`, `loopcraft`, and `trustplane`). Zero `ImportError` fallbacks or swallowed exceptions exist in any `engine.py` (the only `except` clauses are narrow domain validation/integrity handlers: `ValueError` in `agentbox`/`pilotpulse`, `ftp.BundleIntegrityError` in `edgeguard`, `BudgetOverflowError` in `vericite`).
- **Runtime & Sensitivity Verification**:
  - Dynamically instantiated all 9 `ProductEngine`s, ran `run_demo()` and `run_benchmark()`, and confirmed via `sys.modules[mod].__file__` that all `50/50` package modules loaded directly from `packages/<slug>/src/` (zero mocks or shadows).
  - Verified scenario output sensitivity across all 9 products (`scenario_diff=True` for `9/9`): different scenarios produce genuinely distinct stage computation outputs (zero hardcoded stage outputs).

## 2. Zero External Runtime Dependencies
- **`pyproject.toml` Audit**: Root `pyproject.toml` and all 9 `products/*/pyproject.toml` declare `requires-python = ">=3.10"` and `dependencies = []` (no optional runtime dependencies).
- **AST Import Scan (`products/*/src/`, `src/`, `scripts/`)**:
  - **Zero** third-party imports in `products/*/src/` and `src/` (only Python 3.10+ stdlib, local `packages/`, `products/`, `ai_jobs`, and `labs.grade`).
  - Only non-stdlib import in `scripts/` is `playwright.sync_api` in `scripts/verify_site.py:94` (dev/CI verification script, not runtime).

## 3. Genuine Tests & Zero Cheating
- **Static AST + Regex Audit** across all 15 test files (`tests/e2e_products/*.py`, `tests/test_products_hub.py`, `products/*/tests/test_*.py`, 101 test functions):
  - **0** `@pytest.mark.skip`, `@unittest.skip`, `@pytest.mark.xfail`, `pytest.skip()`, or `self.skipTest()`.
  - **0** `unittest.mock`, `MagicMock`, `monkeypatch`, or `@patch` usages.
  - **0** literal `assert True` or tautological bypasses.
- **Direct Inspection of `tests/e2e_products/test_tier3_cross_feature.py`**:
  - Confirmed `_verify_playwright_page` executes genuine headless Chromium via `playwright.sync_api` (in-process if available, or via subprocess using a Python interpreter with `playwright.sync_api` installed, raising `RuntimeError` if unavailable — never skipping or faking).
  - Verifies `status == 200`, `scrollWidth <= innerWidth + 1`, zero `console_errors`, zero `page_errors`, and zero `external_requests` across all desktop/mobile × light/dark combinations for `site/products.html` and representative standalone product UIs.
- **Independent Live Test Execution**:
  - Ran `/opt/pipx/bin/pytest -q tests/ products/` → **`209 passed in 94.08s` (`0 failed`, `0 skipped`, `0 xfailed`)**.

## 4. Guardrails & Integration Inspection
- **Zero External CDN URLs**: Scanned 51 files (all `site/*.html` including `site/products.html`, all 9 `products/*/src/*/server.py`, and `scripts/product_pages.py`) for `http://`/`https://` in `<link>`, `<script>`, `<img>`, `@import`, and `url()`. Result: **0 hits**.
- **Zero Banned Clichés**: Scanned 63 files (all `site/*.html`, all 9 `products/*/README.md`, all 9 `products/*/src/*/server.py`, `README.md`, `VISION.md`, `ARCHITECTURE.md`, and `scripts/product_pages.py`) for whole-word case-insensitive `revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`. Result: **0 hits**.
- **Dual-Mode Showcase & Server Integration**:
  - `scripts/product_pages.py` dynamically invokes all 9 real `ProductEngine`s at build time to embed real precomputed baselines for static GitHub Pages mode, uses `site/kit/tokens.css` variables exclusively, and upgrades to live `POST /api/products/<name>/run` when served by `workbench_server.py`.
  - `src/ai_jobs/workbench_server.py` enforces `PRODUCT_ALLOWLIST`, payload size limits (`MAX_POST_BODY_BYTES`), path traversal rejection, JSON object validation, and dispatches `GET /api/products` and `POST /api/products/<name>/run` to the real product engines.
  - `scripts/verify_site.py` explicitly verifies `products.html` alongside key hub and chapter pages; `pyproject.toml` sets `testpaths = ["tests", "products"]`; `./go` includes Stage `10/10` (`pytest -q tests/ products/`).
- **Working Tree Hygiene**: No source files were modified by this audit, and no untracked files were created outside `.agents/teamwork/sub_orch_m5/auditor_m5/handoff.md`. Note for M5 commit step: remember to exclude `.agents/`, `PROJECT.md`, `TEST_INFRA.md`, and `TEST_READY.md` from `git add` per `PROJECT.md` §4.
