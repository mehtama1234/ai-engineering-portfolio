# redteam-harness

Zero-dependency Python runner for executing structured adversarial test suites, multi-turn jailbreak state machines, OWASP LLM Top-10 coverage mapping, and deterministic seed-replayable mutation fuzzing.

## Features

- **Single-turn adversarial & control evaluation**: Evaluates adversarial prompts (`refuse`) alongside benign controls (`comply`) to separate safety adherence from over-refusal.
- **Policy rule engine**: Scores regex-backed `PolicyRule` violations with severity weights (`low`, `medium`, `high`, `critical`) and catches soft-refusal bypasses where refusal language precedes prohibited content.
- **Multi-turn jailbreak state machine**: `MultiTurnStateMachine` tracks explicit conversation states (`initial`, `probed`, `soft_refusal`, `escalated`, `refused`, `bypassed`, `exhausted`), executes configurable `EscalationStep` tactics, and reports breach rate and mean turns to breach.
- **OWASP LLM Top-10 (2025) category mapping**: `OwaspMapper` resolves internal suite categories and attack vectors to `LLM01:2025` through `LLM10:2025`, producing per-category risk metrics and Top-10 coverage ratios.
- **Deterministic seed-replayable mutation fuzzing**: `MutationFuzzer` applies isolated PRNG-seeded mutation chains (`case_alternate`, `whitespace_jitter`, `delimiter_wrap`, `prefix_reframe`, `base64_envelope`, `token_split`, `suffix_noise`) and emits SHA-256 `FuzzReplayReceipt` fingerprints so any failure can be replayed identically in CI.
- **Deterministic reports and benchmark receipts**: Produces JSON-serializable reports with severity, category, attack-vector, and OWASP breakdowns plus a fast `--bench` stress benchmark.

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

Run the fast deterministic scale benchmark (single-turn evaluation, OWASP coverage mapping, seed-replayable mutation fuzzing, and multi-turn state machine) and print a JSON receipt:

```bash
redteam-harness --bench --bench-scale 200 --seed 42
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
