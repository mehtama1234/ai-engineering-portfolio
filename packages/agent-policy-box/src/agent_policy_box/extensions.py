"""Production extensions for agent-policy-box.

Adds three composable capabilities with zero external dependencies:
1. HMAC-SHA256 signed capability tokens (`CapabilityToken`, `CapabilityTokenAuthority`).
2. Per-tool token-bucket rate limiter (`RateLimitRule`, `TokenBucketRateLimiter`).
3. Human-approval pause/resume checkpoint serialization (`ApprovalCheckpoint`, `CheckpointManager`).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Any, Callable

from .core import (
    ApprovalToken,
    DecisionCode,
    PolicyBox,
    PolicyConfig,
    PolicyDecision,
    ToolCallRequest,
    ToolMode,
    ToolSpec,
    compute_args_digest,
)


def _canonical_json(payload: dict[str, Any]) -> bytes:
    """Serialize a dict deterministically for hashing and HMAC signing."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def _to_key_bytes(secret_key: bytes | str) -> bytes:
    if isinstance(secret_key, str):
        key_bytes = secret_key.encode("utf-8")
    elif isinstance(secret_key, (bytes, bytearray)):
        key_bytes = bytes(secret_key)
    else:
        raise TypeError("secret_key must be bytes or str")
    if not key_bytes:
        raise ValueError("secret_key must be non-empty")
    return key_bytes


# ---------------------------------------------------------------------------
# 1. HMAC-SHA256 Signed Capability Tokens
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CapabilityToken:
    """HMAC-SHA256 signed capability token granting scoped tool execution."""

    token_id: str
    subject: str
    tool_name: str
    args_digest: str | None
    scopes: tuple[str, ...]
    issued_at: float
    expires_at: float
    single_use: bool
    signature: str
    key_id: str = "default"

    def claims_dict(self) -> dict[str, Any]:
        """Return the canonical signed claims payload (excluding signature)."""
        return {
            "args_digest": self.args_digest,
            "expires_at": round(self.expires_at, 6),
            "issued_at": round(self.issued_at, 6),
            "key_id": self.key_id,
            "scopes": list(self.scopes),
            "single_use": self.single_use,
            "subject": self.subject,
            "token_id": self.token_id,
            "tool_name": self.tool_name,
        }

    def to_dict(self) -> dict[str, Any]:
        payload = self.claims_dict()
        payload["signature"] = self.signature
        return payload

    def encode(self) -> str:
        """Encode token as compact URL-safe `<base64url(claims)>.<signature>` string."""
        claims_b64 = base64.urlsafe_b64encode(_canonical_json(self.claims_dict())).decode("ascii")
        return f"{claims_b64}.{self.signature}"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CapabilityToken:
        return cls(
            token_id=str(data["token_id"]),
            subject=str(data["subject"]),
            tool_name=str(data["tool_name"]),
            args_digest=None if data.get("args_digest") is None else str(data["args_digest"]),
            scopes=tuple(str(s) for s in data.get("scopes", ())),
            issued_at=float(data["issued_at"]),
            expires_at=float(data["expires_at"]),
            single_use=bool(data.get("single_use", False)),
            signature=str(data["signature"]),
            key_id=str(data.get("key_id", "default")),
        )

    @classmethod
    def decode(cls, encoded: str) -> CapabilityToken:
        """Decode a compact encoded capability token without verifying its signature."""
        if not isinstance(encoded, str) or encoded.count(".") != 1:
            raise ValueError("Malformed capability token format")
        claims_b64, signature = encoded.split(".", 1)
        if not claims_b64 or not signature:
            raise ValueError("Malformed capability token segments")
        try:
            raw_claims = base64.urlsafe_b64decode(claims_b64.encode("ascii"))
            claims = json.loads(raw_claims.decode("utf-8"))
        except Exception as exc:
            raise ValueError("Invalid capability token encoding") from exc
        if not isinstance(claims, dict):
            raise ValueError("Capability token claims must be a JSON object")
        claims["signature"] = signature
        return cls.from_dict(claims)


