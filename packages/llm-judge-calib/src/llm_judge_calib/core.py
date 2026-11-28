"""Core calibration metrics, bias diagnostics, anchor drift, and monotonic recalibration."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass, field
import math
from typing import Any, Sequence


@dataclass(frozen=True)
class RubricJudgment:
    """A paired human and automated judge score on an ordinal rubric."""

    item_id: str
    human_score: int
    judge_score: int
    group: str = "default"
    response_length: int | None = None
    position: str | None = None
    is_anchor: bool = False
    expected_anchor_score: int | None = None


@dataclass(frozen=True)
class CalibrationConfig:
    """Thresholds and rubric bounds for judge calibration checks."""

    scale_min: int = 1
    scale_max: int = 5
    min_kappa: float = 0.60
    min_weighted_kappa: float = 0.70
    max_mean_bias: float = 0.25
    max_group_bias_gap: float = 0.30
    max_verbosity_corr: float = 0.25
    max_anchor_drift: float = 0.20


@dataclass(frozen=True)
class AgreementMetrics:
    """Inter-rater agreement statistics between human and judge scores."""

    exact_agreement: float
    adjacent_agreement: float
    cohen_kappa: float
    quadratic_weighted_kappa: float
    confusion_matrix: dict[str, dict[str, int]]


@dataclass(frozen=True)
class BiasReport:
    """Systematic error and subgroup/verbosity/position bias diagnostics."""

    mean_bias: float
    mae: float
    group_bias: dict[str, float]
    max_group_bias_gap: float
    verbosity_correlation: float | None
    position_bias: dict[str, float]
    flags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class AnchorDriftReport:
    """Drift measurements on golden anchor items."""

    anchor_count: int
    anchor_exact_match: float
    anchor_mean_shift: float
    anchor_mae: float
    drifted_item_ids: list[str]
    baseline_shift_delta: float | None
    drifted: bool


@dataclass(frozen=True)
class CalibrationReport:
    """Full calibration report with pass/fail gate and monotonic recalibration map."""

    n_items: int
    scale: tuple[int, int]
    agreement: AgreementMetrics
    bias: BiasReport
    anchor_drift: AnchorDriftReport
    recommended_mapping: dict[str, int]
    post_mapping_qwk: float
    passed: bool
    failures: list[str]

    def to_dict(self) -> dict[str, Any]:
        """Return a deterministic JSON-serializable dictionary."""
        data = asdict(self)
        data["scale"] = list(self.scale)
        return data


def _round(value: float, digits: int = 4) -> float:
    return round(float(value), digits)


def _validate_inputs(
    judgments: Sequence[RubricJudgment],
    config: CalibrationConfig,
) -> None:
    if config.scale_min >= config.scale_max:
        raise ValueError(
            f"scale_min ({config.scale_min}) must be strictly less than scale_max ({config.scale_max})."
        )
    if not judgments:
        raise ValueError("judgments must be non-empty.")

    seen_ids: set[str] = set()
    for item in judgments:
        if not item.item_id:
            raise ValueError("item_id must be a non-empty string.")
        if item.item_id in seen_ids:
            raise ValueError(f"Duplicate item_id detected: {item.item_id!r}")
        seen_ids.add(item.item_id)

        if not (config.scale_min <= item.human_score <= config.scale_max):
            raise ValueError(
                f"human_score {item.human_score} for {item.item_id!r} outside "
                f"[{config.scale_min}, {config.scale_max}]."
            )
        if not (config.scale_min <= item.judge_score <= config.scale_max):
            raise ValueError(
                f"judge_score {item.judge_score} for {item.item_id!r} outside "
                f"[{config.scale_min}, {config.scale_max}]."
            )
        if item.expected_anchor_score is not None and not (
            config.scale_min <= item.expected_anchor_score <= config.scale_max
        ):
            raise ValueError(
                f"expected_anchor_score {item.expected_anchor_score} for {item.item_id!r} "
                f"outside [{config.scale_min}, {config.scale_max}]."
            )
        if item.response_length is not None and item.response_length < 0:
            raise ValueError(
                f"response_length must be non-negative for {item.item_id!r}."
            )


def _build_confusion(
    human_scores: Sequence[int],
    judge_scores: Sequence[int],
    scale_min: int,
    scale_max: int,
) -> list[list[int]]:
    k = scale_max - scale_min + 1
    matrix = [[0 for _ in range(k)] for _ in range(k)]
    for h, j in zip(human_scores, judge_scores):
        matrix[h - scale_min][j - scale_min] += 1
    return matrix


def cohen_kappa(
    human_scores: Sequence[int],
    judge_scores: Sequence[int],
    scale_min: int = 1,
    scale_max: int = 5,
) -> float:
    """Compute unweighted Cohen's kappa for paired discrete scores."""
    if len(human_scores) != len(judge_scores) or not human_scores:
        raise ValueError("human_scores and judge_scores must be non-empty and equal length.")

    matrix = _build_confusion(human_scores, judge_scores, scale_min, scale_max)
    n = len(human_scores)
    k = len(matrix)

    observed = sum(matrix[i][i] for i in range(k)) / n
    row_totals = [sum(row) for row in matrix]
    col_totals = [sum(matrix[r][c] for r in range(k)) for c in range(k)]
    expected = sum(row_totals[i] * col_totals[i] for i in range(k)) / (n * n)

    denom = 1.0 - expected
    if abs(denom) < 1e-12:
        return 1.0 if abs(observed - 1.0) < 1e-12 else 0.0
    return (observed - expected) / denom


