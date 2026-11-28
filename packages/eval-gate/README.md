# eval-gate

Deterministic release-gate runner with locked holdouts, slice metrics, and severity-based deployment blocking.

## Purpose

`eval-gate` evaluates a candidate model run against a SHA-256 locked holdout dataset and an explicit policy of slice-level rules:

- Verifies holdout integrity before trusting any metric.
- Computes weighted overall and per-slice metrics (`exact_match_rate`, `mean_score`, `p50_latency_ms`, `p95_latency_ms`, `mean_cost_usd`, `safety_flag_rate`, `coverage_rate`).
- Computes Wilson 95% confidence intervals on slice pass rates (`wilson_score_interval`, `compute_slice_confidence_intervals`).
- Compares candidate metrics against static thresholds and one or more baseline runs (`diff_against_baselines`) to surface worst-case regressions across baselines.
- Exports deterministic JSON, JUnit XML (`export_junit_xml`), and GitHub PR Check-Summary Markdown (`export_github_pr_summary`) reports.
- Produces a deterministic decision (`pass`, `warn`, or `block`) based on rule severities (`info`, `warn`, `high`, `blocker`).

Zero external runtime dependencies (Python 3.10+ standard library only).

## Install

```bash
pip install -e packages/eval-gate
```

## CLI Usage

Run the built-in passing demo:

```bash
eval-gate --demo
```

Run the blocking or tampered-holdout demo scenarios (optionally returning exit code `2` on block):

```bash
eval-gate --demo --scenario block --fail-on-block
eval-gate --demo --scenario tampered
```

Export JUnit XML or GitHub PR Check-Summary Markdown directly from the CLI:

```bash
eval-gate --demo --scenario block --format junit
eval-gate --demo --scenario pass --format markdown
```

Run the deterministic scale/stress benchmark (prints JSON receipts):

```bash
eval-gate --bench
eval-gate --bench --bench-examples 500 --bench-baselines 3
```

Compute the canonical SHA-256 lock digest for a holdout JSON file:

```bash
eval-gate --lock-holdout path/to/holdout.json
```

Evaluate a custom JSON bundle (`holdout`, `candidate`, `policy`, optional `baseline`):

```bash
eval-gate --config path/to/bundle.json --fail-on-block
```

## Example Output

```json
{
  "dataset_id": "support-triage-holdout",
  "dataset_version": "2026.11",
  "decision": "pass",
  "deploy_allowed": true,
  "holdout_lock_verified": true,
  "model_version": "triage-v2.0-rc1",
  "policy_id": "prod-release-gate-v1",
  "summary": {
    "failed_by_severity": {
      "blocker": 0,
      "high": 0,
      "info": 0,
      "warn": 0
    },
    "failed_rules": 0,
    "passed_rules": 5,
    "slice_count": 6,
    "total_rules": 5
  }
}
```
