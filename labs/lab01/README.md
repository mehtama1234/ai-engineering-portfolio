# LAB01 — Silent Safety Regression Masked by Average Score

- **Job Profile:** AI Evaluation & Observability Engineer (Chapter 01)
- **Linked Packages:** `eval-gate`, `llm-judge-calib`

## Production Incident

A prompt update raised overall pass rate from 89% to 92%, but introduced 2 critical safety-slice failures and used an uncalibrated LLM judge (kappa=0.38).

## How to Grade

```bash
python3 labs/grade.py --lab lab01 --submission labs/lab01/broken.json
python3 labs/grade.py --lab lab01 --submission labs/lab01/solution.json
```
