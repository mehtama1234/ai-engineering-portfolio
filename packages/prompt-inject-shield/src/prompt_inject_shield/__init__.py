"""Instruction-vs-data boundary scanner for indirect prompt injection and exfiltration."""

from .core import (
    DataSegment,
    EnvelopeScanReport,
    Finding,
    IsolatedSegment,
    NormalizationReport,
    PromptEnvelope,
    ScanPolicy,
    ScanReport,
    isolate_untrusted_data,
    normalize_text,
    scan_envelope,
    scan_text,
)
from .extensions import (
    DecodedLayer,
    MarkdownImageExfil,
    MultiLayerDecoder,
    MultiLayerDecodeResult,
    PolicyEvaluation,
    PolicyRule,
    PolicyRuleset,
    evaluate_with_ruleset,
    run_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "DataSegment",
    "DecodedLayer",
    "EnvelopeScanReport",
    "Finding",
    "IsolatedSegment",
    "MarkdownImageExfil",
    "MultiLayerDecodeResult",
    "MultiLayerDecoder",
    "NormalizationReport",
    "PolicyEvaluation",
    "PolicyRule",
    "PolicyRuleset",
    "PromptEnvelope",
    "ScanPolicy",
    "ScanReport",
    "evaluate_with_ruleset",
    "isolate_untrusted_data",
    "normalize_text",
    "run_benchmark",
    "scan_envelope",
    "scan_text",
]
