# regulated-audit-pack

Zero-dependency Python package for assembling and verifying immutable, hash-chained audit packs covering regulated AI model versions, automated decisions, human overrides, policy attestations, and incident flags.

## Install

```bash
pip install -e packages/regulated-audit-pack
```

## CLI Usage

Run the deterministic credit-underwriting demonstration pack and verify its chain, Merkle root, and manifest digest:

```bash
regulated-audit-pack --demo
```

Assemble a sealed audit pack from a JSON array of events:

```bash
regulated-audit-pack assemble events.json \
  --pack-id PACK-2026-Q1 \
  --jurisdiction US-Federal \
  --regulation "ECOA / SR 11-7" \
  --sealed-at 2026-03-31T23:59:59Z \
  --output audit-pack.json
```

Verify a sealed audit pack file (exits `0` if valid, `1` if tampered or malformed):

```bash
regulated-audit-pack verify audit-pack.json
```

Run the deterministic SQLite + Merkle + 21 CFR Part 11 benchmark and print JSON receipts:

```bash
regulated-audit-pack --bench
```

## Production Extensions

- **`SQLiteAuditLog`**: Append-only SQLite audit ledger guarded by `BEFORE UPDATE` and `BEFORE DELETE` triggers, storing per-entry running SHA-256 Merkle roots, optional HMAC-SHA256 entry signatures, verifiable checkpoints (`create_checkpoint`), and binary Merkle inclusion proofs (`merkle_proof` / `verify_merkle_proof`).
- **`ChainAuditor`**: Independent read-only verifier for both SQLite audit logs (`audit_sqlite`) and 21 CFR Part 11 bundles (`audit_cfr11_bundle`). Runs `PRAGMA integrity_check`, checks append-only triggers, recomputes canonical JSON payload hashes, running Merkle roots, checkpoints, and HMAC signatures to detect single-byte tampering on disk.
- **`CFRPart11Exporter` & `ElectronicSignature`**: Produces deterministic ZIP inspection bundles aligned with FDA 21 CFR Part 11 (§ 11.10(b), § 11.10(e), § 11.50(a), § 11.70), containing `audit_pack.json`, `audit_trail.csv`, `human_readable_report.txt`, `signatures.json`, and a SHA-256/HMAC-signed `manifest.json`.

## Example Output

```json
{
  "pack": {
    "pack_id": "PACK-CREDIT-2026-01-15",
    "jurisdiction": "US-Federal",
    "regulation": "ECOA / SR 11-7",
    "summary": {
      "total_entries": 5,
      "total_decisions": 2,
      "total_overrides": 1,
      "override_rate": 0.5
    }
  },
  "verification": {
    "valid": true,
    "entries_checked": 5,
    "issues": []
  }
}
```
