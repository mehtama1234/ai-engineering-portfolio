"""Production extensions for idempotent-runner: SQLite WAL ledger, jittered backoff, circuit breaker, and DLQ JSONL exporter."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Literal

from .core import (
    AttemptRecord,
    Clock,
    DEFAULT_RETRYABLE_ERRORS,
    ExecutionRecord,
    ExecutionResult,
    IdempotencyConflictError,
    IdempotentRunner,
    IdempotentRunnerError,
    InMemoryStore,
    MaxRetriesExceededError,
    PermanentToolError,
    ReplayLog,
    RetryPolicy,
    TransientToolError,
    VirtualClock,
    canonical_json,
    compute_idempotency_key,
    compute_payload_hash,
)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class CircuitBreakerOpenError(IdempotentRunnerError):
    """Raised when a tool's circuit breaker is open and rejects execution."""

    def __init__(
        self,
        tool_name: str,
        *,
        opened_at_ms: int,
        retry_after_ms: int,
        failure_count: int,
    ) -> None:
        self.tool_name = tool_name
        self.opened_at_ms = opened_at_ms
        self.retry_after_ms = retry_after_ms
        self.failure_count = failure_count
        super().__init__(
            f"Circuit breaker OPEN for tool '{tool_name}' "
            f"(failures={failure_count}, retry_after_ms={retry_after_ms})"
        )


# ---------------------------------------------------------------------------
# SQLite Write-Ahead Idempotency Ledger
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class WALJournalEntry:
    """Single durable entry in the SQLite write-ahead idempotency journal."""

    seq: int
    idempotency_key: str
    tool_name: str
    payload_hash: str
    phase: str  # "intent" | "committed" | "failed" | "replayed"
    timestamp_ms: int
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "idempotency_key": self.idempotency_key,
            "tool_name": self.tool_name,
            "payload_hash": self.payload_hash,
            "phase": self.phase,
            "timestamp_ms": self.timestamp_ms,
            "detail": self.detail,
        }


