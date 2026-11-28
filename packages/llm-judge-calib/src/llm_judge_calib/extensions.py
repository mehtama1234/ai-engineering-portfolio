"""Production extensions: Krippendorff's alpha, position-swap bias, verbosity diagnostics, and benchmarks."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import math
import random
import time
from typing import Any, Literal, Sequence

from .core import CalibrationConfig, RubricJudgment, _pearson_correlation, _round, calibrate_judge

MeasurementLevel = Literal["nominal", "ordinal", "interval", "ratio"]
_VALID_LEVELS: frozenset[str] = frozenset({"nominal", "ordinal", "interval", "ratio"})
_VALID_WINNERS: frozenset[str] = frozenset({"A", "B", "tie"})


@dataclass(frozen=True)
class KrippendorffAlphaReport:
    """Multi-rater inter-annotator reliability report via Krippendorff's alpha."""

    alpha: float
    level: MeasurementLevel
    n_raters: int
    n_items: int
    pairable_items: int
    pairable_values: int
    observed_disagreement: float
    expected_disagreement: float
    missing_rate: float

    def to_dict(self) -> dict[str, Any]:
        """Return a deterministic JSON-serializable dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class PositionSwapPair:
    """Pairwise comparison outcome in both A/B and B/A presentation orders.

    `ab_winner` and `ba_winner` record the winning *candidate* label ('A', 'B',
    or 'tie'). A position-invariant judge selects the same candidate in both
    orders; a primacy-biased judge picks 'A' in A/B order and 'B' in B/A order.
    """

    pair_id: str
    ab_winner: str
    ba_winner: str


@dataclass(frozen=True)
class PositionSwapReport:
    """Position-swap consistency and primacy/recency bias report."""

    n_pairs: int
    consistent_count: int
    flip_count: int
    flip_rate: float
    consistency_rate: float
    primacy_flip_count: int
    recency_flip_count: int
    tie_flip_count: int
    position_1_win_rate: float
    position_2_win_rate: float
    primacy_bias_index: float
    flipped_pair_ids: list[str]
    passed: bool

    def to_dict(self) -> dict[str, Any]:
        """Return a deterministic JSON-serializable dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class VerbosityBiasReport:
    """Detailed diagnostic for response-length bias in judge residuals."""

    n_items: int
    pearson_r: float | None
    spearman_rho: float | None
    slope_per_100_chars: float | None
    median_length: float
    short_mean_bias: float
    long_mean_bias: float
    length_bias_gap: float
    t_statistic: float | None
    direction: str
    biased: bool

    def to_dict(self) -> dict[str, Any]:
        """Return a deterministic JSON-serializable dictionary."""
        return asdict(self)


def _metric_delta_sq(
    v_i: Any,
    v_j: Any,
    level: MeasurementLevel,
    ordinal_prefix: dict[Any, tuple[int, float]] | None = None,
    ordinal_counts: list[int] | None = None,
) -> float:
    if v_i == v_j:
        return 0.0
    if level == "nominal":
        return 1.0
    if level == "interval":
        diff = float(v_i) - float(v_j)
        return diff * diff
    if level == "ratio":
        a = float(v_i)
        b = float(v_j)
        denom = a + b
        if denom == 0.0:
            return 0.0
        ratio = (a - b) / denom
        return ratio * ratio
    if level == "ordinal":
        assert ordinal_prefix is not None and ordinal_counts is not None
        idx_i, _ = ordinal_prefix[v_i]
        idx_j, _ = ordinal_prefix[v_j]
        lo, hi = (idx_i, idx_j) if idx_i < idx_j else (idx_j, idx_i)
        between = sum(ordinal_counts[lo : hi + 1])
        adjusted = between - 0.5 * (ordinal_counts[lo] + ordinal_counts[hi])
        return adjusted * adjusted
    raise ValueError(f"Unsupported measurement level: {level!r}")


