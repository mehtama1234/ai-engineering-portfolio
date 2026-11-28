# incident-runbook-gen

Zero-dependency Python library and CLI that classifies AI incident severity, generates deterministic response packets, tracks MTTR timelines, verifies rollback command safety, drafts 5-Whys postmortems, and computes regulator-notification SLA countdowns.

## Capabilities

- **Severity & Packet Generation**: Deterministic risk scoring (`SEV1`–`SEV4`), rollback playbooks, tiered escalation chains, evidence checklists, and internal/external communications templates.
- **MTTR Timeline Tracker** (`MTTRTimelineTracker`, `aggregate_mttr`): Tracks lifecycle milestones (`detected` -> `acknowledged` -> `contained` -> `mitigated` -> `resolved`), enforces monotonic timestamps relative to detection, computes MTTA/MTTC/MTTR, and flags ack/mitigation SLA breaches.
- **Rollback-Command Safety Verifier** (`verify_rollback_command`, `verify_rollback_plan`): Statically checks rollback commands for destructive DDL/filesystem/cluster patterns, shell injection chains, and missing safety flags, enforcing dual-control and production blocks.
- **Postmortem 5-Whys Generator** (`generate_five_whys`): Produces structured 5-step causal chains, root-cause statements, and prioritized preventive action items tailored to all 8 AI failure modes in JSON or Markdown.
- **Regulator-Notification SLA Countdowns** (`compute_regulator_countdowns`): Computes exact UTC deadlines, remaining minutes, and urgency status (`on_track`, `urgent`, `overdue`, `not_applicable`) for `GDPR`, `NIS2`, `EU_AI_ACT`, `SEC_8K`, `HIPAA`, `CCPA`, `SOC2`, and `PCI_DSS`.

## Install

```bash
pip install -e packages/incident-runbook-gen
```

## CLI Usage

Run the built-in production scenario:

```bash
incident-runbook-gen --demo
```

Generate a packet from a JSON incident file (`json` or `markdown` format):

```bash
incident-runbook-gen --input incident.json --format json
incident-runbook-gen --input incident.json --format markdown
```

Run the deterministic scale/stress benchmark and print JSON receipts:

```bash
incident-runbook-gen --bench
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
