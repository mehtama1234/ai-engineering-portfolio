# triage-abstention-lab

Selective-prediction threshold optimizer that trades automated coverage against false-negative risk via a dual-threshold abstention zone.

Given scored triage cases (`score` in `[0, 1]`, binary `label`), a policy auto-clears cases below `low_threshold`, auto-escalates cases at or above `high_threshold`, and abstains on the ambiguous middle band for human review. The package provides:

- Exact `O(U^2)` dual-threshold optimization via prefix sums with one-sided Wilson upper bounds on missed-positive rates.
- Confidence-ranked risk-coverage curve generation (`generate_risk_coverage_curve`) with AURC, oracle optimal AURC, and excess AURC (E-AURC) in `O(N log N)` time.
- Temperature-scaling probability calibration (`fit_temperature_scaling`, `compute_ece`, `compute_brier_score`) minimizing binary cross-entropy via deterministic golden-section search.
- Cross-demographic subgroup fairness auditing (`check_subgroup_fairness`) measuring coverage, abstention, false-negative, false-positive, and demographic parity disparities.

## Installation

```bash
pip install -e packages/triage-abstention-lab
```

Requires Python 3.10+ with zero external runtime dependencies.

## CLI Usage

Run the deterministic synthetic demo:

```bash
triage-abstention-lab --demo --max-fn-rate 0.05 --objective max_coverage
```

Optimize thresholds on a JSON file of `{case_id, score, label}` records:

```bash
triage-abstention-lab --input cases.json --max-fn-rate 0.02 --objective min_cost --fn-cost 20 --abstention-cost 1
```

Evaluate a specific `(low_threshold, high_threshold)` pair:

```bash
triage-abstention-lab --demo --evaluate 0.30 0.70
```

Run the deterministic scale benchmark (risk-coverage curve, temperature scaling, threshold optimization, and subgroup fairness audit):

```bash
triage-abstention-lab --bench
```

## Example Output

```json
{
  "mode": "optimize",
  "result": {
    "aurc": 0.0892,
    "best_policy": {
      "abstained": 38,
      "abstention_rate": 0.2375,
      "coverage": 0.7625,
      "expected_cost": 0.571875,
      "fn": 1,
      "fp": 9,
      "high_threshold": 0.5621,
      "low_threshold": 0.3694,
      "missed_positive_rate": 0.025,
      "selective_accuracy": 0.918033
    },
    "feasible": true,
    "objective": "max_coverage"
  }
}
```
