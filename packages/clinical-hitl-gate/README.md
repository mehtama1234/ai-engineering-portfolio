# clinical-hitl-gate

Zero-dependency Python package implementing a confidence-floor and clinician-review state machine that enforces explicit signoff before clinical recommendation finalization.

## Purpose

Clinical AI outputs cannot be finalized solely on model confidence. `clinical-hitl-gate` enforces:

- **Tiered confidence and escalation floors** across `low`, `moderate`, `high`, and `critical` risk tiers.
- **Explicit clinician signoff** with role checks, distinct-reviewer enforcement for dual signoff, and attending-clinician gating on escalations.
- **Tamper-evident hash-chained audit logs** verified before finalization.
- **Staleness expiration** so overdue recommendations cannot be finalized without fresh review.

## Installation

```bash
pip install -e packages/clinical-hitl-gate
```

## CLI Usage

Run the deterministic multi-case demo:

```bash
clinical-hitl-gate --demo
```

Evaluate a confidence score against policy floors:

```bash
clinical-hitl-gate evaluate --confidence 0.75 --risk-tier high
```

## Example Output

```json
{
  "confidence": 0.75,
  "confidence_floor": 0.9,
  "confidence_margin": -0.15,
  "escalation_floor": 0.8,
  "initial_state": "needs_escalation",
  "meets_confidence_floor": false,
  "reasons": [
    "confidence 0.7500 is below escalation floor 0.8000 for high risk"
  ],
  "required_signoffs": 2,
  "requires_attending": true,
  "risk_tier": "high",
  "triggers_escalation": true
}
```
