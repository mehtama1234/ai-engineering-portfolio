"""Production extensions: SQLite FTS5 disk-backed index, RRF/BM25 grid search,
latency-vs-nDCG Pareto frontier exporter, and deterministic scale benchmark.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
import io
import json
import math
from pathlib import Path
import random
import sqlite3
import tempfile
import time
from typing import Any, Sequence

from .core import (
    BM25Index,
    DenseIndex,
    Document,
    HybridRetriever,
    QueryCase,
    RankedHit,
    ndcg_at_k,
    recall_at_k,
    reciprocal_rank,
    reciprocal_rank_fusion,
    tokenize,
)


def _percentile(values: Sequence[float], pct: float) -> float:
    """Compute linear-interpolated percentile in [0, 100] over non-empty values."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    pos = (pct / 100.0) * (len(ordered) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return ordered[lo]
    frac = pos - lo
    return ordered[lo] + frac * (ordered[hi] - ordered[lo])


class SQLiteFTS5Index:
    """Disk-backed (or in-memory) SQLite FTS5 inverted index with BM25 ranking."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._init_schema()

    def _init_schema(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS docs_meta (
                    doc_id TEXT PRIMARY KEY,
                    text TEXT NOT NULL,
                    metadata_json TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(
                    doc_id UNINDEXED,
                    text,
                    tokenize='unicode61'
                )
                """
            )

    def __enter__(self) -> SQLiteFTS5Index:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None  # type: ignore[assignment]

    def _ensure_open(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("SQLiteFTS5Index connection is closed")
        return self._conn

    def count(self) -> int:
        """Return total number of indexed documents."""
        conn = self._ensure_open()
        row = conn.execute("SELECT COUNT(*) FROM docs_meta").fetchone()
        return int(row[0]) if row is not None else 0

    def clear(self) -> None:
        """Remove all indexed documents from disk and FTS5 tables."""
        conn = self._ensure_open()
        with conn:
            conn.execute("DELETE FROM docs_meta")
            conn.execute("DELETE FROM docs_fts")

    def index_documents(
        self,
        documents: Sequence[Document],
        replace: bool = False,
    ) -> int:
        """Bulk-index documents in a single SQLite transaction.

        Args:
            documents: Sequence of Document objects to index.
            replace: If True, overwrite existing documents with matching doc_id.
                If False, raise ValueError on duplicate doc_id.

        Returns:
            Number of indexed documents.
        """
        conn = self._ensure_open()
        if not documents:
            return 0

        seen: set[str] = set()
        for doc in documents:
            if doc.doc_id in seen:
                raise ValueError(f"Duplicate doc_id in batch: {doc.doc_id!r}")
            seen.add(doc.doc_id)

        with conn:
            if not replace:
                placeholders = ",".join("?" for _ in seen)
                existing = conn.execute(
                    f"SELECT doc_id FROM docs_meta WHERE doc_id IN ({placeholders})",
                    tuple(seen),
                ).fetchone()
                if existing is not None:
                    raise ValueError(
                        f"Duplicate doc_id already in index: {existing[0]!r}"
                    )
            else:
                conn.executemany(
                    "DELETE FROM docs_fts WHERE doc_id = ?",
                    [(doc.doc_id,) for doc in documents],
                )
                conn.executemany(
                    "DELETE FROM docs_meta WHERE doc_id = ?",
                    [(doc.doc_id,) for doc in documents],
                )

            conn.executemany(
                "INSERT INTO docs_meta(doc_id, text, metadata_json) VALUES (?, ?, ?)",
                [
                    (doc.doc_id, doc.text, json.dumps(doc.metadata, sort_keys=True))
                    for doc in documents
                ],
            )
            conn.executemany(
                "INSERT INTO docs_fts(doc_id, text) VALUES (?, ?)",
                [(doc.doc_id, doc.text) for doc in documents],
            )
        return len(documents)

    def upsert_document(self, document: Document) -> None:
        """Insert or replace a single document in the FTS5 index."""
        self.index_documents([document], replace=True)

    def delete_document(self, doc_id: str) -> bool:
        """Delete a document by doc_id. Returns True if a row was deleted."""
        conn = self._ensure_open()
        with conn:
            cur = conn.execute("DELETE FROM docs_meta WHERE doc_id = ?", (doc_id,))
            conn.execute("DELETE FROM docs_fts WHERE doc_id = ?", (doc_id,))
        return cur.rowcount > 0

    def get_document_text(self, doc_id: str) -> str | None:
        """Fetch raw stored text for a doc_id, or None if absent."""
        conn = self._ensure_open()
        row = conn.execute(
            "SELECT text FROM docs_meta WHERE doc_id = ?", (doc_id,)
        ).fetchone()
        return str(row[0]) if row is not None else None

    @staticmethod
    def _build_fts_query(query_text: str, match_mode: str = "or") -> str:
        """Sanitize arbitrary text into a safe FTS5 MATCH expression."""
        if match_mode not in {"or", "and"}:
            raise ValueError(f"match_mode must be 'or' or 'and', got {match_mode!r}")
        tokens = tokenize(query_text)
        if not tokens:
            return ""
        # Deduplicate while preserving order; quote each token to neutralize FTS5 keywords.
        unique_tokens = list(dict.fromkeys(tokens))
        joiner = " OR " if match_mode == "or" else " AND "
        return joiner.join(f'"{tok}"' for tok in unique_tokens)

    def search(
        self,
        query_text: str,
        top_k: int | None = None,
        match_mode: str = "or",
    ) -> list[RankedHit]:
        """Search the FTS5 inverted index using SQLite native BM25 ranking."""
        conn = self._ensure_open()
        if top_k is not None and top_k < 1:
            raise ValueError("top_k must be >= 1")

        fts_expr = self._build_fts_query(query_text, match_mode=match_mode)
        if not fts_expr:
            return []

        sql = """
            SELECT doc_id, -bm25(docs_fts) AS score
            FROM docs_fts
            WHERE docs_fts MATCH ?
            ORDER BY bm25(docs_fts) ASC, doc_id ASC
        """
        params: list[Any] = [fts_expr]
        if top_k is not None:
            sql += " LIMIT ?"
            params.append(int(top_k))

        rows = conn.execute(sql, params).fetchall()
        return [
            RankedHit(
                doc_id=str(doc_id),
                rank=idx,
                score=float(score),
                bm25_score=float(score),
                bm25_rank=idx,
            )
            for idx, (doc_id, score) in enumerate(rows, start=1)
        ]


@dataclass(frozen=True)
class GridSearchPoint:
    """Evaluation metrics and latency profile for one (rrf_k, k1, b) configuration."""

    rrf_k: int
    bm25_k1: float
    bm25_b: float
    bm25_weight: float
    dense_weight: float
    mean_ndcg_at_10: float
    mean_mrr: float
    mean_recall_at_k: dict[int, float]
    mean_latency_ms: float
    p95_latency_ms: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "rrf_k": self.rrf_k,
            "bm25_k1": self.bm25_k1,
            "bm25_b": self.bm25_b,
            "bm25_weight": self.bm25_weight,
            "dense_weight": self.dense_weight,
            "mean_ndcg_at_10": round(self.mean_ndcg_at_10, 6),
            "mean_mrr": round(self.mean_mrr, 6),
            "mean_recall_at_k": {
                str(k): round(v, 6) for k, v in sorted(self.mean_recall_at_k.items())
            },
            "mean_latency_ms": round(self.mean_latency_ms, 6),
            "p95_latency_ms": round(self.p95_latency_ms, 6),
        }