class SQLiteWALStore:
    """SQLite write-ahead idempotency ledger surviving process restarts.

    Uses SQLite WAL journal mode (`PRAGMA journal_mode=WAL`) and maintains both:
    - `idempotency_ledger`: durable latest state per idempotency key
    - `wal_journal`: append-only intent and commit transitions for crash recovery
    """

    def __init__(
        self,
        path: str | Path,
        *,
        synchronous: Literal["NORMAL", "FULL"] = "NORMAL",
        busy_timeout_ms: int = 5000,
    ) -> None:
        if synchronous not in ("NORMAL", "FULL"):
            raise ValueError("synchronous must be 'NORMAL' or 'FULL'")
        if busy_timeout_ms < 0:
            raise ValueError("busy_timeout_ms must be >= 0")

        self._raw_path = str(path)
        self._is_memory = self._raw_path == ":memory:"
        self._path = Path(self._raw_path) if not self._is_memory else Path(":memory:")
        if not self._is_memory:
            self._path.parent.mkdir(parents=True, exist_ok=True)

        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            self._raw_path,
            check_same_thread=False,
            isolation_level=None,
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
        self._journal_mode = str(
            self._conn.execute("PRAGMA journal_mode = WAL").fetchone()[0]
        ).lower()
        self._conn.execute(f"PRAGMA synchronous = {synchronous}")
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS idempotency_ledger (
                    idempotency_key TEXT PRIMARY KEY,
                    tool_name TEXT NOT NULL,
                    payload_hash TEXT NOT NULL,
                    status TEXT NOT NULL,
                    record_json TEXT,
                    created_at_ms INTEGER NOT NULL,
                    completed_at_ms INTEGER NOT NULL,
                    updated_at_ms INTEGER NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_ledger_status
                    ON idempotency_ledger(status);

                CREATE TABLE IF NOT EXISTS wal_journal (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    idempotency_key TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    payload_hash TEXT NOT NULL,
                    phase TEXT NOT NULL,
                    timestamp_ms INTEGER NOT NULL,
                    detail_json TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_wal_key
                    ON wal_journal(idempotency_key, seq);
                """
            )

    @property
    def path(self) -> Path:
        return self._path

    @property
    def journal_mode(self) -> str:
        return self._journal_mode

    def begin_intent(
        self,
        idempotency_key: str,
        tool_name: str,
        payload_hash: str,
        timestamp_ms: int,
    ) -> None:
        """Persist a write-ahead intent marker before executing a side-effecting tool."""
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                self._conn.execute(
                    """
                    INSERT INTO idempotency_ledger (
                        idempotency_key, tool_name, payload_hash, status,
                        record_json, created_at_ms, completed_at_ms, updated_at_ms
                    ) VALUES (?, ?, ?, 'in_flight', NULL, ?, 0, ?)
                    ON CONFLICT(idempotency_key) DO UPDATE SET
                        status = 'in_flight',
                        updated_at_ms = excluded.updated_at_ms
                    WHERE idempotency_ledger.status = 'failed'
                    """,
                    (idempotency_key, tool_name, payload_hash, timestamp_ms, timestamp_ms),
                )
                self._conn.execute(
                    """
                    INSERT INTO wal_journal (
                        idempotency_key, tool_name, payload_hash, phase, timestamp_ms, detail_json
                    ) VALUES (?, ?, ?, 'intent', ?, '{}')
                    """,
                    (idempotency_key, tool_name, payload_hash, timestamp_ms),
                )
                self._conn.execute("COMMIT")
            except Exception:
                self._conn.execute("ROLLBACK")
                raise

    def get(self, idempotency_key: str) -> ExecutionRecord | None:
        """Fetch a completed ExecutionRecord by key, ignoring uncommitted in-flight intents."""
        with self._lock:
            row = self._conn.execute(
                """
                SELECT status, record_json
                FROM idempotency_ledger
                WHERE idempotency_key = ?
                """,
                (idempotency_key,),
            ).fetchone()
            if row is None or row["record_json"] is None:
                return None
            return ExecutionRecord.from_dict(json.loads(row["record_json"]))

    def put(self, record: ExecutionRecord) -> None:
        """Atomically persist a completed or replayed ExecutionRecord and append WAL journal entry."""
        serialized = canonical_json(record.to_dict())
        updated_at = record.completed_at_ms or record.created_at_ms
        if record.replayed_count > 0:
            phase = "replayed"
        elif record.status == "succeeded":
            phase = "committed"
        else:
            phase = "failed"
        detail = canonical_json(
            {
                "status": record.status,
                "attempts": len(record.attempts),
                "replayed_count": record.replayed_count,
                "error_type": record.error_type,
            }
        )

        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                self._conn.execute(
                    """
                    INSERT INTO idempotency_ledger (
                        idempotency_key, tool_name, payload_hash, status,
                        record_json, created_at_ms, completed_at_ms, updated_at_ms
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(idempotency_key) DO UPDATE SET
                        tool_name = excluded.tool_name,
                        payload_hash = excluded.payload_hash,
                        status = excluded.status,
                        record_json = excluded.record_json,
                        created_at_ms = excluded.created_at_ms,
                        completed_at_ms = excluded.completed_at_ms,
                        updated_at_ms = excluded.updated_at_ms
                    """,
                    (
                        record.idempotency_key,
                        record.tool_name,
                        record.payload_hash,
                        record.status,
                        serialized,
                        record.created_at_ms,
                        record.completed_at_ms,
                        updated_at,
                    ),
                )
                self._conn.execute(
                    """
                    INSERT INTO wal_journal (
                        idempotency_key, tool_name, payload_hash, phase, timestamp_ms, detail_json
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record.idempotency_key,
                        record.tool_name,
                        record.payload_hash,
                        phase,
                        updated_at,
                        detail,
                    ),
                )
                self._conn.execute("COMMIT")
            except Exception:
                self._conn.execute("ROLLBACK")
                raise

    def keys(self) -> list[str]:
        """Return sorted list of completed idempotency keys."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT idempotency_key
                FROM idempotency_ledger
                WHERE record_json IS NOT NULL
                ORDER BY idempotency_key ASC
                """
            ).fetchall()
            return [str(r["idempotency_key"]) for r in rows]

    def list_in_flight(self) -> list[dict[str, Any]]:
        """Return uncommitted write-ahead intents (useful for crash recovery after restart)."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT idempotency_key, tool_name, payload_hash, created_at_ms, updated_at_ms
                FROM idempotency_ledger
                WHERE status = 'in_flight'
                ORDER BY created_at_ms ASC, idempotency_key ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def list_failed(self) -> list[ExecutionRecord]:
        """Return all persisted failed execution records ordered by idempotency key."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT record_json
                FROM idempotency_ledger
                WHERE status = 'failed' AND record_json IS NOT NULL
                ORDER BY idempotency_key ASC
                """
            ).fetchall()
            return [ExecutionRecord.from_dict(json.loads(r["record_json"])) for r in rows]

    def journal_entries(self, idempotency_key: str | None = None) -> list[WALJournalEntry]:
        """Return append-only WAL journal entries, optionally filtered by idempotency key."""
        with self._lock:
            if idempotency_key is None:
                rows = self._conn.execute(
                    "SELECT * FROM wal_journal ORDER BY seq ASC"
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM wal_journal WHERE idempotency_key = ? ORDER BY seq ASC",
                    (idempotency_key,),
                ).fetchall()
            return [
                WALJournalEntry(
                    seq=int(r["seq"]),
                    idempotency_key=str(r["idempotency_key"]),
                    tool_name=str(r["tool_name"]),
                    payload_hash=str(r["payload_hash"]),
                    phase=str(r["phase"]),
                    timestamp_ms=int(r["timestamp_ms"]),
                    detail=json.loads(r["detail_json"]),
                )
                for r in rows
            ]

    def to_dict(self) -> dict[str, Any]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT idempotency_key, record_json
                FROM idempotency_ledger
                WHERE record_json IS NOT NULL
                ORDER BY idempotency_key ASC
                """
            ).fetchall()
            return {
                str(r["idempotency_key"]): json.loads(r["record_json"]) for r in rows
            }

    def checkpoint(self) -> tuple[int, int, int]:
        """Run a WAL truncate checkpoint and return `(busy, log_frames, checkpointed_frames)`."""
        with self._lock:
            row = self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            return (int(row[0]), int(row[1]), int(row[2]))

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> SQLiteWALStore:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()


