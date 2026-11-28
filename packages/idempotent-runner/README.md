# idempotent-runner

Retry-safe tool executor with deterministic idempotency keys, capped exponential backoff, and replayable execution logs. Zero external runtime dependencies (Python 3.10+ standard library only).

## Capabilities

- **Canonical idempotency keys**: Normalizes JSON payloads (sorted keys, compact formatting) and hashes `(namespace, tool_name, payload)` with SHA-256.
- **Conflict detection**: Rejects explicit key reuse when the tool name or payload fingerprint does not match the recorded execution.
- **Bounded exponential backoff**: Retries only retryable errors (`TransientToolError`, `TimeoutError`, `ConnectionError`, etc.) with capped exponential delays and optional deterministic seeded jitter.
- **Deterministic replay logs**: Records every attempt, backoff delay, cache hit, and conflict in an append-only log with JSONL export and SHA-256 digest comparison.
- **Pluggable storage and clocks**: Includes `InMemoryStore`, atomic `JsonFileStore`, `VirtualClock`, and `SystemClock`.

## Installation

```bash
pip install -e packages/idempotent-runner
```

## CLI Usage

Run the deterministic demo (transient failures followed by cached replay and conflict detection):

```bash
idempotent-runner --demo
```

Compute an idempotency key for a tool and payload:

```bash
idempotent-runner key --tool charge_invoice --payload '{"invoice_id":"inv_01","amount_cents":4900}'
```

Preview a deterministic backoff schedule:

```bash
idempotent-runner backoff --attempts 4 --base-ms 100 --max-ms 1000 --factor 2.0 --jitter 0.1
```

## Example Output (`idempotent-runner --demo`)

```json
{
  "conflict_detected": true,
  "first_execution": {
    "attempts_made": 3,
    "error_message": null,
    "error_type": null,
    "from_cache": false,
    "idempotency_key": "idem_...",
    "payload_hash": "...",
    "status": "succeeded",
    "tool_name": "charge_invoice",
    "total_backoff_ms": 298,
    "value": {
      "charged_cents": 4900,
      "currency": "USD",
      "receipt_id": "rcpt_inv_2026_001"
    }
  },
  "replayed_execution": {
    "from_cache": true,
    "status": "succeeded"
  },
  "underlying_tool_invocations": 3
}
```
