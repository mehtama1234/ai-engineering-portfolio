"""Core algorithms for multi-stage synthetic dataset filtering.

Pipeline stages:
1. Quality gate: rejects empty, too-short, or token-sparse samples.
2. Exact deduplication: SHA-256 over whitespace-normalized lowercase text.
3. Near-deduplication: deterministic MinHash signatures with LSH banding.
4. Complexity & repetition scoring: lexical diversity, character entropy,
   structural variety, and n-gram repetition ratio.
5. Diversity & domain balance selection: greedy farthest-point selection
   combining Jaccard novelty distance, complexity score, and domain caps.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
import hashlib
import math
import re
from typing import Any, Sequence

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+|[^\sA-Za-z0-9_]")
_WORD_RE = re.compile(r"[A-Za-z0-9_]+")
_SENTENCE_SPLIT_RE = re.compile(r"[.!?;\n]+")

# 2^61 - 1, a Mersenne prime suitable for universal hashing without overflow issues.
_MERSENNE_61 = (1 << 61) - 1


@dataclass(frozen=True)
class Sample:
    """A single synthetic dataset record."""

    sample_id: str
    text: str
    domain: str = "general"
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.sample_id or not self.sample_id.strip():
            raise ValueError("sample_id must be a non-empty string")
        if not isinstance(self.text, str):
            raise ValueError("text must be a string")
        if not self.domain or not self.domain.strip():
            raise ValueError("domain must be a non-empty string")


@dataclass(frozen=True)
class FilterConfig:
    """Configuration for the multi-stage synthetic data filter."""

    min_chars: int = 24
    min_tokens: int = 6
    ngram_size: int = 3
    num_hashes: int = 64
    num_bands: int = 16
    jaccard_threshold: float = 0.72
    min_complexity: float = 0.30
    max_repetition_ratio: float = 0.40
    diversity_budget: int | None = None
    max_domain_share: float = 1.0
    novelty_weight: float = 0.65

    def __post_init__(self) -> None:
        if self.min_chars < 0:
            raise ValueError("min_chars must be >= 0")
        if self.min_tokens < 0:
            raise ValueError("min_tokens must be >= 0")
        if self.ngram_size < 1:
            raise ValueError("ngram_size must be >= 1")
        if self.num_hashes < 1:
            raise ValueError("num_hashes must be >= 1")
        if self.num_bands < 1:
            raise ValueError("num_bands must be >= 1")
        if self.num_hashes % self.num_bands != 0:
            raise ValueError("num_hashes must be evenly divisible by num_bands")
        if not (0.0 < self.jaccard_threshold <= 1.0):
            raise ValueError("jaccard_threshold must be in (0.0, 1.0]")
        if not (0.0 <= self.min_complexity <= 1.0):
            raise ValueError("min_complexity must be in [0.0, 1.0]")
        if not (0.0 <= self.max_repetition_ratio <= 1.0):
            raise ValueError("max_repetition_ratio must be in [0.0, 1.0]")
        if self.diversity_budget is not None and self.diversity_budget < 1:
            raise ValueError("diversity_budget must be >= 1 when provided")
        if not (0.0 < self.max_domain_share <= 1.0):
            raise ValueError("max_domain_share must be in (0.0, 1.0]")
        if not (0.0 <= self.novelty_weight <= 1.0):
            raise ValueError("novelty_weight must be in [0.0, 1.0]")


@dataclass(frozen=True)
class ComplexityBreakdown:
    """Interpretable complexity metrics for a single text sample."""

    token_count: int
    unique_token_ratio: float
    char_entropy: float
    avg_token_length: float
    structural_signals: float
    repetition_ratio: float
    score: float


@dataclass(frozen=True)
class RejectedSample:
    """Audit record for a sample removed during filtering."""

    sample_id: str
    stage: str
    reason: str
    duplicate_of: str | None = None
    similarity: float | None = None
    complexity_score: float | None = None


@dataclass(frozen=True)
class KeptSample:
    """Audit record for a sample retained after all filter stages."""

    sample_id: str
    domain: str
    complexity: ComplexityBreakdown
    novelty_distance: float


@dataclass(frozen=True)
class FilterReport:
    """Structured, JSON-serializable report for a complete filter run."""

    total_input: int
    total_kept: int
    total_rejected: int
    stage_counts: dict[str, int]
    domain_distribution: dict[str, int]
    mean_complexity: float
    mean_novelty_distance: float
    kept: list[KeptSample]
    rejected: list[RejectedSample]

    def to_dict(self) -> dict[str, Any]:
        """Convert the report into a deterministic JSON-serializable dictionary."""
        return asdict(self)


def normalize_text(text: str) -> str:
    """Collapse whitespace and lowercase text for canonical comparison."""
    return " ".join(text.lower().split())


def tokenize_words(text: str) -> list[str]:
    """Extract lowercase alphanumeric/underscore word tokens."""
    return [match.lower() for match in _WORD_RE.findall(text)]


def extract_ngrams(text: str, ngram_size: int = 3) -> set[str]:
    """Extract a set of deterministic word n-grams (with character fallback)."""
    if ngram_size < 1:
        raise ValueError("ngram_size must be >= 1")
    words = tokenize_words(text)
    if len(words) >= ngram_size:
        return {
            " ".join(words[idx : idx + ngram_size])
            for idx in range(len(words) - ngram_size + 1)
        }
    normalized = normalize_text(text)
    if not normalized:
        return set()
    if len(normalized) <= ngram_size:
        return {normalized}
    return {
        normalized[idx : idx + ngram_size]
        for idx in range(len(normalized) - ngram_size + 1)
    }


def _hash_shingle_64(shingle: str) -> int:
    digest = hashlib.blake2b(shingle.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") % _MERSENNE_61


def _hash_coefficients(num_hashes: int) -> list[tuple[int, int]]:
    """Derive deterministic universal hash coefficients (a, b) for MinHash."""
    coeffs: list[tuple[int, int]] = []
    for idx in range(num_hashes):
        seed_a = hashlib.blake2b(f"minhash-a-{idx}".encode("ascii"), digest_size=8).digest()
        seed_b = hashlib.blake2b(f"minhash-b-{idx}".encode("ascii"), digest_size=8).digest()
        a = (int.from_bytes(seed_a, "big") % (_MERSENNE_61 - 1)) + 1
        b = int.from_bytes(seed_b, "big") % _MERSENNE_61
        coeffs.append((a, b))
    return coeffs


def compute_minhash_signature(
    ngrams: set[str],
    num_hashes: int = 64,
    coefficients: Sequence[tuple[int, int]] | None = None,
) -> tuple[int, ...]:
    """Compute a deterministic MinHash signature over a set of n-gram shingles."""
    if num_hashes < 1:
        raise ValueError("num_hashes must be >= 1")
    if not ngrams:
        return tuple(0 for _ in range(num_hashes))

    coeffs = list(coefficients) if coefficients is not None else _hash_coefficients(num_hashes)
    if len(coeffs) != num_hashes:
        raise ValueError("coefficients length must match num_hashes")

    hashed_shingles = [_hash_shingle_64(shingle) for shingle in sorted(ngrams)]
    signature: list[int] = []
    for a, b in coeffs:
        min_val = min((a * h + b) % _MERSENNE_61 for h in hashed_shingles)
        signature.append(min_val)
    return tuple(signature)


def estimate_jaccard(sig_a: Sequence[int], sig_b: Sequence[int]) -> float:
    """Estimate Jaccard similarity from two equal-length MinHash signatures."""
    if len(sig_a) != len(sig_b):
        raise ValueError("MinHash signatures must have equal length")
    if not sig_a:
        return 0.0
    matches = sum(1 for a, b in zip(sig_a, sig_b) if a == b)
    return matches / len(sig_a)


def exact_jaccard(set_a: set[str], set_b: set[str]) -> float:
    """Compute exact Jaccard similarity between two n-gram sets."""
    if not set_a and not set_b:
        return 1.0
    union_len = len(set_a | set_b)
    if union_len == 0:
        return 0.0
    return len(set_a & set_b) / union_len


class MinHashIndex:
    """Locality-Sensitive Hashing (LSH) band index for fast near-duplicate lookup."""

    def __init__(self, num_hashes: int = 64, num_bands: int = 16) -> None:
        if num_hashes < 1 or num_bands < 1 or num_hashes % num_bands != 0:
            raise ValueError("num_hashes must be positive and evenly divisible by num_bands")
        self.num_hashes = num_hashes
        self.num_bands = num_bands
        self.rows_per_band = num_hashes // num_bands
        self._buckets: list[dict[tuple[int, ...], list[str]]] = [
            defaultdict(list) for _ in range(num_bands)
        ]
        self._signatures: dict[str, tuple[int, ...]] = {}
        self._ngrams: dict[str, set[str]] = {}

    def query_best_match(
        self,
        signature: tuple[int, ...],
        ngrams: set[str],
    ) -> tuple[str | None, float]:
        """Return (best_sample_id, similarity) among LSH candidates, or (None, 0.0)."""
        if len(signature) != self.num_hashes:
            raise ValueError("signature length does not match index num_hashes")

        candidates: set[str] = set()
        for band_idx in range(self.num_bands):
            start = band_idx * self.rows_per_band
            band_key = signature[start : start + self.rows_per_band]
            for existing_id in self._buckets[band_idx].get(band_key, ()):
                candidates.add(existing_id)

        best_id: str | None = None
        best_sim = 0.0
        for candidate_id in sorted(candidates):
            # Combine exact shingle Jaccard verification with MinHash candidate generation.
            sim = exact_jaccard(ngrams, self._ngrams[candidate_id])
            if sim > best_sim:
                best_sim = sim
                best_id = candidate_id
        return best_id, best_sim

    def add(self, sample_id: str, signature: tuple[int, ...], ngrams: set[str]) -> None:
        """Insert a sample signature into all LSH band tables."""
        if len(signature) != self.num_hashes:
            raise ValueError("signature length does not match index num_hashes")
        self._signatures[sample_id] = signature
        self._ngrams[sample_id] = ngrams
        for band_idx in range(self.num_bands):
            start = band_idx * self.rows_per_band
            band_key = signature[start : start + self.rows_per_band]
            self._buckets[band_idx][band_key].append(sample_id)


def _normalized_char_entropy(text: str) -> float:
    cleaned = text.strip()
    if len(cleaned) <= 1:
        return 0.0
    counts = Counter(cleaned)
    total = len(cleaned)
    entropy = -sum((c / total) * math.log2(c / total) for c in counts.values())
    # Normalize against log2(64) = 6 bits as a practical ceiling for mixed prose/code.
    return min(1.0, entropy / 6.0)


def _ngram_repetition_ratio(words: Sequence[str], ngram_size: int = 3) -> float:
    if len(words) < ngram_size:
        return 0.0
    total_ngrams = len(words) - ngram_size + 1
    counts = Counter(
        tuple(words[idx : idx + ngram_size]) for idx in range(total_ngrams)
    )
    repeated = sum(count - 1 for count in counts.values() if count > 1)
    return repeated / total_ngrams


def score_complexity(text: str, ngram_size: int = 3) -> ComplexityBreakdown:
    """Compute a deterministic complexity and repetition breakdown for text."""
    words = tokenize_words(text)
    all_tokens = _TOKEN_RE.findall(text)
    token_count = len(words)

    if token_count == 0:
        return ComplexityBreakdown(
            token_count=0,
            unique_token_ratio=0.0,
            char_entropy=0.0,
            avg_token_length=0.0,
            structural_signals=0.0,
            repetition_ratio=0.0,
            score=0.0,
        )

    unique_ratio = len(set(words)) / token_count
    char_entropy = _normalized_char_entropy(text)
    avg_token_len = sum(len(w) for w in words) / token_count
    len_norm = min(1.0, avg_token_len / 7.5)

    # Structural richness: multi-sentence structure, numeric values, punctuation/code tokens.
    sentences = [seg.strip() for seg in _SENTENCE_SPLIT_RE.split(text) if seg.strip()]
    sentence_factor = min(1.0, len(sentences) / 4.0)
    non_word_tokens = max(0, len(all_tokens) - token_count)
    symbol_ratio = min(1.0, (non_word_tokens / max(1, len(all_tokens))) * 4.0)
    has_digits = 1.0 if any(ch.isdigit() for ch in text) else 0.0
    structural_signals = (0.50 * sentence_factor) + (0.30 * symbol_ratio) + (0.20 * has_digits)

    repetition_ratio = _ngram_repetition_ratio(words, ngram_size=ngram_size)
    length_maturity = min(1.0, token_count / 35.0)

    raw_score = (
        0.28 * unique_ratio
        + 0.24 * char_entropy
        + 0.16 * len_norm
        + 0.18 * structural_signals
        + 0.14 * length_maturity
    )
    penalized = max(0.0, min(1.0, raw_score * (1.0 - 0.75 * repetition_ratio)))

    return ComplexityBreakdown(
        token_count=token_count,
        unique_token_ratio=round(unique_ratio, 4),
        char_entropy=round(char_entropy, 4),
        avg_token_length=round(avg_token_len, 4),
        structural_signals=round(structural_signals, 4),
        repetition_ratio=round(repetition_ratio, 4),
        score=round(penalized, 4),
    )


def _select_diverse_subset(
    candidates: list[tuple[Sample, ComplexityBreakdown, tuple[int, ...], set[str]]],
    config: FilterConfig,
) -> tuple[list[KeptSample], list[RejectedSample]]:
    """Select a diverse, domain-balanced subset using greedy farthest-point scoring."""
    if not candidates:
        return [], []

    target_count = (
        min(len(candidates), config.diversity_budget)
        if config.diversity_budget is not None
        else len(candidates)
    )
    max_per_domain = max(1, math.floor(target_count * config.max_domain_share))

    remaining = list(candidates)
    selected_records: list[tuple[Sample, ComplexityBreakdown, set[str], float]] = []
    domain_counts: Counter[str] = Counter()
    rejected: list[RejectedSample] = []

    while remaining and len(selected_records) < target_count:
        eligible = [
            item for item in remaining if domain_counts[item[0].domain] < max_per_domain
        ]
        if not eligible:
            break

        if not selected_records:
            # Seed with the highest-complexity eligible sample (deterministic tie-break).
            best = max(eligible, key=lambda item: (item[1].score, item[0].sample_id))
            novelty = 1.0
        else:
            best_score = -1.0
            best = eligible[0]
            novelty = 0.0
            for item in eligible:
                sample, breakdown, _, ngrams = item
                min_dist = min(
                    1.0 - exact_jaccard(ngrams, sel_ngrams)
                    for _, _, sel_ngrams, _ in selected_records
                )
                combined = (
                    config.novelty_weight * min_dist
                    + (1.0 - config.novelty_weight) * breakdown.score
                )
                if (combined > best_score) or (
                    math.isclose(combined, best_score, rel_tol=1e-12)
                    and sample.sample_id < best[0].sample_id
                ):
                    best_score = combined
                    best = item
                    novelty = min_dist

        sample, breakdown, _, ngrams = best
        selected_records.append((sample, breakdown, ngrams, round(novelty, 4)))
        domain_counts[sample.domain] += 1
        remaining.remove(best)

    for sample, breakdown, _, _ in remaining:
        if domain_counts[sample.domain] >= max_per_domain and len(selected_records) < target_count:
            reason = f"domain '{sample.domain}' reached max share cap ({max_per_domain})"
        else:
            reason = f"excluded by diversity budget ({target_count})"
        rejected.append(
            RejectedSample(
                sample_id=sample.sample_id,
                stage="diversity",
                reason=reason,
                complexity_score=breakdown.score,
            )
        )

    kept = [
        KeptSample(
            sample_id=sample.sample_id,
            domain=sample.domain,
            complexity=breakdown,
            novelty_distance=novelty,
        )
        for sample, breakdown, _, novelty in selected_records
    ]
    return kept, rejected


def filter_dataset(
    samples: Sequence[Sample],
    config: FilterConfig | None = None,
) -> FilterReport:
    """Run the 5-stage synthetic dataset deduplication, complexity, and diversity filter."""
    cfg = config or FilterConfig()

    stage_counts: dict[str, int] = {
        "quality": 0,
        "exact_dedup": 0,
        "near_dedup": 0,
        "complexity": 0,
        "diversity": 0,
    }
    rejected: list[RejectedSample] = []

    seen_exact: dict[str, str] = {}
    coefficients = _hash_coefficients(cfg.num_hashes)
    lsh_index = MinHashIndex(num_hashes=cfg.num_hashes, num_bands=cfg.num_bands)

    survivors: list[tuple[Sample, ComplexityBreakdown, tuple[int, ...], set[str]]] = []

    for sample in samples:
        stripped = sample.text.strip()
        words = tokenize_words(stripped)

        # Stage 1: Quality & length gate
        if len(stripped) < cfg.min_chars or len(words) < cfg.min_tokens:
            stage_counts["quality"] += 1
            rejected.append(
                RejectedSample(
                    sample_id=sample.sample_id,
                    stage="quality",
                    reason=(
                        f"below length threshold (chars={len(stripped)}<{cfg.min_chars} "
                        f"or tokens={len(words)}<{cfg.min_tokens})"
                    ),
                )
            )
            continue

        # Stage 2: Exact deduplication
        canonical = normalize_text(stripped)
        exact_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if exact_hash in seen_exact:
            stage_counts["exact_dedup"] += 1
            rejected.append(
                RejectedSample(
                    sample_id=sample.sample_id,
                    stage="exact_dedup",
                    reason="exact normalized text duplicate",
                    duplicate_of=seen_exact[exact_hash],
                    similarity=1.0,
                )
            )
            continue

        # Stage 3: MinHash + LSH near-deduplication
        ngrams = extract_ngrams(stripped, ngram_size=cfg.ngram_size)
        signature = compute_minhash_signature(
            ngrams,
            num_hashes=cfg.num_hashes,
            coefficients=coefficients,
        )
        match_id, similarity = lsh_index.query_best_match(signature, ngrams)
        if match_id is not None and similarity >= cfg.jaccard_threshold:
            stage_counts["near_dedup"] += 1
            rejected.append(
                RejectedSample(
                    sample_id=sample.sample_id,
                    stage="near_dedup",
                    reason=(
                        f"near-duplicate Jaccard similarity {similarity:.3f} >= "
                        f"{cfg.jaccard_threshold:.3f}"
                    ),
                    duplicate_of=match_id,
                    similarity=round(similarity, 4),
                )
            )
            continue

        # Stage 4: Complexity & repetition scoring
        breakdown = score_complexity(stripped, ngram_size=cfg.ngram_size)
        if breakdown.repetition_ratio > cfg.max_repetition_ratio:
            stage_counts["complexity"] += 1
            rejected.append(
                RejectedSample(
                    sample_id=sample.sample_id,
                    stage="complexity",
                    reason=(
                        f"repetition ratio {breakdown.repetition_ratio:.3f} > "
                        f"{cfg.max_repetition_ratio:.3f}"
                    ),
                    complexity_score=breakdown.score,
                )
            )
            continue
        if breakdown.score < cfg.min_complexity:
            stage_counts["complexity"] += 1
            rejected.append(
                RejectedSample(
                    sample_id=sample.sample_id,
                    stage="complexity",
                    reason=(
                        f"complexity score {breakdown.score:.3f} < "
                        f"{cfg.min_complexity:.3f}"
                    ),
                    complexity_score=breakdown.score,
                )
            )
            continue

        # Register passing sample in exact and near-dup indices
        seen_exact[exact_hash] = sample.sample_id
        lsh_index.add(sample.sample_id, signature, ngrams)
        survivors.append((sample, breakdown, signature, ngrams))

    # Stage 5: Diversity & domain-balance filter
    kept, diversity_rejected = _select_diverse_subset(survivors, cfg)
    stage_counts["diversity"] = len(diversity_rejected)
    rejected.extend(diversity_rejected)

    domain_distribution = dict(sorted(Counter(item.domain for item in kept).items()))
    mean_complexity = (
        round(sum(item.complexity.score for item in kept) / len(kept), 4)
        if kept
        else 0.0
    )
    mean_novelty = (
        round(sum(item.novelty_distance for item in kept) / len(kept), 4)
        if kept
        else 0.0
    )

    return FilterReport(
        total_input=len(samples),
        total_kept=len(kept),
        total_rejected=len(rejected),
        stage_counts=stage_counts,
        domain_distribution=domain_distribution,
        mean_complexity=mean_complexity,
        mean_novelty_distance=mean_novelty,
        kept=kept,
        rejected=rejected,
    )


def demo_samples() -> list[Sample]:
    """Return a representative synthetic dataset exercising all five filter stages."""
    return [
        Sample(
            sample_id="syn-001",
            domain="code",
            text=(
                "Write a Python function to merge overlapping intervals. "
                "Sort intervals by start time, iterate once in O(n log n), "
                "and extend the tail end whenever current.start <= merged[-1].end."
            ),
        ),
        Sample(
            sample_id="syn-002",
            domain="code",
            text=(
                "  write a python function to merge overlapping intervals. "
                "sort intervals by start time, iterate once in o(n log n), "
                "and extend the tail end whenever current.start <= merged[-1].end. "
            ),
        ),
        Sample(
            sample_id="syn-003",
            domain="code",
            text=(
                "Write a Python function to merge overlapping intervals. "
                "Sort intervals by start time, iterate once in O(n log n), "
                "and extend the tail end whenever current.start <= merged[-1].end. "
                "Return the merged list."
            ),
        ),
        Sample(
            sample_id="syn-004",
            domain="math",
            text=(
                "Prove that the sum of the first n odd integers equals n^2. "
                "Base case n=1 gives 1 = 1^2. For the inductive step, adding 2k+1 "
                "to k^2 yields k^2 + 2k + 1 = (k+1)^2, completing the proof."
            ),
        ),
        Sample(
            sample_id="syn-005",
            domain="reasoning",
            text=(
                "A warehouse ships 140 crates across 3 trucks with capacities 60, 50, "
                "and 40. If truck A carries 12 fewer crates than capacity, compute the "
                "minimum load required on truck C to clear all 140 crates."
            ),
        ),
        Sample(
            sample_id="syn-006",
            domain="reasoning",
            text="Too short.",
        ),
        Sample(
            sample_id="syn-007",
            domain="general",
            text=(
                "The synthetic answer is correct and helpful. "
                "The synthetic answer is correct and helpful. "
                "The synthetic answer is correct and helpful. "
                "The synthetic answer is correct and helpful."
            ),
        ),
        Sample(
            sample_id="syn-008",
            domain="science",
            text=(
                "Explain why liquid water is denser than ice at 0 C. Hydrogen bonds "
                "lock solid water into an open hexagonal crystal lattice with larger "
                "intermolecular voids than the transient clusters in liquid water."
            ),
        ),
    ]
