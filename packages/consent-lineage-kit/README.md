# consent-lineage-kit

Standalone, zero-dependency Python package implementing a purpose-limitation and patient-consent ledger that verifies data retention windows and downstream revocation propagation across a data lineage DAG.

## Capabilities

- **Purpose-limitation checks**: Flags datasets, extracts, feature tables, and model artifacts that process patient records outside consented purposes or violate `allow_derived_artifacts=False`.
- **Retention-window enforcement**: Verifies that ingestion timestamps, declared node retention ceilings, and active audit timestamps stay within each patient's consent window.
- **Revocation propagation planning**: Traces patient records through multi-hop lineage graphs via breadth-first traversal to produce concrete remediation actions (`DELETE_RECORD`, `REBUILD_EXTRACT`, `RETRAIN_OR_UNLEARN_MODEL`) with SLA overdue tracking.
- **Cascading RTBF propagation planner**: Identifies every downstream dataset, retrieval chunk, and fine-tuned checkpoint tainted by revoked consent across diamond DAGs, preserves temporal taint causality across prior purges, schedules topological erasure waves, and emits a deterministic SHA-256 `plan_digest`.
- **Tamper-evident event chain**: Links every grant, revocation, node registration, and purge event with a deterministic SHA-256 hash chain.

## Install

```bash
pip install -e packages/consent-lineage-kit
```

## CLI Usage

Run the built-in clinical-AI demo scenario:

```bash
consent-lineage-kit --demo
```

Audit a custom JSON ledger file and fail with exit code `2` if violations exist:

```bash
consent-lineage-kit --input ledger.json --as-of 2026-02-10T12:00:00Z --sla-hours 72 --fail-on-violation
```

Generate a revocation remediation plan for a specific patient:

```bash
consent-lineage-kit --input ledger.json --as-of 2026-02-10T12:00:00Z --plan-patient P-101
```

Run the deterministic cascading RTBF propagation scale benchmark:

```bash
consent-lineage-kit --bench
```

## Example Output (`--demo`)

```json
{
  "as_of": "2026-02-10T12:00:00Z",
  "compliant": false,
  "ledger_hash": "...",
  "ledger_integrity_ok": true,
  "summary_by_code": {
    "PURPOSE_EXCEEDED": 2,
    "RETENTION_WINDOW_EXCEEDED": 1,
    "REVOCATION_NOT_PROPAGATED": 2
  },
  "total_grants": 2,
  "total_nodes": 3
}
```
