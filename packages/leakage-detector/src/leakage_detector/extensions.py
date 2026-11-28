"""Production extensions: MinHash LSH + 13-gram exact & paraphrase-normalized scanner,
clean/contaminated split masks, benchmark-inflation bounds, and deterministic scale benchmark.
"""

from __future__ import annotations

import hashlib
import re
import time
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import Any, Mapping, Sequence

from .core import (
    Document,
    _MERSENNE_PRIME,
    longest_common_token_span,
    minhash_similarity,
    normalize_text,
    tokenize,
    word_ngrams,
)

_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "if",
        "then",
        "else",
        "when",
        "where",
        "while",
        "what",
        "which",
        "who",
        "whom",
        "how",
        "why",
        "is",
        "am",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "do",
        "does",
        "did",
        "have",
        "has",
        "had",
        "can",
        "could",
        "may",
        "might",
        "must",
        "shall",
        "should",
        "will",
        "would",
        "to",
        "of",
        "in",
        "for",
        "on",
        "with",
        "at",
        "by",
        "from",
        "as",
        "into",
        "onto",
        "upon",
        "through",
        "during",
        "before",
        "after",
        "above",
        "below",
        "between",
        "among",
        "under",
        "over",
        "about",
        "against",
        "that",
        "this",
        "these",
        "those",
        "it",
        "its",
        "they",
        "them",
        "their",
        "we",
        "us",
        "our",
        "you",
        "your",
        "he",
        "him",
        "his",
        "she",
        "her",
        "so",
        "than",
        "too",
        "very",
        "just",
        "only",
        "also",
        "each",
        "every",
        "all",
        "any",
        "both",
        "some",
        "such",
        "no",
        "nor",
        "not",
        "s",
        "t",
        "re",
        "ve",
        "ll",
        "d",
        "m",
        "question",
        "answer",
        "please",
        "given",
        "using",
        "use",
    }
)

_SYNONYM_MAP: dict[str, str] = {
    "compute": "calc",
    "calculate": "calc",
    "determine": "calc",
    "evaluate": "calc",
    "find": "calc",
    "solve": "calc",
    "explain": "explain",
    "describe": "explain",
    "discuss": "explain",
    "summarize": "explain",
    "outline": "explain",
    "shortest": "min",
    "minimal": "min",
    "minimum": "min",
    "smallest": "min",
    "lowest": "min",
    "longest": "max",
    "maximal": "max",
    "maximum": "max",
    "largest": "max",
    "highest": "max",
    "greatest": "max",
    "increase": "rise",
    "rise": "rise",
    "grow": "rise",
    "expand": "rise",
    "decrease": "drop",
    "drop": "drop",
    "fall": "drop",
    "reduce": "drop",
    "decline": "drop",
    "shrink": "drop",
    "restrict": "drop",
    "node": "vertex",
    "vertex": "vertex",
    "vertices": "vertex",
    "edge": "edge",
    "arc": "edge",
    "graph": "graph",
    "network": "graph",
    "firm": "firm",
    "company": "firm",
    "enterprise": "firm",
    "monopolist": "monopol",
    "monopoly": "monopol",
    "output": "output",
    "quantity": "output",
    "production": "output",
    "nonnegative": "nonneg",
    "weighted": "weight",
    "directed": "direct",
    "algorithm": "algo",
    "algorithms": "algo",
}

_BIGRAM_FOLDS: dict[tuple[str, str], str] = {
    ("non", "negative"): "nonneg",
    ("non", "zero"): "nonzero",
    ("real", "time"): "realtime",
    ("short", "est"): "min",
}

_SUFFIX_RULES: tuple[tuple[str, str, int], ...] = (
    ("ations", "", 8),
    ("ation", "", 7),
    ("ments", "", 7),
    ("ment", "", 6),
    ("ingly", "", 7),
    ("edly", "", 6),
    ("ings", "", 6),
    ("ing", "", 5),
    ("ies", "y", 5),
    ("ied", "y", 5),
    ("ed", "", 5),
    ("ly", "", 5),
    ("es", "", 5),
    ("s", "", 4),
)

_HYPHEN_RE = re.compile(r"([a-z0-9]+)-([a-z0-9]+)", re.IGNORECASE)


