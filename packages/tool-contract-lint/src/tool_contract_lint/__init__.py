"""Static validator for JSON tool schemas."""

from .core import (
    ALLOWED_JSON_TYPES,
    DEFAULT_SIDE_EFFECTS,
    HIGH_RISK_SIDE_EFFECTS,
    BatchReport,
    LintConfig,
    LintFinding,
    LintReport,
    lint_contract,
    lint_contracts,
    load_contracts_from_json,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ALLOWED_JSON_TYPES",
    "DEFAULT_SIDE_EFFECTS",
    "HIGH_RISK_SIDE_EFFECTS",
    "BatchReport",
    "LintConfig",
    "LintFinding",
    "LintReport",
    "lint_contract",
    "lint_contracts",
    "load_contracts_from_json",
]
