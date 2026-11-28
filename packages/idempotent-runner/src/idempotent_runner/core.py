"""Core implementation for retry-safe, idempotent tool execution with deterministic replay logs."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class IdempotentRunnerError(Exception):
    """Base error for idempotent_runner."""


class IdempotencyConflictError(IdempotentRunnerError):
    """Raised when an explicit idempotency key is reused with a different tool or payload."""

    def __init__(self, key: str, expected_hash: str, actual_hash: str) -> None:
        self.key = key
        self.expected_hash = expected_hash
        self.actual_hash = actual_hash
        super().__init__(
            f"Idempotency key conflict for '{key}': "
            f"expected payload hash {expected_hash}, got {actual_hash}"
        )


class TransientToolError(IdempotentRunnerError):
    """Error indicating a temporary failure that is safe to retry."""


class PermanentToolError(IdempotentRunnerError):
    """Error indicating a non-retryable failure."""


class MaxRetriesExceededError(IdempotentRunnerError):
    """Raised when all configured retry attempts are exhausted and raise_on_error=True."""

    def __init__(self, tool_name: str, attempts: int, last_error: str) -> None:
        self.tool_name = tool_name
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(
            f"Tool '{tool_name}' failed after {attempts} attempt(s): {last_error}"
        )


# ---------------------------------------------------------------------------
# Canonicalization & Hashing
# ---------------------------------------------------------------------------


def canonical_json(data: Any) -> str:
    """Serialize JSON-compatible data deterministically with sorted keys and compact separators."""
    try:
        return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Payload is not JSON-serializable: {exc}") from exc


def compute_payload_hash(tool_name: str, payload: Any) -> str:
    """Compute a stable SHA-256 fingerprint for a (tool_name, payload) pair."""
    if not isinstance(tool_name, str) or not tool_name.strip():
        raise ValueError("tool_name must be a non-empty string")
    raw = canonical_json({"tool": tool_name, "payload": payload}).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def compute_idempotency_key(
    tool_name: str,
    payload: Any,
    *,
    namespace: str = "default",
) -> str:
    """Derive a deterministic idempotency key from namespace, tool name, and canonical payload."""
    if not isinstance(namespace, str) or not namespace.strip():
        raise ValueError("namespace must be a non-empty string")
    payload_hash = compute_payload_hash(tool_name, payload)
    raw = f"{namespace}:{tool_name}:{payload_hash}".encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()[:32]
    return f"idem_{digest}"


# ---------------------------------------------------------------------------
# Clocks
# ---------------------------------------------------------------------------


class Clock(Protocol):
    """Minimal clock protocol supporting deterministic virtual time or system time."""

    def now_ms(self) -> int:
        """Return current timestamp in integer milliseconds."""
        ...

    def sleep_ms(self, duration_ms: int) -> None:
        """Advance or sleep for the given duration in milliseconds."""
        ...


class VirtualClock:
    """Deterministic virtual clock for repeatable tests, simulations, and replay verification."""

    def __init__(self, initial_ms: int = 0, step_ms: int = 0) -> None:
        if initial_ms < 0:
            raise ValueError("initial_ms must be >= 0")
        if step_ms < 0:
            raise ValueError("step_ms must be >= 0")
        self._now_ms = initial_ms
        self._step_ms = step_ms

    def now_ms(self) -> int:
        current = self._now_ms
        self._now_ms += self._step_ms
        return current

    def sleep_ms(self, duration_ms: int) -> None:
        if duration_ms < 0:
            raise ValueError("duration_ms must be >= 0")
        self._now_ms += duration_ms

    def advance_ms(self, delta_ms: int) -> None:
        if delta_ms < 0:
            raise ValueError("delta_ms must be >= 0")
        self._now_ms += delta_ms


class SystemClock:
    """Wall-clock backed implementation using time.monotonic_ns and time.sleep."""

    def __init__(self) -> None:
        self._origin_ns = time.monotonic_ns()

    def now_ms(self) -> int:
        return (time.monotonic_ns() - self._origin_ns) // 1_000_000

    def sleep_ms(self, duration_ms: int) -> None:
        if duration_ms < 0:
            raise ValueError("duration_ms must be >= 0")
        if duration_ms > 0:
            time.sleep(duration_ms / 1000.0)


# ---------------------------------------------------------------------------
# Retry Policy
# ---------------------------------------------------------------------------


DEFAULT_RETRYABLE_ERRORS: tuple[str, ...] = (
    "TransientToolError",
    "TimeoutError",
    "ConnectionError",
    "ConnectionResetError",
    "OSError",
)


@dataclass(frozen=True)
class RetryPolicy:
    """Configuration for bounded retries with capped exponential backoff and deterministic jitter."""

    max_attempts: int = 3
    base_delay_ms: int = 100
    max_delay_ms: int = 5000
    backoff_factor: float = 2.0
    jitter_ratio: float = 0.0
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
        if not (0.0 <= self.jitter_ratio <= 1.0):
            raise ValueError("jitter_ratio must be between 0.0 and 1.0")

    def is_retryable(self, exc: BaseException) -> bool:
        """Determine whether an exception should trigger another attempt."""
        if isinstance(exc, PermanentToolError):
            return False
        if isinstance(exc, TransientToolError):
            return True
        return type(exc).__name__ in self.retryable_errors

    def compute_delay_ms(self, attempt: int, seed_key: str = "") -> int:
        """Compute deterministic exponential backoff delay in ms for a 1-indexed failed attempt."""
        if attempt < 1:
            raise ValueError("attempt must be >= 1")
        raw_delay = self.base_delay_ms * (self.backoff_factor ** (attempt - 1))
        capped = min(float(self.max_delay_ms), raw_delay)
        if self.jitter_ratio == 0.0 or capped == 0.0:
            return int(round(capped))

        # Deterministic jitter derived from SHA-256 of (seed_key, attempt) in [-jitter, +jitter]
        digest = hashlib.sha256(f"{seed_key}:{attempt}".encode("utf-8")).digest()
        unit = int.from_bytes(digest[:8], "big") / float(2**64 - 1)  # [0.0, 1.0]
        signed = (unit * 2.0) - 1.0  # [-1.0, 1.0]
        jittered = capped * (1.0 + signed * self.jitter_ratio)
        bounded = max(0.0, min(float(self.max_delay_ms), jittered))
        return int(round(bounded))

    def to_dict(self) -> dict[str, Any]:
        return {
            "max_attempts": self.max_attempts,
            "base_delay_ms": self.base_delay_ms,
            "max_delay_ms": self.max_delay_ms,
            "backoff_factor": self.backoff_factor,
            "jitter_ratio": self.jitter_ratio,
            "retryable_errors": list(self.retryable_errors),
        }


# ---------------------------------------------------------------------------
# Execution & Replay Data Models
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AttemptRecord:
    """Structured record of a single execution attempt."""

    attempt: int
    status: str  # "succeeded" | "failed"
    started_at_ms: int
    finished_at_ms: int
    duration_ms: int
    error_type: str | None = None
    error_message: str | None = None
    retryable: bool = False
    backoff_delay_ms: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempt": self.attempt,
            "status": self.status,
            "started_at_ms": self.started_at_ms,
            "finished_at_ms": self.finished_at_ms,
            "duration_ms": self.duration_ms,
            "error_type": self.error_type,
            "error_message": self.error_message,
            "retryable": self.retryable,
            "backoff_delay_ms": self.backoff_delay_ms,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AttemptRecord:
        return cls(
            attempt=int(data["attempt"]),
            status=str(data["status"]),
            started_at_ms=int(data["started_at_ms"]),
            finished_at_ms=int(data["finished_at_ms"]),
            duration_ms=int(data["duration_ms"]),
            error_type=data.get("error_type"),
            error_message=data.get("error_message"),
            retryable=bool(data.get("retryable", False)),
            backoff_delay_ms=int(data.get("backoff_delay_ms", 0)),
        )


@dataclass
class ExecutionRecord:
    """Persisted idempotency record for a completed tool execution."""

    idempotency_key: str
    tool_name: str
    payload_hash: str
    status: str  # "succeeded" | "failed"
    result: Any = None
    error_type: str | None = None
    error_message: str | None = None
    attempts: list[AttemptRecord] = field(default_factory=list)
    total_backoff_ms: int = 0
    created_at_ms: int = 0
    completed_at_ms: int = 0
    replayed_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "idempotency_key": self.idempotency_key,
            "tool_name": self.tool_name,
            "payload_hash": self.payload_hash,
            "status": self.status,
            "result": self.result,
            "error_type": self.error_type,
            "error_message": self.error_message,
            "attempts": [a.to_dict() for a in self.attempts],
            "total_backoff_ms": self.total_backoff_ms,
            "created_at_ms": self.created_at_ms,
            "completed_at_ms": self.completed_at_ms,
            "replayed_count": self.replayed_count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ExecutionRecord:
        return cls(
            idempotency_key=str(data["idempotency_key"]),
            tool_name=str(data["tool_name"]),
            payload_hash=str(data["payload_hash"]),
            status=str(data["status"]),
            result=data.get("result"),
            error_type=data.get("error_type"),
            error_message=data.get("error_message"),
            attempts=[AttemptRecord.from_dict(a) for a in data.get("attempts", [])],
            total_backoff_ms=int(data.get("total_backoff_ms", 0)),
            created_at_ms=int(data.get("created_at_ms", 0)),
            completed_at_ms=int(data.get("completed_at_ms", 0)),
            replayed_count=int(data.get("replayed_count", 0)),
        )


@dataclass(frozen=True)
class ExecutionResult:
    """Caller-facing outcome of an IdempotentRunner.execute() call."""

    idempotency_key: str
    tool_name: str
    payload_hash: str
    status: str  # "succeeded" | "failed"
    value: Any
    from_cache: bool
    attempts_made: int
    total_backoff_ms: int
    error_type: str | None = None
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "idempotency_key": self.idempotency_key,
            "tool_name": self.tool_name,
            "payload_hash": self.payload_hash,
            "status": self.status,
            "value": self.value,
            "from_cache": self.from_cache,
            "attempts_made": self.attempts_made,
            "total_backoff_ms": self.total_backoff_ms,
            "error_type": self.error_type,
            "error_message": self.error_message,
        }


@dataclass(frozen=True)
class ReplayEvent:
    """Single immutable event in the deterministic execution replay log."""

    seq: int
    event_type: str
    timestamp_ms: int
    idempotency_key: str
    tool_name: str
    attempt: int
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "event_type": self.event_type,
            "timestamp_ms": self.timestamp_ms,
            "idempotency_key": self.idempotency_key,
            "tool_name": self.tool_name,
            "attempt": self.attempt,
            "detail": self.detail,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ReplayEvent:
        return cls(
            seq=int(data["seq"]),
            event_type=str(data["event_type"]),
            timestamp_ms=int(data["timestamp_ms"]),
            idempotency_key=str(data["idempotency_key"]),
            tool_name=str(data["tool_name"]),
            attempt=int(data["attempt"]),
            detail=dict(data.get("detail", {})),
        )


class ReplayLog:
    """Append-only, deterministically hashable log of execution events."""

    def __init__(self, events: list[ReplayEvent] | None = None) -> None:
        self._events: list[ReplayEvent] = list(events) if events else []

    def append(
        self,
        *,
        event_type: str,
        timestamp_ms: int,
        idempotency_key: str,
        tool_name: str,
        attempt: int,
        detail: dict[str, Any] | None = None,
    ) -> ReplayEvent:
        event = ReplayEvent(
            seq=len(self._events) + 1,
            event_type=event_type,
            timestamp_ms=timestamp_ms,
            idempotency_key=idempotency_key,
            tool_name=tool_name,
            attempt=attempt,
            detail=dict(detail) if detail else {},
        )
        self._events.append(event)
        return event

    @property
    def events(self) -> tuple[ReplayEvent, ...]:
        return tuple(self._events)

    def for_key(self, idempotency_key: str) -> list[ReplayEvent]:
        return [e for e in self._events if e.idempotency_key == idempotency_key]

    def to_list(self) -> list[dict[str, Any]]:
        return [e.to_dict() for e in self._events]

    def to_jsonl(self) -> str:
        return "\n".join(canonical_json(e.to_dict()) for e in self._events)

    @classmethod
    def from_jsonl(cls, text: str) -> ReplayLog:
        events: list[ReplayEvent] = []
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            events.append(ReplayEvent.from_dict(json.loads(stripped)))
        return cls(events)

    def compute_digest(self) -> str:
        """Compute a SHA-256 digest over the entire canonical event sequence."""
        payload = canonical_json(self.to_list()).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    def compare(self, other: ReplayLog) -> dict[str, Any]:
        """Compare this replay log against another and return a structured diff summary."""
        self_events = self.to_list()
        other_events = other.to_list()
        mismatches: list[dict[str, Any]] = []
        max_len = max(len(self_events), len(other_events))
        for idx in range(max_len):
            left = self_events[idx] if idx < len(self_events) else None
            right = other_events[idx] if idx < len(other_events) else None
            if left != right:
                mismatches.append({"index": idx, "actual": left, "expected": right})
        actual_digest = self.compute_digest()
        expected_digest = other.compute_digest()
        return {
            "matched": actual_digest == expected_digest and len(mismatches) == 0,
            "actual_digest": actual_digest,
            "expected_digest": expected_digest,
            "actual_count": len(self_events),
            "expected_count": len(other_events),
            "mismatches": mismatches,
        }


# ---------------------------------------------------------------------------
# Idempotency Stores
# ---------------------------------------------------------------------------


class InMemoryStore:
    """In-memory idempotency record store with JSON snapshot support."""

    def __init__(self) -> None:
        self._records: dict[str, ExecutionRecord] = {}

    def get(self, idempotency_key: str) -> ExecutionRecord | None:
        return self._records.get(idempotency_key)

    def put(self, record: ExecutionRecord) -> None:
        self._records[record.idempotency_key] = record

    def keys(self) -> list[str]:
        return sorted(self._records.keys())

    def to_dict(self) -> dict[str, Any]:
        return {k: self._records[k].to_dict() for k in sorted(self._records.keys())}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> InMemoryStore:
        store = cls()
        for key, raw in data.items():
            rec = ExecutionRecord.from_dict(raw)
            store._records[key] = rec
        return store


class JsonFileStore(InMemoryStore):
    """File-backed idempotency store using atomic temp-file writes."""

    def __init__(self, path: str | Path) -> None:
        super().__init__()
        self._path = Path(path)
        if self._path.exists():
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            for key, item in raw.items():
                self._records[key] = ExecutionRecord.from_dict(item)

    @property
    def path(self) -> Path:
        return self._path

    def put(self, record: ExecutionRecord) -> None:
        super().put(record)
        self._flush()

    def _flush(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(self.to_dict(), indent=2, sort_keys=True)
        fd, tmp_path = tempfile.mkstemp(
            dir=str(self._path.parent),
            prefix=".idempotent_store_",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(serialized)
            os.replace(tmp_path, self._path)
        except Exception:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise


# ---------------------------------------------------------------------------
# Idempotent Runner
# ---------------------------------------------------------------------------


class IdempotentRunner:
    """Retry-safe tool executor with idempotency key deduplication and replay logging."""

    def __init__(
        self,
        *,
        store: InMemoryStore | None = None,
        policy: RetryPolicy | None = None,
        clock: Clock | None = None,
        replay_log: ReplayLog | None = None,
        namespace: str = "default",
    ) -> None:
        if not isinstance(namespace, str) or not namespace.strip():
            raise ValueError("namespace must be a non-empty string")
        self.store = store if store is not None else InMemoryStore()
        self.policy = policy if policy is not None else RetryPolicy()
        self.clock: Clock = clock if clock is not None else VirtualClock()
        self.replay_log = replay_log if replay_log is not None else ReplayLog()
        self.namespace = namespace

    def execute(
        self,
        tool_name: str,
        fn: Callable[[Any], Any],
        payload: Any,
        *,
        idempotency_key: str | None = None,
        policy: RetryPolicy | None = None,
        retry_on_cached_failure: bool = False,
        raise_on_error: bool = False,
    ) -> ExecutionResult:
        """Execute a tool safely with idempotency deduplication, backoff retries, and replay logging."""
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

        created_at = self.clock.now_ms()
        attempts: list[AttemptRecord] = []
        total_backoff_ms = 0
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
                # Verify result is JSON-serializable for deterministic replay/storage
                canonical_json(value)
                finished_at = self.clock.now_ms()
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
                delay_ms = (
                    active_policy.compute_delay_ms(attempt, seed_key=key)
                    if will_retry
                    else 0
                )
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