# ---------------------------------------------------------------------------
# Jittered Exponential Backoff Policy
# ---------------------------------------------------------------------------


JitterMode = Literal["full", "equal", "decorrelated", "symmetric"]


@dataclass(frozen=True)
class JitteredBackoffPolicy:
    """Deterministic jittered exponential backoff policy supporting full, equal, decorrelated, and symmetric modes."""

    max_attempts: int = 3
    base_delay_ms: int = 100
    max_delay_ms: int = 5000
    backoff_factor: float = 2.0
    jitter_mode: JitterMode = "equal"
    jitter_ratio: float = 0.25
    retryable_errors: tuple[str, ...] = DEFAULT_RETRYABLE_ERRORS

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if self.base_delay_ms < 0:
            raise ValueError("base_delay_ms must be >= 0")
        if self.max_delay_ms < self.base_delay_ms:
            raise ValueError("max_delay_ms must be >= base_delay_ms")
        if self.backoff_factor < 1.0:
            raise ValueError("backoff_factor must be >= 1.0")
        if self.jitter_mode not in ("full", "equal", "decorrelated", "symmetric"):
            raise ValueError(f"Unsupported jitter_mode: {self.jitter_mode!r}")
        if not (0.0 <= self.jitter_ratio <= 1.0):
            raise ValueError("jitter_ratio must be between 0.0 and 1.0")

    def is_retryable(self, exc: BaseException) -> bool:
        if isinstance(exc, (PermanentToolError, CircuitBreakerOpenError)):
            return False
        if isinstance(exc, TransientToolError):
            return True
        return type(exc).__name__ in self.retryable_errors

    @staticmethod
    def _unit_sample(seed_key: str, attempt: int) -> float:
        digest = hashlib.sha256(f"{seed_key}:{attempt}".encode("utf-8")).digest()
        return int.from_bytes(digest[:8], "big") / float(2**64 - 1)

    def compute_delay_ms(
        self,
        attempt: int,
        seed_key: str = "",
        *,
        prev_delay_ms: int | None = None,
    ) -> int:
        """Compute deterministic jittered backoff delay in ms for a 1-indexed failed attempt."""
        if attempt < 1:
            raise ValueError("attempt must be >= 1")
        if self.base_delay_ms == 0 or self.max_delay_ms == 0:
            return 0

        raw = self.base_delay_ms * (self.backoff_factor ** (attempt - 1))
        cap = min(float(self.max_delay_ms), raw)
        u = self._unit_sample(seed_key, attempt)

        if self.jitter_mode == "full":
            delay = u * cap
        elif self.jitter_mode == "equal":
            half = cap * 0.5
            delay = half + (u * half)
        elif self.jitter_mode == "decorrelated":
            prev = float(self.base_delay_ms if prev_delay_ms is None else max(self.base_delay_ms, prev_delay_ms))
            upper = min(float(self.max_delay_ms), prev * 3.0)
            lower = min(float(self.base_delay_ms), upper)
            delay = lower + u * (upper - lower)
        else:  # "symmetric"
            signed = (u * 2.0) - 1.0
            delay = cap * (1.0 + signed * self.jitter_ratio)

        bounded = max(0.0, min(float(self.max_delay_ms), delay))
        return int(round(bounded))

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_attempts": self.max_attempts,
            "base_delay_ms": self.base_delay_ms,
            "max_delay_ms": self.max_delay_ms,
            "backoff_factor": self.backoff_factor,
            "jitter_mode": self.jitter_mode,
            "jitter_ratio": self.jitter_ratio,
            "retryable_errors": list(self.retryable_errors),
        }


# ---------------------------------------------------------------------------
# Circuit Breaker
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CircuitBreakerConfig:
    """Configuration for a deterministic three-state circuit breaker."""

    failure_threshold: int = 5
    recovery_timeout_ms: int = 30_000
    half_open_max_calls: int = 1
    success_threshold: int = 1

    def __post_init__(self) -> None:
        if self.failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        if self.recovery_timeout_ms < 0:
            raise ValueError("recovery_timeout_ms must be >= 0")
        if self.half_open_max_calls < 1:
            raise ValueError("half_open_max_calls must be >= 1")
        if self.success_threshold < 1:
            raise ValueError("success_threshold must be >= 1")


