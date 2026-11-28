# trajectory-scorer

Zero-dependency Python package for evaluating multi-step agent trajectories across three dimensions:

1. **End-state correctness**: Verifies expected state assertions, required keys, and forbidden state violations (with optional per-key weights and partial or strict grading).
2. **Wasted steps**: Detects `noop` actions, redundant calls with unchanged state, reverted edits, adjacent repeating action-target loops, and step overhead relative to an optimal budget.
3. **Recovery behavior**: Measures post-failure recovery rate, recovery horizon speed, strategy changes, cascading failures, and blind retries.

## Install

```bash
pip install -e packages/trajectory-scorer
```

## CLI Usage

Run the built-in demo scenarios:

```bash
trajectory-scorer --demo
```

Score a trajectory JSON file (`{"trajectory": ..., "spec": ...}` or a list of them):

```bash
trajectory-scorer --input run.json --end-state-weight 0.6 --efficiency-weight 0.2 --recovery-weight 0.2
```

## Example Output

```json
{
  "count": 3,
  "grade_distribution": {
    "A": 2,
    "B": 0,
    "C": 0,
    "D": 0,
    "F": 1
  },
  "mean_efficiency_score": 0.8267,
  "mean_end_state_score": 0.6667,
  "mean_overall_score": 0.7261,
  "mean_recovery_score": 0.7444,
  "mean_waste_ratio": 0.2,
  "pass_rate": 0.6667
}
```
