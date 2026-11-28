"""Core retrieval, reciprocal-rank fusion, and IR evaluation engine."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
import math
import re
from typing import Any, Mapping, Sequence

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Extract lowercase alphanumeric tokens deterministically."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    return _TOKEN_RE.findall(text.lower())


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute cosine similarity between two equal-length dense vectors."""
    if len(vec_a) != len(vec_b):
        raise ValueError(
            f"Vector dimension mismatch: {len(vec_a)} != {len(vec_b)}"
        )
    if len(vec_a) == 0:
        raise ValueError("Vectors must be non-empty")

    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for a, b in zip(vec_a, vec_b):
        fa = float(a)
        fb = float(b)
        dot += fa * fb
        norm_a += fa * fa
        norm_b += fb * fb

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


@dataclass(frozen=True)
class Document:
    """Indexed corpus document with lexical text and dense vector embedding."""

    doc_id: str
    text: str
    embedding: tuple[float, ...]
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.doc_id or not isinstance(self.doc_id, str):
            raise ValueError("doc_id must be a non-empty string")
        if not isinstance(self.text, str):
            raise ValueError("text must be a string")
        emb = tuple(float(x) for x in self.embedding)
        if not emb:
            raise ValueError(f"Document {self.doc_id!r} must have a non-empty embedding")
        object.__setattr__(self, "embedding", emb)

    def to_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "text": self.text,
            "embedding": list(self.embedding),
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class QueryCase:
    """Evaluation query with text, dense embedding, and graded relevance labels."""

    query_id: str
    text: str
    embedding: tuple[float, ...]
    relevance: dict[str, float]

    def __post_init__(self) -> None:
        if not self.query_id or not isinstance(self.query_id, str):
            raise ValueError("query_id must be a non-empty string")
        if not isinstance(self.text, str):
            raise ValueError("text must be a string")
        emb = tuple(float(x) for x in self.embedding)
        if not emb:
            raise ValueError(f"Query {self.query_id!r} must have a non-empty embedding")
        object.__setattr__(self, "embedding", emb)
        cleaned_rel: dict[str, float] = {}
        for doc_id, grade in self.relevance.items():
            fgrade = float(grade)
            if fgrade < 0.0:
                raise ValueError(
                    f"Relevance grade for {doc_id!r} must be non-negative, got {grade}"
                )
            cleaned_rel[str(doc_id)] = fgrade
        object.__setattr__(self, "relevance", cleaned_rel)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "text": self.text,
            "embedding": list(self.embedding),
            "relevance": dict(self.relevance),
        }


@dataclass(frozen=True)
class RankedHit:
    """Single ranked retrieval result with optional component scores and ranks."""

    doc_id: str
    rank: int
    score: float
    bm25_score: float | None = None
    dense_score: float | None = None
    bm25_rank: int | None = None
    dense_rank: int | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "doc_id": self.doc_id,
            "rank": self.rank,
            "score": round(self.score, 6),
        }
        if self.bm25_score is not None:
            payload["bm25_score"] = round(self.bm25_score, 6)
        if self.dense_score is not None:
            payload["dense_score"] = round(self.dense_score, 6)
        if self.bm25_rank is not None:
            payload["bm25_rank"] = self.bm25_rank
        if self.dense_rank is not None:
            payload["dense_rank"] = self.dense_rank
        return payload


@dataclass(frozen=True)
class QueryMetrics:
    """Per-query evaluation metrics and top ranked hits."""

    query_id: str
    recall_at_k: dict[int, float]
    mrr: float
    ndcg_at_10: float
    top_hits: list[RankedHit]

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "recall_at_k": {
                str(k): round(v, 6) for k, v in sorted(self.recall_at_k.items())
            },
            "mrr": round(self.mrr, 6),
            "ndcg_at_10": round(self.ndcg_at_10, 6),
            "top_hits": [hit.to_dict() for hit in self.top_hits],
        }


