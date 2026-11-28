"""BM25 + dense-vector reciprocal-rank fusion engine with IR evaluation metrics."""

from .core import (
    BM25Index,
    BenchmarkSummary,
    DenseIndex,
    Document,
    EvaluationReport,
    HybridRetriever,
    QueryCase,
    QueryMetrics,
    RankedHit,
    build_demo_dataset,
    cosine_similarity,
    evaluate_method,
    ndcg_at_k,
    recall_at_k,
    reciprocal_rank,
    reciprocal_rank_fusion,
    run_benchmark,
    tokenize,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "BM25Index",
    "BenchmarkSummary",
    "DenseIndex",
    "Document",
    "EvaluationReport",
    "HybridRetriever",
    "QueryCase",
    "QueryMetrics",
    "RankedHit",
    "build_demo_dataset",
    "cosine_similarity",
    "evaluate_method",
    "ndcg_at_k",
    "recall_at_k",
    "reciprocal_rank",
    "reciprocal_rank_fusion",
    "run_benchmark",
    "tokenize",
]
