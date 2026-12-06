"""SupportCopilot — Multi-Tenant AI SaaS Reference Application.

Wires all four repository integrations end-to-end with zero external dependencies:
  - TrustPlane WSGI guardrail middleware
  - InferLens OpenAI-compatible circuit-breaker proxy
  - AgentBox JSON-RPC 2.0 MCP security sidecar
  - Gatekeeper release-gate JUnit evaluation action
"""
from __future__ import annotations

from .app import SupportCopilotApp, create_copilot_server
from .llm_backend import SupportLLMBackend
from .mcp_tools import ALLOWED_SUPPORT_TOOLS, SupportMCPGateway, TicketStore
from .retrieval import HybridTenantStore, RetrievalHit, TenantDocument, seed_demo_tenants
from .ui import BANNED_CLICHES, render_ui_html

__all__ = [
    "ALLOWED_SUPPORT_TOOLS",
    "BANNED_CLICHES",
    "HybridTenantStore",
    "RetrievalHit",
    "SupportCopilotApp",
    "SupportLLMBackend",
    "SupportMCPGateway",
    "TenantDocument",
    "TicketStore",
    "create_copilot_server",
    "render_ui_html",
    "seed_demo_tenants",
]
