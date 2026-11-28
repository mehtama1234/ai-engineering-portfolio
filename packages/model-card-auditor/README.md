# model-card-auditor

Zero-dependency Python validator for AI model cards. It checks model registration metadata, intended-use boundaries, owner and reviewer signoffs, separation of duties, review expiry schedules, EU AI Act and NIST AI RMF 1.0 controls, automated staleness alerts, and HMAC-SHA256-signed JSON-LD compliance attestations.

## Install

```bash
pip install -e packages/model-card-auditor
```

## Capabilities

- **Core Schema & Governance Audit**: Validates `model_id`, SemVer `version`, `risk_tier`, `registry_uri`, SHA-256 `artifact_sha256`, intended-use conflict detection, autonomy restrictions, multi-role signoffs, separation of duties, and review cadence/expiry.
- **EU AI Act & NIST AI RMF Control Mapping** (`evaluate_regulatory_controls`, `classify_eu_ai_act_risk`): Classifies EU AI Act risk tiers (`unacceptable`, `high`, `limited`, `minimal`) and maps audit evidence to EU AI Act Articles 5, 9, 11, 14, and 15 alongside NIST AI RMF 1.0 (`GOVERN 1.2`, `MAP 1.1`, `MEASURE 2.5`, `MANAGE 4.1`).
- **Automated Staleness & Expiry Alerts** (`evaluate_staleness_alerts`, `generate_staleness_digest`): Produces prioritized `critical`, `warning`, and `notice` alerts for overdue reviews, expiring review windows, missing review dates, and stale signoffs, with escalation flags and recommended actions.
- **Signed JSON-LD Compliance Attestations** (`build_signed_attestation`, `verify_signed_attestation`): Emits W3C Verifiable Credential JSON-LD documents with canonical payload SHA-256 digests and HMAC-SHA256 signatures for tamper-evident verification.

## CLI Usage

Run the built-in demonstration audit:

```bash
model-card-auditor --demo --reference-date 2026-06-01
```

Include EU AI Act / NIST AI RMF controls, staleness alerts, and signed JSON-LD attestations:

```bash
model-card-auditor --demo --reference-date 2026-06-01 --controls --alerts --attest-key my-signing-key
```

Audit a JSON file containing a single model card or a list of model cards (add `--strict` to exit with code 1 on any failure):

```bash
model-card-auditor --input path/to/model_cards.json --reference-date 2026-06-01 --strict
```

Run the deterministic scale/stress benchmark (prints JSON timing and coverage receipts):

```bash
model-card-auditor --bench --bench-cards 100 --reference-date 2026-06-01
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
