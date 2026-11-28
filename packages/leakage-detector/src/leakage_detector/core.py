"""Core n-gram and fuzzy-overlap contamination detection engine."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from typing import Any, Sequence

_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_WHITESPACE_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)

_MERSENNE_PRIME = (1 << 61) - 1
_SEVERITY_ORDER = {"exact": 4, "high": 3, "moderate": 2, "low": 1}


@dataclass(frozen=True)
class Document:
    """A text record from either a training corpus or a held-out benchmark."""

    doc_id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.doc_id, str) or not self.doc_id.strip():
            raise ValueError("doc_id must be a non-empty string")
        if not isinstance(self.text, str):
            raise ValueError("text must be a string")


@dataclass(frozen=True)
class ScanConfig:
    """Configuration thresholds and shingling settings for contamination scanning."""

    ngram_size: int = 5
    min_containment: float = 0.25
    min_fuzzy_ratio: float = 0.72
    min_exact_span: int = 6
    fuzzy_shingle_size: int = 4
    num_minhash_perms: int = 32
    minhash_threshold: float = 0.20
    lowercase: bool = True
    strip_punctuation: bool = True

    def __post_init__(self) -> None:
        if self.ngram_size < 1:
            raise ValueError("ngram_size must be >= 1")
        if not (0.0 <= self.min_containment <= 1.0):
            raise ValueError("min_containment must be between 0.0 and 1.0")
        if not (0.0 <= self.min_fuzzy_ratio <= 1.0):
            raise ValueError("min_fuzzy_ratio must be between 0.0 and 1.0")
        if self.min_exact_span < 1:
            raise ValueError("min_exact_span must be >= 1")
        if self.fuzzy_shingle_size < 2:
            raise ValueError("fuzzy_shingle_size must be >= 2")
        if self.num_minhash_perms < 4:
            raise ValueError("num_minhash_perms must be >= 4")
        if not (0.0 <= self.minhash_threshold <= 1.0):
            raise ValueError("minhash_threshold must be between 0.0 and 1.0")


@dataclass(frozen=True)
class ContaminationMatch:
    """Detected overlap between a benchmark item and a training corpus document."""

    benchmark_id: str
    corpus_id: str
    severity: str
    ngram_containment: float
    ngram_jaccard: float
    longest_exact_span: int
    fuzzy_ratio: float
    minhash_similarity: float
    matched_ngrams: int
    excerpt: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ScanReport:
    """Structured summary of a corpus-vs-benchmark contamination scan."""

    corpus_size: int
    benchmark_size: int
    contaminated_benchmark_count: int
    contamination_rate: float
    severity_counts: dict[str, int]
    matches: list[ContaminationMatch]
    config: ScanConfig

    def to_dict(self) -> dict[str, Any]:
        return {
            "corpus_size": self.corpus_size,
            "benchmark_size": self.benchmark_size,
            "contaminated_benchmark_count": self.contaminated_benchmark_count,
            "contamination_rate": self.contamination_rate,
            "severity_counts": dict(self.severity_counts),
            "matches": [m.to_dict() for m in self.matches],
            "config": asdict(self.config),
        }


def normalize_text(
    text: str, *, lowercase: bool = True, strip_punctuation: bool = True
) -> str:
    """Normalize unicode, casing, punctuation, and whitespace deterministically."""
    normalized = unicodedata.normalize("NFKC", text)
    if lowercase:
        normalized = normalized.lower()
    if strip_punctuation:
        normalized = _PUNCT_RE.sub(" ", normalized)
    return _WHITESPACE_RE.sub(" ", normalized).strip()


def tokenize(
    text: str, *, lowercase: bool = True, strip_punctuation: bool = True
) -> list[str]:
    """Extract normalized alphanumeric word tokens."""
    norm = normalize_text(
        text, lowercase=lowercase, strip_punctuation=strip_punctuation
    )
    if not norm:
        return []
    if strip_punctuation:
        return _TOKEN_RE.findall(norm)
    return norm.split()


def word_ngrams(tokens: Sequence[str], n: int) -> set[tuple[str, ...]]:
    """Build the set of contiguous word n-grams for a token sequence."""
    if n < 1:
        raise ValueError("n must be >= 1")
    if not tokens:
        return set()
    if len(tokens) < n:
        return {tuple(tokens)}
    return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


def char_shingles(text: str, k: int = 4) -> set[str]:
    """Build character k-shingles from normalized text for fuzzy matching."""
    if k < 1:
        raise ValueError("k must be >= 1")
    if not text:
        return set()
    if len(text) < k:
        return {text}
    return {text[i : i + k] for i in range(len(text) - k + 1)}


def _hash_item(item: str) -> int:
    digest = hashlib.blake2b(item.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") % _MERSENNE_PRIME


def _minhash_coeffs(num_perms: int) -> list[tuple[int, int]]:
    """Deterministic universal hash coefficients (a, b) mod MERSENNE_PRIME."""
    coeffs: list[tuple[int, int]] = []
    for idx in range(num_perms):
        seed_a = hashlib.blake2b(f"a:{idx}".encode("ascii"), digest_size=8).digest()
        seed_b = hashlib.blake2b(f"b:{idx}".encode("ascii"), digest_size=8).digest()
        a = (int.from_bytes(seed_a, "big") % (_MERSENNE_PRIME - 1)) + 1
        b = int.from_bytes(seed_b, "big") % _MERSENNE_PRIME
        coeffs.append((a, b))
    return coeffs


def minhash_signature(shingles: set[str], num_perms: int = 32) -> tuple[int, ...]:
    """Compute a deterministic MinHash signature over a set of shingles."""
    if num_perms < 1:
        raise ValueError("num_perms must be >= 1")
    if not shingles:
        return tuple(0 for _ in range(num_perms))
    hashed = [_hash_item(s) for s in shingles]
    coeffs = _minhash_coeffs(num_perms)
    sig: list[int] = []
    for a, b in coeffs:
        min_val = min((a * h + b) % _MERSENNE_PRIME for h in hashed)
        sig.append(min_val)
    return tuple(sig)


def minhash_similarity(sig_a: Sequence[int], sig_b: Sequence[int]) -> float:
    """Estimate Jaccard similarity from two equal-length MinHash signatures."""
    if len(sig_a) != len(sig_b) or not sig_a:
        return 0.0
    matches = sum(1 for a, b in zip(sig_a, sig_b) if a == b)
    return matches / len(sig_a)


def longest_common_token_span(
    bench_tokens: Sequence[str], corpus_tokens: Sequence[str]
) -> tuple[int, int]:
    """Return (length, corpus_start_index) of the longest contiguous matching token span."""
    if not bench_tokens or not corpus_tokens:
        return 0, 0
    positions: dict[str, list[int]] = defaultdict(list)
    for idx, tok in enumerate(corpus_tokens):
        positions[tok].append(idx)

    best_len = 0
    best_corpus_start = 0
    prev_lengths: dict[int, int] = {}

    for tok in bench_tokens:
        curr_lengths: dict[int, int] = {}
        for c_idx in positions.get(tok, ()):
            length = prev_lengths.get(c_idx - 1, 0) + 1
            curr_lengths[c_idx] = length
            if length > best_len:
                best_len = length
                best_corpus_start = c_idx - length + 1
        prev_lengths = curr_lengths

    return best_len, best_corpus_start


def _best_window_fuzzy_ratio(
    bench_norm: str,
    bench_tokens: Sequence[str],
    corpus_norm: str,
    corpus_tokens: Sequence[str],
    span_start: int,
) -> tuple[float, str]:
    """Compute fuzzy similarity over the best-aligned window in the corpus document."""
    if not bench_norm or not corpus_norm:
        return 0.0, ""

    if len(corpus_tokens) <= int(len(bench_tokens) * 1.35) + 4:
        ratio = SequenceMatcher(None, bench_norm, corpus_norm, autojunk=False).ratio()
        excerpt = corpus_norm[:160]
        return ratio, excerpt

    # Slide a window around the longest exact span and also scan coarse windows.
    win_tokens = max(len(bench_tokens), 4)
    margin = max(2, win_tokens // 4)
    candidate_starts: set[int] = set()

    if span_start >= 0:
        candidate_starts.add(max(0, span_start - margin))

    step = max(1, win_tokens // 2)
    max_start = max(0, len(corpus_tokens) - win_tokens)
    for start in range(0, max_start + 1, step):
        candidate_starts.add(start)
    candidate_starts.add(max_start)

    best_ratio = 0.0
    best_excerpt = ""
    for start in sorted(candidate_starts):
        end = min(len(corpus_tokens), start + win_tokens + margin)
        window_text = " ".join(corpus_tokens[start:end])
        ratio = SequenceMatcher(None, bench_norm, window_text, autojunk=False).ratio()
        if ratio > best_ratio:
            best_ratio = ratio
            best_excerpt = window_text[:160]

    return best_ratio, best_excerpt


def _classify_severity(
    containment: float,
    fuzzy_ratio: float,
    longest_span: int,
    bench_token_count: int,
    config: ScanConfig,
) -> str:
    """Assign a contamination severity label based on overlap metrics."""
    if containment >= 0.95 or fuzzy_ratio >= 0.95 or (
        bench_token_count > 0 and longest_span >= bench_token_count
    ):
        return "exact"
    if (
        containment >= 0.60
        or fuzzy_ratio >= 0.85
        or longest_span >= max(config.min_exact_span * 2, 10)
    ):
        return "high"
    if (
        containment >= config.min_containment
        or fuzzy_ratio >= config.min_fuzzy_ratio
        or longest_span >= config.min_exact_span
    ):
        return "moderate"
    return "low"


@dataclass
class _IndexedDoc:
    doc: Document
    norm_text: str
    tokens: list[str]
    ngrams: set[tuple[str, ...]]
    shingles: set[str]
    signature: tuple[int, ...]


class ContaminationScanner:
    """Scans a training corpus against held-out benchmark items for data leakage."""

    def __init__(self, config: ScanConfig | None = None) -> None:
        self.config = config or ScanConfig()

    def _index_document(self, doc: Document) -> _IndexedDoc:
        norm = normalize_text(
            doc.text,
            lowercase=self.config.lowercase,
            strip_punctuation=self.config.strip_punctuation,
        )
        tokens = tokenize(
            doc.text,
            lowercase=self.config.lowercase,
            strip_punctuation=self.config.strip_punctuation,
        )
        ngrams = word_ngrams(tokens, self.config.ngram_size)
        shingles = char_shingles(norm, self.config.fuzzy_shingle_size)
        sig = minhash_signature(shingles, self.config.num_minhash_perms)
        return _IndexedDoc(
            doc=doc,
            norm_text=norm,
            tokens=tokens,
            ngrams=ngrams,
            shingles=shingles,
            signature=sig,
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
    ) -> ScanReport:
        """Scan corpus documents for n-gram and fuzzy leakage of benchmark items."""
        self._validate_unique_ids(corpus, "corpus")
        self._validate_unique_ids(benchmark, "benchmark")

        indexed_corpus = [self._index_document(d) for d in corpus]
        indexed_bench = [self._index_document(d) for d in benchmark]

        # Build inverted index from word n-grams -> corpus indices for fast exact recall.
        ngram_index: dict[tuple[str, ...], list[int]] = defaultdict(list)
        for c_idx, c_doc in enumerate(indexed_corpus):
            for ng in c_doc.ngrams:
                ngram_index[ng].append(c_idx)

        matches: list[ContaminationMatch] = []
        contaminated_bench_ids: set[str] = set()

        for b_doc in indexed_bench:
            if not b_doc.tokens:
                continue

            # Gather candidates via n-gram inverted index AND MinHash fuzzy similarity.
            candidate_indices: set[int] = set()
            for ng in b_doc.ngrams:
                for c_idx in ngram_index.get(ng, ()):
                    candidate_indices.add(c_idx)

            for c_idx, c_doc in enumerate(indexed_corpus):
                if c_idx in candidate_indices or not c_doc.tokens:
                    continue
                mh_sim = minhash_similarity(b_doc.signature, c_doc.signature)
                if mh_sim >= self.config.minhash_threshold:
                    candidate_indices.add(c_idx)
                elif len(b_doc.tokens) < self.config.ngram_size:
                    # Short benchmark items may miss full n-grams; evaluate directly.
                    candidate_indices.add(c_idx)

            for c_idx in sorted(candidate_indices):
                c_doc = indexed_corpus[c_idx]
                if not c_doc.tokens:
                    continue

                shared_ngrams = b_doc.ngrams & c_doc.ngrams
                matched_count = len(shared_ngrams)
                union_count = len(b_doc.ngrams | c_doc.ngrams)
                containment = (
                    matched_count / len(b_doc.ngrams) if b_doc.ngrams else 0.0
                )
                jaccard = matched_count / union_count if union_count else 0.0

                span_len, span_start = longest_common_token_span(
                    b_doc.tokens, c_doc.tokens
                )
                fuzzy_ratio, excerpt = _best_window_fuzzy_ratio(
                    b_doc.norm_text,
                    b_doc.tokens,
                    c_doc.norm_text,
                    c_doc.tokens,
                    span_start,
                )
                mh_sim = minhash_similarity(b_doc.signature, c_doc.signature)

                is_contaminated = (
                    containment >= self.config.min_containment
                    or fuzzy_ratio >= self.config.min_fuzzy_ratio
                    or span_len >= self.config.min_exact_span
                )
                if not is_contaminated:
                    continue

                severity = _classify_severity(
                    containment=containment,
                    fuzzy_ratio=fuzzy_ratio,
                    longest_span=span_len,
                    bench_token_count=len(b_doc.tokens),
                    config=self.config,
                )
                contaminated_bench_ids.add(b_doc.doc.doc_id)
                matches.append(
                    ContaminationMatch(
                        benchmark_id=b_doc.doc.doc_id,
                        corpus_id=c_doc.doc.doc_id,
                        severity=severity,
                        ngram_containment=round(containment, 4),
                        ngram_jaccard=round(jaccard, 4),
                        longest_exact_span=span_len,
                        fuzzy_ratio=round(fuzzy_ratio, 4),
                        minhash_similarity=round(mh_sim, 4),
                        matched_ngrams=matched_count,
                        excerpt=excerpt,
                    )
                )

        matches.sort(
            key=lambda m: (
                -_SEVERITY_ORDER[m.severity],
                -m.ngram_containment,
                -m.fuzzy_ratio,
                -m.longest_exact_span,
                m.benchmark_id,
                m.corpus_id,
            )
        )

        severity_counts = {"exact": 0, "high": 0, "moderate": 0, "low": 0}
        for match in matches:
            severity_counts[match.severity] += 1

        bench_size = len(benchmark)
        rate = round(len(contaminated_bench_ids) / bench_size, 4) if bench_size else 0.0

        return ScanReport(
            corpus_size=len(corpus),
            benchmark_size=bench_size,
            contaminated_benchmark_count=len(contaminated_bench_ids),
            contamination_rate=rate,
            severity_counts=severity_counts,
            matches=matches,
            config=self.config,
        )


def build_demo_dataset() -> tuple[list[Document], list[Document]]:
    """Build a deterministic demo corpus and benchmark illustrating leakage modes."""
    corpus = [
        Document(
            doc_id="train-001",
            text=(
                "Introductory economics lecture notes. Question: If a firm faces "
                "constant marginal cost and linear market demand, how does a "
                "monopolist choose output compared with perfect competition? "
                "Answer: It restricts quantity where marginal revenue equals marginal cost."
            ),
        ),
        Document(
            doc_id="train-002",
            text=(
                "A small bakery sells sourdough loaves each morning. When flour prices "
                "rise by twelve percent, the owner adjusts batch sizes and oven schedules "
                "to minimize waste while keeping regular customers supplied."
            ),
        ),
        Document(
            doc_id="train-003",
            text=(
                "Calculate the shortest path between node A and node F in a weighted "
                "directed graph with non negative edge weights using Dijkstra algorithm."
            ),
        ),
        Document(
            doc_id="train-004",
            text=(
                "Marine biologists recorded tidal salinity shifts across three coastal "
                "estuaries during late autumn storms and logged sensor drift."
            ),
        ),
    ]
    benchmark = [
        Document(
            doc_id="bench-exact-1",
            text=(
                "If a firm faces constant marginal cost and linear market demand, "
                "how does a monopolist choose output compared with perfect competition?"
            ),
        ),
        Document(
            doc_id="bench-fuzzy-2",
            text=(
                "Compute the shortest path from node A to node F in a weighted "
                "directed graph with nonnegative edge weights using Dijkstra's algorithm."
            ),
        ),
        Document(
            doc_id="bench-clean-3",
            text=(
                "Explain why hash tables degrade to linear lookup time when all keys "
                "collide into a single bucket chain."
            ),
        ),
    ]
    return corpus, benchmark
