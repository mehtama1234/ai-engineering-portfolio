# adoption-rework-sim

Zero-dependency Python discrete-event queueing and human-review simulator showing when AI errors create more review and rework than they save.

## Purpose

When a team adopts AI to draft tasks, human time shifts from execution to prompting, reviewing, reworking caught errors, and remediating escaped defects. This package combines:

- **Closed-form break-even analysis** (`compute_break_even`): calculates the exact AI error rate where human time spent reviewing and fixing AI output exceeds baseline human execution time, plus the queue-saturation error rate where reviewer utilization reaches 100%.
- **Discrete-event FIFO queue simulation** (`simulate_queue`, `run_comparison`): simulates multi-server human queues with Poisson arrivals, gamma-distributed service times, error detection probabilities, escaped defects, and induced demand.
- **Error-rate sensitivity sweeps** (`sweep_error_rates`): maps the transition from `net_savings` to `rework_trap` to `queue_collapse`.
- **Multi-stage M/M/c human-review simulator** (`simulate_multistage_mmc`, `compute_mmc_analytical`): models multi-tier review pipelines (e.g., L1 Triage -> L2 Specialist Audit -> L3 Final Sign-off) with overflow-safe Erlang-C metrics and per-reviewer exponential service queues.
- **Queue explosion threshold detection** (`detect_explosion_threshold`): computes per-stage analytical critical arrival rates and finite-horizon empirical SLA/backlog explosion thresholds to pinpoint the bottleneck stage and safety headroom.
- **Reviewer fatigue error drift** (`analyze_fatigue_drift`): tracks per-reviewer load accumulation and idle recovery to quantify how detection accuracy decays under sustained load and attributes additional escaped defects against a zero-fatigue counterfactual.
- **Optimal escalation routing** (`optimize_escalation_routing`): searches stage-to-stage escalation probabilities to minimize composite escaped-defect cost, queue wait time, escalation overhead, and downstream stage overload.

## Install

```bash
pip install -e packages/adoption-rework-sim
```

## CLI Usage

Run the built-in demonstration (comparison + error-rate sweep):

```bash
adoption-rework-sim --demo
```

Run the 3-stage M/M/c pipeline analysis (explosion threshold, fatigue drift, and escalation routing):

```bash
adoption-rework-sim --multistage --arrival-rate 12 --ai-error-rate 0.25
```

Run the fast deterministic scale/stress benchmark (<= 200ms) with JSON receipts:

```bash
adoption-rework-sim --bench
```

Run a custom comparison:

```bash
adoption-rework-sim --arrival-rate 14 --num-humans 4 --ai-error-rate 0.45 --induced-demand 1.2
```

Run a custom error-rate sweep:

```bash
adoption-rework-sim --sweep 0.05,0.20,0.35,0.50,0.65
```

## Example Output

```json
{
  "mode": "bench",
  "seed": 42,
  "elapsed_ms": 55.88,
  "tasks_simulated": 2242,
  "tasks_per_sec": 40125.3,
  "core_verdict": "queue_collapse",
  "explosion_threshold": {
    "analytical_threshold_per_hour": 16.9332,
    "empirical_threshold_per_hour": 12.012,
    "bottleneck_stage": "l1_triage",
    "headroom_ratio": 0.2913
  },
  "fatigue_drift": {
    "escape_rate_drift": 0.1889,
    "additional_escaped_defects": 17,
    "fatigue_severity": "severe"
  },
  "escalation_routing": {
    "current_escalation_probs": [0.35, 0.25],
    "optimal_escalation_probs": [0.25, 0.0],
    "cost_reduction_pct": 2.14,
    "avoids_queue_explosion": true
  }
}
```
