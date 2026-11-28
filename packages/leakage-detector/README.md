# leakage-detector

Zero-dependency Python scanner that detects exact n-gram containment, verbatim token spans, and fuzzy overlap between a training corpus and a held-out evaluation benchmark.

## Why It Exists

Benchmark scores are unreliable when evaluation prompts or close paraphrases appear inside training documents. Because a benchmark question is often embedded inside a much longer training page, `leakage-detector` combines:

- **Inverted-index word n-gram containment**: measures the fraction of benchmark n-grams present in a training document.
- **Longest contiguous token span**: locates verbatim copied passages.
- **MinHash candidate recall + window-aligned fuzzy similarity**: catches paraphrased or punctuation-altered near-duplicates even inside long documents.
- **MinHash LSH + 13-gram exact & paraphrase-normalized scanner (`MinHash13GramScanner`)**: combines exact 13-gram inverted indexing with paraphrase-normalized windowed MinHash LSH, outputting boolean clean/contaminated `SplitMask` objects and Manski-style `InflationBounds` on benchmark score inflation.

## Installation

```bash
pip install -e packages/leakage-detector
```

## CLI Usage

Run the built-in demonstration scan:

```bash
leakage-detector --demo
```

Run the MinHash LSH + 13-gram scanner with split masks and inflation bounds:

```bash
leakage-detector --demo --mode 13gram --observed-score 0.85
```

Run the deterministic scale/stress benchmark (prints JSON receipts):

```bash
leakage-detector --bench
```

Scan custom JSON, JSONL, or line-delimited text files:

```bash
leakage-detector \
  --corpus train.jsonl \
  --benchmark heldout.json \
  --ngram-size 5 \
  --min-containment 0.25 \
  --min-fuzzy-ratio 0.72
```

Add `--fail-on-contamination` to exit with code `2` in CI when leakage is found.

## Python API (13-Gram + Paraphrase Scanner)

```python
from leakage_detector import MinHash13GramScanner, build_demo_dataset

corpus, benchmark = build_demo_dataset()
scanner = MinHash13GramScanner()
report = scanner.scan(
    corpus,
    benchmark,
    item_scores={"bench-exact-1": 1.0, "bench-fuzzy-2": 0.9, "bench-clean-3": 0.5},
)

clean_items = report.split_mask.filter_clean(benchmark)
bounds = report.inflation_bounds
print(bounds.empirical_inflation, bounds.inflation_upper_bound)
```

## Example Output

```json
{
  "corpus_size": 4,
  "benchmark_size": 3,
  "contaminated_benchmark_count": 2,
  "contamination_rate": 0.6667,
  "severity_counts": {
    "exact": 1,
    "high": 1,
    "moderate": 0,
    "low": 0
  },
  "matches": [
    {
      "benchmark_id": "bench-exact-1",
      "corpus_id": "train-001",
      "severity": "exact",
      "ngram_containment": 1.0,
      "ngram_jaccard": 0.4595,
      "longest_exact_span": 21,
      "fuzzy_ratio": 0.9091,
      "minhash_similarity": 0.4688,
      "matched_ngrams": 17,
      "excerpt": "if a firm faces constant marginal cost and linear market demand how does a monopolist choose output compared with perfect competition answer it restricts"
    }
  ]
}
```
