"""Core domain models and lab-in-the-loop candidate ranking algorithms."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from statistics import NormalDist
from typing import Any

_STD_NORMAL = NormalDist(0.0, 1.0)
_MIN_STD = 1e-6


@dataclass(frozen=True)
class AssayProvenance:
    """Metadata describing how and where a wet-lab assay measurement was produced."""

    assay_id: str
    protocol_version: str
    instrument_id: str
    operator: str
    batch_id: str
    control_z_prime: float
    timestamp_iso: str
    replicate_count: int = 1

    def __post_init__(self) -> None:
        if not self.assay_id.strip():
            raise ValueError("assay_id must be a non-empty string")
        if not self.protocol_version.strip():
            raise ValueError("protocol_version must be a non-empty string")
        if not self.batch_id.strip():
            raise ValueError("batch_id must be a non-empty string")
        if self.replicate_count < 1:
            raise ValueError("replicate_count must be >= 1")
        if self.control_z_prime > 1.0 or math.isnan(self.control_z_prime):
            raise ValueError("control_z_prime must be a finite number <= 1.0")

    def quality_weight(self) -> float:
        """Compute reliability weight in [0.1, 1.0] from Z'-factor and replicates.

        Assays with Z' >= 0.5 receive full Z' weight (1.0); assays between 0.0
        and 0.5 are linearly down-weighted; assays with Z' <= 0.0 receive a
        minimal floor weight of 0.1. Additional replicates increase effective
        confidence up to a cap of 1.0.
        """
        if self.control_z_prime >= 0.5:
            z_factor = 1.0
        elif self.control_z_prime <= 0.0:
            z_factor = 0.1
        else:
            z_factor = 0.1 + 0.9 * (self.control_z_prime / 0.5)

        replicate_factor = min(1.0, 0.75 + 0.25 * math.log2(self.replicate_count + 1))
        return round(max(0.1, min(1.0, z_factor * replicate_factor)), 6)

    def to_dict(self) -> dict[str, Any]:
        return {
            "assay_id": self.assay_id,
            "protocol_version": self.protocol_version,
            "instrument_id": self.instrument_id,
            "operator": self.operator,
            "batch_id": self.batch_id,
            "control_z_prime": self.control_z_prime,
            "timestamp_iso": self.timestamp_iso,
            "replicate_count": self.replicate_count,
            "quality_weight": self.quality_weight(),
        }


@dataclass(frozen=True)
class AssayMeasurement:
    """Single wet-lab assay readout tied to a candidate and its provenance."""

    candidate_id: str
    measured_activity: float
    measurement_std: float
    is_hit: bool
    provenance: AssayProvenance

    def __post_init__(self) -> None:
        if not self.candidate_id.strip():
            raise ValueError("candidate_id must be a non-empty string")
        if math.isnan(self.measured_activity) or math.isinf(self.measured_activity):
            raise ValueError("measured_activity must be finite")
        if self.measurement_std < 0.0 or math.isnan(self.measurement_std):
            raise ValueError("measurement_std must be >= 0.0")


@dataclass(frozen=True)
class CandidatePrior:
    """In-silico model prior for a candidate molecule or variant."""

    candidate_id: str
    predicted_mean: float
    predicted_std: float
    cost_units: float = 1.0
    metadata: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.candidate_id.strip():
            raise ValueError("candidate_id must be a non-empty string")
        if math.isnan(self.predicted_mean) or math.isinf(self.predicted_mean):
            raise ValueError("predicted_mean must be finite")
        if self.predicted_std <= 0.0 or math.isnan(self.predicted_std):
            raise ValueError("predicted_std must be > 0.0")
        if self.cost_units <= 0.0 or math.isnan(self.cost_units):
            raise ValueError("cost_units must be > 0.0")


@dataclass(frozen=True)
class HitRateSummary:
    """Aggregated hit-rate feedback metrics and Wilson confidence interval."""

    total_tested: int
    total_hits: int
    observed_hit_rate: float
    smoothed_hit_rate: float
    wilson_ci_low: float
    wilson_ci_high: float
    target_hit_rate: float
    beta_adjustment: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_tested": self.total_tested,
            "total_hits": self.total_hits,
            "observed_hit_rate": round(self.observed_hit_rate, 6),
            "smoothed_hit_rate": round(self.smoothed_hit_rate, 6),
            "wilson_ci_low": round(self.wilson_ci_low, 6),
            "wilson_ci_high": round(self.wilson_ci_high, 6),
            "target_hit_rate": round(self.target_hit_rate, 6),
            "beta_adjustment": round(self.beta_adjustment, 6),
        }


@dataclass(frozen=True)
class ProvenanceAudit:
    """Quality audit across all assay measurements ingested by the loop."""

    total_measurements: int
    unique_assays: int
    unique_batches: int
    low_z_prime_assays: tuple[str, ...]
    mean_z_prime: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_measurements": self.total_measurements,
            "unique_assays": self.unique_assays,
            "unique_batches": self.unique_batches,
            "low_z_prime_assays": list(self.low_z_prime_assays),
            "mean_z_prime": None if self.mean_z_prime is None else round(self.mean_z_prime, 6),
        }


@dataclass(frozen=True)
class RankedCandidate:
    """Posterior estimate, uncertainty interval, and ranking score for a candidate."""

    rank: int
    candidate_id: str
    posterior_mean: float
    posterior_std: float
    ci_low: float
    ci_high: float
    confidence_level: float
    hit_probability: float
    acquisition_score: float
    cost_units: float
    observation_count: int
    effective_provenance_weight: float
    provenance_ids: tuple[str, ...]
    status: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            "candidate_id": self.candidate_id,
            "posterior_mean": round(self.posterior_mean, 6),
            "posterior_std": round(self.posterior_std, 6),
            "ci_low": round(self.ci_low, 6),
            "ci_high": round(self.ci_high, 6),
            "confidence_level": round(self.confidence_level, 6),
            "hit_probability": round(self.hit_probability, 6),
            "acquisition_score": round(self.acquisition_score, 6),
            "cost_units": round(self.cost_units, 6),
            "observation_count": self.observation_count,
            "effective_provenance_weight": round(self.effective_provenance_weight, 6),
            "provenance_ids": list(self.provenance_ids),
            "status": self.status,
        }


@dataclass(frozen=True)
class LoopRoundReport:
    """Complete deterministic report for one lab-in-the-loop ranking cycle."""

    round_index: int
    strategy: str
    hit_threshold: float
    effective_beta: float
    hit_rate_summary: HitRateSummary
    provenance_audit: ProvenanceAudit
    ranked_candidates: tuple[RankedCandidate, ...]
    recommended_batch: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "round_index": self.round_index,
            "strategy": self.strategy,
            "hit_threshold": round(self.hit_threshold, 6),
            "effective_beta": round(self.effective_beta, 6),
            "hit_rate_summary": self.hit_rate_summary.to_dict(),
            "provenance_audit": self.provenance_audit.to_dict(),
            "ranked_candidates": [c.to_dict() for c in self.ranked_candidates],
            "recommended_batch": list(self.recommended_batch),
        }


def wilson_interval(successes: int, trials: int, confidence_level: float = 0.95) -> tuple[float, float]:
    """Compute Wilson score confidence interval for a binomial proportion."""
    if trials < 0 or successes < 0 or successes > trials:
        raise ValueError("successes must satisfy 0 <= successes <= trials")
    if not (0.0 < confidence_level < 1.0):
        raise ValueError("confidence_level must be strictly between 0 and 1")
    if trials == 0:
        return (0.0, 1.0)

    z = _STD_NORMAL.inv_cdf(0.5 + confidence_level / 2.0)
    z2 = z * z
    p_hat = successes / trials
    denom = 1.0 + z2 / trials
    center = (p_hat + z2 / (2.0 * trials)) / denom
    half_width = (z / denom) * math.sqrt((p_hat * (1.0 - p_hat) / trials) + (z2 / (4.0 * trials * trials)))
    return (max(0.0, center - half_width), min(1.0, center + half_width))


def compute_posterior(
    prior: CandidatePrior,
    measurements: list[AssayMeasurement],
) -> tuple[float, float, float]:
    """Fuse a Gaussian prior with provenance-weighted assay measurements.

    Returns (posterior_mean, posterior_std, mean_provenance_weight).
    """
    prior_precision = 1.0 / (prior.predicted_std * prior.predicted_std)
    weighted_sum = prior_precision * prior.predicted_mean
    total_precision = prior_precision

    if not measurements:
        return prior.predicted_mean, prior.predicted_std, 0.0

    weights: list[float] = []
    for obs in measurements:
        weight = obs.provenance.quality_weight()
        weights.append(weight)
        eff_std = max(obs.measurement_std, _MIN_STD)
        obs_precision = weight / (eff_std * eff_std)
        weighted_sum += obs_precision * obs.measured_activity
        total_precision += obs_precision

    posterior_mean = weighted_sum / total_precision
    posterior_std = math.sqrt(1.0 / total_precision)
    mean_weight = sum(weights) / len(weights)
    return posterior_mean, posterior_std, mean_weight


def expected_improvement(mean: float, std: float, threshold: float) -> float:
    """Compute Gaussian Expected Improvement above a target activity threshold."""
    if std <= _MIN_STD:
        return max(0.0, mean - threshold)
    z = (mean - threshold) / std
    return max(0.0, (mean - threshold) * _STD_NORMAL.cdf(z) + std * _STD_NORMAL.pdf(z))


def probability_of_hit(mean: float, std: float, threshold: float) -> float:
    """Compute P(Y >= threshold) for Y ~ Normal(mean, std^2)."""
    if std <= _MIN_STD:
        return 1.0 if mean >= threshold else 0.0
    return 1.0 - _STD_NORMAL.cdf((threshold - mean) / std)


class AssayLoopRanker:
    """Lab-in-the-loop candidate ranker with provenance weighting and hit-rate feedback."""

    VALID_STRATEGIES = ("ucb", "ei", "pi")

    def __init__(
        self,
        hit_threshold: float = 7.0,
        target_hit_rate: float = 0.30,
        base_beta: float = 1.5,
        min_beta: float = 0.5,
        max_beta: float = 3.5,
        confidence_level: float = 0.95,
        cost_aware: bool = True,
    ) -> None:
        if not (0.0 < target_hit_rate < 1.0):
            raise ValueError("target_hit_rate must be strictly between 0 and 1")
        if not (0.0 < confidence_level < 1.0):
            raise ValueError("confidence_level must be strictly between 0 and 1")
        if min_beta <= 0.0 or max_beta < min_beta or not (min_beta <= base_beta <= max_beta):
            raise ValueError("beta bounds must satisfy 0 < min_beta <= base_beta <= max_beta")

        self.hit_threshold = hit_threshold
        self.target_hit_rate = target_hit_rate
        self.base_beta = base_beta
        self.min_beta = min_beta
        self.max_beta = max_beta
        self.confidence_level = confidence_level
        self.cost_aware = cost_aware

        self._candidates: dict[str, CandidatePrior] = {}
        self._measurements: list[AssayMeasurement] = []
        self._round_index = 0

    def register_candidates(self, candidates: list[CandidatePrior]) -> None:
        """Add or update candidate priors in the loop registry."""
        for candidate in candidates:
            self._candidates[candidate.candidate_id] = candidate

    def record_measurements(self, measurements: list[AssayMeasurement]) -> None:
        """Record wet-lab assay results for registered candidates."""
        for obs in measurements:
            if obs.candidate_id not in self._candidates:
                raise KeyError(f"Unknown candidate_id: {obs.candidate_id}")
            self._measurements.append(obs)

    def _compute_hit_rate_feedback(self) -> tuple[HitRateSummary, float]:
        """Evaluate empirical hit rate and adapt UCB exploration parameter beta."""
        tested_by_candidate: dict[str, bool] = {}
        for obs in self._measurements:
            tested_by_candidate[obs.candidate_id] = (
                tested_by_candidate.get(obs.candidate_id, False) or obs.is_hit
            )

        total_tested = len(tested_by_candidate)
        total_hits = sum(1 for hit in tested_by_candidate.values() if hit)
        observed_rate = (total_hits / total_tested) if total_tested > 0 else 0.0

        # Beta(1, 1) Laplace smoothing for small sample stability.
        smoothed_rate = (total_hits + 1.0) / (total_tested + 2.0)
        ci_low, ci_high = wilson_interval(total_hits, total_tested, self.confidence_level)

        if total_tested == 0:
            adjustment = 0.0
        else:
            # Deficit below target increases exploration; surplus tightens exploitation.
            rate_gap = self.target_hit_rate - smoothed_rate
            adjustment = 2.0 * rate_gap

        effective_beta = max(self.min_beta, min(self.max_beta, self.base_beta + adjustment))
        summary = HitRateSummary(
            total_tested=total_tested,
            total_hits=total_hits,
            observed_hit_rate=observed_rate,
            smoothed_hit_rate=smoothed_rate,
            wilson_ci_low=ci_low,
            wilson_ci_high=ci_high,
            target_hit_rate=self.target_hit_rate,
            beta_adjustment=effective_beta - self.base_beta,
        )
        return summary, effective_beta

    def _audit_provenance(self) -> ProvenanceAudit:
        if not self._measurements:
            return ProvenanceAudit(
                total_measurements=0,
                unique_assays=0,
                unique_batches=0,
                low_z_prime_assays=(),
                mean_z_prime=None,
            )

        assay_ids = {m.provenance.assay_id for m in self._measurements}
        batch_ids = {m.provenance.batch_id for m in self._measurements}
        low_z = sorted(
            {
                m.provenance.assay_id
                for m in self._measurements
                if m.provenance.control_z_prime < 0.5
            }
        )
        mean_z = sum(m.provenance.control_z_prime for m in self._measurements) / len(self._measurements)
        return ProvenanceAudit(
            total_measurements=len(self._measurements),
            unique_assays=len(assay_ids),
            unique_batches=len(batch_ids),
            low_z_prime_assays=tuple(low_z),
            mean_z_prime=mean_z,
        )

    def rank(
        self,
        strategy: str = "ucb",
        batch_size: int = 3,
        advance_round: bool = True,
    ) -> LoopRoundReport:
        """Rank all candidates and recommend the next untested wet-lab batch."""
        if strategy not in self.VALID_STRATEGIES:
            raise ValueError(f"Unsupported strategy '{strategy}'. Choose from {self.VALID_STRATEGIES}")
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        if not self._candidates:
            raise ValueError("No candidates registered")

        if advance_round:
            self._round_index += 1

        hit_summary, effective_beta = self._compute_hit_rate_feedback()
        provenance_audit = self._audit_provenance()
        z_crit = _STD_NORMAL.inv_cdf(0.5 + self.confidence_level / 2.0)

        grouped_obs: dict[str, list[AssayMeasurement]] = {cid: [] for cid in self._candidates}
        for obs in self._measurements:
            grouped_obs[obs.candidate_id].append(obs)

        scored: list[tuple[float, str, dict[str, Any]]] = []
        for cid, prior in self._candidates.items():
            obs_list = grouped_obs[cid]
            post_mean, post_std, eff_weight = compute_posterior(prior, obs_list)
            ci_low = post_mean - z_crit * post_std
            ci_high = post_mean + z_crit * post_std
            hit_prob = probability_of_hit(post_mean, post_std, self.hit_threshold)

            if strategy == "ucb":
                raw_score = post_mean + effective_beta * post_std
            elif strategy == "ei":
                raw_score = expected_improvement(post_mean, post_std, self.hit_threshold)
            else:
                raw_score = hit_prob

            acq_score = raw_score / prior.cost_units if self.cost_aware else raw_score

            if not obs_list:
                status = "untested"
            elif any(o.is_hit for o in obs_list):
                status = "confirmed_hit"
            else:
                status = "tested_miss"

            provenance_ids = tuple(sorted({o.provenance.assay_id for o in obs_list}))
            scored.append(
                (
                    acq_score,
                    cid,
                    {
                        "candidate_id": cid,
                        "posterior_mean": post_mean,
                        "posterior_std": post_std,
                        "ci_low": ci_low,
                        "ci_high": ci_high,
                        "confidence_level": self.confidence_level,
                        "hit_probability": hit_prob,
                        "acquisition_score": acq_score,
                        "cost_units": prior.cost_units,
                        "observation_count": len(obs_list),
                        "effective_provenance_weight": eff_weight,
                        "provenance_ids": provenance_ids,
                        "status": status,
                    },
                )
            )

        # Deterministic sort: highest acquisition score first, tie-break by candidate_id ascending.
        scored.sort(key=lambda item: (-round(item[0], 12), item[1]))

        ranked = tuple(
            RankedCandidate(rank=idx, **payload)
            for idx, (_, _, payload) in enumerate(scored, start=1)
        )
        recommended = tuple(
            c.candidate_id for c in ranked if c.status == "untested"
        )[:batch_size]

        return LoopRoundReport(
            round_index=self._round_index,
            strategy=strategy,
            hit_threshold=self.hit_threshold,
            effective_beta=effective_beta,
            hit_rate_summary=hit_summary,
            provenance_audit=provenance_audit,
            ranked_candidates=ranked,
            recommended_batch=recommended,
        )


def build_demo_loop() -> AssayLoopRanker:
    """Create a deterministic demonstration lab-in-the-loop scenario."""
    ranker = AssayLoopRanker(
        hit_threshold=7.0,
        target_hit_rate=0.40,
        base_beta=1.5,
        confidence_level=0.95,
        cost_aware=True,
    )
    ranker.register_candidates(
        [
            CandidatePrior("CMPD-101", predicted_mean=7.4, predicted_std=0.6, cost_units=1.0),
            CandidatePrior("CMPD-102", predicted_mean=6.9, predicted_std=1.1, cost_units=1.0),
            CandidatePrior("CMPD-103", predicted_mean=7.6, predicted_std=0.8, cost_units=1.5),
            CandidatePrior("CMPD-104", predicted_mean=6.5, predicted_std=0.5, cost_units=0.8),
            CandidatePrior("CMPD-105", predicted_mean=7.1, predicted_std=0.9, cost_units=1.0),
        ]
    )

    high_quality_assay = AssayProvenance(
        assay_id="ASSAY-SPR-01",
        protocol_version="v2.3",
        instrument_id="BIACORE-8K-02",
        operator="lab-auto-1",
        batch_id="BATCH-2026-W11",
        control_z_prime=0.78,
        timestamp_iso="2026-03-14T10:15:00Z",
        replicate_count=3,
    )
    marginal_assay = AssayProvenance(
        assay_id="ASSAY-FRET-04",
        protocol_version="v1.1",
        instrument_id="PHERASTAR-01",
        operator="lab-tech-4",
        batch_id="BATCH-2026-W11",
        control_z_prime=0.25,
        timestamp_iso="2026-03-14T14:30:00Z",
        replicate_count=1,
    )

    ranker.record_measurements(
        [
            AssayMeasurement(
                candidate_id="CMPD-101",
                measured_activity=7.85,
                measurement_std=0.20,
                is_hit=True,
                provenance=high_quality_assay,
            ),
            AssayMeasurement(
                candidate_id="CMPD-104",
                measured_activity=5.90,
                measurement_std=0.35,
                is_hit=False,
                provenance=marginal_assay,
            ),
        ]
    )
    return ranker
