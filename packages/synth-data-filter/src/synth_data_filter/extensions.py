"""Production extensions for synth-data-filter.

Provides:
1. LSH-banded MinHash near-duplicate clustering with Union-Find connected
   components and complexity-ranked representative selection.
2. Exact corpus Self-BLEU and progressive Self-BLEU diversity curves using
   O(N * L log N) n-gram max-count indexing.
3. Stratified difficulty-bin balancing with Hamilton largest-remainder quota
   allocation, domain round-robin ordering, and shortfall redistribution.
4. Deterministic scale/stress benchmark (`run_benchmark`) emitting JSON receipts.
"""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
import math
import random
import time
from typing import Any, Callable, Sequence

from synth_data_filter.core import (
    FilterConfig,
    Sample,
    _hash_coefficients,
    compute_minhash_signature,
    estimate_jaccard,
    exact_jaccard,
    extract_ngrams,
    filter_dataset,
    score_complexity,
    tokenize_words,
)


# ---------------------------------------------------------------------------
# 1. LSH-banded MinHash Near-Duplicate Clustering
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class NearDuplicateCluster:
    """A connected component of near-duplicate samples."""

    cluster_id: int
    representative_id: str
    member_ids: tuple[str, ...]
    size: int
    mean_intra_jaccard: float


@dataclass(frozen=True)
class ClusteringReport:
    """Structured report for LSH-banded MinHash near-duplicate clustering."""

    total_samples: int
    num_clusters: int
    num_duplicate_clusters: int
    dedup_reduction_ratio: float
    candidate_pairs_evaluated: int
    total_possible_pairs: int
    pruning_ratio: float
    clusters: list[NearDuplicateCluster]

    def to_dict(self) -> dict[str, Any]:
        """Convert report to a deterministic JSON-serializable dictionary."""
        return asdict(self)


class _DisjointSet:
    """Union-Find with path compression and union by rank."""

    def __init__(self, size: int) -> None:
        self._parent = list(range(size))
        self._rank = [0] * size

    def find(self, x: int) -> int:
        while self._parent[x] != x:
            self._parent[x] = self._parent[self._parent[x]]
            x = self._parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra = self.find(a)
        rb = self.find(b)
        if ra == rb:
            return
        if self._rank[ra] < self._rank[rb]:
            ra, rb = rb, ra
        self._parent[rb] = ra
        if self._rank[ra] == self._rank[rb]:
            self._rank[ra] += 1