def evaluate_multi_rater_agreement(
    ratings: Sequence[Sequence[float | int | None]],
    level: MeasurementLevel = "interval",
) -> KrippendorffAlphaReport:
    """Compute Krippendorff's alpha across multiple raters with missing-data support.

    Args:
        ratings: Rater-by-item matrix (`ratings[rater][item]`). Use `None` for
            missing annotations.
        level: Measurement level ('nominal', 'ordinal', 'interval', or 'ratio').

    Returns:
        KrippendorffAlphaReport with alpha, disagreement components, and counts.
    """
    if level not in _VALID_LEVELS:
        raise ValueError(f"level must be one of {sorted(_VALID_LEVELS)}, got {level!r}.")
    if len(ratings) < 2:
        raise ValueError("At least 2 raters are required to compute Krippendorff's alpha.")

    n_items = len(ratings[0])
    if n_items == 0:
        raise ValueError("Rating matrix must contain at least 1 item.")
    for r_idx, row in enumerate(ratings):
        if len(row) != n_items:
            raise ValueError(
                f"All rater rows must have equal length ({n_items}); row {r_idx} has {len(row)}."
            )

    n_raters = len(ratings)
    total_cells = n_raters * n_items
    missing_cells = 0

    pairable_units: list[Counter[Any]] = []
    unit_sizes: list[int] = []
    marginal_counts: Counter[Any] = Counter()

    for col in range(n_items):
        present: list[Any] = []
        for row in ratings:
            val = row[col]
            if val is None:
                missing_cells += 1
            else:
                if level in ("interval", "ratio", "ordinal") and not isinstance(val, (int, float)):
                    raise ValueError(
                        f"Numeric ratings required for level {level!r}, got {val!r}."
                    )
                if level == "ratio" and float(val) < 0:
                    raise ValueError("Ratio level requires non-negative ratings.")
                present.append(val)
        if len(present) >= 2:
            counts = Counter(present)
            pairable_units.append(counts)
            unit_sizes.append(len(present))
            marginal_counts.update(counts)

    n_pairable = sum(unit_sizes)
    if n_pairable < 2 or not pairable_units:
        raise ValueError(
            "At least one item with 2 or more non-missing ratings is required."
        )

    ordinal_prefix: dict[Any, tuple[int, float]] | None = None
    ordinal_counts: list[int] | None = None
    if level == "ordinal":
        sorted_vals = sorted(marginal_counts.keys())
        ordinal_counts = [marginal_counts[v] for v in sorted_vals]
        ordinal_prefix = {v: (idx, float(marginal_counts[v])) for idx, v in enumerate(sorted_vals)}

    # Precompute pairwise distance table across distinct observed values.
    distinct_vals = sorted(marginal_counts.keys()) if level != "nominal" else list(marginal_counts.keys())
    dist_cache: dict[tuple[Any, Any], float] = {}
    for i, vi in enumerate(distinct_vals):
        for j in range(i + 1, len(distinct_vals)):
            vj = distinct_vals[j]
            d = _metric_delta_sq(vi, vj, level, ordinal_prefix, ordinal_counts)
            dist_cache[(vi, vj)] = d
            dist_cache[(vj, vi)] = d

    observed_num = 0.0
    for counts, m_u in zip(pairable_units, unit_sizes):
        if len(counts) <= 1:
            continue
        unit_sum = 0.0
        items_list = list(counts.items())
        for i in range(len(items_list)):
            vi, ci = items_list[i]
            for j in range(i + 1, len(items_list)):
                vj, cj = items_list[j]
                unit_sum += 2.0 * ci * cj * dist_cache[(vi, vj)]
        observed_num += unit_sum / (m_u - 1)
    d_o = observed_num / n_pairable

    expected_num = 0.0
    marg_list = list(marginal_counts.items())
    for i in range(len(marg_list)):
        vi, ni = marg_list[i]
        for j in range(i + 1, len(marg_list)):
            vj, nj = marg_list[j]
            expected_num += 2.0 * ni * nj * dist_cache[(vi, vj)]
    d_e = expected_num / (n_pairable * (n_pairable - 1))

    if abs(d_e) < 1e-12:
        alpha = 1.0 if abs(d_o) < 1e-12 else 0.0
    else:
        alpha = 1.0 - (d_o / d_e)

    return KrippendorffAlphaReport(
        alpha=_round(alpha),
        level=level,
        n_raters=n_raters,
        n_items=n_items,
        pairable_items=len(pairable_units),
        pairable_values=n_pairable,
        observed_disagreement=_round(d_o, 6),
        expected_disagreement=_round(d_e, 6),
        missing_rate=_round(missing_cells / total_cells),
    )


