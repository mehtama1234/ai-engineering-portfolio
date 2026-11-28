"""Production extensions: JSON-RPC 2.0 MCP router, tenant manifests, redaction, and JSONL audit log."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, TextIO

from .core import (
    GENESIS_AUDIT_HASH,
    RISK_LEVELS,
    SENSITIVE_ARG_KEYS,
    CapabilityProxy,
    CapabilityToken,
    ToolCallRequest,
    ToolSpec,
    _canonical_json,
    _normalize_path,
    _path_within_prefix,
    scope_matches,
)

# Standard JSON-RPC 2.0 and MCP proxy error codes
JSONRPC_PARSE_ERROR = -32700
JSONRPC_INVALID_REQUEST = -32600
JSONRPC_METHOD_NOT_FOUND = -32601
JSONRPC_INVALID_PARAMS = -32602
MCP_TENANT_UNAUTHORIZED = -32001
MCP_TENANT_QUOTA_EXCEEDED = -32002
MCP_TENANT_POLICY_DENIED = -32003
MCP_CAPABILITY_DENIED = -32004

MCP_PROTOCOL_VERSION = "2025-03-26"

REDACTION_MODES: frozenset[str] = frozenset({"mask", "hash", "drop"})

ToolHandler = Callable[[str, str, dict[str, Any]], Any]


@dataclass(frozen=True)
class RedactionRule:
    """Declarative rule for redacting sensitive argument keys or values."""

    name: str
    key_patterns: tuple[str, ...] = ()
    value_patterns: tuple[str, ...] = ()
    replacement: str = "[REDACTED]"
    mode: str = "mask"

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("redaction rule name must be non-empty")
        if self.mode not in REDACTION_MODES:
            raise ValueError(f"unsupported redaction mode: {self.mode!r}")
        if not self.key_patterns and not self.value_patterns:
            raise ValueError("redaction rule must specify at least one key or value pattern")
        # Validate regex patterns eagerly so invalid rules fail fast.
        for pattern in self.key_patterns:
            re.compile(pattern, re.IGNORECASE)
        for pattern in self.value_patterns:
            re.compile(pattern)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "key_patterns": list(self.key_patterns),
            "value_patterns": list(self.value_patterns),
            "replacement": self.replacement,
            "mode": self.mode,
        }


DEFAULT_REDACTION_RULES: tuple[RedactionRule, ...] = (
    RedactionRule(
        name="sensitive_key_names",
        key_patterns=(
            r"^(?:api[_-]?key|authorization|credential|password|secret|token)$",
            r"(?:secret|password|token|api[_-]?key|private[_-]?key)",
        ),
        replacement="[REDACTED]",
        mode="mask",
    ),
    RedactionRule(
        name="bearer_or_api_secret_values",
        value_patterns=(
            r"Bearer\s+[A-Za-z0-9\-._~+/]+=*",
            r"\bsk-[A-Za-z0-9]{12,}\b",
            r"\bghp_[A-Za-z0-9]{20,}\b",
            r"\bAKIA[0-9A-Z]{16}\b",
        ),
        replacement="[REDACTED_SECRET]",
        mode="mask",
    ),
)


class ArgumentRedactor:
    """Deterministic recursive argument redactor with structured rule-hit reporting."""

    def __init__(
        self,
        rules: tuple[RedactionRule, ...] | list[RedactionRule] = (),
        *,
        include_defaults: bool = True,
    ) -> None:
        combined: list[RedactionRule] = []
        if include_defaults:
            combined.extend(DEFAULT_REDACTION_RULES)
        combined.extend(rules)
        self._rules: tuple[RedactionRule, ...] = tuple(combined)
        self._compiled: tuple[
            tuple[RedactionRule, tuple[re.Pattern[str], ...], tuple[re.Pattern[str], ...]],
            ...,
        ] = tuple(
            (
                rule,
                tuple(re.compile(p, re.IGNORECASE) for p in rule.key_patterns),
                tuple(re.compile(p) for p in rule.value_patterns),
            )
            for rule in self._rules
        )

    @property
    def rules(self) -> tuple[RedactionRule, ...]:
        return self._rules

    @staticmethod
    def _hash_value(value: Any) -> str:
        digest = hashlib.sha256(str(value).encode("utf-8")).hexdigest()[:12]
        return f"sha256:{digest}"

    def _redact_value(
        self,
        value: Any,
        path: str,
        events: list[str],
    ) -> Any:
        if isinstance(value, dict):
            return self._redact_dict(value, path, events)
        if isinstance(value, list):
            return [
                self._redact_value(item, f"{path}[{idx}]", events)
                for idx, item in enumerate(value)
            ]
        if isinstance(value, tuple):
            return [
                self._redact_value(item, f"{path}[{idx}]", events)
                for idx, item in enumerate(value)
            ]
        if isinstance(value, str):
            current = value
            for rule, _key_pats, val_pats in self._compiled:
                if not val_pats:
                    continue
                for pat in val_pats:
                    if pat.search(current):
                        if rule.mode == "hash":
                            current = pat.sub(
                                lambda m: self._hash_value(m.group(0)), current
                            )
                        elif rule.mode == "drop":
                            current = ""
                        else:
                            current = pat.sub(rule.replacement, current)
                        events.append(f"{rule.name}:{path}")
            return current
        return value

    def _redact_dict(
        self,
        mapping: dict[str, Any],
        prefix: str,
        events: list[str],
    ) -> dict[str, Any]:
        redacted: dict[str, Any] = {}
        for key in sorted(mapping):
            raw_val = mapping[key]
            field_path = f"{prefix}.{key}" if prefix else key
            lowered = key.lower()

            matched_rule: RedactionRule | None = None
            for rule, key_pats, _val_pats in self._compiled:
                if any(pat.search(key) for pat in key_pats):
                    matched_rule = rule
                    break
            if matched_rule is None and lowered in SENSITIVE_ARG_KEYS:
                matched_rule = DEFAULT_REDACTION_RULES[0]

            if matched_rule is not None:
                events.append(f"{matched_rule.name}:{field_path}")
                if matched_rule.mode == "drop":
                    continue
                if matched_rule.mode == "hash":
                    redacted[key] = self._hash_value(raw_val)
                else:
                    redacted[key] = matched_rule.replacement
                continue

            redacted[key] = self._redact_value(raw_val, field_path, events)
        return redacted

    def redact(self, arguments: dict[str, Any]) -> tuple[dict[str, Any], tuple[str, ...]]:
        """Return (redacted_arguments, sorted_redaction_events) without mutating input."""
        events: list[str] = []
        redacted = self._redact_dict(arguments, "", events)
        return redacted, tuple(sorted(set(events)))


@dataclass(frozen=True)
class TenantScopeManifest:
    """Per-tenant scope, risk, path, quota, and redaction policy manifest."""

    tenant_id: str
    allowed_servers: tuple[str, ...]
    allowed_scopes: tuple[str, ...]
    denied_tools: tuple[str, ...] = ()
    path_prefixes: tuple[str, ...] = ()
    max_risk: str = "medium"
    max_requests_per_session: int = 100
    redaction_rules: tuple[RedactionRule, ...] = ()
    allow_batch: bool = True

    def __post_init__(self) -> None:
        if not self.tenant_id or not self.tenant_id.strip():
            raise ValueError("tenant_id must be a non-empty string")
        if self.max_risk not in RISK_LEVELS:
            raise ValueError(f"unsupported max_risk: {self.max_risk!r}")
        if self.max_requests_per_session < 1:
            raise ValueError("max_requests_per_session must be at least 1")
        if "*" in self.allowed_servers:
            raise ValueError("bare wildcard '*' server is forbidden in tenant manifest")
        if "*" in self.allowed_scopes:
            raise ValueError("bare wildcard '*' scope is forbidden in tenant manifest")

        object.__setattr__(self, "allowed_servers", tuple(sorted(set(self.allowed_servers))))
        object.__setattr__(self, "allowed_scopes", tuple(sorted(set(self.allowed_scopes))))
        object.__setattr__(self, "denied_tools", tuple(sorted(set(self.denied_tools))))
        object.__setattr__(
            self,
            "path_prefixes",
            tuple(sorted({_normalize_path(p) for p in self.path_prefixes if p})),
        )

    def permits_tool_spec(self, spec: ToolSpec) -> tuple[bool, str, str]:
        """Check whether a registered ToolSpec is permitted by this tenant manifest."""
        if spec.server not in self.allowed_servers:
            return (
                False,
                "TENANT_SERVER_DENIED",
                f"Tenant {self.tenant_id!r} cannot access server {spec.server!r}.",
            )
        if spec.qualified_name in self.denied_tools or spec.tool in self.denied_tools:
            return (
                False,
                "TENANT_EXPLICIT_DENY",
                f"Tool {spec.qualified_name} is explicitly denied for tenant {self.tenant_id!r}.",
            )
        if RISK_LEVELS[spec.risk_level] > RISK_LEVELS[self.max_risk]:
            return (
                False,
                "TENANT_RISK_EXCEEDED",
                (
                    f"Tool risk {spec.risk_level!r} exceeds tenant {self.tenant_id!r} "
                    f"ceiling {self.max_risk!r}."
                ),
            )
        missing = [
            req
            for req in spec.required_scopes
            if not any(scope_matches(granted, req) for granted in self.allowed_scopes)
        ]
        if missing:
            return (
                False,
                "TENANT_SCOPE_DENIED",
                f"Tenant {self.tenant_id!r} lacks required scopes: {', '.join(missing)}.",
            )
        return True, "TENANT_ALLOW", "Tool permitted by tenant manifest."

    def permits_arguments(self, spec: ToolSpec, arguments: dict[str, Any]) -> tuple[bool, str, str]:
        """Validate path boundaries against the tenant's path_prefixes."""
        if not self.path_prefixes:
            return True, "TENANT_ARGS_ALLOW", "No tenant path restrictions configured."
        for path_param in spec.path_parameters:
            if path_param in arguments:
                raw_path = str(arguments[path_param])
                if not any(_path_within_prefix(raw_path, p) for p in self.path_prefixes):
                    return (
                        False,
                        "TENANT_PATH_DENIED",
                        f"Path argument {path_param!r} escapes tenant {self.tenant_id!r} prefixes.",
                    )
        return True, "TENANT_ARGS_ALLOW", "Arguments permitted by tenant manifest."

    def to_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "allowed_servers": list(self.allowed_servers),
            "allowed_scopes": list(self.allowed_scopes),
            "denied_tools": list(self.denied_tools),
            "path_prefixes": list(self.path_prefixes),
            "max_risk": self.max_risk,
            "max_requests_per_session": self.max_requests_per_session,
            "redaction_rules": [r.to_dict() for r in self.redaction_rules],
            "allow_batch": self.allow_batch,
        }


