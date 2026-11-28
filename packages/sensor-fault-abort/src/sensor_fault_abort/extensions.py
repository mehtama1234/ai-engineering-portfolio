"""Multi-sensor voting, innovation residual monitoring, degraded-mode control, and black-box recording."""

from __future__ import annotations

import json
import math
import statistics
import time
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .core import HealthState, WatchdogDecision


class OperatingMode(str, Enum):
    """Graceful degradation modes ordered by increasing restriction."""

    NOMINAL = "NOMINAL"
    SLOW = "SLOW"
    SAFE_STOP = "SAFE_STOP"


@dataclass(frozen=True)
class ChannelSample:
    """Single timestamped measurement from one redundant sensor channel."""

    sensor_id: str
    timestamp_s: float
    value: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "sensor_id": self.sensor_id,
            "timestamp_s": round(self.timestamp_s, 6),
            "value": round(self.value, 6) if math.isfinite(self.value) else str(self.value),
        }


@dataclass(frozen=True)
class VotingResult:
    """Output of a multi-sensor voting cycle."""

    timestamp_s: float
    quorum_met: bool
    consensus_value: float | None
    inliers: tuple[str, ...]
    outliers: tuple[str, ...]
    stale_channels: tuple[str, ...]
    residuals: dict[str, float]
    spread: float
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp_s": round(self.timestamp_s, 6),
            "quorum_met": self.quorum_met,
            "consensus_value": round(self.consensus_value, 6) if self.consensus_value is not None else None,
            "inliers": list(self.inliers),
            "outliers": list(self.outliers),
            "stale_channels": list(self.stale_channels),
            "residuals": {
                k: round(v, 6) if math.isfinite(v) else str(v)
                for k, v in sorted(self.residuals.items())
            },
            "spread": round(self.spread, 6) if math.isfinite(self.spread) else str(self.spread),
            "reason": self.reason,
        }


