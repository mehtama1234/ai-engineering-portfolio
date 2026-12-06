"""Lightweight OpenTelemetry-compatible distributed tracing for the AI Control Plane.

Implements W3C traceparent parsing/formatting, per-hop Span recording, and an
in-memory + optional JSONL TraceStore with per-hop latency percentiles.
Zero external dependencies (Python 3.10+ stdlib only).
"""
from __future__ import annotations

import json
import math
import secrets
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def _new_trace_id() -> str:
    return secrets.token_hex(16)


def _new_span_id() -> str:
    return secrets.token_hex(8)


@dataclass
class TraceContext:
    """W3C Trace Context carrier (version 00)."""

    trace_id: str = field(default_factory=_new_trace_id)
    parent_span_id: str = field(default_factory=_new_span_id)
    sampled: bool = True

    def to_traceparent(self) -> str:
        flags = "01" if self.sampled else "00"
        return f"00-{self.trace_id}-{self.parent_span_id}-{flags}"

    @classmethod
    def from_traceparent(cls, header: str | None) -> "TraceContext":
        if not header:
            return cls()
        parts = header.strip().split("-")
        if len(parts) == 4 and len(parts[1]) == 32 and len(parts[2]) == 16:
            return cls(
                trace_id=parts[1].lower(),
                parent_span_id=parts[2].lower(),
                sampled=parts[3] != "00",
            )
        return cls()


@dataclass
class Span:
    """Single hop span within a correlated Control Plane trace."""

    trace_id: str
    span_id: str
    parent_span_id: str
    hop: str
    component: str
    status: str  # ok | blocked | degraded | error
    start_ms: float
    duration_ms: float
    attributes: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 3)


class TraceStore:
    """Thread-safe bounded trace store with per-hop latency & status aggregation."""

    def __init__(self, max_traces: int = 500, jsonl_path: Path | None = None) -> None:
        self._lock = threading.Lock()
        self._order: deque[str] = deque(maxlen=max_traces)
        self._traces: dict[str, dict[str, Any]] = {}
        self._jsonl_path = jsonl_path

    def record_trace(self, trace_record: dict[str, Any]) -> None:
        tid = str(trace_record["trace_id"])
        with self._lock:
            if tid not in self._traces and len(self._order) == self._order.maxlen:
                evicted = self._order[0]
                self._traces.pop(evicted, None)
            if tid not in self._traces:
                self._order.append(tid)
            self._traces[tid] = trace_record
            if self._jsonl_path is not None:
                self._jsonl_path.parent.mkdir(parents=True, exist_ok=True)
                with self._jsonl_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(trace_record, sort_keys=True) + "\n")

    def get(self, trace_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._traces.get(trace_id)

    def list_recent(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            ids = list(self._order)[-limit:]
            return [self._traces[i] for i in reversed(ids) if i in self._traces]

    def clear(self) -> None:
        with self._lock:
            self._order.clear()
            self._traces.clear()

    def hop_metrics(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            by_hop: dict[str, list[float]] = {}
            statuses: dict[str, dict[str, int]] = {}
            for tr in self._traces.values():
                for sp in tr.get("spans", []):
                    hop = sp["hop"]
                    by_hop.setdefault(hop, []).append(float(sp["duration_ms"]))
                    st_map = statuses.setdefault(hop, {})
                    st = sp["status"]
                    st_map[st] = st_map.get(st, 0) + 1
            out: dict[str, dict[str, Any]] = {}
            for hop, durs in by_hop.items():
                out[hop] = {
                    "count": len(durs),
                    "p50_ms": _percentile(durs, 50),
                    "p95_ms": _percentile(durs, 95),
                    "statuses": statuses.get(hop, {}),
                }
            return out


class SpanTimer:
    """Context helper for timing a single hop cleanly."""

    def __init__(self, ctx: TraceContext, hop: str, component: str) -> None:
        self.ctx = ctx
        self.hop = hop
        self.component = component
        self.span_id = _new_span_id()
        self._t0 = 0.0
        self.start_ms = 0.0

    def start(self) -> "SpanTimer":
        self.start_ms = round(time.time() * 1000.0, 3)
        self._t0 = time.perf_counter()
        return self

    def finish(self, status: str, attributes: dict[str, Any] | None = None) -> Span:
        dur_ms = round((time.perf_counter() - self._t0) * 1000.0, 3)
        return Span(
            trace_id=self.ctx.trace_id,
            span_id=self.span_id,
            parent_span_id=self.ctx.parent_span_id,
            hop=self.hop,
            component=self.component,
            status=status,
            start_ms=self.start_ms,
            duration_ms=dur_ms,
            attributes=attributes or {},
        )
