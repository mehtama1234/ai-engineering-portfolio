## Community Benchmark Receipt Submission

### Run Metadata

| Field | Value |
| --- | --- |
| Provider | `<!-- openai-compat / anthropic / gemini / local-control-plane -->` |
| Model | `<!-- exact model id -->` |
| Benchmark Suite | `ai-reliability-bench` (9 probes: F01-F09) |
| Receipt Path | `experiments/runs/<slug>.json` |
| Receipt SHA-256 | `<!-- 64-char hex digest -->` |
| Hardware / Runtime | `<!-- hosted API or GPU/CPU + serving engine + OS/Python -->` |

### Reproduction Command

```bash
# Paste the exact command used (omit any API keys or secrets):
python3 experiments/empirical_bench.py --provider <provider> --model <model> --out experiments/runs/<slug>.json
```

### Local Verification Commands

```bash
python3 experiments/empirical_bench.py --verify-receipt experiments/runs/<slug>.json
PYTHONPATH=.:src python3 experiments/arena_runner.py
PYTHONPATH=.:src python3 experiments/arena_runner.py --verify-receipt experiments/results/arena_report.json
```

### Submission Checklist

- [ ] Receipt file is placed under `experiments/runs/*.json` and has not been manually edited after signing.
- [ ] `python3 experiments/empirical_bench.py --verify-receipt <file>` passed locally (`Receipt Verify PASS`).
- [ ] No API keys, bearer tokens, credentials, or PII appear in the receipt or pull request diff.
- [ ] Reproducible configuration, provider/model identifier, and hardware/environment details are documented above.
- [ ] Expected Arena report update noted: CI (`community-benchmark-pr.yml`) will verify every `experiments/runs/*.json` receipt, rebuild `experiments/results/arena_report.json` with `0` rejected receipts, rebuild `site/arena.html`, and publish the updated leaderboard summary.