def cluster_near_duplicates(
    samples: Sequence[Sample],
    *,
    ngram_size: int = 3,
    num_hashes: int = 64,
    num_bands: int = 16,
    jaccard_threshold: float = 0.72,
    verify_exact: bool = True,
) -> ClusteringReport:
    """Cluster near-duplicate samples via LSH-banded MinHash + Union-Find.

    Candidate pairs are generated exclusively from shared LSH band buckets,
    avoiding O(N^2) pairwise comparisons. Verified edges form connected
    components, and each cluster selects the highest-complexity sample
    (tie-broken by lexicographical ``sample_id``) as its representative.
    """
    if ngram_size < 1:
        raise ValueError("ngram_size must be >= 1")
    if num_hashes < 1 or num_bands < 1 or num_hashes % num_bands != 0:
        raise ValueError("num_hashes must be positive and evenly divisible by num_bands")
    if not (0.0 < jaccard_threshold <= 1.0):
        raise ValueError("jaccard_threshold must be in (0.0, 1.0]")

    n = len(samples)
    if n == 0:
        return ClusteringReport(
            total_samples=0,
            num_clusters=0,
            num_duplicate_clusters=0,
            dedup_reduction_ratio=0.0,
            candidate_pairs_evaluated=0,
            total_possible_pairs=0,
            pruning_ratio=0.0,
            clusters=[],
        )

    seen_ids: set[str] = set()
    for sample in samples:
        if sample.sample_id in seen_ids:
            raise ValueError(f"Duplicate sample_id detected: '{sample.sample_id}'")
        seen_ids.add(sample.sample_id)

    coefficients = _hash_coefficients(num_hashes)
    rows_per_band = num_hashes // num_bands

    ngrams_list: list[set[str]] = []
    signatures: list[tuple[int, ...]] = []
    complexity_scores: list[float] = []
    buckets: list[dict[tuple[int, ...], list[int]]] = [
        defaultdict(list) for _ in range(num_bands)
    ]

    for idx, sample in enumerate(samples):
        ngrams = extract_ngrams(sample.text, ngram_size=ngram_size)
        sig = compute_minhash_signature(
            ngrams,
            num_hashes=num_hashes,
            coefficients=coefficients,
        )
        ngrams_list.append(ngrams)
        signatures.append(sig)
        complexity_scores.append(score_complexity(sample.text, ngram_size=ngram_size).score)

        for band_idx in range(num_bands):
            start = band_idx * rows_per_band
            band_key = sig[start : start + rows_per_band]
            buckets[band_idx][band_key].append(idx)

    # Collect unique candidate pairs from band collisions.
    candidate_pairs: set[tuple[int, int]] = set()
    for band_table in buckets:
        for members in band_table.values():
            if len(members) < 2:
                continue
            for i_pos in range(len(members)):
                left = members[i_pos]
                for j_pos in range(i_pos + 1, len(members)):
                    right = members[j_pos]
                    pair = (left, right) if left < right else (right, left)
                    candidate_pairs.add(pair)

    dsu = _DisjointSet(n)
    for left, right in sorted(candidate_pairs):
        if verify_exact:
            sim = exact_jaccard(ngrams_list[left], ngrams_list[right])
        else:
            sim = estimate_jaccard(signatures[left], signatures[right])
        if sim >= jaccard_threshold:
            dsu.union(left, right)

    components: dict[int, list[int]] = defaultdict(list)
    for idx in range(n):
        components[dsu.find(idx)].append(idx)

    # Sort clusters deterministically by (descending size, smallest sample_id).
    sorted_groups = sorted(
        components.values(),
        key=lambda idxs: (-len(idxs), min(samples[i].sample_id for i in idxs)),
    )

    clusters: list[NearDuplicateCluster] = []
    for cluster_idx, member_indices in enumerate(sorted_groups):
        # Representative: highest complexity score, tie-break smallest sample_id.
        rep_idx = max(
            member_indices,
            key=lambda i: (complexity_scores[i], _InvertOrder(samples[i].sample_id)),
        )
        rep_ngrams = ngrams_list[rep_idx]
        if len(member_indices) == 1:
            mean_sim = 1.0
        else:
            sims = [
                exact_jaccard(rep_ngrams, ngrams_list[i])
                for i in member_indices
                if i != rep_idx
            ]
            mean_sim = sum(sims) / len(sims)

        member_ids = tuple(sorted(samples[i].sample_id for i in member_indices))
        clusters.append(
            NearDuplicateCluster(
                cluster_id=cluster_idx,
                representative_id=samples[rep_idx].sample_id,
                member_ids=member_ids,
                size=len(member_ids),
                mean_intra_jaccard=round(mean_sim, 4),
            )
        )

    total_possible = n * (n - 1) // 2
    evaluated = len(candidate_pairs)
    pruning_ratio = (
        round(1.0 - (evaluated / total_possible), 4) if total_possible > 0 else 0.0
    )
    num_clusters = len(clusters)
    num_dup_clusters = sum(1 for c in clusters if c.size > 1)
    reduction_ratio = round((n - num_clusters) / n, 4) if n > 0 else 0.0

    return ClusteringReport(
        total_samples=n,
        num_clusters=num_clusters,
        num_duplicate_clusters=num_dup_clusters,
        dedup_reduction_ratio=reduction_ratio,
        candidate_pairs_evaluated=evaluated,
        total_possible_pairs=total_possible,
        pruning_ratio=pruning_ratio,
        clusters=clusters,
    )


class _InvertOrder:
    """Helper to reverse lexicographical ordering inside max()."""

    __slots__ = ("value",)

    def __init__(self, value: str) -> None:
        self.value = value

    def __lt__(self, other: _InvertOrder) -> bool:
        return self.value > other.value

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, _InvertOrder):
            return NotImplemented
        return self.value == other.value


# ---------------------------------------------------------------------------
# 2. Self-BLEU Diversity Curve
# ---------------------------------------------------------------------------


