# llm-judge-calib

Zero-dependency Python library and CLI for calibrating automated LLM rubric graders against human labels using Cohen's kappa, quadratic weighted kappa (QWK), Krippendorff's alpha (multi-rater with missing data), position-swap bias testing (A/B vs B/A flip rate), verbosity-bias correlation diagnostics, anchor drift detection, and isotonic score remapping.

## Install

```bash
pip install -e packages/llm-judge-calib
```

## CLI Usage

Run the built-in deterministic demo dataset:

```bash
llm-judge-calib --demo
```

Evaluate a JSON file of paired judgments:

```bash
llm-judge-calib --input judgments.json --scale-min 1 --scale-max 5 --min-kappa 0.60 --min-qwk 0.70
```

Run the deterministic scale benchmark and emit JSON timing/metric receipts:

```bash
llm-judge-calib --bench
```

## Python Diagnostics API

```python
from llm_judge_calib import (
    PositionSwapPair,
    RubricJudgment,
    diagnose_verbosity_bias,
    evaluate_position_swap_bias,
    krippendorff_alpha,
)

# Multi-rater reliability with missing values (nominal, ordinal, interval, ratio)
alpha = krippendorff_alpha(
    [[1, 2, 3, None], [1, 2, 3, 4], [None, 2, 3, 4]],
    level="interval",
)

# Pairwise A/B vs B/A position-swap flip rate and primacy/recency bias
swap = evaluate_position_swap_bias([
    PositionSwapPair("p1", ab_winner="A", ba_winner="A"),
    PositionSwapPair("p2", ab_winner="A", ba_winner="B"),  # primacy flip
])

# Detailed verbosity-bias diagnostic (Pearson r, Spearman rho, OLS slope, median split)
verbosity = diagnose_verbosity_bias([
    RubricJudgment("j1", human_score=3, judge_score=3, response_length=120),
    RubricJudgment("j2", human_score=3, judge_score=4, response_length=640),
])
```

## Example Output

```json
{
  "agreement": {
    "adjacent_agreement": 1.0,
    "cohen_kappa": 0.6814,
    "confusion_matrix": {
      "1": {"1": 1, "2": 1, "3": 0, "4": 0, "5": 0},
      "2": {"1": 0, "2": 1, "3": 1, "4": 0, "5": 0},
      "3": {"1": 0, "2": 0, "3": 2, "4": 1, "5": 0},
      "4": {"1": 0, "2": 0, "3": 0, "4": 3, "5": 0},
      "5": {"1": 0, "2": 0, "3": 0, "4": 0, "5": 2}
    },
    "exact_agreement": 0.75,
    "quadratic_weighted_kappa": 0.9217
  },
  "anchor_drift": {
    "anchor_count": 5,
    "anchor_exact_match": 1.0,
    "anchor_mae": 0.0,
    "anchor_mean_shift": 0.0,
    "baseline_shift_delta": null,
    "drifted": false,
    "drifted_item_ids": []
  },
  "bias": {
    "flags": ["subgroup_bias_gap", "verbosity_bias"],
    "group_bias": {"concise": 0.0, "verbose": 0.6},
    "mae": 0.25,
    "max_group_bias_gap": 0.6,
    "mean_bias": 0.25,
    "position_bias": {"A": 0.1429, "B": 0.4},
    "verbosity_correlation": 0.695
  },
  "failures": [
    "max_group_bias_gap 0.6 > max_group_bias_gap limit 0.3",
    "|verbosity_correlation| 0.6950 > max_verbosity_corr 0.25"
  ],
  "n_items": 12,
  "passed": false,
  "post_mapping_qwk": 0.9217,
  "recommended_mapping": {"1": 1, "2": 2, "3": 3, "4": 4, "5": 5},
  "scale": [1, 5]
}
```
