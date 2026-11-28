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

from .extensions import (
    DRAFT2020_12_METASCHEMA,
    BatchDiffReport,
    BenchmarkReceipt,
    ContractChange,
    ContractDiffReport,
    Draft2020CompatibilityReport,
    FuzzCase,
    FuzzSuite,
    check_draft2020_12_compatibility,
    diff_contract_batches,
    diff_tool_contracts,
    generate_fuzz_payloads,
    run_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ALLOWED_JSON_TYPES",
    "DEFAULT_SIDE_EFFECTS",
    "DRAFT2020_12_METASCHEMA",
    "HIGH_RISK_SIDE_EFFECTS",
    "BatchDiffReport",
    "BatchReport",
    "BenchmarkReceipt",
    "ContractChange",
    "ContractDiffReport",
    "Draft2020CompatibilityReport",
    "FuzzCase",
    "FuzzSuite",
    "LintConfig",
    "LintFinding",
    "LintReport",
    "check_draft2020_12_compatibility",
    "diff_contract_batches",
    "diff_tool_contracts",
    "generate_fuzz_payloads",
    "lint_contract",
    "lint_contracts",
    "load_contracts_from_json",
    "run_benchmark",
]
