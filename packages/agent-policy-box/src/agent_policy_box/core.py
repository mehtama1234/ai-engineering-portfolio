"""Core policy enforcement engine for agent tool loops."""

from __future__ import annotations

import hashlib
import json
import posixpath
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable


class ToolMode(str, Enum):
    """Side-effect classification for a registered tool."""

    READ = "read"
    WRITE = "write"
    EXEC = "exec"


class DecisionCode(str, Enum):
    """Deterministic outcome codes returned by PolicyBox.evaluate."""

    ALLOWED = "ALLOWED"
    DENIED_UNKNOWN_TOOL = "DENIED_UNKNOWN_TOOL"
    DENIED_STEP_BUDGET_EXCEEDED = "DENIED_STEP_BUDGET_EXCEEDED"
    DENIED_DEADLINE_EXCEEDED = "DENIED_DEADLINE_EXCEEDED"
    DENIED_APPROVAL_REQUIRED = "DENIED_APPROVAL_REQUIRED"
    DENIED_APPROVAL_INVALID = "DENIED_APPROVAL_INVALID"
    DENIED_APPROVAL_EXPIRED = "DENIED_APPROVAL_EXPIRED"
    DENIED_APPROVAL_MISMATCH = "DENIED_APPROVAL_MISMATCH"
    DENIED_APPROVAL_ALREADY_USED = "DENIED_APPROVAL_ALREADY_USED"
    DENIED_TOOL_CALL_CAP = "DENIED_TOOL_CALL_CAP"
    DENIED_DISALLOWED_ARG_KEYS = "DENIED_DISALLOWED_ARG_KEYS"
    DENIED_PATH_RESTRICTED = "DENIED_PATH_RESTRICTED"
    DENIED_CIRCUIT_BREAKER = "DENIED_CIRCUIT_BREAKER"


_PATH_ARG_KEYS = frozenset({"path", "file_path", "target_path", "dest", "destination", "cwd"})


