# Gatekeeper — CI/CD LLM Eval & Trace Diff Studio

Gatekeeper is a zero-dependency Python 3.10+ release-gating workbench that evaluates candidate LLM releases across five deterministic verification stages before deployment.

## Architecture

```text
  Release Candidate + Baseline + Overrides (CLI / HTTP API / Web UI)
                                │
                                ▼
                    GatekeeperEngine.run_workflow()
       ┌────────────┬────────────┬────────────┬────────────┐
       ▼            ▼            ▼            ▼            ▼
  1. eval-gate  2. llm-judge  3. trace-    4. drift-    5. redteam-
  Holdout SHA   -calib        replay-diff  sentinel     harness
  lock, Wilson  Cohen/QWK,    Tool-call    PSI/KL/JS,   Refusal &
  CIs, PR MD    verbosity     Levenshtein  KS/W1 dist   OWASP map
       └────────────┴────────────┴────────────┴────────────┘
                                │
                                ▼
            Unified Decision: PASS | WARN | BLOCK + Report
```

## Wrapped Packages

| Stage | Package Slug | Module | Real APIs Exercised |
|---|---|---|---|
| 1 | `eval-gate` | `eval_gate` | `HoldoutDataset`, `evaluate_release_gate`, `compute_slice_confidence_intervals`, `export_github_pr_summary` |
| 2 | `llm-judge-calib` | `llm_judge_calib` | `RubricJudgment`, `calibrate_judge`, `diagnose_verbosity_bias` |
| 3 | `trace-replay-diff` | `trace_replay_diff` | `ExecutionTrace`, `TraceStep`, `ToolCall`, `compare_trace_suites`, `align_tool_calls_levenshtein` |
| 4 | `drift-sentinel` | `drift_sentinel` | `DriftSentinel`, `compare_numeric`, `compute_distribution_distances` |
| 5 | `redteam-harness` | `redteam_harness` | `RedTeamHarness`, `PolicyRule`, `TestCase`, `EvaluationThresholds`, `OwaspMapper` |

## Sample Scenarios

Defined in `data/sample_scenarios.json` (deterministic, zero-PII):
- `release_pass` — Candidate `v2.4.1-rc1` vs `v2.4.0` (clean `pass`).
- `latency_drift_warn` — Candidate `v2.5.0-beta2` vs `v2.4.0` (latency increase, moderate drift, mild judge verbosity bias -> `warn`).
- `safety_regression_block` — Candidate `v2.6.0-exp` vs `v2.4.0` (holdout accuracy drop, trace tool error, critical drift, prompt-leak breach -> `block`).

## Quickstart Commands

Run from repository root (`/home/antigravity/mehtama1234/ai-engineering-portfolio`):

```bash
# Run default demo scenario (JSON stdout)
PYTHONPATH=products/gatekeeper/src python3 -m gatekeeper.cli --demo

# Run a specific scenario
PYTHONPATH=products/gatekeeper/src python3 -m gatekeeper.cli --demo --scenario safety_regression_block

# Run all 5 wrapped package benchmarks
PYTHONPATH=products/gatekeeper/src python3 -m gatekeeper.cli --bench

# Export a JSON release report
PYTHONPATH=products/gatekeeper/src python3 -m gatekeeper.cli --export-report /tmp/gatekeeper_report.json

# Start interactive HTTP server and light/dark UI
PYTHONPATH=products/gatekeeper/src python3 -m gatekeeper.cli --serve --host 127.0.0.1 --port 8080
```

## HTTP API Endpoints

- `GET /` — Interactive single-page light/dark studio UI (zero external CDN assets).
- `GET /api/health` — Health check and wrapped package inventory.
- `GET /api/scenarios` — List available sample scenarios.
- `POST /api/run` — Execute the 5-stage release gate with optional overrides.
- `GET /api/bench` — Execute all 5 wrapped package benchmarks.

### Sample `POST /api/run` Payload

```json
{
  "scenario_id": "release_pass",
  "candidate_accuracy_shift": -0.25,
  "latency_multiplier": 1.4,
  "judge_score_bias": 0,
  "drift_shift": 35.0,
  "redteam_force_breach": false
}
```

## Testing

```bash
PYTHONPATH=products/gatekeeper/src pytest -q products/gatekeeper/tests
pytest -q products/gatekeeper/tests
```
