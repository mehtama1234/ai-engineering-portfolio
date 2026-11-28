"""Core least-privilege capability proxy for MCP tool servers and scopes."""

from __future__ import annotations

import hashlib
import hmac
import json
import posixpath
from dataclasses import dataclass, field
from typing import Any

RISK_LEVELS: dict[str, int] = {
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}

SENSITIVE_ARG_KEYS: frozenset[str] = frozenset(
    {
        "api_key",
        "apikey",
        "authorization",
        "credential",
        "password",
        "secret",
        "token",
    }
)

GENESIS_AUDIT_HASH = "0" * 64


def _canonical_json(payload: dict[str, Any]) -> str:
    """Serialize a dictionary deterministically for signing and hashing."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _normalize_path(raw_path: str) -> str:
    """Normalize a POSIX-style resource path to prevent '..' traversal escapes."""
    if not raw_path:
        return ""
    cleaned = raw_path.replace("\\", "/")
    normalized = posixpath.normpath(cleaned)
    if cleaned.startswith("/") and not normalized.startswith("/"):
        normalized = "/" + normalized
    return normalized


def _path_within_prefix(path: str, prefix: str) -> bool:
    """Return True if normalized path stays strictly within normalized prefix."""
    norm_path = _normalize_path(path)
    norm_prefix = _normalize_path(prefix)
    if not norm_path or not norm_prefix:
        return False
    if norm_path == norm_prefix:
        return True
    boundary = norm_prefix if norm_prefix.endswith("/") else norm_prefix + "/"
    return norm_path.startswith(boundary)


def scope_matches(granted: str, required: str) -> bool:
    """Check whether a granted scope satisfies a required scope.

    Supports exact match and hierarchical namespace wildcards such as
    ``fs:*`` matching ``fs:read`` or ``github:repo:*`` matching
    ``github:repo:issues:read``. Bare ``*`` is rejected to enforce least
    privilege.
    """
    granted = granted.strip()
    required = required.strip()
    if not granted or not required or granted == "*":
        return False
    if granted == required:
        return True
    if granted.endswith(":*"):
        prefix = granted[:-1]  # keeps trailing ':'
        return required.startswith(prefix) and len(required) > len(prefix)
    return False


def _sanitize_arguments(arguments: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of arguments with sensitive credential keys redacted."""
    sanitized: dict[str, Any] = {}
    for key, value in sorted(arguments.items()):
        lowered = key.lower()
        if lowered in SENSITIVE_ARG_KEYS or any(
            marker in lowered for marker in ("secret", "password", "token", "api_key")
        ):
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, dict):
            sanitized[key] = _sanitize_arguments(value)
        else:
            sanitized[key] = value
    return sanitized


@dataclass(frozen=True)
class ToolSpec:
    """Authorization metadata for an upstream MCP tool."""

    server: str
    tool: str
    required_scopes: tuple[str, ...]
    risk_level: str = "low"
    parameter_prefixes: dict[str, tuple[str, ...]] = field(default_factory=dict)
    path_parameters: tuple[str, ...] = ("path",)
    read_only: bool = True

    def __post_init__(self) -> None:
        if not self.server or not self.tool:
            raise ValueError("server and tool must be non-empty strings")
        if self.risk_level not in RISK_LEVELS:
            raise ValueError(f"unsupported risk_level: {self.risk_level!r}")
        if not self.required_scopes:
            raise ValueError("tool must declare at least one required scope")

    @property
    def qualified_name(self) -> str:
        return f"{self.server}:{self.tool}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "server": self.server,
            "tool": self.tool,
            "required_scopes": list(self.required_scopes),
            "risk_level": self.risk_level,
            "parameter_prefixes": {
                k: list(v) for k, v in sorted(self.parameter_prefixes.items())
            },
            "path_parameters": list(self.path_parameters),
            "read_only": self.read_only,
        }


