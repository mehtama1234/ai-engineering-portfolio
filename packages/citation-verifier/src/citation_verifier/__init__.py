"""Verify that every claim sentence in a generated answer is supported by an exact retrieved span."""

from .core import (
    ClaimSentence,
    ClaimVerification,
    SourceSpan,
    SpanMatch,
    VerificationConfig,
    VerificationReport,
    extract_citations,
    find_best_exact_span,
    split_claim_sentences,
    verify_answer,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ClaimSentence",
    "ClaimVerification",
    "SourceSpan",
    "SpanMatch",
    "VerificationConfig",
    "VerificationReport",
    "extract_citations",
    "find_best_exact_span",
    "split_claim_sentences",
    "verify_answer",
]