@dataclass(frozen=True)
class CapabilityVerificationResult:
    """Deterministic verification outcome for a capability token."""

    valid: bool
    code: str
    reason: str
    token: CapabilityToken | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "code": self.code,
            "reason": self.reason,
            "token_id": self.token.token_id if self.token is not None else None,
        }


class CapabilityTokenAuthority:
    """Issues, verifies, and revokes HMAC-SHA256 signed capability tokens."""

    def __init__(
        self,
        secret_key: bytes | str,
        *,
        key_id: str = "default",
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._key = _to_key_bytes(secret_key)
        if not key_id or not key_id.strip():
            raise ValueError("key_id must be a non-empty string")
        self.key_id = key_id
        self._clock: Callable[[], float] = clock if clock is not None else time.monotonic
        self._seq: int = 0
        self._consumed: set[str] = set()
        self._revoked: set[str] = set()

    def _sign_claims(self, claims: dict[str, Any]) -> str:
        return hmac.new(self._key, _canonical_json(claims), hashlib.sha256).hexdigest()

    def mint(
        self,
        tool_name: str,
        *,
        subject: str = "agent",
        args: dict[str, Any] | None = None,
        scopes: tuple[str, ...] | list[str] = (),
        ttl_seconds: float = 60.0,
        token_id: str | None = None,
        single_use: bool = False,
    ) -> CapabilityToken:
        """Mint a new HMAC-SHA256 signed capability token."""
        if not tool_name or not tool_name.strip():
            raise ValueError("tool_name must be a non-empty string")
        if not subject or not subject.strip():
            raise ValueError("subject must be a non-empty string")
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be > 0")

        now = round(float(self._clock()), 6)
        expires = round(now + ttl_seconds, 6)
        self._seq += 1
        resolved_id = token_id if token_id is not None else f"cap-{self._seq:06d}"
        args_digest = compute_args_digest(args) if args is not None else None
        normalized_scopes = tuple(sorted({str(s) for s in scopes}))

        unsigned = CapabilityToken(
            token_id=resolved_id,
            subject=subject,
            tool_name=tool_name,
            args_digest=args_digest,
            scopes=normalized_scopes,
            issued_at=now,
            expires_at=expires,
            single_use=single_use,
            signature="",
            key_id=self.key_id,
        )
        sig = self._sign_claims(unsigned.claims_dict())
        return CapabilityToken(
            token_id=unsigned.token_id,
            subject=unsigned.subject,
            tool_name=unsigned.tool_name,
            args_digest=unsigned.args_digest,
            scopes=unsigned.scopes,
            issued_at=unsigned.issued_at,
            expires_at=unsigned.expires_at,
            single_use=unsigned.single_use,
            signature=sig,
            key_id=unsigned.key_id,
        )

    def revoke(self, token_id: str) -> None:
        """Revoke a token ID so future verifications fail."""
        self._revoked.add(token_id)

    def verify(
        self,
        token: CapabilityToken | str,
        *,
        tool_name: str | None = None,
        args: dict[str, Any] | None = None,
        required_scope: str | None = None,
        consume: bool = True,
    ) -> CapabilityVerificationResult:
        """Verify HMAC signature, expiry, revocation, replay, tool, args, and scope."""
        if isinstance(token, str):
            try:
                parsed = CapabilityToken.decode(token)
            except (ValueError, KeyError, TypeError) as exc:
                return CapabilityVerificationResult(
                    valid=False,
                    code="CAPABILITY_MALFORMED",
                    reason=f"Malformed capability token: {exc}",
                    token=None,
                )
        else:
            parsed = token

        if parsed.key_id != self.key_id:
            return CapabilityVerificationResult(
                valid=False,
                code="CAPABILITY_KEY_MISMATCH",
                reason=f"Token key_id '{parsed.key_id}' does not match authority '{self.key_id}'",
                token=parsed,
            )

        expected_sig = self._sign_claims(parsed.claims_dict())
        if not hmac.compare_digest(parsed.signature, expected_sig):
            return CapabilityVerificationResult(
                valid=False,
                code="CAPABILITY_INVALID_SIGNATURE",
                reason=f"HMAC-SHA256 signature verification failed for token '{parsed.token_id}'",
                token=parsed,
            )

        if parsed.token_id in self._revoked:
            return CapabilityVerificationResult(
                valid=False,
                code="CAPABILITY_REVOKED",
                reason=f"Capability token '{parsed.token_id}' has been revoked",
                token=parsed,
            )

        if parsed.single_use and parsed.token_id in self._consumed:
            return CapabilityVerificationResult(
                valid=False,
                code="CAPABILITY_ALREADY_USED",
                reason=f"Single-use capability token '{parsed.token_id}' was already consumed",
                token=parsed,
            )

        now = float(self._clock())
        if parsed.expires_at < parsed.issued_at or now > parsed.expires_at:
            return CapabilityVerificationResult(
                valid=False,
                code="CAPABILITY_EXPIRED",
                reason=(
                    f"Capability token '{parsed.token_id}' expired at {parsed.expires_at:.3f} "
                    f"(now={now:.3f})"
                ),
                token=parsed,
            )

        if tool_name is not None and parsed.tool_name != "*" and parsed.tool_name != tool_name:
            return CapabilityVerificationResult(
                valid=False,
                code="CAPABILITY_TOOL_MISMATCH",
                reason=(
                    f"Capability token '{parsed.token_id}' is bound to '{parsed.tool_name}', "
                    f"not '{tool_name}'"
                ),
                token=parsed,
            )

        if parsed.args_digest is not None:
            if args is None or compute_args_digest(args) != parsed.args_digest:
                return CapabilityVerificationResult(
                    valid=False,
                    code="CAPABILITY_ARGS_MISMATCH",
                    reason=(
                        f"Capability token '{parsed.token_id}' argument digest does not match"
                    ),
                    token=parsed,
                )

        if required_scope is not None and required_scope not in parsed.scopes:
            return CapabilityVerificationResult(
                valid=False,
                code="CAPABILITY_SCOPE_DENIED",
                reason=(
                    f"Capability token '{parsed.token_id}' lacks required scope '{required_scope}'"
                ),
                token=parsed,
            )

        if consume and parsed.single_use:
            self._consumed.add(parsed.token_id)

        return CapabilityVerificationResult(
            valid=True,
            code="CAPABILITY_VALID",
            reason=f"Verified capability token '{parsed.token_id}' for '{parsed.tool_name}'",
            token=parsed,
        )


# ---------------------------------------------------------------------------
# 2. Per-Tool Token-Bucket Rate Limiter
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RateLimitRule:
    """Token-bucket parameters for a single tool or default fallback."""

    capacity: float
    refill_rate: float
    cost_per_call: float = 1.0

    def __post_init__(self) -> None:
        if self.capacity <= 0:
            raise ValueError("RateLimitRule.capacity must be > 0")
        if self.refill_rate < 0:
            raise ValueError("RateLimitRule.refill_rate must be >= 0")
        if self.cost_per_call <= 0:
            raise ValueError("RateLimitRule.cost_per_call must be > 0")
        if self.cost_per_call > self.capacity:
            raise ValueError("RateLimitRule.cost_per_call must be <= capacity")

    def to_dict(self) -> dict[str, Any]:
        return {
            "capacity": self.capacity,
            "refill_rate": self.refill_rate,
            "cost_per_call": self.cost_per_call,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RateLimitRule:
        return cls(
            capacity=float(data["capacity"]),
            refill_rate=float(data["refill_rate"]),
            cost_per_call=float(data.get("cost_per_call", 1.0)),
        )


@dataclass(frozen=True)
class RateLimitDecision:
    """Outcome of a token-bucket rate limit check."""

    allowed: bool
    tool_name: str
    tokens_remaining: float | None
    retry_after_seconds: float | None
    timestamp: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "tool_name": self.tool_name,
            "tokens_remaining": (
                None if self.tokens_remaining is None else round(self.tokens_remaining, 6)
            ),
            "retry_after_seconds": (
                None if self.retry_after_seconds is None else round(self.retry_after_seconds, 6)
            ),
            "timestamp": round(self.timestamp, 6),
        }


class TokenBucketRateLimiter:
    """Deterministic per-tool token-bucket rate limiter."""

    def __init__(
        self,
        rules: dict[str, RateLimitRule] | None = None,
        *,
        default_rule: RateLimitRule | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._rules: dict[str, RateLimitRule] = dict(rules or {})
        self._default_rule: RateLimitRule | None = default_rule
        self._clock: Callable[[], float] = clock if clock is not None else time.monotonic
        # Maps tool_name -> (tokens_available, last_refill_timestamp)
        self._buckets: dict[str, tuple[float, float]] = {}

    def _rule_for(self, tool_name: str) -> RateLimitRule | None:
        return self._rules.get(tool_name, self._default_rule)

    def _refill(self, tool_name: str, rule: RateLimitRule, now: float) -> float:
        state = self._buckets.get(tool_name)
        if state is None:
            tokens = rule.capacity
        else:
            prev_tokens, last_ts = state
            elapsed = max(0.0, now - last_ts)
            tokens = min(rule.capacity, prev_tokens + elapsed * rule.refill_rate)
        self._buckets[tool_name] = (tokens, now)
        return tokens

    def peek(self, tool_name: str) -> float | None:
        """Return currently available tokens for a tool without consuming."""
        rule = self._rule_for(tool_name)
        if rule is None:
            return None
        now = float(self._clock())
        state = self._buckets.get(tool_name)
        if state is None:
            return rule.capacity
        prev_tokens, last_ts = state
        elapsed = max(0.0, now - last_ts)
        return min(rule.capacity, prev_tokens + elapsed * rule.refill_rate)

    def check_and_consume(
        self,
        tool_name: str,
        *,
        cost: float | None = None,
    ) -> RateLimitDecision:
        """Attempt to consume tokens for `tool_name`, returning a RateLimitDecision."""
        now = float(self._clock())
        rule = self._rule_for(tool_name)
        if rule is None:
            return RateLimitDecision(
                allowed=True,
                tool_name=tool_name,
                tokens_remaining=None,
                retry_after_seconds=0.0,
                timestamp=now,
            )

        call_cost = rule.cost_per_call if cost is None else float(cost)
        if call_cost <= 0:
            raise ValueError("cost must be > 0")

        tokens = self._refill(tool_name, rule, now)
        if tokens + 1e-12 >= call_cost:
            remaining = max(0.0, tokens - call_cost)
            self._buckets[tool_name] = (remaining, now)
            return RateLimitDecision(
                allowed=True,
                tool_name=tool_name,
                tokens_remaining=remaining,
                retry_after_seconds=0.0,
                timestamp=now,
            )

        deficit = call_cost - tokens
        retry_after = (deficit / rule.refill_rate) if rule.refill_rate > 0 else None
        return RateLimitDecision(
            allowed=False,
            tool_name=tool_name,
            tokens_remaining=tokens,
            retry_after_seconds=retry_after,
            timestamp=now,
        )

    def snapshot(self) -> dict[str, Any]:
        """Serialize limiter rules and current bucket levels for checkpointing."""
        now = float(self._clock())
        buckets_state: dict[str, dict[str, float]] = {}
        for tool_name, (tokens, last_ts) in sorted(self._buckets.items()):
            rule = self._rule_for(tool_name)
            if rule is not None:
                elapsed = max(0.0, now - last_ts)
                current = min(rule.capacity, tokens + elapsed * rule.refill_rate)
            else:
                current = tokens
            buckets_state[tool_name] = {"tokens": round(current, 6)}
        return {
            "rules": {k: v.to_dict() for k, v in sorted(self._rules.items())},
            "default_rule": None if self._default_rule is None else self._default_rule.to_dict(),
            "buckets": buckets_state,
        }

    @classmethod
    def from_snapshot(
        cls,
        data: dict[str, Any],
        *,
        clock: Callable[[], float] | None = None,
    ) -> TokenBucketRateLimiter:
        """Restore a TokenBucketRateLimiter from a serialized snapshot."""
        rules = {k: RateLimitRule.from_dict(v) for k, v in data.get("rules", {}).items()}
        default_raw = data.get("default_rule")
        default_rule = None if default_raw is None else RateLimitRule.from_dict(default_raw)
        limiter = cls(rules=rules, default_rule=default_rule, clock=clock)
        now = float(limiter._clock())
        for tool_name, bstate in data.get("buckets", {}).items():
            limiter._buckets[tool_name] = (float(bstate["tokens"]), now)
        return limiter


# ---------------------------------------------------------------------------
# 3. Human-Approval Pause/Resume Checkpoint Serialization
# ---------------------------------------------------------------------------


class CheckpointIntegrityError(ValueError):
    """Raised when a serialized checkpoint fails integrity or signature verification."""


def _serialize_tool_spec(spec: ToolSpec) -> dict[str, Any]:
    return {
        "name": spec.name,
        "mode": spec.mode.value,
        "requires_approval": spec.requires_approval,
        "max_calls": spec.max_calls,
        "allowed_arg_keys": None if spec.allowed_arg_keys is None else list(spec.allowed_arg_keys),
        "denied_path_prefixes": list(spec.denied_path_prefixes),
    }


def _deserialize_tool_spec(data: dict[str, Any]) -> ToolSpec:
    return ToolSpec(
        name=str(data["name"]),
        mode=ToolMode(data["mode"]),
        requires_approval=bool(data.get("requires_approval", False)),
        max_calls=None if data.get("max_calls") is None else int(data["max_calls"]),
        allowed_arg_keys=(
            None
            if data.get("allowed_arg_keys") is None
            else tuple(str(k) for k in data["allowed_arg_keys"])
        ),
        denied_path_prefixes=tuple(str(p) for p in data.get("denied_path_prefixes", ())),
    )


def _serialize_policy_box(box: PolicyBox) -> dict[str, Any]:
    now = float(box._clock())
    return {
        "config": {
            "allowed_tools": {
                k: _serialize_tool_spec(v) for k, v in sorted(box.config.allowed_tools.items())
            },
            "max_steps": box.config.max_steps,
            "deadline_seconds": box.config.deadline_seconds,
            "require_approval_for_writes": box.config.require_approval_for_writes,
            "max_denied_attempts": box.config.max_denied_attempts,
        },
        "elapsed_at_pause": round(box._elapsed(now), 6),
        "steps_used": box.steps_used,
        "allowed_count": box.allowed_count,
        "denied_count": box.denied_count,
        "tool_call_counts": dict(sorted(box._tool_call_counts.items())),
        "approvals": {k: v.to_dict() for k, v in sorted(box._approvals.items())},
        "consumed_tokens": sorted(box._consumed_tokens),
        "approval_seq": box._approval_seq,
        "audit_log": [entry.to_dict() for entry in box.audit_log],
    }


def _deserialize_policy_box(
    state: dict[str, Any],
    *,
    clock: Callable[[], float] | None = None,
) -> PolicyBox:
    cfg_raw = state["config"]
    allowed_tools = {
        k: _deserialize_tool_spec(v) for k, v in cfg_raw.get("allowed_tools", {}).items()
    }
    config = PolicyConfig(
        allowed_tools=allowed_tools,
        max_steps=int(cfg_raw["max_steps"]),
        deadline_seconds=float(cfg_raw["deadline_seconds"]),
        require_approval_for_writes=bool(cfg_raw.get("require_approval_for_writes", True)),
        max_denied_attempts=(
            None
            if cfg_raw.get("max_denied_attempts") is None
            else int(cfg_raw["max_denied_attempts"])
        ),
    )
    box = PolicyBox(config, clock=clock)
    now = float(box._clock())
    elapsed_at_pause = float(state.get("elapsed_at_pause", 0.0))
    box.started_at = now - elapsed_at_pause
    box.steps_used = int(state["steps_used"])
    box.allowed_count = int(state["allowed_count"])
    box.denied_count = int(state["denied_count"])
    box._tool_call_counts = {str(k): int(v) for k, v in state.get("tool_call_counts", {}).items()}
    box._approvals = {
        str(k): ApprovalToken(
            token_id=str(v["token_id"]),
            tool_name=str(v["tool_name"]),
            args_digest=str(v["args_digest"]),
            issued_at=float(v["issued_at"]),
            expires_at=float(v["expires_at"]),
            single_use=bool(v.get("single_use", True)),
        )
        for k, v in state.get("approvals", {}).items()
    }
    box._consumed_tokens = set(str(t) for t in state.get("consumed_tokens", ()))
    box._approval_seq = int(state.get("approval_seq", 0))
    box.audit_log = [
        PolicyDecision(
            allowed=bool(entry["allowed"]),
            code=DecisionCode(entry["code"]),
            reason=str(entry["reason"]),
            tool_name=str(entry["tool_name"]),
            step_index=int(entry["step_index"]),
            steps_used=int(entry["steps_used"]),
            steps_remaining=int(entry["steps_remaining"]),
            elapsed_seconds=float(entry["elapsed_seconds"]),
            remaining_seconds=float(entry["remaining_seconds"]),
            timestamp=float(entry["timestamp"]),
        )
        for entry in state.get("audit_log", ())
    ]
    return box


@dataclass(frozen=True)
class ApprovalCheckpoint:
    """Tamper-evident serialized snapshot of a paused PolicyBox awaiting human approval."""

    checkpoint_id: str
    status: str
    created_at: float
    pending_request: dict[str, Any]
    policy_state: dict[str, Any]
    rate_limiter_state: dict[str, Any] | None
    digest: str
    signature: str | None = None

    def body_dict(self) -> dict[str, Any]:
        return {
            "checkpoint_id": self.checkpoint_id,
            "created_at": round(self.created_at, 6),
            "pending_request": self.pending_request,
            "policy_state": self.policy_state,
            "rate_limiter_state": self.rate_limiter_state,
            "status": self.status,
        }

    def to_dict(self) -> dict[str, Any]:
        payload = self.body_dict()
        payload["digest"] = self.digest
        if self.signature is not None:
            payload["signature"] = self.signature
        return payload

    def to_json(self) -> str:
        """Serialize checkpoint to deterministic canonical JSON."""
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True)

    @classmethod
    def from_json(
        cls,
        raw: str,
        *,
        signing_key: bytes | str | None = None,
    ) -> ApprovalCheckpoint:
        """Deserialize and verify integrity (and optional HMAC signature) of a checkpoint."""
        try:
            data = json.loads(raw)
        except Exception as exc:
            raise CheckpointIntegrityError(f"Invalid checkpoint JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise CheckpointIntegrityError("Checkpoint JSON root must be an object")
        try:
            checkpoint = cls(
                checkpoint_id=str(data["checkpoint_id"]),
                status=str(data["status"]),
                created_at=float(data["created_at"]),
                pending_request=dict(data["pending_request"]),
                policy_state=dict(data["policy_state"]),
                rate_limiter_state=(
                    None
                    if data.get("rate_limiter_state") is None
                    else dict(data["rate_limiter_state"])
                ),
                digest=str(data["digest"]),
                signature=None if data.get("signature") is None else str(data["signature"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise CheckpointIntegrityError(f"Missing or invalid checkpoint fields: {exc}") from exc

        expected_digest = hashlib.sha256(_canonical_json(checkpoint.body_dict())).hexdigest()
        if not hmac.compare_digest(checkpoint.digest, expected_digest):
            raise CheckpointIntegrityError("Checkpoint SHA-256 digest mismatch (tampered payload)")

        if signing_key is not None:
            if checkpoint.signature is None:
                raise CheckpointIntegrityError("Checkpoint is missing required HMAC signature")
            key_bytes = _to_key_bytes(signing_key)
            expected_sig = hmac.new(
                key_bytes, _canonical_json(checkpoint.body_dict()), hashlib.sha256
            ).hexdigest()
            if not hmac.compare_digest(checkpoint.signature, expected_sig):
                raise CheckpointIntegrityError("Checkpoint HMAC-SHA256 signature mismatch")

        return checkpoint


class CheckpointManager:
    """Pauses an agent PolicyBox into a serializable checkpoint and resumes after human review."""

    def __init__(self, *, signing_key: bytes | str | None = None) -> None:
        self._signing_key: bytes | None = (
            None if signing_key is None else _to_key_bytes(signing_key)
        )
        self._seq: int = 0

    def pause(
        self,
        box: PolicyBox,
        request: ToolCallRequest,
        *,
        rate_limiter: TokenBucketRateLimiter | None = None,
        checkpoint_id: str | None = None,
    ) -> ApprovalCheckpoint:
        """Freeze `box`, `request`, and optional `rate_limiter` into an ApprovalCheckpoint."""
        self._seq += 1
        resolved_id = checkpoint_id if checkpoint_id is not None else f"chk-{self._seq:06d}"
        now = float(box._clock())
        pending_request = {
            "tool_name": request.tool_name,
            "args": request.args,
            "step_cost": request.step_cost,
        }
        policy_state = _serialize_policy_box(box)
        rl_state = None if rate_limiter is None else rate_limiter.snapshot()

        draft = ApprovalCheckpoint(
            checkpoint_id=resolved_id,
            status="PENDING_APPROVAL",
            created_at=now,
            pending_request=pending_request,
            policy_state=policy_state,
            rate_limiter_state=rl_state,
            digest="",
            signature=None,
        )
        body_bytes = _canonical_json(draft.body_dict())
        digest = hashlib.sha256(body_bytes).hexdigest()
        signature = (
            None
            if self._signing_key is None
            else hmac.new(self._signing_key, body_bytes, hashlib.sha256).hexdigest()
        )
        return ApprovalCheckpoint(
            checkpoint_id=draft.checkpoint_id,
            status=draft.status,
            created_at=draft.created_at,
            pending_request=draft.pending_request,
            policy_state=draft.policy_state,
            rate_limiter_state=draft.rate_limiter_state,
            digest=digest,
            signature=signature,
        )

    def resume(
        self,
        checkpoint: ApprovalCheckpoint | str,
        *,
        approved: bool,
        clock: Callable[[], float] | None = None,
        ttl_seconds: float = 60.0,
    ) -> tuple[PolicyBox, PolicyDecision, TokenBucketRateLimiter | None]:
        """Restore a paused PolicyBox and apply the human approval or rejection decision."""
        if isinstance(checkpoint, str):
            parsed = ApprovalCheckpoint.from_json(checkpoint, signing_key=self._signing_key)
        else:
            # Re-verify integrity even when passed as an in-memory object.
            parsed = ApprovalCheckpoint.from_json(
                checkpoint.to_json(), signing_key=self._signing_key
            )

        restored_box = _deserialize_policy_box(parsed.policy_state, clock=clock)
        restored_rl = (
            None
            if parsed.rate_limiter_state is None
            else TokenBucketRateLimiter.from_snapshot(parsed.rate_limiter_state, clock=clock)
        )

        req_data = parsed.pending_request
        tool_name = str(req_data["tool_name"])
        args = dict(req_data.get("args", {}))
        step_cost = int(req_data.get("step_cost", 1))

        if not approved:
            now = float(restored_box._clock())
            decision = restored_box._record(
                allowed=False,
                code=DecisionCode.DENIED_APPROVAL_INVALID,
                reason=f"Human operator rejected checkpoint '{parsed.checkpoint_id}'",
                tool_name=tool_name,
                now=now,
            )
            return restored_box, decision, restored_rl

        if tool_name in restored_box.config.allowed_tools:
            token = restored_box.issue_approval(
                tool_name,
                args,
                ttl_seconds=ttl_seconds,
                single_use=True,
            )
            resumed_req = ToolCallRequest(
                tool_name=tool_name,
                args=args,
                approval_token_id=token.token_id,
                step_cost=step_cost,
            )
        else:
            resumed_req = ToolCallRequest(
                tool_name=tool_name,
                args=args,
                step_cost=step_cost,
            )

        decision = restored_box.evaluate(resumed_req)
        return restored_box, decision, restored_rl
