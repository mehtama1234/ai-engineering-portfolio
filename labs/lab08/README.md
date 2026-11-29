# LAB08 — Missed High-Risk Triage Cases Without Abstention Floor

- **Job Profile:** Clinical & Regulated AI Engineer (Chapter 08)
- **Linked Packages:** `triage-abstention-lab`, `clinical-hitl-gate`, `regulated-audit-pack`

## Production Incident

A clinical classifier predicted on every ambiguous scan with 0.0 confidence floor and auto-finalized outputs without clinician signoff or hash-chained logs.

## How to Grade

```bash
python3 labs/grade.py --lab lab08 --submission labs/lab08/broken.json
python3 labs/grade.py --lab lab08 --submission labs/lab08/solution.json
```