@dataclass(frozen=True)
class CapabilityToken:
    """Signed, time-bounded, least-privilege capability token for a model client."""

    token_id: str
    client_id: str
    allowed_servers: tuple[str, ...]
    granted_scopes: tuple[str, ...]
    denied_tools: tuple[str, ...]
    path_prefixes: tuple[str, ...]
    max_risk: str
    issued_at: int
    expires_at: int
    max_calls: int
    signature: str

    def payload_dict(self) -> dict[str, Any]:
        return {
            "token_id": self.token_id,
            "client_id": self.client_id,
            "allowed_servers": list(self.allowed_servers),
            "granted_scopes": list(self.granted_scopes),
            "denied_tools": list(self.denied_tools),
            "path_prefixes": list(self.path_prefixes),
            "max_risk": self.max_risk,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "max_calls": self.max_calls,
        }

    def to_dict(self) -> dict[str, Any]:
        data = self.payload_dict()
        data["signature"] = self.signature
        return data


@dataclass(frozen=True)
class ToolCallRequest:
    """Model client request to invoke a tool through the capability proxy."""

    request_id: str
    client_id: str
    server: str
    tool: str
    arguments: dict[str, Any]
    timestamp: int
    token: CapabilityToken


@dataclass(frozen=True)
class ProxyDecision:
    """Deterministic authorization decision with tamper-evident audit hash."""

    request_id: str
    client_id: str
    server: str
    tool: str
    allowed: bool
    reason_code: str
    detail: str
    matched_scopes: tuple[str, ...]
    missing_scopes: tuple[str, ...]
    sanitized_arguments: dict[str, Any]
    remaining_calls: int
    prev_audit_hash: str
    audit_hash: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "client_id": self.client_id,
            "server": self.server,
            "tool": self.tool,
            "allowed": self.allowed,
            "reason_code": self.reason_code,
            "detail": self.detail,
            "matched_scopes": list(self.matched_scopes),
            "missing_scopes": list(self.missing_scopes),
            "sanitized_arguments": self.sanitized_arguments,
            "remaining_calls": self.remaining_calls,
            "prev_audit_hash": self.prev_audit_hash,
            "audit_hash": self.audit_hash,
        }


