"""Production extensions for sim2real-envelope.

Provides:
- Grid and quasi-random (Halton) domain-randomization coverage analysis.
- Out-of-envelope Mahalanobis distance detector with closed-form chi-square p-values.
- Failure-boundary 3D grid report with pass/fail/boundary/unexplored classification.
- Fast deterministic scale/stress benchmark runner for CLI `--bench`.
"""

from __future__ import annotations

import math
import time
from dataclasses import asdict, dataclass
from typing import Any, Sequence

from .core import (
    AXES,
    EnvelopeThresholds,
    NominalParameters,
    OperatingPoint,
    compare_envelopes,
)

_HALTON_BASES: tuple[int, int, int] = (2, 3, 5)
# sqrt(chi2.ppf(0.95, df=3)) = sqrt(7.814727903251179)
DEFAULT_MAHALANOBIS_THRESHOLD: float = 2.7954834829151074


@dataclass(frozen=True)
class DomainBounds:
    """Physical axis bounds defining a domain-randomization operating box."""

    friction_range: tuple[float, float] = (0.4, 1.2)
    mass_range: tuple[float, float] = (1.2, 3.0)
    latency_ms_range: tuple[float, float] = (5.0, 40.0)

    def __post_init__(self) -> None:
        if self.friction_range[0] <= 0.0 or self.friction_range[0] >= self.friction_range[1]:
            raise ValueError("friction_range must satisfy 0 < min < max.")
        if self.mass_range[0] <= 0.0 or self.mass_range[0] >= self.mass_range[1]:
            raise ValueError("mass_range must satisfy 0 < min < max.")
        if self.latency_ms_range[0] < 0.0 or self.latency_ms_range[0] >= self.latency_ms_range[1]:
            raise ValueError("latency_ms_range must satisfy 0 <= min < max.")

    def range_for(self, axis: str) -> tuple[float, float]:
        if axis == "friction":
            return self.friction_range
        if axis == "mass":
            return self.mass_range
        if axis == "latency_ms":
            return self.latency_ms_range
        raise ValueError(f"Unknown axis: {axis}")

    def normalize(self, point: OperatingPoint) -> tuple[float, float, float]:
        """Map a physical point into unit-cube coordinates relative to these bounds."""
        f_lo, f_hi = self.friction_range
        m_lo, m_hi = self.mass_range
        l_lo, l_hi = self.latency_ms_range
        return (
            (point.friction - f_lo) / (f_hi - f_lo),
            (point.mass - m_lo) / (m_hi - m_lo),
            (point.latency_ms - l_lo) / (l_hi - l_lo),
        )

    def contains(self, point: OperatingPoint) -> bool:
        """Return True if point lies within the closed domain box."""
        return (
            self.friction_range[0] <= point.friction <= self.friction_range[1]
            and self.mass_range[0] <= point.mass <= self.mass_range[1]
            and self.latency_ms_range[0] <= point.latency_ms <= self.latency_ms_range[1]
        )

    @classmethod
    def from_points(cls, points: Sequence[OperatingPoint]) -> DomainBounds:
        """Infer valid bounds from a sequence of OperatingPoints."""
        if not points:
            raise ValueError("points must contain at least one OperatingPoint.")

        def _pad_range(vals: list[float], positive_min: bool) -> tuple[float, float]:
            lo = min(vals)
            hi = max(vals)
            if hi - lo <= 1e-9:
                pad = max(abs(lo) * 0.1, 0.05)
                lo = max(1e-6, lo - pad) if positive_min else max(0.0, lo - pad)
                hi = hi + pad
            return (lo, hi)

        return cls(
            friction_range=_pad_range([p.friction for p in points], positive_min=True),
            mass_range=_pad_range([p.mass for p in points], positive_min=True),
            latency_ms_range=_pad_range([p.latency_ms for p in points], positive_min=False),
        )


def _van_der_corput(index: int, base: int) -> float:
    """Compute the 1-indexed Van der Corput radical-inverse value in [0, 1)."""
    result = 0.0
    factor = 1.0 / base
    n = index
    while n > 0:
        result += (n % base) * factor
        n //= base
        factor /= base
    return result


