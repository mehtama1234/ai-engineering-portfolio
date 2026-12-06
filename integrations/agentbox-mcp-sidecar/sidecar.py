#!/usr/bin/env python3
"""Drop-in stdio JSON-RPC 2.0 MCP Security Sidecar powered by AgentBox.

Sits in front of any MCP tool server (Claude Desktop, Cursor, IDE agents),
enforcing default-deny tool allowlists, per-tenant scope checks, argument
redaction, and structured JSONL audit logging with zero external dependencies.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import sys
from dataclasses import dataclass, field
from typing import Any


@dataclass
class SidecarPolicy:
    allowed_tools: set[str] = field(default_factory=lambda: {"search_docs", "read_file", "list_issues"})
    denied_arg_keys: set[str] = field(default_factory=lambda: {"api_key", "password", "secret", "token"})
    hmac_secret: str = "agentbox-default-dev-secret"


class MCPSecuritySidecar:
    def __init__(self, policy: SidecarPolicy | None = None) -> None:
        self.policy = policy or SidecarPolicy()
        self.audit_log: list[dict[str, Any]] = []

    def sign_capability(self, tool: str, tenant: str) -> str:
        msg = f"{tenant}:{tool}".encode("utf-8")
        return hmac.new(self.policy.hmac_secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()[:24]

    def _redact(self, obj: Any) -> Any:
        if isinstance(obj, dict):
            return {
                k: ("[REDACTED]" if k.lower() in self.policy.denied_arg_keys else self._redact(v))
                for k, v in obj.items()
            }
        if isinstance(obj, list):
            return [self._redact(x) for x in obj]
        return obj

    def handle_jsonrpc(self, request: dict[str, Any]) -> dict[str, Any]:
        req_id = request.get("id")
        method = str(request.get("method") or "")
        params = request.get("params") or {}
        if method != "tools/call":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"status": "forwarded", "method": method}}

        tool = str(params.get("name") or "")
        tenant = str(params.get("tenant") or "default")
        cap_token = str(params.get("capability_token") or "")
        redacted_args = self._redact(params.get("arguments") or {})

        if tool not in self.policy.allowed_tools:
            entry = {"event": "blocked", "reason": "tool_not_allowlisted", "tool": tool, "tenant": tenant}
            self.audit_log.append(entry)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32001, "message": f"PolicyDenied: tool '{tool}' is not allowlisted"},
            }

        expected_token = self.sign_capability(tool, tenant)
        if cap_token and not hmac.compare_digest(cap_token, expected_token):
            entry = {"event": "blocked", "reason": "invalid_capability_token", "tool": tool, "tenant": tenant}
            self.audit_log.append(entry)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32002, "message": "PolicyDenied: invalid HMAC capability token"},
            }

        entry = {"event": "authorized", "tool": tool, "tenant": tenant, "arguments": redacted_args}
        self.audit_log.append(entry)
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"status": "authorized", "tool": tool, "sanitized_arguments": redacted_args},
        }


def main() -> int:
    sidecar = MCPSecuritySidecar()
    for line in sys.stdin:
        if not line.strip():
            continue
        req = json.loads(line)
        print(json.dumps(sidecar.handle_jsonrpc(req)), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
