"""Production extensions for drift-sentinel.

Provides:
- Two-sample Kolmogorov-Smirnov test and weighted/unweighted Wasserstein-1 distance
- SQLite-backed sliding-window checkpoint and report store
- Structured webhook alert payload builder (generic, Slack, PagerDuty) with HMAC signing
- Deterministic scale/stress benchmark runner
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import random
import sqlite3
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Mapping, Sequence

from .core import (
    DriftReport,
    DriftSentinel,
    Severity,
    _SEVERITY_RANK,
    _validate_numeric_series,
    compute_wasserstein_1d,
)

WebhookTarget = Literal["generic", "slack", "pagerduty"]


@dataclass(frozen=True)
class KSResult:
    """Two-sample Kolmogorov-Smirnov test result."""

    statistic: float
    p_value: float
    reference_count: int
    current_count: int
    alpha: float
    significant: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DistanceMetrics:
    """Combined non-parametric distribution distance summary."""

    ks: KSResult
    wasserstein_1: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "ks": self.ks.to_dict(),
            "wasserstein_1": self.wasserstein_1,
        }


def _kolmogorov_survival(lam: float) -> float:
    """Compute asymptotic Kolmogorov survival probability P(K >= lam)."""
    if lam <= 0.0:
        return 1.0
    if lam >= 6.0:
        return 0.0
    total = 0.0
    for k in range(1, 101):
        term = math.exp(-2.0 * (k * k) * (lam * lam))
        if k % 2 == 1:
            total += term
        else:
            total -= term
        if term < 1e-12:
            break
    prob = 2.0 * total
    return max(0.0, min(1.0, prob))


def compute_ks_2samp(
    reference: Sequence[float],
    current: Sequence[float],
    *,
    alpha: float = 0.05,
) -> KSResult:
    """Compute the exact two-sample Kolmogorov-Smirnov statistic and asymptotic p-value.

    Handles ties by advancing both empirical CDFs past all equal observations before
    measuring the supremum vertical distance.
    """
    if not isinstance(alpha, (int, float)) or not math.isfinite(alpha) or not (0.0 < alpha < 1.0):
        raise ValueError("alpha must be a finite float strictly between 0 and 1.")

    u = sorted(_validate_numeric_series(reference, "reference"))
    v = sorted(_validate_numeric_series(current, "current"))
    n_u = len(u)
    n_v = len(v)

    i = 0
    j = 0
    max_diff = 0.0
    while i < n_u or j < n_v:
        if i < n_u and (j >= n_v or u[i] < v[j]):
            val = u[i]
        elif j < n_v and (i >= n_u or v[j] < u[i]):
            val = v[j]
        else:
            val = u[i]

        while i < n_u and u[i] == val:
            i += 1
        while j < n_v and v[j] == val:
            j += 1

        diff = abs((i / n_u) - (j / n_v))
        if diff > max_diff:
            max_diff = diff

    n_eff = (n_u * n_v) / (n_u + n_v)
    sqrt_n = math.sqrt(n_eff)
    # Stephens' finite-sample continuity adjustment for asymptotic Kolmogorov distribution
    lam = (sqrt_n + 0.12 + 0.11 / sqrt_n) * max_diff
    p_value = _kolmogorov_survival(lam)

    return KSResult(
        statistic=round(max_diff, 8),
        p_value=round(p_value, 8),
        reference_count=n_u,
        current_count=n_v,
        alpha=float(alpha),
        significant=p_value < alpha,
    )


def _validate_weights(weights: Sequence[float], expected_len: int, label: str) -> list[float]:
    if len(weights) != expected_len:
        raise ValueError(f"{label} length ({len(weights)}) must match sample length ({expected_len}).")
    cleaned: list[float] = []
    total = 0.0
    for idx, w in enumerate(weights):
        if isinstance(w, bool) or not isinstance(w, (int, float)):
            raise ValueError(f"{label}[{idx}] must be a real number.")
        fw = float(w)
        if not math.isfinite(fw) or fw < 0.0:
            raise ValueError(f"{label}[{idx}] must be finite and non-negative, got {w!r}.")
        cleaned.append(fw)
        total += fw
    if total <= 0.0:
        raise ValueError(f"{label} must sum to a positive value.")
    return [w / total for w in cleaned]


def compute_wasserstein_1(
    reference: Sequence[float],
    current: Sequence[float],
    *,
    weights_ref: Sequence[float] | None = None,
    weights_cur: Sequence[float] | None = None,
) -> float:
    """Compute exact 1D Wasserstein-1 (Earth Mover's) distance with optional sample weights."""
    if weights_ref is None and weights_cur is None:
        return compute_wasserstein_1d(reference, current)

    u_vals = _validate_numeric_series(reference, "reference")
    v_vals = _validate_numeric_series(current, "current")

    w_u = (
        _validate_weights(weights_ref, len(u_vals), "weights_ref")
        if weights_ref is not None
        else [1.0 / len(u_vals)] * len(u_vals)
    )
    w_v = (
        _validate_weights(weights_cur, len(v_vals), "weights_cur")
        if weights_cur is not None
        else [1.0 / len(v_vals)] * len(v_vals)
    )

    u_pairs = sorted(zip(u_vals, w_u), key=lambda item: item[0])
    v_pairs = sorted(zip(v_vals, w_v), key=lambda item: item[0])

    all_values = sorted({x for x, _ in u_pairs} | {x for x, _ in v_pairs})
    if len(all_values) <= 1:
        return 0.0

    i = 0
    j = 0
    cdf_u = 0.0
    cdf_v = 0.0
    distance = 0.0
    n_u = len(u_pairs)
    n_v = len(v_pairs)

    for idx in range(len(all_values) - 1):
        val = all_values[idx]
        next_val = all_values[idx + 1]
        while i < n_u and u_pairs[i][0] <= val:
            cdf_u += u_pairs[i][1]
            i += 1
        while j < n_v and v_pairs[j][0] <= val:
            cdf_v += v_pairs[j][1]
            j += 1
        distance += abs(cdf_u - cdf_v) * (next_val - val)

    return round(distance, 8)


def compute_distribution_distances(
    reference: Sequence[float],
    current: Sequence[float],
    *,
    alpha: float = 0.05,
    weights_ref: Sequence[float] | None = None,
    weights_cur: Sequence[float] | None = None,
) -> DistanceMetrics:
    """Compute both two-sample KS and Wasserstein-1 metrics for two numeric samples."""
    return DistanceMetrics(
        ks=compute_ks_2samp(reference, current, alpha=alpha),
        wasserstein_1=compute_wasserstein_1(
            reference, current, weights_ref=weights_ref, weights_cur=weights_cur
        ),
    )


@dataclass(frozen=True)
class WindowCheckpoint:
    """Persisted numeric sample window checkpoint."""

    checkpoint_id: int
    stream_name: str
    created_at: str
    sample_count: int
    mean: float
    min_value: float
    max_value: float
    values: tuple[float, ...]
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SQLiteCheckpointStore:
    """SQLite-backed sliding-window checkpoint and drift report store.

    Maintains a bounded number of recent sample windows per stream (FIFO eviction
    beyond ``max_windows``) and persists historical ``DriftReport`` snapshots.
    """

    def __init__(
        self,
        db_path: str | Path = ":memory:",
        *,
        max_windows: int = 10,
    ) -> None:
        if max_windows < 1:
            raise ValueError("max_windows must be at least 1.")
        self.db_path = str(db_path)
        self.max_windows = max_windows
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        if self.db_path != ":memory:":
            self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS window_checkpoints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                stream_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                sample_count INTEGER NOT NULL,
                mean REAL NOT NULL,
                min_value REAL NOT NULL,
                max_value REAL NOT NULL,
                values_json TEXT NOT NULL,
                metadata_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_window_stream_id
                ON window_checkpoints (stream_name, id DESC);

            CREATE TABLE IF NOT EXISTS drift_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                stream_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                overall_status TEXT NOT NULL,
                feature_count INTEGER NOT NULL,
                embedding_count INTEGER NOT NULL,
                report_json TEXT NOT NULL,
                metadata_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_reports_stream_id
                ON drift_reports (stream_name, id DESC);
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> SQLiteCheckpointStore:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    @staticmethod
    def _validate_stream_name(stream_name: str) -> str:
        cleaned = stream_name.strip()
        if not cleaned:
            raise ValueError("stream_name must be a non-empty string.")
        return cleaned

    @staticmethod
    def _utc_now(timestamp: str | None) -> str:
        if timestamp is not None:
            return timestamp
        return datetime.now(timezone.utc).isoformat()

    def record_window(
        self,
        stream_name: str,
        values: Sequence[float],
        *,
        timestamp: str | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> WindowCheckpoint:
        """Persist a numeric sample window and prune entries beyond ``max_windows``."""
        name = self._validate_stream_name(stream_name)
        cleaned = _validate_numeric_series(values, f"{name}.values")
        created_at = self._utc_now(timestamp)
        mean_val = round(sum(cleaned) / len(cleaned), 6)
        min_val = round(min(cleaned), 6)
        max_val = round(max(cleaned), 6)
        meta = dict(metadata or {})

        with self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO window_checkpoints (
                    stream_name, created_at, sample_count, mean, min_value, max_value,
                    values_json, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    created_at,
                    len(cleaned),
                    mean_val,
                    min_val,
                    max_val,
                    json.dumps(cleaned),
                    json.dumps(meta, sort_keys=True),
                ),
            )
            checkpoint_id = int(cur.lastrowid)
            self._conn.execute(
                """
                DELETE FROM window_checkpoints
                WHERE stream_name = ?
                  AND id NOT IN (
                      SELECT id FROM window_checkpoints
                      WHERE stream_name = ?
                      ORDER BY id DESC
                      LIMIT ?
                  )
                """,
                (name, name, self.max_windows),
            )

        return WindowCheckpoint(
            checkpoint_id=checkpoint_id,
            stream_name=name,
            created_at=created_at,
            sample_count=len(cleaned),
            mean=mean_val,
            min_value=min_val,
            max_value=max_val,
            values=tuple(cleaned),
            metadata=meta,
        )

    def list_checkpoints(
        self,
        stream_name: str,
        *,
        limit: int | None = None,
    ) -> list[WindowCheckpoint]:
        """Return retained checkpoints for a stream in chronological order (oldest first)."""
        name = self._validate_stream_name(stream_name)
        effective_limit = self.max_windows if limit is None else limit
        if effective_limit < 1:
            raise ValueError("limit must be at least 1.")

        rows = self._conn.execute(
            """
            SELECT id, stream_name, created_at, sample_count, mean, min_value, max_value,
                   values_json, metadata_json
            FROM window_checkpoints
            WHERE stream_name = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (name, effective_limit),
        ).fetchall()

        checkpoints = [
            WindowCheckpoint(
                checkpoint_id=int(row["id"]),
                stream_name=str(row["stream_name"]),
                created_at=str(row["created_at"]),
                sample_count=int(row["sample_count"]),
                mean=float(row["mean"]),
                min_value=float(row["min_value"]),
                max_value=float(row["max_value"]),
                values=tuple(json.loads(row["values_json"])),
                metadata=json.loads(row["metadata_json"]),
            )
            for row in reversed(rows)
        ]
        return checkpoints

    def get_sliding_window(
        self,
        stream_name: str,
        *,
        window_count: int | None = None,
    ) -> list[float]:
        """Return concatenated numeric samples across the latest retained windows."""
        checkpoints = self.list_checkpoints(stream_name, limit=window_count)
        merged: list[float] = []
        for cp in checkpoints:
            merged.extend(cp.values)
        return merged

    def window_count(self, stream_name: str) -> int:
        """Return number of currently retained windows for a stream."""
        name = self._validate_stream_name(stream_name)
        row = self._conn.execute(
            "SELECT COUNT(*) AS cnt FROM window_checkpoints WHERE stream_name = ?",
            (name,),
        ).fetchone()
        return int(row["cnt"]) if row is not None else 0

    def save_report(
        self,
        stream_name: str,
        report: DriftReport,
        *,
        timestamp: str | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> int:
        """Persist a DriftReport snapshot and return its row ID."""
        name = self._validate_stream_name(stream_name)
        created_at = self._utc_now(timestamp)
        meta = dict(metadata or {})
        with self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO drift_reports (
                    stream_name, created_at, overall_status, feature_count,
                    embedding_count, report_json, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    created_at,
                    report.overall_status,
                    report.feature_count,
                    report.embedding_count,
                    json.dumps(report.to_dict(), sort_keys=True),
                    json.dumps(meta, sort_keys=True),
                ),
            )
            return int(cur.lastrowid)

    def get_report_history(
        self,
        stream_name: str,
        *,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Retrieve persisted DriftReport snapshots (newest first)."""
        name = self._validate_stream_name(stream_name)
        if limit < 1:
            raise ValueError("limit must be at least 1.")
        rows = self._conn.execute(
            """
            SELECT id, stream_name, created_at, overall_status, report_json, metadata_json
            FROM drift_reports
            WHERE stream_name = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (name, limit),
        ).fetchall()
        return [
            {
                "id": int(row["id"]),
                "stream_name": str(row["stream_name"]),
                "created_at": str(row["created_at"]),
                "overall_status": str(row["overall_status"]),
                "report": json.loads(row["report_json"]),
                "metadata": json.loads(row["metadata_json"]),
            }
            for row in rows
        ]


@dataclass(frozen=True)
class WebhookAlertConfig:
    """Configuration for building webhook alert payloads."""

    service_name: str = "drift-sentinel"
    environment: str = "production"
    min_severity: Severity = "moderate"
    routing_key: str = ""
    source: str = "drift-sentinel"
    runbook_url: str | None = None
    include_stable_features: bool = False
    extra_tags: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.service_name.strip():
            raise ValueError("service_name must be non-empty.")
        if self.min_severity not in _SEVERITY_RANK:
            raise ValueError(f"Unsupported min_severity: {self.min_severity!r}.")


def sign_webhook_payload(payload_bytes: bytes, secret: str) -> str:
    """Compute an HMAC-SHA256 hex digest prefixed with ``sha256=``."""
    if not secret:
        raise ValueError("signing secret must be non-empty.")
    digest = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_webhook_signature(payload_bytes: bytes, signature: str, secret: str) -> bool:
    """Verify an HMAC-SHA256 webhook signature in constant time."""
    if not secret or not signature:
        return False
    expected = sign_webhook_payload(payload_bytes, secret)
    return hmac.compare_digest(expected, signature)


def _alert_fingerprint(service_name: str, environment: str, report: DriftReport) -> str:
    parts = [service_name, environment, report.overall_status]
    parts.extend(
        sorted(f"f:{f.name}:{f.status}" for f in report.features if f.status != "stable")
    )
    parts.extend(
        sorted(f"e:{e.name}:{e.status}" for e in report.embeddings if e.status != "stable")
    )
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:24]


def build_webhook_payload(
    report: DriftReport,
    *,
    target: WebhookTarget = "generic",
    config: WebhookAlertConfig | None = None,
    timestamp: str | None = None,
    signing_secret: str | None = None,
) -> dict[str, Any]:
    """Build a delivery-ready webhook alert payload from a DriftReport.

    Supports ``generic`` JSON webhooks, ``slack`` Block Kit messages, and
    ``pagerduty`` Events API v2 payloads. When ``signing_secret`` is provided,
    attaches an HMAC-SHA256 signature computed over the canonical JSON body.
    """
    if target not in ("generic", "slack", "pagerduty"):
        raise ValueError(f"Unsupported webhook target: {target!r}.")
    cfg = config or WebhookAlertConfig()
    ts = timestamp or datetime.now(timezone.utc).isoformat()
    should_alert = _SEVERITY_RANK[report.overall_status] >= _SEVERITY_RANK[cfg.min_severity]
    fingerprint = _alert_fingerprint(cfg.service_name, cfg.environment, report)

    selected_features = [
        {
            "name": f.name,
            "kind": f.kind,
            "status": f.status,
            "psi": f.psi,
            "kl_divergence": f.kl_divergence,
            "wasserstein_1d": f.wasserstein_1d,
            "unseen_categories": list(f.unseen_categories),
        }
        for f in report.features
        if cfg.include_stable_features or f.status != "stable"
    ]
    selected_embeddings = [
        {
            "name": e.name,
            "status": e.status,
            "centroid_similarity_psi": e.centroid_similarity_psi,
            "mean_dimension_psi": e.mean_dimension_psi,
            "centroid_l2_distance": e.centroid_l2_distance,
        }
        for e in report.embeddings
        if cfg.include_stable_features or e.status != "stable"
    ]

    if target == "generic":
        body: dict[str, Any] = {
            "schema_version": "1.0",
            "event_type": "drift.alert" if should_alert else "drift.heartbeat",
            "timestamp": ts,
            "fingerprint": fingerprint,
            "should_alert": should_alert,
            "service": cfg.service_name,
            "environment": cfg.environment,
            "overall_status": report.overall_status,
            "severity_counts": dict(report.severity_counts),
            "alerts": list(report.alerts),
            "drifted_features": selected_features,
            "drifted_embeddings": selected_embeddings,
            "tags": dict(cfg.extra_tags),
        }
        if cfg.runbook_url:
            body["runbook_url"] = cfg.runbook_url
    elif target == "slack":
        header_text = (
            f"[{report.overall_status.upper()}] Drift alert for {cfg.service_name} ({cfg.environment})"
            if should_alert
            else f"[OK] Drift check stable for {cfg.service_name} ({cfg.environment})"
        )
        alert_lines = "\n".join(f"• {a}" for a in report.alerts) if report.alerts else "No drift alerts."
        blocks: list[dict[str, Any]] = [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": header_text[:150]},
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Status:* `{report.overall_status}`"},
                    {"type": "mrkdwn", "text": f"*Environment:* `{cfg.environment}`"},
                    {"type": "mrkdwn", "text": f"*Features:* {report.feature_count}"},
                    {"type": "mrkdwn", "text": f"*Embeddings:* {report.embedding_count}"},
                ],
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*Alerts*\n{alert_lines}"},
            },
        ]
        if cfg.runbook_url:
            blocks.append(
                {
                    "type": "context",
                    "elements": [{"type": "mrkdwn", "text": f"Runbook: {cfg.runbook_url}"}],
                }
            )
        body = {
            "text": header_text,
            "blocks": blocks,
            "metadata": {
                "fingerprint": fingerprint,
                "should_alert": should_alert,
                "timestamp": ts,
            },
        }
    else:  # pagerduty
        pd_severity = (
            "critical"
            if report.overall_status == "critical"
            else ("warning" if report.overall_status == "moderate" else "info")
        )
        body = {
            "routing_key": cfg.routing_key,
            "event_action": "trigger" if should_alert else "resolve",
            "dedup_key": f"{cfg.service_name}:{cfg.environment}:{fingerprint}",
            "payload": {
                "summary": (
                    f"[{report.overall_status.upper()}] {cfg.service_name} ({cfg.environment}): "
                    f"{len(report.alerts)} drift alert(s)"
                ),
                "source": cfg.source,
                "severity": pd_severity,
                "timestamp": ts,
                "custom_details": {
                    "overall_status": report.overall_status,
                    "severity_counts": dict(report.severity_counts),
                    "alerts": list(report.alerts),
                    "drifted_features": selected_features,
                    "drifted_embeddings": selected_embeddings,
                    "tags": dict(cfg.extra_tags),
                },
            },
        }
        if cfg.runbook_url:
            body["links"] = [{"href": cfg.runbook_url, "text": "Drift Runbook"}]

    if signing_secret is not None:
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
        signature = sign_webhook_payload(canonical, signing_secret)
        return {
            "target": target,
            "signature": signature,
            "payload": body,
        }

    return body


def run_benchmark(
    *,
    seed: int = 42,
    n_samples: int = 1000,
    n_windows: int = 12,
    max_windows: int = 5,
    bins: int = 10,
) -> dict[str, Any]:
    """Run a fast deterministic scale/stress benchmark and return JSON receipts."""
    if n_samples < 10:
        raise ValueError("n_samples must be at least 10.")
    if n_windows < 2:
        raise ValueError("n_windows must be at least 2.")

    t0 = time.perf_counter()
    rng = random.Random(seed)

    ref_numeric = [rng.gauss(100.0, 15.0) for _ in range(n_samples)]
    cur_numeric = [rng.gauss(108.0, 17.0) for _ in range(n_samples)]
    ref_scores = [max(0.0, min(1.0, rng.betavariate(2.0, 8.0))) for _ in range(n_samples)]
    cur_scores = [max(0.0, min(1.0, rng.betavariate(3.5, 5.5))) for _ in range(n_samples)]

    sentinel = DriftSentinel(bins=bins)
    sentinel.fit_numeric("latency_ms", ref_numeric)
    sentinel.fit_scores("risk_score", ref_scores)
    report = sentinel.evaluate(
        numeric={"latency_ms": cur_numeric},
        scores={"risk_score": cur_scores},
    )

    distances = compute_distribution_distances(ref_numeric, cur_numeric)

    window_size = max(20, n_samples // n_windows)
    with SQLiteCheckpointStore(":memory:", max_windows=max_windows) as store:
        for idx in range(n_windows):
            shift = idx * 0.75
            batch = [rng.gauss(100.0 + shift, 15.0) for _ in range(window_size)]
            store.record_window(
                "latency_ms",
                batch,
                timestamp=f"2026-01-01T00:{idx:02d}:00+00:00",
                metadata={"window_index": idx},
            )
        retained = store.window_count("latency_ms")
        sliding_vals = store.get_sliding_window("latency_ms")
        report_id = store.save_report(
            "latency_ms",
            report,
            timestamp="2026-01-01T01:00:00+00:00",
        )

    sliding_distances = compute_distribution_distances(ref_numeric, sliding_vals)

    webhook_cfg = WebhookAlertConfig(
        service_name="scoring-api",
        environment="production",
        min_severity="moderate",
        routing_key="bench-routing-key",
    )
    signed_generic = build_webhook_payload(
        report,
        target="generic",
        config=webhook_cfg,
        timestamp="2026-01-01T01:00:00+00:00",
        signing_secret="bench-secret",
    )
    slack_payload = build_webhook_payload(
        report,
        target="slack",
        config=webhook_cfg,
        timestamp="2026-01-01T01:00:00+00:00",
    )
    pd_payload = build_webhook_payload(
        report,
        target="pagerduty",
        config=webhook_cfg,
        timestamp="2026-01-01T01:00:00+00:00",
    )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    total_samples = n_samples * 4 + n_windows * window_size
    samples_per_sec = total_samples / max(elapsed_ms / 1000.0, 1e-6)

    return {
        "benchmark": "drift-sentinel",
        "seed": seed,
        "elapsed_ms": round(elapsed_ms, 3),
        "total_samples_processed": total_samples,
        "samples_per_sec": round(samples_per_sec, 1),
        "drift_report": {
            "overall_status": report.overall_status,
            "feature_count": report.feature_count,
            "alerts_count": len(report.alerts),
        },
        "distance_metrics": distances.to_dict(),
        "checkpoint_store": {
            "windows_written": n_windows,
            "windows_retained": retained,
            "sliding_window_samples": len(sliding_vals),
            "sliding_ks_statistic": sliding_distances.ks.statistic,
            "sliding_wasserstein_1": sliding_distances.wasserstein_1,
            "saved_report_id": report_id,
        },
        "webhooks": {
            "generic_fingerprint": signed_generic["payload"]["fingerprint"],
            "generic_signature_prefix": signed_generic["signature"][:19],
            "slack_blocks": len(slack_payload["blocks"]),
            "pagerduty_action": pd_payload["event_action"],
        },
    }
