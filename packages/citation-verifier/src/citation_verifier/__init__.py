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
from .extensions import (
    ContradictionFinding,
    ContradictionReport,
    EntityMention,
    NumericMention,
    detect_contradictions,
    extract_entity_mentions,
    extract_numeric_mentions,
    render_html_diff,
    render_report_html,
    run_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ClaimSentence",
    "ClaimVerification",
    "ContradictionFinding",
    "ContradictionReport",
    "EntityMention",
    "NumericMention",
    "SourceSpan",
    "SpanMatch",
    "VerificationConfig",
    "VerificationReport",
    "detect_contradictions",
    "extract_citations",
    "extract_entity_mentions",
    "extract_numeric_mentions",
    "find_best_exact_span",
    "render_html_diff",
    "render_report_html",
    "run_benchmark",
    "split_claim_sentences",
    "verify_answer",
]