def _stem_token(token: str) -> str:
    """Lightweight deterministic suffix stemmer for paraphrase normalization."""
    if token.isdigit() or len(token) < 4:
        return token
    for suffix, repl, min_len in _SUFFIX_RULES:
        if len(token) >= min_len and token.endswith(suffix):
            if suffix == "s" and token.endswith("ss"):
                continue
            stem = token[: -len(suffix)] + repl
            # Collapse doubled final consonant after -ing/-ed (e.g., transferring -> transfer).
            if suffix in ("ing", "ings", "ed") and len(stem) >= 4 and stem[-1] == stem[-2]:
                stem = stem[:-1]
            return stem
    return token


def paraphrase_tokens(text: str) -> list[str]:
    """Extract canonical content tokens invariant to minor paraphrasing and inflection."""
    # Collapse hyphenated compounds like "non-negative" before standard tokenization.
    pre = _HYPHEN_RE.sub(r"\1\2", text.lower())
    raw_tokens = tokenize(pre, lowercase=True, strip_punctuation=True)
    if not raw_tokens:
        return []

    folded: list[str] = []
    idx = 0
    n = len(raw_tokens)
    while idx < n:
        if idx + 1 < n:
            pair = (raw_tokens[idx], raw_tokens[idx + 1])
            if pair in _BIGRAM_FOLDS:
                folded.append(_BIGRAM_FOLDS[pair])
                idx += 2
                continue
        tok = raw_tokens[idx]
        idx += 1
        if tok in _STOPWORDS:
            continue
        mapped = _SYNONYM_MAP.get(tok)
        if mapped is not None:
            folded.append(mapped)
            continue
        stemmed = _stem_token(tok)
        mapped_stemmed = _SYNONYM_MAP.get(stemmed, stemmed)
        if mapped_stemmed and mapped_stemmed not in _STOPWORDS:
            folded.append(mapped_stemmed)
    return folded


def paraphrase_normalize(text: str) -> str:
    """Return a whitespace-joined paraphrase-normalized representation of text."""
    return " ".join(paraphrase_tokens(text))


@lru_cache(maxsize=16)
def _cached_minhash_coeffs(num_perms: int) -> tuple[tuple[int, int], ...]:
    coeffs: list[tuple[int, int]] = []
    for idx in range(num_perms):
        seed_a = hashlib.blake2b(f"a:{idx}".encode("ascii"), digest_size=8).digest()
        seed_b = hashlib.blake2b(f"b:{idx}".encode("ascii"), digest_size=8).digest()
        a = (int.from_bytes(seed_a, "big") % (_MERSENNE_PRIME - 1)) + 1
        b = int.from_bytes(seed_b, "big") % _MERSENNE_PRIME
        coeffs.append((a, b))
    return tuple(coeffs)


def _hash_shingle_tuple(shingle: tuple[str, ...]) -> int:
    joined = "\x1f".join(shingle).encode("utf-8")
    digest = hashlib.blake2b(joined, digest_size=8).digest()
    return int.from_bytes(digest, "big") % _MERSENNE_PRIME


def token_shingle_minhash(
    shingles: set[tuple[str, ...]], num_perms: int = 48
) -> tuple[int, ...]:
    """Compute a fast deterministic MinHash signature over token k-shingles."""
    if num_perms < 1:
        raise ValueError("num_perms must be >= 1")
    if not shingles:
        return tuple(0 for _ in range(num_perms))
    hashed = [_hash_shingle_tuple(s) for s in shingles]
    coeffs = _cached_minhash_coeffs(num_perms)
    prime = _MERSENNE_PRIME
    return tuple(min([(a * h + b) % prime for h in hashed]) for a, b in coeffs)


class MinHashLSHIndex:
    """Banded Locality-Sensitive Hashing index over MinHash signatures."""

    def __init__(self, num_bands: int = 8, rows_per_band: int = 4) -> None:
        if num_bands < 1:
            raise ValueError("num_bands must be >= 1")
        if rows_per_band < 1:
            raise ValueError("rows_per_band must be >= 1")
        self.num_bands = num_bands
        self.rows_per_band = rows_per_band
        self.num_perms = num_bands * rows_per_band
        self._buckets: dict[tuple[int, tuple[int, ...]], list[int]] = defaultdict(list)

    def add(self, item_id: int, signature: Sequence[int]) -> None:
        if len(signature) != self.num_perms:
            raise ValueError(
                f"Expected signature length {self.num_perms}, got {len(signature)}"
            )
        r = self.rows_per_band
        for band in range(self.num_bands):
            start = band * r
            key = (band, tuple(signature[start : start + r]))
            self._buckets[key].append(item_id)

    def query(self, signature: Sequence[int]) -> set[int]:
        if len(signature) != self.num_perms:
            raise ValueError(
                f"Expected signature length {self.num_perms}, got {len(signature)}"
            )
        candidates: set[int] = set()
        r = self.rows_per_band
        for band in range(self.num_bands):
            start = band * r
            key = (band, tuple(signature[start : start + r]))
            bucket = self._buckets.get(key)
            if bucket:
                candidates.update(bucket)
        return candidates


