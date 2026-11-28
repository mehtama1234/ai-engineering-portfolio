"""Core domain models and comparison algorithms for sim-to-real operating envelopes."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Sequence


AXES: tuple[str, str, str] = ("friction", "mass", "latency_ms")


@dataclass(frozen=True)
class NominalParameters:
    """Reference operating parameters used to normalize physical shifts."""

    friction: float = 0.8
    mass: float = 2.0
    latency_ms: float = 10.0

    def __post_init__(self) -> None:
        if self.friction <= 0.0:
            raise ValueError("Nominal friction must be positive.")
        if self.mass <= 0.0:
            raise ValueError("Nominal mass must be positive.")
        if self.latency_ms < 0.0:
            raise ValueError("Nominal latency_ms must be non-negative.")

    def scale_for(self, axis: str) -> float:
        """Return a positive normalization scale for the requested axis."""
        if axis == "friction":
            return self.friction
        if axis == "mass":
            return self.mass
        if axis == "latency_ms":
            return self.latency_ms if self.latency_ms > 0.0 else 10.0
        raise ValueError(f"Unknown axis: {axis}")


@dataclass(frozen=True)
class EnvelopeThresholds:
    """Performance and transfer-gate criteria for operating-envelope evaluation."""

    min_success_rate: float = 0.85
    max_tracking_error: float = 0.15
    max_control_effort: float = 1.0
    min_safe_transfer_rate: float = 0.80
    max_allowed_success_gap: float = 0.15
    max_allowed_shrinkage: float = 0.25

    def __post_init__(self) -> None:
        if not 0.0 <= self.min_success_rate <= 1.0:
            raise ValueError("min_success_rate must be between 0.0 and 1.0.")
        if self.max_tracking_error < 0.0:
            raise ValueError("max_tracking_error must be non-negative.")
        if self.max_control_effort < 0.0:
            raise ValueError("max_control_effort must be non-negative.")
        if not 0.0 <= self.min_safe_transfer_rate <= 1.0:
            raise ValueError("min_safe_transfer_rate must be between 0.0 and 1.0.")
        if not 0.0 <= self.max_allowed_success_gap <= 1.0:
            raise ValueError("max_allowed_success_gap must be between 0.0 and 1.0.")
        if not 0.0 <= self.max_allowed_shrinkage <= 1.0:
            raise ValueError("max_allowed_shrinkage must be between 0.0 and 1.0.")


@dataclass(frozen=True)
class OperatingPoint:
    """Measured or simulated policy performance at a specific physical operating point."""

    point_id: str
    friction: float
    mass: float
    latency_ms: float
    success_rate: float
    tracking_error: float
    control_effort: float

    def __post_init__(self) -> None:
        if not self.point_id or not self.point_id.strip():
            raise ValueError("point_id must be a non-empty string.")
        if self.friction <= 0.0:
            raise ValueError(f"Point {self.point_id}: friction must be positive.")
        if self.mass <= 0.0:
            raise ValueError(f"Point {self.point_id}: mass must be positive.")
        if self.latency_ms < 0.0:
            raise ValueError(f"Point {self.point_id}: latency_ms must be non-negative.")
        if not 0.0 <= self.success_rate <= 1.0:
            raise ValueError(
                f"Point {self.point_id}: success_rate must be in [0.0, 1.0]."
            )
        if self.tracking_error < 0.0:
            raise ValueError(
                f"Point {self.point_id}: tracking_error must be non-negative."
            )
        if self.control_effort < 0.0:
            raise ValueError(
                f"Point {self.point_id}: control_effort must be non-negative."
            )

    def passes(self, thresholds: EnvelopeThresholds) -> bool:
        """Return True if this point satisfies all performance thresholds."""
        return (
            self.success_rate >= thresholds.min_success_rate
            and self.tracking_error <= thresholds.max_tracking_error
            and self.control_effort <= thresholds.max_control_effort
        )

    def axis_value(self, axis: str) -> float:
        """Return the physical value along the requested axis."""
        if axis == "friction":
            return self.friction
        if axis == "mass":
            return self.mass
        if axis == "latency_ms":
            return self.latency_ms
        raise ValueError(f"Unknown axis: {axis}")


@dataclass(frozen=True)
class PointGap:
    """Transfer gap between a real operating point and its nearest sim reference."""

    real_point_id: str
    matched_sim_point_id: str
    friction_shift: float
    mass_shift: float
    latency_shift_ms: float
    normalized_param_distance: float
    success_gap: float
    tracking_error_gap: float
    control_effort_gap: float
    composite_gap: float
    sim_pass: bool
    real_pass: bool
    transfer_preserved: bool


@dataclass(frozen=True)
class AxisSensitivity:
    """Sensitivity of sim-to-real transfer degradation along a physical axis."""

    axis: str
    sample_count: int
    mean_abs_normalized_shift: float
    max_abs_normalized_shift: float
    ols_slope: float
    pearson_r: float
    max_success_gap: float
    risk_score: float


@dataclass(frozen=True)
class EnvelopeComparisonReport:
    """Structured sim-to-real operating-envelope comparison report."""

    sim_point_count: int
    real_point_count: int
    sim_coverage: float
    real_coverage: float
    safe_transfer_rate: float
    coverage_shrinkage: float
    volume_retention_ratio: float
    mean_success_gap: float
    max_success_gap: float
    mean_tracking_error_gap: float
    mean_control_effort_gap: float
    dominant_shift_axis: str
    verdict: str
    axis_sensitivities: tuple[AxisSensitivity, ...]
    worst_case_point: PointGap
    point_gaps: tuple[PointGap, ...]

    def to_dict(self) -> dict[str, Any]:
        """Convert report into a deterministic JSON-serializable dictionary."""
        return asdict(self)


def _normalized_coords(
    point: OperatingPoint, nominal: NominalParameters
) -> tuple[float, float, float]:
    return (
        (point.friction - nominal.friction) / nominal.scale_for("friction"),
        (point.mass - nominal.mass) / nominal.scale_for("mass"),
        (point.latency_ms - nominal.latency_ms) / nominal.scale_for("latency_ms"),
    )


def _euclidean_distance(
    a: tuple[float, float, float], b: tuple[float, float, float]
) -> float:
    return math.sqrt(
        (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2
    )


def _active_span_volume(
    points: Sequence[OperatingPoint],
    nominal: NominalParameters,
    active_axes: Sequence[str],
) -> float:
    """Compute normalized hyper-rectangle volume across axes with non-zero variance."""
    if not points or not active_axes:
        return 0.0
    volume = 1.0
    for axis in active_axes:
        scale = nominal.scale_for(axis)
        vals = [p.axis_value(axis) / scale for p in points]
        span = max(vals) - min(vals)
        volume *= span
    return volume


def _compute_ols_and_pearson(
    xs: Sequence[float], ys: Sequence[float]
) -> tuple[float, float]:
    """Compute ordinary least-squares slope and Pearson correlation safely."""
    n = len(xs)
    if n < 2:
        return 0.0, 0.0
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    sxx = sum((x - mean_x) ** 2 for x in xs)
    syy = sum((y - mean_y) ** 2 for y in ys)
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    if sxx <= 1e-12:
        return 0.0, 0.0
    slope = sxy / sxx
    if syy <= 1e-12:
        return slope, 0.0
    corr = sxy / math.sqrt(sxx * syy)
    corr = max(-1.0, min(1.0, corr))
    return slope, corr


def compare_envelopes(
    sim_points: Sequence[OperatingPoint],
    real_points: Sequence[OperatingPoint],
    *,
    nominal: NominalParameters | None = None,
    thresholds: EnvelopeThresholds | None = None,
) -> EnvelopeComparisonReport:
    """Compare simulated and real operating envelopes across friction, mass, and latency.

    Each real operating point is matched to its nearest simulated operating point in
    normalized ``(friction, mass, latency_ms)`` space. Transfer gaps, coverage shrinkage,
    normalized passing-envelope volume retention, and per-axis sensitivities are then
    computed deterministically.
    """
    if not sim_points:
        raise ValueError("sim_points must contain at least one OperatingPoint.")
    if not real_points:
        raise ValueError("real_points must contain at least one OperatingPoint.")

    nom = nominal or NominalParameters()
    thresh = thresholds or EnvelopeThresholds()

    sim_coords = [_normalized_coords(p, nom) for p in sim_points]

    point_gaps: list[PointGap] = []
    for real_pt in real_points:
        real_coord = _normalized_coords(real_pt, nom)
        best_idx = 0
        best_dist = float("inf")
        for idx, sim_coord in enumerate(sim_coords):
            dist = _euclidean_distance(real_coord, sim_coord)
            if dist < best_dist:
                best_dist = dist
                best_idx = idx

        sim_pt = sim_points[best_idx]
        success_gap = sim_pt.success_rate - real_pt.success_rate
        tracking_error_gap = real_pt.tracking_error - sim_pt.tracking_error
        control_effort_gap = real_pt.control_effort - sim_pt.control_effort

        # Composite gap penalizes success drops and tracking/effort regressions normalized by thresholds.
        err_denom = thresh.max_tracking_error if thresh.max_tracking_error > 0.0 else 1.0
        eff_denom = thresh.max_control_effort if thresh.max_control_effort > 0.0 else 1.0
        composite_gap = (
            max(0.0, success_gap)
            + 0.5 * max(0.0, tracking_error_gap) / err_denom
            + 0.25 * max(0.0, control_effort_gap) / eff_denom
        )

        sim_pass = sim_pt.passes(thresh)
        real_pass = real_pt.passes(thresh)
        transfer_preserved = (not sim_pass) or real_pass

        point_gaps.append(
            PointGap(
                real_point_id=real_pt.point_id,
                matched_sim_point_id=sim_pt.point_id,
                friction_shift=round(real_pt.friction - sim_pt.friction, 6),
                mass_shift=round(real_pt.mass - sim_pt.mass, 6),
                latency_shift_ms=round(real_pt.latency_ms - sim_pt.latency_ms, 6),
                normalized_param_distance=round(best_dist, 6),
                success_gap=round(success_gap, 6),
                tracking_error_gap=round(tracking_error_gap, 6),
                control_effort_gap=round(control_effort_gap, 6),
                composite_gap=round(composite_gap, 6),
                sim_pass=sim_pass,
                real_pass=real_pass,
                transfer_preserved=transfer_preserved,
            )
        )

    sim_passing = [p for p in sim_points if p.passes(thresh)]
    real_passing = [p for p in real_points if p.passes(thresh)]

    sim_coverage = len(sim_passing) / len(sim_points)
    real_coverage = len(real_passing) / len(real_points)

    sim_pass_gaps = [g for g in point_gaps if g.sim_pass]
    if sim_pass_gaps:
        safe_transfer_rate = sum(1 for g in sim_pass_gaps if g.real_pass) / len(
            sim_pass_gaps
        )
    else:
        safe_transfer_rate = 0.0

    if sim_coverage > 0.0:
        coverage_shrinkage = max(0.0, (sim_coverage - real_coverage) / sim_coverage)
    else:
        coverage_shrinkage = 0.0

    # Active axes are those that actually vary across the passing sim envelope.
    active_axes: list[str] = []
    if len(sim_passing) >= 2:
        for axis in AXES:
            vals = [p.axis_value(axis) for p in sim_passing]
            if max(vals) - min(vals) > 1e-12:
                active_axes.append(axis)

    sim_vol = _active_span_volume(sim_passing, nom, active_axes)
    real_vol = _active_span_volume(real_passing, nom, active_axes)
    if sim_vol > 1e-12:
        volume_retention_ratio = min(1.0, real_vol / sim_vol)
    else:
        volume_retention_ratio = 1.0 if (sim_passing and real_passing) else 0.0

    mean_success_gap = sum(g.success_gap for g in point_gaps) / len(point_gaps)
    max_success_gap = max(g.success_gap for g in point_gaps)
    mean_tracking_error_gap = sum(g.tracking_error_gap for g in point_gaps) / len(
        point_gaps
    )
    mean_control_effort_gap = sum(g.control_effort_gap for g in point_gaps) / len(
        point_gaps
    )

    # Per-axis sensitivity analysis against absolute normalized deviation from nominal.
    sensitivities: list[AxisSensitivity] = []
    composite_gaps = [g.composite_gap for g in point_gaps]
    for axis in AXES:
        scale = nom.scale_for(axis)
        nom_val = getattr(nom, axis)
        abs_norm_shifts = [abs(p.axis_value(axis) - nom_val) / scale for p in real_points]
        slope, corr = _compute_ols_and_pearson(abs_norm_shifts, composite_gaps)
        shifted_gaps = [
            g.success_gap
            for shift, g in zip(abs_norm_shifts, point_gaps)
            if shift > 1e-9
        ]
        axis_max_success_gap = max(shifted_gaps) if shifted_gaps else max_success_gap
        mean_shift = sum(abs_norm_shifts) / len(abs_norm_shifts)
        max_shift = max(abs_norm_shifts)
        # Risk score emphasizes positive correlation and positive degradation slope under shift.
        risk_score = max(0.0, slope) * max(0.0, corr) * (1.0 + max(0.0, axis_max_success_gap))
        sensitivities.append(
            AxisSensitivity(
                axis=axis,
                sample_count=len(abs_norm_shifts),
                mean_abs_normalized_shift=round(mean_shift, 6),
                max_abs_normalized_shift=round(max_shift, 6),
                ols_slope=round(slope, 6),
                pearson_r=round(corr, 6),
                max_success_gap=round(axis_max_success_gap, 6),
                risk_score=round(risk_score, 6),
            )
        )

    dominant_axis = max(
        sensitivities,
        key=lambda s: (s.risk_score, s.ols_slope, s.max_success_gap),
    ).axis

    worst_case = max(
        point_gaps,
        key=lambda g: (g.composite_gap, g.success_gap, g.tracking_error_gap),
    )

    # Determine transfer gate verdict.
    passes_transfer = safe_transfer_rate >= thresh.min_safe_transfer_rate
    passes_gap = max_success_gap <= thresh.max_allowed_success_gap
    passes_shrinkage = coverage_shrinkage <= thresh.max_allowed_shrinkage

    if passes_transfer and passes_gap and passes_shrinkage:
        verdict = "PASS"
    elif safe_transfer_rate >= 0.5 * thresh.min_safe_transfer_rate and max_success_gap <= 2.0 * thresh.max_allowed_success_gap:
        verdict = "DEGRADED"
    else:
        verdict = "FAIL"

    return EnvelopeComparisonReport(
        sim_point_count=len(sim_points),
        real_point_count=len(real_points),
        sim_coverage=round(sim_coverage, 6),
        real_coverage=round(real_coverage, 6),
        safe_transfer_rate=round(safe_transfer_rate, 6),
        coverage_shrinkage=round(coverage_shrinkage, 6),
        volume_retention_ratio=round(volume_retention_ratio, 6),
        mean_success_gap=round(mean_success_gap, 6),
        max_success_gap=round(max_success_gap, 6),
        mean_tracking_error_gap=round(mean_tracking_error_gap, 6),
        mean_control_effort_gap=round(mean_control_effort_gap, 6),
        dominant_shift_axis=dominant_axis,
        verdict=verdict,
        axis_sensitivities=tuple(sensitivities),
        worst_case_point=worst_case,
        point_gaps=tuple(point_gaps),
    )


def load_envelope_from_dict(
    payload: dict[str, Any],
) -> tuple[
    list[OperatingPoint],
    list[OperatingPoint],
    NominalParameters,
    EnvelopeThresholds,
]:
    """Parse a JSON-compatible dictionary into typed envelope inputs."""
    if not isinstance(payload, dict):
        raise ValueError("Input payload must be a JSON object.")
    raw_sim = payload.get("sim_points")
    raw_real = payload.get("real_points")
    if not isinstance(raw_sim, list) or not isinstance(raw_real, list):
        raise ValueError("Payload must include 'sim_points' and 'real_points' lists.")

    def _parse_points(raw_list: list[Any], prefix: str) -> list[OperatingPoint]:
        parsed: list[OperatingPoint] = []
        for idx, item in enumerate(raw_list):
            if not isinstance(item, dict):
                raise ValueError(f"{prefix}[{idx}] must be an object.")
            parsed.append(
                OperatingPoint(
                    point_id=str(item["point_id"]),
                    friction=float(item["friction"]),
                    mass=float(item["mass"]),
                    latency_ms=float(item["latency_ms"]),
                    success_rate=float(item["success_rate"]),
                    tracking_error=float(item["tracking_error"]),
                    control_effort=float(item["control_effort"]),
                )
            )
        return parsed

    sim_points = _parse_points(raw_sim, "sim_points")
    real_points = _parse_points(raw_real, "real_points")

    raw_nominal = payload.get("nominal") or {}
    nominal = NominalParameters(
        friction=float(raw_nominal.get("friction", 0.8)),
        mass=float(raw_nominal.get("mass", 2.0)),
        latency_ms=float(raw_nominal.get("latency_ms", 10.0)),
    )

    raw_thresh = payload.get("thresholds") or {}
    thresholds = EnvelopeThresholds(
        min_success_rate=float(raw_thresh.get("min_success_rate", 0.85)),
        max_tracking_error=float(raw_thresh.get("max_tracking_error", 0.15)),
        max_control_effort=float(raw_thresh.get("max_control_effort", 1.0)),
        min_safe_transfer_rate=float(raw_thresh.get("min_safe_transfer_rate", 0.80)),
        max_allowed_success_gap=float(raw_thresh.get("max_allowed_success_gap", 0.15)),
        max_allowed_shrinkage=float(raw_thresh.get("max_allowed_shrinkage", 0.25)),
    )

    return sim_points, real_points, nominal, thresholds


def build_demo_envelope() -> tuple[
    list[OperatingPoint],
    list[OperatingPoint],
    NominalParameters,
    EnvelopeThresholds,
]:
    """Return a deterministic demonstration dataset across friction, mass, and latency."""
    nominal = NominalParameters(friction=0.8, mass=2.0, latency_ms=10.0)
    thresholds = EnvelopeThresholds(
        min_success_rate=0.85,
        max_tracking_error=0.15,
        max_control_effort=1.0,
        min_safe_transfer_rate=0.80,
        max_allowed_success_gap=0.15,
        max_allowed_shrinkage=0.25,
    )

    sim_points = [
        OperatingPoint("sim-nom", 0.80, 2.0, 10.0, 0.98, 0.04, 0.55),
        OperatingPoint("sim-low-fric", 0.45, 2.0, 10.0, 0.93, 0.08, 0.62),
        OperatingPoint("sim-high-fric", 1.15, 2.0, 10.0, 0.96, 0.05, 0.68),
        OperatingPoint("sim-light", 0.80, 1.3, 10.0, 0.97, 0.05, 0.48),
        OperatingPoint("sim-heavy", 0.80, 2.8, 10.0, 0.92, 0.09, 0.78),
        OperatingPoint("sim-lat-20", 0.80, 2.0, 20.0, 0.94, 0.07, 0.60),
        OperatingPoint("sim-lat-35", 0.80, 2.0, 35.0, 0.88, 0.12, 0.72),
        OperatingPoint("sim-combo-1", 0.50, 2.6, 25.0, 0.87, 0.13, 0.80),
    ]

    real_points = [
        OperatingPoint("real-nom", 0.80, 2.0, 10.0, 0.96, 0.05, 0.58),
        OperatingPoint("real-low-fric", 0.42, 2.0, 12.0, 0.86, 0.12, 0.66),
        OperatingPoint("real-high-fric", 1.12, 2.0, 11.0, 0.94, 0.06, 0.71),
        OperatingPoint("real-light", 0.80, 1.35, 10.0, 0.95, 0.06, 0.50),
        OperatingPoint("real-heavy", 0.80, 2.85, 12.0, 0.87, 0.13, 0.84),
        OperatingPoint("real-lat-22", 0.80, 2.0, 22.0, 0.84, 0.15, 0.70),
        OperatingPoint("real-lat-38", 0.80, 2.0, 38.0, 0.66, 0.24, 0.88),
        OperatingPoint("real-combo-1", 0.48, 2.65, 28.0, 0.62, 0.26, 0.95),
    ]

    return sim_points, real_points, nominal, thresholds
