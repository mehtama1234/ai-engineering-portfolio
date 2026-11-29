# LAB04 — 70B Model OOM Crash at Batch 16 / 32k Context

- **Job Profile:** AI Platform & Inference Engineer (Chapter 04)
- **Linked Packages:** `kv-cache-planner`, `batch-slo-sim`, `routing-fallback-sim`

## Production Incident

Serving a 70B GQA-8 model in FP16 at 32k context hit 160 GB KV-cache alone at batch 16, crashing 80 GB GPUs with zero fallback routing.

## How to Grade

```bash
python3 labs/grade.py --lab lab04 --submission labs/lab04/broken.json
python3 labs/grade.py --lab lab04 --submission labs/lab04/solution.json
```
