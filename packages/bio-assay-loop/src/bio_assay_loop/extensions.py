"""Production extensions for bio-assay-loop: batch acquisition, z-score batch normalization,
experiment hit-rate tracking, and deterministic scale benchmarking."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
import time
from typing import Any, Sequence

from .core import AssayMeasurement, AssayProvenance, expected_improvement, wilson_interval

_MIN_STD = 1e-6


@dataclass(frozen=True)
class NumericCandidate:
    """Numeric candidate representation for UCB/EI batch acquisition selection."""

    candidate_id: str
    mean: float
    std: float
    features: tuple[float, ...] = ()
    cost: float = 1.0

    def __post_init__(self) -> None:
        if not self.candidate_id.strip():
            raise ValueError("candidate_id must be a non-empty string")
        if math.isnan(self.mean) or math.isinf(self.mean):
            raise ValueError("mean must be finite")
        if self.std < 0.0 or math.isnan(self.std) or math.isinf(self.std):
            raise ValueError("std must be finite and >= 0.0")
        if self.cost <= 0.0 or math.isnan(self.cost) or math.isinf(self.cost):
            raise ValueError("cost must be finite and > 0.0")
        for val in self.features:
            if math.isnan(val) or math.isinf(val):
                raise ValueError("features must contain only finite numbers")


@dataclass(frozen=True)
class AcquisitionPick:
    """Single selected candidate within an acquisition batch."""

    rank: int
    candidate_id: str
    raw_score: float
    penalized_score: float
    mean: float
    std: float
    cost: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            "candidate_id": self.candidate_id,
            "raw_score": round(self.raw_score, 6),
            "penalized_score": round(self.penalized_score, 6),
            "mean": round(self.mean, 6),
            "std": round(self.std, 6),
            "cost": round(self.cost, 6),
        }


@dataclass(frozen=True)
class BatchSelectionResult:
    """Deterministic output of UCB or EI batch acquisition selection."""

    strategy: str
    batch_size: int
    beta: float
    incumbent: float | None
    diversity_weight: float
    picks: tuple[AcquisitionPick, ...]
    total_cost: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "strategy": self.strategy,
            "batch_size": self.batch_size,
            "beta": round(self.beta, 6),
            "incumbent": None if self.incumbent is None else round(self.incumbent, 6),
            "diversity_weight": round(self.diversity_weight, 6),
            "picks": [p.to_dict() for p in self.picks],
            "total_cost": round(self.total_cost, 6),
        }


def _squared_euclidean(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    return sum((x - y) * (x - y) for x, y in zip(a, b))


class BatchAcquisitionSelector:
    """Greedy UCB and Expected Improvement batch selector with optional diversity penalization."""

    VALID_STRATEGIES = ("ucb", "ei")

    def __init__(
        self,
        strategy: str = "ucb",
        beta: float = 1.5,
        diversity_weight: float = 0.0,
        length_scale: float = 1.0,
        cost_aware: bool = False,
    ) -> None:
        if strategy not in self.VALID_STRATEGIES:
            raise ValueError(f"Unsupported strategy '{strategy}'. Choose from {self.VALID_STRATEGIES}")
        if beta < 0.0 or math.isnan(beta) or math.isinf(beta):
            raise ValueError("beta must be finite and >= 0.0")
        if not (0.0 <= diversity_weight <= 1.0) or math.isnan(diversity_weight):
            raise ValueError("diversity_weight must be in [0.0, 1.0]")
        if length_scale <= 0.0 or math.isnan(length_scale) or math.isinf(length_scale):
            raise ValueError("length_scale must be finite and > 0.0")

        self.strategy = strategy
        self.beta = beta
        self.diversity_weight = diversity_weight
        self.length_scale = length_scale
        self.cost_aware = cost_aware

    def score_candidate(self, candidate: NumericCandidate, incumbent: float | None = None) -> float:
        """Compute base acquisition score for a single numeric candidate."""
        if self.strategy == "ucb":
            raw = candidate.mean + self.beta * candidate.std
        else:
            if incumbent is None or math.isnan(incumbent) or math.isinf(incumbent):
                raise ValueError("incumbent must be a finite number for strategy='ei'")
            raw = expected_improvement(candidate.mean, candidate.std, incumbent)

        if self.cost_aware:
            return raw / candidate.cost
        return raw

    def select_batch(
        self,
        candidates: Sequence[NumericCandidate],
        batch_size: int,
        incumbent: float | None = None,
        budget: float | None = None,
    ) -> BatchSelectionResult:
        """Select up to `batch_size` candidates via UCB or EI with optional local penalization."""
        if not candidates:
            raise ValueError("candidates must be non-empty")
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        if budget is not None and (budget <= 0.0 or math.isnan(budget) or math.isinf(budget)):
            raise ValueError("budget must be finite and > 0.0")

        # Validate feature dimensionality consistency when diversity penalization is enabled.
        feature_dims = {len(c.features) for c in candidates}
        if self.diversity_weight > 0.0 and len(feature_dims) > 1:
            raise ValueError("All candidates must have matching feature dimensions when diversity_weight > 0")

        seen_ids: set[str] = set()
        for c in candidates:
            if c.candidate_id in seen_ids:
                raise ValueError(f"Duplicate candidate_id: {c.candidate_id}")
            seen_ids.add(c.candidate_id)

        raw_scores: dict[str, float] = {
            c.candidate_id: self.score_candidate(c, incumbent=incumbent) for c in candidates
        }
        penalties: dict[str, float] = {c.candidate_id: 1.0 for c in candidates}
        remaining: list[NumericCandidate] = list(candidates)

        picks: list[AcquisitionPick] = []
        spent = 0.0
        two_l2 = 2.0 * self.length_scale * self.length_scale
        use_diversity = self.diversity_weight > 0.0 and next(iter(feature_dims)) > 0

        while remaining and len(picks) < batch_size:
            feasible = [
                c for c in remaining if budget is None or (spent + c.cost <= budget + 1e-12)
            ]
            if not feasible:
                break

            def _effective_score(cand: NumericCandidate) -> float:
                base = raw_scores[cand.candidate_id]
                pen = penalties[cand.candidate_id]
                # Preserve penalization direction even if a UCB score is negative.
                if base >= 0.0:
                    return base * pen
                return base / max(pen, _MIN_STD)

            # Deterministic selection: highest penalized score, tie-break by candidate_id ascending.
            best = min(
                feasible,
                key=lambda c: (-round(_effective_score(c), 12), c.candidate_id),
            )
            best_raw = raw_scores[best.candidate_id]
            best_pen = _effective_score(best)

            picks.append(
                AcquisitionPick(
                    rank=len(picks) + 1,
                    candidate_id=best.candidate_id,
                    raw_score=best_raw,
                    penalized_score=best_pen,
                    mean=best.mean,
                    std=best.std,
                    cost=best.cost,
                )
            )
            spent += best.cost
            remaining.remove(best)

            if use_diversity and remaining:
                for cand in remaining:
                    dist_sq = _squared_euclidean(cand.features, best.features)
                    kernel = math.exp(-dist_sq / two_l2)
                    factor = max(_MIN_STD, 1.0 - self.diversity_weight * kernel)
                    penalties[cand.candidate_id] *= factor

        return BatchSelectionResult(
            strategy=self.strategy,
            batch_size=batch_size,
            beta=self.beta,
            incumbent=incumbent if self.strategy == "ei" else None,
            diversity_weight=self.diversity_weight,
            picks=tuple(picks),
            total_cost=spent,
        )


@dataclass(frozen=True)
class BatchStats:
    """Summary statistics for one measurement batch."""

    batch_id: str
    count: int
    mean: float
    std: float
    min_value: float
    max_value: float
    degenerate: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "count": self.count,
            "mean": round(self.mean, 6),
            "std": round(self.std, 6),
            "min_value": round(self.min_value, 6),
            "max_value": round(self.max_value, 6),
            "degenerate": self.degenerate,
        }


@dataclass(frozen=True)
class NormalizedMeasurement:
    """Assay measurement paired with its batch-normalized z-score."""

    measurement: AssayMeasurement
    batch_id: str
    raw_activity: float
    z_score: float
    normalized_std: float
    batch_mean: float
    batch_std: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.measurement.candidate_id,
            "batch_id": self.batch_id,
            "raw_activity": round(self.raw_activity, 6),
            "z_score": round(self.z_score, 6),
            "normalized_std": round(self.normalized_std, 6),
            "batch_mean": round(self.batch_mean, 6),
            "batch_std": round(self.batch_std, 6),
            "is_hit": self.measurement.is_hit,
        }


class BatchNormalizer:
    """Z-score normalizer across measurement batches to remove inter-batch shift and scale drift."""

    def __init__(
        self,
        ddof: int = 1,
        min_std: float = _MIN_STD,
        clip_z: float | None = None,
    ) -> None:
        if ddof not in (0, 1):
            raise ValueError("ddof must be 0 or 1")
        if min_std <= 0.0 or math.isnan(min_std) or math.isinf(min_std):
            raise ValueError("min_std must be finite and > 0.0")
        if clip_z is not None and (clip_z <= 0.0 or math.isnan(clip_z) or math.isinf(clip_z)):
            raise ValueError("clip_z must be finite and > 0.0")

        self.ddof = ddof
        self.min_std = min_std
        self.clip_z = clip_z

    def _compute_stats(self, batch_id: str, values: Sequence[float]) -> BatchStats:
        if not values:
            raise ValueError(f"Batch '{batch_id}' contains no values")
        for val in values:
            if math.isnan(val) or math.isinf(val):
                raise ValueError(f"Batch '{batch_id}' contains non-finite value")

        n = len(values)
        mean = sum(values) / n
        min_v = min(values)
        max_v = max(values)

        if n <= self.ddof:
            return BatchStats(
                batch_id=batch_id,
                count=n,
                mean=mean,
                std=0.0,
                min_value=min_v,
                max_value=max_v,
                degenerate=True,
            )

        variance = sum((v - mean) * (v - mean) for v in values) / (n - self.ddof)
        std = math.sqrt(max(0.0, variance))
        degenerate = std <= self.min_std
        return BatchStats(
            batch_id=batch_id,
            count=n,
            mean=mean,
            std=std,
            min_value=min_v,
            max_value=max_v,
            degenerate=degenerate,
        )

    def _apply_z(self, value: float, stats: BatchStats) -> float:
        if stats.degenerate:
            return 0.0
        z = (value - stats.mean) / stats.std
        if self.clip_z is not None:
            z = max(-self.clip_z, min(self.clip_z, z))
        return z

    def fit(self, measurements: Sequence[AssayMeasurement]) -> dict[str, BatchStats]:
        """Compute per-batch mean and standard deviation from assay measurements."""
        grouped: dict[str, list[float]] = {}
        for obs in measurements:
            grouped.setdefault(obs.provenance.batch_id, []).append(obs.measured_activity)
        return {
            batch_id: self._compute_stats(batch_id, vals)
            for batch_id, vals in sorted(grouped.items())
        }

    def transform(
        self,
        measurements: Sequence[AssayMeasurement],
        stats: dict[str, BatchStats] | None = None,
    ) -> tuple[NormalizedMeasurement, ...]:
        """Apply per-batch z-score normalization to assay measurements."""
        batch_stats = self.fit(measurements) if stats is None else stats
        results: list[NormalizedMeasurement] = []
        for obs in measurements:
            bid = obs.provenance.batch_id
            if bid not in batch_stats:
                raise KeyError(f"No fitted statistics for batch_id '{bid}'")
            st = batch_stats[bid]
            z = self._apply_z(obs.measured_activity, st)
            norm_std = obs.measurement_std if st.degenerate else (obs.measurement_std / st.std)
            results.append(
                NormalizedMeasurement(
                    measurement=obs,
                    batch_id=bid,
                    raw_activity=obs.measured_activity,
                    z_score=z,
                    normalized_std=norm_std,
                    batch_mean=st.mean,
                    batch_std=st.std,
                )
            )
        return tuple(results)

    def fit_transform(
        self,
        measurements: Sequence[AssayMeasurement],
    ) -> tuple[tuple[NormalizedMeasurement, ...], dict[str, BatchStats]]:
        """Fit batch statistics and return normalized measurements alongside stats."""
        stats = self.fit(measurements)
        return self.transform(measurements, stats=stats), stats

    def normalize_to_measurements(
        self,
        measurements: Sequence[AssayMeasurement],
    ) -> tuple[AssayMeasurement, ...]:
        """Return new AssayMeasurement instances with z-scored activity and rescaled std."""
        normalized, _ = self.fit_transform(measurements)
        return tuple(
            AssayMeasurement(
                candidate_id=item.measurement.candidate_id,
                measured_activity=item.z_score,
                measurement_std=item.normalized_std,
                is_hit=item.measurement.is_hit,
                provenance=item.measurement.provenance,
            )
            for item in normalized
        )

    def normalize_numeric_batches(
        self,
        batches: dict[str, Sequence[float]],
    ) -> tuple[dict[str, tuple[float, ...]], dict[str, BatchStats]]:
        """Z-score normalize raw numeric value sequences keyed by batch_id."""
        stats: dict[str, BatchStats] = {}
        normalized: dict[str, tuple[float, ...]] = {}
        for batch_id in sorted(batches):
            vals = batches[batch_id]
            st = self._compute_stats(batch_id, vals)
            stats[batch_id] = st
            normalized[batch_id] = tuple(self._apply_z(v, st) for v in vals)
        return normalized, stats


@dataclass(frozen=True)
class RoundHitRecord:
    """Hit-rate telemetry for a single experimental round."""

    round_id: str
    batch_id: str
    tested: int
    hits: int
    hit_rate: float
    wilson_ci_low: float
    wilson_ci_high: float
    cumulative_tested: int
    cumulative_hits: int
    cumulative_hit_rate: float
    rolling_hit_rate: float
    enrichment_factor: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "round_id": self.round_id,
            "batch_id": self.batch_id,
            "tested": self.tested,
            "hits": self.hits,
            "hit_rate": round(self.hit_rate, 6),
            "wilson_ci_low": round(self.wilson_ci_low, 6),
            "wilson_ci_high": round(self.wilson_ci_high, 6),
            "cumulative_tested": self.cumulative_tested,
            "cumulative_hits": self.cumulative_hits,
            "cumulative_hit_rate": round(self.cumulative_hit_rate, 6),
            "rolling_hit_rate": round(self.rolling_hit_rate, 6),
            "enrichment_factor": (
                None if self.enrichment_factor is None else round(self.enrichment_factor, 6)
            ),
        }


@dataclass(frozen=True)
class HitRateTrackerReport:
    """Aggregated longitudinal report across all tracked experimental rounds."""

    rounds_recorded: int
    total_tested: int
    total_hits: int
    cumulative_hit_rate: float
    cumulative_wilson_ci: tuple[float, float]
    rolling_hit_rate: float
    best_round_id: str | None
    best_round_hit_rate: float | None
    trend_slope: float
    regression_alert: bool
    history: tuple[RoundHitRecord, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "rounds_recorded": self.rounds_recorded,
            "total_tested": self.total_tested,
            "total_hits": self.total_hits,
            "cumulative_hit_rate": round(self.cumulative_hit_rate, 6),
            "cumulative_wilson_ci": [
                round(self.cumulative_wilson_ci[0], 6),
                round(self.cumulative_wilson_ci[1], 6),
            ],
            "rolling_hit_rate": round(self.rolling_hit_rate, 6),
            "best_round_id": self.best_round_id,
            "best_round_hit_rate": (
                None if self.best_round_hit_rate is None else round(self.best_round_hit_rate, 6)
            ),
            "trend_slope": round(self.trend_slope, 6),
            "regression_alert": self.regression_alert,
            "history": [rec.to_dict() for rec in self.history],
        }


class ExperimentHitRateTracker:
    """Tracks per-round, cumulative, and rolling wet-lab hit rates with regression alerting."""

    def __init__(
        self,
        target_hit_rate: float = 0.30,
        window_size: int = 3,
        confidence_level: float = 0.95,
        baseline_hit_rate: float | None = None,
        alert_tolerance: float = 0.05,
    ) -> None:
        if not (0.0 < target_hit_rate < 1.0):
            raise ValueError("target_hit_rate must be strictly between 0 and 1")
        if window_size < 1:
            raise ValueError("window_size must be >= 1")
        if not (0.0 < confidence_level < 1.0):
            raise ValueError("confidence_level must be strictly between 0 and 1")
        if baseline_hit_rate is not None and not (0.0 < baseline_hit_rate <= 1.0):
            raise ValueError("baseline_hit_rate must be in (0, 1]")
        if alert_tolerance < 0.0 or math.isnan(alert_tolerance):
            raise ValueError("alert_tolerance must be >= 0.0")

        self.target_hit_rate = target_hit_rate
        self.window_size = window_size
        self.confidence_level = confidence_level
        self.baseline_hit_rate = baseline_hit_rate
        self.alert_tolerance = alert_tolerance

        self._history: list[RoundHitRecord] = []
        self._round_ids: set[str] = set()
        self._cum_tested = 0
        self._cum_hits = 0

    def record_round(
        self,
        round_id: str,
        tested: int,
        hits: int,
        batch_id: str = "",
    ) -> RoundHitRecord:
        """Record hit counts for a completed experimental round."""
        if not round_id.strip():
            raise ValueError("round_id must be a non-empty string")
        if round_id in self._round_ids:
            raise ValueError(f"Duplicate round_id: {round_id}")
        if tested < 0 or hits < 0 or hits > tested:
            raise ValueError("hits must satisfy 0 <= hits <= tested")

        self._cum_tested += tested
        self._cum_hits += hits

        round_rate = (hits / tested) if tested > 0 else 0.0
        ci_low, ci_high = wilson_interval(hits, tested, self.confidence_level)
        cum_rate = (self._cum_hits / self._cum_tested) if self._cum_tested > 0 else 0.0

        recent_tested = tested + sum(r.tested for r in self._history[-(self.window_size - 1) :]) if self.window_size > 1 else tested
        recent_hits = hits + sum(r.hits for r in self._history[-(self.window_size - 1) :]) if self.window_size > 1 else hits
        rolling_rate = (recent_hits / recent_tested) if recent_tested > 0 else 0.0

        enrichment = (
            (round_rate / self.baseline_hit_rate)
            if self.baseline_hit_rate is not None
            else None
        )

        record = RoundHitRecord(
            round_id=round_id,
            batch_id=batch_id,
            tested=tested,
            hits=hits,
            hit_rate=round_rate,
            wilson_ci_low=ci_low,
            wilson_ci_high=ci_high,
            cumulative_tested=self._cum_tested,
            cumulative_hits=self._cum_hits,
            cumulative_hit_rate=cum_rate,
            rolling_hit_rate=rolling_rate,
            enrichment_factor=enrichment,
        )
        self._history.append(record)
        self._round_ids.add(round_id)
        return record

    def record_measurements(
        self,
        round_id: str,
        measurements: Sequence[AssayMeasurement],
        batch_id: str = "",
    ) -> RoundHitRecord:
        """Deduplicate candidate measurements for a round and record its hit counts."""
        by_candidate: dict[str, bool] = {}
        inferred_batch = batch_id
        for obs in measurements:
            by_candidate[obs.candidate_id] = by_candidate.get(obs.candidate_id, False) or obs.is_hit
            if not inferred_batch:
                inferred_batch = obs.provenance.batch_id

        tested = len(by_candidate)
        hits = sum(1 for is_hit in by_candidate.values() if is_hit)
        return self.record_round(round_id=round_id, tested=tested, hits=hits, batch_id=inferred_batch)

    def _compute_trend_slope(self) -> float:
        n = len(self._history)
        if n < 2:
            return 0.0
        xs = list(range(n))
        ys = [rec.hit_rate for rec in self._history]
        mean_x = (n - 1) / 2.0
        mean_y = sum(ys) / n
        num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
        den = sum((x - mean_x) * (x - mean_x) for x in xs)
        return (num / den) if den > 0.0 else 0.0

    def report(self) -> HitRateTrackerReport:
        """Produce a longitudinal summary across all recorded rounds."""
        if not self._history:
            return HitRateTrackerReport(
                rounds_recorded=0,
                total_tested=0,
                total_hits=0,
                cumulative_hit_rate=0.0,
                cumulative_wilson_ci=(0.0, 1.0),
                rolling_hit_rate=0.0,
                best_round_id=None,
                best_round_hit_rate=None,
                trend_slope=0.0,
                regression_alert=False,
                history=(),
            )

        cum_rate = (self._cum_hits / self._cum_tested) if self._cum_tested > 0 else 0.0
        cum_ci = wilson_interval(self._cum_hits, self._cum_tested, self.confidence_level)
        latest = self._history[-1]
        best = max(self._history, key=lambda r: (r.hit_rate, r.hits))
        slope = self._compute_trend_slope()
        regression_alert = (
            latest.tested > 0
            and latest.rolling_hit_rate < (self.target_hit_rate - self.alert_tolerance)
        )

        return HitRateTrackerReport(
            rounds_recorded=len(self._history),
            total_tested=self._cum_tested,
            total_hits=self._cum_hits,
            cumulative_hit_rate=cum_rate,
            cumulative_wilson_ci=cum_ci,
            rolling_hit_rate=latest.rolling_hit_rate,
            best_round_id=best.round_id,
            best_round_hit_rate=best.hit_rate,
            trend_slope=slope,
            regression_alert=regression_alert,
            history=tuple(self._history),
        )


def run_benchmark(
    num_candidates: int = 400,
    num_batches: int = 8,
    batch_size: int = 16,
    seed: int = 42,
) -> dict[str, Any]:
    """Run a fast deterministic scale/stress benchmark across normalization, batch selection, and hit tracking."""
    if num_candidates < 1 or num_batches < 1 or batch_size < 1:
        raise ValueError("num_candidates, num_batches, and batch_size must be >= 1")

    rng = random.Random(seed)
    t0 = time.perf_counter()

    # 1. Generate synthetic numeric candidates with 4D descriptor vectors.
    candidates = [
        NumericCandidate(
            candidate_id=f"CAND-{i:04d}",
            mean=rng.gauss(6.8, 0.9),
            std=rng.uniform(0.15, 1.15),
            features=(
                rng.uniform(-2.0, 2.0),
                rng.uniform(-2.0, 2.0),
                rng.uniform(-2.0, 2.0),
                rng.uniform(-2.0, 2.0),
            ),
            cost=rng.uniform(0.8, 2.0),
        )
        for i in range(num_candidates)
    ]

    # 2. Generate synthetic assay measurements with inter-batch shift and scale drift.
    measurements: list[AssayMeasurement] = []
    per_batch = max(4, num_candidates // num_batches)
    for b_idx in range(num_batches):
        shift = (b_idx - num_batches / 2.0) * 0.45
        scale = 0.75 + 0.12 * (b_idx % 4)
        prov = AssayProvenance(
            assay_id=f"ASSAY-B{b_idx:02d}",
            protocol_version="v2.0",
            instrument_id=f"INST-{b_idx % 3}",
            operator="bench-auto",
            batch_id=f"BATCH-{b_idx:02d}",
            control_z_prime=0.65 + 0.04 * (b_idx % 5),
            timestamp_iso=f"2026-03-{10 + b_idx:02d}T09:00:00Z",
            replicate_count=2 + (b_idx % 3),
        )
        for j in range(per_batch):
            cid = f"CAND-{(b_idx * per_batch + j) % num_candidates:04d}"
            raw_val = shift + scale * rng.gauss(7.0, 0.85)
            is_hit = raw_val >= (shift + 7.2 * scale)
            measurements.append(
                AssayMeasurement(
                    candidate_id=cid,
                    measured_activity=raw_val,
                    measurement_std=rng.uniform(0.1, 0.35),
                    is_hit=is_hit,
                    provenance=prov,
                )
            )

    # 3. Run z-score batch normalization.
    normalizer = BatchNormalizer(ddof=1, clip_z=4.0)
    normalized, batch_stats = normalizer.fit_transform(measurements)
    max_abs_z = max((abs(item.z_score) for item in normalized), default=0.0)

    # 4. Run UCB and EI batch acquisition selection with diversity penalization.
    ucb_selector = BatchAcquisitionSelector(
        strategy="ucb", beta=1.8, diversity_weight=0.5, length_scale=1.2, cost_aware=True
    )
    ucb_result = ucb_selector.select_batch(candidates, batch_size=batch_size)

    ei_selector = BatchAcquisitionSelector(
        strategy="ei", diversity_weight=0.5, length_scale=1.2, cost_aware=True
    )
    ei_result = ei_selector.select_batch(candidates, batch_size=batch_size, incumbent=7.2)

    # 5. Track hit rate across measurement batches.
    tracker = ExperimentHitRateTracker(
        target_hit_rate=0.30,
        window_size=3,
        baseline_hit_rate=0.15,
    )
    grouped_by_batch: dict[str, list[AssayMeasurement]] = {}
    for obs in measurements:
        grouped_by_batch.setdefault(obs.provenance.batch_id, []).append(obs)
    for idx, batch_id in enumerate(sorted(grouped_by_batch), start=1):
        tracker.record_measurements(
            round_id=f"R{idx:02d}",
            measurements=grouped_by_batch[batch_id],
            batch_id=batch_id,
        )
    tracker_report = tracker.report()

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    throughput = (num_candidates / (elapsed_ms / 1000.0)) if elapsed_ms > 0.0 else 0.0

    return {
        "benchmark": "bio-assay-loop",
        "status": "ok",
        "seed": seed,
        "num_candidates": num_candidates,
        "num_batches": num_batches,
        "batch_size": batch_size,
        "elapsed_ms": round(elapsed_ms, 3),
        "throughput_candidates_per_sec": round(throughput, 1),
        "normalization": {
            "batches_normalized": len(batch_stats),
            "measurements_normalized": len(normalized),
            "max_abs_z_score": round(max_abs_z, 6),
        },
        "acquisition": {
            "ucb_selected_count": len(ucb_result.picks),
            "ucb_top_id": ucb_result.picks[0].candidate_id if ucb_result.picks else None,
            "ei_selected_count": len(ei_result.picks),
            "ei_top_id": ei_result.picks[0].candidate_id if ei_result.picks else None,
        },
        "hit_rate_tracker": {
            "rounds_recorded": tracker_report.rounds_recorded,
            "cumulative_hit_rate": round(tracker_report.cumulative_hit_rate, 6),
            "rolling_hit_rate": round(tracker_report.rolling_hit_rate, 6),
            "trend_slope": round(tracker_report.trend_slope, 6),
            "regression_alert": tracker_report.regression_alert,
        },
    }