class MultiSensorVoter:
    """Redundant multi-channel sensor voter with outlier isolation and quorum checks."""

    def __init__(
        self,
        tolerance: float,
        min_quorum: int = 2,
        max_age_s: float | None = None,
        strategy: str = "median",
    ) -> None:
        if not math.isfinite(tolerance) or tolerance <= 0.0:
            raise ValueError("tolerance must be a finite positive number")
        if min_quorum < 1:
            raise ValueError("min_quorum must be >= 1")
        if max_age_s is not None and (not math.isfinite(max_age_s) or max_age_s <= 0.0):
            raise ValueError("max_age_s must be finite and > 0.0 when provided")
        if strategy not in ("median", "trimmed_mean"):
            raise ValueError("strategy must be 'median' or 'trimmed_mean'")

        self.tolerance = tolerance
        self.min_quorum = min_quorum
        self.max_age_s = max_age_s
        self.strategy = strategy

    def vote(self, samples: list[ChannelSample], now_s: float | None = None) -> VotingResult:
        """Compute consensus and isolate outlier/stale/non-finite channels."""
        if not samples:
            ts = now_s if now_s is not None and math.isfinite(now_s) else 0.0
            return VotingResult(
                timestamp_s=ts,
                quorum_met=False,
                consensus_value=None,
                inliers=(),
                outliers=(),
                stale_channels=(),
                residuals={},
                spread=0.0,
                reason="No sensor samples provided",
            )

        finite_timestamps = [s.timestamp_s for s in samples if math.isfinite(s.timestamp_s)]
        eval_ts = (
            now_s
            if now_s is not None and math.isfinite(now_s)
            else (max(finite_timestamps) if finite_timestamps else 0.0)
        )

        # Deduplicate by sensor_id keeping the latest sample per channel
        latest_by_id: dict[str, ChannelSample] = {}
        for sample in samples:
            prev = latest_by_id.get(sample.sensor_id)
            if prev is None or (
                math.isfinite(sample.timestamp_s)
                and (not math.isfinite(prev.timestamp_s) or sample.timestamp_s >= prev.timestamp_s)
            ):
                latest_by_id[sample.sensor_id] = sample

        valid_samples: list[ChannelSample] = []
        outliers: list[str] = []
        stale_channels: list[str] = []
        residuals: dict[str, float] = {}

        for sensor_id in sorted(latest_by_id):
            sample = latest_by_id[sensor_id]
            if not math.isfinite(sample.value) or not math.isfinite(sample.timestamp_s):
                outliers.append(sensor_id)
                residuals[sensor_id] = math.inf
                continue
            if self.max_age_s is not None and (eval_ts - sample.timestamp_s) > self.max_age_s:
                stale_channels.append(sensor_id)
                residuals[sensor_id] = math.inf
                continue
            valid_samples.append(sample)

        if len(valid_samples) < self.min_quorum:
            return VotingResult(
                timestamp_s=eval_ts,
                quorum_met=False,
                consensus_value=None,
                inliers=tuple(s.sensor_id for s in valid_samples),
                outliers=tuple(sorted(outliers)),
                stale_channels=tuple(sorted(stale_channels)),
                residuals=residuals,
                spread=0.0,
                reason=(
                    f"Insufficient fresh valid channels ({len(valid_samples)} < quorum {self.min_quorum})"
                ),
            )

        values = [s.value for s in valid_samples]
        anchor = statistics.median(values)

        inlier_samples: list[ChannelSample] = []
        for sample in valid_samples:
            res = abs(sample.value - anchor)
            residuals[sample.sensor_id] = res
            if res <= self.tolerance:
                inlier_samples.append(sample)
            else:
                outliers.append(sample.sensor_id)

        inlier_ids = tuple(s.sensor_id for s in inlier_samples)
        outlier_ids = tuple(sorted(outliers))
        stale_ids = tuple(sorted(stale_channels))

        if len(inlier_samples) < self.min_quorum:
            spread = max(values) - min(values) if values else 0.0
            return VotingResult(
                timestamp_s=eval_ts,
                quorum_met=False,
                consensus_value=None,
                inliers=inlier_ids,
                outliers=outlier_ids,
                stale_channels=stale_ids,
                residuals=residuals,
                spread=spread,
                reason=(
                    f"Quorum lost: {len(inlier_samples)} agreeing channels < min_quorum {self.min_quorum}"
                ),
            )

        inlier_values = sorted(s.value for s in inlier_samples)
        if self.strategy == "trimmed_mean" and len(inlier_values) >= 3:
            consensus = sum(inlier_values[1:-1]) / (len(inlier_values) - 2)
        else:
            consensus = statistics.median(inlier_values)

        # Recompute residuals against final consensus
        for sample in valid_samples:
            residuals[sample.sensor_id] = abs(sample.value - consensus)

        spread = inlier_values[-1] - inlier_values[0]
        if outlier_ids or stale_ids:
            reason = (
                f"Consensus reached with {len(inlier_ids)} inliers; "
                f"isolated {len(outlier_ids)} outlier(s), {len(stale_ids)} stale"
            )
        else:
            reason = f"Unanimous consensus across {len(inlier_ids)} channels"

        return VotingResult(
            timestamp_s=eval_ts,
            quorum_met=True,
            consensus_value=consensus,
            inliers=inlier_ids,
            outliers=outlier_ids,
            stale_channels=stale_ids,
            residuals=residuals,
            spread=spread,
            reason=reason,
        )


@dataclass(frozen=True)
class InnovationStatus:
    """Innovation residual and CUSUM statistics for a sensor channel."""

    sensor_id: str
    timestamp_s: float
    innovation: float
    nis: float
    cusum_pos: float
    cusum_neg: float
    alarm: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "sensor_id": self.sensor_id,
            "timestamp_s": round(self.timestamp_s, 6),
            "innovation": round(self.innovation, 6) if math.isfinite(self.innovation) else str(self.innovation),
            "nis": round(self.nis, 6) if math.isfinite(self.nis) else str(self.nis),
            "cusum_pos": round(self.cusum_pos, 6),
            "cusum_neg": round(self.cusum_neg, 6),
            "alarm": self.alarm,
            "reason": self.reason,
        }


@dataclass
class _ChannelInnovationState:
    cusum_pos: float = 0.0
    cusum_neg: float = 0.0
    ema_innovation: float = 0.0
    samples: int = 0
    alarms: int = 0