@dataclass(frozen=True)
class GridSearchResult:
    """Aggregated grid-search tuning output over RRF k and BM25 (k1, b)."""

    objective: str
    best: GridSearchPoint
    trials: list[GridSearchPoint]

    def to_dict(self) -> dict[str, Any]:
        return {
            "objective": self.objective,
            "num_trials": len(self.trials),
            "best": self.best.to_dict(),
            "trials": [trial.to_dict() for trial in self.trials],
        }


def grid_search_hybrid(
    documents: Sequence[Document],
    queries: Sequence[QueryCase],
    rrf_ks: Sequence[int] = (10, 30, 60, 100),
    bm25_k1s: Sequence[float] = (0.9, 1.2, 1.5, 2.0),
    bm25_bs: Sequence[float] = (0.3, 0.5, 0.75, 0.9),
    bm25_weight: float = 1.0,
    dense_weight: float = 1.0,
    recall_ks: Sequence[int] = (1, 3, 5, 10),
    objective: str = "ndcg_at_10",
    candidate_k: int | None = None,
) -> GridSearchResult:
    """Grid-search over RRF smoothing constant k and BM25 (k1, b) parameters.

    Reuses precomputed dense rankings across the grid while measuring per-query
    end-to-end hybrid latency (BM25 + dense + RRF fusion).
    """
    if not documents:
        raise ValueError("documents must not be empty")
    if not queries:
        raise ValueError("queries must not be empty")
    if not rrf_ks or not bm25_k1s or not bm25_bs:
        raise ValueError("rrf_ks, bm25_k1s, and bm25_bs must all be non-empty")
    if objective not in {"ndcg_at_10", "mrr"}:
        raise ValueError(f"Unsupported objective: {objective!r}")
    if bm25_weight < 0.0 or dense_weight < 0.0 or (bm25_weight == 0.0 and dense_weight == 0.0):
        raise ValueError("fusion weights must be non-negative and not both zero")

    cleaned_rrf_ks = [int(k) for k in rrf_ks]
    if any(k <= 0 for k in cleaned_rrf_ks):
        raise ValueError("all rrf_ks must be > 0")
    cleaned_k1s = [float(k1) for k1 in bm25_k1s]
    if any(k1 < 0.0 for k1 in cleaned_k1s):
        raise ValueError("all bm25_k1s must be >= 0.0")
    cleaned_bs = [float(b) for b in bm25_bs]
    if any(not (0.0 <= b <= 1.0) for b in cleaned_bs):
        raise ValueError("all bm25_bs must be in [0.0, 1.0]")

    ks = sorted({int(k) for k in recall_ks})
    if not ks or ks[0] < 1:
        raise ValueError("recall_ks must contain positive integers")
    eval_depth = max(max(ks), 10)

    dense_index = DenseIndex(documents)
    dense_cache: list[tuple[list[RankedHit], float]] = []
    for query in queries:
        t0 = time.perf_counter()
        d_hits = dense_index.search(query.embedding, top_k=candidate_k)
        dense_ms = (time.perf_counter() - t0) * 1000.0
        dense_cache.append((d_hits, dense_ms))

    trials: list[GridSearchPoint] = []
    n_queries = len(queries)

    for k1 in cleaned_k1s:
        for b in cleaned_bs:
            bm25_index = BM25Index(documents, k1=k1, b=b)
            bm25_cache: list[tuple[list[RankedHit], float]] = []
            for query in queries:
                t0 = time.perf_counter()
                b_hits = bm25_index.search(query.text, top_k=candidate_k)
                bm25_ms = (time.perf_counter() - t0) * 1000.0
                bm25_cache.append((b_hits, bm25_ms))

            for rrf_k in cleaned_rrf_ks:
                recall_sums: dict[int, float] = {k: 0.0 for k in ks}
                mrr_sum = 0.0
                ndcg_sum = 0.0
                latencies_ms: list[float] = []

                for idx, query in enumerate(queries):
                    b_hits, bm25_ms = bm25_cache[idx]
                    d_hits, dense_ms = dense_cache[idx]

                    t0 = time.perf_counter()
                    fused = reciprocal_rank_fusion(
                        bm25_hits=b_hits,
                        dense_hits=d_hits,
                        rrf_k=rrf_k,
                        bm25_weight=bm25_weight,
                        dense_weight=dense_weight,
                        top_k=eval_depth,
                    )
                    rrf_ms = (time.perf_counter() - t0) * 1000.0
                    latencies_ms.append(bm25_ms + dense_ms + rrf_ms)

                    ranked_ids = [hit.doc_id for hit in fused]
                    for k in ks:
                        recall_sums[k] += recall_at_k(ranked_ids, query.relevance, k)
                    mrr_sum += reciprocal_rank(ranked_ids, query.relevance)
                    ndcg_sum += ndcg_at_k(ranked_ids, query.relevance, k=10)

                trials.append(
                    GridSearchPoint(
                        rrf_k=rrf_k,
                        bm25_k1=k1,
                        bm25_b=b,
                        bm25_weight=bm25_weight,
                        dense_weight=dense_weight,
                        mean_ndcg_at_10=ndcg_sum / n_queries,
                        mean_mrr=mrr_sum / n_queries,
                        mean_recall_at_k={k: recall_sums[k] / n_queries for k in ks},
                        mean_latency_ms=sum(latencies_ms) / n_queries,
                        p95_latency_ms=_percentile(latencies_ms, 95.0),
                    )
                )

    def _sort_key(pt: GridSearchPoint) -> tuple[Any, ...]:
        primary = pt.mean_ndcg_at_10 if objective == "ndcg_at_10" else pt.mean_mrr
        secondary = pt.mean_mrr if objective == "ndcg_at_10" else pt.mean_ndcg_at_10
        return (
            -round(primary, 9),
            -round(secondary, 9),
            round(pt.mean_latency_ms, 9),
            pt.rrf_k,
            pt.bm25_k1,
            pt.bm25_b,
        )

    best = min(trials, key=_sort_key)
    return GridSearchResult(objective=objective, best=best, trials=trials)


