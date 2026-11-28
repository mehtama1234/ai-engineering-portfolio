"""Least-privilege capability proxy separating model clients from tool servers."""

from .core import (
    RISK_LEVELS,
    CapabilityProxy,
    CapabilityToken,
    ProxyDecision,
    ToolCallRequest,
    ToolSpec,
    build_demo_report,
    scope_matches,
)

__version__ = "0.1.0"

__all__ = [
    "RISK_LEVELS",
    "CapabilityProxy",
    "CapabilityToken",
    "ProxyDecision",
    "ToolCallRequest",
    "ToolSpec",
    "__version__",
    "build_demo_report",
    "scope_matches",
]
