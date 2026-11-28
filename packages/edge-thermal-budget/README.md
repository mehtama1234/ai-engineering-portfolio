# edge-thermal-budget

Zero-dependency Python planner for edge-AI power, transient thermal throttling, and latency budgets on robotics and embedded accelerators.

## What It Models

- **Roofline stage latency**: Computes per-stage compute and memory latencies from accelerator peak TOPS, memory bandwidth, workload GOPS, memory footprint, and achieved efficiency.
- **First-order RC thermal transient**: Integrates junction temperature over time using thermal resistance (`R_th`, °C/W) and thermal capacitance (`C_th`, J/°C).
- **Two-node Cauer RC thermal network (`RCThermalNetwork`)**: Solves coupled Junction -> Case/Heatsink -> Ambient dynamics using unconditionally stable closed-form backward Euler integration, handling stiff die vs heatsink time constants without oscillation.
- **Ambient temperature spikes (`AmbientSpike`)**: Models time-bounded thermal disturbances (`step`, `trapezoid`, `half_sine`) such as enclosure heat soak or direct solar load.
- **Discrete DVFS throttling with hysteresis (`DVFSStep`)**: Steps across ordered Operating Performance Points (OPPs) based on junction and optional case temperature limits while preventing frequency chatter during recovery.
- **Sustained vs burst FPS envelopes (`compute_fps_envelope`)**: Uses binary search over transient RC simulations to quantify steady-state sustained FPS alongside short-horizon burst FPS envelopes (e.g., 5s, 15s, 30s, 60s).
- **Frequency headroom search**: Uses binary search to find the highest uniform workload frequency scale that keeps the pipeline within thermal and latency budgets.

## Installation

```bash
pip install -e packages/edge-thermal-budget
```

## CLI Usage

Run the built-in autonomous mobile robot scenario with frequency recommendation:

```bash
edge-thermal-budget --demo --duration-s 300 --sample-every 60 --recommend
```

Override ambient temperature to test hot-enclosure operation:

```bash
edge-thermal-budget --demo --ambient-c 45 --recommend
```

Load a custom JSON scenario:

```bash
edge-thermal-budget --scenario path/to/scenario.json --duration-s 180
```

Run the deterministic RC thermal-network and FPS-envelope benchmark (emits JSON receipts):

```bash
edge-thermal-budget --bench
```

## Example Output

```json
{
  "accelerator": "Orin-Class-15W-Edge",
  "duration_s": 300.0,
  "dt_s": 1.0,
  "steady_state_temp_c": 61.069,
  "peak_temp_c": 61.069,
  "time_to_throttle_s": null,
  "throttled_fraction": 0.0,
  "deadline_miss_fraction": 0.0,
  "min_clock_scale": 1.0,
  "average_power_w": 9.479,
  "peak_power_w": 9.479,
  "sustained_power_ceiling_w": 13.529,
  "feasible": true,
  "warnings": []
}
```
