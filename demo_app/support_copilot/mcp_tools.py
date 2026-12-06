"""AgentBox-gated MCP ticket & document tools with strict tenant isolation."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any

from .integrations_loader import load_agentbox_sidecar
from .retrieval import HybridTenantStore

ALLOWED_SUPPORT_TOOLS = frozenset({"search_docs", "create_ticket", "list_tickets", "get_ticket"})


@dataclass
class SupportTicket:
    ticket_id: str
    tenant_id: str
    subject: str
    description: str
    priority: str = "normal"
    status: str = "open"
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ticket_id": self.ticket_id,
            "tenant_id": self.tenant_id,
            "subject": self.subject,
            "description": self.description,
            "priority": self.priority,
            "status": self.status,
            "created_at": round(self.created_at, 3),
        }


class TicketStore:
    """Thread-safe tenant-scoped ticket store."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._counter = 1000
        self._tickets: dict[str, dict[str, SupportTicket]] = {}

    def create_ticket(
        self,
        tenant_id: str,
        subject: str,
        description: str,
        *,
        priority: str = "normal",
    ) -> SupportTicket:
        tenant = tenant_id.strip().lower()
        subj = subject.strip()
        desc = description.strip()
        if not tenant or not subj:
            raise ValueError("tenant_id and subject are required")
        prio = priority.strip().lower() if priority else "normal"
        if prio not in {"low", "normal", "high", "urgent"}:
            prio = "normal"
        with self._lock:
            self._counter += 1
            tid = f"TKT-{self._counter}"
            ticket = SupportTicket(
                ticket_id=tid,
                tenant_id=tenant,
                subject=subj,
                description=desc,
                priority=prio,
            )
            self._tickets.setdefault(tenant, {})[tid] = ticket
            return ticket

    def list_tickets(self, tenant_id: str) -> list[dict[str, Any]]:
        tenant = tenant_id.strip().lower()
        with self._lock:
            bucket = self._tickets.get(tenant, {})
            return [t.to_dict() for t in bucket.values()]

    def get_ticket(self, tenant_id: str, ticket_id: str) -> dict[str, Any] | None:
        tenant = tenant_id.strip().lower()
        with self._lock:
            ticket = self._tickets.get(tenant, {}).get(ticket_id)
            return ticket.to_dict() if ticket else None


class SupportMCPGateway:
    """Routes all MCP tool calls through the real AgentBox MCPSecuritySidecar."""

    def __init__(
        self,
        store: HybridTenantStore,
        tickets: TicketStore,
        *,
        hmac_secret: str = "support-copilot-agentbox-secret",
    ) -> None:
        sidecar_mod = load_agentbox_sidecar()
        policy = sidecar_mod.SidecarPolicy(
            allowed_tools=set(ALLOWED_SUPPORT_TOOLS),
            denied_arg_keys={"api_key", "password", "secret", "token"},
            hmac_secret=hmac_secret,
        )
        self.sidecar = sidecar_mod.MCPSecuritySidecar(policy=policy)
        self.store = store
        self.tickets = tickets
        self._req_counter = 0
        self._lock = threading.RLock()

    def sign_capability(self, tool: str, tenant: str) -> str:
        return str(self.sidecar.sign_capability(tool, tenant))

    def audit_log(self) -> list[dict[str, Any]]:
        return list(self.sidecar.audit_log)

    def call_tool(
        self,
        *,
        tool: str,
        tenant: str,
        arguments: dict[str, Any] | None = None,
        capability_token: str | None = None,
        request_id: int | str | None = None,
    ) -> dict[str, Any]:
        """Authorize via AgentBox JSON-RPC 2.0 sidecar, then execute tenant-scoped tool."""
        tenant_clean = tenant.strip().lower()
        with self._lock:
            self._req_counter += 1
            req_id = request_id if request_id is not None else self._req_counter

        token_to_send = (
            capability_token
            if capability_token is not None
            else self.sidecar.sign_capability(tool, tenant_clean)
        )
        envelope = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {
                "name": tool,
                "tenant": tenant_clean,
                "capability_token": token_to_send,
                "arguments": arguments or {},
            },
        }
        decision = self.sidecar.handle_jsonrpc(envelope)
        if "error" in decision:
            return decision

        sanitized_args = decision["result"]["sanitized_arguments"]
        output = self._dispatch_tool(tool, tenant_clean, sanitized_args)
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "status": "authorized",
                "tool": tool,
                "tenant": tenant_clean,
                "sanitized_arguments": sanitized_args,
                "output": output,
            },
        }

    def _dispatch_tool(self, tool: str, tenant: str, args: dict[str, Any]) -> dict[str, Any]:
        if tool == "search_docs":
            query = str(args.get("query") or args.get("q") or "")
            top_k = int(args.get("top_k") or 3)
            hits = [h.to_dict() for h in self.store.search(tenant, query, top_k=top_k)]
            return {"hits": hits, "count": len(hits)}

        if tool == "create_ticket":
            subject = str(args.get("subject") or "Support Request")
            description = str(args.get("description") or "")
            priority = str(args.get("priority") or "normal")
            ticket = self.tickets.create_ticket(tenant, subject, description, priority=priority)
            return {"ticket": ticket.to_dict()}

        if tool == "list_tickets":
            items = self.tickets.list_tickets(tenant)
            return {"tickets": items, "count": len(items)}

        if tool == "get_ticket":
            ticket_id = str(args.get("ticket_id") or "")
            ticket = self.tickets.get_ticket(tenant, ticket_id)
            if ticket is None:
                return {"found": False, "ticket": None}
            return {"found": True, "ticket": ticket}

        raise ValueError(f"Unsupported tool: {tool}")