class CircuitBreaker:
    """Deterministic CLOSED -> OPEN -> HALF_OPEN circuit breaker driven by an injected Clock."""

    def __init__(
        self,
        config: CircuitBreakerConfig | None = None,
        *,
        clock: Clock | None = None,
        name: str = "default",
    ) -> None:
        self.config = config if config is not None else CircuitBreakerConfig()
        self._clock: Clock = clock if clock is not None else VirtualClock()
        self.name = name
        self._state: str = "closed"
        self._failure_count: int = 0
        self._success_count: int = 0
        self._opened_at_ms: int | None = None
        self._half_open_in_flight: int = 0

    def _refresh_state(self, now_ms: int) -> None:
        if self._state == "open" and self._opened_at_ms is not None:
            elapsed = now_ms - self._opened_at_ms
            if elapsed >= self.config.recovery_timeout_ms:
                self._state = "half_open"
                self._success_count = 0
                self._half_open_in_flight = 0

    @property
    def state(self) -> str:
        self._refresh_state(self._clock.now_ms())
        return self._state

    def check_request(self, tool_name: str | None = None) -> None:
        """Gate an outgoing execution; raises CircuitBreakerOpenError if blocked."""
        now_ms = self._clock.now_ms()
        self._refresh_state(now_ms)
        target = tool_name or self.name

        if self._state == "open":
            opened_at = self._opened_at_ms if self._opened_at_ms is not None else now_ms
            retry_after = max(0, self.config.recovery_timeout_ms - (now_ms - opened_at))
            raise CircuitBreakerOpenError(
                target,
                opened_at_ms=opened_at,
                retry_after_ms=retry_after,
                failure_count=self._failure_count,
            )

        if self._state == "half_open":
            if self._half_open_in_flight >= self.config.half_open_max_calls:
                opened_at = self._opened_at_ms if self._opened_at_ms is not None else now_ms
                raise CircuitBreakerOpenError(
                    target,
                    opened_at_ms=opened_at,
                    retry_after_ms=0,
                    failure_count=self._failure_count,
                )
            self._half_open_in_flight += 1

    def record_success(self) -> None:
        """Record a successful tool call and close the breaker if recovery threshold is met."""
        if self._state == "half_open":
            self._half_open_in_flight = max(0, self._half_open_in_flight - 1)
            self._success_count += 1
            if self._success_count >= self.config.success_threshold:
                self._state = "closed"
                self._failure_count = 0
                self._success_count = 0
                self._opened_at_ms = None
        else:
            self._failure_count = 0

    def record_failure(self) -> None:
        """Record a failed tool call and trip OPEN if failure threshold is reached."""
        now_ms = self._clock.now_ms()
        if self._state == "half_open":
            self._half_open_in_flight = max(0, self._half_open_in_flight - 1)
            self._state = "open"
            self._failure_count += 1
            self._success_count = 0
            self._opened_at_ms = now_ms
            return

        self._failure_count += 1
        if self._failure_count >= self.config.failure_threshold:
            self._state = "open"
            self._opened_at_ms = now_ms

    def reset(self) -> None:
        """Reset breaker back to CLOSED state."""
        self._state = "closed"
        self._failure_count = 0
        self._success_count = 0
        self._opened_at_ms = None
        self._half_open_in_flight = 0

    def snapshot(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "state": self.state,
            "failure_count": self._failure_count,
            "success_count": self._success_count,
            "opened_at_ms": self._opened_at_ms,
        }


# ---------------------------------------------------------------------------
# Dead-Letter Queue (DLQ) & JSONL Exporter
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DeadLetterEntry:
    """Structured record of a terminally failed or circuit-rejected execution."""

    idempotency_key: str
    tool_name: str
    payload_hash: str
    error_type: str
    error_message: str
    attempts_made: int
    total_backoff_ms: int
    failed_at_ms: int
    payload: Any = None
    circuit_state: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "idempotency_key": self.idempotency_key,
            "tool_name": self.tool_name,
            "payload_hash": self.payload_hash,
            "error_type": self.error_type,
            "error_message": self.error_message,
            "attempts_made": self.attempts_made,
            "total_backoff_ms": self.total_backoff_ms,
            "failed_at_ms": self.failed_at_ms,
            "payload": self.payload,
            "circuit_state": self.circuit_state,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DeadLetterEntry:
        return cls(
            idempotency_key=str(data["idempotency_key"]),
            tool_name=str(data["tool_name"]),
            payload_hash=str(data["payload_hash"]),
            error_type=str(data["error_type"]),
            error_message=str(data["error_message"]),
            attempts_made=int(data["attempts_made"]),
            total_backoff_ms=int(data.get("total_backoff_ms", 0)),
            failed_at_ms=int(data.get("failed_at_ms", 0)),
            payload=data.get("payload"),
            circuit_state=data.get("circuit_state"),
            metadata=dict(data.get("metadata", {})),
        )

    def to_jsonl_line(self) -> str:
        return canonical_json(self.to_dict())