def generate_halton_unit_points(
    count: int, *, start_index: int = 1
) -> list[tuple[float, float, float]]:
    """Generate deterministic 3D Halton quasi-random points in [0, 1)^3."""
    if count <= 0:
        raise ValueError("count must be positive.")
    if start_index < 1:
        raise ValueError("start_index must be >= 1.")
    return [
        (
            _van_der_corput(i, _HALTON_BASES[0]),
            _van_der_corput(i, _HALTON_BASES[1]),
            _van_der_corput(i, _HALTON_BASES[2]),
        )
        for i in range(start_index, start_index + count)
    ]


def generate_grid_unit_points(bins_per_axis: int) -> list[tuple[float, float, float]]:
    """Generate cell-center coordinates for a uniform 3D lattice in (0, 1)^3."""
    if bins_per_axis < 1:
        raise ValueError("bins_per_axis must be >= 1.")
    step = 1.0 / bins_per_axis
    centers = [(i + 0.5) * step for i in range(bins_per_axis)]
    return [
        (fx, mx, lx)
        for fx in centers
        for mx in centers
        for lx in centers
    ]


@dataclass(frozen=True)
class CoverageAnalysisReport:
    """Domain-randomization spatial coverage report across a 3D operating box."""

    point_count: int
    in_bounds_count: int
    out_of_bounds_count: int
    bins_per_axis: int
    total_cells: int
    occupied_cells: int
    cell_coverage_ratio: float
    reference_mode: str
    reference_sample_count: int
    mean_nearest_probe_distance: float
    max_fill_distance: float
    uniformity_score: float
    axis_marginal_coverage: dict[str, float]
    axis_span_ratios: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        """Convert report into a deterministic JSON-serializable dictionary."""
        return asdict(self)


def _bin_index(unit_val: float, bins_per_axis: int) -> int:
    clamped = max(0.0, min(1.0, unit_val))
    idx = int(clamped * bins_per_axis)
    return min(bins_per_axis - 1, idx)


def analyze_dr_coverage(
    points: Sequence[OperatingPoint],
    bounds: DomainBounds,
    *,
    bins_per_axis: int = 4,
    reference_samples: int = 125,
    reference_mode: str = "halton",
) -> CoverageAnalysisReport:
    """Analyze how thoroughly domain-randomization samples cover a physical box.

    Combines 3D grid cell occupancy, per-axis 1D marginal bin occupancy, span ratios,
    and fill distance (covering radius) evaluated against either a Halton quasi-random
    sequence or a uniform 3D reference grid.
    """
    if not points:
        raise ValueError("points must contain at least one OperatingPoint.")
    if bins_per_axis < 1:
        raise ValueError("bins_per_axis must be >= 1.")
    if reference_mode not in ("halton", "grid"):
        raise ValueError("reference_mode must be 'halton' or 'grid'.")
    if reference_samples < 1:
        raise ValueError("reference_samples must be >= 1.")

    in_bounds_coords: list[tuple[float, float, float]] = []
    out_of_bounds_count = 0
    for pt in points:
        if bounds.contains(pt):
            in_bounds_coords.append(bounds.normalize(pt))
        else:
            out_of_bounds_count += 1

    total_cells = bins_per_axis ** 3
    occupied: set[tuple[int, int, int]] = set()
    marginal_bins: dict[str, set[int]] = {axis: set() for axis in AXES}

    for fx, mx, lx in in_bounds_coords:
        bi = _bin_index(fx, bins_per_axis)
        bj = _bin_index(mx, bins_per_axis)
        bk = _bin_index(lx, bins_per_axis)
        occupied.add((bi, bj, bk))
        marginal_bins["friction"].add(bi)
        marginal_bins["mass"].add(bj)
        marginal_bins["latency_ms"].add(bk)

    cell_coverage_ratio = len(occupied) / total_cells
    axis_marginal_coverage = {
        axis: round(len(marginal_bins[axis]) / bins_per_axis, 6) for axis in AXES
    }

    axis_span_ratios: dict[str, float] = {}
    if len(in_bounds_coords) >= 2:
        for idx, axis in enumerate(AXES):
            vals = [c[idx] for c in in_bounds_coords]
            axis_span_ratios[axis] = round(max(vals) - min(vals), 6)
    else:
        for axis in AXES:
            axis_span_ratios[axis] = 0.0

    if reference_mode == "halton":
        probes = generate_halton_unit_points(reference_samples, start_index=1009)
    else:
        grid_side = max(1, round(reference_samples ** (1.0 / 3.0)))
        probes = generate_grid_unit_points(grid_side)

    max_unit_diag = math.sqrt(3.0)
    if not in_bounds_coords:
        mean_dist = max_unit_diag
        max_fill = max_unit_diag
    else:
        probe_dists: list[float] = []
        for px, py, pz in probes:
            best_sq = float("inf")
            for sx, sy, sz in in_bounds_coords:
                d_sq = (px - sx) ** 2 + (py - sy) ** 2 + (pz - sz) ** 2
                if d_sq < best_sq:
                    best_sq = d_sq
            probe_dists.append(math.sqrt(best_sq))
        mean_dist = sum(probe_dists) / len(probe_dists)
        max_fill = max(probe_dists)

    # Uniformity combines grid coverage and inverse fill distance in [0, 1].
    fill_component = max(0.0, 1.0 - (max_fill / max_unit_diag))
    uniformity_score = 0.5 * cell_coverage_ratio + 0.5 * fill_component

    return CoverageAnalysisReport(
        point_count=len(points),
        in_bounds_count=len(in_bounds_coords),
        out_of_bounds_count=out_of_bounds_count,
        bins_per_axis=bins_per_axis,
        total_cells=total_cells,
        occupied_cells=len(occupied),
        cell_coverage_ratio=round(cell_coverage_ratio, 6),
        reference_mode=reference_mode,
        reference_sample_count=len(probes),
        mean_nearest_probe_distance=round(mean_dist, 6),
        max_fill_distance=round(max_fill, 6),
        uniformity_score=round(uniformity_score, 6),
        axis_marginal_coverage=axis_marginal_coverage,
        axis_span_ratios=axis_span_ratios,
    )


