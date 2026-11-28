"""Declarative governance rule engine for pass/fail CI release checks."""

from .core import (
    Condition,
    ConditionEvaluation,
    GateReport,
    Operator,
    PolicyEngine,
    PolicyRule,
    PolicySuite,
    RuleEvaluation,
    Severity,
    Waiver,
    build_demo_payload,
    build_demo_suite,
    build_demo_waivers,
    evaluate_condition,
    is_waiver_active,
    load_suite_from_dict,
    load_suite_from_json,
    load_waivers_from_dict,
    resolve_field,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "Condition",
    "ConditionEvaluation",
    "GateReport",
    "Operator",
    "PolicyEngine",
    "PolicyRule",
    "PolicySuite",
    "RuleEvaluation",
    "Severity",
    "Waiver",
    "build_demo_payload",
    "build_demo_suite",
    "build_demo_waivers",
    "evaluate_condition",
    "is_waiver_active",
    "load_suite_from_dict",
    "load_suite_from_json",
    "load_waivers_from_dict",
    "resolve_field",
]