class InnovationResidualMonitor:
    """Normalized Innovation Squared (NIS) and two-sided CUSUM residual monitor."""

    def __init__(
        self,
        innovation_variance: float = 0.25,
        nis_threshold: float = 9.0,
        cusum_drift: float = 0.25,
        cusum_threshold: float = 3.0,
        ema_alpha: float = 0.2,
    ) -> None:
        if not math.isfinite(innovation_variance) or innovation_variance <= 0.0:
            raise ValueError("innovation_variance must be finite and > 0.0")
        if not math.isfinite(nis_threshold) or nis_threshold <= 0.0:
            raise ValueError("nis_threshold must be finite and > 0.0")
        if not math.isfinite(cusum_drift) or cusum_drift < 0.0:
            raise ValueError("cusum_drift must be finite and >= 0.0")
        if not math.isfinite(cusum_threshold) or cusum_threshold <= 0.0:
            raise ValueError("cusum_threshold must be finite and > 0.0")
        if not (0.0 < ema_alpha <= 1.0):
            raise ValueError("ema_alpha must be in (0.0, 1.0]")

        self.innovation_variance = innovation_variance
        self.nis_threshold = nis_threshold
        self.cusum_drift = cusum_drift
        self.cusum_threshold = cusum_threshold
        self.ema_alpha = ema_alpha
        self._channels: dict[str, _ChannelInnovationState] = {}

    def update(
        self,
        sensor_id: str,
        timestamp_s: float,
        measured: float,
        predicted: float,
        variance_override: float | None = None,
    ) -> InnovationStatus:
        """Evaluate innovation r = measured - predicted against NIS and CUSUM bounds."""
        state = self._channels.setdefault(sensor_id, _ChannelInnovationState())
        var = variance_override if variance_override is not None else self.innovation_variance
        if not math.isfinite(var) or var <= 0.0:
            raise ValueError("variance_override must be finite and > 0.0")

        if not (math.isfinite(timestamp_s) and math.isfinite(measured) and math.isfinite(predicted)):
            state.alarms += 1
            return InnovationStatus(
                sensor_id=sensor_id,
                timestamp_s=timestamp_s if math.isfinite(timestamp_s) else 0.0,
                innovation=math.nan,
                nis=math.inf,
                cusum_pos=state.cusum_pos,
                cusum_neg=state.cusum_neg,
                alarm=True,
                reason=f"Non-finite innovation input on '{sensor_id}'",
            )

        innovation = measured - predicted
        std = math.sqrt(var)
        normalized = innovation / std
        nis = (innovation * innovation) / var

        state.samples += 1
        state.ema_innovation = self.ema_alpha * innovation + (1.0 - self.ema_alpha) * state.ema_innovation
        # Winsorize normalized residual entering CUSUM so a single-sample NIS spike does not poison CUSUM across clean ticks
        cusum_input = max(-2.5, min(2.5, normalized))
        state.cusum_pos = max(0.0, state.cusum_pos + cusum_input - self.cusum_drift)
        state.cusum_neg = max(0.0, state.cusum_neg - cusum_input - self.cusum_drift)

        nis_alarm = nis > self.nis_threshold
        cusum_alarm = (state.cusum_pos > self.cusum_threshold) or (state.cusum_neg > self.cusum_threshold)
        alarm = nis_alarm or cusum_alarm

        if alarm:
            state.alarms += 1
            reasons: list[str] = []
            if nis_alarm:
                reasons.append(f"NIS {nis:.3f} > {self.nis_threshold:.3f}")
            if cusum_alarm:
                reasons.append(
                    f"CUSUM ({state.cusum_pos:.3f}, {state.cusum_neg:.3f}) > {self.cusum_threshold:.3f}"
                )
            reason = f"Innovation alarm on '{sensor_id}': " + "; ".join(reasons)
        else:
            reason = f"Innovation nominal on '{sensor_id}'"

        return InnovationStatus(
            sensor_id=sensor_id,
            timestamp_s=timestamp_s,
            innovation=innovation,
            nis=nis,
            cusum_pos=state.cusum_pos,
            cusum_neg=state.cusum_neg,
            alarm=alarm,
            reason=reason,
        )

    def reset_channel(self, sensor_id: str) -> None:
        """Clear accumulated CUSUM and EMA state for a sensor channel."""
        if sensor_id in self._channels:
            self._channels[sensor_id] = _ChannelInnovationState()

    def reset_all(self) -> None:
        """Clear accumulated state for all tracked channels."""
        self._channels.clear()


