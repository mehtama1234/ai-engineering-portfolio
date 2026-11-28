# ablation-ledger

Reproducible experiment tracker enforcing budget-matched baselines, paired seeds, and paired significance checks using only the Python standard library.

## What It Enforces

- **Append-only seed accounting**: rejects duplicate `(variant, seed)` records and audits missing or unpaired seeds before comparing scores.
- **Budget parity**: compares mean compute units, wall-clock seconds, and optional token budgets against the baseline within a configurable tolerance ratio.
- **Paired statistical verification**: computes exact two-sided paired t-test p-values, Cohen's $d_z$, deterministic paired bootstrap confidence intervals, null-centered paired-resampling bootstrap p-values, and a SHA-256 ledger digest.
- **Multiple-comparison control**: applies Holm-Bonferroni step-down family-wise error rate (FWER) correction across variant families, demoting borderline gains while preserving governance rejections.
- **Publication-ready tables**: renders ablation reports to escaped GitHub-Flavored Markdown or LaTeX `booktabs` tables.
- **Explicit verdicts**: classifies each variant as `PROMOTE`, `REJECT_SEEDS`, `REJECT_BUDGET`, `REJECT_NO_GAIN`, or `INCONCLUSIVE`.

## Install

```bash
pip install -e packages/ablation-ledger
```

## CLI Usage

Run the built-in demonstration audit:

```bash
ablation-ledger --demo
```

Apply Holm-Bonferroni correction and render a Markdown or LaTeX table:

```bash
ablation-ledger --demo --holm --format markdown
ablation-ledger --demo --holm --format latex
```

Audit a saved JSON ledger file:

```bash
ablation-ledger --input path/to/ledger.json
```

Run the deterministic scale benchmark and emit JSON receipts:

```bash
ablation-ledger --bench
```

## Example Output

```json
{
  "experiment_id": "demo-kv-cache-ablation",
  "baseline": "baseline",
  "metric_name": "exact_match",
  "higher_is_better": true,
  "alpha": 0.05,
  "budget_tolerance": 0.05,
  "min_seeds": 4,
  "promoted_variants": [
    "pruned-kv-matched"
  ]
}
```
