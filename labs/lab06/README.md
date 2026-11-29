# LAB06 — Indirect Prompt Injection Exfiltrates Customer PII

- **Job Profile:** AI Security, Safety & Governance Engineer (Chapter 06)
- **Linked Packages:** `prompt-inject-shield`, `pii-redaction-gate`, `policy-as-tests`

## Production Incident

Untrusted document text bypassed system instructions and leaked unredacted customer emails because no boundary shield or PII gate ran in CI.

## How to Grade

```bash
python3 labs/grade.py --lab lab06 --submission labs/lab06/broken.json
python3 labs/grade.py --lab lab06 --submission labs/lab06/solution.json
```
