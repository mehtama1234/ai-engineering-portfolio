# Challenger 2 (`challenger_2`) — Milestone M3 Adversarial Verification Report

**Target**: `products/loopcraft` + Cross-Product Uniformity (`products/pilotpulse`, `products/edgeguard`, `products/loopcraft`)  
**Workspace**: `/home/antigravity/mehtama1234/ai-engineering-portfolio`  
**Probe Isolation**: Created isolated temp directory via `mktemp -d` (`/tmp/tmp.6FPPeFsQJn`), ran all adversarial pytest + Playwright probes there, and deleted it (`rm -rf /tmp/tmp.6FPPeFsQJn`, verified `TMPDIR_REMOVED_OK`). Zero repository working-tree files were modified.

---

## 1. Real Delegation & Input Sensitivity (`products/loopcraft`)

Executed 6 dedicated perturbation/determinism pytest probes via `/opt/pipx/bin/pytest -v` against `loopcraft.ProductEngine.run_workflow(...)` — **6/6 PASSED**:

1. **Determinism (`test_loopcraft_determinism`)**: Two consecutive runs of `production_closed_loop_pass` returned byte-for-byte identical dicts with `decision == "pass"`.
2. **`voice-turn-latency` (`test_loopcraft_voice_turn_latency_sensitivity`)**: Switching `voice.preset` from `edge_low_latency` to `cascade_batch`, lowering `target_turn_ms` to `600.0`, and raising `burst_probability` (`0.25`) / `burst_multiplier` (`2.4`) increased `p50_ms` and `p95_ms`, flipped `meets_p95_target` to `False`, altered `jitter.turn_jitter_p95_ms`, and flipped overall `decision` to `"block"`. Identical on repeat run.
3. **`bio-assay-loop` (`test_loopcraft_bio_assay_loop_sensitivity`)**: Boosting `CMPD-105` prior/measured activity, lowering `control_z_prime` to `0.20`/`0.25`, switching strategy to `"ei"`, and setting `batch_size = 2` changed `top_candidate` to `"CMPD-105"`, shortened `recommended_batch` to 2, flagged `>= 2` `low_z_prime_assays`, and lowered `hit_rate_summary.observed_hit_rate`.
4. **`grid-forecast-dispatch` (`test_loopcraft_grid_forecast_dispatch_sensitivity`)**:
   - Doubling `price_per_mwh` increased `dp_dispatch.total_cost_usd` and changed both `dp_dispatch.savings_usd` and `receding_horizon.total_cost_usd`.
   - Enforcing real `GridConstraints` validation (`initial_grid_import_mw <= max_grid_import_mw`, verified directly when `max_grid_import_mw=25.0` with `initial_grid_import_mw=55.0` raised `ValueError` from `packages/grid-forecast-dispatch/src/grid_forecast_dispatch/core.py:154`). Setting `max_grid_import_mw=25.0`, `initial_grid_import_mw=20.0` produced `dp_dispatch.feasible == False`, `total_unserved_load_mwh > 0`, and `decision == "block"`.
5. **`ats-skill-mapper` (`test_loopcraft_ats_skill_mapper_sensitivity`)**: Clearing `owned_packages` and changing `hours_per_week` to `20.0` reduced `covered_count` and `weighted_coverage_score`, increased `missing_count`, changed `four_week_plan.total_planned_hours`, and downgraded `decision` to `"warn"`.
6. **`portfolio-proof-cli` (`test_loopcraft_portfolio_proof_cli_sensitivity`)**:
   - Changing `verify_signing_key`, `candidate_name`, and a benchmark value mutated both `packet_digest` and `merkle_root`, flipped `manifest_verification.valid` to `False`, and set `decision == "block"`.
   - Setting `test_receipts[0].failed = 3` set `failed_tests == 3` and `decision == "block"`.

---

## 2. Edge Cases & Error Handling (`products/loopcraft`)

Executed 3 dedicated edge-case & concurrency pytest probes — **3/3 PASSED**:

- **Engine validation (`test_loopcraft_engine_invalid_inputs`)**: Unknown `scenario_id` (kwarg and payload), empty `scenario_id`, unknown voice preset, out-of-range `voice.samples`, empty `bio_assay.candidates`, empty `grid_dispatch.forecast_inputs`, whitespace `ats_career.job_posting`, and non-dict payload (`list`) all raised `ValueError`.
- **HTTP server error handling (`test_loopcraft_server_error_handling`)**:
  - Unknown `scenario_id` on `POST /api/run` → HTTP `400` JSON (`{"error": ...}`).
  - Malformed JSON (`{not valid json`) → HTTP `400` JSON.
  - Whitespace-only body (`"   "`) → HTTP `400` JSON.
  - Zero-length empty body (`b""`, `Content-Length: 0`) → gracefully defaults to `{}` and runs default scenario (`200` OK JSON, never `500`; intentional per `server.py:578`).
  - JSON array `[]` and non-dict JSON scalars (`"hello"`, `42`, `null`, `true`) → HTTP `400` JSON (never `500`).
  - Unknown `GET /api/does-not-exist` and `POST /api/does-not-exist` → HTTP `404` JSON.
- **Concurrency (`test_loopcraft_server_concurrent_post_run`)**: 12 concurrent `POST /api/run` requests across all 3 scenarios against `ThreadingHTTPServer` → 12/12 returned HTTP `200` OK with matching `scenario_id` and `status == "ok"`.

---

## 3. Cross-Product Uniformity & Playwright UI Verification (`pilotpulse`, `edgeguard`, `loopcraft`)

Executed 9 parametrized cross-product pytest probes (**9/9 PASSED**, total adversarial pytest suite: **18 passed in 7.67s**) + headless Chromium Playwright checks via `/opt/pyenv/shims/python3`:

- **Top-level contract uniformity**: All 3 products export `WRAPPED_PACKAGES` (exact 5-tuples matching `PROJECT.md`), `ProductEngine`, `run_demo`, `run_benchmark`, `create_server`; `run_workflow()` returns uniform keys (`product`, `status`, `decision`, `wrapped_packages`, `stages`, `summary`); `run_benchmark()` returns uniform keys (`product`, `elapsed_ms`, `packages_benchmarked` == 5, `results` matching all 5 wrapped packages).
- **CLI uniformity**: All 3 CLIs advertise `--demo`, `--bench`, `--serve`, `--scenario`, `--export-report`; subprocess `--demo` and `--export-report` succeeded with exit code 0 and valid JSON for all 3 products.
- **Guardrails**: Zero external CDN `<link>`/`<script>`/`<img>` references, zero banned clichés (`revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`) in live `GET /` HTML and `README.md`, `dependencies = []` in `pyproject.toml`, and full light/dark CSS variable tokens (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`, `@media (prefers-color-scheme: dark)`, `[data-theme="dark"]`) across all 3 products.
- **Playwright UI Check (`1280×800` & `390×844` in `light` & `dark` themes)**:
  - `loopcraft`: 4/4 viewport/theme combinations had `scrollWidth == innerWidth` (zero horizontal overflow), 0 console errors, 0 page errors, 0 external network requests, and clicking `#run-btn` triggered `POST /api/run` (`200 OK`) populating 6 KPI cards, 5 stage cards, and valid JSON in `<pre id="raw-output">`.
  - `pilotpulse` & `edgeguard`: 4/4 viewport/theme combinations each had `scrollWidth == innerWidth` (zero horizontal overflow), 0 console errors, 0 page errors, 0 external network requests, and clicking Run triggered `POST /api/run` (`200 OK`) populating output panels.

---

## Verdict

**APPROVE**
