# EdgeGuard — Sim-to-Real, Roofline & Thermal Safety Suite

EdgeGuard is a zero-dependency Python 3.10+ deployment gate for autonomous robotics and edge AI workloads. It composes five standalone verification packages into a single deterministic evaluation pipeline, CLI, JSON HTTP API, and interactive browser console.

## Architecture

```text
Scenario / Override Payload (JSON)
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    EdgeGuardEngine (ProductEngine)                      │
├─────────────────────┬─────────────────────┬─────────────────────────────┤
│ 1. sim2real-envelope│ 2. sensor-fault-    │ 3. accel-roofline-calc      │
│ Envelope gap,       │    abort            │ GEMM + Attention roofline,  │
│ Mahalanobis OOD,    │ Watchdog state,     │ HBM/L2/SRAM hierarchy       │
│ failure grid        │ redundant voter     │ bottleneck analysis         │
├─────────────────────┴─────────────────────┼─────────────────────────────┤
│ 4. edge-thermal-budget                    │ 5. fleet-telemetry-pack     │
│ Steady-state + 2-node RC thermal model,   │ SHA-256 compressed bundle,  │
│ DVFS throttling & max Hz recommendation   │ Wilson bounds & FW Pareto   │
└───────────────────────────────────────────┴─────────────────────────────┘
        │
        ▼
Unified Decision (`pass` | `warn` | `block`) + Stage KPIs + Reasons
```

## Wrapped Packages

| Package Slug | Python Module | Role in EdgeGuard |
|---|---|---|
| `sim2real-envelope` | `sim2real_envelope` | Compares simulation vs. real operating envelopes, Mahalanobis out-of-envelope detection, and failure-boundary gridding. |
| `sensor-fault-abort` | `sensor_fault_abort` | Runs deterministic sensor watchdog simulation and redundant multi-channel voting with black-box ring buffer freeze. |
| `accel-roofline-calc` | `accel_roofline_calc` | Computes GEMM and attention arithmetic intensity, roofline utilization, and HBM/L2/SRAM memory hierarchy bottlenecks. |
| `edge-thermal-budget` | `edge_thermal_budget` | Simulates thermal budgets, clock throttling, sustainable Hz scaling, and 2-node RC transient heat spikes. |
| `fleet-telemetry-pack` | `fleet_telemetry_pack` | Packs, compresses, and SHA-256 verifies fleet incident bundles with Wilson intervention bounds and firmware Pareto attribution. |

## Quickstart

Run from the repository root with Python 3.10+ (stdlib only):

```bash
# Run default nominal warehouse AMR scenario
PYTHONPATH=products/edgeguard/src python3 -m edgeguard.cli --demo

# Run a specific scenario (warehouse_amr_nominal | dockyard_thermal_warn | foundry_fault_block)
PYTHONPATH=products/edgeguard/src python3 -m edgeguard.cli --demo --scenario foundry_fault_block

# Run deterministic benchmarks across all 5 wrapped packages
PYTHONPATH=products/edgeguard/src python3 -m edgeguard.cli --bench

# Export a full JSON safety report to disk
PYTHONPATH=products/edgeguard/src python3 -m edgeguard.cli --export-report /tmp/edgeguard_report.json

# Launch the local HTTP API and interactive light/dark UI
PYTHONPATH=products/edgeguard/src python3 -m edgeguard.cli --serve --host 127.0.0.1 --port 8080
```

## HTTP API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Interactive single-page UI with automatic light/dark theming and zero external CDN assets. |
| `GET` | `/api/health` | Service health and list of all 5 wrapped packages. |
| `GET` | `/api/scenarios` | Lists deterministic robotics/edge scenarios from `data/sample_scenarios.json`. |
| `POST` | `/api/run` | Executes the 5-stage safety pipeline on a scenario or partial JSON override. |
| `GET` | `/api/bench` | Runs benchmarks across all 5 wrapped packages and returns timing metrics. |

## Sample Request Payload (`POST /api/run`)

```json
{
  "scenario_id": "warehouse_amr_nominal",
  "roofline": {
    "hardware_preset": "l4_fp16"
  },
  "thermal": {
    "profile": {
      "ambient_c": 48.0
    }
  },
  "fleet_telemetry": {
    "tamper_bundle": false
  }
}
```

## Running Tests

```bash
PYTHONPATH=products/edgeguard/src pytest -q products/edgeguard/tests
```