def _invert_3x3(
    m: tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]
) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
    """Analytically invert a non-singular 3x3 matrix."""
    (a, b, c), (d, e, f), (g, h, i) = m
    c00 = e * i - f * h
    c01 = -(d * i - f * g)
    c02 = d * h - e * g
    c10 = -(b * i - c * h)
    c11 = a * i - c * g
    c12 = -(a * h - b * g)
    c20 = b * f - c * e
    c21 = -(a * f - c * d)
    c22 = a * e - b * d

    det = a * c00 + b * c01 + c * c02
    if abs(det) <= 1e-18:
        raise ValueError("Covariance matrix is singular even after regularization.")
    inv_det = 1.0 / det
    return (
        (c00 * inv_det, c10 * inv_det, c20 * inv_det),
        (c01 * inv_det, c11 * inv_det, c21 * inv_det),
        (c02 * inv_det, c12 * inv_det, c22 * inv_det),
    )


def _chi2_df3_survival(x: float) -> float:
    """Exact upper-tail p-value P(Chi2_3 >= x) using math.erf."""
    if x <= 0.0:
        return 1.0
    root = math.sqrt(x / 2.0)
    cdf = math.erf(root) - math.sqrt(2.0 * x / math.pi) * math.exp(-0.5 * x)
    return max(0.0, min(1.0, 1.0 - cdf))


@dataclass(frozen=True)
class MahalanobisScore:
    """Out-of-envelope Mahalanobis score for a single operating point."""

    point_id: str
    mahalanobis_distance: float
    squared_distance: float
    chi2_p_value: float
    is_out_of_envelope: bool
    dominant_z_axis: str
    axis_z_scores: tuple[float, float, float]


