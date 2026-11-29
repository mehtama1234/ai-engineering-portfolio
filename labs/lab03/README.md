# LAB03 — Duplicate Refunds Issued During Transient 503 Retries

- **Job Profile:** AI Agent & Developer Tools Engineer (Chapter 03)
- **Linked Packages:** `agent-policy-box`, `idempotent-runner`, `mcp-perm-proxy`

## Production Incident

An agent retried a non-idempotent refund tool without an idempotency key and had no default-deny allowlist blocking destructive admin tools.

## How to Grade

```bash
python3 labs/grade.py --lab lab03 --submission labs/lab03/broken.json
python3 labs/grade.py --lab lab03 --submission labs/lab03/solution.json
```