def _ngram_counts(tokens: Sequence[str], n: int) -> Counter[tuple[str, ...]]:
    if len(tokens) < n:
        return Counter()
    return Counter(tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1))


def _closest_reference_length(hyp_len: int, ref_lengths: Sequence[int]) -> int:
    """Return reference length closest to hyp_len (tie-break shorter)."""
    best = ref_lengths[0]
    best_diff = abs(best - hyp_len)
    for r_len in ref_lengths[1:]:
        diff = abs(r_len - hyp_len)
        if diff < best_diff or (diff == best_diff and r_len < best):
            best = r_len
            best_diff = diff
    return best


def sentence_bleu(
    hypothesis_tokens: Sequence[str],
    reference_tokens_list: Sequence[Sequence[str]],
    *,
    max_n: int = 4,
    smoothing: float = 1e-9,
) -> float:
    """Compute smoothed multi-reference sentence BLEU in [0.0, 1.0]."""
    if max_n < 1:
        raise ValueError("max_n must be >= 1")
    if smoothing <= 0.0:
        raise ValueError("smoothing must be > 0.0")
    hyp_len = len(hypothesis_tokens)
    if hyp_len == 0 or not reference_tokens_list:
        return 0.0

    effective_n = min(max_n, hyp_len)
    log_precision_sum = 0.0

    for order in range(1, effective_n + 1):
        hyp_counts = _ngram_counts(hypothesis_tokens, order)
        denom = sum(hyp_counts.values())
        if denom == 0:
            precision = smoothing
        else:
            max_ref: dict[tuple[str, ...], int] = {}
            for ref in reference_tokens_list:
                ref_counts = _ngram_counts(ref, order)
                for gram, cnt in ref_counts.items():
                    if cnt > max_ref.get(gram, 0):
                        max_ref[gram] = cnt
            clipped = sum(
                min(cnt, max_ref.get(gram, 0)) for gram, cnt in hyp_counts.items()
            )
            precision = (clipped / denom) if clipped > 0 else (smoothing / denom)
        log_precision_sum += math.log(precision)

    ref_len = _closest_reference_length(
        hyp_len, [len(ref) for ref in reference_tokens_list]
    )
    if hyp_len > ref_len:
        bp = 1.0
    else:
        bp = math.exp(1.0 - (ref_len / hyp_len)) if hyp_len > 0 else 0.0

    score = bp * math.exp(log_precision_sum / effective_n)
    return max(0.0, min(1.0, score))