@dataclass(frozen=True)
class ModePolicy:
    """Thresholds and speed scales for NOMINAL -> SLOW -> SAFE_STOP transitions."""

    nominal_speed_scale: float = 1.0
    slow_speed_scale: float = 0.4
    safe_stop_speed_scale: float = 0.0
    slow_entry_faults: int = 1
    safe_stop_faults: int = 3
    recovery_clean_ticks: int = 4

    def __post_init__(self) -> None:
        if not (0.0 <= self.safe_stop_speed_scale <= self.slow_speed_scale <= self.nominal_speed_scale <= 1.0):
            raise ValueError("Speed scales must satisfy 0.0 <= safe_stop <= slow <= nominal <= 1.0")
        if self.slow_entry_faults < 1:
            raise ValueError("slow_entry_faults must be >= 1")
        if self.safe_stop_faults <= self.slow_entry_faults:
            raise ValueError("safe_stop_faults must be > slow_entry_faults")
        if self.recovery_clean_ticks < 1:
            raise ValueError("recovery_clean_ticks must be >= 1")


@dataclass(frozen=True)
class ModeTransition:
    """Recorded transition between graceful degradation modes."""

    timestamp_s: float
    from_mode: OperatingMode
    to_mode: OperatingMode
    speed_scale: float
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp_s": round(self.timestamp_s, 6),
            "from_mode": self.from_mode.value,
            "to_mode": self.to_mode.value,
            "speed_scale": round(self.speed_scale, 4),
            "reason": self.reason,
        }


class DegradedModeController:
    """Manages graceful NOMINAL -> SLOW -> SAFE_STOP transitions with hysteresis and latching."""

    def __init__(self, policy: ModePolicy | None = None) -> None:
        self._policy = policy or ModePolicy()
        self._mode = OperatingMode.NOMINAL
        self._fault_streak = 0
        self._clean_streak = 0
        self._transitions: list[ModeTransition] = []

    @property
    def mode(self) -> OperatingMode:
        return self._mode

    @property
    def is_latched(self) -> bool:
        return self._mode == OperatingMode.SAFE_STOP

    @property
    def speed_scale(self) -> float:
        if self._mode == OperatingMode.NOMINAL:
            return self._policy.nominal_speed_scale
        if self._mode == OperatingMode.SLOW:
            return self._policy.slow_speed_scale
        return self._policy.safe_stop_speed_scale

    @property
    def transitions(self) -> list[ModeTransition]:
        return list(self._transitions)

    def _set_mode(self, timestamp_s: float, target: OperatingMode, reason: str) -> ModeTransition | None:
        if target == self._mode:
            return None
        prev = self._mode
        self._mode = target
        transition = ModeTransition(
            timestamp_s=timestamp_s,
            from_mode=prev,
            to_mode=target,
            speed_scale=self.speed_scale,
            reason=reason,
        )
        self._transitions.append(transition)
        return transition

    def step(
        self,
        timestamp_s: float,
        *,
        quorum_met: bool,
        degraded_fault_count: int = 0,
        severe_fault: bool = False,
        watchdog_decision: WatchdogDecision | None = None,
        reason: str = "",
    ) -> ModeTransition | None:
        """Advance the degraded-mode state machine for one control tick."""
        if self._mode == OperatingMode.SAFE_STOP:
            return None

        wd_severe = watchdog_decision is not None and watchdog_decision.state in (
            HealthState.SAFE_STOP,
            HealthState.ABORTED,
        )
        wd_degraded = watchdog_decision is not None and watchdog_decision.state == HealthState.DEGRADED

        if severe_fault or not quorum_met or wd_severe:
            self._fault_streak += max(1, degraded_fault_count)
            self._clean_streak = 0
            stop_reason = reason or (
                "Quorum lost" if not quorum_met else ("Watchdog latched stop" if wd_severe else "Severe sensor fault")
            )
            return self._set_mode(timestamp_s, OperatingMode.SAFE_STOP, stop_reason)

        tick_faults = degraded_fault_count + (1 if wd_degraded else 0)
        if tick_faults > 0:
            self._fault_streak += tick_faults
            self._clean_streak = 0
            if self._fault_streak >= self._policy.safe_stop_faults:
                stop_reason = reason or f"Accumulated {self._fault_streak} degraded faults"
                return self._set_mode(timestamp_s, OperatingMode.SAFE_STOP, stop_reason)
            if self._fault_streak >= self._policy.slow_entry_faults and self._mode == OperatingMode.NOMINAL:
                slow_reason = reason or f"Entered SLOW mode after {self._fault_streak} degraded fault(s)"
                return self._set_mode(timestamp_s, OperatingMode.SLOW, slow_reason)
            return None

        # Clean tick
        self._clean_streak += 1
        if self._mode == OperatingMode.SLOW and self._clean_streak >= self._policy.recovery_clean_ticks:
            self._fault_streak = 0
            return self._set_mode(
                timestamp_s,
                OperatingMode.NOMINAL,
                f"Recovered to NOMINAL after {self._clean_streak} clean ticks",
            )
        if self._mode == OperatingMode.NOMINAL and self._clean_streak >= self._policy.recovery_clean_ticks:
            self._fault_streak = 0
        return None

    def reset(self, timestamp_s: float, reason: str = "Operator reset to NOMINAL") -> ModeTransition | None:
        """Explicitly clear a latched SAFE_STOP or SLOW mode back to NOMINAL."""
        self._fault_streak = 0
        self._clean_streak = 0
        return self._set_mode(timestamp_s, OperatingMode.NOMINAL, reason)