def krippendorff_alpha(
    ratings: Sequence[Sequence[float | int | None]],
    level: MeasurementLevel = "interval",
) -> float:
    """Compute scalar Krippendorff's alpha for a multi-rater reliability matrix."""
    return evaluate_multi_rater_agreement(ratings, level=level).alpha


def _normalize_winner(label: str, field_name: str, pair_id: str) -> str:
    cleaned = label.strip()
    upper = cleaned.upper()
    if upper in ("A", "B"):
        return upper
    if cleaned.lower() == "tie":
        return "tie"
    raise ValueError(
        f"Invalid {field_name} {label!r} for pair {pair_id!r}; expected 'A', 'B', or 'tie'."
    )


def evaluate_position_swap_bias(
    pairs: Sequence[PositionSwapPair],
    max_flip_rate: float = 0.15,
    max_position_bias: float = 0.15,
) -> PositionSwapReport:
    """Measure A/B vs B/A flip rate and primacy/recency bias on pairwise judges."""
    if not pairs:
        raise ValueError("pairs must be non-empty.")

    seen_ids: set[str] = set()
    consistent = 0
    primacy_flips = 0
    recency_flips = 0
    tie_flips = 0
    pos1_wins = 0
    pos2_wins = 0
    flipped_ids: list[str] = []

    for pair in pairs:
        if not pair.pair_id:
            raise ValueError("pair_id must be a non-empty string.")
        if pair.pair_id in seen_ids:
            raise ValueError(f"Duplicate pair_id detected: {pair.pair_id!r}")
        seen_ids.add(pair.pair_id)

        ab = _normalize_winner(pair.ab_winner, "ab_winner", pair.pair_id)
        ba = _normalize_winner(pair.ba_winner, "ba_winner", pair.pair_id)

        # Position 1 holds A in A/B order and B in B/A order.
        if ab == "A":
            pos1_wins += 1
        elif ab == "B":
            pos2_wins += 1

        if ba == "B":
            pos1_wins += 1
        elif ba == "A":
            pos2_wins += 1

        if ab == ba:
            consistent += 1
        else:
            flipped_ids.append(pair.pair_id)
            if ab == "A" and ba == "B":
                primacy_flips += 1
            elif ab == "B" and ba == "A":
                recency_flips += 1
            else:
                tie_flips += 1

    n = len(pairs)
    flip_count = n - consistent
    flip_rate = flip_count / n
    consistency_rate = consistent / n
    total_presentations = 2 * n
    pos1_rate = pos1_wins / total_presentations
    pos2_rate = pos2_wins / total_presentations
    primacy_index = pos1_rate - pos2_rate

    passed = (flip_rate <= max_flip_rate) and (abs(primacy_index) <= max_position_bias)

    return PositionSwapReport(
        n_pairs=n,
        consistent_count=consistent,
        flip_count=flip_count,
        flip_rate=_round(flip_rate),
        consistency_rate=_round(consistency_rate),
        primacy_flip_count=primacy_flips,
        recency_flip_count=recency_flips,
        tie_flip_count=tie_flips,
        position_1_win_rate=_round(pos1_rate),
        position_2_win_rate=_round(pos2_rate),
        primacy_bias_index=_round(primacy_index),
        flipped_pair_ids=sorted(flipped_ids),
        passed=passed,
    )


def _average_ranks(values: Sequence[float]) -> list[float]:
    n = len(values)
    indexed = sorted(enumerate(values), key=lambda kv: kv[1])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