@dataclass(frozen=True)
class EvaluationReport:
    """Aggregated evaluation report for a single retrieval method."""

    method: str
    num_queries: int
    num_documents: int
    mean_recall_at_k: dict[int, float]
    mean_mrr: float
    mean_ndcg_at_10: float
    per_query: list[QueryMetrics]

    def to_dict(self) -> dict[str, Any]:
        return {
            "method": self.method,
            "num_queries": self.num_queries,
            "num_documents": self.num_documents,
            "mean_recall_at_k": {
                str(k): round(v, 6) for k, v in sorted(self.mean_recall_at_k.items())
            },
            "mean_mrr": round(self.mean_mrr, 6),
            "mean_ndcg_at_10": round(self.mean_ndcg_at_10, 6),
            "per_query": [q.to_dict() for q in self.per_query],
        }


@dataclass(frozen=True)
class BenchmarkSummary:
    """Side-by-side comparison across BM25, dense, and hybrid RRF methods."""

    rrf_k: int
    bm25_weight: float
    dense_weight: float
    recall_ks: tuple[int, ...]
    reports: dict[str, EvaluationReport]

    def to_dict(self) -> dict[str, Any]:
        return {
            "config": {
                "rrf_k": self.rrf_k,
                "bm25_weight": self.bm25_weight,
                "dense_weight": self.dense_weight,
                "recall_ks": list(self.recall_ks),
            },
            "summary": {
                method: {
                    "mean_recall_at_k": {
                        str(k): round(v, 6)
                        for k, v in sorted(report.mean_recall_at_k.items())
                    },
                    "mean_mrr": round(report.mean_mrr, 6),
                    "mean_ndcg_at_10": round(report.mean_ndcg_at_10, 6),
                }
                for method, report in self.reports.items()
            },
            "reports": {
                method: report.to_dict() for method, report in self.reports.items()
            },
        }


