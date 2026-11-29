# LAB05 — Benchmark Leakage & Length-Biased Preference Pairs

- **Job Profile:** Post-Training & ML Research Engineer (Chapter 05)
- **Linked Packages:** `leakage-detector`, `pref-pair-auditor`, `ablation-ledger`

## Production Incident

A DPO run looked +9% better on benchmarks, but 18% of eval prompts leaked into training data and 74% of chosen answers were simply longer.

## How to Grade

```bash
python3 labs/grade.py --lab lab05 --submission labs/lab05/broken.json
python3 labs/grade.py --lab lab05 --submission labs/lab05/solution.json
```
