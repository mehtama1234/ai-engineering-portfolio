# PilotPulse — AI Workflow ROI & Canary Rollout Studio

PilotPulse is a zero-dependency Python 3.10+ product studio for evaluating whether an AI workflow pilot is economically sound, operationally sustainable under human-review rework, documented to launch-grade PRD standards, safe to promote through canary gates, and hosted on the right 36-month infrastructure tier.

## Architecture

PilotPulse executes a deterministic five-stage evaluation pipeline via `pilotpulse.engine.ProductEngine`, then aggregates stage outputs into a single `pass` / `warn` / `block` release decision:

```text
Scenario / JSON Payload
  ├── Stage 1: workflow-roi-calc    -> Unit economics, 24m NPV, payback, Monte Carlo sensitivity
  ├── Stage 2: adoption-rework-sim  -> Discrete-event rework queue, break-even error rate, M/M/c
  ├── Stage 3: ai-prd-scorer        -> 4-dimension PRD lint rubric & structured markdown extraction
  ├── Stage 4: rollout-gatekeeper   -> Wilson-bound stage gatekeeper & Bernoulli SPRT canary test
  └── Stage 5: tco-build-vs-buy     -> 12m & 36m hosted API vs. fine-tuned vs. self-hosted GPU TCO
        └── Aggregated Decision (pass | warn | block) + KPI Summary
```

## Wrapped Packages

| Package Slug | Python Module | Role in PilotPulse |
|---|---|---|
| `workflow-roi-calc` | `workflow_roi_calc` | Computes baseline vs. assisted unit economics, NPV, ROI, payback month, and Monte Carlo NPV quantiles. |
| `adoption-rework-sim` | `adoption_rework_sim` | Simulates FIFO human review/rework queues, calculates break-even AI error rates, and runs multi-stage M/M/c analysis. |
| `ai-prd-scorer` | `ai_prd_scorer` | Lints PRDs across named user, non-AI baseline, failure cost, and exit criteria; extracts hypotheses, budgets, and kill criteria. |
| `rollout-gatekeeper` | `rollout_gatekeeper` | Evaluates shadow/canary/phased telemetry windows using Wilson confidence bounds and sequential Bernoulli SPRT. |
| `tco-build-vs-buy` | `tco_build_vs_buy` | Compares 12-month and 36-month TCO (including staffing, labeling, eval maintenance, and GPU depreciation) across hosting tiers. |

## Quickstart

Run all commands from the monorepo root:

```bash
# 1. Run default demo scenario (JSON to stdout)
PYTHONPATH=products/pilotpulse/src python3 -m pilotpulse.cli --demo

# 2. Run a specific scenario
PYTHONPATH=products/pilotpulse/src python3 -m pilotpulse.cli --demo --scenario contract-review-block

# 3. Run all 5 wrapped package benchmarks
PYTHONPATH=products/pilotpulse/src python3 -m pilotpulse.cli --bench

# 4. Export a JSON evaluation report
PYTHONPATH=products/pilotpulse/src python3 -m pilotpulse.cli --export-report /tmp/pilotpulse_report.json

# 5. Start the interactive HTTP UI + JSON API server
PYTHONPATH=products/pilotpulse/src python3 -m pilotpulse.cli --serve --host 127.0.0.1 --port 8080
```

## HTTP API Endpoints

- `GET /` — Interactive single-page HTML UI with automatic light/dark theming and zero external CDN assets.
- `GET /api/health` — Service health and wrapped package inventory.
- `GET /api/scenarios` — Lists built-in deterministic sample scenarios from `data/sample_scenarios.json`.
- `POST /api/run` — Executes `ProductEngine.run_workflow(payload)` on a full or partial JSON override payload.
- `GET /api/bench` — Runs deterministic benchmarks across all 5 wrapped packages.

## Sample `POST /api/run` Payload

```json
{
  "scenario_id": "claims-triage-ready",
  "adoption_rework": {
    "ai_error_rate": 0.12
  },
  "rollout": {
    "stage": "canary",
    "sample_count": 600,
    "quality_passes": 578,
    "override_count": 18,
    "critical_error_count": 0,
    "latency_p95_ms": 410.0,
    "baseline_quality": 0.94
  }
}
```
