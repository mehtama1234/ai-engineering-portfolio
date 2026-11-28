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