@dataclass(frozen=True)
class ParetoPoint:
    """Single operating point on a latency-vs-nDCG tradeoff plane."""

    label: str
    mean_latency_ms: float
    mean_ndcg_at_10: float
    mean_mrr: float = 0.0
    config: dict[str, Any] | None = None
    is_pareto_optimal: bool = False

    def __post_init__(self) -> None:
        if self.mean_latency_ms < 0.0:
            raise ValueError("mean_latency_ms must be non-negative")
        if not (0.0 <= self.mean_ndcg_at_10 <= 1.0):
            raise ValueError("mean_ndcg_at_10 must be in [0.0, 1.0]")

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "mean_latency_ms": round(self.mean_latency_ms, 6),
            "mean_ndcg_at_10": round(self.mean_ndcg_at_10, 6),
            "mean_mrr": round(self.mean_mrr, 6),
            "config": dict(self.config) if self.config is not None else {},
            "is_pareto_optimal": self.is_pareto_optimal,
        }


def pareto_points_from_grid(grid_result: GridSearchResult) -> list[ParetoPoint]:
    """Convert grid-search trials into ParetoPoint records."""
    return [
        ParetoPoint(
            label=f"rrf{t.rrf_k}_k1={t.bm25_k1}_b={t.bm25_b}",
            mean_latency_ms=t.mean_latency_ms,
            mean_ndcg_at_10=t.mean_ndcg_at_10,
            mean_mrr=t.mean_mrr,
            config={
                "rrf_k": t.rrf_k,
                "bm25_k1": t.bm25_k1,
                "bm25_b": t.bm25_b,
                "bm25_weight": t.bm25_weight,
                "dense_weight": t.dense_weight,
            },
        )
        for t in grid_result.trials
    ]