class DeadLetterQueue:
    """Append-only dead-letter queue with atomic JSONL export and SHA-256 receipts."""

    def __init__(self, entries: list[DeadLetterEntry] | None = None) -> None:
        self._entries: list[DeadLetterEntry] = list(entries) if entries else []

    def append(self, entry: DeadLetterEntry) -> DeadLetterEntry:
        self._entries.append(entry)
        return entry

    def record_execution_failure(
        self,
        record: ExecutionRecord,
        *,
        payload: Any = None,
        circuit_state: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> DeadLetterEntry:
        entry = DeadLetterEntry(
            idempotency_key=record.idempotency_key,
            tool_name=record.tool_name,
            payload_hash=record.payload_hash,
            error_type=record.error_type or "UnknownError",
            error_message=record.error_message or "execution failed",
            attempts_made=len(record.attempts),
            total_backoff_ms=record.total_backoff_ms,
            failed_at_ms=record.completed_at_ms,
            payload=payload,
            circuit_state=circuit_state,
            metadata=dict(metadata) if metadata else {},
        )
        return self.append(entry)

    @property
    def entries(self) -> tuple[DeadLetterEntry, ...]:
        return tuple(self._entries)

    def __len__(self) -> int:
        return len(self._entries)

    def to_jsonl(self) -> str:
        if not self._entries:
            return ""
        return "\n".join(e.to_jsonl_line() for e in self._entries) + "\n"

    @classmethod
    def from_jsonl(cls, text: str) -> DeadLetterQueue:
        entries: list[DeadLetterEntry] = []
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            entries.append(DeadLetterEntry.from_dict(json.loads(stripped)))
        return cls(entries)

    def export_jsonl(self, path: str | Path, *, append: bool = False) -> dict[str, Any]:
        """Export DLQ entries to a JSONL file atomically (or append) and return a receipt."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        content = self.to_jsonl()
        raw_bytes = content.encode("utf-8")

        if append and target.exists():
            with target.open("ab") as handle:
                handle.write(raw_bytes)
            final_bytes = target.read_bytes()
        else:
            fd, tmp_path = tempfile.mkstemp(
                dir=str(target.parent),
                prefix=".dlq_export_",
                suffix=".tmp",
            )
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(raw_bytes)
                os.replace(tmp_path, target)
            except Exception:
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
                raise
            final_bytes = raw_bytes

        return {
            "path": str(target),
            "exported_count": len(self._entries),
            "bytes_written": len(raw_bytes),
            "sha256": hashlib.sha256(final_bytes).hexdigest(),
        }

    @classmethod
    def load_jsonl(cls, path: str | Path) -> DeadLetterQueue:
        return cls.from_jsonl(Path(path).read_text(encoding="utf-8"))

    @classmethod
    def export_failed_from_store(
        cls,
        store: InMemoryStore | SQLiteWALStore,
        path: str | Path,
    ) -> dict[str, Any]:
        """Scan any idempotency store for failed records and export them to a DLQ JSONL file."""
        dlq = cls()
        if isinstance(store, SQLiteWALStore):
            failed_records = store.list_failed()
        else:
            failed_records = []
            for key in store.keys():
                rec = store.get(key)
                if rec is not None and rec.status == "failed":
                    failed_records.append(rec)

        for rec in failed_records:
            dlq.record_execution_failure(rec)
        return dlq.export_jsonl(path)


# ---------------------------------------------------------------------------
# Resilient Idempotent Runner
# ---------------------------------------------------------------------------


class ResilientIdempotentRunner:
    """Idempotent tool runner with SQLite WAL intent logging, jittered backoff, circuit breakers, and DLQ capture."""

    def __init__(
        self,
        *,
        store: SQLiteWALStore | InMemoryStore | None = None,
        policy: JitteredBackoffPolicy | RetryPolicy | None = None,
        circuit_config: CircuitBreakerConfig | None = None,
        clock: Clock | None = None,
        replay_log: ReplayLog | None = None,
        dlq: DeadLetterQueue | None = None,
        namespace: str = "default",
    ) -> None:
        if not isinstance(namespace, str) or not namespace.strip():
            raise ValueError("namespace must be a non-empty string")
        self.store: SQLiteWALStore | InMemoryStore = (
            store if store is not None else InMemoryStore()
        )
        self.policy: JitteredBackoffPolicy | RetryPolicy = (
            policy if policy is not None else JitteredBackoffPolicy()
        )
        self.circuit_config = (
            circuit_config if circuit_config is not None else CircuitBreakerConfig()
        )
        self.clock: Clock = clock if clock is not None else VirtualClock()
        self.replay_log = replay_log if replay_log is not None else ReplayLog()
        self.dlq = dlq if dlq is not None else DeadLetterQueue()
        self.namespace = namespace
        self._breakers: dict[str, CircuitBreaker] = {}

    def breaker_for(self, tool_name: str) -> CircuitBreaker:
        if tool_name not in self._breakers:
            self._breakers[tool_name] = CircuitBreaker(
                self.circuit_config,
                clock=self.clock,
                name=tool_name,
            )
        return self._breakers[tool_name]

    def execute(
        self,
        tool_name: str,
        fn: Callable[[Any], Any],
        payload: Any,
        *,
        idempotency_key: str | None = None,
        policy: JitteredBackoffPolicy | RetryPolicy | None = None,
        retry_on_cached_failure: bool = False,
        raise_on_error: bool = False,
        capture_payload_in_dlq: bool = True,
    ) -> ExecutionResult:
        """Execute a tool with WAL intent tracking, cache replay, circuit breaker protection, jittered backoff, and DLQ capture."""
        if not callable(fn):
            raise TypeError("fn must be callable")

        active_policy = policy if policy is not None else self.policy
        payload_hash = compute_payload_hash(tool_name, payload)
        key = (
            idempotency_key
            if idempotency_key is not None
            else compute_idempotency_key(tool_name, payload, namespace=self.namespace)
        )
        if not isinstance(key, str) or not key.strip():
            raise ValueError("idempotency_key must be a non-empty string")

        # 1. Check durable idempotency store first (cache hits bypass open circuit breaker)
        existing = self.store.get(key)
        if existing is not None:
            if existing.tool_name != tool_name or existing.payload_hash != payload_hash:
                self.replay_log.append(
                    event_type="conflict_detected",
                    timestamp_ms=self.clock.now_ms(),
                    idempotency_key=key,
                    tool_name=tool_name,
                    attempt=0,
                    detail={
                        "expected_tool": existing.tool_name,
                        "expected_payload_hash": existing.payload_hash,
                        "actual_payload_hash": payload_hash,
                    },
                )
                raise IdempotencyConflictError(key, existing.payload_hash, payload_hash)

            if existing.status == "succeeded" or not retry_on_cached_failure:
                existing.replayed_count += 1
                self.store.put(existing)
                self.replay_log.append(
                    event_type="cache_hit",
                    timestamp_ms=self.clock.now_ms(),
                    idempotency_key=key,
                    tool_name=tool_name,
                    attempt=len(existing.attempts),
                    detail={
                        "cached_status": existing.status,
                        "replayed_count": existing.replayed_count,
                    },
                )
                if existing.status == "failed" and raise_on_error:
                    raise MaxRetriesExceededError(
                        tool_name,
                        len(existing.attempts),
                        existing.error_message or "cached failure",
                    )
                return ExecutionResult(
                    idempotency_key=key,
                    tool_name=tool_name,
                    payload_hash=payload_hash,
                    status=existing.status,
                    value=existing.result,
                    from_cache=True,
                    attempts_made=len(existing.attempts),
                    total_backoff_ms=existing.total_backoff_ms,
                    error_type=existing.error_type,
                    error_message=existing.error_message,
                )

        # 2. Check per-tool circuit breaker before writing WAL intent or invoking tool
        breaker = self.breaker_for(tool_name)
        try:
            breaker.check_request(tool_name)
        except CircuitBreakerOpenError as cb_err:
            now_ms = self.clock.now_ms()
            self.replay_log.append(
                event_type="circuit_open_rejected",
                timestamp_ms=now_ms,
                idempotency_key=key,
                tool_name=tool_name,
                attempt=0,
                detail={
                    "retry_after_ms": cb_err.retry_after_ms,
                    "failure_count": cb_err.failure_count,
                },
            )
            self.dlq.append(
                DeadLetterEntry(
                    idempotency_key=key,
                    tool_name=tool_name,
                    payload_hash=payload_hash,
                    error_type="CircuitBreakerOpenError",
                    error_message=str(cb_err),
                    attempts_made=0,
                    total_backoff_ms=0,
                    failed_at_ms=now_ms,
                    payload=payload if capture_payload_in_dlq else None,
                    circuit_state="open",
                    metadata={"retry_after_ms": cb_err.retry_after_ms},
                )
            )
            if raise_on_error:
                raise
            return ExecutionResult(
                idempotency_key=key,
                tool_name=tool_name,
                payload_hash=payload_hash,
                status="failed",
                value=None,
                from_cache=False,
                attempts_made=0,
                total_backoff_ms=0,
                error_type="CircuitBreakerOpenError",
                error_message=str(cb_err),
            )

        # 3. Record write-ahead intent if store supports it
        created_at = self.clock.now_ms()
        if isinstance(self.store, SQLiteWALStore):
            self.store.begin_intent(key, tool_name, payload_hash, created_at)

        attempts: list[AttemptRecord] = []
        total_backoff_ms = 0
        prev_delay_ms: int | None = None
        last_exc: Exception | None = None

        for attempt in range(1, active_policy.max_attempts + 1):
            started_at = self.clock.now_ms()
            self.replay_log.append(
                event_type="attempt_started",
                timestamp_ms=started_at,
                idempotency_key=key,
                tool_name=tool_name,
                attempt=attempt,
                detail={"max_attempts": active_policy.max_attempts},
            )
            try:
                value = fn(payload)
                canonical_json(value)
                finished_at = self.clock.now_ms()
                breaker.record_success()
                attempts.append(
                    AttemptRecord(
                        attempt=attempt,
                        status="succeeded",
                        started_at_ms=started_at,
                        finished_at_ms=finished_at,
                        duration_ms=max(0, finished_at - started_at),
                    )
                )
                record = ExecutionRecord(
                    idempotency_key=key,
                    tool_name=tool_name,
                    payload_hash=payload_hash,
                    status="succeeded",
                    result=value,
                    attempts=attempts,
                    total_backoff_ms=total_backoff_ms,
                    created_at_ms=created_at,
                    completed_at_ms=finished_at,
                )
                self.store.put(record)
                self.replay_log.append(
                    event_type="execution_succeeded",
                    timestamp_ms=finished_at,
                    idempotency_key=key,
                    tool_name=tool_name,
                    attempt=attempt,
                    detail={"total_backoff_ms": total_backoff_ms},
                )
                return ExecutionResult(
                    idempotency_key=key,
                    tool_name=tool_name,
                    payload_hash=payload_hash,
                    status="succeeded",
                    value=value,
                    from_cache=False,
                    attempts_made=attempt,
                    total_backoff_ms=total_backoff_ms,
                )
            except Exception as exc:
                last_exc = exc
                finished_at = self.clock.now_ms()
                retryable = active_policy.is_retryable(exc)
                will_retry = retryable and attempt < active_policy.max_attempts
                if will_retry:
                    if isinstance(active_policy, JitteredBackoffPolicy):
                        delay_ms = active_policy.compute_delay_ms(
                            attempt,
                            seed_key=key,
                            prev_delay_ms=prev_delay_ms,
                        )
                    else:
                        delay_ms = active_policy.compute_delay_ms(attempt, seed_key=key)
                    prev_delay_ms = delay_ms
                else:
                    delay_ms = 0

                attempts.append(
                    AttemptRecord(
                        attempt=attempt,
                        status="failed",
                        started_at_ms=started_at,
                        finished_at_ms=finished_at,
                        duration_ms=max(0, finished_at - started_at),
                        error_type=type(exc).__name__,
                        error_message=str(exc),
                        retryable=retryable,
                        backoff_delay_ms=delay_ms,
                    )
                )
                self.replay_log.append(
                    event_type="attempt_failed",
                    timestamp_ms=finished_at,
                    idempotency_key=key,
                    tool_name=tool_name,
                    attempt=attempt,
                    detail={
                        "error_type": type(exc).__name__,
                        "error_message": str(exc),
                        "retryable": retryable,
                    },
                )
                if will_retry:
                    total_backoff_ms += delay_ms
                    self.replay_log.append(
                        event_type="backoff_scheduled",
                        timestamp_ms=finished_at,
                        idempotency_key=key,
                        tool_name=tool_name,
                        attempt=attempt,
                        detail={"delay_ms": delay_ms},
                    )
                    self.clock.sleep_ms(delay_ms)
                else:
                    break

        completed_at = self.clock.now_ms()
        breaker.record_failure()
        err_type = type(last_exc).__name__ if last_exc is not None else "UnknownError"
        err_msg = str(last_exc) if last_exc is not None else "execution failed"
        failed_record = ExecutionRecord(
            idempotency_key=key,
            tool_name=tool_name,
            payload_hash=payload_hash,
            status="failed",
            result=None,
            error_type=err_type,
            error_message=err_msg,
            attempts=attempts,
            total_backoff_ms=total_backoff_ms,
            created_at_ms=created_at,
            completed_at_ms=completed_at,
        )
        self.store.put(failed_record)
        self.dlq.record_execution_failure(
            failed_record,
            payload=payload if capture_payload_in_dlq else None,
            circuit_state=breaker.state,
        )
        self.replay_log.append(
            event_type="execution_failed",
            timestamp_ms=completed_at,
            idempotency_key=key,
            tool_name=tool_name,
            attempt=len(attempts),
            detail={
                "error_type": err_type,
                "error_message": err_msg,
                "total_backoff_ms": total_backoff_ms,
                "circuit_state": breaker.state,
            },
        )
        if raise_on_error:
            if isinstance(last_exc, PermanentToolError):
                raise last_exc
            raise MaxRetriesExceededError(tool_name, len(attempts), err_msg) from last_exc

        return ExecutionResult(
            idempotency_key=key,
            tool_name=tool_name,
            payload_hash=payload_hash,
            status="failed",
            value=None,
            from_cache=False,
            attempts_made=len(attempts),
            total_backoff_ms=total_backoff_ms,
            error_type=err_type,
            error_message=err_msg,
        )


# ---------------------------------------------------------------------------
# Deterministic Scale / Stress Benchmark
# ---------------------------------------------------------------------------


def run_benchmark(operations: int = 200) -> dict[str, Any]:
    """Run a fast deterministic SQLite WAL + circuit breaker + DLQ stress benchmark."""
    if operations < 10:
        raise ValueError("operations must be >= 10")

    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="idempotent_bench_") as tmpdir:
        db_path = Path(tmpdir) / "ledger.sqlite3"
        dlq_path = Path(tmpdir) / "dlq.jsonl"
        clock = VirtualClock(initial_ms=1_000, step_ms=1)
        policy = JitteredBackoffPolicy(
            max_attempts=3,
            base_delay_ms=25,
            max_delay_ms=250,
            backoff_factor=2.0,
            jitter_mode="equal",
        )
        cb_config = CircuitBreakerConfig(
            failure_threshold=4,
            recovery_timeout_ms=500,
            half_open_max_calls=1,
            success_threshold=1,
        )

        store = SQLiteWALStore(db_path, synchronous="NORMAL")
        wal_mode = store.journal_mode
        runner = ResilientIdempotentRunner(
            store=store,
            policy=policy,
            circuit_config=cb_config,
            clock=clock,
            namespace="bench",
        )

        flaky_attempts: dict[int, int] = {}

        def payment_tool(payload: dict[str, Any]) -> dict[str, Any]:
            idx = int(payload["idx"])
            mode = payload["mode"]
            if mode == "flaky":
                flaky_attempts[idx] = flaky_attempts.get(idx, 0) + 1
                if flaky_attempts[idx] == 1:
                    raise TransientToolError(f"transient timeout on {idx}")
            elif mode == "fail":
                raise PermanentToolError(f"rejected invoice {idx}")
            return {"ok": True, "idx": idx}

        succeeded = 0
        cache_hits = 0
        retried = 0
        failed = 0
        circuit_rejected = 0
        persisted_keys: list[str] = []

        for i in range(operations):
            if i % 5 == 0 and persisted_keys:
                # Replay an existing succeeded key to exercise WAL-backed cache hit
                replay_idx = i - 1
                res = runner.execute(
                    "charge",
                    payment_tool,
                    {"idx": replay_idx, "mode": "ok"},
                )
            elif i % 17 == 0:
                # Exercise failing tool to trip circuit breaker and populate DLQ
                res = runner.execute(
                    "unreliable_webhook",
                    payment_tool,
                    {"idx": i, "mode": "fail"},
                )
            elif i % 7 == 0:
                # Exercise transient retry with jittered exponential backoff
                res = runner.execute(
                    "charge",
                    payment_tool,
                    {"idx": i, "mode": "flaky"},
                )
            else:
                res = runner.execute(
                    "charge",
                    payment_tool,
                    {"idx": i, "mode": "ok"},
                )

            if res.from_cache:
                cache_hits += 1
            elif res.status == "succeeded":
                succeeded += 1
                if res.attempts_made > 1:
                    retried += 1
                if i % 5 != 0 and i % 7 != 0 and i % 17 != 0:
                    persisted_keys.append(res.idempotency_key)
            else:
                if res.error_type == "CircuitBreakerOpenError":
                    circuit_rejected += 1
                else:
                    failed += 1

        dlq_receipt = runner.dlq.export_jsonl(dlq_path)
        replay_digest = runner.replay_log.compute_digest()
        store.checkpoint()
        store.close()

        # Reopen SQLite WAL ledger to verify persistence across restarts
        with SQLiteWALStore(db_path, synchronous="NORMAL") as reopened:
            sample_keys = persisted_keys[:20]
            restart_verified = sum(
                1 for k in sample_keys if reopened.get(k) is not None
            )
            total_ledger_keys = len(reopened.keys())

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    ops_per_sec = operations / max(elapsed_ms / 1000.0, 1e-9)

    return {
        "benchmark": "idempotent-runner-wal-cb-dlq",
        "operations": operations,
        "elapsed_ms": round(elapsed_ms, 3),
        "ops_per_sec": round(ops_per_sec, 1),
        "sqlite_wal_mode": wal_mode,
        "ledger_keys": total_ledger_keys,
        "restart_verified_keys": restart_verified,
        "succeeded": succeeded,
        "cache_hits": cache_hits,
        "retried": retried,
        "failed": failed,
        "circuit_rejected": circuit_rejected,
        "dlq_exported_count": dlq_receipt["exported_count"],
        "dlq_sha256": dlq_receipt["sha256"],
        "replay_digest": replay_digest,
    }
