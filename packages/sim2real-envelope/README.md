# sim2real-envelope

Zero-dependency operating-envelope comparator that measures sim-to-real transfer gaps across friction, mass, and latency shifts.

## Purpose

`sim2real-envelope` matches real-world evaluation points to their nearest simulated operating points in normalized `(friction, mass, latency_ms)` space, then computes:

- Simulated vs. real passing coverage and coverage shrinkage
- Normalized passing-envelope volume retention
- Safe transfer rate (fraction of sim-passing operating points that also pass on hardware)
- Per-axis ordinary least-squares sensitivity and Pearson correlation to identify the dominant failure axis
- Transfer-gate verdict (`PASS`, `DEGRADED`, or `FAIL`)

## Install

```bash
pip install -e packages/sim2real-envelope
```

## CLI Usage

Run on the built-in demonstration dataset:

```bash
sim2real-envelope --demo
```

Run on a custom JSON file containing `sim_points`, `real_points`, and optional `nominal` / `thresholds` blocks:

```bash
sim2real-envelope --input envelope.json --compact
```

## Example Output

```json
{
  "coverage_shrinkage": 0.375,
  "dominant_shift_axis": "latency_ms",
  "max_success_gap": 0.25,
  "mean_success_gap": 0.09375,
  "real_coverage": 0.625,
  "safe_transfer_rate": 0.625,
  "sim_coverage": 1.0,
  "verdict": "DEGRADED",
  "volume_retention_ratio": 0.08
}
```