def compute_latency_ndcg_pareto(
    points: Sequence[ParetoPoint],
) -> list[ParetoPoint]:
    """Compute the exact Pareto frontier minimizing latency and maximizing nDCG@10.

    Returns non-dominated points ordered by ascending mean_latency_ms.
    """
    if not points:
        return []

    ordered = sorted(
        points,
        key=lambda p: (p.mean_latency_ms, -p.mean_ndcg_at_10, p.label),
    )
    frontier: list[ParetoPoint] = []
    best_ndcg = -1.0
    eps = 1e-12

    for idx, pt in enumerate(ordered):
        # Check if any point with equal latency has strictly higher nDCG (already ordered first).
        if pt.mean_ndcg_at_10 > best_ndcg + eps:
            best_ndcg = pt.mean_ndcg_at_10
            frontier.append(
                ParetoPoint(
                    label=pt.label,
                    mean_latency_ms=pt.mean_latency_ms,
                    mean_ndcg_at_10=pt.mean_ndcg_at_10,
                    mean_mrr=pt.mean_mrr,
                    config=dict(pt.config) if pt.config is not None else {},
                    is_pareto_optimal=True,
                )
            )
        elif (
            frontier
            and abs(pt.mean_latency_ms - frontier[-1].mean_latency_ms) <= eps
            and abs(pt.mean_ndcg_at_10 - frontier[-1].mean_ndcg_at_10) <= eps
        ):
            # Identical (latency, nDCG) coordinates are mutually non-dominated.
            frontier.append(
                ParetoPoint(
                    label=pt.label,
                    mean_latency_ms=pt.mean_latency_ms,
                    mean_ndcg_at_10=pt.mean_ndcg_at_10,
                    mean_mrr=pt.mean_mrr,
                    config=dict(pt.config) if pt.config is not None else {},
                    is_pareto_optimal=True,
                )
            )
    return frontier


