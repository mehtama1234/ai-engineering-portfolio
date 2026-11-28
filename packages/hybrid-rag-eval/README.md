# hybrid-rag-eval

Standalone, zero-dependency Python package implementing an Okapi BM25 lexical index, a disk-backed SQLite FTS5 inverted index, an exact cosine-similarity dense vector index, weighted Reciprocal Rank Fusion (RRF), RRF/BM25 grid-search tuning, latency-vs-nDCG Pareto frontier export, and offline information-retrieval evaluation (`Recall@k`, `MRR`, and graded `nDCG@10`).

## Install

```bash
pip install -e packages/hybrid-rag-eval
```

## CLI Usage

Run the built-in 10-document benchmark comparing `bm25`, `dense`, and `hybrid_rrf`:

```bash
hybrid-rag-eval --demo
```

Evaluate a custom JSON dataset with custom RRF weights and Recall cutoffs:

```bash
hybrid-rag-eval --input dataset.json --rrf-k 60 --bm25-weight 1.0 --dense-weight 1.2 --recall-ks 1,3,5,10
```

Run the deterministic scale benchmark covering disk-backed SQLite FTS5 indexing/querying, RRF/BM25 grid search, and latency-vs-nDCG Pareto frontier extraction:

```bash
hybrid-rag-eval --bench --bench-docs 180 --bench-queries 12
```

## Python Extensions

```python
from hybrid_rag_eval import (
    SQLiteFTS5Index,
    build_demo_dataset,
    export_pareto_frontier,
    grid_search_hybrid,
    pareto_points_from_grid,
)

docs, queries = build_demo_dataset()

with SQLiteFTS5Index("corpus_fts5.sqlite") as fts:
    fts.index_documents(docs, replace=True)
    hits = fts.search("HTTP 429 quota backoff", top_k=5)

grid = grid_search_hybrid(
    documents=docs,
    queries=queries,
    rrf_ks=(10, 30, 60),
    bm25_k1s=(0.9, 1.5),
    bm25_bs=(0.5, 0.75),
)
pareto_json = export_pareto_frontier(
    pareto_points_from_grid(grid),
    output_path="pareto.json",
    fmt="json",
)
```

## Example Output (`--demo`)

```json
{
  "config": {
    "rrf_k": 60,
    "bm25_weight": 1.0,
    "dense_weight": 1.0,
    "recall_ks": [1, 3, 5, 10]
  },
  "summary": {
    "bm25": {
      "mean_recall_at_k": {"1": 0.541667, "3": 1.0, "5": 1.0, "10": 1.0},
      "mean_mrr": 1.0,
      "mean_ndcg_at_10": 0.935509
    },
    "dense": {
      "mean_recall_at_k": {"1": 0.541667, "3": 1.0, "5": 1.0, "10": 1.0},
      "mean_mrr": 1.0,
      "mean_ndcg_at_10": 1.0
    },
    "hybrid_rrf": {
      "mean_recall_at_k": {"1": 0.541667, "3": 1.0, "5": 1.0, "10": 1.0},
      "mean_mrr": 1.0,
      "mean_ndcg_at_10": 0.956418
    }
  }
}
```
