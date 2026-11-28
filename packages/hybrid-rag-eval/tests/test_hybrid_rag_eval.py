"""Unit and CLI tests for hybrid_rag_eval."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from hybrid_rag_eval import (
    BM25Index,
    DenseIndex,
    Document,
    HybridRetriever,
    QueryCase,
    build_demo_dataset,
    cosine_similarity,
    ndcg_at_k,
    recall_at_k,
    reciprocal_rank,
    reciprocal_rank_fusion,
    run_benchmark,
)
from hybrid_rag_eval.cli import main


def test_bm25_and_dense_retrieval_ranking() -> None:
    docs = [
        Document("d1", "bm25 sparse keyword search ranking", (1.0, 0.0)),
        Document("d2", "dense neural vector embeddings cosine", (0.0, 1.0)),
        Document("d3", "hybrid bm25 and dense vector fusion", (0.7, 0.7)),
    ]
    bm25 = BM25Index(docs)
    bm25_hits = bm25.search("bm25 sparse keyword")
    assert bm25_hits[0].doc_id == "d1"
    assert bm25_hits[0].score > bm25_hits[1].score

    dense = DenseIndex(docs)
    dense_hits = dense.search((0.0, 1.0))
    assert dense_hits[0].doc_id == "d2"
    assert math.isclose(dense_hits[0].score, 1.0, rel_tol=1e-6)


def test_reciprocal_rank_fusion_combines_complementary_signals() -> None:
    docs = [
        Document("d_lex", "exact error code e429 retry policy", (0.0, 1.0)),
        Document("d_sem", "rate limiting throttling strategy", (1.0, 0.0)),
        Document("d_both", "e429 rate limiting retry policy", (0.95, 0.31)),
    ]
    retriever = HybridRetriever(docs)
    hybrid = retriever.search_hybrid(
        query_text="e429 retry policy",
        query_embedding=(1.0, 0.0),
        rrf_k=60,
    )
    assert hybrid[0].doc_id == "d_both"
    assert hybrid[0].bm25_rank is not None
    assert hybrid[0].dense_rank is not None
    expected_score = (1.0 / (60 + hybrid[0].bm25_rank)) + (
        1.0 / (60 + hybrid[0].dense_rank)
    )
    assert math.isclose(hybrid[0].score, expected_score, rel_tol=1e-9)


def test_ir_metrics_exact_values() -> None:
    relevance = {"d1": 3.0, "d2": 1.0, "d3": 0.0}
    ranked = ["d3", "d2", "d1"]

    assert math.isclose(recall_at_k(ranked, relevance, k=1), 0.0)
    assert math.isclose(recall_at_k(ranked, relevance, k=2), 0.5)
    assert math.isclose(recall_at_k(ranked, relevance, k=3), 1.0)
    assert math.isclose(reciprocal_rank(ranked, relevance), 0.5)

    # DCG: 0 + (2^1 - 1)/log2(3) + (2^3 - 1)/log2(4)
    dcg = (1.0 / math.log2(3.0)) + (7.0 / math.log2(4.0))
    # IDCG: (2^3 - 1)/log2(2) + (2^1 - 1)/log2(3)
    idcg = (7.0 / math.log2(2.0)) + (1.0 / math.log2(3.0))
    assert math.isclose(ndcg_at_k(ranked, relevance, k=10), dcg / idcg, rel_tol=1e-9)


def test_edge_cases_and_validation() -> None:
    assert cosine_similarity((0.0, 0.0), (1.0, 2.0)) == 0.0
    assert recall_at_k(["d1"], {}, k=5) == 0.0
    assert reciprocal_rank(["d1"], {}) == 0.0
    assert ndcg_at_k(["d1"], {}, k=10) == 0.0

    with pytest.raises(ValueError, match="dimension mismatch"):
        cosine_similarity((1.0, 2.0), (1.0,))

    with pytest.raises(ValueError, match="Duplicate doc_id"):
        BM25Index([Document("d1", "a", (1.0,)), Document("d1", "b", (1.0,))])

    with pytest.raises(ValueError, match="rrf_k must be > 0"):
        reciprocal_rank_fusion([], [], rrf_k=0)

    with pytest.raises(ValueError, match="at least one fusion weight"):
        reciprocal_rank_fusion([], [], bm25_weight=0.0, dense_weight=0.0)


def test_demo_benchmark_and_cli_json_output(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    docs, queries = build_demo_dataset()
    summary = run_benchmark(docs, queries)
    assert set(summary.reports.keys()) == {"bm25", "dense", "hybrid_rrf"}
    assert summary.reports["hybrid_rrf"].mean_mrr >= 0.9
    assert summary.reports["hybrid_rrf"].mean_ndcg_at_10 >= 0.9

    exit_code = main(["--demo", "--recall-ks", "1,3,5"])
    assert exit_code == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["config"]["recall_ks"] == [1, 3, 5]
    assert "hybrid_rrf" in payload["summary"]

    input_file = tmp_path / "custom.json"
    input_file.write_text(
        json.dumps(
            {
                "documents": [d.to_dict() for d in docs[:3]],
                "queries": [queries[0].to_dict()],
            }
        ),
        encoding="utf-8",
    )
    exit_code_custom = main(["--input", str(input_file), "--rrf-k", "30"])
    assert exit_code_custom == 0
    custom_payload = json.loads(capsys.readouterr().out)
    assert custom_payload["config"]["rrf_k"] == 30
    assert custom_payload["reports"]["hybrid_rrf"]["num_documents"] == 3
