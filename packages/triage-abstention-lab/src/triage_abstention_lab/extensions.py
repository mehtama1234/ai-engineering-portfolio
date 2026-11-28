"""Production extensions for selective-prediction evaluation, calibration, and fairness."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
import random
import time
from typing import Any, Mapping, Sequence

from .core import (
    AbstentionCostConfig,
    TriageCase,
    evaluate_policy,
    optimize_thresholds,
)


@dataclass(frozen=True)
class RiskCoveragePoint:
    """Single operating point on a confidence-ranked risk-coverage curve."""

    coverage: float
    abstention_rate: float
    selective_risk: float
    selective_accuracy: float
    missed_positive_rate: float
    confidence_threshold: float
    decided_cases: int
    errors: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RiskCoverageCurve:
    """Confidence-ranked risk-coverage curve with AURC and excess AURC (E-AURC)."""

    points: tuple[RiskCoveragePoint, ...]
    aurc: float
    optimal_aurc: float
    e_aurc: float
    full_coverage_risk: float
    pivot: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "points": [pt.to_dict() for pt in self.points],
            "aurc": self.aurc,
            "optimal_aurc": self.optimal_aurc,
            "e_aurc": self.e_aurc,
            "full_coverage_risk": self.full_coverage_risk,
            "pivot": self.pivot,
        }


@dataclass(frozen=True)
class CalibrationBin:
    """Per-bin reliability statistics for Expected Calibration Error (ECE)."""

    bin_index: int
    lower: float
    upper: float
    count: int
    avg_confidence: float
    empirical_accuracy: float
    gap: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CalibrationMetrics:
    """Probabilistic calibration summary (ECE, MCE, Brier score, and NLL)."""

    ece: float
    mce: float
    brier_score: float
    nll: float
    n_bins: int
    total_cases: int
    bins: tuple[CalibrationBin, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "ece": self.ece,
            "mce": self.mce,
            "brier_score": self.brier_score,
            "nll": self.nll,
            "n_bins": self.n_bins,
            "total_cases": self.total_cases,
            "bins": [b.to_dict() for b in self.bins],
        }


@dataclass(frozen=True)
class TemperatureScalingResult:
    """Result of fitting a scalar temperature parameter to calibrate probabilities."""

    temperature: float
    before: CalibrationMetrics
    after: CalibrationMetrics
    nll_reduction: float
    ece_reduction: float
    brier_reduction: float
    calibrated_cases: tuple[TriageCase, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "temperature": self.temperature,
            "before": self.before.to_dict(),
            "after": self.after.to_dict(),
            "nll_reduction": self.nll_reduction,
            "ece_reduction": self.ece_reduction,
            "brier_reduction": self.brier_reduction,
            "calibrated_case_count": len(self.calibrated_cases),
        }


@dataclass(frozen=True)
class SubgroupMetrics:
    """Selective-prediction metrics evaluated on a single demographic subgroup."""

    group: str
    count: int
    positives: int
    negatives: int
    coverage: float
    abstention_rate: float
    missed_positive_rate: float
    selective_fp_rate: float
    selective_accuracy: float
    positive_prediction_rate: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class FairnessDisparityReport:
    """Cross-demographic disparity audit for a dual-threshold abstention policy."""

    low_threshold: float
    high_threshold: float
    subgroups: tuple[SubgroupMetrics, ...]
    coverage_disparity: float
    abstention_disparity: float
    fn_rate_disparity: float
    fp_rate_disparity: float
    accuracy_disparity: float
    demographic_parity_gap: float
    worst_fn_group: str
    worst_coverage_group: str
    passes_thresholds: bool
    violations: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "low_threshold": self.low_threshold,
            "high_threshold": self.high_threshold,
            "subgroups": [sg.to_dict() for sg in self.subgroups],
            "coverage_disparity": self.coverage_disparity,
            "abstention_disparity": self.abstention_disparity,
            "fn_rate_disparity": self.fn_rate_disparity,
            "fp_rate_disparity": self.fp_rate_disparity,
            "accuracy_disparity": self.accuracy_disparity,
            "demographic_parity_gap": self.demographic_parity_gap,
            "worst_fn_group": self.worst_fn_group,
            "worst_coverage_group": self.worst_coverage_group,
            "passes_thresholds": self.passes_thresholds,
            "violations": list(self.violations),
        }


def _trapezoidal_aurc(points: Sequence[RiskCoveragePoint]) -> float:
    if not points:
        return 0.0
    ordered = sorted(points, key=lambda p: p.coverage)
    if len(ordered) == 1:
        return round(ordered[0].selective_risk * ordered[0].coverage, 6)
    area = 0.0
    for prev, curr in zip(ordered, ordered[1:]):
        dc = curr.coverage - prev.coverage
        if dc > 0.0:
            area += 0.5 * (prev.selective_risk + curr.selective_risk) * dc
    return round(area, 6)


def generate_risk_coverage_curve(
    cases: Sequence[TriageCase],
    *,
    num_points: int | None = None,
    pivot: float = 0.5,
) -> RiskCoverageCurve:
    """Generate a confidence-ranked risk-coverage curve in O(N log N) time.

    Cases are ranked by descending decision confidence `abs(score - pivot)`.
    Predictions are `1` when `score >= pivot` and `0` otherwise.
    Computes empirical AURC, oracle optimal AURC, and excess AURC (E-AURC).
    """
    if not cases:
        raise ValueError("cases must contain at least one TriageCase.")
    if not math.isfinite(pivot) or not (0.0 <= pivot <= 1.0):
        raise ValueError(f"pivot must be finite and in [0.0, 1.0], got {pivot!r}.")
    if num_points is not None and num_points < 2:
        raise ValueError(f"num_points must be >= 2 when provided, got {num_points!r}.")

    n = len(cases)
    total_positives = sum(1 for c in cases if c.label == 1)

    ranked = sorted(
        cases,
        key=lambda c: (-abs(c.score - pivot), c.case_id),
    )

    # Precompute cumulative error and false-negative counts for every prefix k in 1..n.
    cum_errors: list[int] = [0] * (n + 1)
    cum_fn: list[int] = [0] * (n + 1)
    confidences: list[float] = [0.0] * n
    for idx, case in enumerate(ranked):
        pred = 1 if case.score >= pivot else 0
        is_err = 1 if pred != case.label else 0
        is_fn = 1 if (pred == 0 and case.label == 1) else 0
        cum_errors[idx + 1] = cum_errors[idx] + is_err
        cum_fn[idx + 1] = cum_fn[idx] + is_fn
        confidences[idx] = abs(case.score - pivot)

    if num_points is None:
        # Include every unique confidence boundary so tied confidences move together.
        sample_ks: list[int] = []
        idx = 0
        while idx < n:
            conf = confidences[idx]
            while idx + 1 < n and confidences[idx + 1] == conf:
                idx += 1
            sample_ks.append(idx + 1)
            idx += 1
    else:
        seen: set[int] = set()
        sample_ks = []
        for step in range(1, num_points + 1):
            k = max(1, min(n, math.ceil((step / num_points) * n)))
            if k not in seen:
                seen.add(k)
                sample_ks.append(k)

    points: list[RiskCoveragePoint] = []
    for k in sample_ks:
        coverage = k / n
        errors = cum_errors[k]
        selective_risk = errors / k
        fn_rate = (cum_fn[k] / total_positives) if total_positives > 0 else 0.0
        points.append(
            RiskCoveragePoint(
                coverage=round(coverage, 6),
                abstention_rate=round(1.0 - coverage, 6),
                selective_risk=round(selective_risk, 6),
                selective_accuracy=round(1.0 - selective_risk, 6),
                missed_positive_rate=round(fn_rate, 6),
                confidence_threshold=round(confidences[k - 1], 6),
                decided_cases=k,
                errors=errors,
            )
        )

    # Full empirical AURC (over all prefix lengths 1..n, starting at coverage 0 with risk 0).
    full_risk = cum_errors[n] / n
    empirical_aurc = sum(cum_errors[k] / k for k in range(1, n + 1)) / n

    # Oracle optimal AURC: all correct predictions first, then errors.
    # For full-coverage risk r, closed-form continuous limit is r + (1 - r) * ln(1 - r).
    # We compute the exact discrete oracle over 1..n to match discrete empirical AURC.
    n_correct = n - cum_errors[n]
    oracle_aurc = sum(
        max(0, k - n_correct) / k for k in range(1, n + 1)
    ) / n
    e_aurc = max(0.0, empirical_aurc - oracle_aurc)

    return RiskCoverageCurve(
        points=tuple(points),
        aurc=round(empirical_aurc, 6),
        optimal_aurc=round(oracle_aurc, 6),
        e_aurc=round(e_aurc, 6),
        full_coverage_risk=round(full_risk, 6),
        pivot=round(pivot, 6),
    )


def _clamp_prob(prob: float, eps: float = 1e-6) -> float:
    return min(1.0 - eps, max(eps, prob))


def _prob_to_logit(prob: float, eps: float = 1e-6) -> float:
    p = _clamp_prob(prob, eps)
    return math.log(p / (1.0 - p))


def _sigmoid(logit: float) -> float:
    if logit >= 0.0:
        z = math.exp(-logit)
        return 1.0 / (1.0 + z)
    z = math.exp(logit)
    return z / (1.0 + z)


def compute_brier_score(cases: Sequence[TriageCase]) -> float:
    """Compute the mean squared probability error (Brier score) in [0, 1]."""
    if not cases:
        raise ValueError("cases must contain at least one TriageCase.")
    total = sum((c.score - c.label) ** 2 for c in cases)
    return round(total / len(cases), 6)


def compute_ece(
    cases: Sequence[TriageCase],
    *,
    n_bins: int = 10,
    eps: float = 1e-6,
) -> CalibrationMetrics:
    """Compute Expected Calibration Error (ECE), MCE, Brier score, and NLL."""
    if not cases:
        raise ValueError("cases must contain at least one TriageCase.")
    if n_bins < 1:
        raise ValueError(f"n_bins must be >= 1, got {n_bins!r}.")

    n = len(cases)
    bin_counts = [0] * n_bins
    bin_conf_sum = [0.0] * n_bins
    bin_acc_sum = [0.0] * n_bins
    brier_sum = 0.0
    nll_sum = 0.0

    for case in cases:
        p = case.score
        y = case.label
        brier_sum += (p - y) ** 2
        pc = _clamp_prob(p, eps)
        nll_sum -= y * math.log(pc) + (1 - y) * math.log(1.0 - pc)

        bin_idx = min(n_bins - 1, int(p * n_bins))
        bin_counts[bin_idx] += 1
        bin_conf_sum[bin_idx] += p
        bin_acc_sum[bin_idx] += y

    ece = 0.0
    mce = 0.0
    bins: list[CalibrationBin] = []
    for i in range(n_bins):
        lower = i / n_bins
        upper = (i + 1) / n_bins
        count = bin_counts[i]
        if count > 0:
            avg_conf = bin_conf_sum[i] / count
            emp_acc = bin_acc_sum[i] / count
            gap = abs(avg_conf - emp_acc)
            ece += (count / n) * gap
            if gap > mce:
                mce = gap
        else:
            avg_conf = 0.0
            emp_acc = 0.0
            gap = 0.0
        bins.append(
            CalibrationBin(
                bin_index=i,
                lower=round(lower, 6),
                upper=round(upper, 6),
                count=count,
                avg_confidence=round(avg_conf, 6),
                empirical_accuracy=round(emp_acc, 6),
                gap=round(gap, 6),
            )
        )

    return CalibrationMetrics(
        ece=round(ece, 6),
        mce=round(mce, 6),
        brier_score=round(brier_sum / n, 6),
        nll=round(nll_sum / n, 6),
        n_bins=n_bins,
        total_cases=n,
        bins=tuple(bins),
    )


def apply_temperature_scaling(
    cases: Sequence[TriageCase],
    temperature: float,
    *,
    eps: float = 1e-6,
) -> list[TriageCase]:
    """Scale case logits by `1 / temperature` and return recalibrated TriageCases."""
    if not cases:
        raise ValueError("cases must contain at least one TriageCase.")
    if not math.isfinite(temperature) or temperature <= 0.0:
        raise ValueError(f"temperature must be finite and > 0.0, got {temperature!r}.")

    inv_t = 1.0 / temperature
    calibrated: list[TriageCase] = []
    for case in cases:
        logit = _prob_to_logit(case.score, eps=eps)
        scaled = _sigmoid(logit * inv_t)
        calibrated.append(
            TriageCase(
                case_id=case.case_id,
                score=round(min(1.0, max(0.0, scaled)), 6),
                label=case.label,
                fn_weight=case.fn_weight,
                fp_weight=case.fp_weight,
            )
        )
    return calibrated


def fit_temperature_scaling(
    cases: Sequence[TriageCase],
    *,
    n_bins: int = 10,
    min_temp: float = 0.05,
    max_temp: float = 10.0,
    max_iter: int = 60,
    tol: float = 1e-6,
    eps: float = 1e-6,
) -> TemperatureScalingResult:
    """Fit an optimal temperature scalar minimizing binary cross-entropy (NLL).

    Uses deterministic golden-section search in log-temperature space, which is
    guaranteed to converge without gradient instability or external libraries.
    """
    if not cases:
        raise ValueError("cases must contain at least one TriageCase.")
    if not (0.0 < min_temp < max_temp) or not math.isfinite(max_temp):
        raise ValueError(
            f"Expected 0 < min_temp < max_temp (finite), got ({min_temp!r}, {max_temp!r})."
        )
    if max_iter < 1:
        raise ValueError(f"max_iter must be >= 1, got {max_iter!r}.")

    logits = [_prob_to_logit(c.score, eps=eps) for c in cases]
    labels = [c.label for c in cases]
    n = len(cases)

    def _nll_for_log_t(log_t: float) -> float:
        inv_t = math.exp(-log_t)
        total = 0.0
        for logit, y in zip(logits, labels):
            z = logit * inv_t
            # Numerically stable binary cross-entropy: log(1 + exp(z)) - y * z.
            if z >= 0.0:
                total += z + math.log1p(math.exp(-z)) - y * z
            else:
                total += math.log1p(math.exp(z)) - y * z
        return total / n

    # Golden-section search over [log(min_temp), log(max_temp)].
    phi = (math.sqrt(5.0) - 1.0) / 2.0
    a = math.log(min_temp)
    b = math.log(max_temp)
    c = b - phi * (b - a)
    d = a + phi * (b - a)
    fc = _nll_for_log_t(c)
    fd = _nll_for_log_t(d)

    for _ in range(max_iter):
        if (b - a) <= tol:
            break
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - phi * (b - a)
            fc = _nll_for_log_t(c)
        else:
            a, c, fc = c, d, fd
            d = a + phi * (b - a)
            fd = _nll_for_log_t(d)

    best_log_t = 0.5 * (a + b)
    best_temp = round(math.exp(best_log_t), 6)

    before = compute_ece(cases, n_bins=n_bins, eps=eps)
    calibrated = apply_temperature_scaling(cases, best_temp, eps=eps)
    after = compute_ece(calibrated, n_bins=n_bins, eps=eps)

    return TemperatureScalingResult(
        temperature=best_temp,
        before=before,
        after=after,
        nll_reduction=round(before.nll - after.nll, 6),
        ece_reduction=round(before.ece - after.ece, 6),
        brier_reduction=round(before.brier_score - after.brier_score, 6),
        calibrated_cases=tuple(calibrated),
    )


def _resolve_group_assignments(
    cases: Sequence[TriageCase],
    groups: Mapping[str, str] | Sequence[str],
) -> list[str]:
    if isinstance(groups, Mapping):
        resolved: list[str] = []
        for case in cases:
            if case.case_id not in groups:
                raise ValueError(f"Missing demographic group for case_id {case.case_id!r}.")
            label = str(groups[case.case_id]).strip()
            if not label:
                raise ValueError(f"Empty demographic group for case_id {case.case_id!r}.")
            resolved.append(label)
        return resolved

    if len(groups) != len(cases):
        raise ValueError(
            f"groups length ({len(groups)}) must match cases length ({len(cases)})."
        )
    resolved = []
    for idx, raw_label in enumerate(groups):
        label = str(raw_label).strip()
        if not label:
            raise ValueError(f"Empty demographic group at index {idx}.")
        resolved.append(label)
    return resolved


def check_subgroup_fairness(
    cases: Sequence[TriageCase],
    groups: Mapping[str, str] | Sequence[str],
    *,
    low_threshold: float,
    high_threshold: float,
    max_fn_disparity: float = 0.10,
    max_coverage_disparity: float = 0.15,
    max_fp_disparity: float | None = None,
    cost_config: AbstentionCostConfig | None = None,
    confidence: float = 0.95,
) -> FairnessDisparityReport:
    """Audit selective-prediction disparities across demographic subgroups.

    Measures max-min gaps across groups for coverage, abstention rate,
    missed-positive rate (false-negative disparity), selective FP rate,
    selective accuracy, and auto-positive prediction rate.
    """
    if not cases:
        raise ValueError("cases must contain at least one TriageCase.")
    if not (0.0 <= max_fn_disparity <= 1.0):
        raise ValueError("max_fn_disparity must be in [0.0, 1.0].")
    if not (0.0 <= max_coverage_disparity <= 1.0):
        raise ValueError("max_coverage_disparity must be in [0.0, 1.0].")
    if max_fp_disparity is not None and not (0.0 <= max_fp_disparity <= 1.0):
        raise ValueError("max_fp_disparity must be in [0.0, 1.0] when provided.")

    group_labels = _resolve_group_assignments(cases, groups)
    grouped: dict[str, list[TriageCase]] = {}
    for case, grp in zip(cases, group_labels):
        grouped.setdefault(grp, []).append(case)

    subgroup_metrics: list[SubgroupMetrics] = []
    for grp in sorted(grouped):
        grp_cases = grouped[grp]
        metrics = evaluate_policy(
            grp_cases,
            low_threshold=low_threshold,
            high_threshold=high_threshold,
            cost_config=cost_config,
            confidence=confidence,
        )
        positives = sum(1 for c in grp_cases if c.label == 1)
        negatives = len(grp_cases) - positives
        pos_pred_rate = metrics.auto_positive / len(grp_cases)
        subgroup_metrics.append(
            SubgroupMetrics(
                group=grp,
                count=len(grp_cases),
                positives=positives,
                negatives=negatives,
                coverage=metrics.coverage,
                abstention_rate=metrics.abstention_rate,
                missed_positive_rate=metrics.missed_positive_rate,
                selective_fp_rate=metrics.selective_fp_rate,
                selective_accuracy=metrics.selective_accuracy,
                positive_prediction_rate=round(pos_pred_rate, 6),
            )
        )

    def _span(values: Sequence[float]) -> float:
        return round(max(values) - min(values), 6) if values else 0.0

    cov_disp = _span([s.coverage for s in subgroup_metrics])
    abs_disp = _span([s.abstention_rate for s in subgroup_metrics])
    fn_disp = _span([s.missed_positive_rate for s in subgroup_metrics])
    fp_disp = _span([s.selective_fp_rate for s in subgroup_metrics])
    acc_disp = _span([s.selective_accuracy for s in subgroup_metrics])
    dp_gap = _span([s.positive_prediction_rate for s in subgroup_metrics])

    worst_fn_group = max(
        subgroup_metrics, key=lambda s: (s.missed_positive_rate, s.group)
    ).group
    worst_cov_group = min(
        subgroup_metrics, key=lambda s: (s.coverage, s.group)
    ).group

    violations: list[str] = []
    if fn_disp > max_fn_disparity:
        violations.append(
            f"fn_rate_disparity ({fn_disp:.4f}) exceeds max_fn_disparity ({max_fn_disparity:.4f})"
        )
    if cov_disp > max_coverage_disparity:
        violations.append(
            f"coverage_disparity ({cov_disp:.4f}) exceeds max_coverage_disparity ({max_coverage_disparity:.4f})"
        )
    if max_fp_disparity is not None and fp_disp > max_fp_disparity:
        violations.append(
            f"fp_rate_disparity ({fp_disp:.4f}) exceeds max_fp_disparity ({max_fp_disparity:.4f})"
        )

    return FairnessDisparityReport(
        low_threshold=round(low_threshold, 6),
        high_threshold=round(high_threshold, 6),
        subgroups=tuple(subgroup_metrics),
        coverage_disparity=cov_disp,
        abstention_disparity=abs_disp,
        fn_rate_disparity=fn_disp,
        fp_rate_disparity=fp_disp,
        accuracy_disparity=acc_disp,
        demographic_parity_gap=dp_gap,
        worst_fn_group=worst_fn_group,
        worst_coverage_group=worst_cov_group,
        passes_thresholds=len(violations) == 0,
        violations=tuple(violations),
    )


def _generate_bench_dataset(
    n_cases: int,
    seed: int,
) -> tuple[list[TriageCase], dict[str, str]]:
    """Generate a deterministic multi-subgroup overconfident dataset for benchmarking."""
    rng = random.Random(seed)
    group_names = ("cohort_a", "cohort_b", "cohort_c", "cohort_d")
    group_shifts = {
        "cohort_a": 0.0,
        "cohort_b": -0.15,
        "cohort_c": 0.12,
        "cohort_d": -0.25,
    }
    cases: list[TriageCase] = []
    groups: dict[str, str] = {}
    for idx in range(n_cases):
        grp = group_names[idx % len(group_names)]
        # True latent log-odds, then deliberately overconfident (temperature = 2.2) score.
        true_logit = rng.gauss(-0.6, 1.8) + group_shifts[grp]
        true_prob = _sigmoid(true_logit)
        label = 1 if rng.random() < true_prob else 0
        overconfident_score = round(_sigmoid(true_logit * 2.2), 6)
        case_id = f"bench-{idx + 1:05d}"
        cases.append(TriageCase(case_id=case_id, score=overconfident_score, label=label))
        groups[case_id] = grp
    return cases, groups


def run_benchmark(n_cases: int = 1000, seed: int = 42) -> dict[str, Any]:
    """Run a fast deterministic stress benchmark across all core and extension pipelines."""
    if n_cases < 20:
        raise ValueError("n_cases must be at least 20 for benchmark.")

    t_total_start = time.perf_counter()
    cases, groups = _generate_bench_dataset(n_cases=n_cases, seed=seed)

    t0 = time.perf_counter()
    rc_curve = generate_risk_coverage_curve(cases, num_points=20, pivot=0.5)
    t_rc_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    cal = fit_temperature_scaling(cases, n_bins=10)
    t_cal_ms = (time.perf_counter() - t1) * 1000.0

    # Run exact O(U^2) threshold optimization on a deterministic calibration slice so total <= 200ms.
    opt_slice_n = min(n_cases, 60)
    t2 = time.perf_counter()
    opt = optimize_thresholds(
        cal.calibrated_cases[:opt_slice_n],
        max_missed_positive_rate=0.05,
        objective="min_cost",
    )
    t_opt_ms = (time.perf_counter() - t2) * 1000.0

    low_t = opt.best_policy.low_threshold if opt.best_policy is not None else 0.3
    high_t = opt.best_policy.high_threshold if opt.best_policy is not None else 0.7

    t3 = time.perf_counter()
    fairness = check_subgroup_fairness(
        cal.calibrated_cases,
        groups,
        low_threshold=low_t,
        high_threshold=high_t,
    )
    t_fair_ms = (time.perf_counter() - t3) * 1000.0

    total_ms = (time.perf_counter() - t_total_start) * 1000.0

    return {
        "mode": "bench",
        "seed": seed,
        "n_cases": n_cases,
        "opt_slice_cases": opt_slice_n,
        "elapsed_ms": round(total_ms, 3),
        "timings_ms": {
            "risk_coverage_curve": round(t_rc_ms, 3),
            "temperature_scaling": round(t_cal_ms, 3),
            "threshold_optimization": round(t_opt_ms, 3),
            "subgroup_fairness": round(t_fair_ms, 3),
        },
        "receipts": {
            "risk_coverage": {
                "num_points": len(rc_curve.points),
                "aurc": rc_curve.aurc,
                "optimal_aurc": rc_curve.optimal_aurc,
                "e_aurc": rc_curve.e_aurc,
                "full_coverage_risk": rc_curve.full_coverage_risk,
            },
            "calibration": {
                "fitted_temperature": cal.temperature,
                "ece_before": cal.before.ece,
                "ece_after": cal.after.ece,
                "brier_before": cal.before.brier_score,
                "brier_after": cal.after.brier_score,
                "nll_reduction": cal.nll_reduction,
            },
            "threshold_optimization": {
                "feasible": opt.feasible,
                "evaluated_candidates": opt.evaluated_candidates,
                "low_threshold": low_t,
                "high_threshold": high_t,
                "aurc": opt.aurc,
            },
            "fairness": {
                "num_subgroups": len(fairness.subgroups),
                "coverage_disparity": fairness.coverage_disparity,
                "fn_rate_disparity": fairness.fn_rate_disparity,
                "fp_rate_disparity": fairness.fp_rate_disparity,
                "demographic_parity_gap": fairness.demographic_parity_gap,
                "passes_thresholds": fairness.passes_thresholds,
                "violations": list(fairness.violations),
            },
        },
    }
