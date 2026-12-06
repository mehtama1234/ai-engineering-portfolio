# Challenger 1 (`challenger_1_v2`) Iteration 2 Adversarial Report — `products/pilotpulse` & `products/edgeguard`

- **Scope**: Re-verification of Iteration 1 defects + adversarial regression, HTTP edge-case matrix, real delegation, concurrency, and guardrail spot-checks on `products/pilotpulse` and `products/edgeguard`.
- **Isolated Probe Execution**: Executed in isolated `mktemp -d` directories (`/tmp/tmp.YqOJ1aMZH7`, `/tmp/tmp.meKwj5JMrc`), then removed and verified absent (`TMPDIR_REMOVED=OK`). Zero repository working-tree files were modified.

---

## Verification Results

### 1. PilotPulse SPRT Regression — PASS
- **Payload**: `{"scenario_id": "claims-triage-ready", "rollout": {"sprt": {"trials": 600, "events": 45}}}`
- **`engine.run_workflow`**: Returned `sprt_verdict == "accept_h1"` and `decision == "block"` (top-level and `summary.decision`), identical across repeated runs.
- **Nominal Baseline Check**: `{"scenario_id": "claims-triage-ready"}` still yields `sprt_verdict == "accept_h0"` and `decision == "pass"` (confirming no hardcoded block).
- **`POST /api/run`**: Returned `HTTP 200` with `sprt_verdict == "accept_h1"` and `decision == "block"`.

### 2. HTTP Body Edge-Case Matrix (`POST /api/run`) — PASS (16 / 16)

| Body Payload | Expected | `pilotpulse` | `edgeguard` |
|---|---|---|---|
| `b""` (empty) | `200` (default scenario) | `200` | `200` |
| `b"   "` (whitespace) | `400` JSON error | `400` | `400` |
| `b"null"` | `400` JSON error | `400` | `400` |
| `b"[]"` | `400` JSON error | `400` | `400` |
| `b'"bad"'` | `400` JSON error | `400` | `400` |
| `b"42"` | `400` JSON error | `400` | `400` |
| `b"{invalid"` | `400` JSON error | `400` | `400` |
| `b"\xff\xfe"` (invalid UTF-8) | `400` JSON error | `400` | `400` |

Every `400` response returned well-formed JSON (`{"status": "error", "error": ...}`) with zero server crashes or `500`s.

### 3. Real Delegation, Determinism, Tampered Bundle & Concurrency — PASS
- **`pilotpulse` perturbation**: Perturbing `workflow_roi`, `adoption_rework`, and `tco` shifted `npv_usd` (`5248270.6 → 29502.47`), `net_human_hours_saved` (`101.32 → -71.01`), and `tco-build-vs-buy` outputs deterministically across repeated runs.
- **`edgeguard` perturbation**: Perturbing `thermal.profile.ambient_c` (`25.0 → 72.0`), `ambient_spike_delta_c` (`2.0 → 8.0`), and `roofline.hardware_preset` (`l4_fp16 → h100_sxm_bf16`) shifted `thermal_peak_temp_c` (`34.809 → 81.771`), `decision` (`pass → warn`), and `accel-roofline-calc` outputs deterministically.
- **`edgeguard` tampered bundle (`BundleIntegrityError`)**: `{"scenario_id": "warehouse_amr_nominal", "fleet_telemetry": {"tamper_bundle": true}}` returned `HTTP 200`, `status == "ok"`, `decision == "block"`, `stages["fleet-telemetry-pack"]["integrity_verified"] == False`, and `summary["fleet_integrity_verified"] == False` identically via engine and HTTP API.
- **Concurrency (`ThreadingHTTPServer`)**: 8 parallel `POST /api/run` threads on both `pilotpulse` and `edgeguard` returned `8/8` `HTTP 200` with 1 unique deterministic JSON response body each.

### 4. Guardrails & Product Unit/Integration Tests — PASS
- **UI Guardrails (`GET /`)**: Both `pilotpulse` and `edgeguard` include all 11 `site/kit/tokens.css` variables, `@media (prefers-color-scheme: dark)`, `data-theme="dark"`, zero external CDN assets, and zero banned clichés.
- **Product Test Suites**: `pytest -q products/pilotpulse/tests/ products/edgeguard/tests/` passed (`19 passed in 5.31s`).

---

## Verdict

**APPROVE**
