# trace-replay-diff

Compare execution traces between two model versions to isolate regressions in tool calls, latency, and final output. Uses only the Python 3.10+ standard library.

## Install

```bash
pip install -e packages/trace-replay-diff
```

## CLI Usage

Run the built-in two-task demo:

```bash
trace-replay-diff --demo
```

Compare two trace or trace-suite JSON files:

```bash
trace-replay-diff \
  --baseline baseline_traces.json \
  --candidate candidate_traces.json \
  --latency-ratio 1.25 \
  --similarity-floor 0.85
```

## Example Output

```json
{
  "baseline_model": "model-v1.4",
  "candidate_model": "model-v1.5-rc1",
  "matched_tasks": 2,
  "mean_output_similarity": 0.7279,
  "p50_latency_delta_ms": 180.5,
  "p95_latency_delta_ms": 351.05,
  "verdict_counts": {
    "fail": 1,
    "pass": 1,
    "warn": 0
  },
  "worst_tasks": [
    {
      "finding_count": 4,
      "latency_delta_ms": 370.0,
      "output_similarity": 0.4557,
      "regression_score": 87.0,
      "task_id": "refund-eligibility",
      "verdict": "fail"
    }
  ]
}
```