def compute_self_bleu(
    texts: Sequence[str],
    *,
    max_n: int = 4,
    smoothing: float = 1e-9,
) -> float:
    """Compute exact corpus Self-BLEU in O(N * L log N) time.

    Each document is evaluated against all other N - 1 documents as references.
    Lower values indicate higher lexical diversity across the corpus.
    """
    if max_n < 1:
        raise ValueError("max_n must be >= 1")
    if smoothing <= 0.0:
        raise ValueError("smoothing must be > 0.0")

    n_docs = len(texts)
    if n_docs < 2:
        return 0.0

    tokenized = [tokenize_words(text) for text in texts]
    lengths = [len(toks) for toks in tokenized]
    length_counts = Counter(lengths)
    sorted_unique_lengths = sorted(length_counts.keys())

    # Precompute per-document n-gram counts and global top-2 counts per n-gram.
    # For any doc i, max_{j != i} count_j(g) is top1_count if top1_doc != i else top2_count.
    doc_ngrams: list[list[Counter[tuple[str, ...]]]] = [
        [] for _ in range(max_n + 1)
    ]
    top_counts: list[dict[tuple[str, ...], list[int]]] = [
        {} for _ in range(max_n + 1)
    ]  # gram -> [top1_cnt, top1_doc, top2_cnt]

    for order in range(1, max_n + 1):
        order_docs = doc_ngrams[order]
        order_top = top_counts[order]
        for doc_idx, toks in enumerate(tokenized):
            counts = _ngram_counts(toks, order)
            order_docs.append(counts)
            for gram, cnt in counts.items():
                entry = order_top.get(gram)
                if entry is None:
                    order_top[gram] = [cnt, doc_idx, 0]
                elif cnt > entry[0]:
                    entry[2] = entry[0]
                    entry[0] = cnt
                    entry[1] = doc_idx
                elif cnt > entry[2]:
                    entry[2] = cnt

    def _closest_other_length(hyp_len: int) -> int:
        if length_counts[hyp_len] >= 2:
            return hyp_len
        pos = bisect_left(sorted_unique_lengths, hyp_len)
        candidates: list[int] = []
        if pos > 0:
            candidates.append(sorted_unique_lengths[pos - 1])
        if pos + 1 < len(sorted_unique_lengths):
            candidates.append(sorted_unique_lengths[pos + 1])
        return _closest_reference_length(hyp_len, candidates)

    total_bleu = 0.0
    for doc_idx, toks in enumerate(tokenized):
        hyp_len = lengths[doc_idx]
        if hyp_len == 0:
            continue
        effective_n = min(max_n, hyp_len)
        log_prec_sum = 0.0
        for order in range(1, effective_n + 1):
            hyp_counts = doc_ngrams[order][doc_idx]
            denom = sum(hyp_counts.values())
            if denom == 0:
                precision = smoothing
            else:
                order_top = top_counts[order]
                clipped = 0
                for gram, cnt in hyp_counts.items():
                    top1_cnt, top1_doc, top2_cnt = order_top[gram]
                    ref_max = top2_cnt if top1_doc == doc_idx else top1_cnt
                    if ref_max > 0:
                        clipped += cnt if cnt < ref_max else ref_max
                precision = (clipped / denom) if clipped > 0 else (smoothing / denom)
            log_prec_sum += math.log(precision)

        ref_len = _closest_other_length(hyp_len)
        bp = 1.0 if hyp_len > ref_len else math.exp(1.0 - (ref_len / hyp_len))
        doc_score = bp * math.exp(log_prec_sum / effective_n)
        total_bleu += max(0.0, min(1.0, doc_score))

    return round(total_bleu / n_docs, 4)


@dataclass(frozen=True)
class DiversityCurvePoint:
    """Single measurement point along a progressive Self-BLEU diversity curve."""

    subset_size: int
    self_bleu: float
    unique_ngram_ratio: float
    mean_complexity: float


@dataclass(frozen=True)
class DiversityCurveReport:
    """Progressive diversity telemetry across increasing dataset prefixes."""

    max_n: int
    points: list[DiversityCurvePoint]
    final_self_bleu: float
    diversity_index: float

    def to_dict(self) -> dict[str, Any]:
        """Convert report to a deterministic JSON-serializable dictionary."""
        return asdict(self)