def compute_args_digest(args: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hex digest of tool call arguments."""
    canonical = json.dumps(args, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _normalize_path(raw_path: str) -> str:
    """Normalize a POSIX-style path to prevent dot-segment traversal bypasses."""
    normalized = posixpath.normpath(raw_path.replace("\\", "/"))
    return normalized


@dataclass(frozen=True)
class ToolSpec:
    """Allowlist specification for a single tool."""

    name: str
    mode: ToolMode = ToolMode.READ
    requires_approval: bool = False
    max_calls: int | None = None
    allowed_arg_keys: tuple[str, ...] | None = None
    denied_path_prefixes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("ToolSpec.name must be a non-empty string")
        if self.name != self.name.strip():
            raise ValueError("ToolSpec.name must not contain leading or trailing whitespace")
        if not isinstance(self.mode, ToolMode):
            object.__setattr__(self, "mode", ToolMode(self.mode))
        if self.max_calls is not None and self.max_calls < 1:
            raise ValueError("ToolSpec.max_calls must be >= 1 when specified")


@dataclass(frozen=True)
class PolicyConfig:
    """Configuration for a default-deny agent policy box."""

    allowed_tools: dict[str, ToolSpec] = field(default_factory=dict)
    max_steps: int = 20
    deadline_seconds: float = 60.0
    require_approval_for_writes: bool = True
    max_denied_attempts: int | None = None

    def __post_init__(self) -> None:
        if self.max_steps < 1:
            raise ValueError("PolicyConfig.max_steps must be >= 1")
        if self.deadline_seconds <= 0:
            raise ValueError("PolicyConfig.deadline_seconds must be > 0")
        if self.max_denied_attempts is not None and self.max_denied_attempts < 1:
            raise ValueError("PolicyConfig.max_denied_attempts must be >= 1 when specified")
        for key, spec in self.allowed_tools.items():
            if key != spec.name:
                raise ValueError(
                    f"PolicyConfig.allowed_tools key '{key}' does not match ToolSpec.name '{spec.name}'"
                )

    @classmethod
    def from_specs(
        cls,
        specs: list[ToolSpec] | tuple[ToolSpec, ...],
        *,
        max_steps: int = 20,
        deadline_seconds: float = 60.0,
        require_approval_for_writes: bool = True,
        max_denied_attempts: int | None = None,
    ) -> PolicyConfig:
        """Build a PolicyConfig from an iterable of ToolSpec objects."""
        tool_map: dict[str, ToolSpec] = {}
        for spec in specs:
            if spec.name in tool_map:
                raise ValueError(f"Duplicate ToolSpec name: '{spec.name}'")
            tool_map[spec.name] = spec
        return cls(
            allowed_tools=tool_map,
            max_steps=max_steps,
            deadline_seconds=deadline_seconds,
            require_approval_for_writes=require_approval_for_writes,
            max_denied_attempts=max_denied_attempts,
        )


@dataclass(frozen=True)
class ApprovalToken:
    """Time-bounded, argument-bound approval token for privileged tool calls."""

    token_id: str
    tool_name: str
    args_digest: str
    issued_at: float
    expires_at: float
    single_use: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "token_id": self.token_id,
            "tool_name": self.tool_name,
            "args_digest": self.args_digest,
            "issued_at": round(self.issued_at, 6),
            "expires_at": round(self.expires_at, 6),
            "single_use": self.single_use,
        }


@dataclass(frozen=True)
class ToolCallRequest:
    """Represents a single proposed tool invocation from an agent loop."""

    tool_name: str
    args: dict[str, Any] = field(default_factory=dict)
    approval_token_id: str | None = None
    step_cost: int = 1

    def __post_init__(self) -> None:
        if not self.tool_name or not self.tool_name.strip():
            raise ValueError("ToolCallRequest.tool_name must be a non-empty string")
        if self.step_cost < 1:
            raise ValueError("ToolCallRequest.step_cost must be >= 1")


@dataclass(frozen=True)
class PolicyDecision:
    """Immutable audit record returned for every evaluated tool call."""

    allowed: bool
    code: DecisionCode
    reason: str
    tool_name: str
    step_index: int
    steps_used: int
    steps_remaining: int
    elapsed_seconds: float
    remaining_seconds: float
    timestamp: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "code": self.code.value,
            "reason": self.reason,
            "tool_name": self.tool_name,
            "step_index": self.step_index,
            "steps_used": self.steps_used,
            "steps_remaining": self.steps_remaining,
            "elapsed_seconds": round(self.elapsed_seconds, 6),
            "remaining_seconds": round(self.remaining_seconds, 6),
            "timestamp": round(self.timestamp, 6),
        }


class PolicyBox:
    """Stateful enforcer for default-deny allowlists, write approvals, step budgets, and deadlines."""

    def __init__(
        self,
        config: PolicyConfig,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.config = config
        self._clock: Callable[[], float] = clock if clock is not None else time.monotonic
        self.started_at: float = float(self._clock())
        self.steps_used: int = 0
        self.denied_count: int = 0
        self.allowed_count: int = 0
        self._tool_call_counts: dict[str, int] = {}
        self._approvals: dict[str, ApprovalToken] = {}
        self._consumed_tokens: set[str] = set()
        self._approval_seq: int = 0
        self.audit_log: list[PolicyDecision] = []

    def _elapsed(self, now: float) -> float:
        return max(0.0, now - self.started_at)

    def _remaining_time(self, now: float) -> float:
        return max(0.0, self.config.deadline_seconds - self._elapsed(now))

    def _needs_approval(self, spec: ToolSpec) -> bool:
        if spec.requires_approval:
            return True
        if self.config.require_approval_for_writes and spec.mode in (
            ToolMode.WRITE,
            ToolMode.EXEC,
        ):
            return True
        return False

    def issue_approval(
        self,
        tool_name: str,
        args: dict[str, Any],
        *,
        ttl_seconds: float = 60.0,
        token_id: str | None = None,
        single_use: bool = True,
    ) -> ApprovalToken:
        """Issue an argument-bound approval token for a registered tool call."""
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be > 0")
        if tool_name not in self.config.allowed_tools:
            raise ValueError(f"Cannot issue approval for unknown tool '{tool_name}'")
        now = float(self._clock())
        self._approval_seq += 1
        resolved_id = token_id if token_id is not None else f"appr-{self._approval_seq:04d}"
        if resolved_id in self._approvals:
            raise ValueError(f"Approval token_id '{resolved_id}' already exists")
        token = ApprovalToken(
            token_id=resolved_id,
            tool_name=tool_name,
            args_digest=compute_args_digest(args),
            issued_at=now,
            expires_at=now + ttl_seconds,
            single_use=single_use,
        )
        self._approvals[resolved_id] = token
        return token

    def _record(
        self,
        *,
        allowed: bool,
        code: DecisionCode,
        reason: str,
        tool_name: str,
        now: float,
    ) -> PolicyDecision:
        if allowed:
            self.allowed_count += 1
        else:
            self.denied_count += 1
        decision = PolicyDecision(
            allowed=allowed,
            code=code,
            reason=reason,
            tool_name=tool_name,
            step_index=len(self.audit_log) + 1,
            steps_used=self.steps_used,
            steps_remaining=max(0, self.config.max_steps - self.steps_used),
            elapsed_seconds=self._elapsed(now),
            remaining_seconds=self._remaining_time(now),
            timestamp=now,
        )
        self.audit_log.append(decision)
        return decision

    def evaluate(self, request: ToolCallRequest) -> PolicyDecision:
        """Evaluate a proposed tool call against all configured policy gates."""
        now = float(self._clock())
        elapsed = self._elapsed(now)

        # 1. Circuit breaker on repeated policy violations.
        if (
            self.config.max_denied_attempts is not None
            and self.denied_count >= self.config.max_denied_attempts
        ):
            return self._record(
                allowed=False,
                code=DecisionCode.DENIED_CIRCUIT_BREAKER,
                reason=(
                    f"Circuit breaker tripped after {self.denied_count} denied attempts "
                    f"(limit={self.config.max_denied_attempts})"
                ),
                tool_name=request.tool_name,
                now=now,
            )

        # 2. Wall-clock / virtual-clock deadline check.
        if elapsed > self.config.deadline_seconds:
            return self._record(
                allowed=False,
                code=DecisionCode.DENIED_DEADLINE_EXCEEDED,
                reason=(
                    f"Deadline exceeded: elapsed {elapsed:.3f}s > "
                    f"limit {self.config.deadline_seconds:.3f}s"
                ),
                tool_name=request.tool_name,
                now=now,
            )

        # 3. Hard step budget check.
        if self.steps_used + request.step_cost > self.config.max_steps:
            return self._record(
                allowed=False,
                code=DecisionCode.DENIED_STEP_BUDGET_EXCEEDED,
                reason=(
                    f"Step budget exceeded: {self.steps_used} + {request.step_cost} > "
                    f"{self.config.max_steps}"
                ),
                tool_name=request.tool_name,
                now=now,
            )

        # 4. Default-deny tool allowlist check.
        spec = self.config.allowed_tools.get(request.tool_name)
        if spec is None:
            return self._record(
                allowed=False,
                code=DecisionCode.DENIED_UNKNOWN_TOOL,
                reason=f"Tool '{request.tool_name}' is not in the default-deny allowlist",
                tool_name=request.tool_name,
                now=now,
            )

        # 5. Per-tool call cap check.
        current_calls = self._tool_call_counts.get(spec.name, 0)
        if spec.max_calls is not None and current_calls >= spec.max_calls:
            return self._record(
                allowed=False,
                code=DecisionCode.DENIED_TOOL_CALL_CAP,
                reason=(
                    f"Tool '{spec.name}' reached its per-tool call cap "
                    f"({current_calls}/{spec.max_calls})"
                ),
                tool_name=request.tool_name,
                now=now,
            )

        # 6. Argument key allowlist check.
        if spec.allowed_arg_keys is not None:
            allowed_keys = set(spec.allowed_arg_keys)
            unexpected = sorted(set(request.args.keys()) - allowed_keys)
            if unexpected:
                return self._record(
                    allowed=False,
                    code=DecisionCode.DENIED_DISALLOWED_ARG_KEYS,
                    reason=(
                        f"Tool '{spec.name}' received disallowed argument keys: "
                        f"{', '.join(unexpected)}"
                    ),
                    tool_name=request.tool_name,
                    now=now,
                )

        # 7. Restricted path prefix check (normalized against traversal).
        if spec.denied_path_prefixes:
            normalized_prefixes = tuple(
                _normalize_path(prefix) for prefix in spec.denied_path_prefixes
            )
            for key, value in request.args.items():
                if key in _PATH_ARG_KEYS and isinstance(value, str):
                    norm_value = _normalize_path(value)
                    for prefix in normalized_prefixes:
                        if norm_value == prefix or norm_value.startswith(prefix.rstrip("/") + "/"):
                            return self._record(
                                allowed=False,
                                code=DecisionCode.DENIED_PATH_RESTRICTED,
                                reason=(
                                    f"Argument '{key}' resolves to restricted path '{norm_value}' "
                                    f"(matches denied prefix '{prefix}')"
                                ),
                                tool_name=request.tool_name,
                                now=now,
                            )

        # 8. Write/exec approval gate check.
        consumed_token_id: str | None = None
        if self._needs_approval(spec):
            if not request.approval_token_id:
                return self._record(
                    allowed=False,
                    code=DecisionCode.DENIED_APPROVAL_REQUIRED,
                    reason=(
                        f"Tool '{spec.name}' (mode={spec.mode.value}) requires an approval token"
                    ),
                    tool_name=request.tool_name,
                    now=now,
                )
            token = self._approvals.get(request.approval_token_id)
            if token is None:
                return self._record(
                    allowed=False,
                    code=DecisionCode.DENIED_APPROVAL_INVALID,
                    reason=f"Approval token '{request.approval_token_id}' is unknown",
                    tool_name=request.tool_name,
                    now=now,
                )
            if token.token_id in self._consumed_tokens:
                return self._record(
                    allowed=False,
                    code=DecisionCode.DENIED_APPROVAL_ALREADY_USED,
                    reason=f"Approval token '{token.token_id}' has already been consumed",
                    tool_name=request.tool_name,
                    now=now,
                )
            if now > token.expires_at:
                return self._record(
                    allowed=False,
                    code=DecisionCode.DENIED_APPROVAL_EXPIRED,
                    reason=(
                        f"Approval token '{token.token_id}' expired at {token.expires_at:.3f} "
                        f"(now={now:.3f})"
                    ),
                    tool_name=request.tool_name,
                    now=now,
                )
            request_digest = compute_args_digest(request.args)
            if token.tool_name != spec.name or token.args_digest != request_digest:
                return self._record(
                    allowed=False,
                    code=DecisionCode.DENIED_APPROVAL_MISMATCH,
                    reason=(
                        f"Approval token '{token.token_id}' does not match tool '{spec.name}' "
                        f"and its exact arguments"
                    ),
                    tool_name=request.tool_name,
                    now=now,
                )
            if token.single_use:
                consumed_token_id = token.token_id

        # All checks passed: commit state updates.
        self.steps_used += request.step_cost
        self._tool_call_counts[spec.name] = current_calls + 1
        if consumed_token_id is not None:
            self._consumed_tokens.add(consumed_token_id)

        return self._record(
            allowed=True,
            code=DecisionCode.ALLOWED,
            reason=f"Allowed tool '{spec.name}' (mode={spec.mode.value})",
            tool_name=request.tool_name,
            now=now,
        )

    def summary(self) -> dict[str, Any]:
        """Return a deterministic JSON-serializable summary of policy enforcement state."""
        now = float(self._clock())
        return {
            "max_steps": self.config.max_steps,
            "steps_used": self.steps_used,
            "steps_remaining": max(0, self.config.max_steps - self.steps_used),
            "deadline_seconds": self.config.deadline_seconds,
            "elapsed_seconds": round(self._elapsed(now), 6),
            "remaining_seconds": round(self._remaining_time(now), 6),
            "allowed_count": self.allowed_count,
            "denied_count": self.denied_count,
            "tool_call_counts": dict(sorted(self._tool_call_counts.items())),
            "audit_log": [entry.to_dict() for entry in self.audit_log],
        }
