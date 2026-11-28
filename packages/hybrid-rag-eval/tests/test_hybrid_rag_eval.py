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
    ParetoPoint,
    QueryCase,
    SQLiteFTS5Index,
    build_demo_dataset,
    compute_latency_ndcg_pareto,
    cosine_similarity,
    export_pareto_frontier,
    grid_search_hybrid,
    ndcg_at_k,
    pareto_points_from_grid,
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


def test_sqlite_fts5_disk_persistence_and_adversarial_queries(tmp_path: Path) -> None:
    db_file = tmp_path / "corpus_fts5.sqlite"
    docs, _ = build_demo_dataset()

    with SQLiteFTS5Index(db_file) as idx:
        assert idx.index_documents(docs) == len(docs)
        assert idx.count() == len(docs)

        with pytest.raises(ValueError, match="already in index"):
            idx.index_documents([docs[0]], replace=False)

        updated = Document(
            doc_id="doc_err429",
            text="HTTP 429 gateway quota exceeded retry backoff exponential jitter",
            embedding=docs[2].embedding,
            metadata={"source": "runbook"},
        )
        idx.upsert_document(updated)
        assert idx.count() == len(docs)
        assert "exponential" in (idx.get_document_text("doc_err429") or "")

    # Reopen from disk to verify persistence across connections.
    with SQLiteFTS5Index(db_file) as reopened:
        assert reopened.count() == len(docs)
        hits_or = reopened.search("HTTP 429 exponential jitter", top_k=3, match_mode="or")
        assert hits_or[0].doc_id == "doc_err429"
        assert hits_or[0].score > 0.0

        hits_and = reopened.search("HTTP 429 nonexistenttokenxyz", match_mode="and")
        assert hits_and == []

        # Adversarial FTS5 operator / SQL injection / empty queries must never crash.
        for hostile in (
            "'; DROP TABLE docs_fts; --",
            'NEAR/2 "unclosed OR NOT * : ()',
            "   !!! ??? ---   ",
            "",
        ):
            result = reopened.search(hostile, top_k=5)
            assert isinstance(result, list)

        assert reopened.count() == len(docs)
        assert reopened.delete_document("doc_wal") is True
        assert reopened.delete_document("doc_wal") is False
        assert reopened.count() == len(docs) - 1


def test_grid_search_hybrid_rrf_and_bm25_tuning() -> None:
    docs, queries = build_demo_dataset()
    result = grid_search_hybrid(
        documents=docs,
        queries=queries,
        rrf_ks=(10, 60),
        bm25_k1s=(0.9, 1.5),
        bm25_bs=(0.5, 0.75),
        recall_ks=(1, 3, 5),
        objective="ndcg_at_10",
    )
    assert len(result.trials) == 8
    assert result.objective == "ndcg_at_10"
    max_ndcg = max(t.mean_ndcg_at_10 for t in result.trials)
    assert math.isclose(result.best.mean_ndcg_at_10, max_ndcg, rel_tol=1e-9)
    assert all(t.mean_latency_ms >= 0.0 and t.p95_latency_ms >= 0.0 for t in result.trials)

    serialized = json.loads(json.dumps(result.to_dict()))
    assert serialized["num_trials"] == 8
    assert "best" in serialized

    with pytest.raises(ValueError, match="Unsupported objective"):
        grid_search_hybrid(docs, queries, objective="invalid_metric")
    with pytest.raises(ValueError, match="rrf_ks must be > 0"):
        grid_search_hybrid(docs, queries, rrf_ks=(0,))
    with pytest.raises(ValueError, match="bm25_bs must be in"):
        grid_search_hybrid(docs, queries, bm25_bs=(1.5,))


def test_latency_ndcg_pareto_frontier_and_exporter(tmp_path: Path) -> None:
    points = [
        ParetoPoint("fast_low", mean_latency_ms=1.0, mean_ndcg_at_10=0.70, mean_mrr=0.75),
        ParetoPoint("dominated", mean_latency_ms=2.0, mean_ndcg_at_10=0.68, mean_mrr=0.70),
        ParetoPoint("balanced", mean_latency_ms=2.0, mean_ndcg_at_10=0.85, mean_mrr=0.88),
        ParetoPoint("slow_best", mean_latency_ms=4.0, mean_ndcg_at_10=0.95, mean_mrr=0.96),
        ParetoPoint("slow_worse", mean_latency_ms=5.0, mean_ndcg_at_10=0.90, mean_mrr=0.91),
    ]
    frontier = compute_latency_ndcg_pareto(points)
    assert [p.label for p in frontier] == ["fast_low", "balanced", "slow_best"]
    assert all(p.is_pareto_optimal for p in frontier)
    assert compute_latency_ndcg_pareto([]) == []

    json_out = tmp_path / "pareto.json"
    rendered_json = export_pareto_frontier(points, output_path=json_out, fmt="json")
    payload = json.loads(rendered_json)
    assert json_out.exists()
    assert payload["num_total"] == 5
    assert payload["num_frontier"] == 3
    assert payload["dominated_count"] == 2

    csv_out = tmp_path / "pareto.csv"
    rendered_csv = export_pareto_frontier(points, output_path=csv_out, fmt="csv")
    assert csv_out.exists()
    lines = rendered_csv.strip().splitlines()
    assert lines[0].startswith("label,mean_latency_ms,mean_ndcg_at_10")
    assert len(lines) == 6

    docs, queries = build_demo_dataset()
    grid = grid_search_hybrid(docs, queries, rrf_ks=(20, 60), bm25_k1s=(1.2,), bm25_bs=(0.75,))
    grid_pareto = compute_latency_ndcg_pareto(pareto_points_from_grid(grid))
    assert len(grid_pareto) >= 1

    with pytest.raises(ValueError, match="Unsupported export format"):
        export_pareto_frontier(points, fmt="xml")


def test_cli_bench_scale_benchmark_receipts(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["--bench", "--bench-docs", "120", "--bench-queries", "8"])
    assert exit_code == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["benchmark"] == "hybrid_rag_eval_scale"
    assert receipt["throughput"]["fts5_docs_indexed"] == 120
    assert receipt["grid_search"]["num_trials"] == 8
    assert receipt["grid_search"]["pareto_frontier_size"] >= 1
    assert receipt["timings_ms"]["total_ms"] > 0.0

    bad_exit = main(["--bench", "--bench-docs", "1"])
    assert bad_exit == 1
    err_payload = json.loads(capsys.readouterr().err)
    assert "error" in err_payload
