"""Command-line interface for leakage-detector."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import ContaminationScanner, Document, ScanConfig, build_demo_dataset
from .extensions import MinHash13GramScanner, Scanner13GramConfig, run_benchmark


def _load_documents(path: Path, prefix: str) -> list[Document]:
    """Load documents from a JSON array, JSONL file, or plain text lines."""
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return []

    if path.suffix.lower() == ".json":
        payload = json.loads(raw)
        if not isinstance(payload, list):
            raise ValueError(f"Expected a JSON list in {path}")
        return [_record_to_doc(item, f"{prefix}-{idx}") for idx, item in enumerate(payload)]

    if path.suffix.lower() == ".jsonl":
        docs: list[Document] = []
        for idx, line in enumerate(raw.splitlines()):
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            docs.append(_record_to_doc(item, f"{prefix}-{idx}"))
        return docs

    return [
        Document(doc_id=f"{prefix}-{idx}", text=line)
        for idx, line in enumerate(raw.splitlines())
        if line.strip()
    ]


def _record_to_doc(item: object, fallback_id: str) -> Document:
    if isinstance(item, str):
        return Document(doc_id=fallback_id, text=item)
    if isinstance(item, dict):
        doc_id = str(item.get("doc_id") or item.get("id") or fallback_id)
        text = item.get("text")
        if not isinstance(text, str):
            raise ValueError(f"Document {doc_id!r} missing string 'text' field")
        metadata = item.get("metadata")
        meta_dict = metadata if isinstance(metadata, dict) else {}
        return Document(doc_id=doc_id, text=text, metadata=meta_dict)
    raise ValueError(f"Unsupported document entry: {type(item).__name__}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="leakage-detector",
        description="Scan training corpora for n-gram and fuzzy overlap against held-out benchmarks.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a self-contained demonstration scan and print the JSON report.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a deterministic scale/stress benchmark of the MinHash + 13-gram scanner and print JSON receipts.",
    )
    parser.add_argument(
        "--mode",
        choices=("standard", "13gram"),
        default="standard",
        help="Scanner engine: 'standard' (default) or '13gram' (MinHash LSH + 13-gram exact & paraphrase with split masks and inflation bounds).",
    )
    parser.add_argument(
        "--observed-score",
        type=float,
        default=None,
        help="Optional aggregate observed benchmark score in [0, 1] for inflation bound calculation in 13gram mode.",
    )
    parser.add_argument(
        "--corpus",
        type=Path,
        help="Path to training corpus file (.json, .jsonl, or line-delimited text).",
    )
    parser.add_argument(
        "--benchmark",
        type=Path,
        help="Path to held-out benchmark file (.json, .jsonl, or line-delimited text).",
    )
    parser.add_argument(
        "--ngram-size",
        type=int,
        default=5,
        help="Word n-gram size for exact containment matching (default: 5).",
    )
    parser.add_argument(
        "--min-containment",
        type=float,
        default=0.25,
        help="Minimum n-gram containment threshold in [0, 1] (default: 0.25).",
    )
    parser.add_argument(
        "--min-fuzzy-ratio",
        type=float,
        default=0.72,
        help="Minimum window-aligned fuzzy similarity ratio in [0, 1] (default: 0.72).",
    )
    parser.add_argument(
        "--min-exact-span",
        type=int,
        default=6,
        help="Minimum contiguous matching token span length (default: 6).",
    )
    parser.add_argument(
        "--fail-on-contamination",
        action="store_true",
        help="Exit with status code 2 if any benchmark contamination is detected.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        receipt = run_benchmark()
        print(json.dumps(receipt, indent=2, sort_keys=False))
        return 0

    if not args.demo and (args.corpus is None or args.benchmark is None):
        parser.error("Provide --bench, --demo, or both --corpus and --benchmark.")

    if args.demo:
        corpus, benchmark = build_demo_dataset()
    else:
        corpus = _load_documents(args.corpus, "corpus")
        benchmark = _load_documents(args.benchmark, "bench")

    if args.mode == "13gram":
        scanner_13 = MinHash13GramScanner(Scanner13GramConfig())
        report_13 = scanner_13.scan(
            corpus, benchmark, observed_score=args.observed_score
        )
        print(json.dumps(report_13.to_dict(), indent=2, sort_keys=False))
        if args.fail_on_contamination and report_13.contaminated_count > 0:
            return 2
        return 0

    config = ScanConfig(
        ngram_size=args.ngram_size,
        min_containment=args.min_containment,
        min_fuzzy_ratio=args.min_fuzzy_ratio,
        min_exact_span=args.min_exact_span,
    )
    scanner = ContaminationScanner(config=config)
    report = scanner.scan(corpus, benchmark)
    print(json.dumps(report.to_dict(), indent=2, sort_keys=False))

    if args.fail_on_contamination and report.contaminated_benchmark_count > 0:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
