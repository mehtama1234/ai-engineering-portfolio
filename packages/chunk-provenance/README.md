# chunk-provenance

Versioned document chunker with SHA-256 lineage, strict tenant isolation, and tombstone deletion tracking. Uses only the Python 3.10+ standard library.

## Features

- **Deterministic chunking**: Splits text into sentence-aware or fixed sliding windows while preserving exact `(start_offset, end_offset)` character slices.
- **SHA-256 lineage**: Computes content hashes, deterministic chunk IDs, and parent-linked lineage hashes across document versions.
- **Tenant isolation**: Scopes all document versions, active chunk indexes, and exports by `tenant_id`, raising `TenantIsolationError` on cross-tenant access attempts.
- **Tombstone deletion tracking**: Purges deleted chunks from active retrieval while recording verifiable tombstone hashes that chain into any future re-ingestion.
- **Incremental diff-rechunking**: `IncrementalRechunker` diffs documents at paragraph boundaries via `difflib.SequenceMatcher`, reusing cached chunk spans and SHA-256 content hashes for unchanged paragraphs while adjusting character offsets and invalidating on config changes.
- **Merkle-tree corpus root hash**: `CorpusMerkleTree` builds a deterministic, domain-separated binary SHA-256 Merkle tree over a tenant's active chunks and generates O(log N) inclusion proofs (`MerkleInclusionProof`) verifiable via `verify_merkle_proof`.
- **ACL-enforced tombstone compaction**: `TombstoneCompactor` enforces role and tenant-scope authorization (`ACLPrincipal`, `CompactionPolicy`) plus retention age windows (`min_age_seconds`) before purging dead chunk payloads and emitting a SHA-256 `CompactionReceipt`.

## Installation

```bash
pip install -e packages/chunk-provenance
```

## CLI Usage

Run the built-in end-to-end demonstration:

```bash
chunk-provenance --demo
```

Run the deterministic scale benchmark (incremental rechunking, Merkle root & proofs, ACL compaction):

```bash
chunk-provenance --bench
```

Chunk a document from the command line:

```bash
chunk-provenance chunk \
  --tenant-id acme \
  --doc-id handbook-v1 \
  --text "All customer records must be encrypted at rest. Audit logs remain immutable." \
  --chunk-size 50 \
  --overlap 10
```

## Example Output

```json
{
  "active_chunks_after_delete": 0,
  "demo": "chunk-provenance",
  "lineage_verification": {
    "checked_chunks": 4,
    "checked_versions": 2,
    "doc_id": "policy-2026",
    "errors": [],
    "tenant_id": "tenant-alpha",
    "tombstones": 1,
    "valid": true
  }
}
```