@dataclass(frozen=True)
class Scanner13GramConfig:
    """Configuration for MinHash LSH + 13-gram exact & paraphrase contamination scanning."""

    exact_ngram_size: int = 13
    min_exact_13gram_hits: int = 1
    min_exact_containment: float = 0.25
    short_item_min_tokens: int = 5
    paraphrase_shingle_size: int = 2
    min_paraphrase_containment: float = 0.45
    min_minhash_similarity: float = 0.45
    num_bands: int = 8
    rows_per_band: int = 4
    window_tokens: int = 48
    window_stride: int = 24

    def __post_init__(self) -> None:
        if self.exact_ngram_size < 1:
            raise ValueError("exact_ngram_size must be >= 1")
        if self.min_exact_13gram_hits < 1:
            raise ValueError("min_exact_13gram_hits must be >= 1")
        if not (0.0 <= self.min_exact_containment <= 1.0):
            raise ValueError("min_exact_containment must be between 0.0 and 1.0")
        if self.short_item_min_tokens < 1:
            raise ValueError("short_item_min_tokens must be >= 1")
        if self.paraphrase_shingle_size < 1:
            raise ValueError("paraphrase_shingle_size must be >= 1")
        if not (0.0 <= self.min_paraphrase_containment <= 1.0):
            raise ValueError("min_paraphrase_containment must be between 0.0 and 1.0")
        if not (0.0 <= self.min_minhash_similarity <= 1.0):
            raise ValueError("min_minhash_similarity must be between 0.0 and 1.0")
        if self.num_bands < 1 or self.rows_per_band < 1:
            raise ValueError("num_bands and rows_per_band must be >= 1")
        if self.window_tokens < 4 or self.window_stride < 1:
            raise ValueError("window_tokens must be >= 4 and window_stride >= 1")

    @property
    def num_minhash_perms(self) -> int:
        return self.num_bands * self.rows_per_band