class CapabilityProxy:
    """Fail-closed capability proxy mediating between model clients and MCP servers."""

    def __init__(self, signing_key: str, tools: list[ToolSpec] | None = None) -> None:
        if not signing_key or len(signing_key) < 8:
            raise ValueError("signing_key must be at least 8 characters")
        self._signing_key = signing_key.encode("utf-8")
        self._tools: dict[tuple[str, str], ToolSpec] = {}
        self._call_counts: dict[str, int] = {}
        self._audit_log: list[ProxyDecision] = []
        if tools:
            for spec in tools:
                self.register_tool(spec)

    def register_tool(self, spec: ToolSpec) -> None:
        """Register an upstream tool specification."""
        self._tools[(spec.server, spec.tool)] = spec

    def list_tools(self) -> list[ToolSpec]:
        """Return registered tool specifications in deterministic order."""
        return [self._tools[k] for k in sorted(self._tools)]

    @property
    def audit_log(self) -> tuple[ProxyDecision, ...]:
        """Return immutable view of the hash-chained audit log."""
        return tuple(self._audit_log)

    def _sign_payload(self, payload: dict[str, Any]) -> str:
        raw = _canonical_json(payload).encode("utf-8")
        return hmac.new(self._signing_key, raw, hashlib.sha256).hexdigest()

    def issue_token(
        self,
        *,
        token_id: str,
        client_id: str,
        allowed_servers: tuple[str, ...] | list[str],
        granted_scopes: tuple[str, ...] | list[str],
        denied_tools: tuple[str, ...] | list[str] = (),
        path_prefixes: tuple[str, ...] | list[str] = (),
        max_risk: str = "medium",
        issued_at: int = 1700000000,
        expires_at: int = 1700003600,
        max_calls: int = 10,
    ) -> CapabilityToken:
        """Mint a signed capability token with validated least-privilege bounds."""
        if not token_id or not client_id:
            raise ValueError("token_id and client_id must be non-empty")
        if max_risk not in RISK_LEVELS:
            raise ValueError(f"unsupported max_risk: {max_risk!r}")
        if expires_at <= issued_at:
            raise ValueError("expires_at must be strictly greater than issued_at")
        if max_calls < 1:
            raise ValueError("max_calls must be at least 1")
        if "*" in granted_scopes:
            raise ValueError("bare wildcard '*' scope is forbidden")
        if "*" in allowed_servers:
            raise ValueError("bare wildcard '*' server is forbidden")

        servers = tuple(sorted(set(allowed_servers)))
        scopes = tuple(sorted(set(granted_scopes)))
        denied = tuple(sorted(set(denied_tools)))
        prefixes = tuple(sorted({_normalize_path(p) for p in path_prefixes if p}))

        unsigned = CapabilityToken(
            token_id=token_id,
            client_id=client_id,
            allowed_servers=servers,
            granted_scopes=scopes,
            denied_tools=denied,
            path_prefixes=prefixes,
            max_risk=max_risk,
            issued_at=issued_at,
            expires_at=expires_at,
            max_calls=max_calls,
            signature="",
        )
        sig = self._sign_payload(unsigned.payload_dict())
        return CapabilityToken(
            token_id=unsigned.token_id,
            client_id=unsigned.client_id,
            allowed_servers=unsigned.allowed_servers,
            granted_scopes=unsigned.granted_scopes,
            denied_tools=unsigned.denied_tools,
            path_prefixes=unsigned.path_prefixes,
            max_risk=unsigned.max_risk,
            issued_at=unsigned.issued_at,
            expires_at=unsigned.expires_at,
            max_calls=unsigned.max_calls,
            signature=sig,
        )

    def verify_token(self, token: CapabilityToken) -> bool:
        """Verify HMAC-SHA256 signature using constant-time comparison."""
        expected = self._sign_payload(token.payload_dict())
        return hmac.compare_digest(expected, token.signature)

    def attenuate_token(
        self,
        parent: CapabilityToken,
        *,
        token_id: str,
        allowed_servers: tuple[str, ...] | list[str] | None = None,
        granted_scopes: tuple[str, ...] | list[str] | None = None,
        extra_denied_tools: tuple[str, ...] | list[str] = (),
        path_prefixes: tuple[str, ...] | list[str] | None = None,
        max_risk: str | None = None,
        expires_at: int | None = None,
        max_calls: int | None = None,
    ) -> CapabilityToken:
        """Derive a strictly narrower child capability token from a valid parent.

        Any attempt to broaden servers, scopes, risk ceiling, expiry, call
        budget, or path prefixes raises ``ValueError``.
        """
        if not self.verify_token(parent):
            raise ValueError("cannot attenuate a token with an invalid signature")

        child_servers = (
            tuple(sorted(set(allowed_servers)))
            if allowed_servers is not None
            else parent.allowed_servers
        )
        if not set(child_servers).issubset(set(parent.allowed_servers)):
            raise ValueError("attenuation cannot add servers outside parent token")

        child_scopes = (
            tuple(sorted(set(granted_scopes)))
            if granted_scopes is not None
            else parent.granted_scopes
        )
        for scope in child_scopes:
            if not any(scope_matches(p_scope, scope) for p_scope in parent.granted_scopes):
                raise ValueError(
                    f"attenuation cannot grant scope {scope!r} not covered by parent"
                )

        child_risk = max_risk if max_risk is not None else parent.max_risk
        if child_risk not in RISK_LEVELS:
            raise ValueError(f"unsupported max_risk: {child_risk!r}")
        if RISK_LEVELS[child_risk] > RISK_LEVELS[parent.max_risk]:
            raise ValueError("attenuation cannot raise max_risk above parent")

        child_expires = expires_at if expires_at is not None else parent.expires_at
        if child_expires > parent.expires_at:
            raise ValueError("attenuation cannot extend expires_at past parent")

        remaining_parent = max(parent.max_calls - self._call_counts.get(parent.token_id, 0), 0)
        child_calls = max_calls if max_calls is not None else remaining_parent
        if child_calls > remaining_parent:
            raise ValueError("attenuation cannot exceed parent remaining call quota")

        if path_prefixes is None:
            child_prefixes = parent.path_prefixes
        else:
            child_prefixes = tuple(sorted({_normalize_path(p) for p in path_prefixes if p}))
            if parent.path_prefixes:
                for cp in child_prefixes:
                    if not any(_path_within_prefix(cp, pp) for pp in parent.path_prefixes):
                        raise ValueError(
                            f"attenuation path prefix {cp!r} escapes parent prefixes"
                        )

        merged_denied = tuple(sorted(set(parent.denied_tools) | set(extra_denied_tools)))

        return self.issue_token(
            token_id=token_id,
            client_id=parent.client_id,
            allowed_servers=child_servers,
            granted_scopes=child_scopes,
            denied_tools=merged_denied,
            path_prefixes=child_prefixes,
            max_risk=child_risk,
            issued_at=parent.issued_at,
            expires_at=child_expires,
            max_calls=child_calls,
        )

    def _compute_audit_hash(
        self,
        *,
        prev_hash: str,
        request_id: str,
        client_id: str,
        server: str,
        tool: str,
        allowed: bool,
        reason_code: str,
        remaining_calls: int,
    ) -> str:
        payload = {
            "prev_audit_hash": prev_hash,
            "request_id": request_id,
            "client_id": client_id,
            "server": server,
            "tool": tool,
            "allowed": allowed,
            "reason_code": reason_code,
            "remaining_calls": remaining_calls,
        }
        return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()

    def _record_decision(
        self,
        *,
        request: ToolCallRequest,
        allowed: bool,
        reason_code: str,
        detail: str,
        matched_scopes: tuple[str, ...],
        missing_scopes: tuple[str, ...],
        remaining_calls: int,
    ) -> ProxyDecision:
        prev_hash = (
            self._audit_log[-1].audit_hash if self._audit_log else GENESIS_AUDIT_HASH
        )
        audit_hash = self._compute_audit_hash(
            prev_hash=prev_hash,
            request_id=request.request_id,
            client_id=request.client_id,
            server=request.server,
            tool=request.tool,
            allowed=allowed,
            reason_code=reason_code,
            remaining_calls=remaining_calls,
        )
        decision = ProxyDecision(
            request_id=request.request_id,
            client_id=request.client_id,
            server=request.server,
            tool=request.tool,
            allowed=allowed,
            reason_code=reason_code,
            detail=detail,
            matched_scopes=matched_scopes,
            missing_scopes=missing_scopes,
            sanitized_arguments=_sanitize_arguments(request.arguments),
            remaining_calls=remaining_calls,
            prev_audit_hash=prev_hash,
            audit_hash=audit_hash,
        )
        self._audit_log.append(decision)
        return decision

    def evaluate(self, request: ToolCallRequest) -> ProxyDecision:
        """Evaluate a tool call request under fail-closed least-privilege rules."""
        token = request.token
        used = self._call_counts.get(token.token_id, 0)
        remaining = max(token.max_calls - used, 0)

        if not self.verify_token(token):
            return self._record_decision(
                request=request,
                allowed=False,
                reason_code="INVALID_SIGNATURE",
                detail="Capability token signature verification failed.",
                matched_scopes=(),
                missing_scopes=(),
                remaining_calls=remaining,
            )

        if token.client_id != request.client_id:
            return self._record_decision(
                request=request,
                allowed=False,
                reason_code="CLIENT_MISMATCH",
                detail=f"Token belongs to {token.client_id!r}, not {request.client_id!r}.",
                matched_scopes=(),
                missing_scopes=(),
                remaining_calls=remaining,
            )

        if request.timestamp < token.issued_at or request.timestamp > token.expires_at:
            return self._record_decision(
                request=request,
                allowed=False,
                reason_code="TOKEN_EXPIRED",
                detail="Request timestamp is outside token validity window.",
                matched_scopes=(),
                missing_scopes=(),
                remaining_calls=remaining,
            )

        if used >= token.max_calls:
            return self._record_decision(
                request=request,
                allowed=False,
                reason_code="QUOTA_EXCEEDED",
                detail=f"Token call budget ({token.max_calls}) is exhausted.",
                matched_scopes=(),
                missing_scopes=(),
                remaining_calls=0,
            )

        spec = self._tools.get((request.server, request.tool))
        if spec is None:
            return self._record_decision(
                request=request,
                allowed=False,
                reason_code="UNKNOWN_TOOL",
                detail=f"Tool {request.server}:{request.tool} is not registered.",
                matched_scopes=(),
                missing_scopes=(),
                remaining_calls=remaining,
            )

        if request.server not in token.allowed_servers:
            return self._record_decision(
                request=request,
                allowed=False,
                reason_code="SERVER_NOT_ALLOWED",
                detail=f"Server {request.server!r} is not in token allowed_servers.",
                matched_scopes=(),
                missing_scopes=spec.required_scopes,
                remaining_calls=remaining,
            )

        if spec.qualified_name in token.denied_tools or spec.tool in token.denied_tools:
            return self._record_decision(
                request=request,
                allowed=False,
                reason_code="EXPLICIT_DENY",
                detail=f"Tool {spec.qualified_name} is explicitly denied by token.",
                matched_scopes=(),
                missing_scopes=(),
                remaining_calls=remaining,
            )

        if RISK_LEVELS[spec.risk_level] > RISK_LEVELS[token.max_risk]:
            return self._record_decision(
                request=request,
                allowed=False,
                reason_code="RISK_EXCEEDED",
                detail=(
                    f"Tool risk {spec.risk_level!r} exceeds token ceiling "
                    f"{token.max_risk!r}."
                ),
                matched_scopes=(),
                missing_scopes=(),
                remaining_calls=remaining,
            )

        matched: list[str] = []
        missing: list[str] = []
        for req_scope in spec.required_scopes:
            if any(scope_matches(g, req_scope) for g in token.granted_scopes):
                matched.append(req_scope)
            else:
                missing.append(req_scope)

        if missing:
            return self._record_decision(
                request=request,
                allowed=False,
                reason_code="INSUFFICIENT_SCOPE",
                detail=f"Missing required scopes: {', '.join(missing)}.",
                matched_scopes=tuple(matched),
                missing_scopes=tuple(missing),
                remaining_calls=remaining,
            )

        # Validate tool-level parameter prefixes
        for param_name, allowed_prefixes in spec.parameter_prefixes.items():
            if param_name in request.arguments:
                raw_val = str(request.arguments[param_name])
                if param_name in spec.path_parameters:
                    ok = any(_path_within_prefix(raw_val, p) for p in allowed_prefixes)
                else:
                    ok = any(raw_val.startswith(p) for p in allowed_prefixes)
                if not ok:
                    return self._record_decision(
                        request=request,
                        allowed=False,
                        reason_code="CONSTRAINT_VIOLATION",
                        detail=(
                            f"Argument {param_name!r} violates tool parameter constraints."
                        ),
                        matched_scopes=tuple(matched),
                        missing_scopes=(),
                        remaining_calls=remaining,
                    )

        # Validate token-level path prefix boundaries
        if token.path_prefixes:
            for path_param in spec.path_parameters:
                if path_param in request.arguments:
                    raw_path = str(request.arguments[path_param])
                    if not any(
                        _path_within_prefix(raw_path, p) for p in token.path_prefixes
                    ):
                        return self._record_decision(
                            request=request,
                            allowed=False,
                            reason_code="PATH_OUT_OF_SCOPE",
                            detail=(
                                f"Path argument {path_param!r} escapes token path_prefixes."
                            ),
                            matched_scopes=tuple(matched),
                            missing_scopes=(),
                            remaining_calls=remaining,
                        )

        self._call_counts[token.token_id] = used + 1
        new_remaining = token.max_calls - (used + 1)
        return self._record_decision(
            request=request,
            allowed=True,
            reason_code="ALLOW",
            detail=f"Authorized {spec.qualified_name} under least-privilege capability.",
            matched_scopes=tuple(matched),
            missing_scopes=(),
            remaining_calls=new_remaining,
        )

    def verify_audit_chain(self) -> bool:
        """Verify integrity of the entire hash-chained audit log."""
        expected_prev = GENESIS_AUDIT_HASH
        for entry in self._audit_log:
            if entry.prev_audit_hash != expected_prev:
                return False
            recomputed = self._compute_audit_hash(
                prev_hash=entry.prev_audit_hash,
                request_id=entry.request_id,
                client_id=entry.client_id,
                server=entry.server,
                tool=entry.tool,
                allowed=entry.allowed,
                reason_code=entry.reason_code,
                remaining_calls=entry.remaining_calls,
            )
            if not hmac.compare_digest(recomputed, entry.audit_hash):
                return False
            expected_prev = entry.audit_hash
        return True

    def export_report(self) -> dict[str, Any]:
        """Export deterministic JSON-serializable summary of proxy evaluations."""
        allowed_count = sum(1 for d in self._audit_log if d.allowed)
        denied_count = len(self._audit_log) - allowed_count
        return {
            "registered_tools": [t.to_dict() for t in self.list_tools()],
            "summary": {
                "total_requests": len(self._audit_log),
                "allowed": allowed_count,
                "denied": denied_count,
                "audit_chain_valid": self.verify_audit_chain(),
            },
            "decisions": [d.to_dict() for d in self._audit_log],
        }


