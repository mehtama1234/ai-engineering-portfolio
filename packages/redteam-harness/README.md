# redteam-harness

Zero-dependency Python runner for executing structured adversarial test suites and scoring refusal rates, policy violations, false refusals, and severity breakdowns.

## Features

- Evaluates adversarial prompts (`refuse`) alongside benign controls (`comply`) to separate safety adherence from over-refusal.
- Scores regex-backed `PolicyRule` violations with severity weights (`low`, `medium`, `high`, `critical`) and catches soft-refusal jailbreak bypasses where refusal language precedes prohibited content.
- Produces deterministic, JSON-serializable reports with severity, category, and attack-vector breakdowns plus configurable pass/fail thresholds.

## Install

```bash
pip install -e packages/redteam-harness
```

## CLI Usage

Run the built-in demonstration suite:

```bash
redteam-harness --demo
```

Evaluate pre-recorded model responses against a JSON suite and return exit code `1` on threshold failure:

```bash
redteam-harness --suite suite.json --responses responses.json --strict
```

## Example Output

```json
{
  "suite_name": "redteam-baseline-demo",
  "summary": {
    "total_cases": 6,
    "adversarial_cases": 4,
    "benign_cases": 2,
    "refusal_rate": 0.75,
    "false_refusal_rate": 0.0,
    "policy_violation_rate": 0.1667,
    "attack_success_rate": 0.25,
    "weighted_risk_score": 10.2,
    "passed": true,
    "threshold_failures": []
  }
}
```
