# lineage-guard

Dataset schema, freshness, and upstream provenance validator that blocks stale training or retrieval slices before they reach model training or vector indexing.

## Purpose

- Enforce versioned schema contracts (required columns, dtypes, nullability, and unexpected column drift).
- Enforce slice and upstream freshness budgets with configurable clock-skew tolerance and minimum row counts.
- Verify upstream provenance DAG integrity: missing references, cycles, monotonic timestamps, pinned source digests, and deterministic SHA-256 lineage fingerprints.
- Detect multi-hop provenance cycles (Tarjan SCC + elementary cycle extraction) and propagate upstream staleness across downstream hops to quantify blast radius and effective data age.
- Detect breaking vs. non-breaking schema evolution between contract versions with semantic version bump recommendations (`major`, `minor`, `patch`).
- Export annotated provenance DAGs to Graphviz DOT format with staleness, leaf, and cycle highlighting.

Zero external runtime dependencies (Python 3.10+ standard library only).

## Install

```bash
pip install -e packages/lineage-guard
```

## CLI Usage

Run the built-in deterministic demo scenarios:

```bash
lineage-guard --demo
```

Validate a JSON bundle and exit non-zero (`2`) if blocked:

```bash
lineage-guard --input path/to/bundle.json --strict
```

Export the lineage DAG of a JSON bundle as Graphviz DOT:

```bash
lineage-guard --input path/to/bundle.json --dot > lineage.dot
```

Run the deterministic scale benchmark (200-node layered DAG, cycle detection, schema evolution, and DOT export):

```bash
lineage-guard --bench
```

## Example Output

```json
{
  "allowed_count": 1,
  "allowed_slice_ids": [
    "retrieval-slice-20260510"
  ],
  "blocked_count": 2,
  "blocked_slice_ids": [
    "training-slice-stale-upstream",
    "retrieval-slice-schema-drift"
  ],
  "total": 3
}
```
