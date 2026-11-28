"""Command-line interface for chunk-provenance."""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Sequence

from .core import ChunkingConfig, DocumentInput, ProvenanceError, ProvenanceStore
from .extensions import (
    ACLPrincipal,
    CompactionPolicy,
    CorpusMerkleTree,
    IncrementalRechunker,
    TombstoneCompactor,
)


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


def run_benchmark(num_docs: int = 20, paragraphs_per_doc: int = 10) -> dict[str, object]:
    """Run a fast deterministic scale benchmark and return JSON receipts."""
    total_t0 = time.perf_counter()
    tenant_id = "bench-tenant"
    store = ProvenanceStore()
    rechunker = IncrementalRechunker()
    cfg = ChunkingConfig(chunk_size=160, chunk_overlap=24, min_chunk_size=20)

    # 1. Initial multi-paragraph ingest
    t0 = time.perf_counter()
    docs_v1: dict[str, list[str]] = {}
    for d in range(num_docs):
        doc_id = f"doc-{d:03d}"
        paras = [
            (
                f"Document {d} paragraph {p} defines deterministic provenance rules "
                f"for tenant isolation and SHA-256 lineage verification."
            )
            for p in range(paragraphs_per_doc)
        ]
        docs_v1[doc_id] = paras
        rechunker.ingest_incremental(
            store,
            DocumentInput(doc_id=doc_id, tenant_id=tenant_id, content="\n\n".join(paras)),
            config=cfg,
            timestamp="2026-01-01T00:00:00Z",
        )
    ingest_ms = (time.perf_counter() - t0) * 1000.0

    # 2. Incremental diff-rechunking: mutate 1 paragraph per document
    t0 = time.perf_counter()
    reused_paras = 0
    rehashed_paras = 0
    reused_chunks = 0
    rehashed_chunks = 0
    for d in range(num_docs):
        doc_id = f"doc-{d:03d}"
        mutated = list(docs_v1[doc_id])
        target_p = d % paragraphs_per_doc
        mutated[target_p] = (
            f"Document {d} paragraph {target_p} UPDATED revision with rotated key policy "
            f"and strict retention enforcement."
        )
        _ver, res = rechunker.ingest_incremental(
            store,
            DocumentInput(doc_id=doc_id, tenant_id=tenant_id, content="\n\n".join(mutated)),
            config=cfg,
            timestamp="2026-01-02T00:00:00Z",
        )
        reused_paras += res.reused_paragraphs
        rehashed_paras += res.rehashed_paragraphs
        reused_chunks += res.reused_chunks
        rehashed_chunks += res.rehashed_chunks
    incremental_ms = (time.perf_counter() - t0) * 1000.0

    # 3. Merkle-tree corpus root hash & proof verification
    t0 = time.perf_counter()
    tree = CorpusMerkleTree.from_store(store, tenant_id)
    proofs_verified = 0
    sample_step = max(1, tree.leaf_count // 20)
    for cid in tree.leaf_ids[::sample_step]:
        proof = tree.generate_proof(cid)
        if tree.verify_proof(proof):
            proofs_verified += 1
    merkle_ms = (time.perf_counter() - t0) * 1000.0

    # 4. ACL-enforced tombstone deletion & compaction of half the corpus
    t0 = time.perf_counter()
    delete_count = num_docs // 2
    for d in range(delete_count):
        store.delete_document(
            tenant_id=tenant_id,
            doc_id=f"doc-{d:03d}",
            reason="bench_retention_purge",
            timestamp="2026-01-03T00:00:00Z",
        )
    compactor = TombstoneCompactor(
        CompactionPolicy(allowed_roles=frozenset({"compliance_officer"}), min_age_seconds=3600)
    )
    officer = ACLPrincipal(
        principal_id="officer-bench",
        tenant_id=tenant_id,
        roles=frozenset({"compliance_officer"}),
    )
    receipt = compactor.compact(
        store=store,
        principal=officer,
        target_tenant_id=tenant_id,
        as_of="2026-01-04T00:00:00Z",
    )
    post_compact_tree = CorpusMerkleTree.from_store(store, tenant_id)
    compaction_ms = (time.perf_counter() - t0) * 1000.0

    total_ms = (time.perf_counter() - total_t0) * 1000.0
    total_chunks_v2 = reused_chunks + rehashed_chunks
    savings_ratio = (reused_chunks / total_chunks_v2) if total_chunks_v2 else 0.0

    return {
        "benchmark": "chunk-provenance",
        "status": "ok",
        "parameters": {
            "num_docs": num_docs,
            "paragraphs_per_doc": paragraphs_per_doc,
        },
        "incremental_rechunk": {
            "reused_paragraphs": reused_paras,
            "rehashed_paragraphs": rehashed_paras,
            "reused_chunks": reused_chunks,
            "rehashed_chunks": rehashed_chunks,
            "hash_savings_ratio": round(savings_ratio, 6),
            "ingest_ms": round(ingest_ms, 3),
            "incremental_ms": round(incremental_ms, 3),
        },
        "merkle_corpus": {
            "pre_compact_root": tree.root_hash,
            "post_compact_root": post_compact_tree.root_hash,
            "pre_compact_leaves": tree.leaf_count,
            "post_compact_leaves": post_compact_tree.leaf_count,
            "depth": tree.depth,
            "proofs_verified": proofs_verified,
            "merkle_ms": round(merkle_ms, 3),
        },
        "tombstone_compaction": {
            "receipt_id": receipt.receipt_id,
            "receipt_hash": receipt.receipt_hash,
            "receipt_verified": compactor.verify_receipt(receipt),
            "compacted_tombstones": len(receipt.compacted_tombstone_ids),
            "purged_chunks": len(receipt.purged_chunk_ids),
            "compaction_ms": round(compaction_ms, 3),
        },
        "total_ms": round(total_ms, 3),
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
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark and output JSON receipts.",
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
        if args.bench:
            payload = run_benchmark()
        elif args.demo or args.command is None:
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
