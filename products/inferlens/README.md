# InferLens — Serving Capacity, KV-Cache & Cost Control Plane

InferLens is a zero-dependency Python 3.10+ control plane that composes five serving-infrastructure packages into a single deterministic workflow covering memory capacity, batching latency SLOs, quantization tradeoffs, resilient multi-tier routing, and GPU unit economics.

## Architecture

```text
Scenario / Override Payload (JSON)
  ├── Stage 1: kv-cache-planner      -> KV footprint, precision comparison, paged fragmentation, sharding plans
  ├── Stage 2: batch-slo-sim         -> Continuous batching, chunked prefill, disaggregated serving, SLO attainment curve
  ├── Stage 3: quant-tradeoff-lab    -> Format sweep, Pareto frontier, mixed-precision plan, auto-selection
  ├── Stage 4: routing-fallback-sim  -> Multi-tier routing under fault windows, EWMA breakers, hedging & shadow mirror
  └── Stage 5: serving-cost-model    -> Unit economics, break-even RPS, 24h diurnal simulation, prefix cache sensitivity
        └── Control Plane Verdict (pass / warn / block) + KPI Summary
```

## Wrapped Packages

| Stage | Package | Module | Capabilities Exercised |
|---|---|---|---|
| 1 | `kv-cache-planner` | `kv_cache_planner` | `compute_kv_footprint`, `compare_precisions`, `max_batch_size_for_budget`, `analyze_paged_fragmentation`, `recommend_sharding_plans` |
| 2 | `batch-slo-sim` | `batch_slo_sim` | `generate_bursty_poisson_workload`, `simulate_continuous_batching`, `simulate_chunked_prefill`, `simulate_disaggregated_serving`, `compute_slo_attainment_curve` |
| 3 | `quant-tradeoff-lab` | `quant_tradeoff_lab` | `evaluate_sweep`, `auto_select_quant_config`, `build_mixed_precision_plan`, `evaluate_mixed_precision` |
| 4 | `routing-fallback-sim` | `routing_fallback_sim` | `build_demo_scenario`, `ModelRouterSimulator`, `ResilientRouterSimulator` (`EwmaBreakerConfig`, `HedgePolicy`, `ShadowMirrorConfig`) |
| 5 | `serving-cost-model` | `serving_cost_model` | `calculate_unit_economics`, `find_break_even_rps`, `simulate_diurnal_24h`, `compute_break_even_frontier`, `analyze_prefix_cache_sensitivity` |

## Quickstart

Run all commands from the repository root (`/home/antigravity/mehtama1234/ai-engineering-portfolio`):

```bash
# Run default scenario demo (JSON output)
PYTHONPATH=products/inferlens/src python3 -m inferlens.cli --demo

# Run a specific scenario
PYTHONPATH=products/inferlens/src python3 -m inferlens.cli --demo --scenario long_context_memory_bound

# Run 5-package benchmark suite
PYTHONPATH=products/inferlens/src python3 -m inferlens.cli --bench

# Export full JSON report
PYTHONPATH=products/inferlens/src python3 -m inferlens.cli --export-report /tmp/inferlens_report.json

# Launch interactive light/dark UI and JSON API server
PYTHONPATH=products/inferlens/src python3 -m inferlens.cli --serve --host 127.0.0.1 --port 8080
```

## HTTP Endpoints

- `GET /` — Interactive single-page light/dark control plane UI (zero external CDN assets)
- `GET /api/health` — Health check with wrapped package inventory
- `GET /api/scenarios` — Deterministic zero-PII scenario catalog
- `POST /api/run` — Execute the 5-stage pipeline with optional parameter overrides (returns `400` JSON on invalid input)
- `GET /api/bench` — Run deterministic benchmarks across all 5 wrapped packages

### Sample `POST /api/run` Payload

```json
{
  "scenario_id": "high_throughput_latency",
  "batch_size": 32,
  "arrival_rate_rps": 8.0,
  "precision": "fp8",
  "strategy": "slo_balanced",
  "cost_model": {
    "hourly_gpu_cost_usd": 3.5,
    "avg_requests_per_sec": 18.0
  }
}
```

## Verification

```bash
PYTHONPATH=products/inferlens/src pytest -q products/inferlens/tests
pytest -q products/inferlens/tests
```
