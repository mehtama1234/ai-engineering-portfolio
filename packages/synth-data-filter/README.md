# synth-data-filter

Standalone, zero-dependency Python package for multi-stage synthetic dataset filtering, clustering, diversity evaluation, and difficulty balancing:

1. **Quality gate**: removes empty, character-short, or token-sparse records.
2. **Exact deduplication**: SHA-256 matching on whitespace-normalized lowercase text.
3. **Near-deduplication & LSH clustering**: deterministic MinHash signatures over word n-grams indexed with LSH banding, exact Jaccard verification, and Union-Find connected-component clustering with complexity-ranked representative selection.
4. **Complexity and repetition scoring**: combines type-token ratio, normalized character entropy, token length, structural signals, and repeated n-gram penalty.
5. **Diversity and domain balance**: greedy farthest-point selection weighting Jaccard novelty distance, complexity score, and per-domain share caps.
6. **Self-BLEU diversity curve**: exact corpus Self-BLEU computed in O(N * L log N) via n-gram top-2 count indexing, evaluated across progressive dataset checkpoints.
7. **Stratified difficulty-bin balancer**: Hamilton largest-remainder quota apportionment across difficulty strata (`easy`, `medium`, `hard`, or custom bins) with domain round-robin ordering and shortfall redistribution.

## Installation

```bash
pip install -e packages/synth-data-filter
```

## CLI Usage

Run on the built-in demonstration dataset:

```bash
synth-data-filter --demo
```

Filter a JSONL file with a diversity budget and domain cap:

```bash
synth-data-filter --input dataset.jsonl --jaccard-threshold 0.72 --diversity-budget 500 --max-domain-share 0.4
```

Run the deterministic scale/stress benchmark and print JSON receipts:

```bash
synth-data-filter --bench
```

## Python API

```python
from synth_data_filter import (
    balance_difficulty_bins,
    cluster_near_duplicates,
    compute_self_bleu_curve,
    demo_samples,
    filter_dataset,
)

samples = demo_samples()
report = filter_dataset(samples)
clusters = cluster_near_duplicates(samples, jaccard_threshold=0.72)
curve = compute_self_bleu_curve(samples, max_n=4)
balanced = balance_difficulty_bins(samples, budget=4)
```

## Example Output

```json
{
  "domain_distribution": {
    "code": 1,
    "math": 1,
    "reasoning": 1,
    "science": 1
  },
  "mean_complexity": 0.7567,
  "mean_novelty_distance": 1.0,
  "stage_counts": {
    "complexity": 1,
    "diversity": 0,
    "exact_dedup": 1,
    "near_dedup": 1,
    "quality": 1
  },
  "total_input": 8,
  "total_kept": 4,
  "total_rejected": 4
}
```