def export_pareto_frontier(
    points: Sequence[ParetoPoint],
    output_path: str | Path | None = None,
    fmt: str = "json",
) -> str:
    """Export latency-vs-nDCG Pareto frontier as JSON or CSV (and optionally to disk)."""
    if fmt not in {"json", "csv"}:
        raise ValueError(f"Unsupported export format: {fmt!r}; expected 'json' or 'csv'")

    frontier = compute_latency_ndcg_pareto(points)
    frontier_keys = {
        (p.label, p.mean_latency_ms, p.mean_ndcg_at_10) for p in frontier
    }
    annotated_all = [
        ParetoPoint(
            label=p.label,
            mean_latency_ms=p.mean_latency_ms,
            mean_ndcg_at_10=p.mean_ndcg_at_10,
            mean_mrr=p.mean_mrr,
            config=dict(p.config) if p.config is not None else {},
            is_pareto_optimal=(
                (p.label, p.mean_latency_ms, p.mean_ndcg_at_10) in frontier_keys
            ),
        )
        for p in points
    ]

    if fmt == "json":
        payload = {
            "num_total": len(annotated_all),
            "num_frontier": len(frontier),
            "dominated_count": len(annotated_all) - len(frontier),
            "frontier": [p.to_dict() for p in frontier],
            "points": [p.to_dict() for p in annotated_all],
        }
        rendered = json.dumps(payload, indent=2)
    else:
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(
            [
                "label",
                "mean_latency_ms",
                "mean_ndcg_at_10",
                "mean_mrr",
                "is_pareto_optimal",
                "config_json",
            ]
        )
        for p in annotated_all:
            writer.writerow(
                [
                    p.label,
                    round(p.mean_latency_ms, 6),
                    round(p.mean_ndcg_at_10, 6),
                    round(p.mean_mrr, 6),
                    str(p.is_pareto_optimal).lower(),
                    json.dumps(p.config or {}, sort_keys=True),
                ]
            )
        rendered = buf.getvalue()

    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(rendered, encoding="utf-8")

    return rendered


def _generate_synthetic_corpus(
    num_docs: int,
    num_queries: int,
    dim: int,
    seed: int,
) -> tuple[list[Document], list[QueryCase]]:
    """Build a deterministic synthetic corpus with topic clusters for benchmarking."""
    rng = random.Random(seed)
    topics = [
        ("retrieval", ["bm25", "fts5", "inverted", "ranking", "rrf", "ndcg", "recall"]),
        ("storage", ["sqlite", "wal", "btree", "checkpoint", "durability", "page"]),
        ("vectors", ["cosine", "hnsw", "embedding", "ann", "centroid", "quantize"]),
        ("systems", ["latency", "p95", "throughput", "batch", "cache", "shard"]),
        ("security", ["mtls", "token", "rotation", "policy", "audit", "quota"]),
        ("consensus", ["raft", "leader", "quorum", "snapshot", "heartbeat", "log"]),
    ]
    num_topics = len(topics)

    # Create deterministic unit-ish topic centroids in dim-dimensional space.
    centroids: list[list[float]] = []
    for t_idx in range(num_topics):
        vec = [0.05] * dim
        for d in range(dim):
            if d % num_topics == t_idx:
                vec[d] = 0.95
        centroids.append(vec)

    documents: list[Document] = []
    topic_docs: dict[int, list[str]] = {i: [] for i in range(num_topics)}
    for i in range(num_docs):
        t_idx = i % num_topics
        topic_name, vocab = topics[t_idx]
        chosen = rng.sample(vocab, k=min(4, len(vocab)))
        text = f"{topic_name} doc{i} " + " ".join(chosen) + f" cluster{t_idx}"
        emb = tuple(
            round(centroids[t_idx][d] + rng.uniform(-0.08, 0.08), 4)
            for d in range(dim)
        )
        doc_id = f"doc_{i:04d}"
        documents.append(Document(doc_id=doc_id, text=text, embedding=emb))
        topic_docs[t_idx].append(doc_id)

    queries: list[QueryCase] = []
    for q_idx in range(num_queries):
        t_idx = q_idx % num_topics
        topic_name, vocab = topics[t_idx]
        chosen = rng.sample(vocab, k=min(3, len(vocab)))
        q_text = f"{topic_name} " + " ".join(chosen)
        q_emb = tuple(
            round(centroids[t_idx][d] + rng.uniform(-0.04, 0.04), 4)
            for d in range(dim)
        )
        candidates = topic_docs[t_idx]
        rel: dict[str, float] = {}
        if candidates:
            rel[candidates[0]] = 3.0
        if len(candidates) > 1:
            rel[candidates[1]] = 2.0
        if len(candidates) > 2:
            rel[candidates[2]] = 1.0
        queries.append(
            QueryCase(
                query_id=f"q_{q_idx:03d}",
                text=q_text,
                embedding=q_emb,
                relevance=rel,
            )
        )

    return documents, queries