@dataclass(frozen=True)
class BlackBoxFrame:
    """Immutable telemetry and safety-state snapshot stored in the black-box ring buffer."""

    seq: int
    timestamp_s: float
    mode: OperatingMode
    speed_scale: float
    consensus_value: float | None
    inliers: tuple[str, ...]
    outliers: tuple[str, ...]
    max_nis: float
    reason: str
    readings: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "timestamp_s": round(self.timestamp_s, 6),
            "mode": self.mode.value,
            "speed_scale": round(self.speed_scale, 4),
            "consensus_value": round(self.consensus_value, 6) if self.consensus_value is not None else None,
            "inliers": list(self.inliers),
            "outliers": list(self.outliers),
            "max_nis": round(self.max_nis, 6) if math.isfinite(self.max_nis) else str(self.max_nis),
            "reason": self.reason,
            "readings": {
                k: round(v, 6) if math.isfinite(v) else str(v)
                for k, v in sorted(self.readings.items())
            },
        }


class BlackBoxRingBuffer:
    """Fixed-capacity flight-recorder ring buffer with incident freeze-on-trigger."""

    def __init__(self, capacity: int = 256, post_trigger_frames: int = 0) -> None:
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        if post_trigger_frames < 0:
            raise ValueError("post_trigger_frames must be >= 0")

        self._capacity = capacity
        self._post_trigger_frames = post_trigger_frames
        self._buffer: deque[BlackBoxFrame] = deque(maxlen=capacity)
        self._total_recorded = 0
        self._dropped_when_frozen = 0
        self._triggered = False
        self._frozen = False
        self._post_trigger_remaining = 0
        self._trigger_reason: str | None = None

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def is_frozen(self) -> bool:
        return self._frozen

    @property
    def total_recorded(self) -> int:
        return self._total_recorded

    @property
    def dropped_when_frozen(self) -> int:
        return self._dropped_when_frozen

    def __len__(self) -> int:
        return len(self._buffer)

    def record(self, frame: BlackBoxFrame) -> bool:
        """Append a frame unless the ring buffer is frozen after a trigger event."""
        if self._frozen:
            self._dropped_when_frozen += 1
            return False

        self._buffer.append(frame)
        self._total_recorded += 1

        if self._triggered:
            if self._post_trigger_remaining <= 0:
                self._frozen = True
            else:
                self._post_trigger_remaining -= 1
                if self._post_trigger_remaining == 0:
                    self._frozen = True
        return True

    def trigger_freeze(self, reason: str = "Incident trigger") -> None:
        """Arm freeze-on-trigger; freezes immediately if post_trigger_frames == 0."""
        if self._triggered:
            return
        self._triggered = True
        self._trigger_reason = reason
        if self._post_trigger_frames == 0:
            self._frozen = True
        else:
            self._post_trigger_remaining = self._post_trigger_frames

    def unfreeze(self) -> None:
        """Resume recording after incident data has been extracted."""
        self._triggered = False
        self._frozen = False
        self._post_trigger_remaining = 0
        self._trigger_reason = None

    def dump(self) -> list[BlackBoxFrame]:
        """Return frames in chronological order."""
        return list(self._buffer)

    def since(self, timestamp_s: float) -> list[BlackBoxFrame]:
        """Return buffered frames at or after timestamp_s."""
        return [frame for frame in self._buffer if frame.timestamp_s >= timestamp_s]

    def summary(self) -> dict[str, Any]:
        frames = list(self._buffer)
        return {
            "capacity": self._capacity,
            "buffered_frames": len(frames),
            "total_recorded": self._total_recorded,
            "dropped_when_frozen": self._dropped_when_frozen,
            "frozen": self._frozen,
            "trigger_reason": self._trigger_reason,
            "first_timestamp_s": round(frames[0].timestamp_s, 6) if frames else None,
            "last_timestamp_s": round(frames[-1].timestamp_s, 6) if frames else None,
        }

    def export_json(self) -> str:
        """Serialize summary and buffered frames deterministically to JSON."""
        payload = {
            "summary": self.summary(),
            "frames": [frame.to_dict() for frame in self._buffer],
        }
        return json.dumps(payload, indent=2, sort_keys=True)


