# pref-pair-auditor

Zero-dependency Python package for auditing human and synthetic preference pair datasets before reward modeling or DPO training.

## What It Audits

- **Length bias**: Computes chosen-vs-rejected word and character differences, length ratios, and a two-sided binomial z-test against a 50/50 baseline, globally and per source.
- **Ties and degenerate pairs**: Detects explicit ties (`is_tie=true`), whitespace-normalized identical responses, and empty responses.
- **Label flips**: Groups canonical `(prompt, {response_a, response_b})` items to surface contradictory labels, cross-source disagreements, and single-annotator self-flips.
- **Annotator disagreement & confusion matrix**: Calculates raw pairwise agreement, nominal Krippendorff's alpha, human-vs-synthetic majority agreement, per-annotator peer agreement rates, and a full pairwise 2x2 inter-annotator confusion matrix with Cohen's kappa (`compute_annotator_confusion_matrix`).
- **Bradley-Terry transitivity violations**: Fits regularized Bradley-Terry log-strengths per prompt via MM updates and enumerates Condorcet 3-cycles (`A > B > C > A`) with empirical win-rate inconsistency (`detect_transitivity_violations`).
- **Automatic de-biased subset sampler**: Filters ties, contradictory flips, duplicates, and optional transitivity cycles, then performs deterministic stratified sampling to balance chosen-vs-rejected length proportions (`sample_debiased_subset`).

## Installation

```bash
pip install -e packages/pref-pair-auditor
```

## CLI Usage

Run on the built-in mixed human/synthetic demo dataset:

```bash
pref-pair-auditor --demo
```

Audit a `.jsonl` or `.json` preference file and exit non-zero on flagged warnings:

```bash
pref-pair-auditor --input data/preferences.jsonl --fail-on-warnings
```

Run the deterministic stress benchmark (auditing, transitivity detection, confusion matrix, and de-biased sampling):

```bash
pref-pair-auditor --bench --bench-pairs 1000
```

## Example Output

```json
{
  "agreement": {
    "human_vs_synthetic_agreement": 0.5,
    "human_vs_synthetic_items": 2,
    "krippendorff_alpha": -0.25,
    "multi_annotated_items": 3,
    "raw_agreement_rate": 0.333333
  },
  "label_flips": {
    "canonical_groups": 7,
    "cross_source_flip_groups": 1,
    "flip_rate": 0.285714,
    "total_flipped_groups": 2
  },
  "length_bias": {
    "evaluated_pairs": 10,
    "longer_chosen_count": 8,
    "longer_chosen_rate": 0.8,
    "p_value": 0.05778
  },
  "passed": false,
  "total_pairs": 12
}
```