@dataclass(frozen=True)
class ContaminationHit13Gram:
    """Detailed contamination evidence for a benchmark item against a corpus document."""

    benchmark_id: str
    corpus_id: str
    match_type: str  # "exact_13gram" | "paraphrase" | "both"
    exact_13gram_hits: int
    exact_13gram_containment: float
    longest_exact_span: int
    paraphrase_containment: float
    paraphrase_jaccard: float
    minhash_similarity: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SplitMask:
    """Boolean clean/contaminated split masks aligned to the input benchmark order."""

    benchmark_ids: list[str]
    clean_mask: list[bool]
    contaminated_mask: list[bool]
    clean_ids: list[str]
    contaminated_ids: list[str]
    exact_contaminated_ids: list[str]
    paraphrase_contaminated_ids: list[str]

    def filter_clean(self, items: Sequence[Any]) -> list[Any]:
        if len(items) != len(self.clean_mask):
            raise ValueError("items length must match mask length")
        return [item for item, keep in zip(items, self.clean_mask) if keep]

    def filter_contaminated(self, items: Sequence[Any]) -> list[Any]:
        if len(items) != len(self.contaminated_mask):
            raise ValueError("items length must match mask length")
        return [item for item, flag in zip(items, self.contaminated_mask) if flag]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class InflationBounds:
    """Worst-case and empirical benchmark score inflation bounds from leakage."""

    benchmark_size: int
    clean_count: int
    contaminated_count: int
    contamination_rate: float
    observed_score: float | None
    clean_score: float | None
    contaminated_score: float | None
    empirical_inflation: float | None
    true_score_lower_bound: float
    true_score_upper_bound: float
    inflation_lower_bound: float
    inflation_upper_bound: float
    max_possible_inflation: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_inflation_bounds(
    split_mask: SplitMask,
    *,
    item_scores: Mapping[str, float] | Sequence[float] | None = None,
    observed_score: float | None = None,
) -> InflationBounds:
    """Compute exact worst-case and empirical benchmark-inflation bounds.

    Supports three modes:
    1. `item_scores` provided (dict by benchmark_id or sequence aligned to split_mask):
       Computes exact clean-split score, contaminated-split score, empirical inflation
       (S_obs - S_clean), and Manski-style worst-case counterfactual bounds assuming
       contaminated items could score in [0, 1] without leakage.
    2. Aggregate `observed_score` in [0, 1] provided without item-level scores:
       Bounds the unobserved clean-split score in [max(0, (S_obs - c)/(1 - c)),
       min(1, S_obs/(1 - c))] and derives the corresponding inflation interval.
    3. Neither provided:
       Returns score-agnostic worst-case inflation bounds [0.0, c].
    """
    n = len(split_mask.benchmark_ids)
    n_clean = len(split_mask.clean_ids)
    n_contam = len(split_mask.contaminated_ids)

    if n == 0:
        return InflationBounds(
            benchmark_size=0,
            clean_count=0,
            contaminated_count=0,
            contamination_rate=0.0,
            observed_score=observed_score,
            clean_score=None,
            contaminated_score=None,
            empirical_inflation=0.0 if observed_score is not None else None,
            true_score_lower_bound=0.0,
            true_score_upper_bound=1.0,
            inflation_lower_bound=0.0,
            inflation_upper_bound=0.0,
            max_possible_inflation=0.0,
        )

    c = n_contam / n

    if item_scores is not None:
        if isinstance(item_scores, Mapping):
            scores: list[float] = []
            for bid in split_mask.benchmark_ids:
                if bid not in item_scores:
                    raise ValueError(f"Missing score for benchmark_id: {bid!r}")
                val = float(item_scores[bid])
                if not (0.0 <= val <= 1.0):
                    raise ValueError(f"Score for {bid!r} must be in [0.0, 1.0]")
                scores.append(val)
        else:
            if len(item_scores) != n:
                raise ValueError("item_scores length must match benchmark size")
            scores = [float(s) for s in item_scores]
            for s in scores:
                if not (0.0 <= s <= 1.0):
                    raise ValueError("All item_scores must be in [0.0, 1.0]")

        s_obs = sum(scores) / n
        clean_vals = [s for s, is_c in zip(scores, split_mask.clean_mask) if is_c]
        contam_vals = [
            s for s, is_x in zip(scores, split_mask.contaminated_mask) if is_x
        ]
        s_clean = sum(clean_vals) / len(clean_vals) if clean_vals else None
        s_contam = sum(contam_vals) / len(contam_vals) if contam_vals else None
        emp_infl = (s_obs - s_clean) if s_clean is not None else None

        # Manski worst-case counterfactual bounds on true uncontaminated benchmark score:
        # Clean items keep their observed scores; contaminated items could score 0 or 1.
        clean_sum = sum(clean_vals)
        true_lo = clean_sum / n
        true_hi = (clean_sum + n_contam) / n
        infl_lo = s_obs - true_hi
        infl_hi = s_obs - true_lo
        return InflationBounds(
            benchmark_size=n,
            clean_count=n_clean,
            contaminated_count=n_contam,
            contamination_rate=round(c, 4),
            observed_score=round(s_obs, 4),
            clean_score=round(s_clean, 4) if s_clean is not None else None,
            contaminated_score=round(s_contam, 4) if s_contam is not None else None,
            empirical_inflation=round(emp_infl, 4) if emp_infl is not None else None,
            true_score_lower_bound=round(true_lo, 4),
            true_score_upper_bound=round(true_hi, 4),
            inflation_lower_bound=round(infl_lo, 4),
            inflation_upper_bound=round(infl_hi, 4),
            max_possible_inflation=round(max(0.0, infl_hi), 4),
        )

    if observed_score is not None:
        s_obs = float(observed_score)
        if not (0.0 <= s_obs <= 1.0):
            raise ValueError("observed_score must be in [0.0, 1.0]")
        if c == 0.0:
            true_lo = s_obs
            true_hi = s_obs
        elif c >= 1.0:
            true_lo = 0.0
            true_hi = 1.0
        else:
            true_lo = max(0.0, (s_obs - c) / (1.0 - c))
            true_hi = min(1.0, s_obs / (1.0 - c))
        infl_lo = s_obs - true_hi
        infl_hi = s_obs - true_lo
        return InflationBounds(
            benchmark_size=n,
            clean_count=n_clean,
            contaminated_count=n_contam,
            contamination_rate=round(c, 4),
            observed_score=round(s_obs, 4),
            clean_score=None,
            contaminated_score=None,
            empirical_inflation=None,
            true_score_lower_bound=round(true_lo, 4),
            true_score_upper_bound=round(true_hi, 4),
            inflation_lower_bound=round(infl_lo, 4),
            inflation_upper_bound=round(infl_hi, 4),
            max_possible_inflation=round(max(0.0, infl_hi), 4),
        )

    # Score-agnostic worst-case bounds: leakage rate c can inflate score by at most c.
    return InflationBounds(
        benchmark_size=n,
        clean_count=n_clean,
        contaminated_count=n_contam,
        contamination_rate=round(c, 4),
        observed_score=None,
        clean_score=None,
        contaminated_score=None,
        empirical_inflation=None,
        true_score_lower_bound=0.0,
        true_score_upper_bound=round(1.0 - c, 4),
        inflation_lower_bound=0.0,
        inflation_upper_bound=round(c, 4),
        max_possible_inflation=round(c, 4),
    )