@dataclass(frozen=True)
class SupervisorStep:
    """Combined output of one RedundantSafetySupervisor control tick."""

    seq: int
    timestamp_s: float
    mode: OperatingMode
    speed_scale: float
    voting: VotingResult
    innovations: dict[str, InnovationStatus]
    transition: ModeTransition | None
    recorded_in_black_box: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "timestamp_s": round(self.timestamp_s, 6),
            "mode": self.mode.value,
            "speed_scale": round(self.speed_scale, 4),
            "voting": self.voting.to_dict(),
            "innovations": {k: v.to_dict() for k, v in sorted(self.innovations.items())},
            "transition": self.transition.to_dict() if self.transition is not None else None,
            "recorded_in_black_box": self.recorded_in_black_box,
        }


class RedundantSafetySupervisor:
    """Integrates multi-sensor voting, innovation monitoring, degraded-mode control, and black-box recording."""

    def __init__(
        self,
        voter: MultiSensorVoter,
        innovation_monitor: InnovationResidualMonitor | None = None,
        mode_controller: DegradedModeController | None = None,
        black_box: BlackBoxRingBuffer | None = None,
        freeze_on_safe_stop: bool = True,
    ) -> None:
        self.voter = voter
        self.innovation_monitor = (
            innovation_monitor if innovation_monitor is not None else InnovationResidualMonitor()
        )
        self.mode_controller = (
            mode_controller if mode_controller is not None else DegradedModeController()
        )
        self.black_box = (
            black_box if black_box is not None else BlackBoxRingBuffer(capacity=256, post_trigger_frames=4)
        )
        self.freeze_on_safe_stop = freeze_on_safe_stop
        self._seq = 0
        self._last_consensus: float | None = None

    def step(
        self,
        samples: list[ChannelSample],
        *,
        predicted_value: float | None = None,
        now_s: float | None = None,
        watchdog_decision: WatchdogDecision | None = None,
    ) -> SupervisorStep:
        """Process one multi-sensor tick across voter, innovation monitor, mode controller, and black box."""
        self._seq += 1
        voting = self.voter.vote(samples, now_s=now_s)
        ts = voting.timestamp_s

        reference = (
            predicted_value
            if predicted_value is not None
            else (voting.consensus_value if voting.consensus_value is not None else self._last_consensus)
        )

        innovations: dict[str, InnovationStatus] = {}
        innovation_alarms = 0
        max_nis = 0.0
        for sample in samples:
            if reference is not None:
                status = self.innovation_monitor.update(
                    sensor_id=sample.sensor_id,
                    timestamp_s=sample.timestamp_s,
                    measured=sample.value,
                    predicted=reference,
                )
                innovations[sample.sensor_id] = status
                if status.alarm:
                    innovation_alarms += 1
                if math.isfinite(status.nis) and status.nis > max_nis:
                    max_nis = status.nis
                elif not math.isfinite(status.nis):
                    max_nis = math.inf

        if voting.consensus_value is not None:
            self._last_consensus = voting.consensus_value

        degraded_faults = len(voting.outliers) + len(voting.stale_channels) + innovation_alarms
        transition = self.mode_controller.step(
            ts,
            quorum_met=voting.quorum_met,
            degraded_fault_count=degraded_faults,
            watchdog_decision=watchdog_decision,
            reason=voting.reason,
        )

        frame = BlackBoxFrame(
            seq=self._seq,
            timestamp_s=ts,
            mode=self.mode_controller.mode,
            speed_scale=self.mode_controller.speed_scale,
            consensus_value=voting.consensus_value,
            inliers=voting.inliers,
            outliers=voting.outliers,
            max_nis=max_nis,
            reason=transition.reason if transition is not None else voting.reason,
            readings={s.sensor_id: s.value for s in samples},
        )
        recorded = self.black_box.record(frame)

        if self.freeze_on_safe_stop and self.mode_controller.mode == OperatingMode.SAFE_STOP:
            self.black_box.trigger_freeze(reason=frame.reason)

        return SupervisorStep(
            seq=self._seq,
            timestamp_s=ts,
            mode=self.mode_controller.mode,
            speed_scale=self.mode_controller.speed_scale,
            voting=voting,
            innovations=innovations,
            transition=transition,
            recorded_in_black_box=recorded,
        )


