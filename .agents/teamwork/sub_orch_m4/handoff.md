# Milestone M4 Handoff — `sub_orch_m4`

## Status: **DONE — GATE PASSED (Iteration 1)**

All deliverables for **Milestone M4 — Unified Showcase Hub (`site/products.html`), Dual-Mode Server Integration, Verification Pipeline Upgrade & Documentation** have been implemented strictly within Exclusive Write Ownership and unanimously verified by a 5-agent Parallel Verification Wave (`auditor_m4` **CLEAN**, `reviewer_m4_primary` **APPROVE**, `reviewer_m4_secondary` **APPROVE**, `challenger_m4_1` **APPROVE**, `challenger_m4_2` **APPROVE**).

---

## Deliverables Implemented
1. **Unified Showcase Hub (`scripts/product_pages.py`, `scripts/build_site.py`, `site/products.html`, `site/manifest.json`)**:
   - Created `scripts/product_pages.py` (`build_products_html(page_shell)` + `collect_product_catalog()`) dynamically loading all 9 flagship product engines at build time to embed all 50 wrapped packages and 27 real scenario baselines.
   - Wired `build_products_html` into `scripts/build_site.py` prior to `site/manifest.json` SHA-256 hashing (`95 files hashed`), added `("products.html", "Products", "products")` to global `nav_items`, and added CTAs on `index.html` and the shared footer.
   - Zero external CDN assets, automatic `site/kit/tokens.css` light/dark theming (zero hardcoded hex colors in `product_pages.py` / `.pr-*`), zero banned clichés, interactive dual-mode Demo Studio probing `fetch('runtime-mode.json')` (zero 404s on static GitHub Pages; upgrades to live `POST /api/products/<name>/run` on `workbench_server.py`).
2. **Dual-Mode Server Integration (`src/ai_jobs/workbench_server.py`)**:
   - Added `GET /api/products` (all 9 products, 50 wrapped packages, normalized scenarios) and `POST /api/products/<name>/run` delegating genuinely to each real `products/<name>/src/<name>/engine.py` `ProductEngine.run_workflow(...)`.
   - Enforced strict 9-product allowlist + path-traversal rejection (`404` JSON) and malformed/non-dict/invalid-workflow JSON validation (`400` JSON, zero HTTP 500s).
   - Updated `/runtime-mode.json` to advertise `/api/products` and `/api/products/<name>/run`, updated `/api/health` to include `"products": 9`, and preserved all existing endpoints.
3. **Verification Pipeline, Container & Documentation**:
   - Upgraded `scripts/verify_site.py` (replaced `[:10]` slice with explicit 12-page priority list covering `products.html`, `index.html`, `workbench.html`, `packages.html`, `pulse.html`, `interview.html`, `architecture.html`, `showcase.html`, `themes.html`, `ledger.html`, `chapter-01.html`, `chapter-10.html` across `1280×800` & `390×844` in `light` & `dark` = 48 combos).
   - Updated `pyproject.toml` (`testpaths = ["tests", "products"]`), `go` (added Stage `10/10` running `pytest -q tests/ products/` while preserving Stages `1/10`..`9/10`), and `Dockerfile` (`COPY products/ ./products/`).
   - Updated `README.md`, `VISION.md`, and `ARCHITECTURE.md` (zero banned clichés).
   - Added `tests/test_products_hub.py` (12 unit & live integration tests).

---

## Verification Summary & Gate Verdicts
- **Site Build & Verification**: `python3 scripts/build_site.py && python3 scripts/verify_site.py` → `Site Build PASS: 95 files hashed` | `Static: PASS | Browser: 48 combos, overflows=0, console_errors=0, external_reqs=0`.
- **Unit & Integration Tests**:
  - `pytest -q tests/test_products_hub.py tests/test_end_to_end_platform.py` → `14 passed`
  - `pytest -q tests/ --ignore=tests/e2e_products` → `26 passed`
- **Gate Verdicts** (`GATE_STATUS.md`):
  - `auditor_m4`: **CLEAN** (`.agents/teamwork/sub_orch_m4/auditor_m4/handoff.md`)
  - `reviewer_m4_primary`: **APPROVE** (`.agents/teamwork/sub_orch_m4/reviewer_m4_primary/handoff.md`)
  - `reviewer_m4_secondary`: **APPROVE** (`.agents/teamwork/sub_orch_m4/reviewer_m4_secondary/handoff.md`)
  - `challenger_m4_1`: **APPROVE** (`.agents/teamwork/sub_orch_m4/challenger_m4_1/handoff.md`)
  - `challenger_m4_2`: **APPROVE** (`.agents/teamwork/sub_orch_m4/challenger_m4_2/handoff.md`)

---

## Handoff Notes for M5 (Outside M4 Exclusive Write Ownership)
1. **Pre-existing E2E failures outside M4 ownership** observed during full `pytest -q tests/` (106 passed, 6 failed — all M4 E2E tests passed 100%):
   - `products/dataforge`: `run_benchmark()` returns `packages_benchmarked` as `list[str]` instead of `int` (`5`), causing 2 failures in `tests/e2e_products/test_tier1_features.py`.
   - `tests/e2e_products/test_tier3_cross_feature.py` (4 Playwright tests): `pytest` (`/opt/pipx/bin/pytest`) runs in a pipx venv without `playwright`, whereas `python3` (`/opt/pyenv/versions/3.12.16/bin/python3`) has `playwright` installed (which is why `python3 scripts/verify_site.py` passes all 48 Playwright combos). M5 should either install `playwright` into the pytest env or have those 4 tests invoke `python3` subprocesses.
2. **Optional M5 hardening suggestions** from Secondary Reviewer: add a max `Content-Length` cap in `workbench_server.py` `do_POST` and a fallback `Exception` -> JSON `500` handler.
3. **Benign test side effect**: `experiments/results/live_summary.json` was updated when running pre-existing `tests/test_workbench_pulse_live_lab.py` (M5 should decide whether to keep or `git checkout` before commit).
