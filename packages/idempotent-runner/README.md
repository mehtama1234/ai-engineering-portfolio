# idempotent-runner

Retry-safe tool executor with deterministic idempotency keys, capped exponential backoff, and replayable execution logs. Zero external runtime dependencies (Python 3.10+ standard library only).

## Capabilities

- **Canonical idempotency keys**: Normalizes JSON payloads (sorted keys, compact formatting) and hashes `(namespace, tool_name, payload)` with SHA-256.
- **Conflict detection**: Rejects explicit key reuse when the tool name or payload fingerprint does not match the recorded execution.
- **SQLite WAL idempotency ledger (`SQLiteWALStore`)**: Persists completed executions and write-ahead `intent` / `committed` / `failed` / `replayed` journal entries in SQLite WAL mode (`PRAGMA journal_mode=WAL`), surviving process restarts and exposing uncommitted `in_flight` intents for crash recovery.
- **Jittered exponential backoff (`JitteredBackoffPolicy`)**: Supports deterministic `full`, `equal`, `decorrelated`, and `symmetric` jitter modes over capped exponential delays.
- **Per-tool circuit breaker (`CircuitBreaker`, `ResilientIdempotentRunner`)**: Implements deterministic `closed` -> `open` -> `half_open` state transitions driven by an injected clock while continuing to serve cached idempotent replays during outages.
- **Dead-letter queue JSONL exporter (`DeadLetterQueue`)**: Captures terminal and circuit-rejected failures and exports canonical JSONL files atomically with SHA-256 receipts, plus store-wide failed record export (`export_failed_from_store`).
- **Deterministic replay logs**: Records every attempt, backoff delay, cache hit, circuit rejection, and conflict in an append-only log with JSONL export and SHA-256 digest comparison.
- **Pluggable storage and clocks**: Includes `InMemoryStore`, atomic `JsonFileStore`, `SQLiteWALStore`, `VirtualClock`, and `SystemClock`.

## Installation

```bash
pip install -e packages/idempotent-runner
```

## CLI Usage

Run the deterministic demo (transient failures followed by cached replay and conflict detection):

```bash
idempotent-runner --demo
```

Run the deterministic SQLite WAL + circuit breaker + DLQ stress benchmark and print JSON receipts:

```bash
idempotent-runner --bench
idempotent-runner --bench --bench-ops 200
```

Compute an idempotency key for a tool and payload:

```bash
idempotent-runner key --tool charge_invoice --payload '{"invoice_id":"inv_01","amount_cents":4900}'
```

Preview a deterministic backoff schedule:

```bash
idempotent-runner backoff --attempts 4 --base-ms 100 --max-ms 1000 --factor 2.0 --jitter 0.1
```

## Example Output (`idempotent-runner --bench`)

```json
{
  "benchmark": "idempotent-runner-wal-cb-dlq",
  "cache_hits": 32,
  "circuit_rejected": 5,
  "dlq_exported_count": 10,
  "dlq_sha256": "...",
  "elapsed_ms": 131.8,
  "failed": 5,
  "ledger_keys": 163,
  "operations": 200,
  "ops_per_sec": 1517.3,
  "replay_digest": "...",
  "restart_verified_keys": 20,
  "retried": 22,
  "sqlite_wal_mode": "wal",
  "succeeded": 158
}
```
