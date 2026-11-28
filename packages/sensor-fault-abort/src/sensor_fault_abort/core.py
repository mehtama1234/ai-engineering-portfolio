"""Core sensor-health watchdog and safe-abort state machine."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class HealthState(str, Enum):
    """Safety state of the supervised sensor suite."""

    NOMINAL = "NOMINAL"
    DEGRADED = "DEGRADED"
    SAFE_STOP = "SAFE_STOP"
    ABORTED = "ABORTED"


class AbortAction(str, Enum):
    """Action commanded by the watchdog for the control loop."""

    CONTINUE = "CONTINUE"
    HOLD_AND_WARN = "HOLD_AND_WARN"
    CONTROLLED_STOP = "CONTROLLED_STOP"
    IMMEDIATE_ABORT = "IMMEDIATE_ABORT"


class FaultKind(str, Enum):
    """Classification of detected sensor health faults."""

    DROPPED_FRAME = "DROPPED_FRAME"
    STALE_TELEMETRY = "STALE_TELEMETRY"
    DRIFT_EXCEEDED = "DRIFT_EXCEEDED"
    NON_MONOTONIC_TIME = "NON_MONOTONIC_TIME"
    INVALID_READING = "INVALID_READING"
    SENSOR_MISSING = "SENSOR_MISSING"


_STATE_TO_ACTION: dict[HealthState, AbortAction] = {
    HealthState.NOMINAL: AbortAction.CONTINUE,
    HealthState.DEGRADED: AbortAction.HOLD_AND_WARN,
    HealthState.SAFE_STOP: AbortAction.CONTROLLED_STOP,
    HealthState.ABORTED: AbortAction.IMMEDIATE_ABORT,
}


@dataclass(frozen=True)
class SensorSpec:
    """Health bounds and timing expectations for a single sensor channel."""

    sensor_id: str
    expected_period_s: float
    max_stale_s: float
    max_dropped_frames: int
    max_drift_magnitude: float
    max_drift_rate: float
    critical: bool = True

    def __post_init__(self) -> None:
        if not self.sensor_id or not self.sensor_id.strip():
            raise ValueError("sensor_id must be a non-empty string")
        if not math.isfinite(self.expected_period_s) or self.expected_period_s <= 0.0:
            raise ValueError("expected_period_s must be a finite positive number")
        if not math.isfinite(self.max_stale_s) or self.max_stale_s < self.expected_period_s:
            raise ValueError("max_stale_s must be finite and >= expected_period_s")
        if self.max_dropped_frames < 1:
            raise ValueError("max_dropped_frames must be >= 1")
        if not math.isfinite(self.max_drift_magnitude) or self.max_drift_magnitude <= 0.0:
            raise ValueError("max_drift_magnitude must be a finite positive number")
        if not math.isfinite(self.max_drift_rate) or self.max_drift_rate <= 0.0:
            raise ValueError("max_drift_rate must be a finite positive number")

    def to_dict(self) -> dict[str, Any]:
        return {
            "sensor_id": self.sensor_id,
            "expected_period_s": self.expected_period_s,
            "max_stale_s": self.max_stale_s,
            "max_dropped_frames": self.max_dropped_frames,
            "max_drift_magnitude": self.max_drift_magnitude,
            "max_drift_rate": self.max_drift_rate,
            "critical": self.critical,
        }


@dataclass(frozen=True)
class WatchdogConfig:
    """Configuration for state transitions, latching, and drift filtering."""

    degraded_fault_limit: int = 3
    recovery_clean_frames: int = 5
    drift_ema_alpha: float = 0.25
    abort_multiplier: float = 2.0

    def __post_init__(self) -> None:
        if self.degraded_fault_limit < 1:
            raise ValueError("degraded_fault_limit must be >= 1")
        if self.recovery_clean_frames < 1:
            raise ValueError("recovery_clean_frames must be >= 1")
        if not (0.0 < self.drift_ema_alpha <= 1.0):
            raise ValueError("drift_ema_alpha must be in (0.0, 1.0]")
        if not math.isfinite(self.abort_multiplier) or self.abort_multiplier <= 1.0:
            raise ValueError("abort_multiplier must be finite and > 1.0")


@dataclass(frozen=True)
class SensorReading:
    """Single telemetry frame emitted by a sensor."""

    sensor_id: str
    timestamp_s: float
    sequence_id: int
    value: float
    reference_value: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "sensor_id": self.sensor_id,
            "timestamp_s": self.timestamp_s,
            "sequence_id": self.sequence_id,
            "value": self.value,
            "reference_value": self.reference_value,
        }


@dataclass(frozen=True)
class FaultEvent:
    """Structured fault record emitted by the watchdog."""

    sensor_id: str
    kind: FaultKind
    timestamp_s: float
    severity: str
    message: str
    metric_value: float
    threshold: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "sensor_id": self.sensor_id,
            "kind": self.kind.value,
            "timestamp_s": round(self.timestamp_s, 6),
            "severity": self.severity,
            "message": self.message,
            "metric_value": round(self.metric_value, 6) if math.isfinite(self.metric_value) else str(self.metric_value),
            "threshold": round(self.threshold, 6),
        }


@dataclass
class SensorStatus:
    """Mutable per-sensor health metrics tracked by the watchdog."""

    sensor_id: str
    frames_received: int = 0
    dropped_frames_total: int = 0
    consecutive_dropped_frames: int = 0
    clean_frames: int = 0
    last_timestamp_s: float | None = None
    last_sequence_id: int | None = None
    last_value: float | None = None
    baseline_value: float | None = None
    ema_drift: float = 0.0
    fault_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "sensor_id": self.sensor_id,
            "frames_received": self.frames_received,
            "dropped_frames_total": self.dropped_frames_total,
            "consecutive_dropped_frames": self.consecutive_dropped_frames,
            "clean_frames": self.clean_frames,
            "last_timestamp_s": round(self.last_timestamp_s, 6) if self.last_timestamp_s is not None else None,
            "last_sequence_id": self.last_sequence_id,
            "last_value": round(self.last_value, 6) if self.last_value is not None else None,
            "ema_drift": round(self.ema_drift, 6),
            "fault_count": self.fault_count,
        }


@dataclass(frozen=True)
class WatchdogDecision:
    """Output produced on every telemetry ingestion or staleness tick."""

    timestamp_s: float
    state: HealthState
    action: AbortAction
    latched: bool
    reason: str
    new_faults: list[FaultEvent] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp_s": round(self.timestamp_s, 6) if math.isfinite(self.timestamp_s) else str(self.timestamp_s),
            "state": self.state.value,
            "action": self.action.value,
            "latched": self.latched,
            "reason": self.reason,
            "new_faults": [fault.to_dict() for fault in self.new_faults],
        }


class SensorWatchdog:
    """Real-time watchdog and latched safe-abort state machine."""

    def __init__(
        self,
        specs: list[SensorSpec],
        config: WatchdogConfig | None = None,
        start_time_s: float = 0.0,
    ) -> None:
        if not specs:
            raise ValueError("At least one SensorSpec must be registered")
        if not math.isfinite(start_time_s) or start_time_s < 0.0:
            raise ValueError("start_time_s must be finite and >= 0.0")

        self._specs: dict[str, SensorSpec] = {}
        self._statuses: dict[str, SensorStatus] = {}
        for spec in specs:
            if spec.sensor_id in self._specs:
                raise ValueError(f"Duplicate sensor_id: {spec.sensor_id}")
            self._specs[spec.sensor_id] = spec
            self._statuses[spec.sensor_id] = SensorStatus(sensor_id=spec.sensor_id)

        self._config = config or WatchdogConfig()
        self._start_time_s = start_time_s
        self._state = HealthState.NOMINAL
        self._warning_fault_streak = 0
        self._fault_history: list[FaultEvent] = []

    @property
    def state(self) -> HealthState:
        return self._state

    @property
    def is_latched(self) -> bool:
        return self._state in (HealthState.SAFE_STOP, HealthState.ABORTED)

    @property
    def fault_history(self) -> list[FaultEvent]:
        return list(self._fault_history)

    def _emit_decision(
        self,
        timestamp_s: float,
        new_faults: list[FaultEvent],
        reason: str,
    ) -> WatchdogDecision:
        return WatchdogDecision(
            timestamp_s=timestamp_s,
            state=self._state,
            action=_STATE_TO_ACTION[self._state],
            latched=self.is_latched,
            reason=reason,
            new_faults=new_faults,
        )

    def _escalate_state(self, new_faults: list[FaultEvent]) -> str:
        """Apply state transition rules for newly detected faults."""
        if not new_faults:
            if self._state == HealthState.DEGRADED:
                all_clean = all(
                    status.frames_received == 0 or status.clean_frames >= self._config.recovery_clean_frames
                    for status in self._statuses.values()
                )
                if all_clean:
                    self._state = HealthState.NOMINAL
                    self._warning_fault_streak = 0
                    return "Recovered to NOMINAL after consecutive clean frames"
                return "Holding DEGRADED until recovery window completes"
            if self.is_latched:
                return f"State {self._state.value} remains latched; operator reset required"
            return "Telemetry within nominal bounds"

        immediate_abort = False
        controlled_stop = False
        warning_count = 0

        for fault in new_faults:
            spec = self._specs.get(fault.sensor_id)
            is_critical_sensor = spec.critical if spec is not None else True

            if fault.severity == "ABORT":
                immediate_abort = True
            elif fault.severity == "CRITICAL":
                if is_critical_sensor:
                    if self._state == HealthState.SAFE_STOP:
                        immediate_abort = True
                    else:
                        controlled_stop = True
                else:
                    warning_count += 1
            else:
                warning_count += 1

        if immediate_abort or self._state == HealthState.ABORTED:
            self._state = HealthState.ABORTED
            return "; ".join(f.message for f in new_faults)

        if controlled_stop or self._state == HealthState.SAFE_STOP:
            self._state = HealthState.SAFE_STOP
            return "; ".join(f.message for f in new_faults)

        self._warning_fault_streak += warning_count
        if self._warning_fault_streak >= self._config.degraded_fault_limit:
            self._state = HealthState.SAFE_STOP
            return (
                f"Escalated to SAFE_STOP after {self._warning_fault_streak} warning faults: "
                + "; ".join(f.message for f in new_faults)
            )

        self._state = HealthState.DEGRADED
        return "; ".join(f.message for f in new_faults)

    def ingest(self, reading: SensorReading) -> WatchdogDecision:
        """Process a single sensor reading and return the updated watchdog decision."""
        new_faults: list[FaultEvent] = []
        ts = reading.timestamp_s

        if reading.sensor_id not in self._specs:
            fault = FaultEvent(
                sensor_id=reading.sensor_id,
                kind=FaultKind.SENSOR_MISSING,
                timestamp_s=ts if math.isfinite(ts) else self._start_time_s,
                severity="WARNING",
                message=f"Unregistered sensor '{reading.sensor_id}' reported telemetry",
                metric_value=1.0,
                threshold=0.0,
            )
            new_faults.append(fault)
            self._fault_history.append(fault)
            reason = self._escalate_state(new_faults)
            return self._emit_decision(fault.timestamp_s, new_faults, reason)

        spec = self._specs[reading.sensor_id]
        status = self._statuses[reading.sensor_id]

        # 1. Validate finite numeric values
        if (
            not math.isfinite(ts)
            or not math.isfinite(reading.value)
            or (reading.reference_value is not None and not math.isfinite(reading.reference_value))
        ):
            safe_ts = status.last_timestamp_s if status.last_timestamp_s is not None else self._start_time_s
            fault = FaultEvent(
                sensor_id=reading.sensor_id,
                kind=FaultKind.INVALID_READING,
                timestamp_s=safe_ts,
                severity="ABORT" if spec.critical else "WARNING",
                message=f"Non-finite telemetry value or timestamp on '{reading.sensor_id}'",
                metric_value=math.nan,
                threshold=0.0,
            )
            status.fault_count += 1
            status.clean_frames = 0
            new_faults.append(fault)
            self._fault_history.append(fault)
            reason = self._escalate_state(new_faults)
            return self._emit_decision(safe_ts, new_faults, reason)

        # 2. Check monotonic timestamps
        if status.last_timestamp_s is not None and ts <= status.last_timestamp_s:
            fault = FaultEvent(
                sensor_id=reading.sensor_id,
                kind=FaultKind.NON_MONOTONIC_TIME,
                timestamp_s=ts,
                severity="ABORT" if spec.critical else "WARNING",
                message=(
                    f"Non-monotonic timestamp on '{reading.sensor_id}': "
                    f"{ts:.6f}s <= {status.last_timestamp_s:.6f}s"
                ),
                metric_value=ts - status.last_timestamp_s,
                threshold=0.0,
            )
            status.fault_count += 1
            status.clean_frames = 0
            new_faults.append(fault)
            self._fault_history.append(fault)
            reason = self._escalate_state(new_faults)
            return self._emit_decision(ts, new_faults, reason)

        # 3. Check staleness gap and dropped frames against previous frame
        dt: float | None = None
        if status.last_timestamp_s is not None:
            dt = ts - status.last_timestamp_s
            if dt > spec.max_stale_s:
                severity = (
                    "ABORT"
                    if spec.critical and dt >= spec.max_stale_s * self._config.abort_multiplier
                    else ("CRITICAL" if spec.critical else "WARNING")
                )
                new_faults.append(
                    FaultEvent(
                        sensor_id=reading.sensor_id,
                        kind=FaultKind.STALE_TELEMETRY,
                        timestamp_s=ts,
                        severity=severity,
                        message=(
                            f"Stale telemetry gap on '{reading.sensor_id}': "
                            f"{dt:.4f}s > {spec.max_stale_s:.4f}s"
                        ),
                        metric_value=dt,
                        threshold=spec.max_stale_s,
                    )
                )

            seq_gap = 0
            if status.last_sequence_id is not None:
                seq_gap = max(0, reading.sequence_id - status.last_sequence_id - 1)
            time_gap = max(0, int(round(dt / spec.expected_period_s)) - 1) if dt > spec.expected_period_s * 1.5 else 0
            dropped = max(seq_gap, time_gap)

            if dropped > 0:
                status.dropped_frames_total += dropped
                status.consecutive_dropped_frames += dropped
                if status.consecutive_dropped_frames >= spec.max_dropped_frames:
                    severity = (
                        "ABORT"
                        if spec.critical
                        and status.consecutive_dropped_frames >= int(math.ceil(spec.max_dropped_frames * self._config.abort_multiplier))
                        else ("CRITICAL" if spec.critical else "WARNING")
                    )
                    new_faults.append(
                        FaultEvent(
                            sensor_id=reading.sensor_id,
                            kind=FaultKind.DROPPED_FRAME,
                            timestamp_s=ts,
                            severity=severity,
                            message=(
                                f"Dropped frames threshold exceeded on '{reading.sensor_id}': "
                                f"{status.consecutive_dropped_frames} >= {spec.max_dropped_frames}"
                            ),
                            metric_value=float(status.consecutive_dropped_frames),
                            threshold=float(spec.max_dropped_frames),
                        )
                    )
                else:
                    new_faults.append(
                        FaultEvent(
                            sensor_id=reading.sensor_id,
                            kind=FaultKind.DROPPED_FRAME,
                            timestamp_s=ts,
                            severity="WARNING",
                            message=(
                                f"Dropped {dropped} frame(s) on '{reading.sensor_id}' "
                                f"(consecutive={status.consecutive_dropped_frames})"
                            ),
                            metric_value=float(status.consecutive_dropped_frames),
                            threshold=float(spec.max_dropped_frames),
                        )
                    )
            else:
                status.consecutive_dropped_frames = 0

        # 4. Drift magnitude and drift rate evaluation
        alpha = self._config.drift_ema_alpha
        if status.baseline_value is None:
            status.baseline_value = (
                reading.reference_value if reading.reference_value is not None else reading.value
            )

        reference = reading.reference_value if reading.reference_value is not None else status.baseline_value
        residual = abs(reading.value - reference)
        status.ema_drift = alpha * residual + (1.0 - alpha) * status.ema_drift

        drift_rate = 0.0
        if status.last_value is not None and dt is not None and dt > 0.0:
            drift_rate = abs(reading.value - status.last_value) / dt

        if residual > spec.max_drift_magnitude:
            severity = (
                "ABORT"
                if spec.critical and residual >= spec.max_drift_magnitude * self._config.abort_multiplier
                else ("CRITICAL" if spec.critical else "WARNING")
            )
            new_faults.append(
                FaultEvent(
                    sensor_id=reading.sensor_id,
                    kind=FaultKind.DRIFT_EXCEEDED,
                    timestamp_s=ts,
                    severity=severity,
                    message=(
                        f"Drift magnitude exceeded on '{reading.sensor_id}': "
                        f"{residual:.4f} > {spec.max_drift_magnitude:.4f}"
                    ),
                    metric_value=residual,
                    threshold=spec.max_drift_magnitude,
                )
            )
        elif drift_rate > spec.max_drift_rate:
            severity = (
                "ABORT"
                if spec.critical and drift_rate >= spec.max_drift_rate * self._config.abort_multiplier
                else ("CRITICAL" if spec.critical else "WARNING")
            )
            new_faults.append(
                FaultEvent(
                    sensor_id=reading.sensor_id,
                    kind=FaultKind.DRIFT_EXCEEDED,
                    timestamp_s=ts,
                    severity=severity,
                    message=(
                        f"Drift rate exceeded on '{reading.sensor_id}': "
                        f"{drift_rate:.4f}/s > {spec.max_drift_rate:.4f}/s"
                    ),
                    metric_value=drift_rate,
                    threshold=spec.max_drift_rate,
                )
            )

        # Update sensor bookkeeping
        status.frames_received += 1
        status.last_timestamp_s = ts
        status.last_sequence_id = reading.sequence_id
        status.last_value = reading.value

        if new_faults:
            status.fault_count += len(new_faults)
            status.clean_frames = 0
            self._fault_history.extend(new_faults)
        else:
            status.clean_frames += 1

        reason = self._escalate_state(new_faults)
        return self._emit_decision(ts, new_faults, reason)

    def check_staleness(self, now_s: float) -> WatchdogDecision:
        """Periodic heartbeat check for sensors that have stopped emitting frames."""
        if not math.isfinite(now_s) or now_s < self._start_time_s:
            raise ValueError("now_s must be finite and >= start_time_s")

        new_faults: list[FaultEvent] = []
        for sensor_id, spec in self._specs.items():
            status = self._statuses[sensor_id]
            reference_ts = status.last_timestamp_s if status.last_timestamp_s is not None else self._start_time_s
            age = now_s - reference_ts
            if age > spec.max_stale_s:
                severity = (
                    "ABORT"
                    if spec.critical and age >= spec.max_stale_s * self._config.abort_multiplier
                    else ("CRITICAL" if spec.critical else "WARNING")
                )
                fault = FaultEvent(
                    sensor_id=sensor_id,
                    kind=FaultKind.STALE_TELEMETRY,
                    timestamp_s=now_s,
                    severity=severity,
                    message=(
                        f"Sensor '{sensor_id}' stale for {age:.4f}s "
                        f"(limit {spec.max_stale_s:.4f}s)"
                    ),
                    metric_value=age,
                    threshold=spec.max_stale_s,
                )
                status.fault_count += 1
                status.clean_frames = 0
                new_faults.append(fault)
                self._fault_history.append(fault)

        reason = self._escalate_state(new_faults)
        return self._emit_decision(now_s, new_faults, reason)

    def acknowledge_and_reset(self, timestamp_s: float) -> WatchdogDecision:
        """Explicitly clear a latched SAFE_STOP or ABORTED state after operator recovery."""
        if not math.isfinite(timestamp_s) or timestamp_s < self._start_time_s:
            raise ValueError("timestamp_s must be finite and >= start_time_s")

        self._state = HealthState.NOMINAL
        self._warning_fault_streak = 0
        self._start_time_s = timestamp_s
        for status in self._statuses.values():
            status.consecutive_dropped_frames = 0
            status.clean_frames = 0
            status.ema_drift = 0.0
            status.last_timestamp_s = timestamp_s
        return self._emit_decision(
            timestamp_s,
            [],
            "Operator acknowledged fault and reset watchdog to NOMINAL",
        )

    def snapshot(self) -> dict[str, Any]:
        """Return a deterministic JSON-serializable summary of watchdog state."""
        return {
            "state": self._state.value,
            "action": _STATE_TO_ACTION[self._state].value,
            "latched": self.is_latched,
            "warning_fault_streak": self._warning_fault_streak,
            "total_faults": len(self._fault_history),
            "sensors": {
                sensor_id: self._statuses[sensor_id].to_dict()
                for sensor_id in sorted(self._statuses)
            },
        }


def run_simulation(
    specs: list[SensorSpec],
    readings: list[SensorReading],
    config: WatchdogConfig | None = None,
    check_times: list[float] | None = None,
    start_time_s: float = 0.0,
) -> dict[str, Any]:
    """Run a deterministic watchdog trace over readings and periodic staleness checks."""
    watchdog = SensorWatchdog(specs=specs, config=config, start_time_s=start_time_s)

    timeline: list[tuple[float, int, str, Any]] = []
    for idx, reading in enumerate(readings):
        ts = reading.timestamp_s if math.isfinite(reading.timestamp_s) else start_time_s
        timeline.append((ts, 0, f"r-{idx}", reading))
    for idx, check_ts in enumerate(check_times or []):
        timeline.append((check_ts, 1, f"c-{idx}", check_ts))

    timeline.sort(key=lambda item: (item[0], item[1], item[2]))

    decisions: list[dict[str, Any]] = []
    for _, kind_order, _, payload in timeline:
        if kind_order == 0:
            decision = watchdog.ingest(payload)
        else:
            decision = watchdog.check_staleness(payload)
        decisions.append(decision.to_dict())

    return {
        "final_snapshot": watchdog.snapshot(),
        "decisions": decisions,
        "fault_history": [fault.to_dict() for fault in watchdog.fault_history],
    }
