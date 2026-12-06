# Forensic Audit Report — Milestone M3 Iteration 2 (`auditor_m3_v2`)

**Scope**: `products/pilotpulse`, `products/edgeguard`, `products/loopcraft`  
**Audit Date**: 2026-12-05

---

## 1. Real Package Provenance & Execution Verification (15/15 Packages)

Verified via runtime execution (`run_demo()` and `run_benchmark()`) and `sys.modules[pkg].__file__` inspection that all 15 wrapped packages resolve directly to `packages/<slug>/src/<module>/__init__.py` with zero mocks, stubs, facades, monkeypatching, or hardcoded outputs:

- **`products/pilotpulse`** (`decision=pass`, `bench=827.77 ms`, `packages_benchmarked=5`):
  - `workflow-roi-calc` → `packages/workflow-roi-calc/src/workflow_roi_calc/__init__.py`
  - `adoption-rework-sim` → `packages/adoption-rework-sim/src/adoption_rework_sim/__init__.py`
  - `ai-prd-scorer` → `packages/ai-prd-scorer/src/ai_prd_scorer/__init__.py`
  - `rollout-gatekeeper` → `packages/rollout-gatekeeper/src/rollout_gatekeeper/__init__.py`
  - `tco-build-vs-buy` → `packages/tco-build-vs-buy/src/tco_build_vs_buy/__init__.py`
- **`products/edgeguard`** (`decision=pass`, `bench=308.681 ms`, `packages_benchmarked=5`):
  - `sim2real-envelope` → `packages/sim2real-envelope/src/sim2real_envelope/__init__.py`
  - `sensor-fault-abort` → `packages/sensor-fault-abort/src/sensor_fault_abort/__init__.py`
  - `accel-roofline-calc` → `packages/accel-roofline-calc/src/accel_roofline_calc/__init__.py`
  - `edge-thermal-budget` → `packages/edge-thermal-budget/src/edge_thermal_budget/__init__.py`
  - `fleet-telemetry-pack` → `packages/fleet-telemetry-pack/src/fleet_telemetry_pack/__init__.py`
- **`products/loopcraft`** (`decision=pass`, `bench=553.02 ms`, `packages_benchmarked=5`):
  - `voice-turn-latency` → `packages/voice-turn-latency/src/voice_turn_latency/__init__.py`
  - `bio-assay-loop` → `packages/bio-assay-loop/src/bio_assay_loop/__init__.py`
  - `grid-forecast-dispatch` → `packages/grid-forecast-dispatch/src/grid_forecast_dispatch/__init__.py`
  - `ats-skill-mapper` → `packages/ats-skill-mapper/src/ats_skill_mapper/__init__.py`
  - `portfolio-proof-cli` → `packages/portfolio-proof-cli/src/portfolio_proof_cli/__init__.py`

---

## 2. AST Import Scan & Zero External Dependencies

Scanned all 15 source files across `products/{pilotpulse,edgeguard,loopcraft}/src/` using `ast.parse`:
- **External runtime imports**: `0` across all 15 `.py` files (strictly Python stdlib + local product modules + the 5 wrapped packages per product).
- **`pyproject.toml` validation**:
  - `products/pilotpulse/pyproject.toml`: `dependencies = []`, `requires-python = ">=3.10"`, script `pilotpulse = "pilotpulse.cli:main"`
  - `products/edgeguard/pyproject.toml`: `dependencies = []`, `requires-python = ">=3.10"`, script `edgeguard = "edgeguard.cli:main"`
  - `products/loopcraft/pyproject.toml`: `dependencies = []`, `requires-python = ">=3.10"`, script `loopcraft = "loopcraft.cli:main"`

---

## 3. Iteration 2 Fixes & Test Suite Verification

Inspected Iteration 2 changes and regression tests in `pilotpulse` and `edgeguard`:
- `products/pilotpulse/src/pilotpulse/engine.py:389-395`: `sprt_verdict == "accept_h1"` properly escalates decision to `"block"`, verified by `test_sprt_only_accept_h1_blocks_decision` (`test_pilotpulse.py:287-298`).
- `products/pilotpulse/src/pilotpulse/server.py:669-686`: zero-length body runs default scenario (`200`), while whitespace-only (`b"   "`) and JSON `null` (`b"null"`) return `400` JSON errors, verified by `test_http_post_run_rejects_whitespace_and_null_bodies` (`test_pilotpulse.py:301-337`).
- `products/edgeguard/src/edgeguard/server.py:605-619`: non-object JSON (`b"null"`, `b"[]"`) and whitespace-only (`b"   "`) bodies return `400` JSON errors, verified by `test_http_post_run_rejects_non_object_and_whitespace_bodies` (`test_edgeguard.py:284-307`).
- Zero mock/stub/monkeypatch/skip/xfail patterns detected in any product source or test file.
- **Pytest run**: `pytest -v products/pilotpulse/tests products/edgeguard/tests products/loopcraft/tests` → **27 passed in 8.49s** (0 failed, 0 skipped).

---

## 4. Guardrails & Canonical Layout Check

- **External CDN URLs**: `0` found in any HTML, CSS, JS, or `server.py`.
- **Banned clichés** (`revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`): `0` found in any source, HTML, dataset, or `README.md`.
- **Canonical layout**: All 3 products match the exact `PROJECT.md` layout (`README.md`, `pyproject.toml`, `data/sample_scenarios.json`, `src/<name>/{__init__,_bootstrap,engine,server,cli}.py`, `tests/test_<name>.py`).

---

## Binary Verdict

**CLEAN**
