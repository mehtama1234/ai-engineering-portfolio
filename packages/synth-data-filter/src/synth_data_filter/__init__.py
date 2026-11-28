"""Multi-stage synthetic dataset deduplicator, complexity scorer, and diversity filter."""

from synth_data_filter.core import (
    ComplexityBreakdown,
    FilterConfig,
    FilterReport,
    KeptSample,
    MinHashIndex,
    RejectedSample,
    Sample,
    compute_minhash_signature,
    demo_samples,
    estimate_jaccard,
    extract_ngrams,
    filter_dataset,
    score_complexity,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ComplexityBreakdown",
    "FilterConfig",
    "FilterReport",
    "KeptSample",
    "MinHashIndex",
    "RejectedSample",
    "Sample",
    "compute_minhash_signature",
    "demo_samples",
    "estimate_jaccard",
    "extract_ngrams",
    "filter_dataset",
    "score_complexity",
]
