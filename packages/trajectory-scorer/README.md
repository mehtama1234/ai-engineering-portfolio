# trajectory-scorer

Zero-dependency Python package (Python 3.10+ stdlib only) for evaluating multi-step agent trajectories across core grading and scale diagnostics:

1. **End-state correctness**: Verifies expected state assertions, required keys, and forbidden state violations (with optional per-key weights and partial or strict grading).
2. **Wasted steps**: Detects `noop` actions, redundant calls with unchanged state, reverted edits, adjacent repeating action-target loops, and step overhead relative to an optimal budget.
3. **Recovery behavior**: Measures post-failure recovery rate, recovery horizon speed, strategy changes, cascading failures, and blind retries.
4. **Tool-arg hash oscillation detection** (`detect_oscillations`, `hash_tool_call`): Canonicalizes structured tool arguments into deterministic SHA-256 digests to catch period-1 stutters, periodic multi-step oscillations (`A-B-A-B`, `A-B-C-A-B-C`), and non-adjacent revisits.
5. **Cost-weighted efficiency** (`score_cost_weighted_efficiency`, `CostModel`): Weights token spend, wall-clock latency, and optional dollar budget overruns against wasted step spend.
6. **Failure-mode clustering** (`cluster_failure_modes`): Groups failing runs across 1,000+ trajectories in O(N) time into deterministic root-cause clusters (`forbidden_violation`, `cascading_error`, `oscillation_loop`, `timeout_stall`, `blocked_permission`, `unrecovered_error`, `incomplete_end_state`, `waste_overrun`).

## Install

```bash
pip install -e packages/trajectory-scorer
```

## CLI Usage

Run the built-in demo scenarios:

```bash
trajectory-scorer --demo
```

Run the deterministic scale benchmark across 1,050 synthetic trajectories and print JSON receipts:

```bash
trajectory-scorer --bench
```

Score a trajectory JSON file (`{"trajectory": ..., "spec": ...}` or a list of them):

```bash
trajectory-scorer --input run.json --end-state-weight 0.6 --efficiency-weight 0.2 --recovery-weight 0.2
```

## Example Output (`--demo`)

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
