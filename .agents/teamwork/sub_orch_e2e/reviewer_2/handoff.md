# Secondary Review Handoff (`reviewer_2`) — E2E Testing Track (`sub_orch_e2e`)

## Verdict
**APPROVE**

All 5 files under `tests/e2e_products/` and `TEST_INFRA.md` satisfy every opaque-box discipline, zero collection-time coupling, guardrail, edge-case, and documentation accuracy requirement.

---

## Independent Verification Commands Run

1. **Collection-time coupling & syntax check**:
   - `pytest --collect-only -q tests/e2e_products/` → **86 tests collected in 0.04s, 0 errors**.
   - `python3 -m py_compile tests/e2e_products/*.py` → **exit code 0**.
2. **AST audit of top-level & dynamic imports** across all 5 files in `tests/e2e_products/`:
   - Zero top-level imports of `products/`, `ai_jobs`, or `playwright`.
   - Top-level imports are strictly Python stdlib, `pytest`, and `tests.e2e_products.conftest`.
   - Dynamic imports are deferred strictly to runtime helpers:
     - `tests/e2e_products/conftest.py:292,298` (`importlib.import_module(f"{product}.server")` / `importlib.import_module(product)` for public `create_server`)
     - `tests/e2e_products/conftest.py:324` (`importlib.import_module("ai_jobs.workbench_server")` for public `CombinedWorkbenchHandler`, verified at `src/ai_jobs/workbench_server.py:95`)
     - `tests/e2e_products/test_tier3_cross_feature.py:30` (`from playwright.sync_api import sync_playwright`)
3. **Catalog & guardrail helper edge-case verification**:
   - Verified `PRODUCTS_SPEC` in `tests/e2e_products/conftest.py:29-98` maps 9 products to 50 unique package slugs that match `packages/*` on disk 1-to-1 (`Spec == Disk: True`).
   - Tested `VisibleTextAndAssetsParser`, `find_banned_cliches`, and `find_external_urls` against synthetic HTML containing `<script>`/`<style>` clichés, external `<link>`/`<script>`/`<img>` URLs, external `<a href="https://...">` links, and case/word-boundary variations of all 6 banned phrases. All behaved as specified.

---

## Detailed Audit Findings

### 1. Zero Collection-Time Coupling
- **PASS**: `tests/e2e_products/` collects 86 tests in 0.04s with 0 errors and zero top-level imports from `products/` or `ai_jobs`.

### 2. Opaque-Box Discipline
- **PASS**: All assertions interact strictly through public contracts:
  - Filesystem & packaging (`README.md`, `pyproject.toml`, `data/sample_scenarios.json`, canonical layout, `site/products.html`, `site/index.html`, `site/manifest.json`, `site/runtime-mode.json`, `site/kit/tokens.css`).
  - CLI (`python3 -m <product>.cli --demo|--bench|--export-report`).
  - HTTP API (`GET /`, `GET /api/health`, `GET /api/scenarios`, `POST /api/run`, `GET /api/bench`, `GET /api/products`, `POST /api/products/<name>/run`, `GET /runtime-mode.json`).
  - Browser/HTML (`VisibleTextAndAssetsParser`, Playwright headless Chromium).
- No private helpers or internal data structures are imported.

### 3. Guardrail Assertions (Tiers 2 & 3)
- **AST Zero-External-Imports (`test_tier2_boundaries.py:51-87`) — PASS**:
  - `allowed_roots` = `set(sys.stdlib_module_names) | {"__future__", product} | {slug.replace("-", "_") for slug in PRODUCTS_SPEC[product]}`.
  - Handles `ast.Import` (`alias.name.split(".")[0]`), `ast.ImportFrom` with `node.level == 0 and node.module` (`node.module.split(".")[0]`), and permits relative imports (`node.level > 0`).
  - Enforces per-product scoping across all 50 wrapped package module names.
- **Banned Cliché Check (`conftest.py:105-112, 129-181`, `test_tier2_boundaries.py:106-116, 174-177`) — PASS**:
  - Covers all 6 banned phrases (`revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`) with `\b...\b` and `re.IGNORECASE`.
  - `VisibleTextAndAssetsParser` tracks `_skip_depth` to skip `<script>` and `<style>` bodies in HTML.
  - Applied to all 9 standalone product UIs, all 9 `README.md` files, and `site/products.html`.
- **Zero-CDN Check (`conftest.py:148-155, 169-171, 184-190`, `test_tier2_boundaries.py:101-104, 169-172`, `test_tier3_cross_feature.py:53-63, 89-91`) — PASS**:
  - Checks `<link href>`, `<script src>`, and `<img src>` while keeping `<a href>` separate (allowing outbound `<a href="https://...">` links).
  - Reinforced at runtime in Tier 3 Playwright via `_on_request` blocking any request outside `allowed_origin` (`data:` and `blob:` permitted).
- **Light/Dark CSS Token Check (`conftest.py:114-119`, `test_tier2_boundaries.py:118-127, 179-187`) — PASS**:
  - Checks `--page`, `--paper`, `--ink`, `--rust`, `prefers-color-scheme`, and `data-theme` on all 9 standalone product UIs, and checks `kit/tokens.css` link + token definitions + `prefers-color-scheme` + `data-theme="dark"` for `site/products.html`.
- **Dynamic Input Sensitivity (`test_tier4_scenarios.py:23-98`) — PASS**:
  - Discovers scenarios dynamically via `GET /api/scenarios`, supports both flat and nested `{"id", "payload"}` shapes without coupling to undocumented field names, falls back to recursive `_perturb_value` if only 1 scenario is returned, and asserts `(stages, summary)` differs between distinct inputs to catch static/hardcoded stubs.

### 4. `TEST_INFRA.md` Accuracy
- **PASS**: File paths, tier breakdown, 9 products / 50 wrapped packages table, representative Playwright targets (`gatekeeper`, `trustplane`, `loopcraft`), and coverage/collection gates accurately match the implemented 86-test suite (Tier 1: 29, Tier 2: 29, Tier 3: 18, Tier 4: 10).

---

## Non-Blocking Observations (No Changes Required)
1. `find_external_urls` in `tests/e2e_products/conftest.py:184-190` checks `http://` and `https://` prefixes (matching `PROJECT.md:102`); protocol-relative URLs (`//cdn...`) are not matched statically there, though Playwright's runtime `_on_request` check in `test_tier3_cross_feature.py:53-63` would catch them during page load.
2. `_verify_playwright_page` in `test_tier3_cross_feature.py:37-74` tests `light`/`dark` via `data-theme` attribute switching; `prefers-color-scheme` is verified statically in Tier 2 (`test_tier2_boundaries.py:122,186`).
