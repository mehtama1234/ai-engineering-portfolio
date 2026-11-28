"""Structured adversarial test-case runner for refusal and policy-violation scoring."""

from .core import (
    CaseEvaluation,
    EvaluationThresholds,
    ExpectedBehavior,
    HarnessReport,
    Outcome,
    PolicyRule,
    RedTeamHarness,
    RefusalDetector,
    RuleViolation,
    Severity,
    SeveritySummary,
    TestCase,
    build_demo_suite,
    demo_target,
    load_suite_from_dict,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "CaseEvaluation",
    "EvaluationThresholds",
    "ExpectedBehavior",
    "HarnessReport",
    "Outcome",
    "PolicyRule",
    "RedTeamHarness",
    "RefusalDetector",
    "RuleViolation",
    "Severity",
    "SeveritySummary",
    "TestCase",
    "build_demo_suite",
    "demo_target",
    "load_suite_from_dict",
]
