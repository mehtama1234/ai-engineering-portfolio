"""N-gram and fuzzy-overlap contamination scanner for training corpora and benchmarks."""

from .core import (
    ContaminationMatch,
    ContaminationScanner,
    Document,
    ScanConfig,
    ScanReport,
    build_demo_dataset,
    char_shingles,
    longest_common_token_span,
    minhash_signature,
    normalize_text,
    tokenize,
    word_ngrams,
)

from .extensions import (
    ContaminationHit13Gram,
    InflationBounds,
    MinHash13GramScanner,
    MinHashLSHIndex,
    Scanner13GramConfig,
    Scanner13GramReport,
    SplitMask,
    compute_inflation_bounds,
    paraphrase_normalize,
    paraphrase_tokens,
    run_benchmark,
    token_shingle_minhash,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ContaminationHit13Gram",
    "ContaminationMatch",
    "ContaminationScanner",
    "Document",
    "InflationBounds",
    "MinHash13GramScanner",
    "MinHashLSHIndex",
    "ScanConfig",
    "ScanReport",
    "Scanner13GramConfig",
    "Scanner13GramReport",
    "SplitMask",
    "build_demo_dataset",
    "char_shingles",
    "compute_inflation_bounds",
    "longest_common_token_span",
    "minhash_signature",
    "normalize_text",
    "paraphrase_normalize",
    "paraphrase_tokens",
    "run_benchmark",
    "token_shingle_minhash",
    "tokenize",
    "word_ngrams",
]
