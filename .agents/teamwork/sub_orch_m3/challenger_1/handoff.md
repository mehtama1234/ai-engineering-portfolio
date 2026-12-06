# Challenger 1 (`challenger_1`) Adversarial Report — `products/pilotpulse` & `products/edgeguard`

- **Scope**: `products/pilotpulse` (5 wrapped packages) & `products/edgeguard` (5 wrapped packages)
- **Isolated Probe Execution**: Executed in `mktemp -d` (`/tmp/tmp.fCHrkMgKP7`), then removed and verified absent (`TMPDIR_REMOVED=OK`). Zero repository working-tree files were modified.

---

## Blocking Issues Found (Evidence)

### 1. `products/pilotpulse`: Dead-code SPRT block condition (`engine.py:391`) silently passes failing canaries
- **Location**: `products/pilotpulse/src/pilotpulse/engine.py`, line 391:
  ```python
  if (
      rollout_action in ("rollback", "freeze")
      or sprt_verdict == "fail"
      or prd_score < 55.0
      or (npv_usd < 0.0 and creates_extra_work)
  ):
      decision = "block"
  ```
- **Root Cause**: `rollout_gatekeeper.BernoulliSPRT` (`SPRTVerdict`) emits `"accept_h1"` when the failure boundary is crossed (alongside `"accept_h0"`, `"continue"`, `"inconclusive_max_samples"`). It **never** emits `"fail"`.
- **Repro Payload**:
  ```json
  {
    "scenario_id": "claims-triage-ready",
    "rollout": { "sprt": { "trials": 600, "events": 45 } }
  }
  ```
- **Observed Output**:
  ```json
  {"decision": "pass", "rollout_action": "promote", "sprt_verdict": "accept_h1", "prd_status": "pass", "npv_usd": 5248270.6}
  ```
- **Expected**: `"decision": "block"` whenever `sprt_verdict == "accept_h1"`.
- **Fix**: Change `or sprt_verdict == "fail"` to `or sprt_verdict == "accept_h1"` (and add a regression test for SPRT-only failure).

### 2. `products/edgeguard`: `POST /api/run` accepts JSON `null` with HTTP `200` instead of `400`
- **Location**: `products/edgeguard/src/edgeguard/server.py`, lines 606–615:
  ```python
  payload = json.loads(body.decode("utf-8"))
  ...
  result = engine.run_workflow(payload)
  ```
- **Root Cause**: `json.loads("null")` returns Python `None`. Because `EdgeGuardHandler.do_POST` does not check `isinstance(payload, dict)` before calling `engine.run_workflow(payload)`, `engine.run_workflow(None)` treats it as a default-scenario run and returns `HTTP 200 OK` (whereas `[]` and `"bad"` return `400`, and `pilotpulse/server.py:680` properly rejects `null` with `400`).
- **Observed HTTP Codes (`POST /api/run`)**:
  - `pilotpulse`: `{"empty": 200, "whitespace": 200, "null": 400, "array": 400, "string": 400}`
  - `edgeguard`: `{"empty": 200, "whitespace": 400, "null": 200, "array": 400, "string": 400}`
- **Fix**: In `edgeguard/server.py`, validate `if not isinstance(payload, dict):` after `json.loads(...)` and return `HTTP 400` JSON `{"status": "error", "error": "Request body must be a JSON object"}`.
- **Note on empty/whitespace bodies**: Both servers currently treat an empty body (`Content-Length: 0`) as default-scenario execution (`HTTP 200`), and `pilotpulse` also returns `200` on whitespace-only `b"   "`. If strict `400` on empty/whitespace POST bodies is desired, both handlers should reject empty/whitespace bodies with `400` as well; otherwise, at minimum `edgeguard` must reject `null` with `400`.

---

## Passing Adversarial Probe Results

