# synth-data-filter

Standalone, zero-dependency Python package for multi-stage synthetic dataset filtering:

1. **Quality gate**: removes empty, character-short, or token-sparse records.
2. **Exact deduplication**: SHA-256 matching on whitespace-normalized lowercase text.
3. **Near-deduplication**: deterministic MinHash signatures over word n-grams indexed with LSH banding and verified by exact Jaccard similarity.
4. **Complexity and repetition scoring**: combines type-token ratio, normalized character entropy, token length, structural signals, and repeated n-gram penalty.
5. **Diversity and domain balance**: greedy farthest-point selection weighting Jaccard novelty distance, complexity score, and per-domain share caps.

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