@dataclass(frozen=True)
class AuditRecord:
    """Structured hash-chained JSONL audit event for MCP JSON-RPC routing."""

    seq: int
    timestamp: int
    tenant_id: str
    client_id: str
    jsonrpc_id: str | int | None
    method: str
    server: str
    tool: str
    allowed: bool
    reason_code: str
    error_code: int | None
    redacted_arguments: dict[str, Any]
    redactions_applied: tuple[str, ...]
    latency_us: int
    prev_hash: str
    entry_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "timestamp": self.timestamp,
            "tenant_id": self.tenant_id,
            "client_id": self.client_id,
            "jsonrpc_id": self.jsonrpc_id,
            "method": self.method,
            "server": self.server,
            "tool": self.tool,
            "allowed": self.allowed,
            "reason_code": self.reason_code,
            "error_code": self.error_code,
            "redacted_arguments": self.redacted_arguments,
            "redactions_applied": list(self.redactions_applied),
            "latency_us": self.latency_us,
            "prev_hash": self.prev_hash,
            "entry_hash": self.entry_hash,
        }

    def to_jsonl(self) -> str:
        return _canonical_json(self.to_dict())


def _compute_record_hash(payload: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


class JsonlAuditLog:
    """Append-only, SHA-256 hash-chained structured JSONL audit log."""

    def __init__(
        self,
        *,
        sink_path: Path | str | None = None,
        stream: TextIO | None = None,
    ) -> None:
        self._records: list[AuditRecord] = []
        self._sink_path = Path(sink_path) if sink_path is not None else None
        self._stream = stream

    @property
    def records(self) -> tuple[AuditRecord, ...]:
        return tuple(self._records)

    def __len__(self) -> int:
        return len(self._records)

    def append(
        self,
        *,
        timestamp: int,
        tenant_id: str,
        client_id: str,
        jsonrpc_id: str | int | None,
        method: str,
        server: str,
        tool: str,
        allowed: bool,
        reason_code: str,
        error_code: int | None,
        redacted_arguments: dict[str, Any],
        redactions_applied: tuple[str, ...],
        latency_us: int,
    ) -> AuditRecord:
        seq = len(self._records) + 1
        prev_hash = self._records[-1].entry_hash if self._records else GENESIS_AUDIT_HASH
        hash_payload = {
            "seq": seq,
            "timestamp": timestamp,
            "tenant_id": tenant_id,
            "client_id": client_id,
            "jsonrpc_id": jsonrpc_id,
            "method": method,
            "server": server,
            "tool": tool,
            "allowed": allowed,
            "reason_code": reason_code,
            "error_code": error_code,
            "redacted_arguments": redacted_arguments,
            "redactions_applied": list(redactions_applied),
            "prev_hash": prev_hash,
        }
        entry_hash = _compute_record_hash(hash_payload)
        record = AuditRecord(
            seq=seq,
            timestamp=timestamp,
            tenant_id=tenant_id,
            client_id=client_id,
            jsonrpc_id=jsonrpc_id,
            method=method,
            server=server,
            tool=tool,
            allowed=allowed,
            reason_code=reason_code,
            error_code=error_code,
            redacted_arguments=redacted_arguments,
            redactions_applied=redactions_applied,
            latency_us=latency_us,
            prev_hash=prev_hash,
            entry_hash=entry_hash,
        )
        self._records.append(record)
        line = record.to_jsonl() + "\n"
        if self._stream is not None:
            self._stream.write(line)
            self._stream.flush()
        if self._sink_path is not None:
            self._sink_path.parent.mkdir(parents=True, exist_ok=True)
            with self._sink_path.open("a", encoding="utf-8") as fh:
                fh.write(line)
        return record

    def to_jsonl(self) -> str:
        """Render the complete audit log as newline-delimited JSON."""
        if not self._records:
            return ""
        return "\n".join(r.to_jsonl() for r in self._records) + "\n"

    def verify_chain(self) -> bool:
        """Verify SHA-256 hash chain across all in-memory records."""
        return self.verify_jsonl(self.to_jsonl())

    @staticmethod
    def verify_jsonl(raw_jsonl: str) -> bool:
        """Parse and verify SHA-256 hash chain integrity of serialized JSONL."""
        lines = [line for line in raw_jsonl.splitlines() if line.strip()]
        expected_prev = GENESIS_AUDIT_HASH
        for idx, line in enumerate(lines, start=1):
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                return False
            if not isinstance(item, dict):
                return False
            if item.get("seq") != idx:
                return False
            if item.get("prev_hash") != expected_prev:
                return False
            entry_hash = item.get("entry_hash")
            if not isinstance(entry_hash, str):
                return False
            hash_payload = {
                "seq": item.get("seq"),
                "timestamp": item.get("timestamp"),
                "tenant_id": item.get("tenant_id"),
                "client_id": item.get("client_id"),
                "jsonrpc_id": item.get("jsonrpc_id"),
                "method": item.get("method"),
                "server": item.get("server"),
                "tool": item.get("tool"),
                "allowed": item.get("allowed"),
                "reason_code": item.get("reason_code"),
                "error_code": item.get("error_code"),
                "redacted_arguments": item.get("redacted_arguments"),
                "redactions_applied": item.get("redactions_applied"),
                "prev_hash": item.get("prev_hash"),
            }
            recomputed = _compute_record_hash(hash_payload)
            if not hmac.compare_digest(recomputed, entry_hash):
                return False
            expected_prev = entry_hash
        return True

    def summary(self) -> dict[str, Any]:
        allowed = sum(1 for r in self._records if r.allowed)
        denied = len(self._records) - allowed
        redactions = sum(len(r.redactions_applied) for r in self._records)
        return {
            "total_events": len(self._records),
            "allowed": allowed,
            "denied": denied,
            "redactions_applied": redactions,
            "chain_valid": self.verify_chain(),
        }


class McpJsonRpcRouter:
    """JSON-RPC 2.0 MCP request router enforcing tenant manifests, redaction, and audit logging."""

    def __init__(
        self,
        proxy: CapabilityProxy,
        *,
        manifests: list[TenantScopeManifest] | None = None,
        global_redaction_rules: tuple[RedactionRule, ...] | list[RedactionRule] = (),
        audit_log: JsonlAuditLog | None = None,
        redact_upstream: bool = False,
    ) -> None:
        self._proxy = proxy
        self._manifests: dict[str, TenantScopeManifest] = {}
        self._tenant_redactors: dict[str, ArgumentRedactor] = {}
        self._tenant_counts: dict[str, int] = {}
        self._handlers: dict[tuple[str, str], ToolHandler] = {}
        self._global_redaction_rules = tuple(global_redaction_rules)
        self._default_redactor = ArgumentRedactor(self._global_redaction_rules)
        self._audit_log = audit_log if audit_log is not None else JsonlAuditLog()
        self._redact_upstream = redact_upstream
        if manifests:
            for manifest in manifests:
                self.register_tenant(manifest)

    @property
    def proxy(self) -> CapabilityProxy:
        return self._proxy

    @property
    def audit_log(self) -> JsonlAuditLog:
        return self._audit_log

    def register_tenant(self, manifest: TenantScopeManifest) -> None:
        """Register or replace a tenant's scope manifest and compiled redactor."""
        self._manifests[manifest.tenant_id] = manifest
        combined_rules = self._global_redaction_rules + manifest.redaction_rules
        self._tenant_redactors[manifest.tenant_id] = ArgumentRedactor(combined_rules)

    def get_tenant_manifest(self, tenant_id: str) -> TenantScopeManifest | None:
        return self._manifests.get(tenant_id)

    def register_handler(self, server: str, tool: str, handler: ToolHandler) -> None:
        """Register an upstream execution callback for an authorized tool."""
        self._handlers[(server, tool)] = handler

    @staticmethod
    def _error_response(
        req_id: str | int | None,
        code: int,
        message: str,
        data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        err: dict[str, Any] = {"code": code, "message": message}
        if data is not None:
            err["data"] = data
        return {"jsonrpc": "2.0", "id": req_id, "error": err}

    @staticmethod
    def _result_response(req_id: str | int | None, result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _resolve_tool_target(self, params: dict[str, Any]) -> tuple[str, str] | None:
        raw_name = params.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            return None
        raw_name = raw_name.strip()
        if ":" in raw_name:
            server, tool = raw_name.split(":", 1)
            server = server.strip()
            tool = tool.strip()
            if not server or not tool:
                return None
            return server, tool
        server_val = params.get("server")
        if isinstance(server_val, str) and server_val.strip():
            return server_val.strip(), raw_name
        # Fallback: unambiguous tool name across registered tools
        matches = [spec for spec in self._proxy.list_tools() if spec.tool == raw_name]
        if len(matches) == 1:
            return matches[0].server, matches[0].tool
        return None

    def _handle_single(
        self,
        payload: Any,
        *,
        tenant_id: str,
        client_id: str,
        token: CapabilityToken | None,
        timestamp: int,
    ) -> dict[str, Any]:
        start_ns = time.perf_counter_ns()

        if not isinstance(payload, dict):
            latency_us = (time.perf_counter_ns() - start_ns) // 1000
            self._audit_log.append(
                timestamp=timestamp,
                tenant_id=tenant_id,
                client_id=client_id,
                jsonrpc_id=None,
                method="",
                server="",
                tool="",
                allowed=False,
                reason_code="INVALID_REQUEST",
                error_code=JSONRPC_INVALID_REQUEST,
                redacted_arguments={},
                redactions_applied=(),
                latency_us=latency_us,
            )
            return self._error_response(
                None,
                JSONRPC_INVALID_REQUEST,
                "Invalid Request: JSON-RPC payload must be an object.",
            )

        req_id = payload.get("id")
        if req_id is not None and not isinstance(req_id, (str, int)):
            req_id = None

        method = payload.get("method")
        if payload.get("jsonrpc") != "2.0" or not isinstance(method, str) or not method:
            latency_us = (time.perf_counter_ns() - start_ns) // 1000
            self._audit_log.append(
                timestamp=timestamp,
                tenant_id=tenant_id,
                client_id=client_id,
                jsonrpc_id=req_id,
                method=str(method or ""),
                server="",
                tool="",
                allowed=False,
                reason_code="INVALID_REQUEST",
                error_code=JSONRPC_INVALID_REQUEST,
                redacted_arguments={},
                redactions_applied=(),
                latency_us=latency_us,
            )
            return self._error_response(
                req_id,
                JSONRPC_INVALID_REQUEST,
                "Invalid Request: jsonrpc='2.0' and non-empty string method are required.",
            )

        manifest = self._manifests.get(tenant_id)
        if manifest is None:
            latency_us = (time.perf_counter_ns() - start_ns) // 1000
            self._audit_log.append(
                timestamp=timestamp,
                tenant_id=tenant_id,
                client_id=client_id,
                jsonrpc_id=req_id,
                method=method,
                server="",
                tool="",
                allowed=False,
                reason_code="UNKNOWN_TENANT",
                error_code=MCP_TENANT_UNAUTHORIZED,
                redacted_arguments={},
                redactions_applied=(),
                latency_us=latency_us,
            )
            return self._error_response(
                req_id,
                MCP_TENANT_UNAUTHORIZED,
                f"Tenant {tenant_id!r} is not registered.",
                {"reason_code": "UNKNOWN_TENANT"},
            )

        used_tenant_calls = self._tenant_counts.get(tenant_id, 0)
        if used_tenant_calls >= manifest.max_requests_per_session:
            latency_us = (time.perf_counter_ns() - start_ns) // 1000
            self._audit_log.append(
                timestamp=timestamp,
                tenant_id=tenant_id,
                client_id=client_id,
                jsonrpc_id=req_id,
                method=method,
                server="",
                tool="",
                allowed=False,
                reason_code="TENANT_QUOTA_EXCEEDED",
                error_code=MCP_TENANT_QUOTA_EXCEEDED,
                redacted_arguments={},
                redactions_applied=(),
                latency_us=latency_us,
            )
            return self._error_response(
                req_id,
                MCP_TENANT_QUOTA_EXCEEDED,
                f"Tenant {tenant_id!r} session quota ({manifest.max_requests_per_session}) exhausted.",
                {"reason_code": "TENANT_QUOTA_EXCEEDED"},
            )

        if method == "initialize":
            self._tenant_counts[tenant_id] = used_tenant_calls + 1
            latency_us = (time.perf_counter_ns() - start_ns) // 1000
            self._audit_log.append(
                timestamp=timestamp,
                tenant_id=tenant_id,
                client_id=client_id,
                jsonrpc_id=req_id,
                method=method,
                server="",
                tool="",
                allowed=True,
                reason_code="INITIALIZE_OK",
                error_code=None,
                redacted_arguments={},
                redactions_applied=(),
                latency_us=latency_us,
            )
            return self._result_response(
                req_id,
                {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "mcp-perm-proxy", "tenant": tenant_id},
                },
            )

        if method == "tools/list":
            self._tenant_counts[tenant_id] = used_tenant_calls + 1
            visible_tools = []
            for spec in self._proxy.list_tools():
                ok, _code, _msg = manifest.permits_tool_spec(spec)
                if ok:
                    visible_tools.append(
                        {
                            "name": spec.qualified_name,
                            "server": spec.server,
                            "tool": spec.tool,
                            "risk_level": spec.risk_level,
                            "read_only": spec.read_only,
                            "required_scopes": list(spec.required_scopes),
                        }
                    )
            latency_us = (time.perf_counter_ns() - start_ns) // 1000
            self._audit_log.append(
                timestamp=timestamp,
                tenant_id=tenant_id,
                client_id=client_id,
                jsonrpc_id=req_id,
                method=method,
                server="",
                tool="",
                allowed=True,
                reason_code="TOOLS_LIST_OK",
                error_code=None,
                redacted_arguments={},
                redactions_applied=(),
                latency_us=latency_us,
            )
            return self._result_response(req_id, {"tools": visible_tools})

        if method != "tools/call":
            latency_us = (time.perf_counter_ns() - start_ns) // 1000
            self._audit_log.append(
                timestamp=timestamp,
                tenant_id=tenant_id,
                client_id=client_id,
                jsonrpc_id=req_id,
                method=method,
                server="",
                tool="",
                allowed=False,
                reason_code="METHOD_NOT_FOUND",
                error_code=JSONRPC_METHOD_NOT_FOUND,
                redacted_arguments={},
                redactions_applied=(),
                latency_us=latency_us,
            )
            return self._error_response(
                req_id,
                JSONRPC_METHOD_NOT_FOUND,
                f"Method {method!r} is not supported.",
                {"reason_code": "METHOD_NOT_FOUND"},
            )

        # tools/call handling
        params = payload.get("params")
        if not isinstance(params, dict):
            latency_us = (time.perf_counter_ns() - start_ns) // 1000
            self._audit_log.append(
                timestamp=timestamp,
                tenant_id=tenant_id,
                client_id=client_id,
                jsonrpc_id=req_id,
                method=method,
                server="",
                tool="",
                allowed=False,
                reason_code="INVALID_PARAMS",
                error_code=JSONRPC_INVALID_PARAMS,
                redacted_arguments={},
                redactions_applied=(),
                latency_us=latency_us,
            )
            return self._error_response(
                req_id,
                JSONRPC_INVALID_PARAMS,
                "Invalid params: 'params' must be an object.",
                {"reason_code": "INVALID_PARAMS"},
            )

        raw_args = params.get("arguments", {})
        if not isinstance(raw_args, dict):
            latency_us = (time.perf_counter_ns() - start_ns) // 1000
            self._audit_log.append(
                timestamp=timestamp,
                tenant_id=tenant_id,
                client_id=client_id,
                jsonrpc_id=req_id,
                method=method,
                server="",
                tool="",
                allowed=False,
                reason_code="INVALID_PARAMS",
                error_code=JSONRPC_INVALID_PARAMS,
                redacted_arguments={},
                redactions_applied=(),
                latency_us=latency_us,
            )
            return self._error_response(
                req_id,
                JSONRPC_INVALID_PARAMS,
                "Invalid params: 'arguments' must be an object.",
                {"reason_code": "INVALID_PARAMS"},
            )

        redactor = self._tenant_redactors.get(tenant_id, self._default_redactor)
        redacted_args, redactions_applied = redactor.redact(raw_args)

        target = self._resolve_tool_target(params)
        if target is None:
            latency_us = (time.perf_counter_ns() - start_ns) // 1000
            self._audit_log.append(
                timestamp=timestamp,
                tenant_id=tenant_id,
                client_id=client_id,
                jsonrpc_id=req_id,
                method=method,
                server="",
                tool=str(params.get("name", "")),
                allowed=False,
                reason_code="INVALID_PARAMS",
                error_code=JSONRPC_INVALID_PARAMS,
                redacted_arguments=redacted_args,
                redactions_applied=redactions_applied,
                latency_us=latency_us,
            )
            return self._error_response(
                req_id,
                JSONRPC_INVALID_PARAMS,
                "Invalid params: 'name' must identify a registered 'server:tool'.",
                {"reason_code": "INVALID_PARAMS"},
            )

        server, tool = target

        if token is None:
            latency_us = (time.perf_counter_ns() - start_ns) // 1000
            self._audit_log.append(
                timestamp=timestamp,
                tenant_id=tenant_id,
                client_id=client_id,
                jsonrpc_id=req_id,
                method=method,
                server=server,
                tool=tool,
                allowed=False,
                reason_code="MISSING_TOKEN",
                error_code=MCP_CAPABILITY_DENIED,
                redacted_arguments=redacted_args,
                redactions_applied=redactions_applied,
                latency_us=latency_us,
            )
            return self._error_response(
                req_id,
                MCP_CAPABILITY_DENIED,
                "Capability token is required for tools/call.",
                {"reason_code": "MISSING_TOKEN"},
            )

        # Look up tool spec and enforce tenant manifest BEFORE capability proxy
        spec = next(
            (s for s in self._proxy.list_tools() if s.server == server and s.tool == tool),
            None,
        )
        if spec is not None:
            ok_spec, reason_code, detail = manifest.permits_tool_spec(spec)
            if not ok_spec:
                latency_us = (time.perf_counter_ns() - start_ns) // 1000
                self._audit_log.append(
                    timestamp=timestamp,
                    tenant_id=tenant_id,
                    client_id=client_id,
                    jsonrpc_id=req_id,
                    method=method,
                    server=server,
                    tool=tool,
                    allowed=False,
                    reason_code=reason_code,
                    error_code=MCP_TENANT_POLICY_DENIED,
                    redacted_arguments=redacted_args,
                    redactions_applied=redactions_applied,
                    latency_us=latency_us,
                )
                return self._error_response(
                    req_id,
                    MCP_TENANT_POLICY_DENIED,
                    detail,
                    {"reason_code": reason_code, "tenant_id": tenant_id},
                )

            ok_args, arg_reason, arg_detail = manifest.permits_arguments(spec, raw_args)
            if not ok_args:
                latency_us = (time.perf_counter_ns() - start_ns) // 1000
                self._audit_log.append(
                    timestamp=timestamp,
                    tenant_id=tenant_id,
                    client_id=client_id,
                    jsonrpc_id=req_id,
                    method=method,
                    server=server,
                    tool=tool,
                    allowed=False,
                    reason_code=arg_reason,
                    error_code=MCP_TENANT_POLICY_DENIED,
                    redacted_arguments=redacted_args,
                    redactions_applied=redactions_applied,
                    latency_us=latency_us,
                )
                return self._error_response(
                    req_id,
                    MCP_TENANT_POLICY_DENIED,
                    arg_detail,
                    {"reason_code": arg_reason, "tenant_id": tenant_id},
                )

        # Delegate cryptographic & capability checks to CapabilityProxy
        call_request = ToolCallRequest(
            request_id=f"{tenant_id}:{req_id if req_id is not None else 'anon'}",
            client_id=client_id,
            server=server,
            tool=tool,
            arguments=raw_args,
            timestamp=timestamp,
            token=token,
        )
        decision = self._proxy.evaluate(call_request)
        if not decision.allowed:
            latency_us = (time.perf_counter_ns() - start_ns) // 1000
            self._audit_log.append(
                timestamp=timestamp,
                tenant_id=tenant_id,
                client_id=client_id,
                jsonrpc_id=req_id,
                method=method,
                server=server,
                tool=tool,
                allowed=False,
                reason_code=decision.reason_code,
                error_code=MCP_CAPABILITY_DENIED,
                redacted_arguments=redacted_args,
                redactions_applied=redactions_applied,
                latency_us=latency_us,
            )
            return self._error_response(
                req_id,
                MCP_CAPABILITY_DENIED,
                decision.detail,
                {
                    "reason_code": decision.reason_code,
                    "missing_scopes": list(decision.missing_scopes),
                    "remaining_calls": decision.remaining_calls,
                },
            )

        # Authorized: increment tenant counter and invoke upstream handler if present
        self._tenant_counts[tenant_id] = used_tenant_calls + 1
        upstream_args = redacted_args if self._redact_upstream else raw_args
        handler = self._handlers.get((server, tool))
        if handler is not None:
            output = handler(server, tool, upstream_args)
            text_payload = output if isinstance(output, str) else json.dumps(output, sort_keys=True)
        else:
            text_payload = json.dumps(
                {"status": "ok", "server": server, "tool": tool, "arguments": redacted_args},
                sort_keys=True,
            )

        latency_us = (time.perf_counter_ns() - start_ns) // 1000
        self._audit_log.append(
            timestamp=timestamp,
            tenant_id=tenant_id,
            client_id=client_id,
            jsonrpc_id=req_id,
            method=method,
            server=server,
            tool=tool,
            allowed=True,
            reason_code="ALLOW",
            error_code=None,
            redacted_arguments=redacted_args,
            redactions_applied=redactions_applied,
            latency_us=latency_us,
        )
        return self._result_response(
            req_id,
            {
                "content": [{"type": "text", "text": text_payload}],
                "isError": False,
                "meta": {
                    "tenant_id": tenant_id,
                    "matched_scopes": list(decision.matched_scopes),
                    "remaining_calls": decision.remaining_calls,
                    "redactions_applied": list(redactions_applied),
                    "audit_hash": decision.audit_hash,
                },
            },
        )

    def handle_message(
        self,
        raw_payload: str | bytes | dict[str, Any] | list[Any],
        *,
        tenant_id: str,
        client_id: str,
        token: CapabilityToken | None = None,
        timestamp: int = 1700000100,
    ) -> dict[str, Any] | list[dict[str, Any]]:
        """Route a single or batched JSON-RPC 2.0 MCP message."""
        if isinstance(raw_payload, (str, bytes)):
            start_ns = time.perf_counter_ns()
            try:
                parsed: Any = json.loads(raw_payload)
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                latency_us = (time.perf_counter_ns() - start_ns) // 1000
                self._audit_log.append(
                    timestamp=timestamp,
                    tenant_id=tenant_id,
                    client_id=client_id,
                    jsonrpc_id=None,
                    method="",
                    server="",
                    tool="",
                    allowed=False,
                    reason_code="PARSE_ERROR",
                    error_code=JSONRPC_PARSE_ERROR,
                    redacted_arguments={},
                    redactions_applied=(),
                    latency_us=latency_us,
                )
                return self._error_response(
                    None,
                    JSONRPC_PARSE_ERROR,
                    f"Parse error: {exc}",
                    {"reason_code": "PARSE_ERROR"},
                )
        else:
            parsed = raw_payload

        if isinstance(parsed, list):
            if not parsed:
                self._audit_log.append(
                    timestamp=timestamp,
                    tenant_id=tenant_id,
                    client_id=client_id,
                    jsonrpc_id=None,
                    method="batch",
                    server="",
                    tool="",
                    allowed=False,
                    reason_code="INVALID_BATCH",
                    error_code=JSONRPC_INVALID_REQUEST,
                    redacted_arguments={},
                    redactions_applied=(),
                    latency_us=0,
                )
                return self._error_response(
                    None,
                    JSONRPC_INVALID_REQUEST,
                    "Invalid Request: empty JSON-RPC batch is forbidden.",
                    {"reason_code": "INVALID_BATCH"},
                )
            manifest = self._manifests.get(tenant_id)
            if manifest is not None and not manifest.allow_batch:
                self._audit_log.append(
                    timestamp=timestamp,
                    tenant_id=tenant_id,
                    client_id=client_id,
                    jsonrpc_id=None,
                    method="batch",
                    server="",
                    tool="",
                    allowed=False,
                    reason_code="TENANT_BATCH_DENIED",
                    error_code=MCP_TENANT_POLICY_DENIED,
                    redacted_arguments={},
                    redactions_applied=(),
                    latency_us=0,
                )
                return self._error_response(
                    None,
                    MCP_TENANT_POLICY_DENIED,
                    f"Tenant {tenant_id!r} does not permit JSON-RPC batch requests.",
                    {"reason_code": "TENANT_BATCH_DENIED"},
                )
            return [
                self._handle_single(
                    item,
                    tenant_id=tenant_id,
                    client_id=client_id,
                    token=token,
                    timestamp=timestamp,
                )
                for item in parsed
            ]

        return self._handle_single(
            parsed,
            tenant_id=tenant_id,
            client_id=client_id,
            token=token,
            timestamp=timestamp,
        )


def _percentile(sorted_values: list[int], pct: float) -> int:
    if not sorted_values:
        return 0
    idx = min(int((len(sorted_values) - 1) * pct), len(sorted_values) - 1)
    return sorted_values[idx]


def run_benchmark(num_requests: int = 400) -> dict[str, Any]:
    """Run a fast deterministic multi-tenant JSON-RPC 2.0 routing benchmark."""
    if num_requests < 4:
        raise ValueError("num_requests must be at least 4")

    tools = [
        ToolSpec(
            server="filesystem",
            tool="read_file",
            required_scopes=("fs:read",),
            risk_level="low",
            parameter_prefixes={"path": ("/workspace",)},
        ),
        ToolSpec(
            server="filesystem",
            tool="write_file",
            required_scopes=("fs:write",),
            risk_level="high",
            parameter_prefixes={"path": ("/workspace",)},
            read_only=False,
        ),
        ToolSpec(
            server="github",
            tool="list_issues",
            required_scopes=("github:issues:read",),
            risk_level="low",
        ),
        ToolSpec(
            server="billing",
            tool="export_ledger",
            required_scopes=("billing:export",),
            risk_level="critical",
            read_only=False,
        ),
    ]
    proxy = CapabilityProxy(signing_key="bench-signing-key-2026", tools=tools)

    manifests = [
        TenantScopeManifest(
            tenant_id="tenant-alpha",
            allowed_servers=("filesystem", "github"),
            allowed_scopes=("fs:read", "github:issues:*"),
            path_prefixes=("/workspace/alpha",),
            max_risk="medium",
            max_requests_per_session=num_requests + 10,
            redaction_rules=(
                RedactionRule(
                    name="alpha_ssn",
                    value_patterns=(r"\b\d{3}-\d{2}-\d{4}\b",),
                    replacement="[REDACTED_SSN]",
                    mode="mask",
                ),
            ),
        ),
        TenantScopeManifest(
            tenant_id="tenant-beta",
            allowed_servers=("filesystem",),
            allowed_scopes=("fs:read",),
            denied_tools=("filesystem:write_file",),
            path_prefixes=("/workspace/beta",),
            max_risk="low",
            max_requests_per_session=num_requests + 10,
        ),
    ]
    router = McpJsonRpcRouter(proxy, manifests=manifests)

    tok_alpha = proxy.issue_token(
        token_id="tok-bench-alpha",
        client_id="agent-alpha",
        allowed_servers=("filesystem", "github"),
        granted_scopes=("fs:read", "github:issues:*"),
        path_prefixes=("/workspace/alpha",),
        max_risk="medium",
        max_calls=num_requests + 10,
    )
    tok_beta = proxy.issue_token(
        token_id="tok-bench-beta",
        client_id="agent-beta",
        allowed_servers=("filesystem",),
        granted_scopes=("fs:read",),
        path_prefixes=("/workspace/beta",),
        max_risk="low",
        max_calls=num_requests + 10,
    )

    # Pre-build deterministic workload templates
    workload: list[tuple[str, str, CapabilityToken, dict[str, Any]]] = [
        (
            "tenant-alpha",
            "agent-alpha",
            tok_alpha,
            {
                "jsonrpc": "2.0",
                "id": 0,
                "method": "tools/call",
                "params": {
                    "name": "filesystem:read_file",
                    "arguments": {
                        "path": "/workspace/alpha/spec.md",
                        "api_key": "sk-benchsecretvalue999999",
                        "note": "owner 123-45-6789",
                    },
                },
            },
        ),
        (
            "tenant-beta",
            "agent-beta",
            tok_beta,
            {
                "jsonrpc": "2.0",
                "id": 0,
                "method": "tools/call",
                "params": {
                    "name": "filesystem:read_file",
                    "arguments": {"path": "/workspace/beta/../alpha/secret.md"},
                },
            },
        ),
        (
            "tenant-alpha",
            "agent-alpha",
            tok_alpha,
            {
                "jsonrpc": "2.0",
                "id": 0,
                "method": "tools/call",
                "params": {
                    "name": "billing:export_ledger",
                    "arguments": {"account": "acct-1"},
                },
            },
        ),
        (
            "tenant-alpha",
            "agent-alpha",
            tok_alpha,
            {
                "jsonrpc": "2.0",
                "id": 0,
                "method": "tools/list",
            },
        ),
    ]

    t0 = time.perf_counter()
    for i in range(num_requests):
        tenant_id, client_id, tok, template = workload[i % len(workload)]
        msg = dict(template)
        msg["id"] = i + 1
        router.handle_message(
            msg,
            tenant_id=tenant_id,
            client_id=client_id,
            token=tok,
            timestamp=1700000100 + i,
        )
    elapsed_sec = time.perf_counter() - t0
    elapsed_ms = round(elapsed_sec * 1000.0, 3)

    latencies = sorted(r.latency_us for r in router.audit_log.records)
    jsonl_blob = router.audit_log.to_jsonl()
    audit_summary = router.audit_log.summary()

    return {
        "benchmark": "mcp-perm-proxy-jsonrpc-router",
        "requests": num_requests,
        "tenants": len(manifests),
        "elapsed_ms": elapsed_ms,
        "requests_per_sec": round(num_requests / max(elapsed_sec, 1e-9), 1),
        "latency_us": {
            "p50": _percentile(latencies, 0.50),
            "p95": _percentile(latencies, 0.95),
            "p99": _percentile(latencies, 0.99),
        },
        "allowed": audit_summary["allowed"],
        "denied": audit_summary["denied"],
        "redactions_applied": audit_summary["redactions_applied"],
        "jsonl_lines": len(jsonl_blob.splitlines()),
        "proxy_audit_chain_valid": proxy.verify_audit_chain(),
        "jsonl_audit_chain_valid": JsonlAuditLog.verify_jsonl(jsonl_blob),
    }
