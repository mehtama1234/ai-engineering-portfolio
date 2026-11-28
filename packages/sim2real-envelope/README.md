# sim2real-envelope

Zero-dependency operating-envelope comparator and diagnostic suite for sim-to-real transfer across friction, mass, and latency shifts.

## Purpose

`sim2real-envelope` matches real-world evaluation points to their nearest simulated operating points in normalized `(friction, mass, latency_ms)` space, then computes:

- Simulated vs. real passing coverage and coverage shrinkage
- Normalized passing-envelope volume retention
- Safe transfer rate (fraction of sim-passing operating points that also pass on hardware)
- Per-axis ordinary least-squares sensitivity and Pearson correlation to identify the dominant failure axis
- Transfer-gate verdict (`PASS`, `DEGRADED`, or `FAIL`)
- Grid and quasi-random (Halton) domain-randomization spatial coverage and fill-distance uniformity (`analyze_dr_coverage`)
- Regularized 3D Mahalanobis out-of-envelope detector with closed-form chi-square (`df=3`) tail probabilities (`fit_mahalanobis_detector`)
- 3D failure-boundary grid report classifying `PASS`, `FAIL`, `BOUNDARY`, and `UNEXPLORED` cells plus per-axis pass-to-fail transition counts (`build_failure_boundary_grid`)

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

Run the deterministic scale/stress benchmark (prints JSON receipts):

```bash
sim2real-envelope --bench --compact
```

## Example Output (`--demo`)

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