def quadratic_weighted_kappa(
    human_scores: Sequence[int],
    judge_scores: Sequence[int],
    scale_min: int = 1,
    scale_max: int = 5,
) -> float:
    """Compute quadratic weighted Cohen's kappa (QWK) for ordinal rubrics."""
    if len(human_scores) != len(judge_scores) or not human_scores:
        raise ValueError("human_scores and judge_scores must be non-empty and equal length.")

    matrix = _build_confusion(human_scores, judge_scores, scale_min, scale_max)
    n = len(human_scores)
    k = len(matrix)
    if k < 2:
        raise ValueError("Scale must have at least two distinct score levels.")

    row_totals = [sum(row) for row in matrix]
    col_totals = [sum(matrix[r][c] for r in range(k)) for c in range(k)]

    numerator = 0.0
    denominator = 0.0
    norm = float((k - 1) ** 2)
    for i in range(k):
        for j in range(k):
            weight = ((i - j) ** 2) / norm
            expected_ij = (row_totals[i] * col_totals[j]) / n
            numerator += weight * matrix[i][j]
            denominator += weight * expected_ij

    if abs(denominator) < 1e-12:
        return 1.0 if abs(numerator) < 1e-12 else 0.0
    return 1.0 - (numerator / denominator)


def _pearson_correlation(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    if len(xs) < 3 or len(xs) != len(ys):
        return None
    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    dx = [x - mean_x for x in xs]
    dy = [y - mean_y for y in ys]
    var_x = sum(v * v for v in dx)
    var_y = sum(v * v for v in dy)
    if var_x <= 1e-12 or var_y <= 1e-12:
        return None
    cov = sum(a * b for a, b in zip(dx, dy))
    return cov / math.sqrt(var_x * var_y)


def fit_monotonic_mapping(
    judgments: Sequence[RubricJudgment],
    scale_min: int = 1,
    scale_max: int = 5,
) -> dict[int, int]:
    """Fit an isotonic (Pool Adjacent Violators) score mapping from judge to human scale.

    For each observed judge score level, computes the mean human score, enforces
    non-decreasing monotonicity via weighted PAVA, linearly interpolates any
    unobserved score levels, and rounds/clamps to integer rubric bounds.
    """
    if scale_min >= scale_max:
        raise ValueError("scale_min must be strictly less than scale_max.")
    if not judgments:
        raise ValueError("judgments must be non-empty.")

    grouped: dict[int, list[int]] = defaultdict(list)
    for item in judgments:
        grouped[item.judge_score].append(item.human_score)

    observed_scores = sorted(grouped.keys())
    # Each PAVA block: [start_idx, end_idx, weighted_sum, weight]
    blocks: list[list[float]] = []
    for idx, score in enumerate(observed_scores):
        vals = grouped[score]
        blocks.append([float(idx), float(idx), float(sum(vals)), float(len(vals))])
        while len(blocks) >= 2:
            prev_mean = blocks[-2][2] / blocks[-2][3]
            curr_mean = blocks[-1][2] / blocks[-1][3]
            if prev_mean <= curr_mean:
                break
            merged = [
                blocks[-2][0],
                blocks[-1][1],
                blocks[-2][2] + blocks[-1][2],
                blocks[-2][3] + blocks[-1][3],
            ]
            blocks[-2:] = [merged]

    fitted_observed: dict[int, float] = {}
    for start_idx, end_idx, total, weight in blocks:
        mean_val = total / weight
        for idx in range(int(start_idx), int(end_idx) + 1):
            fitted_observed[observed_scores[idx]] = mean_val

    mapping: dict[int, int] = {}
    for level in range(scale_min, scale_max + 1):
        if level in fitted_observed:
            est = fitted_observed[level]
        elif level < observed_scores[0]:
            est = fitted_observed[observed_scores[0]] - (observed_scores[0] - level)
        elif level > observed_scores[-1]:
            est = fitted_observed[observed_scores[-1]] + (level - observed_scores[-1])
        else:
            lower = max(s for s in observed_scores if s < level)
            upper = min(s for s in observed_scores if s > level)
            frac = (level - lower) / (upper - lower)
            est = fitted_observed[lower] + frac * (fitted_observed[upper] - fitted_observed[lower])
        clamped = max(scale_min, min(scale_max, int(round(est))))
        mapping[level] = clamped

    # Guarantee final integer map is non-decreasing.
    for level in range(scale_min + 1, scale_max + 1):
        if mapping[level] < mapping[level - 1]:
            mapping[level] = mapping[level - 1]
    return mapping


def calibrate_judge(
    judgments: Sequence[RubricJudgment],
    config: CalibrationConfig | None = None,
    baseline_anchors: dict[str, int] | None = None,
) -> CalibrationReport:
    """Run full agreement, bias, anchor drift, and recalibration diagnostics."""
    cfg = config or CalibrationConfig()
    _validate_inputs(judgments, cfg)

    human_scores = [j.human_score for j in judgments]
    judge_scores = [j.judge_score for j in judgments]
    n = len(judgments)

    exact = sum(1 for h, j in zip(human_scores, judge_scores) if h == j) / n
    adjacent = sum(1 for h, j in zip(human_scores, judge_scores) if abs(h - j) <= 1) / n
    kappa = cohen_kappa(human_scores, judge_scores, cfg.scale_min, cfg.scale_max)
    qwk = quadratic_weighted_kappa(human_scores, judge_scores, cfg.scale_min, cfg.scale_max)

    raw_matrix = _build_confusion(human_scores, judge_scores, cfg.scale_min, cfg.scale_max)
    confusion_dict: dict[str, dict[str, int]] = {}
    for r_idx, row in enumerate(raw_matrix):
        h_label = str(cfg.scale_min + r_idx)
        confusion_dict[h_label] = {
            str(cfg.scale_min + c_idx): count for c_idx, count in enumerate(row)
        }

    agreement = AgreementMetrics(
        exact_agreement=_round(exact),
        adjacent_agreement=_round(adjacent),
        cohen_kappa=_round(kappa),
        quadratic_weighted_kappa=_round(qwk),
        confusion_matrix=confusion_dict,
    )

    residuals = [j.judge_score - j.human_score for j in judgments]
    mean_bias = sum(residuals) / n
    mae = sum(abs(r) for r in residuals) / n

    by_group: dict[str, list[int]] = defaultdict(list)
    for item, res in zip(judgments, residuals):
        by_group[item.group].append(res)
    group_bias = {
        group: _round(sum(vals) / len(vals))
        for group, vals in sorted(by_group.items())
    }
    if len(group_bias) >= 2:
        max_group_gap = max(group_bias.values()) - min(group_bias.values())
    else:
        max_group_gap = 0.0

    len_pairs = [
        (float(item.response_length), float(item.judge_score - item.human_score))
        for item in judgments
        if item.response_length is not None
    ]
    verbosity_corr = (
        _pearson_correlation([p[0] for p in len_pairs], [p[1] for p in len_pairs])
        if len_pairs
        else None
    )
    if verbosity_corr is not None:
        verbosity_corr = _round(verbosity_corr)

    by_pos: dict[str, list[int]] = defaultdict(list)
    for item, res in zip(judgments, residuals):
        if item.position is not None:
            by_pos[item.position].append(res)
    position_bias = {
        pos: _round(sum(vals) / len(vals))
        for pos, vals in sorted(by_pos.items())
    }

    bias_flags: list[str] = []
    if abs(mean_bias) > cfg.max_mean_bias:
        direction = "lenient" if mean_bias > 0 else "harsh"
        bias_flags.append(f"global_{direction}_bias")
    if max_group_gap > cfg.max_group_bias_gap:
        bias_flags.append("subgroup_bias_gap")
    if verbosity_corr is not None and abs(verbosity_corr) > cfg.max_verbosity_corr:
        bias_flags.append("verbosity_bias")

    bias = BiasReport(
        mean_bias=_round(mean_bias),
        mae=_round(mae),
        group_bias=group_bias,
        max_group_bias_gap=_round(max_group_gap),
        verbosity_correlation=verbosity_corr,
        position_bias=position_bias,
        flags=bias_flags,
    )

    anchors = [item for item in judgments if item.is_anchor]
    if anchors:
        anchor_diffs = []
        drifted_ids: list[str] = []
        for item in anchors:
            target = (
                item.expected_anchor_score
                if item.expected_anchor_score is not None
                else item.human_score
            )
            diff = item.judge_score - target
            anchor_diffs.append(diff)
            if abs(diff) >= 1:
                drifted_ids.append(item.item_id)
        anchor_exact = sum(1 for d in anchor_diffs if d == 0) / len(anchors)
        anchor_shift = sum(anchor_diffs) / len(anchors)
        anchor_mae = sum(abs(d) for d in anchor_diffs) / len(anchors)

        baseline_delta: float | None = None
        if baseline_anchors:
            deltas = [
                item.judge_score - baseline_anchors[item.item_id]
                for item in anchors
                if item.item_id in baseline_anchors
            ]
            if deltas:
                baseline_delta = _round(sum(deltas) / len(deltas))

        drifted = abs(anchor_shift) > cfg.max_anchor_drift or anchor_mae > cfg.max_anchor_drift
        anchor_drift = AnchorDriftReport(
            anchor_count=len(anchors),
            anchor_exact_match=_round(anchor_exact),
            anchor_mean_shift=_round(anchor_shift),
            anchor_mae=_round(anchor_mae),
            drifted_item_ids=sorted(drifted_ids),
            baseline_shift_delta=baseline_delta,
            drifted=drifted,
        )
    else:
        anchor_drift = AnchorDriftReport(
            anchor_count=0,
            anchor_exact_match=1.0,
            anchor_mean_shift=0.0,
            anchor_mae=0.0,
            drifted_item_ids=[],
            baseline_shift_delta=None,
            drifted=False,
        )

    mapping_int = fit_monotonic_mapping(judgments, cfg.scale_min, cfg.scale_max)
    mapped_judge_scores = [mapping_int[s] for s in judge_scores]
    post_qwk = quadratic_weighted_kappa(
        human_scores, mapped_judge_scores, cfg.scale_min, cfg.scale_max
    )

    failures: list[str] = []
    if agreement.cohen_kappa < cfg.min_kappa:
        failures.append(
            f"cohen_kappa {agreement.cohen_kappa} < min_kappa {cfg.min_kappa}"
        )
    if agreement.quadratic_weighted_kappa < cfg.min_weighted_kappa:
        failures.append(
            f"quadratic_weighted_kappa {agreement.quadratic_weighted_kappa} < "
            f"min_weighted_kappa {cfg.min_weighted_kappa}"
        )
    if abs(bias.mean_bias) > cfg.max_mean_bias:
        failures.append(
            f"|mean_bias| {abs(bias.mean_bias):.4f} > max_mean_bias {cfg.max_mean_bias}"
        )
    if bias.max_group_bias_gap > cfg.max_group_bias_gap:
        failures.append(
            f"max_group_bias_gap {bias.max_group_bias_gap} > "
            f"max_group_bias_gap limit {cfg.max_group_bias_gap}"
        )
    if (
        bias.verbosity_correlation is not None
        and abs(bias.verbosity_correlation) > cfg.max_verbosity_corr
    ):
        failures.append(
            f"|verbosity_correlation| {abs(bias.verbosity_correlation):.4f} > "
            f"max_verbosity_corr {cfg.max_verbosity_corr}"
        )
    if anchor_drift.drifted:
        failures.append(
            f"anchor_drift exceeded threshold {cfg.max_anchor_drift} "
            f"(shift={anchor_drift.anchor_mean_shift}, mae={anchor_drift.anchor_mae})"
        )

    return CalibrationReport(
        n_items=n,
        scale=(cfg.scale_min, cfg.scale_max),
        agreement=agreement,
        bias=bias,
        anchor_drift=anchor_drift,
        recommended_mapping={str(k): v for k, v in mapping_int.items()},
        post_mapping_qwk=_round(post_qwk),
        passed=len(failures) == 0,
        failures=failures,
    )
