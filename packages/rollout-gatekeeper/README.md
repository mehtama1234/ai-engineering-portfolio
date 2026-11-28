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
