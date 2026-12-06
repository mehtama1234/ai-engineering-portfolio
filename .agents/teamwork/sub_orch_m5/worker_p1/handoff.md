# M5 Phase 1 E2E Pass Worker (`worker_p1`) Handoff

## Summary
All Phase 1 E2E fixes, Playwright dual-interpreter execution, and `workbench_server.py` POST hardening are complete and verified 100% GREEN with zero failures and zero skips.

## Modified Files
1. `products/dataforge/src/dataforge/engine.py`
   - Updated `DataForgeEngine.run_benchmark()` so `packages_benchmarked` returns `len(self.wrapped_packages)` (`int`, `5`) instead of a list, matching all other 8 products and `PROJECT.md`.
2. `products/dataforge/src/dataforge/server.py`
   - Updated the `runBench()` KPI card rendering to display numeric `data.packages_benchmarked` cleanly (with array fallback).
3. `products/dataforge/tests/test_dataforge.py`
   - Updated unit, CLI (`--bench`), and HTTP (`GET /api/bench`) assertions to verify `packages_benchmarked` is `int` equal to `len(WRAPPED_PACKAGES)` (`5`).
4. `tests/e2e_products/test_tier3_cross_feature.py`
   - Updated `_verify_playwright_page()` to run genuine Playwright Chromium checks in-process when `playwright.sync_api` is importable, or via a `subprocess.run` fallback to system `python3` (`/opt/pyenv/shims/python3`) when running under bare `/opt/pipx/bin/pytest`.
   - Passed `color_scheme=theme` and `args=["--disable-dev-shm-usage"]` to Chromium launch (preventing container `/dev/shm` renderer crashes on `site/products.html`) while verifying both `1280x800` and `390x844` viewports in `light` and `dark` themes, status `200`, zero horizontal overflow, zero console/page errors, and zero external requests.
5. `src/ai_jobs/workbench_server.py`
   - Added `MAX_POST_BODY_BYTES = 1024 * 1024` (1 MiB) cap in `CombinedWorkbenchHandler.do_POST` (returning HTTP `413` JSON on oversized payloads and `400` on negative/invalid `Content-Length`).
   - Added top-level `(ValueError, TypeError, KeyError)` → JSON `400` and `Exception` → JSON `500` handlers in `do_POST` so adversarial payloads never leak raw tracebacks or crash the server.

## Verification Commands & Exact Outputs (Post-Final Edit)

1. **`./go`** (exit code `0`):
   ```text
   ==> 1/10 Zero-GPU local experiments
   Experiments PASS: 10 deterministic labs in 82.33 ms -> experiments/results/summary.json
   ==> 2/10 Live HTTP OpenAI-compatible benchmark lab
   Live Benchmark PASS (local_http_reference_server): 6/6 passed | p50=9.53ms p95=50.4ms | tokens=232 | fallback=1/1
   ==> 3/10 10 Broken-System Production Debugging Labs
   Labs Verify PASS: 10/10 debugging labs verified (10/10 broken fail, 10/10 solutions pass)
   ==> 4/10 50-Package live --bench receipts
   Package Benchmarks PASS: 50/50 packages benchmarked -> experiments/results/package_benchmarks.json
   ==> 5/10 Longitudinal Market Pulse (50-company panel)
   Market Pulse PASS: window=2026-11-19..2026-11-25 | panel=50/50 companies
   ==> 6/10 Production package unit tests (50 packages)
   Package Suite Tests: 50/50 passed
   ==> 7/10 Factory manifest & disjoint path check
   Factory Verify PASS: 60 projects (tracks={'package': 50, 'chapter': 10}) | batch_size=10 | state={'done': 60}
   ==> 8/10 Build Sense-to-Silicon editorial site & workbench
   Site Build PASS: 95 files hashed into site/manifest.json (packages=50/50, chapters=10/10)
   ==> 9/10 Verify links, hashes & Playwright layout
   Static: PASS | Browser: 48 combos, overflows=0, console_errors=0, external_reqs=0
   ==> 10/10 Root platform & 9 flagship product tests
   209 passed in 69.51s (0:01:09)

   ALL GREEN.
   ```

2. **`pytest -q`** (`/opt/pipx/bin/pytest`, exit code `0`):
   ```text
   209 passed in 74.67s (0:01:14)
   ```
   (0 failures, 0 skips — all 4 Playwright tests ran genuinely via subprocess fallback to `/opt/pyenv/shims/python3`.)

3. **`python3 -m pytest -q`** note:
   - Bare `python3 -m pytest -q` reports `/opt/pyenv/versions/3.12.16/bin/python3: No module named pytest` because `pytest` is installed only in `/opt/pipx/venvs/pytest`, while `playwright` is installed in `/opt/pyenv/versions/3.12.16`.
   - Verified the in-process Playwright code path explicitly with `PYTHONPATH=/opt/pipx/venvs/pytest/lib/python3.12/site-packages python3 -m pytest -q tests/e2e_products/test_tier3_cross_feature.py -k playwright` → `4 passed, 14 deselected in 20.33s` (exit code `0`).

4. **Git Hygiene**:
   - Restored `experiments/results/live_summary.json` with `git checkout -- experiments/results/live_summary.json`.
   - No commits or pushes were performed (ready for Phase 2 verification wave).
