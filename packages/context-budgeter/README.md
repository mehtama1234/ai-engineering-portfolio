# context-budgeter

Zero-dependency Python library and CLI for deterministic token-budget allocation across `system`, `retrieval`, `tool`, and `history` context sections under strict model window limits.

## Features

- Deterministic subword-aware token estimation (`estimate_tokens`) and boundary-safe truncation (`truncate_to_tokens`), with support for caller-supplied exact token counts.
- Linearly calibrated token estimator (`CalibratedTokenEstimator.fit`) fitted against observed tokenizer counts with configurable safety headroom.
- Priority-queue eviction (`PriorityQueueBudgeter`, `pack_with_eviction`) using a min-heap over utility density and recency, with in-place bounded truncation for truncatable items.
- Prefix-cache-preserving layout that pins static system prefix items contiguously at index `0..k-1` in stable order and emits a deterministic `prefix_cache_hash` for KV-cache verification.
- Structured overflow telemetry (`OverflowTelemetry`, `EvictionEvent`) tracking candidate pressure ratio, eviction sequence, per-section and per-reason counts, and tokens saved by truncation.
- Per-section `min_tokens`, `max_tokens`, and `max_items` quotas (`SectionQuota`), content deduplication, and strict or soft overflow handling (`BudgetOverflowError`).
- Canonical prompt assembly (`system -> retrieval -> tool -> history`) with chronological or reverse history ordering.

## Install

```bash
pip install -e packages/context-budgeter
```

## CLI Usage

Run the built-in incident-response scenario:

```bash
context-budgeter --demo
context-budgeter --demo --pq
```

Run against a JSON payload or render the assembled prompt directly:

```bash
context-budgeter --input request.json --window 4096 --reserve-output 512
context-budgeter --demo --format prompt
```

Run the deterministic scale benchmark and print JSON receipts:

```bash
context-budgeter --bench
```

## Example Output

```json
{
  "window_limit": 240,
  "reserve_output": 64,
  "framing_overhead": 8,
  "available_budget": 168,
  "used_tokens": 167,
  "remaining_tokens": 1,
  "utilization": 0.994,
  "section_usage": {
    "system": 46,
    "retrieval": 60,
    "tool": 0,
    "history": 61
  }
}
```