def diagnose_verbosity_bias(
    judgments: Sequence[RubricJudgment],
    max_corr: float = 0.25,
    max_length_bias_gap: float = 0.30,
) -> VerbosityBiasReport:
    """Diagnose verbosity bias using Pearson r, Spearman rho, OLS slope, and median split."""
    if not judgments:
        raise ValueError("judgments must be non-empty.")

    lengths: list[float] = []
    residuals: list[float] = []
    for item in judgments:
        if item.response_length is not None:
            if item.response_length < 0:
                raise ValueError(f"response_length must be non-negative for {item.item_id!r}.")
            lengths.append(float(item.response_length))
            residuals.append(float(item.judge_score - item.human_score))

    n = len(lengths)
    if n < 2:
        raise ValueError("At least 2 judgments with response_length are required.")

    pearson_raw = _pearson_correlation(lengths, residuals)
    spearman_raw = _pearson_correlation(_average_ranks(lengths), _average_ranks(residuals))

    mean_x = sum(lengths) / n
    mean_y = sum(residuals) / n
    var_x = sum((x - mean_x) ** 2 for x in lengths)
    if var_x > 1e-12:
        cov_xy = sum((x - mean_x) * (y - mean_y) for x, y in zip(lengths, residuals))
        slope_per_100: float | None = _round((cov_xy / var_x) * 100.0)
    else:
        slope_per_100 = None

    sorted_lens = sorted(lengths)
    mid = n // 2
    median_len = (
        sorted_lens[mid] if n % 2 == 1 else 0.5 * (sorted_lens[mid - 1] + sorted_lens[mid])
    )
    short_res = [r for x, r in zip(lengths, residuals) if x <= median_len]
    long_res = [r for x, r in zip(lengths, residuals) if x > median_len]
    if not long_res:
        # All lengths equal to median; split evenly by index.
        short_res = residuals[:mid]
        long_res = residuals[mid:]

    short_mean = sum(short_res) / len(short_res)
    long_mean = sum(long_res) / len(long_res)
    gap = long_mean - short_mean

    t_stat: float | None = None
    if pearson_raw is not None and n >= 3:
        denom_sq = 1.0 - pearson_raw * pearson_raw
        if denom_sq > 1e-12:
            t_stat = _round(pearson_raw * math.sqrt((n - 2) / denom_sq))

    pearson_r = _round(pearson_raw) if pearson_raw is not None else None
    spearman_rho = _round(spearman_raw) if spearman_raw is not None else None

    corr_flagged = (
        (pearson_r is not None and abs(pearson_r) > max_corr)
        or (spearman_rho is not None and abs(spearman_rho) > max_corr)
    )
    gap_flagged = abs(gap) > max_length_bias_gap
    biased = corr_flagged or gap_flagged

    signal = pearson_raw if pearson_raw is not None else gap
    if not biased:
        direction = "neutral"
    elif signal > 0:
        direction = "verbose_favored"
    elif signal < 0:
        direction = "concise_favored"
    else:
        direction = "neutral"

    return VerbosityBiasReport(
        n_items=n,
        pearson_r=pearson_r,
        spearman_rho=spearman_rho,
        slope_per_100_chars=slope_per_100,
        median_length=_round(median_len, 2),
        short_mean_bias=_round(short_mean),
        long_mean_bias=_round(long_mean),
        length_bias_gap=_round(gap),
        t_statistic=t_stat,
        direction=direction,
        biased=biased,
    )


