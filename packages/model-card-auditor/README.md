# model-card-auditor

Zero-dependency Python validator for AI model cards. It checks model registration metadata, intended-use boundaries, owner and reviewer signoffs, separation of duties, and review expiry schedules, producing deterministic JSON reports.

## Install

```bash
pip install -e packages/model-card-auditor
```

## CLI Usage

Run the built-in demonstration audit:

```bash
model-card-auditor --demo --reference-date 2026-06-01
```

Audit a JSON file containing a single model card or a list of model cards (add `--strict` to exit with code 1 on any failure):

```bash
model-card-auditor --input path/to/model_cards.json --reference-date 2026-06-01 --strict
```

## Example Output

```json
{
  "reference_date": "2026-06-01",
  "total_cards": 2,
  "passed_cards": 1,
  "failed_cards": 1,
  "warning_cards": 0,
  "duplicate_registrations": [],
  "reports": [
    {
      "model_id": "support-ticket-router",
      "version": "1.4.0",
      "risk_tier": "medium",
      "status": "pass",
      "passed": true,
      "compliance_score": 100,
      "days_until_expiry": 136,
      "reference_date": "2026-06-01",
      "error_count": 0,
      "warning_count": 0,
      "findings": []
    }
  ]
}
```
