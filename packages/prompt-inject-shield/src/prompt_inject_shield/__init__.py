"""Instruction-vs-data boundary scanner for indirect prompt injection and exfiltration."""

from .core import (
    DataSegment,
    Finding,
    IsolatedSegment,
    NormalizationReport,
    PromptEnvelope,
    ScanPolicy,
    ScanReport,
    EnvelopeScanReport,
    isolate_untrusted_data,
    normalize_text,
    scan_envelope,
    scan_text,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "DataSegment",
    "EnvelopeScanReport",
    "Finding",
    "IsolatedSegment",
    "NormalizationReport",
    "PromptEnvelope",
    "ScanPolicy",
    "ScanReport",
    "isolate_untrusted_data",
    "normalize_text",
    "scan_envelope",
    "scan_text",
]
