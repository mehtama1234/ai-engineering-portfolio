"""Core algorithms and data structures for distribution drift detection.

Implements Population Stability Index (PSI), Kullback-Leibler (KL) divergence,
Jensen-Shannon (JS) divergence, 1D Wasserstein distance, and embedding-space
drift diagnostics using only the Python standard library.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Mapping, Sequence

Severity = Literal["stable", "moderate", "critical"]
BinStrategy = Literal["quantile", "uniform"]
FeatureKind = Literal["numeric", "categorical", "score"]

_SEVERITY_RANK: dict[Severity, int] = {
    "stable": 0,
    "moderate": 1,
    "critical": 2,
}


@dataclass(frozen=True)
class DriftThresholds:
    """Severity thresholds for PSI and KL divergence."""

    moderate_psi: float = 0.10
    critical_psi: float = 0.25
    moderate_kl: float = 0.05
    critical_kl: float = 0.15

    def __post_init__(self) -> None:
        if self.moderate_psi <= 0 or self.critical_psi <= 0:
            raise ValueError("PSI thresholds must be positive.")
        if self.moderate_psi >= self.critical_psi:
            raise ValueError("moderate_psi must be strictly less than critical_psi.")
        if self.moderate_kl <= 0 or self.critical_kl <= 0:
            raise ValueError("KL thresholds must be positive.")
        if self.moderate_kl >= self.critical_kl:
            raise ValueError("moderate_kl must be strictly less than critical_kl.")

    def classify(self, psi: float, kl_divergence: float) -> Severity:
        """Return the highest severity triggered by PSI or KL divergence."""
        if psi >= self.critical_psi or kl_divergence >= self.critical_kl:
            return "critical"
        if psi >= self.moderate_psi or kl_divergence >= self.moderate_kl:
            return "moderate"
        return "stable"


@dataclass(frozen=True)
class BinStat:
    """Per-bin or per-category drift contribution."""

    label: str
    reference_count: int
    current_count: int
    reference_ratio: float
    current_ratio: float
    psi_contribution: float
    kl_contribution: float


@dataclass(frozen=True)
class SummaryStats:
    """Basic descriptive statistics for a 1D numeric sample."""

    count: int
    mean: float
    std: float
    min: float
    max: float


@dataclass(frozen=True)
class FeatureDriftReport:
    """Drift evaluation report for a single numeric, score, or categorical feature."""

    name: str
    kind: FeatureKind
    psi: float
    kl_divergence: float
    reverse_kl_divergence: float
    js_divergence: float
    status: Severity
    reference_count: int
    current_count: int
    bins: tuple[BinStat, ...]
    wasserstein_1d: float | None = None
    reference_stats: SummaryStats | None = None
    current_stats: SummaryStats | None = None
    unseen_categories: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EmbeddingDriftReport:
    """Drift evaluation report for dense embedding vectors."""

    name: str
    dimension: int
    reference_count: int
    current_count: int
    centroid_cosine_distance: float
    centroid_l2_distance: float
    centroid_similarity_psi: float
    centroid_similarity_kl: float
    norm_psi: float
    norm_kl: float
    mean_dimension_psi: float
    max_dimension_psi: float
    top_drifted_dimensions: tuple[dict[str, float | int], ...]
    status: Severity

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DriftReport:
    """Aggregated drift report across input features, scores, and embeddings."""

    overall_status: Severity
    feature_count: int
    embedding_count: int
    severity_counts: dict[str, int]
    alerts: tuple[str, ...]
    features: tuple[FeatureDriftReport, ...] = ()
    embeddings: tuple[EmbeddingDriftReport, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _validate_numeric_series(values: Sequence[float], label: str) -> list[float]:
    if len(values) == 0:
        raise ValueError(f"{label} must contain at least one value.")
    cleaned: list[float] = []
    for idx, val in enumerate(values):
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(f"{label}[{idx}] must be a real number, got {type(val).__name__}.")
        fval = float(val)
        if not math.isfinite(fval):
            raise ValueError(f"{label}[{idx}] must be finite, got {val!r}.")
        cleaned.append(fval)
    return cleaned


def _validate_epsilon(epsilon: float) -> None:
    if not isinstance(epsilon, (int, float)) or not math.isfinite(epsilon) or epsilon <= 0:
        raise ValueError("epsilon must be a finite positive float.")


def _smooth_and_normalize(counts: Sequence[int], epsilon: float) -> list[float]:
    _validate_epsilon(epsilon)
    if len(counts) == 0:
        raise ValueError("counts must be non-empty.")
    total = sum(counts)
    if total <= 0:
        raise ValueError("counts must sum to a positive integer.")
    raw = [max(c / total, epsilon) for c in counts]
    norm = sum(raw)
    return [p / norm for p in raw]


def compute_psi(
    reference_probs: Sequence[float],
    current_probs: Sequence[float],
    epsilon: float = 1e-6,
) -> float:
    """Compute Population Stability Index between two discrete probability vectors."""
    _validate_epsilon(epsilon)
    if len(reference_probs) != len(current_probs) or len(reference_probs) == 0:
        raise ValueError("reference_probs and current_probs must have the same non-empty length.")
    p = _normalize_probs(reference_probs, epsilon)
    q = _normalize_probs(current_probs, epsilon)
    return round(sum((qi - pi) * math.log(qi / pi) for pi, qi in zip(p, q)), 8)


def compute_kl_divergence(
    p_probs: Sequence[float],
    q_probs: Sequence[float],
    epsilon: float = 1e-6,
) -> float:
    """Compute Kullback-Leibler divergence D_KL(P || Q) in nats."""
    _validate_epsilon(epsilon)
    if len(p_probs) != len(q_probs) or len(p_probs) == 0:
        raise ValueError("p_probs and q_probs must have the same non-empty length.")
    p = _normalize_probs(p_probs, epsilon)
    q = _normalize_probs(q_probs, epsilon)
    return round(sum(pi * math.log(pi / qi) for pi, qi in zip(p, q)), 8)


def compute_js_divergence(
    p_probs: Sequence[float],
    q_probs: Sequence[float],
    epsilon: float = 1e-6,
) -> float:
    """Compute normalized Jensen-Shannon divergence in [0, 1]."""
    _validate_epsilon(epsilon)
    if len(p_probs) != len(q_probs) or len(p_probs) == 0:
        raise ValueError("p_probs and q_probs must have the same non-empty length.")
    p = _normalize_probs(p_probs, epsilon)
    q = _normalize_probs(q_probs, epsilon)
    m = [0.5 * (pi + qi) for pi, qi in zip(p, q)]
    kl_pm = sum(pi * math.log(pi / mi) for pi, mi in zip(p, m))
    kl_qm = sum(qi * math.log(qi / mi) for qi, mi in zip(q, m))
    js = 0.5 * (kl_pm + kl_qm) / math.log(2.0)
    return round(max(0.0, min(1.0, js)), 8)


def _normalize_probs(probs: Sequence[float], epsilon: float) -> list[float]:
    cleaned: list[float] = []
    for val in probs:
        if not math.isfinite(val) or val < 0:
            raise ValueError(f"Probability values must be finite and non-negative, got {val!r}.")
        cleaned.append(max(float(val), epsilon))
    total = sum(cleaned)
    return [v / total for v in cleaned]


def _summary_stats(values: Sequence[float]) -> SummaryStats:
    n = len(values)
    mean = sum(values) / n
    variance = sum((x - mean) ** 2 for x in values) / n
    return SummaryStats(
        count=n,
        mean=round(mean, 6),
        std=round(math.sqrt(variance), 6),
        min=round(min(values), 6),
        max=round(max(values), 6),
    )


def compute_wasserstein_1d(
    reference: Sequence[float],
    current: Sequence[float],
) -> float:
    """Compute exact 1D Wasserstein-1 (Earth Mover's) distance between two samples."""
    u = sorted(_validate_numeric_series(reference, "reference"))
    v = sorted(_validate_numeric_series(current, "current"))
    all_values = sorted(set(u) | set(v))
    if len(all_values) <= 1:
        return 0.0

    n_u = len(u)
    n_v = len(v)
    i = 0
    j = 0
    distance = 0.0
    for idx in range(len(all_values) - 1):
        val = all_values[idx]
        next_val = all_values[idx + 1]
        while i < n_u and u[i] <= val:
            i += 1
        while j < n_v and v[j] <= val:
            j += 1
        cdf_u = i / n_u
        cdf_v = j / n_v
        distance += abs(cdf_u - cdf_v) * (next_val - val)
    return round(distance, 8)


def _quantile(sorted_vals: Sequence[float], q: float) -> float:
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    pos = q * (n - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_vals[lo]
    weight = pos - lo
    return sorted_vals[lo] * (1.0 - weight) + sorted_vals[hi] * weight


def build_bin_edges(
    reference: Sequence[float],
    bins: int = 10,
    strategy: BinStrategy = "quantile",
) -> list[float]:
    """Compute strictly increasing interior bin edges from a reference sample."""
    if bins < 2:
        raise ValueError("bins must be at least 2.")
    if strategy not in ("quantile", "uniform"):
        raise ValueError(f"Unsupported binning strategy: {strategy!r}.")
    vals = sorted(_validate_numeric_series(reference, "reference"))
    lo, hi = vals[0], vals[-1]
    if lo == hi:
        # Constant reference distribution: create a symmetric bracket around the constant.
        delta = max(abs(lo) * 1e-3, 1e-3)
        return [lo - delta, lo + delta]

    if strategy == "uniform":
        step = (hi - lo) / bins
        edges = [lo + step * k for k in range(1, bins)]
    else:
        raw_edges = [_quantile(vals, k / bins) for k in range(1, bins)]
        # Deduplicate interior edges caused by heavy ties.
        edges = []
        for edge in raw_edges:
            if not edges or edge > edges[-1]:
                edges.append(edge)
        if not edges:
            step = (hi - lo) / bins
            edges = [lo + step * k for k in range(1, bins)]
    return edges


def _histogram(values: Sequence[float], interior_edges: Sequence[float]) -> list[int]:
    counts = [0] * (len(interior_edges) + 1)
    for val in values:
        placed = False
        for idx, edge in enumerate(interior_edges):
            if val <= edge:
                counts[idx] += 1
                placed = True
                break
        if not placed:
            counts[-1] += 1
    return counts


def _edge_labels(interior_edges: Sequence[float]) -> list[str]:
    if not interior_edges:
        return ["(-inf, +inf)"]
    labels = [f"(-inf, {interior_edges[0]:.4g}]"]
    for lo, hi in zip(interior_edges[:-1], interior_edges[1:]):
        labels.append(f"({lo:.4g}, {hi:.4g}]")
    labels.append(f"({interior_edges[-1]:.4g}, +inf)")
    return labels


def compare_numeric(
    reference: Sequence[float],
    current: Sequence[float],
    *,
    name: str = "feature",
    kind: Literal["numeric", "score"] = "numeric",
    bins: int = 10,
    strategy: BinStrategy = "quantile",
    bin_edges: Sequence[float] | None = None,
    epsilon: float = 1e-6,
    thresholds: DriftThresholds | None = None,
) -> FeatureDriftReport:
    """Compare a current numeric or score sample against a reference sample."""
    ref_vals = _validate_numeric_series(reference, f"{name}.reference")
    cur_vals = _validate_numeric_series(current, f"{name}.current")
    _validate_epsilon(epsilon)
    thresh = thresholds or DriftThresholds()

    if bin_edges is not None:
        interior = sorted(float(e) for e in bin_edges)
        if not interior or any(not math.isfinite(e) for e in interior):
            raise ValueError("bin_edges must contain finite numbers.")
        if len(set(interior)) != len(interior):
            raise ValueError("bin_edges must be strictly increasing with no duplicates.")
    else:
        interior = build_bin_edges(ref_vals, bins=bins, strategy=strategy)

    ref_counts = _histogram(ref_vals, interior)
    cur_counts = _histogram(cur_vals, interior)
    labels = _edge_labels(interior)

    p = _smooth_and_normalize(ref_counts, epsilon)
    q = _smooth_and_normalize(cur_counts, epsilon)

    bin_stats: list[BinStat] = []
    for label, rc, cc, pi, qi in zip(labels, ref_counts, cur_counts, p, q):
        psi_c = (qi - pi) * math.log(qi / pi)
        kl_c = pi * math.log(pi / qi)
        bin_stats.append(
            BinStat(
                label=label,
                reference_count=rc,
                current_count=cc,
                reference_ratio=round(rc / len(ref_vals), 6),
                current_ratio=round(cc / len(cur_vals), 6),
                psi_contribution=round(psi_c, 8),
                kl_contribution=round(kl_c, 8),
            )
        )

    psi = compute_psi(p, q, epsilon=epsilon)
    kl = compute_kl_divergence(p, q, epsilon=epsilon)
    rev_kl = compute_kl_divergence(q, p, epsilon=epsilon)
    js = compute_js_divergence(p, q, epsilon=epsilon)
    w1 = compute_wasserstein_1d(ref_vals, cur_vals)
    status = thresh.classify(psi, kl)

    return FeatureDriftReport(
        name=name,
        kind=kind,
        psi=psi,
        kl_divergence=kl,
        reverse_kl_divergence=rev_kl,
        js_divergence=js,
        status=status,
        reference_count=len(ref_vals),
        current_count=len(cur_vals),
        bins=tuple(bin_stats),
        wasserstein_1d=w1,
        reference_stats=_summary_stats(ref_vals),
        current_stats=_summary_stats(cur_vals),
    )


def compare_categorical(
    reference: Sequence[str],
    current: Sequence[str],
    *,
    name: str = "category",
    epsilon: float = 1e-6,
    thresholds: DriftThresholds | None = None,
) -> FeatureDriftReport:
    """Compare a current categorical sample against a reference sample."""
    if len(reference) == 0:
        raise ValueError(f"{name}.reference must contain at least one value.")
    if len(current) == 0:
        raise ValueError(f"{name}.current must contain at least one value.")
    _validate_epsilon(epsilon)
    thresh = thresholds or DriftThresholds()

    ref_counter = Counter(str(x) for x in reference)
    cur_counter = Counter(str(x) for x in current)

    categories = sorted(set(ref_counter) | set(cur_counter))
    unseen = tuple(sorted(set(cur_counter) - set(ref_counter)))

    ref_counts = [ref_counter.get(cat, 0) for cat in categories]
    cur_counts = [cur_counter.get(cat, 0) for cat in categories]

    p = _smooth_and_normalize(ref_counts, epsilon)
    q = _smooth_and_normalize(cur_counts, epsilon)

    bin_stats: list[BinStat] = []
    for cat, rc, cc, pi, qi in zip(categories, ref_counts, cur_counts, p, q):
        psi_c = (qi - pi) * math.log(qi / pi)
        kl_c = pi * math.log(pi / qi)
        bin_stats.append(
            BinStat(
                label=cat,
                reference_count=rc,
                current_count=cc,
                reference_ratio=round(rc / len(reference), 6),
                current_ratio=round(cc / len(current), 6),
                psi_contribution=round(psi_c, 8),
                kl_contribution=round(kl_c, 8),
            )
        )

    psi = compute_psi(p, q, epsilon=epsilon)
    kl = compute_kl_divergence(p, q, epsilon=epsilon)
    rev_kl = compute_kl_divergence(q, p, epsilon=epsilon)
    js = compute_js_divergence(p, q, epsilon=epsilon)
    status = thresh.classify(psi, kl)

    return FeatureDriftReport(
        name=name,
        kind="categorical",
        psi=psi,
        kl_divergence=kl,
        reverse_kl_divergence=rev_kl,
        js_divergence=js,
        status=status,
        reference_count=len(reference),
        current_count=len(current),
        bins=tuple(bin_stats),
        unseen_categories=unseen,
    )


def _validate_embeddings(vectors: Sequence[Sequence[float]], label: str) -> list[list[float]]:
    if len(vectors) == 0:
        raise ValueError(f"{label} must contain at least one embedding vector.")
    dim = len(vectors[0])
    if dim == 0:
        raise ValueError(f"{label} vectors must have dimension >= 1.")
    cleaned: list[list[float]] = []
    for row_idx, vec in enumerate(vectors):
        if len(vec) != dim:
            raise ValueError(
                f"{label}[{row_idx}] has dimension {len(vec)}, expected {dim}."
            )
        cleaned.append(_validate_numeric_series(vec, f"{label}[{row_idx}]"))
    return cleaned


def _l2_norm(vec: Sequence[float]) -> float:
    return math.sqrt(sum(x * x for x in vec))


def _cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    na = _l2_norm(a)
    nb = _l2_norm(b)
    if na == 0.0 or nb == 0.0:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    return max(-1.0, min(1.0, dot / (na * nb)))


def _centroid(vectors: Sequence[Sequence[float]]) -> list[float]:
    n = len(vectors)
    dim = len(vectors[0])
    return [sum(vec[d] for vec in vectors) / n for d in range(dim)]


def compare_embeddings(
    reference_vectors: Sequence[Sequence[float]],
    current_vectors: Sequence[Sequence[float]],
    *,
    name: str = "embedding",
    bins: int = 10,
    top_k_dimensions: int = 5,
    epsilon: float = 1e-6,
    thresholds: DriftThresholds | None = None,
) -> EmbeddingDriftReport:
    """Detect distribution drift between two sets of dense embedding vectors.

    Combines centroid shift (cosine and L2 distance), cosine-similarity-to-centroid
    distribution drift (PSI & KL), L2-norm distribution drift (PSI & KL), and
    per-dimension PSI diagnostics.
    """
    ref = _validate_embeddings(reference_vectors, f"{name}.reference")
    cur = _validate_embeddings(current_vectors, f"{name}.current")
    if len(ref[0]) != len(cur[0]):
        raise ValueError(
            f"{name} embedding dimensions mismatch: reference={len(ref[0])}, current={len(cur[0])}."
        )
    if top_k_dimensions < 1:
        raise ValueError("top_k_dimensions must be at least 1.")
    thresh = thresholds or DriftThresholds()
    dim = len(ref[0])

    ref_centroid = _centroid(ref)
    cur_centroid = _centroid(cur)
    centroid_cos_dist = round(1.0 - _cosine_similarity(ref_centroid, cur_centroid), 8)
    centroid_l2_dist = round(
        math.sqrt(sum((a - b) ** 2 for a, b in zip(ref_centroid, cur_centroid))),
        8,
    )

    ref_sims = [_cosine_similarity(vec, ref_centroid) for vec in ref]
    cur_sims = [_cosine_similarity(vec, ref_centroid) for vec in cur]
    sim_report = compare_numeric(
        ref_sims,
        cur_sims,
        name=f"{name}.centroid_similarity",
        bins=bins,
        epsilon=epsilon,
        thresholds=thresh,
    )

    ref_norms = [_l2_norm(vec) for vec in ref]
    cur_norms = [_l2_norm(vec) for vec in cur]
    norm_report = compare_numeric(
        ref_norms,
        cur_norms,
        name=f"{name}.l2_norm",
        bins=bins,
        epsilon=epsilon,
        thresholds=thresh,
    )

    dim_psis: list[tuple[int, float, float]] = []
    for d in range(dim):
        ref_col = [vec[d] for vec in ref]
        cur_col = [vec[d] for vec in cur]
        col_rep = compare_numeric(
            ref_col,
            cur_col,
            name=f"{name}.dim_{d}",
            bins=bins,
            epsilon=epsilon,
            thresholds=thresh,
        )
        dim_psis.append((d, col_rep.psi, col_rep.kl_divergence))

    mean_dim_psi = round(sum(p for _, p, _ in dim_psis) / dim, 8)
    max_dim_psi = round(max(p for _, p, _ in dim_psis), 8)
    top_dims = tuple(
        {"dimension": d, "psi": p, "kl_divergence": k}
        for d, p, k in sorted(dim_psis, key=lambda item: (-item[1], item[0]))[:top_k_dimensions]
    )

    # Worst-case severity across centroid similarity drift, norm drift, and mean dimension PSI.
    candidates: list[Severity] = [
        sim_report.status,
        norm_report.status,
        thresh.classify(mean_dim_psi, 0.0),
    ]
    overall = max(candidates, key=lambda s: _SEVERITY_RANK[s])

    return EmbeddingDriftReport(
        name=name,
        dimension=dim,
        reference_count=len(ref),
        current_count=len(cur),
        centroid_cosine_distance=centroid_cos_dist,
        centroid_l2_distance=centroid_l2_dist,
        centroid_similarity_psi=sim_report.psi,
        centroid_similarity_kl=sim_report.kl_divergence,
        norm_psi=norm_report.psi,
        norm_kl=norm_report.kl_divergence,
        mean_dimension_psi=mean_dim_psi,
        max_dimension_psi=max_dim_psi,
        top_drifted_dimensions=top_dims,
        status=overall,
    )


@dataclass
class DriftSentinel:
    """Stateful monitor storing reference distributions for inputs, scores, and embeddings."""

    bins: int = 10
    strategy: BinStrategy = "quantile"
    epsilon: float = 1e-6
    thresholds: DriftThresholds = field(default_factory=DriftThresholds)
    _numeric_refs: dict[str, tuple[list[float], Literal["numeric", "score"]]] = field(
        default_factory=dict, init=False, repr=False
    )
    _categorical_refs: dict[str, list[str]] = field(
        default_factory=dict, init=False, repr=False
    )
    _embedding_refs: dict[str, list[list[float]]] = field(
        default_factory=dict, init=False, repr=False
    )

    def fit_numeric(
        self,
        name: str,
        values: Sequence[float],
        *,
        kind: Literal["numeric", "score"] = "numeric",
    ) -> None:
        """Register a reference numeric feature or model score distribution."""
        self._numeric_refs[name] = (_validate_numeric_series(values, name), kind)

    def fit_scores(self, name: str, scores: Sequence[float]) -> None:
        """Register a reference model score / probability distribution."""
        self.fit_numeric(name, scores, kind="score")

    def fit_categorical(self, name: str, values: Sequence[str]) -> None:
        """Register a reference categorical feature distribution."""
        if len(values) == 0:
            raise ValueError(f"{name} must contain at least one value.")
        self._categorical_refs[name] = [str(v) for v in values]

    def fit_embeddings(self, name: str, vectors: Sequence[Sequence[float]]) -> None:
        """Register a reference set of dense embedding vectors."""
        self._embedding_refs[name] = _validate_embeddings(vectors, name)

    def evaluate(
        self,
        *,
        numeric: Mapping[str, Sequence[float]] | None = None,
        scores: Mapping[str, Sequence[float]] | None = None,
        categorical: Mapping[str, Sequence[str]] | None = None,
        embeddings: Mapping[str, Sequence[Sequence[float]]] | None = None,
    ) -> DriftReport:
        """Evaluate incoming batches against registered reference distributions."""
        feature_reports: list[FeatureDriftReport] = []
        embedding_reports: list[EmbeddingDriftReport] = []

        for name, vals in (numeric or {}).items():
            if name not in self._numeric_refs:
                raise KeyError(f"Numeric feature {name!r} has no fitted reference.")
            ref_vals, kind = self._numeric_refs[name]
            feature_reports.append(
                compare_numeric(
                    ref_vals,
                    vals,
                    name=name,
                    kind=kind,
                    bins=self.bins,
                    strategy=self.strategy,
                    epsilon=self.epsilon,
                    thresholds=self.thresholds,
                )
            )

        for name, vals in (scores or {}).items():
            if name not in self._numeric_refs:
                raise KeyError(f"Score stream {name!r} has no fitted reference.")
            ref_vals, _ = self._numeric_refs[name]
            feature_reports.append(
                compare_numeric(
                    ref_vals,
                    vals,
                    name=name,
                    kind="score",
                    bins=self.bins,
                    strategy=self.strategy,
                    epsilon=self.epsilon,
                    thresholds=self.thresholds,
                )
            )

        for name, vals in (categorical or {}).items():
            if name not in self._categorical_refs:
                raise KeyError(f"Categorical feature {name!r} has no fitted reference.")
            feature_reports.append(
                compare_categorical(
                    self._categorical_refs[name],
                    vals,
                    name=name,
                    epsilon=self.epsilon,
                    thresholds=self.thresholds,
                )
            )

        for name, vecs in (embeddings or {}).items():
            if name not in self._embedding_refs:
                raise KeyError(f"Embedding stream {name!r} has no fitted reference.")
            embedding_reports.append(
                compare_embeddings(
                    self._embedding_refs[name],
                    vecs,
                    name=name,
                    bins=self.bins,
                    epsilon=self.epsilon,
                    thresholds=self.thresholds,
                )
            )

        if not feature_reports and not embedding_reports:
            raise ValueError("At least one feature, score, or embedding batch must be supplied.")

        severity_counts: dict[str, int] = {"stable": 0, "moderate": 0, "critical": 0}
        alerts: list[str] = []
        overall: Severity = "stable"

        for rep in feature_reports:
            severity_counts[rep.status] += 1
            if _SEVERITY_RANK[rep.status] > _SEVERITY_RANK[overall]:
                overall = rep.status
            if rep.status != "stable":
                alerts.append(
                    f"[{rep.status.upper()}] {rep.kind} '{rep.name}': "
                    f"PSI={rep.psi:.4f}, KL={rep.kl_divergence:.4f}"
                )

        for rep in embedding_reports:
            severity_counts[rep.status] += 1
            if _SEVERITY_RANK[rep.status] > _SEVERITY_RANK[overall]:
                overall = rep.status
            if rep.status != "stable":
                alerts.append(
                    f"[{rep.status.upper()}] embedding '{rep.name}': "
                    f"centroid_sim_PSI={rep.centroid_similarity_psi:.4f}, "
                    f"mean_dim_PSI={rep.mean_dimension_psi:.4f}"
                )

        return DriftReport(
            overall_status=overall,
            feature_count=len(feature_reports),
            embedding_count=len(embedding_reports),
            severity_counts=severity_counts,
            alerts=tuple(alerts),
            features=tuple(feature_reports),
            embeddings=tuple(embedding_reports),
        )
