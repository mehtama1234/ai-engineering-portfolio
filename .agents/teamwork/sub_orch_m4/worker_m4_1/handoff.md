# Worker M4 Handoff — `worker_m4_1`

## Summary
Completed **Milestone M4 — Unified Showcase Hub (`site/products.html`), Dual-Mode Server Integration, Verification Pipeline Upgrade & Documentation** strictly within Exclusive Write Ownership, with zero external runtime dependencies, zero external CDN assets, automatic `site/kit/tokens.css` light/dark theming, zero banned clichés, and zero Playwright overflows or console errors across all 48 desktop/mobile light/dark page checks.

---

## Files Created / Modified (Exclusive Write Ownership)
- **Created** `scripts/product_pages.py`:
  - Exports `build_products_html(page_shell)` and `collect_product_catalog()`.
  - Dynamically imports all 9 real flagship product engines (`gatekeeper`, `vericite`, `agentbox`, `inferlens`, `trustplane`, `dataforge`, `pilotpulse`, `edgeguard`, `loopcraft`) at site build time to embed real wrapped-package metadata (all 50 packages) and 27 real precomputed scenario baselines (3 per product).
  - Builds `site/products.html` using `page_shell("Products", "products", ...)` with CSS variables from `site/kit/tokens.css` exclusively (zero hardcoded hex colors), domain/keyword filtering, quickstart CLI/server commands, unified architecture map, and an interactive dual-mode Demo Studio that probes `fetch('runtime-mode.json')` (zero 404s on static GitHub Pages) and automatically upgrades to live `POST /api/products/<name>/run` when served by `workbench_server.py`.
- **Modified** `scripts/build_site.py`:
  - Imported `build_products_html` from `scripts.product_pages`.
  - Added `("products.html", "Products", "products")` to `nav_items` in `page_shell()`.
  - Added CTAs to `products.html` in `index.html` and the shared site footer.
  - Emitted `site/products.html` prior to step 8 (`site/manifest.json` SHA-256 hashing).
- **Regenerated** `site/**` (95 files hashed in `site/manifest.json`, including `site/products.html`).
- **Modified** `src/ai_jobs/workbench_server.py`:
  - Added idempotent stdlib product engine loading (`_load_product_engine`, `list_products_live`, `run_product_live`) for the strict 9-product allowlist (`PRODUCT_ALLOWLIST`).
  - Added `GET /api/products` returning all 9 products (`product_count: 9`, `total_wrapped_packages: 50`, metadata, wrapped packages, normalized scenarios).
  - Added `POST /api/products/<name>/run` with allowlist & path-traversal rejection (`404` JSON), safe JSON/object body validation (`400` JSON for malformed JSON, non-dict JSON, or invalid workflow/scenario input), and genuine delegation to `ProductEngine().run_workflow(body, scenario_id=scenario_id)`.
  - Updated `GET /runtime-mode.json` to advertise `"/api/products"` and `"/api/products/<name>/run"` in `endpoints`.
  - Updated `GET /api/health` to include `"products": 9`.
  - Preserved all existing endpoints (`/runtime-mode.json`, `/api/health`, `/api/match-jd`, `/api/kv-cache`, `/api/citation-check`, `/api/tailor-resume`, `/api/run-bench`, `/api/grade-lab`).
- **Modified** `scripts/verify_site.py`:
  - Replaced the `[:10]` alphabetical slice at line 98 with an explicit prioritized Playwright verification list: `products.html`, `index.html`, `workbench.html`, `packages.html`, `pulse.html`, `interview.html`, `architecture.html`, `showcase.html`, `themes.html`, `ledger.html`, `chapter-01.html`, `chapter-10.html` (12 pages × 2 viewports × 2 themes = 48 combos).
- **Modified** `pyproject.toml`: Added `testpaths = ["tests", "products"]` under `[tool.pytest.ini_options]`.
- **Modified** `go`: Extended from 9 to 10 stages, adding Stage `10/10` (`pytest -q tests/ products/`) and updating stage labels `1/10`..`10/10` (plus allowing directory guard check `-d` in `run_if_exists`).
- **Modified** `Dockerfile`: Added `COPY products/ ./products/`.
- **Modified** `README.md`, `VISION.md`, `ARCHITECTURE.md`: Documented the 9 flagship products, 50 wrapped packages, `site/products.html`, `/api/products` & `/api/products/<name>/run` endpoints, and 10-stage `./go` pipeline with zero banned clichés.
- **Created** `tests/test_products_hub.py`: 12 unit & integration tests covering `site/products.html` static/manifest/CDN/cliché/token/50-package contracts, live `/runtime-mode.json`, `/api/health`, `/api/products`, live `POST /api/products/<name>/run` across all 9 products (with scenario variation), error handling (`404` unknown/path-traversal, `400` malformed/non-dict/invalid scenario JSON), and existing workbench routes.

---

## Verification Commands & Exact Outputs

### 1. Site Build & Static + Playwright Verification
```bash
python3 scripts/build_site.py && python3 scripts/verify_site.py
```
Output (exit code `0`):
```text
Site Build PASS: 95 files hashed into site/manifest.json (packages=50/50, chapters=10/10)
Static: PASS | Browser: 48 combos, overflows=0, console_errors=0, external_reqs=0
```

### 2. Products Hub & End-to-End Platform Tests
```bash
pytest -q tests/test_products_hub.py tests/test_end_to_end_platform.py
```
Output (exit code `0`):
```text
..............                                                           [100%]
14 passed in 3.72s
```

### 3. All Root Platform Tests (`tests/` excluding `tests/e2e_products/`)
```bash
pytest -q tests/ --ignore=tests/e2e_products
```
Output (exit code `0`):
```text
..........................                                               [100%]
26 passed in 4.99s
```

### 4. Full `pytest -q tests/` (including E2E Track `tests/e2e_products/`)
```bash
pytest -q tests/
```
Output (exit code `1` — **106 passed, 6 failed**, all 6 outside M4 ownership):
- **All M4 tests and all M4 E2E tests passed 100%.**
- The 6 failures observed in `tests/e2e_products/` are outside M4's Exclusive Write Ownership and should be addressed in M5:
  1. `tests/e2e_products/test_tier1_features.py::test_product_cli_demo_and_bench[dataforge]` & `test_product_http_server_endpoints[dataforge]`: `products/dataforge` returns `packages_benchmarked` as a `list[str]` instead of `int` (`5`).
  2. 4 Playwright tests in `tests/e2e_products/test_tier3_cross_feature.py`: the `pytest` binary on PATH uses a Python environment without `playwright` installed (whereas `/opt/pyenv/versions/3.12.16/bin/python3` has `playwright` installed, which is why `python3 scripts/verify_site.py` passed all 48 Playwright combos).

### 5. `git status --short` Check
Only files within Exclusive Write Ownership were created/modified by `worker_m4_1` (note: `experiments/results/live_summary.json` was updated as a side effect of running the pre-existing `tests/test_workbench_pulse_live_lab.py` during `pytest -q tests/`; `products/`, `tests/e2e_products/`, and `packages/` were never modified).
