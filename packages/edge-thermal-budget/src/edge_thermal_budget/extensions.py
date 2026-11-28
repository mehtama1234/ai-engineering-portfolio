"""Multi-node RC thermal network transient simulator, DVFS stepping, and FPS envelopes."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
import time
from typing import Any, Sequence

from .core import (
    AcceleratorSpec,
    WorkloadStage,
    build_demo_scenario,
    evaluate_stage,
)

VALID_SPIKE_PROFILES = ("step", "trapezoid", "half_sine")


@dataclass(frozen=True)
class RCThermalNetwork:
    """Two-node Cauer RC thermal network (Junction -> Case/Heatsink -> Ambient)."""

    r_jc_c_per_w: float
    c_j_j_per_c: float
    r_ca_c_per_w: float
    c_c_j_per_c: float
    base_ambient_c: float
    junction_max_c: float
    case_max_c: float | None = None

    def validate(self) -> None:
        if self.r_jc_c_per_w <= 0.0:
            raise ValueError("r_jc_c_per_w must be positive.")
        if self.c_j_j_per_c <= 0.0:
            raise ValueError("c_j_j_per_c must be positive.")
        if self.r_ca_c_per_w <= 0.0:
            raise ValueError("r_ca_c_per_w must be positive.")
        if self.c_c_j_per_c <= 0.0:
            raise ValueError("c_c_j_per_c must be positive.")
        if self.base_ambient_c >= self.junction_max_c:
            raise ValueError("base_ambient_c must be strictly less than junction_max_c.")
        if self.case_max_c is not None:
            if not (self.base_ambient_c < self.case_max_c < self.junction_max_c):
                raise ValueError(
                    "case_max_c must satisfy base_ambient_c < case_max_c < junction_max_c."
                )

    @property
    def total_thermal_resistance_c_per_w(self) -> float:
        return self.r_jc_c_per_w + self.r_ca_c_per_w

    @property
    def junction_time_constant_s(self) -> float:
        return self.r_jc_c_per_w * self.c_j_j_per_c

    @property
    def case_time_constant_s(self) -> float:
        return self.r_ca_c_per_w * self.c_c_j_per_c


@dataclass(frozen=True)
class AmbientSpike:
    """Time-bounded ambient temperature disturbance (e.g. enclosure heat or solar load)."""

    start_s: float
    duration_s: float
    delta_c: float
    profile: str = "trapezoid"

    def validate(self) -> None:
        if self.start_s < 0.0:
            raise ValueError("AmbientSpike start_s must be non-negative.")
        if self.duration_s <= 0.0:
            raise ValueError("AmbientSpike duration_s must be positive.")
        if self.profile not in VALID_SPIKE_PROFILES:
            raise ValueError(
                f"AmbientSpike profile must be one of {VALID_SPIKE_PROFILES}, got {self.profile!r}."
            )

    def delta_at(self, time_s: float) -> float:
        """Evaluate ambient temperature offset in Celsius at time_s."""
        if time_s < self.start_s or time_s > self.start_s + self.duration_s:
            return 0.0
        rel = (time_s - self.start_s) / self.duration_s
        if self.profile == "step":
            return self.delta_c
        if self.profile == "half_sine":
            return self.delta_c * math.sin(math.pi * rel)
        # Trapezoid: 20% ramp-up, 60% plateau, 20% ramp-down
        if rel < 0.2:
            return self.delta_c * (rel / 0.2)
        if rel > 0.8:
            return self.delta_c * ((1.0 - rel) / 0.2)
        return self.delta_c


@dataclass(frozen=True)
class DVFSStep:
    """Discrete Operating Performance Point (OPP) with thermal trip and hysteresis."""

    name: str
    clock_scale: float
    trip_temp_c: float
    hysteresis_c: float = 3.0
    power_scale: float | None = None

    def validate(self) -> None:
        if not self.name.strip():
            raise ValueError("DVFSStep name must be non-empty.")
        if not (0.0 < self.clock_scale <= 1.0):
            raise ValueError("DVFSStep clock_scale must be in (0, 1].")
        if self.hysteresis_c < 0.0:
            raise ValueError("DVFSStep hysteresis_c must be non-negative.")
        if self.power_scale is not None and not (0.0 < self.power_scale <= 1.0):
            raise ValueError("DVFSStep power_scale must be in (0, 1].")


@dataclass(frozen=True)
class RCNetworkStep:
    """Single timestamped sample in a 2-node RC thermal network transient simulation."""

    time_s: float
    ambient_c: float
    junction_temp_c: float
    case_temp_c: float
    dvfs_state: str
    clock_scale: float
    power_w: float
    total_latency_ms: float
    total_duty_cycle: float
    effective_fps: float
    deadline_missed: bool


@dataclass(frozen=True)
class RCNetworkSimulationResult:
    """Complete result from a 2-node RC network transient simulation with DVFS stepping."""

    accelerator: str
    duration_s: float
    dt_s: float
    peak_ambient_c: float
    peak_junction_c: float
    peak_case_c: float
    final_junction_c: float
    final_case_c: float
    dvfs_transitions: int
    time_in_dvfs_state_s: dict[str, float]
    min_clock_scale: float
    average_power_w: float
    peak_power_w: float
    effective_fps_min: float
    effective_fps_avg: float
    deadline_miss_fraction: float
    thermal_shutdown: bool
    case_limit_exceeded: bool
    feasible: bool
    warnings: list[str]
    trace: list[RCNetworkStep]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BurstEnvelopeWindow:
    """Maximum feasible burst FPS envelope for a fixed duration window."""

    window_s: float
    max_burst_fps: float
    headroom_ratio: float
    burst_power_w: float
    peak_junction_c: float
    peak_case_c: float
    min_clock_scale: float


@dataclass(frozen=True)
class FPSEnvelopeReport:
    """Sustained vs burst FPS envelope report for an edge accelerator workload."""

    accelerator: str
    nominal_pipeline_fps: float
    peak_unthrottled_fps: float
    sustained_fps: float
    sustained_power_w: float
    sustained_steady_junction_c: float
    sustained_steady_case_c: float
    burst_envelopes: list[BurstEnvelopeWindow]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_ambient_c(
    base_ambient_c: float,
    time_s: float,
    spikes: Sequence[AmbientSpike] = (),
) -> float:
    """Compute instantaneous ambient temperature including all active spikes."""
    total_delta = 0.0
    for spike in spikes:
        total_delta += spike.delta_at(time_s)
    return base_ambient_c + total_delta


def _validate_dvfs_table(dvfs_steps: Sequence[DVFSStep]) -> list[DVFSStep]:
    if not dvfs_steps:
        raise ValueError("At least one DVFSStep is required.")
    steps = list(dvfs_steps)
    for step in steps:
        step.validate()
    # Must be ordered from highest clock_scale to lowest clock_scale.
    for idx in range(1, len(steps)):
        if steps[idx].clock_scale > steps[idx - 1].clock_scale:
            raise ValueError(
                "dvfs_steps must be ordered from highest clock_scale to lowest clock_scale."
            )
        if steps[idx].trip_temp_c < steps[idx - 1].trip_temp_c:
            raise ValueError(
                "dvfs_steps must have non-decreasing trip_temp_c as clock_scale decreases."
            )
    return steps


def _select_dvfs_index(
    current_idx: int,
    junction_temp_c: float,
    case_temp_c: float,
    case_max_c: float | None,
    dvfs_steps: list[DVFSStep],
) -> int:
    """Update discrete DVFS OPP index using thermal trip thresholds and hysteresis."""
    idx = current_idx
    last_idx = len(dvfs_steps) - 1

    # Step down if junction temperature exceeds current OPP trip threshold.
    while idx < last_idx and junction_temp_c >= dvfs_steps[idx].trip_temp_c:
        idx += 1

    # Also enforce optional case/skin temperature ceiling by stepping down one OPP.
    if case_max_c is not None and case_temp_c >= case_max_c and idx < last_idx:
        idx += 1
        return idx

    # Step up only when cooled below previous state's trip threshold minus hysteresis
    # (and case temperature has at least 2 C margin below case_max_c if configured).
    case_cool_ok = case_max_c is None or case_temp_c <= (case_max_c - 2.0)
    if idx == current_idx and case_cool_ok:
        while idx > 0:
            prev = dvfs_steps[idx - 1]
            if junction_temp_c <= (prev.trip_temp_c - prev.hysteresis_c):
                idx -= 1
            else:
                break
    return idx


def _step_cauer_2node_implicit(
    t_j: float,
    t_c: float,
    power_w: float,
    ambient_c: float,
    network: RCThermalNetwork,
    dt_s: float,
) -> tuple[float, float]:
    """Unconditionally stable 2-node Cauer RC step via closed-form backward Euler."""
    alpha_jc = dt_s / (network.c_j_j_per_c * network.r_jc_c_per_w)
    beta_jc = dt_s / (network.c_c_j_per_c * network.r_jc_c_per_w)
    beta_ca = dt_s / (network.c_c_j_per_c * network.r_ca_c_per_w)

    a = 1.0 + alpha_jc
    b = -alpha_jc
    c = -beta_jc
    d = 1.0 + beta_jc + beta_ca

    rhs_j = t_j + (dt_s / network.c_j_j_per_c) * power_w
    rhs_c = t_c + beta_ca * ambient_c

    det = a * d - b * c
    next_t_j = (d * rhs_j - b * rhs_c) / det
    next_t_c = (-c * rhs_j + a * rhs_c) / det
    return next_t_j, next_t_c


def _evaluate_pipeline_at_opp(
    stages: Sequence[WorkloadStage],
    accelerator: AcceleratorSpec,
    opp: DVFSStep,
) -> tuple[float, float, float, float, bool]:
    """Evaluate total latency, duty cycle, power, effective FPS, and deadline status."""
    total_latency_ms = 0.0
    total_duty_cycle = 0.0
    any_budget_miss = False
    nominal_fps = min(stage.target_hz for stage in stages)

    for stage in stages:
        metrics = evaluate_stage(stage, accelerator, clock_scale=opp.clock_scale)
        total_latency_ms += metrics.latency_ms
        total_duty_cycle += metrics.duty_cycle
        if not metrics.meets_budget:
            any_budget_miss = True

    if opp.power_scale is not None:
        dynamic_scale = opp.power_scale
    else:
        dynamic_scale = opp.clock_scale ** accelerator.voltage_freq_exponent

    active_dynamic_w = accelerator.peak_compute_power_w * dynamic_scale
    power_w = accelerator.idle_power_w + active_dynamic_w * min(total_duty_cycle, 1.0)
    deadline_missed = any_budget_miss or total_duty_cycle > 1.0

    # Effective achievable pipeline FPS drops proportionally if duty cycle saturates > 1.0.
    effective_fps = nominal_fps if total_duty_cycle <= 1.0 else (nominal_fps / total_duty_cycle)
    return total_latency_ms, total_duty_cycle, power_w, effective_fps, deadline_missed


def simulate_rc_network_transient(
    accelerator: AcceleratorSpec,
    network: RCThermalNetwork,
    stages: Sequence[WorkloadStage],
    dvfs_steps: Sequence[DVFSStep],
    ambient_spikes: Sequence[AmbientSpike] = (),
    duration_s: float = 300.0,
    dt_s: float = 0.5,
    initial_junction_c: float | None = None,
    initial_case_c: float | None = None,
    sample_every: int = 1,
) -> RCNetworkSimulationResult:
    """Simulate a 2-node Cauer RC thermal network under ambient spikes and discrete DVFS."""
    accelerator.validate()
    network.validate()
    if not stages:
        raise ValueError("At least one WorkloadStage is required.")
    stage_list = list(stages)
    for stage in stage_list:
        stage.validate()
    opp_table = _validate_dvfs_table(dvfs_steps)
    spike_list = list(ambient_spikes)
    for spike in spike_list:
        spike.validate()
    if duration_s <= 0.0:
        raise ValueError("duration_s must be positive.")
    if dt_s <= 0.0 or dt_s > duration_s:
        raise ValueError("dt_s must be positive and <= duration_s.")
    if sample_every < 1:
        raise ValueError("sample_every must be >= 1.")

    amb_0 = evaluate_ambient_c(network.base_ambient_c, 0.0, spike_list)
    t_j = amb_0 if initial_junction_c is None else initial_junction_c
    t_c = amb_0 if initial_case_c is None else initial_case_c
    if t_j < -55.0 or t_j > network.junction_max_c + 30.0:
        raise ValueError("initial_junction_c is outside physical operating bounds.")
    if t_c < -55.0 or t_c > network.junction_max_c + 30.0:
        raise ValueError("initial_case_c is outside physical operating bounds.")

    steps = max(1, int(round(duration_s / dt_s)))
    opp_metrics = [
        _evaluate_pipeline_at_opp(stage_list, accelerator, opp) for opp in opp_table
    ]
    opp_idx = _select_dvfs_index(0, t_j, t_c, network.case_max_c, opp_table)
    dvfs_transitions = 0
    time_in_state: dict[str, float] = {step.name: 0.0 for step in opp_table}

    trace: list[RCNetworkStep] = []
    peak_ambient_c = amb_0
    peak_junction_c = t_j
    peak_case_c = t_c
    min_clock_scale = 1.0
    peak_power_w = 0.0
    power_sum = 0.0
    fps_sum = 0.0
    effective_fps_min = float("inf")
    deadline_miss_steps = 0
    thermal_shutdown = False
    case_limit_exceeded = False

    for step_idx in range(steps + 1):
        current_time_s = round(step_idx * dt_s, 4)
        ambient_c = evaluate_ambient_c(network.base_ambient_c, current_time_s, spike_list)

        next_opp_idx = _select_dvfs_index(opp_idx, t_j, t_c, network.case_max_c, opp_table)
        if next_opp_idx != opp_idx:
            dvfs_transitions += 1
            opp_idx = next_opp_idx
        opp = opp_table[opp_idx]

        total_latency_ms, total_duty_cycle, power_w, effective_fps, deadline_missed = (
            opp_metrics[opp_idx]
        )

        if step_idx < steps:
            time_in_state[opp.name] += dt_s
        if deadline_missed:
            deadline_miss_steps += 1
        if t_j >= network.junction_max_c:
            thermal_shutdown = True
        if network.case_max_c is not None and t_c > network.case_max_c:
            case_limit_exceeded = True

        peak_ambient_c = max(peak_ambient_c, ambient_c)
        peak_junction_c = max(peak_junction_c, t_j)
        peak_case_c = max(peak_case_c, t_c)
        min_clock_scale = min(min_clock_scale, opp.clock_scale)
        peak_power_w = max(peak_power_w, power_w)
        power_sum += power_w
        fps_sum += effective_fps
        effective_fps_min = min(effective_fps_min, effective_fps)

        if step_idx % sample_every == 0 or step_idx == steps:
            trace.append(
                RCNetworkStep(
                    time_s=current_time_s,
                    ambient_c=round(ambient_c, 3),
                    junction_temp_c=round(t_j, 3),
                    case_temp_c=round(t_c, 3),
                    dvfs_state=opp.name,
                    clock_scale=round(opp.clock_scale, 4),
                    power_w=round(power_w, 3),
                    total_latency_ms=round(total_latency_ms, 3),
                    total_duty_cycle=round(total_duty_cycle, 4),
                    effective_fps=round(effective_fps, 3),
                    deadline_missed=deadline_missed,
                )
            )

        if step_idx < steps:
            next_ambient_c = evaluate_ambient_c(
                network.base_ambient_c, (step_idx + 1) * dt_s, spike_list
            )
            t_j, t_c = _step_cauer_2node_implicit(
                t_j=t_j,
                t_c=t_c,
                power_w=power_w,
                ambient_c=next_ambient_c,
                network=network,
                dt_s=dt_s,
            )

    total_points = steps + 1
    deadline_miss_fraction = deadline_miss_steps / total_points
    warnings: list[str] = []
    if thermal_shutdown:
        warnings.append(
            f"Junction temperature reached shutdown limit ({network.junction_max_c:.1f} C)."
        )
    if case_limit_exceeded and network.case_max_c is not None:
        warnings.append(
            f"Case temperature exceeded enclosure limit ({network.case_max_c:.1f} C)."
        )
    if deadline_miss_steps > 0:
        warnings.append(
            f"Latency or duty-cycle deadlines missed in {deadline_miss_fraction * 100.0:.1f}% of steps."
        )
    if dvfs_transitions > 0:
        warnings.append(f"DVFS governor executed {dvfs_transitions} OPP transitions.")

    feasible = (not thermal_shutdown) and (deadline_miss_steps == 0)

    return RCNetworkSimulationResult(
        accelerator=accelerator.name,
        duration_s=round(duration_s, 3),
        dt_s=round(dt_s, 3),
        peak_ambient_c=round(peak_ambient_c, 3),
        peak_junction_c=round(peak_junction_c, 3),
        peak_case_c=round(peak_case_c, 3),
        final_junction_c=round(t_j, 3),
        final_case_c=round(t_c, 3),
        dvfs_transitions=dvfs_transitions,
        time_in_dvfs_state_s={k: round(v, 3) for k, v in time_in_state.items()},
        min_clock_scale=round(min_clock_scale, 4),
        average_power_w=round(power_sum / total_points, 3),
        peak_power_w=round(peak_power_w, 3),
        effective_fps_min=round(effective_fps_min, 3),
        effective_fps_avg=round(fps_sum / total_points, 3),
        deadline_miss_fraction=round(deadline_miss_fraction, 4),
        thermal_shutdown=thermal_shutdown,
        case_limit_exceeded=case_limit_exceeded,
        feasible=feasible,
        warnings=warnings,
        trace=trace,
    )


def _scale_pipeline_fps(stages: Sequence[WorkloadStage], scale: float) -> list[WorkloadStage]:
    return [
        WorkloadStage(
            name=s.name,
            ops_gops=s.ops_gops,
            memory_mb=s.memory_mb,
            target_hz=s.target_hz * scale,
            latency_budget_ms=s.latency_budget_ms,
            efficiency=s.efficiency,
        )
        for s in stages
    ]


def compute_fps_envelope(
    accelerator: AcceleratorSpec,
    network: RCThermalNetwork,
    stages: Sequence[WorkloadStage],
    dvfs_steps: Sequence[DVFSStep],
    burst_windows_s: Sequence[float] = (5.0, 15.0, 30.0, 60.0),
    sustained_horizon_s: float = 600.0,
    dt_s: float = 1.0,
    ambient_spikes: Sequence[AmbientSpike] = (),
    iterations: int = 12,
) -> FPSEnvelopeReport:
    """Compute sustained vs burst FPS envelopes using binary search over RC transient runs."""
    accelerator.validate()
    network.validate()
    if not stages:
        raise ValueError("At least one WorkloadStage is required.")
    stage_list = list(stages)
    for stage in stage_list:
        stage.validate()
    opp_table = _validate_dvfs_table(dvfs_steps)
    if not burst_windows_s:
        raise ValueError("At least one burst window duration is required.")
    for w in burst_windows_s:
        if w <= 0.0:
            raise ValueError("All burst window durations must be positive.")
    if sustained_horizon_s <= 0.0:
        raise ValueError("sustained_horizon_s must be positive.")
    if dt_s <= 0.0:
        raise ValueError("dt_s must be positive.")

    nominal_fps = min(s.target_hz for s in stage_list)
    top_opp = opp_table[0]
    _, nominal_duty, _, _, _ = _evaluate_pipeline_at_opp(stage_list, accelerator, top_opp)
    max_scale_cap = 1.0 / nominal_duty if nominal_duty > 0.0 else 1.0
    peak_unthrottled_fps = nominal_fps * max_scale_cap

    # 1. Binary search sustained FPS over sustained_horizon_s.
    low = 0.0
    high = max_scale_cap
    best_sustained_scale = 0.0
    best_sustained_res: RCNetworkSimulationResult | None = None
    sus_dt = min(dt_s, sustained_horizon_s)
    sus_sample = max(1, int(round(sustained_horizon_s / sus_dt)))

    for _ in range(iterations):
        mid = (low + high) / 2.0
        if mid <= 1e-6:
            break
        res = simulate_rc_network_transient(
            accelerator=accelerator,
            network=network,
            stages=_scale_pipeline_fps(stage_list, mid),
            dvfs_steps=opp_table,
            ambient_spikes=ambient_spikes,
            duration_s=sustained_horizon_s,
            dt_s=sus_dt,
            sample_every=sus_sample,
        )
        if res.feasible:
            best_sustained_scale = mid
            best_sustained_res = res
            low = mid
        else:
            high = mid

    sustained_fps = nominal_fps * best_sustained_scale
    sustained_power_w = best_sustained_res.average_power_w if best_sustained_res else accelerator.idle_power_w
    sustained_j_c = best_sustained_res.final_junction_c if best_sustained_res else network.base_ambient_c
    sustained_c_c = best_sustained_res.final_case_c if best_sustained_res else network.base_ambient_c

    # 2. Binary search burst FPS for each requested burst window starting from ambient equilibrium.
    burst_envelopes: list[BurstEnvelopeWindow] = []
    for window_s in burst_windows_s:
        win_dt = min(dt_s, window_s / 5.0) if window_s < dt_s * 5.0 else dt_s
        win_sample = max(1, int(round(window_s / win_dt)))
        b_low = best_sustained_scale
        b_high = max_scale_cap
        best_b_scale = best_sustained_scale
        best_b_res: RCNetworkSimulationResult | None = None

        # First check if max_scale_cap itself is feasible for this short window.
        cap_res = simulate_rc_network_transient(
            accelerator=accelerator,
            network=network,
            stages=_scale_pipeline_fps(stage_list, max_scale_cap),
            dvfs_steps=opp_table,
            ambient_spikes=ambient_spikes,
            duration_s=window_s,
            dt_s=win_dt,
            sample_every=win_sample,
        )
        if cap_res.feasible:
            best_b_scale = max_scale_cap
            best_b_res = cap_res
        else:
            for _ in range(iterations):
                mid = (b_low + b_high) / 2.0
                if mid <= 1e-6:
                    break
                res = simulate_rc_network_transient(
                    accelerator=accelerator,
                    network=network,
                    stages=_scale_pipeline_fps(stage_list, mid),
                    dvfs_steps=opp_table,
                    ambient_spikes=ambient_spikes,
                    duration_s=window_s,
                    dt_s=win_dt,
                    sample_every=win_sample,
                )
                if res.feasible:
                    best_b_scale = mid
                    best_b_res = res
                    b_low = mid
                else:
                    b_high = mid

        if best_b_res is None and best_b_scale > 0.0:
            best_b_res = simulate_rc_network_transient(
                accelerator=accelerator,
                network=network,
                stages=_scale_pipeline_fps(stage_list, best_b_scale),
                dvfs_steps=opp_table,
                ambient_spikes=ambient_spikes,
                duration_s=window_s,
                dt_s=win_dt,
                sample_every=win_sample,
            )

        burst_fps = nominal_fps * best_b_scale
        headroom_ratio = (burst_fps / sustained_fps) if sustained_fps > 0.0 else 0.0
        burst_envelopes.append(
            BurstEnvelopeWindow(
                window_s=round(window_s, 3),
                max_burst_fps=round(burst_fps, 3),
                headroom_ratio=round(headroom_ratio, 3),
                burst_power_w=best_b_res.peak_power_w if best_b_res else accelerator.idle_power_w,
                peak_junction_c=best_b_res.peak_junction_c if best_b_res else network.base_ambient_c,
                peak_case_c=best_b_res.peak_case_c if best_b_res else network.base_ambient_c,
                min_clock_scale=best_b_res.min_clock_scale if best_b_res else top_opp.clock_scale,
            )
        )

    return FPSEnvelopeReport(
        accelerator=accelerator.name,
        nominal_pipeline_fps=round(nominal_fps, 3),
        peak_unthrottled_fps=round(peak_unthrottled_fps, 3),
        sustained_fps=round(sustained_fps, 3),
        sustained_power_w=round(sustained_power_w, 3),
        sustained_steady_junction_c=round(sustained_j_c, 3),
        sustained_steady_case_c=round(sustained_c_c, 3),
        burst_envelopes=burst_envelopes,
    )


def build_default_rc_scenario() -> tuple[
    AcceleratorSpec,
    RCThermalNetwork,
    list[WorkloadStage],
    list[DVFSStep],
    list[AmbientSpike],
]:
    """Return a realistic 2-node Cauer RC edge-robotics scenario with DVFS OPPs and spikes."""
    accelerator, _, stages = build_demo_scenario()
    network = RCThermalNetwork(
        r_jc_c_per_w=0.95,
        c_j_j_per_c=4.5,
        r_ca_c_per_w=2.85,
        c_c_j_per_c=52.0,
        base_ambient_c=35.0,
        junction_max_c=95.0,
        case_max_c=72.0,
    )
    dvfs_steps = [
        DVFSStep(name="P0_BOOST", clock_scale=1.0, trip_temp_c=76.0, hysteresis_c=3.0),
        DVFSStep(name="P1_NOMINAL", clock_scale=0.82, trip_temp_c=83.0, hysteresis_c=3.0),
        DVFSStep(name="P2_ECO", clock_scale=0.65, trip_temp_c=89.0, hysteresis_c=3.0),
        DVFSStep(name="P3_SAFE", clock_scale=0.45, trip_temp_c=95.0, hysteresis_c=4.0),
    ]
    spikes = [
        AmbientSpike(start_s=60.0, duration_s=45.0, delta_c=14.0, profile="trapezoid"),
        AmbientSpike(start_s=170.0, duration_s=30.0, delta_c=10.0, profile="half_sine"),
    ]
    return accelerator, network, stages, dvfs_steps, spikes


def run_benchmark(num_scenarios: int = 8, duration_s: float = 180.0, dt_s: float = 0.5) -> dict[str, Any]:
    """Run a fast deterministic RC-network + DVFS + FPS-envelope stress benchmark."""
    if num_scenarios < 1:
        raise ValueError("num_scenarios must be >= 1.")
    accelerator, base_network, stages, dvfs_steps, base_spikes = build_default_rc_scenario()

    t0 = time.perf_counter()
    total_rc_steps = 0
    total_dvfs_transitions = 0
    peak_junction_c = 0.0
    feasible_count = 0

    steps_per_run = max(1, int(round(duration_s / dt_s))) + 1
    for idx in range(num_scenarios):
        ambient_offset = idx * 2.5
        net = RCThermalNetwork(
            r_jc_c_per_w=base_network.r_jc_c_per_w,
            c_j_j_per_c=base_network.c_j_j_per_c,
            r_ca_c_per_w=base_network.r_ca_c_per_w,
            c_c_j_per_c=base_network.c_c_j_per_c,
            base_ambient_c=base_network.base_ambient_c + ambient_offset,
            junction_max_c=base_network.junction_max_c,
            case_max_c=base_network.case_max_c,
        )
        res = simulate_rc_network_transient(
            accelerator=accelerator,
            network=net,
            stages=stages,
            dvfs_steps=dvfs_steps,
            ambient_spikes=base_spikes,
            duration_s=duration_s,
            dt_s=dt_s,
            sample_every=steps_per_run,
        )
        total_rc_steps += steps_per_run
        total_dvfs_transitions += res.dvfs_transitions
        peak_junction_c = max(peak_junction_c, res.peak_junction_c)
        if res.feasible:
            feasible_count += 1

    envelope = compute_fps_envelope(
        accelerator=accelerator,
        network=base_network,
        stages=stages,
        dvfs_steps=dvfs_steps,
        burst_windows_s=(5.0, 15.0, 30.0, 60.0),
        sustained_horizon_s=240.0,
        dt_s=2.0,
        iterations=10,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    steps_per_second = (total_rc_steps / (elapsed_ms / 1000.0)) if elapsed_ms > 0.0 else 0.0

    return {
        "benchmark": "edge-thermal-budget-rc-network",
        "scenarios_evaluated": num_scenarios,
        "feasible_scenarios": feasible_count,
        "total_rc_steps": total_rc_steps,
        "total_dvfs_transitions": total_dvfs_transitions,
        "peak_junction_c": round(peak_junction_c, 3),
        "elapsed_ms": round(elapsed_ms, 3),
        "steps_per_second": round(steps_per_second, 1),
        "fps_envelope": envelope.to_dict(),
    }