@dataclass(frozen=True)
class Scanner13GramReport:
    """Full output of MinHash13GramScanner including split masks and inflation bounds."""

    corpus_size: int
    benchmark_size: int
    contaminated_count: int
    clean_count: int
    exact_13gram_count: int
    paraphrase_only_count: int
    contamination_rate: float
    split_mask: SplitMask
    inflation_bounds: InflationBounds
    hits: list[ContaminationHit13Gram]
    config: Scanner13GramConfig

    def to_dict(self) -> dict[str, Any]:
        return {
            "corpus_size": self.corpus_size,
            "benchmark_size": self.benchmark_size,
            "contaminated_count": self.contaminated_count,
            "clean_count": self.clean_count,
            "exact_13gram_count": self.exact_13gram_count,
            "paraphrase_only_count": self.paraphrase_only_count,
            "contamination_rate": self.contamination_rate,
            "split_mask": self.split_mask.to_dict(),
            "inflation_bounds": self.inflation_bounds.to_dict(),
            "hits": [h.to_dict() for h in self.hits],
            "config": asdict(self.config),
        }


@dataclass
class _IndexedCorpus13:
    doc: Document
    tokens: list[str]
    exact_ngrams: set[tuple[str, ...]]
    para_tokens: list[str]
    para_shingles: set[tuple[str, ...]]
    window_signatures: list[tuple[int, ...]]


