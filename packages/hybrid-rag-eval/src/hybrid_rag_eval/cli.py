"""Command-line interface for hybrid-rag-eval."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .core import Document, QueryCase, build_demo_dataset, run_benchmark
from .extensions import run_scale_benchmark


def _parse_recall_ks(raw: str) -> tuple[int, ...]:
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if not parts:
        raise ValueError("--recall-ks must specify at least one integer")
    ks = tuple(int(p) for p in parts)
    if any(k < 1 for k in ks):
        raise ValueError("--recall-ks values must all be >= 1")
    return ks


def _load_dataset_from_json(path: Path) -> tuple[list[Document], list[QueryCase]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Input JSON root must be an object with 'documents' and 'queries'")
    raw_docs = payload.get("documents")
    raw_queries = payload.get("queries")
    if not isinstance(raw_docs, list) or not isinstance(raw_queries, list):
        raise ValueError("Input JSON must include list fields 'documents' and 'queries'")

    documents = [
        Document(
            doc_id=item["doc_id"],
            text=item["text"],
            embedding=tuple(item["embedding"]),
            metadata=item.get("metadata", {}),
        )
        for item in raw_docs
    ]
    queries = [
        QueryCase(
            query_id=item["query_id"],
            text=item["text"],
            embedding=tuple(item["embedding"]),
            relevance=item["relevance"],
        )
        for item in raw_queries
    ]
    return documents, queries


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hybrid-rag-eval",
        description="Evaluate BM25, dense vector search, and reciprocal-rank fusion with Recall@k, MRR, and nDCG@10.",
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in 10-document hybrid retrieval evaluation benchmark.",
    )
    source.add_argument(
        "--input",
        type=Path,
        help="Path to a JSON file containing 'documents' and 'queries'.",
    )
    source.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark (FTS5, grid search, Pareto frontier) and print JSON receipts.",
    )
    parser.add_argument(
        "--bench-docs",
        type=int,
        default=180,
        help="Number of synthetic documents for --bench mode (default: 180).",
    )
    parser.add_argument(
        "--bench-queries",
        type=int,
        default=12,
        help="Number of synthetic queries for --bench mode (default: 12).",
    )
    parser.add_argument(
        "--rrf-k",
        type=int,
        default=60,
        help="Reciprocal rank fusion smoothing constant k (default: 60).",
    )
    parser.add_argument(
        "--bm25-weight",
        type=float,
        default=1.0,
        help="Weight applied to BM25 reciprocal rank (default: 1.0).",
    )
    parser.add_argument(
        "--dense-weight",
        type=float,
        default=1.0,
        help="Weight applied to dense reciprocal rank (default: 1.0).",
    )
    parser.add_argument(
        "--recall-ks",
        type=str,
        default="1,3,5,10",
        help="Comma-separated k cutoffs for Recall@k (default: 1,3,5,10).",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
        help="Number of top hits to include per query in the report (default: 5).",
    )
    parser.add_argument(
        "--indent",
        type=int,
        default=2,
        help="JSON indentation level (default: 2).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.bench:
            receipt = run_scale_benchmark(
                num_docs=args.bench_docs,
                num_queries=args.bench_queries,
            )
            print(json.dumps(receipt, indent=args.indent))
            return 0

        recall_ks = _parse_recall_ks(args.recall_ks)
        if args.input is not None:
            documents, queries = _load_dataset_from_json(args.input)
        else:
            documents, queries = build_demo_dataset()

        summary = run_benchmark(
            documents=documents,
            queries=queries,
            recall_ks=recall_ks,
            rrf_k=args.rrf_k,
            bm25_weight=args.bm25_weight,
            dense_weight=args.dense_weight,
            top_k=args.top_k,
        )
    except Exception as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1

    print(json.dumps(summary.to_dict(), indent=args.indent))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
