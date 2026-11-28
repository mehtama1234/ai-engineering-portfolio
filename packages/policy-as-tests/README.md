# policy-as-tests

Declarative governance rule engine that turns compliance policies into deterministic pass/fail CI release checks. Uses only the Python 3.10+ standard library.

## Features

- Dot-path evidence lookup across nested JSON objects and indexed lists (for example `security.red_team.critical_findings` or `approvals.0.role`).
- Typed declarative operators: `eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `in`, `not_in`, `contains`, `matches`, `exists`, `length_gte`, and `length_lte`.
- Composable declarative rule evaluator (`DeclarativePolicyEvaluator`, `parse_expression`, `evaluate_expression`) supporting nested `all`, `any`, and `not` logical combinators with depth limits and full evaluation traces.
- Severity-based release gating (`blocker`, `high`, `medium`, `low`) with configurable `fail_on_severities`.
- Waiver-expiry tracking (`WaiverExpiryTracker`) classifying `active`, `expiring_soon`, `expired`, and `scope_mismatch` waivers with configurable warning windows and urgency-sorted audit reports.
- GitHub Actions SARIF 2.1.0 security-tab exporter (`export_sarif`, `export_sarif_json`, and CLI `--sarif`) with `security-severity` scores, deterministic fingerprints, and waiver suppressions.
- Deterministic JSON report output with CI exit codes (`0` pass, `1` blocking failure, `2` invalid input) and a `--bench` stress benchmark.

## Install

```bash
pip install -e packages/policy-as-tests
```

## CLI Usage

Run the built-in AI release governance demo:

```bash
policy-as-tests --demo
```

Run the failing release demo and emit GitHub Actions SARIF 2.1.0 output (exits with status code `1`):

```bash
policy-as-tests --demo --failing --sarif
```

Run the deterministic scale benchmark (evaluates 50 combinator rules across 20 payloads, audits 25 waivers, and exports SARIF 2.1.0):

```bash
policy-as-tests --bench
```

Evaluate a custom JSON policy suite against a release evidence file:

```bash
policy-as-tests evaluate \
  --policy policy.json \
  --input evidence.json \
  --waivers waivers.json \
  --release-id rel-2026.11.28 \
  --sarif
```

## Example Output

```json
{
  "suite_id": "ai-release-governance-v1",
  "suite_version": "1.0.0",
  "release_id": "rel-demo-001",
  "evaluated_at": "2026-11-28T00:00:00Z",
  "passed": true,
  "exit_code": 0,
  "summary": {
    "total": 5,
    "passed": 5,
    "failed": 0,
    "waived": 0,
    "skipped": 0,
    "blocking_failures": 0
  }
}
```