class MinHash13GramScanner:
    """Production contamination scanner combining exact 13-gram inverted indexing
    with paraphrase-normalized windowed MinHash LSH.
    """

    def __init__(self, config: Scanner13GramConfig | None = None) -> None:
        self.config = config or Scanner13GramConfig()

    def _windowed_signatures(
        self, para_tokens: Sequence[str]
    ) -> list[tuple[int, ...]]:
        cfg = self.config
        k = cfg.paraphrase_shingle_size
        n_tok = len(para_tokens)
        if n_tok == 0:
            return []
        if n_tok <= cfg.window_tokens:
            shingles = word_ngrams(para_tokens, k)
            return [token_shingle_minhash(shingles, cfg.num_minhash_perms)]
        sigs: list[tuple[int, ...]] = []
        max_start = n_tok - cfg.window_tokens
        starts = list(range(0, max_start + 1, cfg.window_stride))
        if starts[-1] != max_start:
            starts.append(max_start)
        for start in starts:
            win = para_tokens[start : start + cfg.window_tokens]
            shingles = word_ngrams(win, k)
            sigs.append(token_shingle_minhash(shingles, cfg.num_minhash_perms))
        return sigs

    def _index_corpus_doc(self, doc: Document) -> _IndexedCorpus13:
        cfg = self.config
        tokens = tokenize(doc.text, lowercase=True, strip_punctuation=True)
        exact_ngrams = (
            word_ngrams(tokens, cfg.exact_ngram_size)
            if len(tokens) >= cfg.exact_ngram_size
            else set()
        )
        p_tokens = paraphrase_tokens(doc.text)
        p_shingles = word_ngrams(p_tokens, cfg.paraphrase_shingle_size)
        win_sigs = self._windowed_signatures(p_tokens)
        return _IndexedCorpus13(
            doc=doc,
            tokens=tokens,
            exact_ngrams=exact_ngrams,
            para_tokens=p_tokens,
            para_shingles=p_shingles,
            window_signatures=win_sigs,
        )

    @staticmethod
    def _validate_unique_ids(docs: Sequence[Document], label: str) -> None:
        seen: set[str] = set()
        for doc in docs:
            if doc.doc_id in seen:
                raise ValueError(f"Duplicate {label} doc_id: {doc.doc_id!r}")
            seen.add(doc.doc_id)

    def scan(
        self,
        corpus: Sequence[Document],
        benchmark: Sequence[Document],
        *,
        item_scores: Mapping[str, float] | Sequence[float] | None = None,
        observed_score: float | None = None,
    ) -> Scanner13GramReport:
        """Scan corpus vs benchmark and emit split masks + benchmark-inflation bounds."""
        self._validate_unique_ids(corpus, "corpus")
        self._validate_unique_ids(benchmark, "benchmark")

        cfg = self.config
        indexed_corpus = [self._index_corpus_doc(d) for d in corpus]

        # Exact 13-gram inverted index.
        exact_index: dict[tuple[str, ...], list[int]] = defaultdict(list)
        # Paraphrase shingle inverted index + banded MinHash LSH over corpus windows.
        para_index: dict[tuple[str, ...], list[int]] = defaultdict(list)
        lsh = MinHashLSHIndex(
            num_bands=cfg.num_bands, rows_per_band=cfg.rows_per_band
        )

        for c_idx, c_doc in enumerate(indexed_corpus):
            for ng in c_doc.exact_ngrams:
                exact_index[ng].append(c_idx)
            for ps in c_doc.para_shingles:
                para_index[ps].append(c_idx)
            for sig in c_doc.window_signatures:
                lsh.add(c_idx, sig)

        hits: list[ContaminationHit13Gram] = []
        exact_contaminated_set: set[str] = set()
        paraphrase_contaminated_set: set[str] = set()
        contaminated_set: set[str] = set()

        for b_doc in benchmark:
            b_tokens = tokenize(b_doc.text, lowercase=True, strip_punctuation=True)
            b_para_tokens = paraphrase_tokens(b_doc.text)
            if not b_tokens and not b_para_tokens:
                continue

            b_exact_ngrams = (
                word_ngrams(b_tokens, cfg.exact_ngram_size)
                if len(b_tokens) >= cfg.exact_ngram_size
                else set()
            )
            b_para_shingles = word_ngrams(b_para_tokens, cfg.paraphrase_shingle_size)
            b_sig = token_shingle_minhash(b_para_shingles, cfg.num_minhash_perms)

            candidate_indices: set[int] = set()
            for ng in b_exact_ngrams:
                for c_idx in exact_index.get(ng, ()):
                    candidate_indices.add(c_idx)

            candidate_indices.update(lsh.query(b_sig))

            # Also recall candidates sharing paraphrase shingles (handles short benchmarks
            # embedded in longer windows where Jaccard is lower than containment).
            para_overlap_counts: dict[int, int] = defaultdict(int)
            for ps in b_para_shingles:
                for c_idx in para_index.get(ps, ()):
                    para_overlap_counts[c_idx] += 1
            min_shingle_hits = max(
                1, int(len(b_para_shingles) * cfg.min_paraphrase_containment)
            )
            for c_idx, count in para_overlap_counts.items():
                if count >= min_shingle_hits:
                    candidate_indices.add(c_idx)

            # Fallback for short benchmarks (< exact_ngram_size tokens): check exact
            # substring containment directly against candidates or normalized text.
            is_short_bench = len(b_tokens) < cfg.exact_ngram_size
            b_norm = normalize_text(b_doc.text) if is_short_bench else ""
            if is_short_bench and len(b_tokens) >= cfg.short_item_min_tokens:
                for c_idx, c_doc in enumerate(indexed_corpus):
                    if c_idx in candidate_indices or not c_doc.tokens:
                        continue
                    if b_norm and b_norm in " ".join(c_doc.tokens):
                        candidate_indices.add(c_idx)

            for c_idx in sorted(candidate_indices):
                c_doc = indexed_corpus[c_idx]
                if not c_doc.tokens and not c_doc.para_tokens:
                    continue

                if b_exact_ngrams:
                    shared_exact = b_exact_ngrams & c_doc.exact_ngrams
                    exact_hits = len(shared_exact)
                    exact_cont = exact_hits / len(b_exact_ngrams)
                else:
                    exact_hits = 0
                    exact_cont = 0.0

                span_len, _ = longest_common_token_span(b_tokens, c_doc.tokens)
                short_exact_hit = (
                    is_short_bench
                    and len(b_tokens) >= cfg.short_item_min_tokens
                    and span_len >= len(b_tokens)
                )

                is_exact = (
                    exact_hits >= cfg.min_exact_13gram_hits
                    or (b_exact_ngrams and exact_cont >= cfg.min_exact_containment)
                    or short_exact_hit
                )
                if short_exact_hit and exact_cont == 0.0:
                    exact_cont = 1.0
                    exact_hits = 1

                if b_para_shingles and c_doc.para_shingles:
                    shared_para = len(b_para_shingles & c_doc.para_shingles)
                    para_cont = shared_para / len(b_para_shingles)
                    para_union = len(b_para_shingles | c_doc.para_shingles)
                    para_jacc = shared_para / para_union if para_union else 0.0
                else:
                    para_cont = 0.0
                    para_jacc = 0.0

                best_mh = (
                    max(
                        (
                            minhash_similarity(b_sig, w_sig)
                            for w_sig in c_doc.window_signatures
                        ),
                        default=0.0,
                    )
                    if b_para_shingles
                    else 0.0
                )

                is_para = (
                    para_cont >= cfg.min_paraphrase_containment
                    or best_mh >= cfg.min_minhash_similarity
                )

                if not (is_exact or is_para):
                    continue

                if is_exact and is_para:
                    m_type = "both"
                elif is_exact:
                    m_type = "exact_13gram"
                else:
                    m_type = "paraphrase"

                contaminated_set.add(b_doc.doc_id)
                if is_exact:
                    exact_contaminated_set.add(b_doc.doc_id)
                if is_para:
                    paraphrase_contaminated_set.add(b_doc.doc_id)

                hits.append(
                    ContaminationHit13Gram(
                        benchmark_id=b_doc.doc_id,
                        corpus_id=c_doc.doc.doc_id,
                        match_type=m_type,
                        exact_13gram_hits=exact_hits,
                        exact_13gram_containment=round(exact_cont, 4),
                        longest_exact_span=span_len,
                        paraphrase_containment=round(para_cont, 4),
                        paraphrase_jaccard=round(para_jacc, 4),
                        minhash_similarity=round(best_mh, 4),
                    )
                )

        match_rank = {"both": 3, "exact_13gram": 2, "paraphrase": 1}
        hits.sort(
            key=lambda h: (
                -match_rank[h.match_type],
                -h.exact_13gram_containment,
                -h.paraphrase_containment,
                -h.minhash_similarity,
                h.benchmark_id,
                h.corpus_id,
            )
        )

        bench_ids = [d.doc_id for d in benchmark]
        contaminated_mask = [bid in contaminated_set for bid in bench_ids]
        clean_mask = [not flag for flag in contaminated_mask]
        clean_ids = [bid for bid, keep in zip(bench_ids, clean_mask) if keep]
        contaminated_ids = [
            bid for bid, flag in zip(bench_ids, contaminated_mask) if flag
        ]
        exact_ids = [bid for bid in bench_ids if bid in exact_contaminated_set]
        para_ids = [bid for bid in bench_ids if bid in paraphrase_contaminated_set]

        split_mask = SplitMask(
            benchmark_ids=bench_ids,
            clean_mask=clean_mask,
            contaminated_mask=contaminated_mask,
            clean_ids=clean_ids,
            contaminated_ids=contaminated_ids,
            exact_contaminated_ids=exact_ids,
            paraphrase_contaminated_ids=para_ids,
        )

        bounds = compute_inflation_bounds(
            split_mask,
            item_scores=item_scores,
            observed_score=observed_score,
        )

        bench_size = len(benchmark)
        rate = round(len(contaminated_ids) / bench_size, 4) if bench_size else 0.0
        para_only_count = len(contaminated_set - exact_contaminated_set)

        return Scanner13GramReport(
            corpus_size=len(corpus),
            benchmark_size=bench_size,
            contaminated_count=len(contaminated_ids),
            clean_count=len(clean_ids),
            exact_13gram_count=len(exact_ids),
            paraphrase_only_count=para_only_count,
            contamination_rate=rate,
            split_mask=split_mask,
            inflation_bounds=bounds,
            hits=hits,
            config=cfg,
        )


