# rollout-gatekeeper

Shadow-mode, canary, and phased rollout decision engine using live quality, human override, critical error, and p95 latency thresholds.

## Purpose

`rollout-gatekeeper` evaluates structured telemetry windows across five ordered deployment stages (`shadow` -> `canary` -> `phased_25` -> `phased_50` -> `full`). For each window, it computes point rates and Wilson score confidence bounds using only the Python standard library and returns a deterministic `promote`, `hold`, `rollback`, or `freeze` decision.

## Install

```bash
pip install -e packages/rollout-gatekeeper
```

## CLI Usage

Run the built-in 3-window rollout trajectory:

```bash
rollout-gatekeeper --demo
```

Evaluate a single telemetry window inline:

```bash
rollout-gatekeeper \
  --stage canary \
  --samples 500 \
  --quality-passes 485 \
  --overrides 15 \
  --critical-errors 0 \
  --latency-p95 490 \
  --baseline-quality 0.96
```

Evaluate from a JSON file:

```bash
rollout-gatekeeper --input-json window.json
```

Run the deterministic SPRT canary scale benchmark:

```bash
rollout-gatekeeper --bench
```

## SPRT Live Canary Promoter & Auto-Rollback Engine

In addition to window-level Wilson-bound evaluation (`RolloutGatekeeper`), the package provides a streaming canary controller (`SPRTCanaryEngine`) built on Wald's Bernoulli Sequential Probability Ratio Test (`BernoulliSPRT`):

- **Sequential Hypothesis Testing (`SPRTConfig`, `BernoulliSPRT`)**: Incrementally updates the log-likelihood ratio against Wald's exact boundaries (`A = ln((1 - beta) / alpha)` and `B = ln(beta / (1 - alpha))`) with configurable burn-in (`min_samples`) and truncation (`max_samples`).
- **Guardrail Metrics (`GuardrailRule`)**: Evaluates continuous or rate metrics (such as `latency_p95_ms` or `quality_score`) with configurable consecutive-breach debouncing and immediate hard circuit-breaker freezes.
- **Blast-Radius Step Schedules (`BlastRadiusSchedule`, `BlastRadiusStep`)**: Progresses traffic through non-decreasing exposure tiers (`1% -> 5% -> 25% -> 50% -> 100%`) with per-step soak timers, sample budgets, and zero-traffic or step-back auto-rollback.

```python
from rollout_gatekeeper import (
    CanaryObservation,
    GuardrailRule,
    SPRTCanaryEngine,
    SPRTConfig,
)

engine = SPRTCanaryEngine(
    sprt_config=SPRTConfig(p0=0.01, p1=0.035, alpha=0.01, beta=0.05),
    guardrails=(
        GuardrailRule(
            name="latency_p95_ms",
            threshold=600.0,
            comparator="le",
            hard_rollback_threshold=1200.0,
            consecutive_breaches_to_rollback=2,
        ),
    ),
)

decision = engine.ingest(
    CanaryObservation(
        trials=200,
        events=1,
        elapsed_seconds=60.0,
        guardrails={"latency_p95_ms": 430.0},
    )
)
```

## Example Output

```json
{
  "current_stage": "canary",
  "recommended_stage": "phased_25",
  "action": "promote",
  "current_traffic_percent": 5.0,
  "recommended_traffic_percent": 25.0,
  "confidence_z": 1.959964,
  "reasons": [
    "All quality, override, and latency guardrails cleared for promotion to phased_25."
  ]
}
```
