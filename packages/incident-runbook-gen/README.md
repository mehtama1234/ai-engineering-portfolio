# incident-runbook-gen

Zero-dependency Python library and CLI that classifies AI incident severity and generates deterministic response packets with rollback steps, escalation chains, evidence checklists, and communications templates.

## Install

```bash
pip install -e packages/incident-runbook-gen
```

## CLI Usage

Run the built-in production scenario:

```bash
incident-runbook-gen --demo
```

Generate a packet from a JSON incident file (in `json` or `markdown` format):

```bash
incident-runbook-gen --input incident.json --format json
incident-runbook-gen --input incident.json --format markdown
```

## Example Output

```json
{
  "packet_id": "pkt-inc-2026-0419-2f4c9a1b",
  "incident_id": "INC-2026-0419",
  "title": "Support copilot leaking customer email addresses in RAG summaries",
  "model_id": "support-copilot-v4.2",
  "environment": "production",
  "failure_mode": "pii_leak",
  "assessment": {
    "severity": "SEV1",
    "risk_score": 100.0,
    "sla_ack_minutes": 5,
    "sla_mitigate_minutes": 30
  },
  "rollback_strategy": "revoke_credentials_and_isolate"
}
```