def compute_self_bleu_curve(
    samples: Sequence[Sample],
    *,
    checkpoints: Sequence[int] | None = None,
    max_n: int = 4,
    ngram_size: int = 3,
) -> DiversityCurveReport:
    """Evaluate Self-BLEU, unique n-gram ratio, and complexity along a prefix curve."""
    if max_n < 1:
        raise ValueError("max_n must be >= 1")
    if ngram_size < 1:
        raise ValueError("ngram_size must be >= 1")

    total = len(samples)
    if total == 0:
        return DiversityCurveReport(
            max_n=max_n,
            points=[],
            final_self_bleu=0.0,
            diversity_index=1.0,
        )

    if checkpoints is None:
        if total <= 4:
            resolved = [total]
        else:
            step = max(2, total // 5)
            resolved = list(range(step, total, step))
            if not resolved or resolved[-1] != total:
                resolved.append(total)
    else:
        resolved = sorted({c for c in checkpoints if 1 <= c <= total})
        if not resolved:
            raise ValueError("checkpoints must contain at least one size in [1, len(samples)]")

    texts = [s.text for s in samples]
    complexities = [score_complexity(t, ngram_size=ngram_size).score for t in texts]
    token_lists = [tokenize_words(t) for t in texts]

    points: list[DiversityCurvePoint] = []
    for k in resolved:
        sb = compute_self_bleu(texts[:k], max_n=max_n)
        total_ngrams = 0
        unique_ngrams: set[tuple[str, ...]] = set()
        for toks in token_lists[:k]:
            if len(toks) >= ngram_size:
                for idx in range(len(toks) - ngram_size + 1):
                    total_ngrams += 1
                    unique_ngrams.add(tuple(toks[idx : idx + ngram_size]))
        unique_ratio = round(len(unique_ngrams) / total_ngrams, 4) if total_ngrams > 0 else 0.0
        mean_comp = round(sum(complexities[:k]) / k, 4)
        points.append(
            DiversityCurvePoint(
                subset_size=k,
                self_bleu=sb,
                unique_ngram_ratio=unique_ratio,
                mean_complexity=mean_comp,
            )
        )

    final_sb = points[-1].self_bleu
    return DiversityCurveReport(
        max_n=max_n,
        points=points,
        final_self_bleu=final_sb,
        diversity_index=round(max(0.0, 1.0 - final_sb), 4),
    )


# ---------------------------------------------------------------------------
# 3. Stratified Difficulty-Bin Balancer
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DifficultyBinSpec:
    """Definition of a difficulty stratum over complexity scores in [0.0, 1.0]."""

    name: str
    min_score: float
    max_score: float
    target_weight: float

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("DifficultyBinSpec name must be non-empty")
        if not (0.0 <= self.min_score <= self.max_score <= 1.0):
            raise ValueError("min_score and max_score must satisfy 0.0 <= min <= max <= 1.0")
        if self.target_weight < 0.0:
            raise ValueError("target_weight must be >= 0.0")


DEFAULT_DIFFICULTY_BINS: tuple[DifficultyBinSpec, ...] = (
    DifficultyBinSpec(name="easy", min_score=0.0, max_score=0.45, target_weight=0.25),
    DifficultyBinSpec(name="medium", min_score=0.45, max_score=0.70, target_weight=0.45),
    DifficultyBinSpec(name="hard", min_score=0.70, max_score=1.0, target_weight=0.30),
)


@dataclass(frozen=True)
class BinAllocation:
    """Selection audit for a single difficulty stratum."""

    bin_name: str
    available: int
    target_quota: int
    selected: int
    shortfall: int
    mean_score: float


@dataclass(frozen=True)
class StratifiedBalanceReport:
    """Structured report for stratified difficulty-bin balancing."""

    total_input: int
    total_selected: int
    budget: int
    bins: list[BinAllocation]
    selected_ids: list[str]
    dropped_ids: list[str]
    balance_l1_error: float

    def to_dict(self) -> dict[str, Any]:
        """Convert report to a deterministic JSON-serializable dictionary."""
        return asdict(self)


def _apportion_quotas(weights: Sequence[float], total_slots: int) -> list[int]:
    """Hamilton (largest-remainder) integer apportionment summing to total_slots."""
    weight_sum = sum(weights)
    if weight_sum <= 0.0:
        raise ValueError("Sum of bin target_weight values must be > 0.0")
    exact = [(w / weight_sum) * total_slots for w in weights]
    floors = [math.floor(val) for val in exact]
    remainder = total_slots - sum(floors)
    order = sorted(
        range(len(weights)),
        key=lambda idx: (-(exact[idx] - floors[idx]), idx),
    )
    for idx in order[:remainder]:
        floors[idx] += 1
    return floors


def _domain_round_robin(
    items: Sequence[tuple[Sample, float]],
) -> list[tuple[Sample, float]]:
    """Order items within a bin by round-robin across domains, highest score first."""
    by_domain: dict[str, list[tuple[Sample, float]]] = defaultdict(list)
    for sample, score in items:
        by_domain[sample.domain].append((sample, score))
    for domain in by_domain:
        by_domain[domain].sort(key=lambda pair: (-pair[1], pair[0].sample_id))

    domain_keys = sorted(by_domain.keys())
    ordered: list[tuple[Sample, float]] = []
    pos = 0
    while True:
        added = False
        for domain in domain_keys:
            bucket = by_domain[domain]
            if pos < len(bucket):
                ordered.append(bucket[pos])
                added = True
        if not added:
            break
        pos += 1
    return ordered


def balance_difficulty_bins(
    samples: Sequence[Sample],
    budget: int,
    *,
    bins: Sequence[DifficultyBinSpec] | None = None,
    ngram_size: int = 3,
    score_fn: Callable[[Sample], float] | None = None,
    allow_redistribution: bool = True,
) -> StratifiedBalanceReport:
    """Select a difficulty-stratified subset matching target bin weights.

    Samples are assigned to difficulty bins based on their complexity score
    (or custom ``score_fn``). Quotas are apportioned via largest-remainder
    allocation, and within each bin samples are ordered via domain round-robin
    (highest complexity first). When ``allow_redistribution`` is True, any
    shortfall in under-populated bins is redistributed to bins with remaining
    capacity in proportion to their target weights.
    """
    if budget < 1:
        raise ValueError("budget must be >= 1")
    bin_specs = list(bins) if bins is not None else list(DEFAULT_DIFFICULTY_BINS)
    if not bin_specs:
        raise ValueError("bins must be non-empty")

    names = [b.name for b in bin_specs]
    if len(set(names)) != len(names):
        raise ValueError("DifficultyBinSpec names must be unique")

    weight_sum = sum(b.target_weight for b in bin_specs)
    if weight_sum <= 0.0:
        raise ValueError("Sum of bin target_weight values must be > 0.0")
    norm_weights = [b.target_weight / weight_sum for b in bin_specs]

    if not samples:
        return StratifiedBalanceReport(
            total_input=0,
            total_selected=0,
            budget=budget,
            bins=[
                BinAllocation(
                    bin_name=b.name,
                    available=0,
                    target_quota=0,
                    selected=0,
                    shortfall=0,
                    mean_score=0.0,
                )
                for b in bin_specs
            ],
            selected_ids=[],
            dropped_ids=[],
            balance_l1_error=0.0,
        )

    # Assign each sample to the first matching bin (last bin inclusive of max_score).
    binned: list[list[tuple[Sample, float]]] = [[] for _ in bin_specs]
    unassigned_ids: list[str] = []
    last_idx = len(bin_specs) - 1

    for sample in samples:
        score = (
            float(score_fn(sample))
            if score_fn is not None
            else score_complexity(sample.text, ngram_size=ngram_size).score
        )
        score = max(0.0, min(1.0, score))
        placed = False
        for idx, spec in enumerate(bin_specs):
            upper_ok = score <= spec.max_score if idx == last_idx else score < spec.max_score
            if spec.min_score <= score and upper_ok:
                binned[idx].append((sample, score))
                placed = True
                break
        if not placed:
            unassigned_ids.append(sample.sample_id)

    ordered_bins = [_domain_round_robin(items) for items in binned]
    effective_budget = min(budget, sum(len(b) for b in ordered_bins))
    target_quotas = _apportion_quotas(norm_weights, effective_budget)

    takes = [min(len(ordered_bins[i]), target_quotas[i]) for i in range(len(bin_specs))]
    shortfalls = [max(0, target_quotas[i] - takes[i]) for i in range(len(bin_specs))]

    if allow_redistribution:
        remaining_slots = effective_budget - sum(takes)
        while remaining_slots > 0:
            eligible = [
                i for i in range(len(bin_specs)) if takes[i] < len(ordered_bins[i])
            ]
            if not eligible:
                break
            # Give next slot to eligible bin with largest positive (weight - achieved_share)
            # or highest target weight, breaking ties by bin index.
            total_taken = max(1, sum(takes))
            best_idx = max(
                eligible,
                key=lambda i: (norm_weights[i] - (takes[i] / total_taken), -i),
            )
            takes[best_idx] += 1
            remaining_slots -= 1

    selected_ids: list[str] = []
    dropped_ids: list[str] = list(unassigned_ids)
    allocations: list[BinAllocation] = []

    for idx, spec in enumerate(bin_specs):
        chosen = ordered_bins[idx][: takes[idx]]
        dropped = ordered_bins[idx][takes[idx] :]
        selected_ids.extend(sample.sample_id for sample, _ in chosen)
        dropped_ids.extend(sample.sample_id for sample, _ in dropped)
        mean_score = (
            round(sum(score for _, score in chosen) / len(chosen), 4)
            if chosen
            else 0.0
        )
        allocations.append(
            BinAllocation(
                bin_name=spec.name,
                available=len(ordered_bins[idx]),
                target_quota=target_quotas[idx],
                selected=len(chosen),
                shortfall=shortfalls[idx],
                mean_score=mean_score,
            )
        )

    total_selected = len(selected_ids)
    if total_selected > 0:
        l1_err = sum(
            abs((allocations[i].selected / total_selected) - norm_weights[i])
            for i in range(len(bin_specs))
        )
    else:
        l1_err = 0.0

    return StratifiedBalanceReport(
        total_input=len(samples),
        total_selected=total_selected,
        budget=budget,
        bins=allocations,
        selected_ids=selected_ids,
        dropped_ids=dropped_ids,
        balance_l1_error=round(l1_err, 4),
    )


# ---------------------------------------------------------------------------
# 4. Deterministic Scale/Stress Benchmark
# ---------------------------------------------------------------------------


def _generate_benchmark_samples(num_samples: int, seed: int = 42) -> list[Sample]:
    """Generate a deterministic synthetic corpus spanning domains and difficulties."""
    rng = random.Random(seed)
    domains = ("code", "math", "reasoning", "science")

    vocab_pools: dict[str, tuple[str, ...]] = {
        "code": (
            "function", "iterator", "hashtable", "binary", "heap", "graph",
            "topological", "mergesort", "recursion", "pointer", "cache",
            "latency", "throughput", "concurrency", "mutex", "serialization",
            "protocol", "compiler", "bytecode", "allocator", "shard", "index",
            "btree", "raft", "consensus", "checksum", "pipeline", "scheduler",
        ),
        "math": (
            "integral", "derivative", "eigenvalue", "matrix", "determinant",
            "polynomial", "convergence", "topology", "manifold", "isomorphism",
            "bijection", "induction", "combinatorics", "modular", "prime",
            "laplacian", "fourier", "hilbert", "convex", "gradient", "hessian",
            "simplex", "martingale", "variance", "covariance", "asymptotic",
            "recurrence", "generating",
        ),
        "reasoning": (
            "warehouse", "schedule", "constraint", "allocation", "capacity",
            "inventory", "routing", "bottleneck", "threshold", "deadline",
            "sequence", "priority", "dependency", "dispatch", "transit",
            "auditor", "ledger", "balance", "forecast", "scenario", "contingency",
            "fallback", "verification", "invariant", "partition", "quorum",
            "escalation", "mitigation",
        ),
        "science": (
            "thermodynamics", "entropy", "enthalpy", "catalyst", "polymer",
            "crystal", "lattice", "isotope", "photon", "diffraction", "spectrum",
            "mitochondria", "ribosome", "transcription", "membrane", "osmosis",
            "electrolyte", "viscosity", "refraction", "magnetism", "plasma",
            "convection", "tectonic", "atmosphere", "chloroplast", "enzyme",
            "kinetics", "equilibrium",
        ),
    }

    samples: list[Sample] = []
    base_texts: list[tuple[str, str]] = []

    for idx in range(num_samples):
        domain = domains[idx % len(domains)]
        pool = vocab_pools[domain]
        kind = idx % 10

        if kind == 0 and base_texts:
            # Exact duplicate of an earlier sample
            orig_domain, orig_text = base_texts[idx % len(base_texts)]
            samples.append(
                Sample(sample_id=f"bench-{idx:04d}", domain=orig_domain, text=orig_text)
            )
            continue

        if kind == 1 and base_texts:
            # Near-duplicate: append a short tail phrase to an earlier sample
            orig_domain, orig_text = base_texts[(idx * 3) % len(base_texts)]
            near_text = f"{orig_text} Verify edge case {idx}."
            samples.append(
                Sample(sample_id=f"bench-{idx:04d}", domain=orig_domain, text=near_text)
            )
            continue

        if kind == 2:
            # Repetitive low-quality loop
            phrase = f"The {domain} output is valid and checked. "
            samples.append(
                Sample(sample_id=f"bench-{idx:04d}", domain=domain, text=phrase * 5)
            )
            continue

        if kind == 3 or kind == 4:
            # Easy difficulty sample (single short clause, simple short words, complexity ~0.32-0.43)
            short_words = ("cat", "dog", "box", "run", "set", "map", "log", "key", "bit", "tag")
            picked = [short_words[(idx + k) % len(short_words)] for k in range(6)]
            text = f"note on {picked[0]} {picked[1]} {picked[2]} {picked[3]} {picked[4]} {picked[5]}"
        elif kind in (5, 6, 7):
            # Medium difficulty sample (single sentence, no digits/symbols, complexity ~0.50-0.65)
            words = rng.sample(pool, 12)
            text = f"explain {domain} {' '.join(words)}"
        else:
            # Hard difficulty sample (multi-sentence, numbers, symbols, rich lexicon, complexity >= 0.72)
            words = rng.sample(pool, 22)
            text = (
                f"Problem {idx + 1} ({domain}): Given {words[0]}={idx + 7} and "
                f"{words[1]}={idx % 13 + 2}, prove that {words[2]}({words[3]}) <= "
                f"{words[4]} + {words[5]}. First, transform {' '.join(words[6:11])}; "
                f"second, bound {' '.join(words[11:16])} using O(n log n) steps; "
                f"finally, verify {' '.join(words[16:22])} == 1.0."
            )

        base_texts.append((domain, text))
        samples.append(Sample(sample_id=f"bench-{idx:04d}", domain=domain, text=text))

    return samples


def run_benchmark(
    *,
    num_samples: int = 48,
    budget: int = 18,
    seed: int = 42,
) -> dict[str, Any]:
    """Run a deterministic scale/stress benchmark across all pipeline extensions."""
    if num_samples < 4:
        raise ValueError("num_samples must be >= 4")
    if budget < 1:
        raise ValueError("budget must be >= 1")

    t_total_start = time.perf_counter()
    samples = _generate_benchmark_samples(num_samples=num_samples, seed=seed)

    # 1. Full 5-stage filter pipeline
    t0 = time.perf_counter()
    filter_report = filter_dataset(
        samples,
        config=FilterConfig(
            num_hashes=32,
            num_bands=8,
            diversity_budget=min(budget, num_samples),
            max_domain_share=0.35,
        ),
    )
    t_filter_ms = (time.perf_counter() - t0) * 1000.0

    # 2. LSH-banded MinHash near-duplicate clustering
    t0 = time.perf_counter()
    cluster_report = cluster_near_duplicates(
        samples,
        num_hashes=32,
        num_bands=8,
        jaccard_threshold=0.72,
    )
    t_cluster_ms = (time.perf_counter() - t0) * 1000.0

    # 3. Self-BLEU diversity curve on deduplicated representatives
    rep_lookup = {s.sample_id: s for s in samples}
    representatives = [rep_lookup[c.representative_id] for c in cluster_report.clusters]
    t0 = time.perf_counter()
    curve_report = compute_self_bleu_curve(representatives, max_n=4)
    t_bleu_ms = (time.perf_counter() - t0) * 1000.0

    # 4. Stratified difficulty-bin balancer
    t0 = time.perf_counter()
    balance_report = balance_difficulty_bins(
        representatives,
        budget=min(budget, len(representatives)),
    )
    t_balance_ms = (time.perf_counter() - t0) * 1000.0

    total_ms = (time.perf_counter() - t_total_start) * 1000.0
    throughput = round(num_samples / (total_ms / 1000.0), 2) if total_ms > 0 else 0.0

    return {
        "benchmark": "synth-data-filter",
        "num_samples": num_samples,
        "budget": budget,
        "seed": seed,
        "timings_ms": {
            "filter_pipeline_ms": round(t_filter_ms, 3),
            "lsh_clustering_ms": round(t_cluster_ms, 3),
            "self_bleu_curve_ms": round(t_bleu_ms, 3),
            "stratified_balance_ms": round(t_balance_ms, 3),
            "total_ms": round(total_ms, 3),
        },
        "throughput_samples_per_sec": throughput,
        "receipts": {
            "filter_kept": filter_report.total_kept,
            "filter_rejected": filter_report.total_rejected,
            "clusters_found": cluster_report.num_clusters,
            "duplicate_clusters": cluster_report.num_duplicate_clusters,
            "lsh_pruning_ratio": cluster_report.pruning_ratio,
            "curve_points": len(curve_report.points),
            "final_self_bleu": curve_report.final_self_bleu,
            "diversity_index": curve_report.diversity_index,
            "stratified_selected": balance_report.total_selected,
            "balance_l1_error": balance_report.balance_l1_error,
        },
    }