def run_benchmark(
    *,
    corpus_size: int = 120,
    benchmark_size: int = 40,
) -> dict[str, Any]:
    """Run a fast, deterministic scale/stress benchmark (<= 200ms) and return JSON receipt."""
    if corpus_size < 10 or benchmark_size < 6:
        raise ValueError("corpus_size must be >= 10 and benchmark_size >= 6")

    topics = [
        ("thermodynamics", "entropy", "carnot", "isothermal", "adiabatic", "heat", "reservoir"),
        ("compilers", "register", "allocation", "ssa", "dominator", "bytecode", "inlining"),
        ("cryptography", "elliptic", "curve", "lattice", "merkle", "signature", "nonce"),
        ("genomics", "ribosome", "codon", "chromatin", "polymerase", "methylation", "exon"),
        ("networking", "congestion", "bgp", "anycast", "quorum", "raft", "heartbeat"),
        ("optics", "diffraction", "interferometer", "waveguide", "refraction", "polarizer", "photon"),
    ]

    corpus: list[Document] = []
    for idx in range(corpus_size):
        t = topics[idx % len(topics)]
        tag = f"mod{idx}"
        text = (
            f"Section {idx} technical notes on {t[0]} {tag} covering {t[1]} analysis, "
            f"{t[2]} calibration, {t[3]} boundary conditions, and {t[4]} stability "
            f"under {t[5]} transfer with {t[6]} instrumentation variant {idx * 7 + 3}."
        )
        corpus.append(Document(doc_id=f"c-{idx:04d}", text=text))

    # Inject deterministic exact 13-gram and paraphrase-contaminated documents.
    n_exact = benchmark_size // 5
    n_para = benchmark_size // 5
    benchmark: list[Document] = []
    expected_contaminated: set[str] = set()
    item_scores: dict[str, float] = {}

    for i in range(benchmark_size):
        bid = f"b-{i:04d}"
        if i < n_exact:
            target = corpus[i % corpus_size]
            # Exact 13-gram copy embedded inside benchmark prompt.
            text = f"Question {i}: {target.text}"
            expected_contaminated.add(bid)
            item_scores[bid] = 1.0  # Memorized contaminated item
        elif i < n_exact + n_para:
            t = topics[i % len(topics)]
            target_idx = i % corpus_size
            tag = f"mod{target_idx}"
            # Paraphrased variant of corpus[target_idx] without a contiguous 13-gram.
            text = (
                f"Explain {t[0]} {tag} principles: calculate {t[1]} analysis with "
                f"{t[2]} calibrating, {t[3]} boundaries, and {t[4]} stability "
                f"during {t[5]} transferring via {t[6]} instrumentation variant {target_idx * 7 + 3}."
            )
            expected_contaminated.add(bid)
            item_scores[bid] = 0.9
        else:
            # Clean unseen benchmark item with distinct vocabulary.
            text = (
                f"Evaluate novel synthetic scenario alpha{i} beta{i * 3} gamma{i * 5} "
                f"delta{i * 7} epsilon{i * 11} zeta{i * 13} eta{i * 17} theta{i * 19} "
                f"iota{i * 23} kappa{i * 29} lambda{i * 31} mu{i * 37}."
            )
            item_scores[bid] = 0.5 if (i % 2 == 0) else 0.7

        benchmark.append(Document(doc_id=bid, text=text))

    scanner = MinHash13GramScanner()
    t0 = time.perf_counter()
    report = scanner.scan(corpus, benchmark, item_scores=item_scores)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    detected = set(report.split_mask.contaminated_ids)
    tp = len(detected & expected_contaminated)
    fp = len(detected - expected_contaminated)
    fn = len(expected_contaminated - detected)
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall)
        else 0.0
    )

    return {
        "benchmark": "minhash_13gram_contamination",
        "status": "ok",
        "corpus_size": corpus_size,
        "benchmark_size": benchmark_size,
        "elapsed_ms": round(elapsed_ms, 2),
        "throughput_bench_docs_per_sec": round(
            benchmark_size / max(elapsed_ms / 1000.0, 1e-6), 1
        ),
        "contaminated_count": report.contaminated_count,
        "clean_count": report.clean_count,
        "exact_13gram_count": report.exact_13gram_count,
        "paraphrase_only_count": report.paraphrase_only_count,
        "contamination_rate": report.contamination_rate,
        "detection_precision": round(precision, 4),
        "detection_recall": round(recall, 4),
        "detection_f1": round(f1, 4),
        "inflation_bounds": report.inflation_bounds.to_dict(),
    }
