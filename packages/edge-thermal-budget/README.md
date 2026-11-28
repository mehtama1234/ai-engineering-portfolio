# edge-thermal-budget

Zero-dependency Python planner for edge-AI power, transient thermal throttling, and latency budgets on robotics and embedded accelerators.

## What It Models

- **Roofline stage latency**: Computes per-stage compute and memory latencies from accelerator peak TOPS, memory bandwidth, workload GOPS, memory footprint, and achieved efficiency.
- **First-order RC thermal transient**: Integrates junction temperature over time using thermal resistance (`R_th`, °C/W) and thermal capacitance (`C_th`, J/°C).
- **DVFS throttling feedback**: Scales clock frequency and dynamic power (`P_dyn ~ scale^alpha`) linearly once junction temperature crosses `throttle_start_c`, and checks whether per-stage latency deadlines still hold under throttled clocks.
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
