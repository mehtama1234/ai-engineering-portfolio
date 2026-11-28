# routing-fallback-sim

Standalone, zero-dependency Python simulator for multi-tier model routing with circuit breakers, latency SLO enforcement, and cost-aware fallback cascades.

## Features

- **Multi-tier routing strategies**: `cost_first`, `quality_first`, and `slo_balanced` ranking with capability, quality-floor, and cost-cap filtering.
- **Deterministic circuit breakers**: Per-tier `CLOSED -> OPEN -> HALF_OPEN -> CLOSED` state machine driven by consecutive failures and sliding-window failure rates.
- **EWMA latency & error-rate circuit breakers**: `EwmaCircuitBreaker` tracks exponentially weighted moving averages of both error rate and latency to trip degraded tiers before hard outages cascade, with damped recovery after half-open probes.
- **Hedged tail-latency requests**: `HedgePolicy` launches bounded backup calls to secondary healthy tiers when primary latency crosses `hedge_delay_ms`, guarded by a storm-protection `hedge_budget_ratio`.
- **Shadow-traffic mirroring**: `ShadowMirrorConfig` asynchronously mirrors sampled requests to a candidate tier with optional per-request cost caps (`max_shadow_cost_usd`) and reports latency/quality deltas without adding user-facing latency.
- **Latency SLO & fallback cascade tracking**: Tracks cumulative latency across retries and fallbacks, counts SLO breaches, and records per-tier attempts and skips.
- **Time-bounded fault injection**: Inject tier-specific outages or latency spikes via `FaultWindow` to measure cascade resilience and recovery.

## Install

```bash
pip install -e packages/routing-fallback-sim
```

## CLI Usage

Run the built-in 3-tier demo with mid-run fault injection:

```bash
routing-fallback-sim --demo --strategy slo_balanced --requests 60 --seed 42
```

Compare all three routing strategies on the same workload:

```bash
routing-fallback-sim --compare-strategies --requests 60 --seed 42
```

Run the deterministic scale benchmark comparing baseline routing against EWMA breakers, hedged requests, and shadow mirroring:

```bash
routing-fallback-sim --bench --requests 800 --seed 42
```

## Example Output

```json
{
  "strategy": "slo_balanced",
  "seed": 42,
  "total_requests": 60,
  "succeeded_requests": 57,
  "failed_requests": 3,
  "success_rate": 0.95,
  "slo_met_rate": 0.95,
  "fallback_rate": 0.140351,
  "total_cost_usd": 0.184215,
  "avg_cost_usd": 0.00307,
  "avg_quality_score": 0.842105,
  "latency_p50_ms": 208.412,
  "latency_p95_ms": 592.104,
  "latency_p99_ms": 681.55
}
```
