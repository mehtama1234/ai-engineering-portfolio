"""Core thermal, power, DVFS throttling, and roofline latency models."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from typing import Any


@dataclass(frozen=True)
class ThermalProfile:
    """First-order lumped RC thermal model and DVFS throttling thresholds."""

    ambient_c: float
    throttle_start_c: float
    junction_max_c: float
    thermal_resistance_c_per_w: float
    thermal_capacitance_j_per_c: float
    min_throttle_scale: float = 0.35

    def validate(self) -> None:
        if not (self.ambient_c < self.throttle_start_c < self.junction_max_c):
            raise ValueError(
                "Thermal thresholds must satisfy ambient_c < throttle_start_c < junction_max_c."
            )
        if self.thermal_resistance_c_per_w <= 0.0:
            raise ValueError("thermal_resistance_c_per_w must be positive.")
        if self.thermal_capacitance_j_per_c <= 0.0:
            raise ValueError("thermal_capacitance_j_per_c must be positive.")
        if not (0.0 < self.min_throttle_scale <= 1.0):
            raise ValueError("min_throttle_scale must be in (0, 1].")

    @property
    def time_constant_s(self) -> float:
        return self.thermal_resistance_c_per_w * self.thermal_capacitance_j_per_c

    @property
    def sustained_power_ceiling_w(self) -> float:
        return (self.throttle_start_c - self.ambient_c) / self.thermal_resistance_c_per_w


@dataclass(frozen=True)
class AcceleratorSpec:
    """On-device AI accelerator compute, memory, and DVFS power envelope."""

    name: str
    peak_tops: float
    idle_power_w: float
    peak_compute_power_w: float
    memory_bandwidth_gbps: float
    tdp_w: float
    voltage_freq_exponent: float = 1.6

    def validate(self) -> None:
        if not self.name.strip():
            raise ValueError("Accelerator name must be non-empty.")
        if self.peak_tops <= 0.0:
            raise ValueError("peak_tops must be positive.")
        if self.idle_power_w < 0.0:
            raise ValueError("idle_power_w must be non-negative.")
        if self.peak_compute_power_w <= 0.0:
            raise ValueError("peak_compute_power_w must be positive.")
        if self.memory_bandwidth_gbps <= 0.0:
            raise ValueError("memory_bandwidth_gbps must be positive.")
        if self.tdp_w <= 0.0:
            raise ValueError("tdp_w must be positive.")
        if self.voltage_freq_exponent < 1.0:
            raise ValueError("voltage_freq_exponent must be >= 1.0.")


@dataclass(frozen=True)
class WorkloadStage:
    """Single inference or robotics control stage executed periodically."""

    name: str
    ops_gops: float
    memory_mb: float
    target_hz: float
    latency_budget_ms: float
    efficiency: float = 0.72

    def validate(self) -> None:
        if not self.name.strip():
            raise ValueError("WorkloadStage name must be non-empty.")
        if self.ops_gops <= 0.0:
            raise ValueError("ops_gops must be positive.")
        if self.memory_mb <= 0.0:
            raise ValueError("memory_mb must be positive.")
        if self.target_hz <= 0.0:
            raise ValueError("target_hz must be positive.")
        if self.latency_budget_ms <= 0.0:
            raise ValueError("latency_budget_ms must be positive.")
        if not (0.0 < self.efficiency <= 1.0):
            raise ValueError("efficiency must be in (0, 1].")


@dataclass(frozen=True)
class StageMetrics:
    """Evaluated roofline latency, duty cycle, and dynamic power for one stage."""

    name: str
    compute_ms: float
    memory_ms: float
    latency_ms: float
    bottleneck: str
    latency_budget_ms: float
    meets_budget: bool
    duty_cycle: float
    average_power_w: float


@dataclass(frozen=True)
class ThermalStep:
    """Single timestamped state in the RC thermal simulation."""

    time_s: float
    junction_temp_c: float
    clock_scale: float
    power_w: float
    total_latency_ms: float
    total_duty_cycle: float
    throttled: bool
    deadline_missed: bool


@dataclass(frozen=True)
class BudgetPlanResult:
    """Complete deterministic thermal, power, and latency budget report."""

    accelerator: str
    duration_s: float
    dt_s: float
    steady_state_temp_c: float
    peak_temp_c: float
    time_to_throttle_s: float | None
    throttled_fraction: float
    deadline_miss_fraction: float
    min_clock_scale: float
    average_power_w: float
    peak_power_w: float
    sustained_power_ceiling_w: float
    feasible: bool
    warnings: list[str]
    nominal_stages: list[StageMetrics]
    worst_case_stages: list[StageMetrics]
    trace: list[ThermalStep]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_clock_scale(junction_temp_c: float, thermal: ThermalProfile) -> float:
    """Compute DVFS frequency scale in [min_throttle_scale, 1.0] from junction temp."""
    thermal.validate()
    if junction_temp_c <= thermal.throttle_start_c:
        return 1.0
    if junction_temp_c >= thermal.junction_max_c:
        return thermal.min_throttle_scale
    span = thermal.junction_max_c - thermal.throttle_start_c
    ratio = (junction_temp_c - thermal.throttle_start_c) / span
    return round(1.0 - ratio * (1.0 - thermal.min_throttle_scale), 6)


def evaluate_stage(
    stage: WorkloadStage,
    accelerator: AcceleratorSpec,
    clock_scale: float = 1.0,
) -> StageMetrics:
    """Evaluate a workload stage using a compute/memory roofline model at clock_scale."""
    stage.validate()
    accelerator.validate()
    if not (0.0 < clock_scale <= 1.0):
        raise ValueError("clock_scale must be in (0, 1].")

    effective_gops_per_s = accelerator.peak_tops * 1000.0 * clock_scale * stage.efficiency
    compute_ms = (stage.ops_gops / effective_gops_per_s) * 1000.0

    # Memory subsystem scales partially with SoC clock frequency.
    mem_scale = 0.6 + 0.4 * clock_scale
    effective_gbps = accelerator.memory_bandwidth_gbps * mem_scale * stage.efficiency
    memory_gb = stage.memory_mb / 1024.0
    memory_ms = (memory_gb / effective_gbps) * 1000.0

    latency_ms = max(compute_ms, memory_ms)
    bottleneck = "compute" if compute_ms >= memory_ms else "memory"
    duty_cycle = (latency_ms / 1000.0) * stage.target_hz

    active_dynamic_w = accelerator.peak_compute_power_w * (
        clock_scale ** accelerator.voltage_freq_exponent
    )
    average_power_w = active_dynamic_w * min(duty_cycle, 1.0)

    return StageMetrics(
        name=stage.name,
        compute_ms=round(compute_ms, 4),
        memory_ms=round(memory_ms, 4),
        latency_ms=round(latency_ms, 4),
        bottleneck=bottleneck,
        latency_budget_ms=round(stage.latency_budget_ms, 4),
        meets_budget=latency_ms <= stage.latency_budget_ms,
        duty_cycle=round(duty_cycle, 6),
        average_power_w=round(average_power_w, 4),
    )


def _evaluate_pipeline(
    stages: list[WorkloadStage],
    accelerator: AcceleratorSpec,
    clock_scale: float,
) -> tuple[list[StageMetrics], float, float, float, bool]:
    metrics = [evaluate_stage(stage, accelerator, clock_scale) for stage in stages]
    total_latency_ms = sum(m.latency_ms for m in metrics)
    total_duty_cycle = sum(m.duty_cycle for m in metrics)
    active_dynamic_w = accelerator.peak_compute_power_w * (
        clock_scale ** accelerator.voltage_freq_exponent
    )
    power_w = accelerator.idle_power_w + active_dynamic_w * min(total_duty_cycle, 1.0)
    deadline_missed = any(not m.meets_budget for m in metrics) or total_duty_cycle > 1.0
    return metrics, total_latency_ms, total_duty_cycle, power_w, deadline_missed


def simulate_thermal_budget(
    accelerator: AcceleratorSpec,
    thermal: ThermalProfile,
    stages: list[WorkloadStage],
    duration_s: float = 300.0,
    dt_s: float = 1.0,
    initial_temp_c: float | None = None,
    sample_every: int = 1,
) -> BudgetPlanResult:
    """Simulate transient junction temperature, DVFS throttling, and latency budgets."""
    accelerator.validate()
    thermal.validate()
    if not stages:
        raise ValueError("At least one WorkloadStage is required.")
    for stage in stages:
        stage.validate()
    if duration_s <= 0.0:
        raise ValueError("duration_s must be positive.")
    if dt_s <= 0.0 or dt_s > duration_s:
        raise ValueError("dt_s must be positive and <= duration_s.")
    if sample_every < 1:
        raise ValueError("sample_every must be >= 1.")

    temp_c = thermal.ambient_c if initial_temp_c is None else initial_temp_c
    if temp_c < -55.0 or temp_c > thermal.junction_max_c + 20.0:
        raise ValueError("initial_temp_c is outside physical operating bounds.")

    nominal_stages, _, nominal_duty, nominal_power, _ = _evaluate_pipeline(
        stages, accelerator, clock_scale=1.0
    )

    steps = max(1, int(round(duration_s / dt_s)))
    tau_s = thermal.time_constant_s
    decay = math.exp(-dt_s / tau_s)

    trace: list[ThermalStep] = []
    peak_temp_c = temp_c
    min_clock_scale = 1.0
    peak_power_w = 0.0
    power_sum = 0.0
    throttled_steps = 0
    deadline_miss_steps = 0
    time_to_throttle_s: float | None = None
    hit_junction_max = False

    for step_idx in range(steps + 1):
        current_time_s = round(step_idx * dt_s, 4)
        clock_scale = compute_clock_scale(temp_c, thermal)
        _, total_latency_ms, total_duty_cycle, power_w, deadline_missed = _evaluate_pipeline(
            stages, accelerator, clock_scale
        )
        throttled = clock_scale < 1.0
        if throttled:
            throttled_steps += 1
            if time_to_throttle_s is None:
                time_to_throttle_s = current_time_s
        if deadline_missed:
            deadline_miss_steps += 1
        if temp_c >= thermal.junction_max_c:
            hit_junction_max = True

        peak_temp_c = max(peak_temp_c, temp_c)
        min_clock_scale = min(min_clock_scale, clock_scale)
        peak_power_w = max(peak_power_w, power_w)
        power_sum += power_w

        if step_idx % sample_every == 0 or step_idx == steps:
            trace.append(
                ThermalStep(
                    time_s=current_time_s,
                    junction_temp_c=round(temp_c, 3),
                    clock_scale=round(clock_scale, 4),
                    power_w=round(power_w, 3),
                    total_latency_ms=round(total_latency_ms, 3),
                    total_duty_cycle=round(total_duty_cycle, 4),
                    throttled=throttled,
                    deadline_missed=deadline_missed,
                )
            )

        if step_idx < steps:
            # Exact first-order RC step under piecewise-constant power_w.
            equilibrium_c = thermal.ambient_c + power_w * thermal.thermal_resistance_c_per_w
            temp_c = equilibrium_c + (temp_c - equilibrium_c) * decay

    worst_case_stages, _, _, _, _ = _evaluate_pipeline(
        stages, accelerator, clock_scale=min_clock_scale
    )

    total_points = steps + 1
    average_power_w = power_sum / total_points
    throttled_fraction = throttled_steps / total_points
    deadline_miss_fraction = deadline_miss_steps / total_points
    sustained_ceiling = thermal.sustained_power_ceiling_w

    warnings: list[str] = []
    if nominal_duty > 1.0:
        warnings.append(
            f"Nominal pipeline duty cycle ({nominal_duty:.2f}) exceeds 100% accelerator capacity."
        )
    if nominal_power > accelerator.tdp_w:
        warnings.append(
            f"Nominal power ({nominal_power:.2f} W) exceeds accelerator TDP ({accelerator.tdp_w:.2f} W)."
        )
    if nominal_power > sustained_ceiling:
        warnings.append(
            f"Nominal power ({nominal_power:.2f} W) exceeds passive/active cooling ceiling ({sustained_ceiling:.2f} W)."
        )
    if hit_junction_max:
        warnings.append(
            f"Junction temperature reached shutdown limit ({thermal.junction_max_c:.1f} C)."
        )
    if deadline_miss_steps > 0:
        warnings.append(
            f"Latency or duty-cycle deadlines missed in {deadline_miss_fraction * 100.0:.1f}% of steps."
        )

    feasible = (not hit_junction_max) and (deadline_miss_steps == 0)

    return BudgetPlanResult(
        accelerator=accelerator.name,
        duration_s=round(duration_s, 3),
        dt_s=round(dt_s, 3),
        steady_state_temp_c=round(temp_c, 3),
        peak_temp_c=round(peak_temp_c, 3),
        time_to_throttle_s=time_to_throttle_s,
        throttled_fraction=round(throttled_fraction, 4),
        deadline_miss_fraction=round(deadline_miss_fraction, 4),
        min_clock_scale=round(min_clock_scale, 4),
        average_power_w=round(average_power_w, 3),
        peak_power_w=round(peak_power_w, 3),
        sustained_power_ceiling_w=round(sustained_ceiling, 3),
        feasible=feasible,
        warnings=warnings,
        nominal_stages=nominal_stages,
        worst_case_stages=worst_case_stages,
        trace=trace,
    )


def recommend_max_hz_scale(
    accelerator: AcceleratorSpec,
    thermal: ThermalProfile,
    stages: list[WorkloadStage],
    duration_s: float = 300.0,
    dt_s: float = 1.0,
    iterations: int = 16,
) -> dict[str, Any]:
    """Find the highest uniform workload frequency scale in [0.05, 1.0] that stays feasible."""
    nominal = simulate_thermal_budget(
        accelerator, thermal, stages, duration_s=duration_s, dt_s=dt_s, sample_every=max(1, int(duration_s / dt_s))
    )
    if nominal.feasible:
        return {
            "feasible_at_nominal": True,
            "recommended_hz_scale": 1.0,
            "resulting_peak_temp_c": nominal.peak_temp_c,
            "resulting_average_power_w": nominal.average_power_w,
        }

    low = 0.05
    high = 1.0
    best_scale = 0.0
    best_result: BudgetPlanResult | None = None

    for _ in range(iterations):
        mid = (low + high) / 2.0
        scaled_stages = [
            WorkloadStage(
                name=s.name,
                ops_gops=s.ops_gops,
                memory_mb=s.memory_mb,
                target_hz=s.target_hz * mid,
                latency_budget_ms=s.latency_budget_ms,
                efficiency=s.efficiency,
            )
            for s in stages
        ]
        res = simulate_thermal_budget(
            accelerator,
            thermal,
            scaled_stages,
            duration_s=duration_s,
            dt_s=dt_s,
            sample_every=max(1, int(duration_s / dt_s)),
        )
        if res.feasible:
            best_scale = mid
            best_result = res
            low = mid
        else:
            high = mid

    return {
        "feasible_at_nominal": False,
        "recommended_hz_scale": round(best_scale, 4),
        "resulting_peak_temp_c": best_result.peak_temp_c if best_result else None,
        "resulting_average_power_w": best_result.average_power_w if best_result else None,
    }


def build_demo_scenario() -> tuple[AcceleratorSpec, ThermalProfile, list[WorkloadStage]]:
    """Return a realistic autonomous mobile robot (AMR) edge-AI planning scenario."""
    accelerator = AcceleratorSpec(
        name="Orin-Class-15W-Edge",
        peak_tops=40.0,
        idle_power_w=3.2,
        peak_compute_power_w=16.5,
        memory_bandwidth_gbps=68.0,
        tdp_w=15.0,
        voltage_freq_exponent=1.7,
    )
    thermal = ThermalProfile(
        ambient_c=32.0,
        throttle_start_c=78.0,
        junction_max_c=95.0,
        thermal_resistance_c_per_w=3.4,
        thermal_capacitance_j_per_c=38.0,
        min_throttle_scale=0.4,
    )
    stages = [
        WorkloadStage(
            name="vision_detector",
            ops_gops=220.0,
            memory_mb=180.0,
            target_hz=30.0,
            latency_budget_ms=18.0,
            efficiency=0.70,
        ),
        WorkloadStage(
            name="depth_fusion",
            ops_gops=95.0,
            memory_mb=140.0,
            target_hz=20.0,
            latency_budget_ms=14.0,
            efficiency=0.68,
        ),
        WorkloadStage(
            name="local_planner",
            ops_gops=45.0,
            memory_mb=60.0,
            target_hz=50.0,
            latency_budget_ms=8.0,
            efficiency=0.75,
        ),
    ]
    return accelerator, thermal, stages
