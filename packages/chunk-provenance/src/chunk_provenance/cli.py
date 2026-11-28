"""Command-line interface for chunk-provenance."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .core import ChunkingConfig, DocumentInput, ProvenanceError, ProvenanceStore


def run_demo() -> dict[str, object]:
    """Run a deterministic end-to-end provenance demonstration."""
    store = ProvenanceStore()
    config = ChunkingConfig(chunk_size=120, chunk_overlap=24, min_chunk_size=20)

    v1 = store.ingest(
        DocumentInput(
            doc_id="policy-2026",
            tenant_id="tenant-alpha",
            source_uri="s3://alpha-docs/policy-2026.md",
            content=(
                "All customer records must be encrypted at rest using AES-256. "
                "Access keys rotate every 90 days without exception. "
                "Audit logs remain immutable for seven years."
            ),
            metadata={"classification": "internal"},
        ),
        config=config,
        timestamp="2026-01-10T09:00:00Z",
    )

    v2 = store.ingest(
        DocumentInput(
            doc_id="policy-2026",
            tenant_id="tenant-alpha",
            source_uri="s3://alpha-docs/policy-2026.md",
            content=(
                "All customer records must be encrypted at rest using AES-256. "
                "Access keys rotate every 30 days under the updated standard. "
                "Audit logs remain immutable for seven years."
            ),
            metadata={"classification": "internal"},
        ),
        config=config,
        timestamp="2026-02-15T12:30:00Z",
    )

    diff = store.diff_versions("tenant-alpha", "policy-2026", v1.version, v2.version)
    tombstone = store.delete_document(
        tenant_id="tenant-alpha",
        doc_id="policy-2026",
        reason="gdpr_erasure",
        timestamp="2026-03-01T16:00:00Z",
    )
    report = store.verify_lineage("tenant-alpha", "policy-2026")

    return {
        "demo": "chunk-provenance",
        "v1": v1.to_dict(),
        "v2": v2.to_dict(),
        "diff": diff.to_dict(),
        "tombstone": tombstone.to_dict(),
        "lineage_verification": report.to_dict(),
        "active_chunks_after_delete": len(store.get_active_chunks("tenant-alpha")),
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chunk-provenance",
        description="Versioned document chunker with SHA-256 lineage, tenant isolation, and tombstones.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a deterministic demonstration and output JSON.",
    )

    subparsers = parser.add_subparsers(dest="command")

    chunk_cmd = subparsers.add_parser(
        "chunk",
        help="Chunk input text for a tenant and document, returning JSON provenance records.",
    )
    chunk_cmd.add_argument("--tenant-id", required=True, help="Tenant identifier.")
    chunk_cmd.add_argument("--doc-id", required=True, help="Document identifier.")
    chunk_cmd.add_argument("--text", required=True, help="Document text content.")
    chunk_cmd.add_argument("--chunk-size", type=int, default=400, help="Maximum chunk size.")
    chunk_cmd.add_argument("--overlap", type=int, default=80, help="Chunk overlap in characters.")
    chunk_cmd.add_argument(
        "--strategy",
        choices=("sentence", "sliding"),
        default="sentence",
        help="Chunking boundary strategy.",
    )
    chunk_cmd.add_argument("--source-uri", default="", help="Optional source URI.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.demo or args.command is None:
            payload = run_demo()
        elif args.command == "chunk":
            store = ProvenanceStore()
            cfg = ChunkingConfig(
                chunk_size=args.chunk_size,
                chunk_overlap=args.overlap,
                min_chunk_size=min(20, args.chunk_size),
                strategy=args.strategy,
            )
            version = store.ingest(
                DocumentInput(
                    doc_id=args.doc_id,
                    tenant_id=args.tenant_id,
                    content=args.text,
                    source_uri=args.source_uri,
                ),
                config=cfg,
            )
            report = store.verify_lineage(args.tenant_id, args.doc_id)
            payload = {
                "version": version.to_dict(),
                "chunks": [c.to_dict() for c in store.get_active_chunks(args.tenant_id, args.doc_id)],
                "lineage_verification": report.to_dict(),
            }
        else:
            parser.print_help()
            return 2
    except ProvenanceError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1

    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