@dataclass(frozen=True)
class MahalanobisDetectionReport:
    """Batch out-of-envelope detection summary using Mahalanobis distance."""

    reference_count: int
    evaluated_count: int
    distance_threshold: float
    out_of_envelope_count: int
    out_of_envelope_rate: float
    mean_distance: float
    max_distance: float
    flagged_point_ids: tuple[str, ...]
    scores: tuple[MahalanobisScore, ...]

    def to_dict(self) -> dict[str, Any]:
        """Convert report into a deterministic JSON-serializable dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class MahalanobisDetector:
    """Fitted 3D Mahalanobis distance detector in normalized physical space."""

    mean: tuple[float, float, float]
    covariance: tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ]
    precision: tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ]
    nominal: NominalParameters
    regularization: float
    distance_threshold: float
    reference_count: int

    def _to_vec(self, point: OperatingPoint) -> tuple[float, float, float]:
        return (
            (point.friction - self.nominal.friction) / self.nominal.scale_for("friction"),
            (point.mass - self.nominal.mass) / self.nominal.scale_for("mass"),
            (point.latency_ms - self.nominal.latency_ms) / self.nominal.scale_for("latency_ms"),
        )

    def score_point(self, point: OperatingPoint) -> MahalanobisScore:
        """Compute Mahalanobis distance and out-of-envelope flag for one point."""
        vec = self._to_vec(point)
        diff = (
            vec[0] - self.mean[0],
            vec[1] - self.mean[1],
            vec[2] - self.mean[2],
        )
        p = self.precision
        tmp0 = p[0][0] * diff[0] + p[0][1] * diff[1] + p[0][2] * diff[2]
        tmp1 = p[1][0] * diff[0] + p[1][1] * diff[1] + p[1][2] * diff[2]
        tmp2 = p[2][0] * diff[0] + p[2][1] * diff[1] + p[2][2] * diff[2]
        d_sq = max(0.0, diff[0] * tmp0 + diff[1] * tmp1 + diff[2] * tmp2)
        dist = math.sqrt(d_sq)
        p_val = _chi2_df3_survival(d_sq)

        z_scores = (
            diff[0] / math.sqrt(self.covariance[0][0]),
            diff[1] / math.sqrt(self.covariance[1][1]),
            diff[2] / math.sqrt(self.covariance[2][2]),
        )
        dom_idx = max(range(3), key=lambda idx: abs(z_scores[idx]))

        return MahalanobisScore(
            point_id=point.point_id,
            mahalanobis_distance=round(dist, 6),
            squared_distance=round(d_sq, 6),
            chi2_p_value=round(p_val, 6),
            is_out_of_envelope=dist > self.distance_threshold,
            dominant_z_axis=AXES[dom_idx],
            axis_z_scores=(
                round(z_scores[0], 6),
                round(z_scores[1], 6),
                round(z_scores[2], 6),
            ),
        )

    def detect(self, points: Sequence[OperatingPoint]) -> MahalanobisDetectionReport:
        """Score a batch of operating points and summarize out-of-envelope detections."""
        if not points:
            raise ValueError("points must contain at least one OperatingPoint.")
        scores = tuple(self.score_point(pt) for pt in points)
        flagged = tuple(s.point_id for s in scores if s.is_out_of_envelope)
        mean_dist = sum(s.mahalanobis_distance for s in scores) / len(scores)
        max_dist = max(s.mahalanobis_distance for s in scores)
        return MahalanobisDetectionReport(
            reference_count=self.reference_count,
            evaluated_count=len(scores),
            distance_threshold=round(self.distance_threshold, 6),
            out_of_envelope_count=len(flagged),
            out_of_envelope_rate=round(len(flagged) / len(scores), 6),
            mean_distance=round(mean_dist, 6),
            max_distance=round(max_dist, 6),
            flagged_point_ids=flagged,
            scores=scores,
        )


def fit_mahalanobis_detector(
    reference_points: Sequence[OperatingPoint],
    *,
    nominal: NominalParameters | None = None,
    regularization: float = 1e-4,
    distance_threshold: float = DEFAULT_MAHALANOBIS_THRESHOLD,
) -> MahalanobisDetector:
    """Fit a regularized 3D Mahalanobis detector to reference operating points."""
    if not reference_points:
        raise ValueError("reference_points must contain at least one OperatingPoint.")
    if regularization <= 0.0:
        raise ValueError("regularization must be positive.")
    if distance_threshold <= 0.0:
        raise ValueError("distance_threshold must be positive.")

    nom = nominal or NominalParameters()
    vecs = [
        (
            (p.friction - nom.friction) / nom.scale_for("friction"),
            (p.mass - nom.mass) / nom.scale_for("mass"),
            (p.latency_ms - nom.latency_ms) / nom.scale_for("latency_ms"),
        )
        for p in reference_points
    ]
    n = len(vecs)
    mean = (
        sum(v[0] for v in vecs) / n,
        sum(v[1] for v in vecs) / n,
        sum(v[2] for v in vecs) / n,
    )

    denom = float(n - 1) if n > 1 else 1.0
    cov = [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]
    for v in vecs:
        dv = (v[0] - mean[0], v[1] - mean[1], v[2] - mean[2])
        for r in range(3):
            for c in range(3):
                cov[r][c] += dv[r] * dv[c]
    for r in range(3):
        for c in range(3):
            cov[r][c] /= denom
        cov[r][r] += regularization

    cov_tuple = (
        (cov[0][0], cov[0][1], cov[0][2]),
        (cov[1][0], cov[1][1], cov[1][2]),
        (cov[2][0], cov[2][1], cov[2][2]),
    )
    precision = _invert_3x3(cov_tuple)
    return MahalanobisDetector(
        mean=mean,
        covariance=cov_tuple,
        precision=precision,
        nominal=nom,
        regularization=regularization,
        distance_threshold=distance_threshold,
        reference_count=n,
    )


@dataclass(frozen=True)
class FailureBoundaryCell:
    """Single 3D grid cell in a failure-boundary report."""

    indices: tuple[int, int, int]
    friction_bin: tuple[float, float]
    mass_bin: tuple[float, float]
    latency_ms_bin: tuple[float, float]
    sample_count: int
    pass_count: int
    fail_count: int
    pass_rate: float | None
    mean_success_rate: float | None
    status: str
    adjacent_to_failure: bool


@dataclass(frozen=True)
class FailureBoundaryReport:
    """3D failure-boundary grid report mapping pass, fail, boundary, and unexplored zones."""

    point_count: int
    bins_per_axis: int
    total_cells: int
    pass_cells: int
    fail_cells: int
    boundary_cells: int
    unexplored_cells: int
    boundary_fraction: float
    critical_axis: str
    axis_transition_counts: dict[str, int]
    cells: tuple[FailureBoundaryCell, ...]

    def to_dict(self) -> dict[str, Any]:
        """Convert report into a deterministic JSON-serializable dictionary."""
        return asdict(self)


def build_failure_boundary_grid(
    points: Sequence[OperatingPoint],
    *,
    thresholds: EnvelopeThresholds | None = None,
    bounds: DomainBounds | None = None,
    bins_per_axis: int = 4,
) -> FailureBoundaryReport:
    """Partition operating points into a 3D grid and localize failure boundaries.

    Each grid cell is classified as:
    - ``UNEXPLORED``: no points fall inside the cell
    - ``PASS``: all points pass thresholds and no 6-neighbor cell contains failures
    - ``FAIL``: all points fail thresholds
    - ``BOUNDARY``: cell mixes passing and failing points, or is a passing cell
      immediately adjacent along any physical axis to a cell containing failures
    """
    if not points:
        raise ValueError("points must contain at least one OperatingPoint.")
    if bins_per_axis < 1:
        raise ValueError("bins_per_axis must be >= 1.")

    thresh = thresholds or EnvelopeThresholds()
    box = bounds or DomainBounds.from_points(points)

    buckets: dict[tuple[int, int, int], list[OperatingPoint]] = {}
    for pt in points:
        fx, mx, lx = box.normalize(pt)
        key = (
            _bin_index(fx, bins_per_axis),
            _bin_index(mx, bins_per_axis),
            _bin_index(lx, bins_per_axis),
        )
        buckets.setdefault(key, []).append(pt)

    # First pass: determine raw cell pass/fail counts.
    raw_stats: dict[tuple[int, int, int], tuple[int, int, float]] = {}
    for key, pts in buckets.items():
        passes = sum(1 for p in pts if p.passes(thresh))
        fails = len(pts) - passes
        mean_sr = sum(p.success_rate for p in pts) / len(pts)
        raw_stats[key] = (passes, fails, mean_sr)

    def _has_failures(key: tuple[int, int, int]) -> bool:
        stat = raw_stats.get(key)
        return stat is not None and stat[1] > 0

    def _has_passes(key: tuple[int, int, int]) -> bool:
        stat = raw_stats.get(key)
        return stat is not None and stat[0] > 0

    # Count pass <-> fail transitions along each axis between adjacent occupied cells.
    axis_transitions: dict[str, int] = {axis: 0 for axis in AXES}
    for i in range(bins_per_axis):
        for j in range(bins_per_axis):
            for k in range(bins_per_axis):
                cur = (i, j, k)
                if cur not in raw_stats:
                    continue
                cur_pass_only = _has_passes(cur) and not _has_failures(cur)
                cur_has_fail = _has_failures(cur)
                neighbors = (
                    ("friction", (i + 1, j, k)),
                    ("mass", (i, j + 1, k)),
                    ("latency_ms", (i, j, k + 1)),
                )
                for axis, nxt in neighbors:
                    if nxt not in raw_stats:
                        continue
                    nxt_pass_only = _has_passes(nxt) and not _has_failures(nxt)
                    nxt_has_fail = _has_failures(nxt)
                    if (cur_pass_only and nxt_has_fail) or (cur_has_fail and nxt_pass_only):
                        axis_transitions[axis] += 1

    f_lo, f_hi = box.friction_range
    m_lo, m_hi = box.mass_range
    l_lo, l_hi = box.latency_ms_range
    f_step = (f_hi - f_lo) / bins_per_axis
    m_step = (m_hi - m_lo) / bins_per_axis
    l_step = (l_hi - l_lo) / bins_per_axis

    cells: list[FailureBoundaryCell] = []
    pass_cells = 0
    fail_cells = 0
    boundary_cells = 0
    unexplored_cells = 0

    for i in range(bins_per_axis):
        for j in range(bins_per_axis):
            for k in range(bins_per_axis):
                key = (i, j, k)
                adj_fail = any(
                    _has_failures(nb)
                    for nb in (
                        (i - 1, j, k),
                        (i + 1, j, k),
                        (i, j - 1, k),
                        (i, j + 1, k),
                        (i, j, k - 1),
                        (i, j, k + 1),
                    )
                )
                stat = raw_stats.get(key)
                if stat is None:
                    status = "UNEXPLORED"
                    unexplored_cells += 1
                    sample_count = 0
                    p_cnt = 0
                    f_cnt = 0
                    pass_rate = None
                    mean_sr = None
                else:
                    p_cnt, f_cnt, sr = stat
                    sample_count = p_cnt + f_cnt
                    pass_rate = round(p_cnt / sample_count, 6)
                    mean_sr = round(sr, 6)
                    if p_cnt > 0 and f_cnt > 0:
                        status = "BOUNDARY"
                        boundary_cells += 1
                    elif f_cnt == sample_count:
                        status = "FAIL"
                        fail_cells += 1
                    elif adj_fail:
                        status = "BOUNDARY"
                        boundary_cells += 1
                    else:
                        status = "PASS"
                        pass_cells += 1

                cells.append(
                    FailureBoundaryCell(
                        indices=key,
                        friction_bin=(
                            round(f_lo + i * f_step, 6),
                            round(f_lo + (i + 1) * f_step, 6),
                        ),
                        mass_bin=(
                            round(m_lo + j * m_step, 6),
                            round(m_lo + (j + 1) * m_step, 6),
                        ),
                        latency_ms_bin=(
                            round(l_lo + k * l_step, 6),
                            round(l_lo + (k + 1) * l_step, 6),
                        ),
                        sample_count=sample_count,
                        pass_count=p_cnt,
                        fail_count=f_cnt,
                        pass_rate=pass_rate,
                        mean_success_rate=mean_sr,
                        status=status,
                        adjacent_to_failure=adj_fail,
                    )
                )

    occupied_cells = pass_cells + fail_cells + boundary_cells
    boundary_fraction = boundary_cells / occupied_cells if occupied_cells > 0 else 0.0
    critical_axis = max(AXES, key=lambda ax: (axis_transitions[ax], ax))

    return FailureBoundaryReport(
        point_count=len(points),
        bins_per_axis=bins_per_axis,
        total_cells=bins_per_axis ** 3,
        pass_cells=pass_cells,
        fail_cells=fail_cells,
        boundary_cells=boundary_cells,
        unexplored_cells=unexplored_cells,
        boundary_fraction=round(boundary_fraction, 6),
        critical_axis=critical_axis,
        axis_transition_counts=axis_transitions,
        cells=tuple(cells),
    )


def run_scale_benchmark(
    point_count: int = 200, *, bins_per_axis: int = 4
) -> dict[str, Any]:
    """Run a fast, deterministic scale/stress benchmark across all envelope analyzers."""
    if point_count < 4:
        raise ValueError("point_count must be >= 4.")

    bounds = DomainBounds(
        friction_range=(0.35, 1.25),
        mass_range=(1.1, 3.1),
        latency_ms_range=(5.0, 45.0),
    )
    nominal = NominalParameters(friction=0.8, mass=2.0, latency_ms=10.0)
    thresholds = EnvelopeThresholds()

    t0 = time.perf_counter()

    unit_pts = generate_halton_unit_points(point_count)
    sim_points: list[OperatingPoint] = []
    real_points: list[OperatingPoint] = []

    f_lo, f_hi = bounds.friction_range
    m_lo, m_hi = bounds.mass_range
    l_lo, l_hi = bounds.latency_ms_range

    for idx, (uf, um, ul) in enumerate(unit_pts):
        f = f_lo + uf * (f_hi - f_lo)
        m = m_lo + um * (m_hi - m_lo)
        lat = l_lo + ul * (l_hi - l_lo)

        # Deterministic synthetic policy response degrading with high latency and extreme mass.
        lat_pen = max(0.0, (lat - 15.0) / 120.0)
        mass_pen = abs(m - 2.0) * 0.04
        fric_pen = abs(f - 0.8) * 0.05

        sim_sr = max(0.0, min(1.0, 0.98 - 0.5 * lat_pen - 0.4 * mass_pen - 0.4 * fric_pen))
        sim_err = max(0.01, 0.04 + 0.20 * lat_pen + 0.15 * mass_pen)
        sim_eff = max(0.20, 0.52 + 0.30 * mass_pen + 0.25 * lat_pen)
        sim_points.append(
            OperatingPoint(f"sim-{idx:04d}", f, m, lat, sim_sr, sim_err, sim_eff)
        )

        # Real operating points experience slight latency/friction shift and sharper degradation.
        rf = max(0.1, f - 0.02)
        rm = m + 0.05
        rlat = lat + 3.0
        real_lat_pen = max(0.0, (rlat - 15.0) / 70.0)
        real_sr = max(0.0, min(1.0, sim_sr - 0.45 * real_lat_pen - 0.02))
        real_err = max(0.01, sim_err + 0.22 * real_lat_pen + 0.01)
        real_eff = max(0.20, sim_eff + 0.18 * real_lat_pen + 0.02)
        real_points.append(
            OperatingPoint(f"real-{idx:04d}", rf, rm, rlat, real_sr, real_err, real_eff)
        )

    # Inject 2 deterministic out-of-envelope adversarial probe points.
    ood_probes = [
        OperatingPoint("ood-extreme-latency", 0.80, 2.0, 85.0, 0.20, 0.45, 1.30),
        OperatingPoint("ood-low-friction-heavy", 0.12, 4.4, 50.0, 0.15, 0.50, 1.40),
    ]

    comparison = compare_envelopes(
        sim_points, real_points, nominal=nominal, thresholds=thresholds
    )
    coverage = analyze_dr_coverage(
        sim_points,
        bounds,
        bins_per_axis=bins_per_axis,
        reference_samples=64,
        reference_mode="halton",
    )
    detector = fit_mahalanobis_detector(sim_points, nominal=nominal)
    mahal_report = detector.detect([*real_points, *ood_probes])
    boundary_report = build_failure_boundary_grid(
        real_points,
        thresholds=thresholds,
        bounds=bounds,
        bins_per_axis=bins_per_axis,
    )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    total_evaluated = len(sim_points) + len(real_points) + len(ood_probes)

    return {
        "benchmark": "sim2real-envelope-scale",
        "sim_points": len(sim_points),
        "real_points": len(real_points),
        "ood_probes": len(ood_probes),
        "elapsed_ms": round(elapsed_ms, 3),
        "points_per_second": round(total_evaluated / max(elapsed_ms / 1000.0, 1e-9), 1),
        "comparison_verdict": comparison.verdict,
        "dominant_shift_axis": comparison.dominant_shift_axis,
        "coverage_cell_ratio": coverage.cell_coverage_ratio,
        "coverage_uniformity_score": coverage.uniformity_score,
        "coverage_max_fill_distance": coverage.max_fill_distance,
        "mahalanobis_out_of_envelope_count": mahal_report.out_of_envelope_count,
        "mahalanobis_max_distance": mahal_report.max_distance,
        "boundary_cells": boundary_report.boundary_cells,
        "boundary_critical_axis": boundary_report.critical_axis,
    }