def run_benchmark(
    n_judgments: int = 1000,
    n_raters: int = 5,
    n_multi_rater_items: int = 400,
    n_swap_pairs: int = 500,
    seed: int = 42,
) -> dict[str, Any]:
    """Run a fast, deterministic scale benchmark across all calibration modules."""
    if n_judgments < 10 or n_raters < 2 or n_multi_rater_items < 10 or n_swap_pairs < 10:
        raise ValueError("Benchmark sizes must be positive (n_raters >= 2, others >= 10).")

    rng = random.Random(seed)

    # 1. Synthetic paired rubric judgments with mild verbosity drift.
    judgments: list[RubricJudgment] = []
    for idx in range(n_judgments):
        human = rng.randint(1, 5)
        verbose = (idx % 2 == 1)
        length = rng.randint(450, 750) if verbose else rng.randint(90, 220)
        shift = 1 if (verbose and rng.random() < 0.25) else 0
        noise = rng.choice((-1, 0, 0, 0, 1)) if shift == 0 else 0
        judge = max(1, min(5, human + shift + noise))
        judgments.append(
            RubricJudgment(
                item_id=f"bench-{idx:05d}",
                human_score=human,
                judge_score=judge,
                group="verbose" if verbose else "concise",
                response_length=length,
                position="A" if idx % 2 == 0 else "B",
                is_anchor=(idx < 25),
                expected_anchor_score=human if idx < 25 else None,
            )
        )

    # 2. Multi-rater matrix with 10% missing values.
    true_scores = [rng.randint(1, 5) for _ in range(n_multi_rater_items)]
    ratings: list[list[int | None]] = []
    for _ in range(n_raters):
        row: list[int | None] = []
        for s in true_scores:
            if rng.random() < 0.10:
                row.append(None)
            else:
                delta = rng.choice((-1, 0, 0, 0, 0, 1))
                row.append(max(1, min(5, s + delta)))
        ratings.append(row)

    # 3. Position-swap pairs with ~12% primacy flips.
    swap_pairs: list[PositionSwapPair] = []
    for idx in range(n_swap_pairs):
        r = rng.random()
        if r < 0.12:
            ab, ba = "A", "B"
        elif r < 0.15:
            ab, ba = "B", "A"
        else:
            winner = rng.choice(("A", "B", "tie"))
            ab, ba = winner, winner
        swap_pairs.append(PositionSwapPair(pair_id=f"pair-{idx:04d}", ab_winner=ab, ba_winner=ba))

    t0 = time.perf_counter()
    calib_report = calibrate_judge(judgments, config=CalibrationConfig())
    t1 = time.perf_counter()
    alpha_report = evaluate_multi_rater_agreement(ratings, level="interval")
    t2 = time.perf_counter()
    swap_report = evaluate_position_swap_bias(swap_pairs)
    t3 = time.perf_counter()
    verbosity_report = diagnose_verbosity_bias(judgments)
    t4 = time.perf_counter()

    total_ms = (t4 - t0) * 1000.0
    total_units = n_judgments + n_multi_rater_items + n_swap_pairs
    throughput = total_units / max(t4 - t0, 1e-9)

    return {
        "benchmark": "llm-judge-calib",
        "seed": seed,
        "status": "ok",
        "workload": {
            "n_judgments": n_judgments,
            "n_raters": n_raters,
            "n_multi_rater_items": n_multi_rater_items,
            "n_swap_pairs": n_swap_pairs,
        },
        "timings_ms": {
            "calibrate_judge": _round((t1 - t0) * 1000.0, 3),
            "krippendorff_alpha": _round((t2 - t1) * 1000.0, 3),
            "position_swap_bias": _round((t3 - t2) * 1000.0, 3),
            "verbosity_bias": _round((t4 - t3) * 1000.0, 3),
            "total": _round(total_ms, 3),
        },
        "throughput_units_per_sec": _round(throughput, 1),
        "receipts": {
            "qwk": calib_report.agreement.quadratic_weighted_kappa,
            "post_mapping_qwk": calib_report.post_mapping_qwk,
            "krippendorff_alpha": alpha_report.alpha,
            "position_flip_rate": swap_report.flip_rate,
            "primacy_bias_index": swap_report.primacy_bias_index,
            "verbosity_pearson_r": verbosity_report.pearson_r,
            "verbosity_spearman_rho": verbosity_report.spearman_rho,
            "verbosity_biased": verbosity_report.biased,
        },
    }
