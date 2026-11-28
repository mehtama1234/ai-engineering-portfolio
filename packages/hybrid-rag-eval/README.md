# hybrid-rag-eval

Standalone, zero-dependency Python package implementing an Okapi BM25 lexical index, an exact cosine-similarity dense vector index, weighted Reciprocal Rank Fusion (RRF), and offline information-retrieval evaluation (`Recall@k`, `MRR`, and graded `nDCG@10`).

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

## Example Output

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
