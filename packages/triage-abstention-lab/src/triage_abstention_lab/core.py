"""Core selective-prediction and abstention threshold optimization algorithms."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
import random
from statistics import NormalDist
from typing import Any, Literal, Sequence


@dataclass(frozen=True)
class TriageCase:
    """A single scored case used to calibrate or evaluate an abstention policy."""

    case_id: str
    score: float
    label: int
    fn_weight: float = 1.0
    fp_weight: float = 1.0

    def __post_init__(self) -> None:
        if not self.case_id or not self.case_id.strip():
            raise ValueError("case_id must be a non-empty string.")
        if not math.isfinite(self.score) or not (0.0 <= self.score <= 1.0):
            raise ValueError(f"score must be finite and in [0.0, 1.0], got {self.score!r}.")
        if self.label not in (0, 1):
            raise ValueError(f"label must be 0 or 1, got {self.label!r}.")
        if not math.isfinite(self.fn_weight) or self.fn_weight <= 0.0:
            raise ValueError(f"fn_weight must be positive and finite, got {self.fn_weight!r}.")
        if not math.isfinite(self.fp_weight) or self.fp_weight <= 0.0:
            raise ValueError(f"fp_weight must be positive and finite, got {self.fp_weight!r}.")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AbstentionCostConfig:
    """Relative costs for false negatives, false positives, and human review (abstention)."""

    fn_cost: float = 10.0
    fp_cost: float = 1.5
    abstention_cost: float = 1.0

    def __post_init__(self) -> None:
        for field_name in ("fn_cost", "fp_cost", "abstention_cost"):
            value = getattr(self, field_name)
            if not math.isfinite(value) or value < 0.0:
                raise ValueError(f"{field_name} must be finite and >= 0.0, got {value!r}.")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PolicyMetrics:
    """Evaluation summary of a dual-threshold selective-prediction policy."""

    low_threshold: float
    high_threshold: float
    total_cases: int
    auto_negative: int
    auto_positive: int
    abstained: int
    tp: int
    fp: int
    tn: int
    fn: int
    abstained_positives: int
    abstained_negatives: int
    coverage: float
    abstention_rate: float
    missed_positive_rate: float
    missed_positive_upper_bound: float
    negative_omission_rate: float
    selective_fp_rate: float
    selective_accuracy: float
    expected_cost: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class OptimizationResult:
    """Result of optimizing dual abstention thresholds under risk and coverage constraints."""

    feasible: bool
    objective: str
    constraints: dict[str, Any]
    best_policy: PolicyMetrics | None
    baseline_no_abstention: PolicyMetrics
    pareto_frontier: tuple[PolicyMetrics, ...]
    aurc: float
    evaluated_candidates: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "feasible": self.feasible,
            "objective": self.objective,
            "constraints": dict(self.constraints),
            "best_policy": self.best_policy.to_dict() if self.best_policy is not None else None,
            "baseline_no_abstention": self.baseline_no_abstention.to_dict(),
            "pareto_frontier": [item.to_dict() for item in self.pareto_frontier],
            "aurc": self.aurc,
            "evaluated_candidates": self.evaluated_candidates,
        }


def wilson_upper_bound(successes: int, trials: int, confidence: float = 0.95) -> float:
    """Compute the one-sided Wilson score upper confidence bound for a binomial proportion."""
    if trials < 0 or successes < 0 or successes > trials:
        raise ValueError(
            f"Invalid binomial counts: successes={successes}, trials={trials}."
        )
    if not (0.5 <= confidence < 1.0):
        raise ValueError(f"confidence must be in [0.5, 1.0), got {confidence!r}.")
    if trials == 0:
        return 1.0
    if successes == trials:
        return 1.0

    # One-sided upper bound at confidence level (1 - alpha) uses z = Phi^{-1}(confidence).
    z = NormalDist().inv_cdf(confidence)
    z2 = z * z
    p_hat = successes / trials
    denom = 1.0 + z2 / trials
    center = p_hat + z2 / (2.0 * trials)
    margin = z * math.sqrt((p_hat * (1.0 - p_hat) + z2 / (4.0 * trials)) / trials)
    return min(1.0, (center + margin) / denom)


def _validate_cases(cases: Sequence[TriageCase]) -> None:
    if not cases:
        raise ValueError("cases must contain at least one TriageCase.")


def _validate_thresholds(low_threshold: float, high_threshold: float) -> None:
    if not math.isfinite(low_threshold) or not math.isfinite(high_threshold):
        raise ValueError("Thresholds must be finite numbers.")
    if low_threshold < 0.0 or high_threshold < 0.0:
        raise ValueError("Thresholds must be >= 0.0.")
    if low_threshold > high_threshold:
        raise ValueError(
            f"low_threshold ({low_threshold}) must be <= high_threshold ({high_threshold})."
        )


def _build_metrics(
    *,
    low_threshold: float,
    high_threshold: float,
    total_cases: int,
    total_positives: int,
    total_negatives: int,
    tp: int,
    fp: int,
    tn: int,
    fn: int,
    weighted_fn: float,
    weighted_fp: float,
    cost_config: AbstentionCostConfig,
    confidence: float,
) -> PolicyMetrics:
    auto_negative = tn + fn
    auto_positive = tp + fp
    decided = auto_negative + auto_positive
    abstained = total_cases - decided
    abstained_positives = total_positives - (tp + fn)
    abstained_negatives = total_negatives - (tn + fp)

    coverage = decided / total_cases
    abstention_rate = abstained / total_cases
    missed_positive_rate = (fn / total_positives) if total_positives > 0 else 0.0
    missed_positive_upper_bound = (
        wilson_upper_bound(fn, total_positives, confidence=confidence)
        if total_positives > 0
        else 0.0
    )
    negative_omission_rate = (fn / auto_negative) if auto_negative > 0 else 0.0
    selective_fp_rate = (fp / total_negatives) if total_negatives > 0 else 0.0
    selective_accuracy = ((tp + tn) / decided) if decided > 0 else 1.0
    expected_cost = (
        weighted_fn * cost_config.fn_cost
        + weighted_fp * cost_config.fp_cost
        + abstained * cost_config.abstention_cost
    ) / total_cases

    return PolicyMetrics(
        low_threshold=round(low_threshold, 6),
        high_threshold=round(high_threshold, 6),
        total_cases=total_cases,
        auto_negative=auto_negative,
        auto_positive=auto_positive,
        abstained=abstained,
        tp=tp,
        fp=fp,
        tn=tn,
        fn=fn,
        abstained_positives=abstained_positives,
        abstained_negatives=abstained_negatives,
        coverage=round(coverage, 6),
        abstention_rate=round(abstention_rate, 6),
        missed_positive_rate=round(missed_positive_rate, 6),
        missed_positive_upper_bound=round(missed_positive_upper_bound, 6),
        negative_omission_rate=round(negative_omission_rate, 6),
        selective_fp_rate=round(selective_fp_rate, 6),
        selective_accuracy=round(selective_accuracy, 6),
        expected_cost=round(expected_cost, 6),
    )


def evaluate_policy(
    cases: Sequence[TriageCase],
    low_threshold: float,
    high_threshold: float,
    cost_config: AbstentionCostConfig | None = None,
    confidence: float = 0.95,
) -> PolicyMetrics:
    """Evaluate a dual-threshold abstention policy on a set of triage cases.

    Decision rule:
    - score < low_threshold: auto-clear as negative (0)
    - score >= high_threshold: auto-escalate as positive (1)
    - low_threshold <= score < high_threshold: abstain (defer to human review)
    """
    _validate_cases(cases)
    _validate_thresholds(low_threshold, high_threshold)
    cfg = cost_config or AbstentionCostConfig()

    tp = fp = tn = fn = 0
    total_positives = 0
    total_negatives = 0
    weighted_fn = 0.0
    weighted_fp = 0.0

    for case in cases:
        if case.label == 1:
            total_positives += 1
        else:
            total_negatives += 1

        if case.score < low_threshold:
            if case.label == 1:
                fn += 1
                weighted_fn += case.fn_weight
            else:
                tn += 1
        elif case.score >= high_threshold:
            if case.label == 1:
                tp += 1
            else:
                fp += 1
                weighted_fp += case.fp_weight

    return _build_metrics(
        low_threshold=low_threshold,
        high_threshold=high_threshold,
        total_cases=len(cases),
        total_positives=total_positives,
        total_negatives=total_negatives,
        tp=tp,
        fp=fp,
        tn=tn,
        fn=fn,
        weighted_fn=weighted_fn,
        weighted_fp=weighted_fp,
        cost_config=cfg,
        confidence=confidence,
    )


def _group_sorted_scores(cases: Sequence[TriageCase]) -> tuple[
    list[float],
    list[int],
    list[int],
    list[float],
    list[float],
]:
    """Group cases by unique ascending score and build prefix sums for O(1) range queries."""
    sorted_cases = sorted(cases, key=lambda c: c.score)
    unique_scores: list[float] = []
    # Prefix sums at index k cover all groups strictly below group k (indices 0..k-1).
    prefix_pos: list[int] = [0]
    prefix_neg: list[int] = [0]
    prefix_fn_w: list[float] = [0.0]
    prefix_fp_w: list[float] = [0.0]

    idx = 0
    n = len(sorted_cases)
    while idx < n:
        score = sorted_cases[idx].score
        g_pos = 0
        g_neg = 0
        g_fn_w = 0.0
        g_fp_w = 0.0
        while idx < n and sorted_cases[idx].score == score:
            case = sorted_cases[idx]
            if case.label == 1:
                g_pos += 1
                g_fn_w += case.fn_weight
            else:
                g_neg += 1
                g_fp_w += case.fp_weight
            idx += 1
        unique_scores.append(score)
        prefix_pos.append(prefix_pos[-1] + g_pos)
        prefix_neg.append(prefix_neg[-1] + g_neg)
        prefix_fn_w.append(prefix_fn_w[-1] + g_fn_w)
        prefix_fp_w.append(prefix_fp_w[-1] + g_fp_w)

    return unique_scores, prefix_pos, prefix_neg, prefix_fn_w, prefix_fp_w


def _enumerate_candidate_policies(
    cases: Sequence[TriageCase],
    cost_config: AbstentionCostConfig,
    confidence: float,
) -> list[PolicyMetrics]:
    """Evaluate all exact decision-boundary pairs using prefix sums in O(U^2) time."""
    unique_scores, p_pos, p_neg, p_fn_w, p_fp_w = _group_sorted_scores(cases)
    num_groups = len(unique_scores)
    total_cases = len(cases)
    total_pos = p_pos[-1]
    total_neg = p_neg[-1]
    total_fp_w = p_fp_w[-1]

    # Cutpoint index k in 0..num_groups represents threshold t_k:
    # - For k == 0: t_0 = 0.0 (no cases have score < 0.0; all cases have score >= 0.0)
    # - For 0 < k < num_groups: t_k = unique_scores[k] (groups 0..k-1 have score < t_k;
    #   groups k..num_groups-1 have score >= t_k)
    # - For k == num_groups: t_num_groups = min(1.0, unique_scores[-1] + 1e-6) if
    #   unique_scores[-1] < 1.0 else 1.000001 (all cases have score < t_k; none >= t_k)
    cutpoints: list[float] = [0.0]
    for k in range(1, num_groups):
        cutpoints.append(unique_scores[k])
    top_cut = min(1.0, unique_scores[-1] + 1e-6) if unique_scores[-1] < 1.0 else 1.000001
    cutpoints.append(top_cut)

    # Note: if unique_scores[0] > 0.0, index 0 has threshold 0.0 where score < 0.0 is empty
    # and score >= 0.0 covers all groups. If unique_scores[0] == 0.0, score < 0.0 is still
    # empty and score >= 0.0 covers all groups. So index k always maps cleanly to prefix[k]!
    policies: list[PolicyMetrics] = []
    for low_idx in range(num_groups + 1):
        low_t = cutpoints[low_idx]
        fn = p_pos[low_idx]
        tn = p_neg[low_idx]
        weighted_fn = p_fn_w[low_idx]

        for high_idx in range(low_idx, num_groups + 1):
            high_t = cutpoints[high_idx]
            tp = total_pos - p_pos[high_idx]
            fp = total_neg - p_neg[high_idx]
            weighted_fp = total_fp_w - p_fp_w[high_idx]

            policies.append(
                _build_metrics(
                    low_threshold=low_t,
                    high_threshold=high_t,
                    total_cases=total_cases,
                    total_positives=total_pos,
                    total_negatives=total_neg,
                    tp=tp,
                    fp=fp,
                    tn=tn,
                    fn=fn,
                    weighted_fn=weighted_fn,
                    weighted_fp=weighted_fp,
                    cost_config=cost_config,
                    confidence=confidence,
                )
            )
    return policies


def risk_coverage_frontier(
    cases: Sequence[TriageCase],
    cost_config: AbstentionCostConfig | None = None,
    confidence: float = 0.95,
) -> list[PolicyMetrics]:
    """Compute the Pareto frontier trading coverage against selective error risk.

    Selective risk is defined as `1.0 - selective_accuracy` (error rate on auto-decided
    cases, with risk 0.0 at zero coverage). Returns policies ordered by ascending coverage,
    retaining non-dominated operating points where lowering coverage strictly reduces
    selective risk (or reduces missed-positive rate / expected cost at equal risk).
    """
    _validate_cases(cases)
    cfg = cost_config or AbstentionCostConfig()
    candidates = _enumerate_candidate_policies(cases, cfg, confidence)

    def _selective_risk(policy: PolicyMetrics) -> float:
        return round(1.0 - policy.selective_accuracy, 6)

    # Group by coverage and keep the lowest-risk policy at each achievable coverage level.
    best_by_coverage: dict[float, PolicyMetrics] = {}
    for policy in candidates:
        existing = best_by_coverage.get(policy.coverage)
        if existing is None or (
            _selective_risk(policy),
            policy.missed_positive_rate,
            policy.expected_cost,
        ) < (
            _selective_risk(existing),
            existing.missed_positive_rate,
            existing.expected_cost,
        ):
            best_by_coverage[policy.coverage] = policy

    # Sweep from highest coverage down to lowest coverage to retain non-dominated points.
    sorted_desc = sorted(best_by_coverage.values(), key=lambda m: m.coverage, reverse=True)
    frontier_desc: list[PolicyMetrics] = []
    min_risk_so_far = float("inf")
    min_fn_at_min_risk = float("inf")

    for policy in sorted_desc:
        risk = _selective_risk(policy)
        if risk < min_risk_so_far or (
            risk == min_risk_so_far and policy.missed_positive_rate < min_fn_at_min_risk
        ):
            frontier_desc.append(policy)
            min_risk_so_far = risk
            min_fn_at_min_risk = policy.missed_positive_rate

    frontier_desc.reverse()
    return frontier_desc


def compute_aurc(frontier: Sequence[PolicyMetrics]) -> float:
    """Compute Area Under the Risk-Coverage curve (selective error risk vs coverage)."""
    if not frontier:
        return 0.0
    ordered = sorted(frontier, key=lambda m: m.coverage)
    if len(ordered) == 1:
        risk = 1.0 - ordered[0].selective_accuracy
        return round(risk * ordered[0].coverage, 6)

    area = 0.0
    for prev, curr in zip(ordered, ordered[1:]):
        dc = curr.coverage - prev.coverage
        if dc > 0.0:
            prev_risk = 1.0 - prev.selective_accuracy
            curr_risk = 1.0 - curr.selective_accuracy
            area += 0.5 * (prev_risk + curr_risk) * dc
    return round(area, 6)


def optimize_thresholds(
    cases: Sequence[TriageCase],
    *,
    max_missed_positive_rate: float = 0.05,
    max_fp_rate: float | None = None,
    min_coverage: float = 0.0,
    objective: Literal["max_coverage", "min_cost"] = "max_coverage",
    cost_config: AbstentionCostConfig | None = None,
    confidence: float = 0.95,
    use_upper_bound: bool = False,
) -> OptimizationResult:
    """Find the optimal dual abstention thresholds subject to false-negative and coverage limits.

    Parameters
    ----------
    cases:
        Scored ground-truth triage cases.
    max_missed_positive_rate:
        Maximum allowed fraction of true positives auto-cleared as negative.
    max_fp_rate:
        Optional maximum allowed false-positive rate among true negatives.
    min_coverage:
        Minimum required fraction of cases handled automatically (without abstention).
    objective:
        "max_coverage" maximizes automated coverage (tie-breaking by lower expected cost),
        while "min_cost" minimizes expected cost (tie-breaking by higher coverage).
    cost_config:
        Cost weights for false negatives, false positives, and abstentions.
    confidence:
        Confidence level for the Wilson upper bound on missed-positive rate.
    use_upper_bound:
        If True, enforce `missed_positive_upper_bound <= max_missed_positive_rate` instead
        of the empirical point estimate.
    """
    _validate_cases(cases)
    if not (0.0 <= max_missed_positive_rate <= 1.0):
        raise ValueError("max_missed_positive_rate must be in [0.0, 1.0].")
    if max_fp_rate is not None and not (0.0 <= max_fp_rate <= 1.0):
        raise ValueError("max_fp_rate must be in [0.0, 1.0] when provided.")
    if not (0.0 <= min_coverage <= 1.0):
        raise ValueError("min_coverage must be in [0.0, 1.0].")
    if objective not in ("max_coverage", "min_cost"):
        raise ValueError(f"Unsupported objective: {objective!r}.")

    cfg = cost_config or AbstentionCostConfig()
    candidates = _enumerate_candidate_policies(cases, cfg, confidence)

    # Best no-abstention baseline (low_threshold == high_threshold, coverage == 1.0).
    no_abstention = [p for p in candidates if p.abstained == 0]
    baseline = min(
        no_abstention,
        key=lambda m: (
            m.expected_cost,
            m.missed_positive_rate,
            m.selective_fp_rate,
        ),
    )

    feasible_policies: list[PolicyMetrics] = []
    for policy in candidates:
        fn_metric = (
            policy.missed_positive_upper_bound
            if use_upper_bound
            else policy.missed_positive_rate
        )
        if fn_metric > max_missed_positive_rate:
            continue
        if max_fp_rate is not None and policy.selective_fp_rate > max_fp_rate:
            continue
        if policy.coverage < min_coverage:
            continue
        feasible_policies.append(policy)

    best_policy: PolicyMetrics | None = None
    if feasible_policies:
        if objective == "max_coverage":
            best_policy = min(
                feasible_policies,
                key=lambda m: (
                    -m.coverage,
                    m.expected_cost,
                    m.missed_positive_rate,
                    m.selective_fp_rate,
                ),
            )
        else:
            best_policy = min(
                feasible_policies,
                key=lambda m: (
                    m.expected_cost,
                    -m.coverage,
                    m.missed_positive_rate,
                    m.selective_fp_rate,
                ),
            )

    frontier = risk_coverage_frontier(cases, cost_config=cfg, confidence=confidence)
    aurc = compute_aurc(frontier)

    return OptimizationResult(
        feasible=best_policy is not None,
        objective=objective,
        constraints={
            "max_missed_positive_rate": max_missed_positive_rate,
            "max_fp_rate": max_fp_rate,
            "min_coverage": min_coverage,
            "confidence": confidence,
            "use_upper_bound": use_upper_bound,
        },
        best_policy=best_policy,
        baseline_no_abstention=baseline,
        pareto_frontier=tuple(frontier),
        aurc=aurc,
        evaluated_candidates=len(candidates),
    )


def generate_demo_dataset(seed: int = 42, n_cases: int = 160) -> list[TriageCase]:
    """Generate a deterministic synthetic triage dataset with an ambiguous middle band."""
    if n_cases < 10:
        raise ValueError("n_cases must be at least 10.")

    rng = random.Random(seed)
    cases: list[TriageCase] = []
    for idx in range(n_cases):
        # 25% prevalence of critical positives.
        is_positive = rng.random() < 0.25
        if is_positive:
            # Mostly high scores, with some ambiguous mid-range cases.
            raw = rng.gauss(0.76, 0.18)
        else:
            # Mostly low scores, with some ambiguous mid-range cases.
            raw = rng.gauss(0.26, 0.18)
        score = round(min(1.0, max(0.0, raw)), 4)
        cases.append(
            TriageCase(
                case_id=f"case-{idx + 1:04d}",
                score=score,
                label=1 if is_positive else 0,
            )
        )
    return cases
