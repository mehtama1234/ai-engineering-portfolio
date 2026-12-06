# E2E Test Writer Handoff — `tests/e2e_products/`

## Summary
Built the complete opaque-box, requirement-driven 4-Tier E2E test suite in `tests/e2e_products/` covering all 9 flagship deployable products (50 wrapped packages), `site/products.html`, `site/manifest.json`, dual-mode `/runtime-mode.json`, and `src/ai_jobs/workbench_server.py`.

All 5 files compile cleanly with `py_compile` and collect **86 tests with 0 errors** via `pytest --collect-only -q tests/e2e_products/` (with zero top-level imports of `products/` or `ai_jobs`).

## Files Created
1. `tests/e2e_products/conftest.py`
   - Defines `REPO_ROOT`, `PRODUCTS_SPEC` (9 flagship products → 50 exact package slugs), `PRODUCT_NAMES`, `ALL_50_PACKAGES`, `BANNED_CLICHES`, `REQUIRED_CSS_TOKENS`, `PLAYWRIGHT_VIEWPORTS`, and `PLAYWRIGHT_THEMES`.
   - Provides `VisibleTextAndAssetsParser(HTMLParser)`, `find_banned_cliches`, `find_external_urls`, `assert_stages_cover_packages`, `run_product_cli`, `http_request`, `http_get_json`, `http_post_json`, and ephemeral-port server context managers `product_server_url`, `workbench_server_url`, and `static_site_server_url`.
   - Uses dynamic `importlib` inside context managers only (zero collection-time coupling).
2. `tests/e2e_products/test_tier1_features.py` (**29 collected tests**)
   - `test_product_layout_metadata_and_zero_deps` (9 products): canonical layout, `tomllib` check for `dependencies == []`, `requires-python` containing `3.10`, `[project.scripts]` defining `<product>`, substantive `README.md` mentioning all wrapped packages, valid non-empty `data/sample_scenarios.json`.
   - `test_product_cli_demo_and_bench` (9 products): `python3 -m <product>.cli --demo` and `--bench` JSON contract validation.
   - `test_product_http_server_endpoints` (9 products): live standalone server `GET /`, `GET /api/health`, `GET /api/scenarios`, `POST /api/run`, `GET /api/bench`.
   - `test_site_products_html_present_and_complete` (1): `site/products.html` presence, `site/index.html` nav link, all 9 product names and all 50 wrapped package slugs.
   - `test_workbench_server_products_api` (1): live `workbench_server.py` `GET /api/health` (`products == 9`), `GET /runtime-mode.json` (`live_python_backend` + `/api/products`), `GET /api/products` (all 9 products & 50 packages), and `POST /api/products/<name>/run` across all 9 products.
3. `tests/e2e_products/test_tier2_boundaries.py` (**29 collected tests**)
   - `test_product_server_invalid_payloads_return_4xx` (9 products): malformed JSON (`{broken json`) and non-object JSON (`[1, 2, 3]`) return 4xx JSON without crashing; `/api/health` stays 200.
   - `test_product_zero_external_runtime_imports` (9 products): AST scan of `products/<product>/src/**/*.py` enforcing stdlib + product + wrapped packages only.
   - `test_product_ui_zero_cdn_zero_cliches_and_theme_tokens` (9 products): zero external CDN URLs in `<link>`/`<script>`/`<img>`, zero banned clichés in UI visible text and `README.md`, presence of `--page`, `--paper`, `--ink`, `--rust`, `prefers-color-scheme`, and `data-theme`.
   - `test_workbench_server_invalid_product_and_malformed_json` (1): 404 JSON for unknown product and 4xx JSON for malformed JSON.
   - `test_site_products_html_guardrails` (1): zero CDN, zero clichés, `kit/tokens.css` linked, and required light/dark CSS tokens present in `site/kit/tokens.css`.
4. `tests/e2e_products/test_tier3_cross_feature.py` (**18 collected tests**)
   - `test_product_server_concurrent_requests` (3 representative products: `gatekeeper`, `trustplane`, `loopcraft`): 12 concurrent mixed requests via `ThreadPoolExecutor(max_workers=6)`.
   - `test_cli_export_report_roundtrip` (9 products): `--export-report <tmp_path>` file creation and JSON schema validation.
   - `test_dual_mode_runtime_mode_consistency` (1): static `site/runtime-mode.json` (`static_browser`) vs live `workbench_server.py` `/runtime-mode.json` (`live_python_backend` + `/api/products`).
   - `test_site_manifest_sha256_includes_products_html` (1): verifies `site/manifest.json` `files["products.html"]` `bytes` and `sha256` match disk.
   - `test_playwright_site_products_html_layout_and_themes` (1): Playwright desktop (`1280x800`) + mobile (`390x844`) in `light` and `dark` themes verifying zero overflow, zero console/page errors, zero external requests.
   - `test_playwright_standalone_product_uis_layout_and_themes` (3 representative products: `gatekeeper`, `trustplane`, `loopcraft`): Playwright desktop/mobile light/dark verification against live standalone product servers.
5. `tests/e2e_products/test_tier4_scenarios.py` (**10 collected tests**)
   - `test_product_dynamic_input_sensitivity_journey` (9 products): discovers scenarios via `GET /api/scenarios`, executes two distinct scenarios (or a genuinely perturbed custom payload), and asserts both succeed covering all wrapped packages AND produce distinct `stages`/`summary` outputs.
   - `test_workbench_hub_to_product_end_to_end_journey` (1): end-to-end journey from `GET /products.html` -> `GET /runtime-mode.json` -> `GET /api/products` -> live `POST /api/products/<name>/run` across all 9 products.

## Verification Commands & Exact Outputs

### 1. Syntax check & collection gate
Command:
```bash
python3 -m py_compile tests/e2e_products/*.py && pytest --collect-only -q tests/e2e_products/
```
Result:
- Exit code: `0`
- Output summary: `86 tests collected in 0.15s` (0 errors)

### 2. Per-tier & full `tests/` collection counts
Command:
```bash
for f in tests/e2e_products/test_tier*.py; do echo "=== $f ==="; pytest --collect-only -q "$f" | tail -n 1; done && echo "=== ALL tests/ ===" && pytest --collect-only -q tests/ | tail -n 1
```
Output:
```text
=== tests/e2e_products/test_tier1_features.py ===
29 tests collected in 0.02s
=== tests/e2e_products/test_tier2_boundaries.py ===
29 tests collected in 0.02s
=== tests/e2e_products/test_tier3_cross_feature.py ===
18 tests collected in 0.02s
=== tests/e2e_products/test_tier4_scenarios.py ===
10 tests collected in 0.02s
=== ALL tests/ ===
100 tests collected in 0.09s
```
