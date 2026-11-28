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

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "DimensionResult",
    "LintFinding",
    "LintReport",
    "PRDSpec",
    "RubricWeights",
    "get_demo_specs",
    "lint_prd",
    "parse_markdown_prd",
]
