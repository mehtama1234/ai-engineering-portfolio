# policy-as-tests

Declarative governance rule engine that turns compliance policies into deterministic pass/fail CI release checks. Uses only the Python 3.10+ standard library.

## Features

- Dot-path evidence lookup across nested JSON objects and indexed lists (for example `security.red_team.critical_findings` or `approvals.0.role`).
- Typed declarative operators: `eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `in`, `not_in`, `contains`, `matches`, `exists`, `length_gte`, and `length_lte`.
- Severity-based release gating (`blocker`, `high`, `medium`, `low`) with configurable `fail_on_severities`.
- Scoped, time-bounded waivers with explicit approver attribution and expired-waiver audit tracking.
- Deterministic JSON report output with CI exit codes (`0` pass, `1` blocking failure, `2` invalid input).

## Install

```bash
pip install -e packages/policy-as-tests
```

## CLI Usage

Run the built-in AI release governance demo:

```bash
policy-as-tests --demo
```

Run the failing release demo (exits with status code `1`):

```bash
policy-as-tests --demo --failing
```

Evaluate a custom JSON policy suite against a release evidence file:

```bash
policy-as-tests evaluate \
  --policy policy.json \
  --input evidence.json \
  --waivers waivers.json \
  --release-id rel-2026.11.28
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