class BM25Index:
    """Okapi BM25 lexical index with non-negative Lucene-style IDF."""

    def __init__(
        self,
        documents: Sequence[Document],
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        if not documents:
            raise ValueError("documents must not be empty")
        if k1 < 0.0:
            raise ValueError("k1 must be non-negative")
        if not (0.0 <= b <= 1.0):
            raise ValueError("b must be in [0.0, 1.0]")

        self.k1 = float(k1)
        self.b = float(b)
        self._doc_ids: list[str] = []
        self._term_freqs: dict[str, Counter[str]] = {}
        self._doc_lengths: dict[str, int] = {}
        self._doc_freq: Counter[str] = Counter()

        seen_ids: set[str] = set()
        total_len = 0
        for doc in documents:
            if doc.doc_id in seen_ids:
                raise ValueError(f"Duplicate doc_id in corpus: {doc.doc_id!r}")
            seen_ids.add(doc.doc_id)
            tokens = tokenize(doc.text)
            tf = Counter(tokens)
            self._doc_ids.append(doc.doc_id)
            self._term_freqs[doc.doc_id] = tf
            self._doc_lengths[doc.doc_id] = len(tokens)
            total_len += len(tokens)
            for term in tf:
                self._doc_freq[term] += 1

        self._num_docs = len(self._doc_ids)
        self._avgdl = total_len / self._num_docs if self._num_docs > 0 else 0.0

    def idf(self, term: str) -> float:
        """Compute non-negative BM25 IDF for a single normalized term."""
        df = self._doc_freq.get(term, 0)
        return math.log(((self._num_docs - df + 0.5) / (df + 0.5)) + 1.0)

    def score(self, query_tokens: Sequence[str], doc_id: str) -> float:
        """Score a single document against tokenized query terms."""
        if doc_id not in self._term_freqs:
            raise KeyError(f"Unknown doc_id: {doc_id!r}")
        if not query_tokens or self._avgdl == 0.0:
            return 0.0

        tf_map = self._term_freqs[doc_id]
        dl = self._doc_lengths[doc_id]
        norm = 1.0 - self.b + self.b * (dl / self._avgdl)
        total = 0.0
        for term in query_tokens:
            freq = tf_map.get(term, 0)
            if freq == 0:
                continue
            term_idf = self.idf(term)
            denom = freq + self.k1 * norm
            total += term_idf * ((freq * (self.k1 + 1.0)) / denom)
        return total

    def search(self, query_text: str, top_k: int | None = None) -> list[RankedHit]:
        """Rank corpus documents by BM25 score with deterministic tie-breaking."""
        if top_k is not None and top_k < 1:
            raise ValueError("top_k must be >= 1")
        q_tokens = tokenize(query_text)
        scored = [
            (self.score(q_tokens, doc_id), doc_id) for doc_id in self._doc_ids
        ]
        scored.sort(key=lambda item: (-item[0], item[1]))
        if top_k is not None:
            scored = scored[:top_k]
        return [
            RankedHit(
                doc_id=doc_id,
                rank=idx,
                score=score,
                bm25_score=score,
                bm25_rank=idx,
            )
            for idx, (score, doc_id) in enumerate(scored, start=1)
        ]


class DenseIndex:
    """Exact cosine-similarity dense vector index."""

    def __init__(self, documents: Sequence[Document]) -> None:
        if not documents:
            raise ValueError("documents must not be empty")
        dim = len(documents[0].embedding)
        seen_ids: set[str] = set()
        self._embeddings: dict[str, tuple[float, ...]] = {}
        self._doc_ids: list[str] = []
        for doc in documents:
            if doc.doc_id in seen_ids:
                raise ValueError(f"Duplicate doc_id in corpus: {doc.doc_id!r}")
            if len(doc.embedding) != dim:
                raise ValueError(
                    f"Document {doc.doc_id!r} embedding dimension {len(doc.embedding)} != {dim}"
                )
            seen_ids.add(doc.doc_id)
            self._doc_ids.append(doc.doc_id)
            self._embeddings[doc.doc_id] = doc.embedding
        self.dimension = dim

    def search(
        self, query_embedding: Sequence[float], top_k: int | None = None
    ) -> list[RankedHit]:
        """Rank corpus documents by cosine similarity with deterministic tie-breaking."""
        if top_k is not None and top_k < 1:
            raise ValueError("top_k must be >= 1")
        if len(query_embedding) != self.dimension:
            raise ValueError(
                f"Query embedding dimension {len(query_embedding)} != index dimension {self.dimension}"
            )
        scored = [
            (cosine_similarity(query_embedding, self._embeddings[doc_id]), doc_id)
            for doc_id in self._doc_ids
        ]
        scored.sort(key=lambda item: (-item[0], item[1]))
        if top_k is not None:
            scored = scored[:top_k]
        return [
            RankedHit(
                doc_id=doc_id,
                rank=idx,
                score=score,
                dense_score=score,
                dense_rank=idx,
            )
            for idx, (score, doc_id) in enumerate(scored, start=1)
        ]


def reciprocal_rank_fusion(
    bm25_hits: Sequence[RankedHit],
    dense_hits: Sequence[RankedHit],
    rrf_k: int = 60,
    bm25_weight: float = 1.0,
    dense_weight: float = 1.0,
    top_k: int | None = None,
) -> list[RankedHit]:
    """Fuse BM25 and dense rankings via weighted Reciprocal Rank Fusion (RRF)."""
    if rrf_k <= 0:
        raise ValueError("rrf_k must be > 0")
    if bm25_weight < 0.0 or dense_weight < 0.0:
        raise ValueError("fusion weights must be non-negative")
    if bm25_weight == 0.0 and dense_weight == 0.0:
        raise ValueError("at least one fusion weight must be > 0")
    if top_k is not None and top_k < 1:
        raise ValueError("top_k must be >= 1")

    bm25_by_id = {hit.doc_id: hit for hit in bm25_hits}
    dense_by_id = {hit.doc_id: hit for hit in dense_hits}
    all_doc_ids = sorted(set(bm25_by_id) | set(dense_by_id))

    fused: list[tuple[float, str, RankedHit | None, RankedHit | None]] = []
    for doc_id in all_doc_ids:
        b_hit = bm25_by_id.get(doc_id)
        d_hit = dense_by_id.get(doc_id)
        score = 0.0
        if b_hit is not None:
            score += bm25_weight / (rrf_k + b_hit.rank)
        if d_hit is not None:
            score += dense_weight / (rrf_k + d_hit.rank)
        fused.append((score, doc_id, b_hit, d_hit))

    fused.sort(key=lambda item: (-item[0], item[1]))
    if top_k is not None:
        fused = fused[:top_k]

    return [
        RankedHit(
            doc_id=doc_id,
            rank=idx,
            score=score,
            bm25_score=b_hit.score if b_hit is not None else None,
            dense_score=d_hit.score if d_hit is not None else None,
            bm25_rank=b_hit.rank if b_hit is not None else None,
            dense_rank=d_hit.rank if d_hit is not None else None,
        )
        for idx, (score, doc_id, b_hit, d_hit) in enumerate(fused, start=1)
    ]


class HybridRetriever:
    """Combined BM25 + dense vector retriever with RRF fusion."""

    def __init__(
        self,
        documents: Sequence[Document],
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.documents = list(documents)
        self.bm25 = BM25Index(self.documents, k1=k1, b=b)
        self.dense = DenseIndex(self.documents)

    def search_bm25(
        self, query_text: str, top_k: int | None = None
    ) -> list[RankedHit]:
        return self.bm25.search(query_text, top_k=top_k)

    def search_dense(
        self, query_embedding: Sequence[float], top_k: int | None = None
    ) -> list[RankedHit]:
        return self.dense.search(query_embedding, top_k=top_k)

    def search_hybrid(
        self,
        query_text: str,
        query_embedding: Sequence[float],
        rrf_k: int = 60,
        bm25_weight: float = 1.0,
        dense_weight: float = 1.0,
        candidate_k: int | None = None,
        top_k: int | None = None,
    ) -> list[RankedHit]:
        bm25_hits = self.bm25.search(query_text, top_k=candidate_k)
        dense_hits = self.dense.search(query_embedding, top_k=candidate_k)
        return reciprocal_rank_fusion(
            bm25_hits=bm25_hits,
            dense_hits=dense_hits,
            rrf_k=rrf_k,
            bm25_weight=bm25_weight,
            dense_weight=dense_weight,
            top_k=top_k,
        )


def recall_at_k(
    ranked_doc_ids: Sequence[str],
    relevance: Mapping[str, float],
    k: int,
) -> float:
    """Compute Recall@k where documents with relevance grade > 0 are relevant."""
    if k < 1:
        raise ValueError("k must be >= 1")
    relevant_ids = {doc_id for doc_id, grade in relevance.items() if grade > 0.0}
    if not relevant_ids:
        return 0.0
    retrieved_top_k = set(ranked_doc_ids[:k])
    hits = len(relevant_ids & retrieved_top_k)
    return hits / len(relevant_ids)


def reciprocal_rank(
    ranked_doc_ids: Sequence[str],
    relevance: Mapping[str, float],
) -> float:
    """Compute Reciprocal Rank (1/rank of first relevant document, else 0.0)."""
    for rank, doc_id in enumerate(ranked_doc_ids, start=1):
        if relevance.get(doc_id, 0.0) > 0.0:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(
    ranked_doc_ids: Sequence[str],
    relevance: Mapping[str, float],
    k: int = 10,
) -> float:
    """Compute graded nDCG@k using exponential gain (2^rel - 1) / log2(rank + 1)."""
    if k < 1:
        raise ValueError("k must be >= 1")

    def _dcg(grades: Sequence[float]) -> float:
        total = 0.0
        for idx, rel in enumerate(grades, start=1):
            if rel > 0.0:
                total += ((2.0**rel) - 1.0) / math.log2(idx + 1.0)
        return total

    observed_grades = [
        max(0.0, float(relevance.get(doc_id, 0.0)))
        for doc_id in ranked_doc_ids[:k]
    ]
    ideal_grades = sorted(
        (float(g) for g in relevance.values() if g > 0.0),
        reverse=True,
    )[:k]

    idcg = _dcg(ideal_grades)
    if idcg == 0.0:
        return 0.0
    return _dcg(observed_grades) / idcg


def evaluate_method(
    method: str,
    retriever: HybridRetriever,
    queries: Sequence[QueryCase],
    recall_ks: Sequence[int] = (1, 3, 5, 10),
    rrf_k: int = 60,
    bm25_weight: float = 1.0,
    dense_weight: float = 1.0,
    top_k: int = 10,
) -> EvaluationReport:
    """Evaluate a retrieval method ('bm25', 'dense', or 'hybrid_rrf') over queries."""
    if not queries:
        raise ValueError("queries must not be empty")
    if method not in {"bm25", "dense", "hybrid_rrf"}:
        raise ValueError(f"Unsupported retrieval method: {method!r}")
    ks = sorted({int(k) for k in recall_ks})
    if not ks or ks[0] < 1:
        raise ValueError("recall_ks must contain positive integers")

    per_query: list[QueryMetrics] = []
    recall_sums: dict[int, float] = {k: 0.0 for k in ks}
    mrr_sum = 0.0
    ndcg_sum = 0.0
    eval_depth = max(max(ks), 10, top_k)

    for query in queries:
        if method == "bm25":
            hits = retriever.search_bm25(query.text, top_k=eval_depth)
        elif method == "dense":
            hits = retriever.search_dense(query.embedding, top_k=eval_depth)
        else:
            hits = retriever.search_hybrid(
                query.text,
                query.embedding,
                rrf_k=rrf_k,
                bm25_weight=bm25_weight,
                dense_weight=dense_weight,
                top_k=eval_depth,
            )

        ranked_ids = [h.doc_id for h in hits]
        q_recalls = {k: recall_at_k(ranked_ids, query.relevance, k) for k in ks}
        q_mrr = reciprocal_rank(ranked_ids, query.relevance)
        q_ndcg = ndcg_at_k(ranked_ids, query.relevance, k=10)

        for k, val in q_recalls.items():
            recall_sums[k] += val
        mrr_sum += q_mrr
        ndcg_sum += q_ndcg

        per_query.append(
            QueryMetrics(
                query_id=query.query_id,
                recall_at_k=q_recalls,
                mrr=q_mrr,
                ndcg_at_10=q_ndcg,
                top_hits=hits[:top_k],
            )
        )

    n = len(queries)
    return EvaluationReport(
        method=method,
        num_queries=n,
        num_documents=len(retriever.documents),
        mean_recall_at_k={k: recall_sums[k] / n for k in ks},
        mean_mrr=mrr_sum / n,
        mean_ndcg_at_10=ndcg_sum / n,
        per_query=per_query,
    )


def run_benchmark(
    documents: Sequence[Document],
    queries: Sequence[QueryCase],
    recall_ks: Sequence[int] = (1, 3, 5, 10),
    rrf_k: int = 60,
    bm25_weight: float = 1.0,
    dense_weight: float = 1.0,
    bm25_k1: float = 1.5,
    bm25_b: float = 0.75,
    top_k: int = 5,
) -> BenchmarkSummary:
    """Run BM25, dense, and hybrid RRF evaluations on the same corpus and queries."""
    retriever = HybridRetriever(documents, k1=bm25_k1, b=bm25_b)
    ks = tuple(sorted({int(k) for k in recall_ks}))
    reports = {
        method: evaluate_method(
            method=method,
            retriever=retriever,
            queries=queries,
            recall_ks=ks,
            rrf_k=rrf_k,
            bm25_weight=bm25_weight,
            dense_weight=dense_weight,
            top_k=top_k,
        )
        for method in ("bm25", "dense", "hybrid_rrf")
    }
    return BenchmarkSummary(
        rrf_k=rrf_k,
        bm25_weight=bm25_weight,
        dense_weight=dense_weight,
        recall_ks=ks,
        reports=reports,
    )


def build_demo_dataset() -> tuple[list[Document], list[QueryCase]]:
    """Build a deterministic 10-document, 4-query evaluation dataset.

    Embeddings occupy a 6-dimensional semantic space:
    [retrieval, databases, distributed_systems, ml_ops, security, networking]
    """
    documents = [
        Document(
            doc_id="doc_rrf",
            text="Reciprocal rank fusion merges BM25 lexical rankings with dense vector retrieval scores using rank position.",
            embedding=(0.95, 0.10, 0.05, 0.20, 0.00, 0.00),
        ),
        Document(
            doc_id="doc_hnsw",
            text="Hierarchical navigable small world graphs accelerate approximate nearest neighbor search for embeddings.",
            embedding=(0.92, 0.25, 0.10, 0.15, 0.00, 0.05),
        ),
        Document(
            doc_id="doc_err429",
            text="HTTP 429 rate limit backoff retry jitter policy for gateway API clients exceeding quota.",
            embedding=(0.05, 0.05, 0.40, 0.10, 0.20, 0.90),
        ),
        Document(
            doc_id="doc_pgvector",
            text="PostgreSQL pgvector extension stores float embeddings alongside relational metadata with IVFFlat and HNSW indexes.",
            embedding=(0.70, 0.90, 0.10, 0.10, 0.05, 0.00),
        ),
        Document(
            doc_id="doc_raft",
            text="Raft consensus protocol elects a cluster leader and replicates log entries across fault tolerant nodes.",
            embedding=(0.00, 0.20, 0.96, 0.05, 0.10, 0.25),
        ),
        Document(
            doc_id="doc_canary",
            text="Canary model rollouts shadow production traffic and track latency regressions before full promotion.",
            embedding=(0.10, 0.05, 0.35, 0.94, 0.10, 0.15),
        ),
        Document(
            doc_id="doc_mtls",
            text="Mutual TLS certificate rotation enforces zero trust service authentication across microservice meshes.",
            embedding=(0.00, 0.05, 0.30, 0.05, 0.95, 0.55),
        ),
        Document(
            doc_id="doc_bm25",
            text="Okapi BM25 scores term frequency saturation and document length normalization for sparse keyword retrieval.",
            embedding=(0.88, 0.10, 0.00, 0.10, 0.00, 0.00),
        ),
        Document(
            doc_id="doc_wal",
            text="Write ahead logging guarantees crash recovery and durable transactions in relational storage engines.",
            embedding=(0.05, 0.95, 0.35, 0.00, 0.05, 0.00),
        ),
        Document(
            doc_id="doc_eval",
            text="Information retrieval offline benchmarks measure Recall at k, mean reciprocal rank, and normalized discounted cumulative gain.",
            embedding=(0.85, 0.05, 0.00, 0.55, 0.00, 0.00),
        ),
    ]

    queries = [
        QueryCase(
            query_id="q_hybrid",
            text="combining keyword search and embedding similarity rankings",
            embedding=(0.94, 0.12, 0.05, 0.20, 0.00, 0.00),
            relevance={"doc_rrf": 3.0, "doc_bm25": 2.0, "doc_hnsw": 1.0},
        ),
        QueryCase(
            query_id="q_exact_code",
            text="HTTP 429 quota backoff jitter",
            embedding=(0.05, 0.05, 0.35, 0.10, 0.20, 0.92),
            relevance={"doc_err429": 3.0},
        ),
        QueryCase(
            query_id="q_sql_vectors",
            text="pgvector HNSW relational database embeddings",
            embedding=(0.72, 0.88, 0.08, 0.10, 0.05, 0.00),
            relevance={"doc_pgvector": 3.0, "doc_hnsw": 2.0, "doc_wal": 1.0},
        ),
        QueryCase(
            query_id="q_metrics",
            text="offline retrieval quality metrics MRR and nDCG",
            embedding=(0.86, 0.05, 0.00, 0.52, 0.00, 0.00),
            relevance={"doc_eval": 3.0, "doc_rrf": 1.0},
        ),
    ]
    return documents, queries
