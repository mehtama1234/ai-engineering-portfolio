# LoopCraft — Real-Time Voice, Science, Energy & Career Proof Suite

LoopCraft is a zero-dependency Python 3.10+ closed-loop decision suite that composes five verified domain packages into a single deterministic workflow, HTTP API, CLI, and interactive light/dark web UI.

## Architecture

```text
Scenario / JSON Payload
  ├── Stage 1: voice-turn-latency      -> Monte Carlo turn latency, barge-in cutoff, & burst jitter SLOs
  ├── Stage 2: bio-assay-loop          -> Provenance-weighted Bayesian ranking & diverse batch acquisition
  ├── Stage 3: grid-forecast-dispatch  -> Probabilistic load forecasting, DP dispatch, & receding-horizon control
  ├── Stage 4: ats-skill-mapper        -> Job-posting capability diff & 4-week study plan projection
  └── Stage 5: portfolio-proof-cli     -> Merkle-rooted portfolio packet & HMAC-signed proof bundle manifest
            │
            ▼
  Unified Gate Decision (pass | warn | block) + Quantitative KPI Summary
```

## Wrapped Packages

| Stage | Package Slug | Python Module | Real Operations Invoked |
|---|---|---|---|
| 1 | `voice-turn-latency` | `voice_turn_latency` | `get_preset`, `analyze_pipeline`, `analyze_barge_in`, `analyze_turn_and_barge_in_jitter`, `extensions.run_benchmark` |
| 2 | `bio-assay-loop` | `bio_assay_loop` | `AssayLoopRanker`, `CandidatePrior`, `AssayMeasurement`, `AssayProvenance`, `BatchAcquisitionSelector`, `extensions.run_benchmark` |
| 3 | `grid-forecast-dispatch` | `grid_forecast_dispatch` | `build_synthetic_history`, `ProbabilisticLoadForecaster`, `BatterySpec`, `GridConstraints`, `optimize_dispatch`, `schedule_receding_horizon`, `extensions.run_benchmark` |
| 4 | `ats-skill-mapper` | `ats_skill_mapper` | `SkillMapper`, `OwnedPackage`, `diff_owned_packages_against_posting`, `generate_four_week_plan`, `extensions.run_benchmark` |
| 5 | `portfolio-proof-cli` | `portfolio_proof_cli` | `build_portfolio_packet`, `verify_portfolio_packet`, `generate_proof_bundle_manifest`, `verify_proof_bundle_manifest`, `extensions.run_proof_benchmark` |

## Quickstart

Run from the repository root (`/home/antigravity/mehtama1234/ai-engineering-portfolio`):

```bash
# Run default production-pass scenario
PYTHONPATH=products/loopcraft/src python3 -m loopcraft.cli --demo

# Run a specific scenario (production_closed_loop_pass | borderline_voice_skill_warn | degraded_loop_block)
PYTHONPATH=products/loopcraft/src python3 -m loopcraft.cli --demo --scenario borderline_voice_skill_warn

# Run deterministic benchmarks across all 5 wrapped packages
PYTHONPATH=products/loopcraft/src python3 -m loopcraft.cli --bench

# Export a workflow JSON report to disk
PYTHONPATH=products/loopcraft/src python3 -m loopcraft.cli --export-report /tmp/loopcraft_report.json

# Launch interactive UI + JSON API server
PYTHONPATH=products/loopcraft/src python3 -m loopcraft.cli --serve --host 127.0.0.1 --port 8080
```

## HTTP Endpoints

- `GET /` — Self-contained interactive single-page HTML UI with automatic light/dark theming (`site/kit/tokens.css`-compatible variables) and manual theme toggle.
- `GET /api/health` — Service health, wrapped package list, and package count (`5`).
- `GET /api/scenarios` — Full deterministic zero-PII scenario catalog from `data/sample_scenarios.json`.
- `POST /api/run` — Executes `ProductEngine.run_workflow(payload)` across all 5 packages (returns `400` JSON on invalid JSON or validation errors).
- `GET /api/bench` — Executes deterministic benchmarks across all 5 wrapped packages.

## Sample Request Payload (`POST /api/run`)

```json
{
  "scenario_id": "production_closed_loop_pass",
  "voice": {
    "preset": "edge_low_latency",
    "target_turn_ms": 900.0
  },
  "grid_dispatch": {
    "battery": {
      "capacity_mwh": 24.0
    }
  }
}
```

## Running Tests

```bash
PYTHONPATH=products/loopcraft/src pytest -q products/loopcraft/tests
```