def run_scale_benchmark(
    num_docs: int = 180,
    num_queries: int = 12,
    dim: int = 12,
    seed: int = 42,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run a fast, deterministic scale benchmark covering FTS5, grid search, and Pareto export."""
    if num_docs < 3:
        raise ValueError("num_docs must be >= 3")
    if num_queries < 1:
        raise ValueError("num_queries must be >= 1")
    if dim < 2:
        raise ValueError("dim must be >= 2")

    t_total_start = time.perf_counter()
    documents, queries = _generate_synthetic_corpus(num_docs, num_queries, dim, seed)

    # 1. Benchmark in-memory BM25 build
    t0 = time.perf_counter()
    bm25_idx = BM25Index(documents)
    bm25_index_ms = (time.perf_counter() - t0) * 1000.0
    _ = bm25_idx.search(queries[0].text, top_k=10)

    # 2. Benchmark disk-backed SQLite FTS5 index build + queries
    fts5_query_latencies: list[float] = []
    fts5_hits_total = 0
    with tempfile.TemporaryDirectory() as tmpdir:
        target_db = Path(db_path) if db_path is not None else Path(tmpdir) / "bench_fts5.sqlite"
        with SQLiteFTS5Index(target_db) as fts:
            t0 = time.perf_counter()
            indexed_count = fts.index_documents(documents, replace=True)
            fts5_index_ms = (time.perf_counter() - t0) * 1000.0

            for q in queries:
                qt0 = time.perf_counter()
                hits = fts.search(q.text, top_k=10)
                fts5_query_latencies.append((time.perf_counter() - qt0) * 1000.0)
                fts5_hits_total += len(hits)

    # 3. Benchmark grid search over RRF k and BM25 (k1, b) + Pareto frontier
    t0 = time.perf_counter()
    grid = grid_search_hybrid(
        documents=documents,
        queries=queries,
        rrf_ks=(20, 60),
        bm25_k1s=(1.2, 1.5),
        bm25_bs=(0.5, 0.75),
        recall_ks=(1, 5, 10),
        candidate_k=20,
    )
    grid_search_ms = (time.perf_counter() - t0) * 1000.0

    pareto_points = pareto_points_from_grid(grid)
    frontier = compute_latency_ndcg_pareto(pareto_points)

    total_ms = (time.perf_counter() - t_total_start) * 1000.0
    mean_fts5_q_ms = sum(fts5_query_latencies) / len(fts5_query_latencies)
    p95_fts5_q_ms = _percentile(fts5_query_latencies, 95.0)
    fts5_qps = (1000.0 / mean_fts5_q_ms) if mean_fts5_q_ms > 0.0 else 0.0
    docs_per_sec = (
        (indexed_count / (fts5_index_ms / 1000.0)) if fts5_index_ms > 0.0 else 0.0
    )

    return {
        "benchmark": "hybrid_rag_eval_scale",
        "config": {
            "num_docs": num_docs,
            "num_queries": num_queries,
            "dim": dim,
            "seed": seed,
        },
        "timings_ms": {
            "total_ms": round(total_ms, 3),
            "bm25_index_ms": round(bm25_index_ms, 3),
            "fts5_index_ms": round(fts5_index_ms, 3),
            "fts5_query_mean_ms": round(mean_fts5_q_ms, 4),
            "fts5_query_p95_ms": round(p95_fts5_q_ms, 4),
            "grid_search_ms": round(grid_search_ms, 3),
        },
        "throughput": {
            "fts5_docs_indexed": indexed_count,
            "fts5_docs_per_sec": round(docs_per_sec, 1),
            "fts5_qps": round(fts5_qps, 1),
            "fts5_total_hits": fts5_hits_total,
        },
        "grid_search": {
            "num_trials": len(grid.trials),
            "best": grid.best.to_dict(),
            "pareto_frontier_size": len(frontier),
            "pareto_frontier": [p.to_dict() for p in frontier],
        },
    }