### 1. Real Package Delegation & Determinism (10 / 10 Wrapped Packages)
Every wrapped package was perturbed independently via `run_workflow(payload)` and re-executed twice to confirm determinism:
- **`products/pilotpulse` (5/5)**:
  1. `workflow-roi-calc`: Perturbing `monthly_volume` & `upfront_implementation_cost` changed `report.net_present_value` and `monte_carlo` deterministically.
  2. `adoption-rework-sim`: Perturbing `ai_error_rate` (0.08 → 0.45) & `ai_rework_minutes` lowered `comparison.net_human_hours_saved` and changed `multistage_mmc` deterministically.
  3. `ai-prd-scorer`: Perturbing PRD text to vague strings lowered `lint_report.overall_score` and changed `structured_analysis` deterministically.
  4. `rollout-gatekeeper`: Perturbing `critical_error_count` & `sprt.events` changed `gatekeeper_decision.action` and `sprt.verdict` (`accept_h1`) deterministically *(note: aggregation bug #1 above affects `decision` when only SPRT fails)*.
  5. `tco-build-vs-buy`: Perturbing `monthly_requests` & `hosted_api` pricing changed `tco_12m` and `tco_36m` deterministically.
- **`products/edgeguard` (5/5)**:
  6. `sim2real-envelope`: Degrading `real_points` lowered `safe_transfer_rate`, changed `verdict`, and increased `mahalanobis_max_distance` deterministically.
  7. `sensor-fault-abort`: Injecting stale/drifting readings & divergent redundant votes increased `total_faults` and changed `final_state` & `supervisor_mode` deterministically.
  8. `accel-roofline-calc`: Switching `hardware_preset` (`l4_fp16` → `h100_sxm_bf16`) & GEMM `m` changed `ridge_point_flops_per_byte`, `aggregate_arithmetic_intensity`, and `total_ideal_time_ms` deterministically.
  9. `edge-thermal-budget`: Raising `ambient_c` (25°C → 58°C / 75°C) & `ambient_spike_delta_c` raised `peak_temp_c` (34.809°C → 84.608°C) and `rc_peak_junction_c`, and transitioned `decision` from `pass` to `warn` deterministically.
  10. `fleet-telemetry-pack`: Injecting 2 critical disengagement incidents changed `content_sha256`, `critical_incidents` (0 → 2), and flipped `decision` to `block` deterministically.

### 2. Edge Cases, Error Handling & Concurrency
- **Unknown `scenario_id`**: Raises `ValueError` in both engines; returns `HTTP 400` JSON on `POST /api/run` for both servers.
- **Malformed/Invalid Bodies**: Malformed JSON (`{not valid json`), invalid UTF-8 (`\xff\xfe\xfd`), JSON array (`[]`), JSON string (`"bad"`), and JSON number (`42`) all return `HTTP 400` JSON (never `500`) on both servers. *(Exception: JSON `null` on `edgeguard` returned `200` — Issue #2 above.)*
- **Invalid Nested Fields (25/25 cases)**: 13 invalid nested-field payloads on `pilotpulse` and 12 on `edgeguard` all returned `HTTP 400` JSON with zero `500`s or crashes.
- **Unknown Routes**: `GET /api/nope`, `GET /unknown`, `POST /api/nope`, `POST /` all return `HTTP 404` JSON on both servers.
- **Tampered Telemetry Bundle (`edgeguard`)**: `{"scenario_id": "warehouse_amr_nominal", "fleet_telemetry": {"tamper_bundle": true}}` caught `BundleIntegrityError` gracefully and returned `HTTP 200`, `"status": "ok"`, `"decision": "block"`, `stages["fleet-telemetry-pack"]["integrity_verified"] == False`, `summary["fleet_integrity_verified"] == False`.
- **Concurrency (`ThreadingHTTPServer`)**: 6 parallel threads calling `POST /api/run` returned `6/6` `HTTP 200` with identical deterministic JSON payloads on both products.

### 3. UI, Guardrails & Live Playwright Matrix (8 / 8)
- **Zero CDN / Zero External Requests**: Verified in raw `GET /` HTML and live Playwright network listener (`external_requests: []`).
- **Light/Dark Tokens**: All 11 `site/kit/tokens.css` variables (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`), `@media (prefers-color-scheme: dark)`, and `[data-theme="dark"]` present in both products.
- **Zero Banned Clichés**: Confirmed clean across live `GET /` HTML and `README.md` for both products.
- **Zero External Runtime Dependencies**: `dependencies = []` confirmed in both `pyproject.toml` files.
- **Playwright Live Render (`1280×800` & `390×844` × `light` & `dark` × 2 products = 8 runs)**:
  - `scrollWidth == innerWidth` (0px horizontal overflow) on all 8/8 runs.
  - `console_errors: []`, `page_errors: []`, `external_requests: []` on all 8/8 runs.
  - Auto-run rendered KPIs cleanly (`6` KPIs on `pilotpulse`, `5` KPIs on `edgeguard`, `errorVisible: false`) with verified light/dark computed `body` colors.

---

## Verdict

**REJECT**

Two concrete defects require fixes before approval:
1. `products/pilotpulse/src/pilotpulse/engine.py:391`: Fix dead-code `sprt_verdict == "fail"` → `sprt_verdict == "accept_h1"` so SPRT canary rejections actually block promotion.
2. `products/edgeguard/src/edgeguard/server.py:606-615`: Reject non-object JSON payloads (specifically JSON `null`) with `HTTP 400` instead of `200`.