def run_benchmark(
    ticks: int = 1000,
    channels: int = 5,
    ring_capacity: int = 256,
) -> dict[str, Any]:
    """Run a fast, deterministic multi-sensor voting and degraded-mode benchmark."""
    if ticks < 20:
        raise ValueError("ticks must be >= 20")
    if channels < 3:
        raise ValueError("channels must be >= 3")

    voter = MultiSensorVoter(tolerance=0.5, min_quorum=max(2, (channels // 2) + 1), max_age_s=0.1)
    monitor = InnovationResidualMonitor(
        innovation_variance=0.04,
        nis_threshold=9.0,
        cusum_drift=0.35,
        cusum_threshold=4.5,
    )
    controller = DegradedModeController(
        ModePolicy(slow_entry_faults=1, safe_stop_faults=4, recovery_clean_ticks=5)
    )
    black_box = BlackBoxRingBuffer(capacity=ring_capacity, post_trigger_frames=3)
    supervisor = RedundantSafetySupervisor(
        voter=voter,
        innovation_monitor=monitor,
        mode_controller=controller,
        black_box=black_box,
        freeze_on_safe_stop=True,
    )

    dt = 0.01
    slow_inject_tick = ticks // 3
    quorum_loss_tick = ticks - 10
    outliers_detected = 0
    innovation_alarms = 0

    t0 = time.perf_counter()
    for i in range(1, ticks + 1):
        ts = i * dt
        base = math.sin(ts * 2.0) * 10.0
        samples: list[ChannelSample] = []
        for ch in range(channels):
            # Deterministic small inter-channel jitter
            noise = ((i * 7 + ch * 13) % 11 - 5) * 0.008
            val = base + noise
            if i == slow_inject_tick and ch == 0:
                # Single-channel spike -> isolated by voter, transitions NOMINAL -> SLOW
                val = base + 2.5
            elif i >= quorum_loss_tick and ch < (channels // 2) + 1:
                # Majority divergence -> quorum loss -> latched SAFE_STOP
                val = base + (ch + 1) * 5.0
            samples.append(ChannelSample(sensor_id=f"ch_{ch}", timestamp_s=ts, value=val))

        result = supervisor.step(samples, predicted_value=base, now_s=ts)
        outliers_detected += len(result.voting.outliers)
        innovation_alarms += sum(1 for st in result.innovations.values() if st.alarm)

    elapsed_s = time.perf_counter() - t0
    elapsed_ms = elapsed_s * 1000.0
    total_samples = ticks * channels

    return {
        "benchmark": "sensor_fault_abort_redundant_supervisor",
        "ticks": ticks,
        "channels": channels,
        "total_samples": total_samples,
        "elapsed_ms": round(elapsed_ms, 3),
        "throughput_ticks_per_sec": round(ticks / elapsed_s, 1) if elapsed_s > 0 else 0.0,
        "throughput_samples_per_sec": round(total_samples / elapsed_s, 1) if elapsed_s > 0 else 0.0,
        "final_mode": controller.mode.value,
        "mode_transitions": [t.to_dict() for t in controller.transitions],
        "outliers_detected": outliers_detected,
        "innovation_alarms": innovation_alarms,
        "black_box": black_box.summary(),
        "within_200ms_budget": elapsed_ms <= 200.0,
    }