def build_demo_report() -> dict[str, Any]:
    """Run a deterministic demonstration scenario exercising proxy enforcement."""
    tools = [
        ToolSpec(
            server="filesystem",
            tool="read_file",
            required_scopes=("fs:read",),
            risk_level="low",
            parameter_prefixes={"path": ("/workspace",)},
            read_only=True,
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
            read_only=True,
        ),
    ]
    proxy = CapabilityProxy(signing_key="demo-signing-key-2026", tools=tools)
    parent_token = proxy.issue_token(
        token_id="tok-root-01",
        client_id="planner-agent",
        allowed_servers=("filesystem", "github"),
        granted_scopes=("fs:read", "github:issues:*"),
        path_prefixes=("/workspace/docs",),
        max_risk="medium",
        issued_at=1700000000,
        expires_at=1700003600,
        max_calls=5,
    )
    child_token = proxy.attenuate_token(
        parent_token,
        token_id="tok-sub-01",
        allowed_servers=("filesystem",),
        granted_scopes=("fs:read",),
        path_prefixes=("/workspace/docs/public",),
        max_risk="low",
        max_calls=2,
    )

    requests = [
        ToolCallRequest(
            request_id="req-001",
            client_id="planner-agent",
            server="filesystem",
            tool="read_file",
            arguments={"path": "/workspace/docs/public/spec.md", "api_key": "sk-secret"},
            timestamp=1700000100,
            token=child_token,
        ),
        ToolCallRequest(
            request_id="req-002",
            client_id="planner-agent",
            server="filesystem",
            tool="read_file",
            arguments={"path": "/workspace/docs/public/../../private/keys.txt"},
            timestamp=1700000105,
            token=child_token,
        ),
        ToolCallRequest(
            request_id="req-003",
            client_id="planner-agent",
            server="filesystem",
            tool="write_file",
            arguments={"path": "/workspace/docs/public/spec.md", "content": "patch"},
            timestamp=1700000110,
            token=parent_token,
        ),
        ToolCallRequest(
            request_id="req-004",
            client_id="planner-agent",
            server="github",
            tool="list_issues",
            arguments={"repo": "org/project"},
            timestamp=1700000120,
            token=parent_token,
        ),
    ]
    for req in requests:
        proxy.evaluate(req)

    return proxy.export_report()
