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

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ContaminationMatch",
    "ContaminationScanner",
    "Document",
    "ScanConfig",
    "ScanReport",
    "build_demo_dataset",
    "char_shingles",
    "longest_common_token_span",
    "minhash_signature",
    "normalize_text",
    "tokenize",
    "word_ngrams",
]
