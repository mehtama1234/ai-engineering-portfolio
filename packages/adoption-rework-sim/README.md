# adoption-rework-sim

Zero-dependency Python discrete-event queueing and human-review simulator showing when AI errors create more review and rework than they save.

## Purpose

When a team adopts AI to draft tasks, human time shifts from execution to prompting, reviewing, reworking caught errors, and remediating escaped defects. This package combines:

- **Closed-form break-even analysis** (`compute_break_even`): calculates the exact AI error rate where human time spent reviewing and fixing AI output exceeds baseline human execution time, plus the queue-saturation error rate where reviewer utilization reaches 100%.
- **Discrete-event FIFO queue simulation** (`simulate_queue`, `run_comparison`): simulates multi-server human queues with Poisson arrivals, gamma-distributed service times, error detection probabilities, escaped defects, and induced demand.
- **Error-rate sensitivity sweeps** (`sweep_error_rates`): maps the transition from `net_savings` to `rework_trap` to `queue_collapse`.

## Install

```bash
pip install -e packages/adoption-rework-sim
```

## CLI Usage

Run the built-in demonstration (comparison + error-rate sweep):

```bash
adoption-rework-sim --demo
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
  "mode": "comparison",
  "comparison": {
    "break_even": {
      "expected_human_minutes_baseline": 20.5,
      "expected_human_minutes_ai_task": 15.6375,
      "break_even_ai_error_rate": 0.4092,
      "queue_saturation_error_rate": 0.3699,
      "creates_net_extra_work": false
    },
    "net_human_hours_saved": 28.12,
    "verdict": "net_savings"
  }
}
```
