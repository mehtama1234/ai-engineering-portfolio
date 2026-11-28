# context-budgeter

Zero-dependency Python library and CLI for deterministic token-budget allocation across `system`, `retrieval`, `tool`, and `history` context sections under strict model window limits.

## Features

- Deterministic subword-aware token estimation (`estimate_tokens`) and boundary-safe truncation (`truncate_to_tokens`), with support for caller-supplied exact token counts.
- Per-section `min_tokens`, `max_tokens`, and `max_items` quotas (`SectionQuota`).
- Content deduplication for retrieved chunks and explicit `dedup_key` groups.
- Strict or soft overflow handling for required items (`BudgetOverflowError`).
- Canonical prompt assembly (`system -> retrieval -> tool -> history`) with chronological or reverse history ordering.

## Install

```bash
pip install -e packages/context-budgeter
```

## CLI Usage

Run the built-in incident-response scenario:

```bash
context-budgeter --demo
```

Run against a JSON payload or render the assembled prompt directly:

```bash
context-budgeter --input request.json --window 4096 --reserve-output 512
context-budgeter --demo --format prompt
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
