"""Structured AI product-spec linter."""

from .core import (
    DimensionResult,
    LintFinding,
    LintReport,
    PRDSpec,
    RubricWeights,
    get_demo_specs,
    lint_prd,
    parse_markdown_prd,
)
from .extensions import (
    BaselineClaim,
    BudgetConstraint,
    HypothesisItem,
    KillCriterion,
    RewriteSuggestion,
    StructuredMarkdownPRD,
    analyze_markdown_prd,
    parse_structured_markdown_prd,
    run_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "BaselineClaim",
    "BudgetConstraint",
    "DimensionResult",
    "HypothesisItem",
    "KillCriterion",
    "LintFinding",
    "LintReport",
    "PRDSpec",
    "RewriteSuggestion",
    "RubricWeights",
    "StructuredMarkdownPRD",
    "analyze_markdown_prd",
    "get_demo_specs",
    "lint_prd",
    "parse_markdown_prd",
    "parse_structured_markdown_prd",
    "run_benchmark",
]
