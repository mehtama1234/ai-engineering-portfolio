# Primary Reviewer Handoff — `reviewer_m4_primary`

## Verdict: **APPROVE**

Milestone M4 (**Unified Showcase Hub `site/products.html`, Dual-Mode Server Integration, Verification Pipeline Upgrade & Documentation**) meets all requirements in `ORIGINAL_REQUEST.md` and `PROJECT.md`, passes all static, Playwright, unit, and live HTTP integration checks, and strictly respects Exclusive Write Ownership.

---

## Independent Verification Commands & Exact Outputs

### 1. Site Build & Static + Playwright Verification
```bash
python3 scripts/build_site.py && python3 scripts/verify_site.py
```
Exit code: `0`
```text
Site Build PASS: 95 files hashed into site/manifest.json (packages=50/50, chapters=10/10)
Static: PASS | Browser: 48 combos, overflows=0, console_errors=0, external_reqs=0
```

### 2. Products Hub & End-to-End Platform Tests
*(Note: `/opt/pyenv/versions/3.12.16/bin/python3 -m pytest` reports `No module named pytest` because `pytest` is installed via pipx at `/opt/pipx/bin/pytest`, matching `./go` line 27.)*
```bash
which pytest && pytest -q tests/test_products_hub.py tests/test_end_to_end_platform.py
```
Exit code: `0`
```text
/opt/pipx/bin/pytest
..............                                                           [100%]
14 passed in 4.13s
```

### 3. All Root Platform Tests (`tests/` excluding `tests/e2e_products/`)
```bash
pytest -q tests/ --ignore=tests/e2e_products
```
Exit code: `0`
```text
..........................                                               [100%]
26 passed in 5.64s
```

### 4. Live Playwright Dual-Mode Upgrade Check (`workbench_server.py` + `site/products.html`)
Started `CombinedWorkbenchHandler` on an ephemeral port and drove `http://127.0.0.1:<port>/products.html` in headless Chromium:
- `#prod-runtime-pill` automatically upgraded to `Mode: Live Python Backend` via `GET /runtime-mode.json`.
- Clicking `#studio-run` executed `POST /api/products/gatekeeper/run` and rendered `Live Python Backend` output in `#studio-out` with `0` console/page errors.
```text
LIVE_PLAYWRIGHT_DUAL_MODE_PASS: Mode: Live Python Backend
```

---

## Code & Contract Audit Evidence

1. **`scripts/product_pages.py` (589 lines) & `site/products.html`**:
   - Uses stdlib only (`html`, `importlib`, `json`, `sys`, `pathlib`, `typing`).
   - `collect_product_catalog()` (lines 125–174) dynamically imports all 9 real product engines and computes deterministic build-time baselines across all 27 scenarios.
   - `build_products_html(page_shell)` (lines 177–588) returns `page_shell("Products", "products", body, extra_style=extra_css)`.
   - All `.pr-*` styles (lines 183–219) use `site/kit/tokens.css` variables exclusively (`var(--paper)`, `var(--sand)`, `var(--ink)`, `var(--muted)`, `var(--rust)`, `var(--line)`, `var(--line-strong)`, `var(--espresso)`, `var(--on-espresso)`, `var(--peach-soft)`, `var(--page)`), with zero hardcoded hex colors.
   - Showcases all 9 flagship products and all 50 wrapped packages, with zero external CDN assets and zero banned clichés.
   - Dual-mode JS (lines 450–487, 573–584) probes `fetch('runtime-mode.json')` cleanly with zero 404s in static mode and upgrades to `POST /api/products/<name>/run` when served by `workbench_server.py`.

2. **`scripts/build_site.py`**:
   - Imports `build_products_html` (line 20), adds `("products.html", "Products", "products")` to `nav_items` (line 53), adds CTAs in hero and footer (lines 142, 341), and writes `site/products.html` (line 614) prior to `site/manifest.json` SHA-256 hashing (95 files hashed).

3. **`scripts/verify_site.py`**:
   - Replaces the old `[:10]` slice with `priority_pages` (lines 99–113) explicitly covering `products.html`, `index.html`, `workbench.html`, `packages.html`, `pulse.html`, `interview.html`, `architecture.html`, `showcase.html`, `themes.html`, `ledger.html`, `chapter-01.html`, `chapter-10.html` across `1280×800` and `390×844` in `light` and `dark` themes (48 combos, 0 overflows, 0 console errors, 0 external requests).

4. **`src/ai_jobs/workbench_server.py` (347 lines)**:
   - `GET /runtime-mode.json` (lines 240–258) advertises `"/api/products"` and `"/api/products/<name>/run"`.
   - `GET /api/health` (lines 259–270) includes `"products": len(PRODUCT_CATALOG)` (`9`).
   - `GET /api/products` (lines 271–273, 118–154) returns all 9 products and all 50 wrapped packages.
   - `POST /api/products/<name>/run` (lines 297–309, 157–164) enforces `PRODUCT_ALLOWLIST` + path-traversal checks (`404` JSON), validates JSON object payloads & workflow inputs (`400` JSON), and delegates genuinely to `mod.ProductEngine().run_workflow(body, scenario_id=scenario_id)`.
   - All existing endpoints (`/api/match-jd`, `/api/kv-cache`, `/api/citation-check`, `/api/tailor-resume`, `/api/run-bench`, `/api/grade-lab`) preserved intact (lines 311–331).

5. **Build, Container, Pipeline & Docs**:
   - `pyproject.toml` (line 18): `testpaths = ["tests", "products"]`, zero runtime dependencies.
   - `go` (lines 18–27): preserves all 9 existing stages (`1/10`..`9/10`) and adds Stage `10/10` (`pytest -q tests/ products/`).
   - `Dockerfile` (line 7): `COPY products/ ./products/`.
   - `README.md`, `VISION.md`, `ARCHITECTURE.md`: accurately document the 9 products, 50 wrapped packages, `site/products.html`, API routes, and 10-stage `./go` pipeline with zero banned clichés.
   - `tests/test_products_hub.py` (235 lines): 12 thorough tests covering static/manifest/CDN/cliché/token contracts, live APIs across all 9 products, error handling, and backward compatibility.

6. **Exclusive Write Ownership**:
   - Verified via `git status --short`: `products/**`, `tests/e2e_products/**`, and `packages/**` were not modified by M4.
