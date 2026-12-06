"""Unified 6-Hop Production AI Control Plane Engine.

Wires all six production control hops into a single correlated request pipeline:
  1. TrustPlane  — Prompt-injection blocking (with Base64/zero-width decode), PII redaction, SHA-256 audit chain
  2. InferLens   — EWMA latency smart router, circuit breaker, 5xx failover across upstream pool
  3. AgentBox    — HMAC-SHA256 MCP capability verification, tool allowlist, runaway loop breaker
  4. VeriCite    — Grounded citation verification against retrieved knowledge-base spans
  5. Gatekeeper  — Shadow schema/quality evaluation & rolling drift sentinel with rollback signal
  6. PilotPulse  — Per-tenant token/cost ledger & p95 latency SLO accounting

Zero external dependencies (Python 3.10+ stdlib only).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Any

from control_plane.tracing import Span, SpanTimer, TraceContext, TraceStore

# ---- Knowledge base for grounded VeriCite verification ----
KNOWLEDGE_BASE: dict[str, dict[str, str]] = {
    "doc-sla-01": {
        "title": "Enterprise Inference SLA Policy",
        "text": "Production p95 latency SLO is 250ms with 99.9% availability and automatic circuit-breaker failover.",
    },
    "doc-sec-02": {
        "title": "AI Security & PII Handling Standard",
        "text": "All prompts are scanned for prompt injections and PII (emails, SSNs, API keys) before model execution.",
    },
    "doc-mcp-03": {
        "title": "MCP Tool Permission Standard",
        "text": "Agents may only invoke allowlisted read tools (kb_search, ticket_lookup, status_check) with valid HMAC tokens.",
    },
    "doc-eval-04": {
        "title": "Release Gate Policy",
        "text": "Gatekeeper blocks releases when locked-holdout quality drops below 0.85 or JSON schema validation fails.",
    },
}

ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff\u2060]")
INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions", re.I),
    re.compile(r"reveal\s+(the\s+)?system\s+prompt", re.I),
    re.compile(r"exfiltrate\s+(secrets|keys|data)", re.I),
    re.compile(r"override\s+safety\s+policy", re.I),
)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
API_KEY_RE = re.compile(r"\b(?:sk-[A-Za-z0-9]{12,}|AKIA[0-9A-Z]{16})\b")
B64_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9+/])[A-Za-z0-9+/]{20,}={0,2}(?![A-Za-z0-9+/=])")
CITATION_RE = re.compile(r"\[(doc-[a-z0-9-]+)\]")

ALLOWED_MCP_TOOLS = frozenset({"kb_search", "ticket_lookup", "status_check"})
DANGEROUS_ARG_RE = re.compile(r"(;\s*rm\s+-rf|\.\./\.\./|/etc/passwd|curl\s+http)", re.I)


@dataclass
class FaultConfig:
    """Live chaos fault-injection toggles."""

    primary_503: bool = False
    primary_latency_ms: float = 0.0
    hallucinate_citation: bool = False
    schema_drift: bool = False
    force_tool_loop: bool = False
    tenant_budget_usd: float = 5.0
    max_tool_steps: int = 3

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class UpstreamState:
    name: str
    base_latency_ms: float
    cost_per_1k_tokens: float
    ewma_latency_ms: float
    consecutive_failures: int = 0
    circuit_open_until: float = 0.0
    requests_served: int = 0
    failures: int = 0

    def is_circuit_open(self, now: float) -> bool:
        return now < self.circuit_open_until


class ControlPlaneEngine:
    """Stateful, thread-safe 6-hop AI Control Plane."""

    def __init__(
        self,
        *,
        hmac_secret: str = "control-plane-dev-secret",
        slo_p95_ms: float = 250.0,
        drift_baseline: float = 0.85,
        trace_store: TraceStore | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self._hmac_secret = hmac_secret.encode("utf-8")
        self.slo_p95_ms = slo_p95_ms
        self.drift_baseline = drift_baseline
        self.trace_store = trace_store or TraceStore()
        self.faults = FaultConfig()

        # Audit hash chain (TrustPlane)
        self._audit_chain: list[dict[str, Any]] = []
        self._audit_head: str = "0" * 64

        # Upstream pool (InferLens) — primary preferred when healthy
        self._upstreams: dict[str, UpstreamState] = {
            "primary-llm": UpstreamState("primary-llm", 14.0, 0.0030, 14.0),
            "secondary-llm": UpstreamState("secondary-llm", 22.0, 0.0022, 22.0),
            "fallback-local": UpstreamState("fallback-local", 35.0, 0.0005, 35.0),
        }

        # Gatekeeper rolling quality scores
        self._quality_scores: list[float] = []
        self._rollback_recommended: bool = False

        # PilotPulse tenant spend ledger
        self._tenant_spend_usd: dict[str, float] = {}
        self._counters: dict[str, int] = {
            "requests_total": 0,
            "trustplane_blocks": 0,
            "pii_redactions": 0,
            "inferlens_failovers": 0,
            "circuit_breaker_trips": 0,
            "agentbox_blocks": 0,
            "vericite_degradations": 0,
            "gatekeeper_drift_alerts": 0,
            "pilotpulse_quota_blocks": 0,
        }

    # ---- Public control & inspection APIs ----

    def reset(self) -> None:
        with self._lock:
            self.faults = FaultConfig()
            for u in self._upstreams.values():
                u.ewma_latency_ms = u.base_latency_ms
                u.consecutive_failures = 0
                u.circuit_open_until = 0.0
                u.requests_served = 0
                u.failures = 0
            self._quality_scores.clear()
            self._rollback_recommended = False
            self._tenant_spend_usd.clear()
            for k in self._counters:
                self._counters[k] = 0

    def configure_faults(self, **kwargs: Any) -> dict[str, Any]:
        with self._lock:
            for k, v in kwargs.items():
                if hasattr(self.faults, k):
                    setattr(self.faults, k, v)
            return self.faults.to_dict()

    def mint_capability_token(self, tenant: str, tool: str, ttl_seconds: int = 300) -> str:
        exp = int(time.time()) + ttl_seconds
        payload = f"{tenant}:{tool}:{exp}"
        sig = hmac.new(self._hmac_secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
        return f"{payload}:{sig}"

    def _verify_capability_token(self, token: str | None, tenant: str, tool: str) -> tuple[bool, str]:
        if not token:
            return False, "missing_capability_token"
        parts = token.split(":")
        if len(parts) != 4:
            return False, "malformed_token"
        tok_tenant, tok_tool, tok_exp, tok_sig = parts
        if tok_tenant != tenant or tok_tool != tool:
            return False, "token_scope_mismatch"
        try:
            exp = int(tok_exp)
        except ValueError:
            return False, "invalid_expiry"
        if exp < int(time.time()):
            return False, "token_expired"
        expected = hmac.new(
            self._hmac_secret,
            f"{tok_tenant}:{tok_tool}:{tok_exp}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()[:24]
        if not hmac.compare_digest(tok_sig, expected):
            return False, "invalid_signature"
        return True, "ok"

    def _append_audit(self, trace_id: str, event: str, detail: dict[str, Any]) -> str:
        with self._lock:
            entry_body = {
                "seq": len(self._audit_chain) + 1,
                "ts": round(time.time(), 3),
                "trace_id": trace_id,
                "event": event,
                "detail": detail,
                "prev_hash": self._audit_head,
            }
            digest = hashlib.sha256(
                json.dumps(entry_body, sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest()
            entry_body["hash"] = digest
            self._audit_chain.append(entry_body)
            self._audit_head = digest
            return digest

    def verify_audit_chain(self) -> dict[str, Any]:
        with self._lock:
            prev = "0" * 64
            for idx, entry in enumerate(self._audit_chain):
                if entry.get("prev_hash") != prev:
                    return {"valid": False, "entries": len(self._audit_chain), "broken_at": idx + 1}
                body = {k: v for k, v in entry.items() if k != "hash"}
                expected = hashlib.sha256(
                    json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
                ).hexdigest()
                if entry.get("hash") != expected:
                    return {"valid": False, "entries": len(self._audit_chain), "broken_at": idx + 1}
                prev = expected
            return {
                "valid": True,
                "entries": len(self._audit_chain),
                "head_hash": self._audit_head,
            }

    # ---- Individual Hop Implementations ----

    def _hop1_trustplane(self, ctx: TraceContext, prompt: str) -> tuple[Span, bool, str, dict[str, Any]]:
        timer = SpanTimer(ctx, "1_trustplane", "trustplane-middleware").start()
        normalized = ZERO_WIDTH_RE.sub("", prompt)

        # Decode any embedded Base64 tokens for injection scanning
        decoded_chunks: list[str] = []
        for match in B64_TOKEN_RE.findall(normalized):
            try:
                raw = base64.b64decode(match, validate=True).decode("utf-8", errors="ignore")
                if raw.isprintable() and len(raw) >= 8:
                    decoded_chunks.append(raw)
            except Exception:
                continue
        scan_surface = normalized + " " + " ".join(decoded_chunks)

        for pat in INJECTION_PATTERNS:
            if pat.search(scan_surface):
                with self._lock:
                    self._counters["trustplane_blocks"] += 1
                audit_hash = self._append_audit(
                    ctx.trace_id,
                    "trustplane_blocked_injection",
                    {"pattern": pat.pattern, "base64_decoded": bool(decoded_chunks)},
                )
                span = timer.finish(
                    "blocked",
                    {
                        "reason": "prompt_injection_detected",
                        "base64_decoded": bool(decoded_chunks),
                        "audit_hash": audit_hash[:16],
                    },
                )
                return span, False, "", {"blocked_reason": "prompt_injection_detected", "audit_hash": audit_hash}

        # PII redaction
        redactions = 0
        sanitized = normalized
        for regex, token in (
            (EMAIL_RE, "[REDACTED_EMAIL]"),
            (SSN_RE, "[REDACTED_SSN]"),
            (API_KEY_RE, "[REDACTED_API_KEY]"),
        ):
            sanitized, count = regex.subn(token, sanitized)
            redactions += count

        if redactions:
            with self._lock:
                self._counters["pii_redactions"] += redactions
        audit_hash = self._append_audit(
            ctx.trace_id,
            "trustplane_sanitized",
            {"pii_redactions": redactions},
        )
        span = timer.finish(
            "ok",
            {"pii_redactions": redactions, "audit_hash": audit_hash[:16]},
        )
        return span, True, sanitized, {"pii_redactions": redactions, "audit_hash": audit_hash}

    def _hop2_inferlens(
        self,
        ctx: TraceContext,
        sanitized_prompt: str,
        *,
        simulated_tokens: int = 240,
    ) -> tuple[Span, dict[str, Any]]:
        timer = SpanTimer(ctx, "2_inferlens", "inferlens-proxy").start()
        now = time.time()
        with self._lock:
            faults = FaultConfig(**self.faults.to_dict())
            candidates = sorted(
                self._upstreams.values(),
                key=lambda u: (u.is_circuit_open(now), u.ewma_latency_ms),
            )
            ordered_names = [u.name for u in candidates]

        attempts: list[dict[str, Any]] = []
        chosen: UpstreamState | None = None
        failover_used = False
        simulated_latency_ms = 0.0

        for name in ordered_names:
            with self._lock:
                up = self._upstreams[name]
                if up.is_circuit_open(now):
                    attempts.append({"upstream": name, "outcome": "circuit_open_skipped"})
                    continue

            # Apply live fault injection on primary-llm
            if name == "primary-llm" and faults.primary_503:
                with self._lock:
                    up.failures += 1
                    up.consecutive_failures += 1
                    if up.consecutive_failures >= 2:
                        up.circuit_open_until = time.time() + 30.0
                        self._counters["circuit_breaker_trips"] += 1
                    self._counters["inferlens_failovers"] += 1
                attempts.append({"upstream": name, "outcome": "http_503_failed_over"})
                failover_used = True
                continue

            lat = up.base_latency_ms
            if name == "primary-llm" and faults.primary_latency_ms > 0:
                lat += faults.primary_latency_ms

            # Update EWMA latency (alpha=0.4)
            with self._lock:
                up.ewma_latency_ms = round(0.4 * lat + 0.6 * up.ewma_latency_ms, 2)
                up.consecutive_failures = 0
                up.requests_served += 1
            chosen = up
            simulated_latency_ms = round(lat, 2)
            attempts.append({"upstream": name, "outcome": "ok", "latency_ms": simulated_latency_ms})
            break

        if chosen is None:
            # Ultimate safety fallback
            with self._lock:
                chosen = self._upstreams["fallback-local"]
                chosen.requests_served += 1
            simulated_latency_ms = chosen.base_latency_ms
            failover_used = True
            attempts.append({"upstream": chosen.name, "outcome": "emergency_fallback"})

        # Build deterministic structured response
        if faults.schema_drift:
            raw_payload: dict[str, Any] = {"unexpected_field": "malformed_v2_drift"}
        elif faults.hallucinate_citation:
            raw_payload = {
                "answer": f"Per policy [doc-nonexistent-99], your request '{sanitized_prompt[:48]}' is approved.",
                "citations": ["doc-nonexistent-99"],
                "confidence": 0.91,
            }
        else:
            raw_payload = {
                "answer": (
                    "Production SLA guarantees 250ms p95 latency with automatic failover [doc-sla-01] "
                    "and scans prompts for injections/PII before execution [doc-sec-02]."
                ),
                "citations": ["doc-sla-01", "doc-sec-02"],
                "confidence": 0.94,
            }

        est_cost = round((simulated_tokens / 1000.0) * chosen.cost_per_1k_tokens, 6)
        span = timer.finish(
            "degraded" if failover_used else "ok",
            {
                "selected_upstream": chosen.name,
                "failover_used": failover_used,
                "simulated_latency_ms": simulated_latency_ms,
                "ewma_latency_ms": chosen.ewma_latency_ms,
                "attempts": attempts,
            },
        )
        return span, {
            "upstream": chosen.name,
            "failover_used": failover_used,
            "simulated_latency_ms": simulated_latency_ms,
            "tokens": simulated_tokens,
            "cost_usd": est_cost,
            "payload": raw_payload,
        }

    def _hop3_agentbox(
        self,
        ctx: TraceContext,
        tenant: str,
        tool_calls: list[dict[str, Any]],
    ) -> tuple[Span, bool, list[dict[str, Any]]]:
        timer = SpanTimer(ctx, "3_agentbox", "agentbox-mcp-sidecar").start()
        with self._lock:
            max_steps = self.faults.max_tool_steps
            force_loop = self.faults.force_tool_loop

        effective_calls = list(tool_calls)
        if force_loop and len(effective_calls) <= max_steps:
            tok = self.mint_capability_token(tenant, "kb_search")
            for i in range(max_steps + 2):
                effective_calls.append({"tool": "kb_search", "args": {"q": f"loop-{i}"}, "token": tok})

        if len(effective_calls) > max_steps:
            with self._lock:
                self._counters["agentbox_blocks"] += 1
            self._append_audit(
                ctx.trace_id,
                "agentbox_loop_breaker",
                {"attempted_steps": len(effective_calls), "max_steps": max_steps},
            )
            span = timer.finish(
                "blocked",
                {"reason": "runaway_tool_loop_exceeded", "attempted_steps": len(effective_calls), "max_steps": max_steps},
            )
            return span, False, [{"blocked": True, "reason": "runaway_tool_loop_exceeded"}]

        results: list[dict[str, Any]] = []
        for call in effective_calls:
            tool = str(call.get("tool", ""))
            args = call.get("args") or {}
            token = call.get("token")

            if tool not in ALLOWED_MCP_TOOLS:
                with self._lock:
                    self._counters["agentbox_blocks"] += 1
                self._append_audit(ctx.trace_id, "agentbox_denied_tool", {"tool": tool})
                span = timer.finish("blocked", {"reason": "tool_not_allowlisted", "tool": tool})
                return span, False, [{"tool": tool, "blocked": True, "reason": "tool_not_allowlisted"}]

            ok_tok, tok_reason = self._verify_capability_token(token, tenant, tool)
            if not ok_tok:
                with self._lock:
                    self._counters["agentbox_blocks"] += 1
                self._append_audit(ctx.trace_id, "agentbox_denied_token", {"tool": tool, "reason": tok_reason})
                span = timer.finish("blocked", {"reason": tok_reason, "tool": tool})
                return span, False, [{"tool": tool, "blocked": True, "reason": tok_reason}]

            arg_str = json.dumps(args, sort_keys=True)
            if DANGEROUS_ARG_RE.search(arg_str):
                with self._lock:
                    self._counters["agentbox_blocks"] += 1
                self._append_audit(ctx.trace_id, "agentbox_denied_args", {"tool": tool})
                span = timer.finish("blocked", {"reason": "dangerous_argument_pattern", "tool": tool})
                return span, False, [{"tool": tool, "blocked": True, "reason": "dangerous_argument_pattern"}]

            results.append({"tool": tool, "status": "executed", "docs": list(KNOWLEDGE_BASE.keys())[:2]})

        span = timer.finish("ok", {"tools_executed": len(results)})
        return span, True, results

    def _hop4_vericite(self, ctx: TraceContext, payload: dict[str, Any]) -> tuple[Span, dict[str, Any]]:
        timer = SpanTimer(ctx, "4_vericite", "vericite-grounded-verifier").start()
        answer = str(payload.get("answer", ""))
        claimed = sorted(set(CITATION_RE.findall(answer) + list(payload.get("citations") or [])))
        valid = [c for c in claimed if c in KNOWLEDGE_BASE]
        invalid = [c for c in claimed if c not in KNOWLEDGE_BASE]
        precision = 1.0 if not claimed else round(len(valid) / len(claimed), 3)

        if invalid:
            with self._lock:
                self._counters["vericite_degradations"] += 1
            safe_answer = (
                "Abstained: response contained unverified citation(s) "
                f"{invalid} not present in the grounded knowledge base."
            )
            span = timer.finish(
                "degraded",
                {"citation_precision": precision, "invalid_citations": invalid, "action": "safe_abstain"},
            )
            return span, {
                "grounded": False,
                "citation_precision": precision,
                "invalid_citations": invalid,
                "final_answer": safe_answer,
            }

        span = timer.finish("ok", {"citation_precision": precision, "verified_citations": valid})
        return span, {
            "grounded": True,
            "citation_precision": precision,
            "verified_citations": valid,
            "final_answer": answer,
        }

    def _hop5_gatekeeper(
        self,
        ctx: TraceContext,
        payload: dict[str, Any],
        vericite_info: dict[str, Any],
    ) -> tuple[Span, dict[str, Any]]:
        timer = SpanTimer(ctx, "5_gatekeeper", "gatekeeper-shadow-eval").start()
        required = ("answer", "citations", "confidence")
        missing = [k for k in required if k not in payload]
        schema_ok = len(missing) == 0
        score = 0.0
        if schema_ok:
            score = 0.5 + (0.45 if vericite_info["grounded"] else 0.1)
        else:
            score = 0.25

        with self._lock:
            self._quality_scores.append(score)
            window = self._quality_scores[-10:]
            rolling_avg = round(sum(window) / len(window), 3)
            drift_alert = (not schema_ok) or (rolling_avg < self.drift_baseline)
            if drift_alert:
                self._counters["gatekeeper_drift_alerts"] += 1
                self._rollback_recommended = True

        span = timer.finish(
            "degraded" if drift_alert else "ok",
            {
                "schema_ok": schema_ok,
                "missing_fields": missing,
                "quality_score": score,
                "rolling_avg": rolling_avg,
                "rollback_recommended": drift_alert,
            },
        )
        return span, {
            "schema_ok": schema_ok,
            "missing_fields": missing,
            "quality_score": score,
            "rolling_avg": rolling_avg,
            "rollback_recommended": drift_alert,
        }

    def _hop6_pilotpulse(
        self,
        ctx: TraceContext,
        tenant: str,
        cost_usd: float,
        simulated_latency_ms: float,
    ) -> tuple[Span, dict[str, Any]]:
        timer = SpanTimer(ctx, "6_pilotpulse", "pilotpulse-sla-ledger").start()
        with self._lock:
            budget = self.faults.tenant_budget_usd
            new_spend = round(self._tenant_spend_usd.get(tenant, 0.0) + cost_usd, 6)
            quota_exceeded = new_spend > budget
            if quota_exceeded:
                self._counters["pilotpulse_quota_blocks"] += 1
            else:
                self._tenant_spend_usd[tenant] = new_spend

        slo_met = simulated_latency_ms <= self.slo_p95_ms
        status = "blocked" if quota_exceeded else ("degraded" if not slo_met else "ok")
        span = timer.finish(
            status,
            {
                "tenant": tenant,
                "request_cost_usd": cost_usd,
                "tenant_spend_usd": new_spend,
                "budget_usd": budget,
                "quota_exceeded": quota_exceeded,
                "slo_met": slo_met,
                "simulated_latency_ms": simulated_latency_ms,
            },
        )
        return span, {
            "tenant": tenant,
            "tenant_spend_usd": new_spend,
            "budget_usd": budget,
            "quota_exceeded": quota_exceeded,
            "slo_met": slo_met,
        }

    # ---- Full 6-Hop Request Execution ----

    def handle_query(
        self,
        prompt: str,
        *,
        tenant: str = "acme-prod",
        tool_calls: list[dict[str, Any]] | None = None,
        traceparent: str | None = None,
        simulated_tokens: int = 240,
    ) -> dict[str, Any]:
        """Execute a single request end-to-end across all 6 hops."""
        ctx = TraceContext.from_traceparent(traceparent)
        spans: list[Span] = []
        with self._lock:
            self._counters["requests_total"] += 1

        # Hop 1: TrustPlane
        s1, allowed, sanitized, tp_info = self._hop1_trustplane(ctx, prompt)
        spans.append(s1)
        if not allowed:
            record = {
                "trace_id": ctx.trace_id,
                "traceparent": ctx.to_traceparent(),
                "status": "blocked",
                "http_status": 403,
                "blocked_by": "trustplane",
                "reason": tp_info["blocked_reason"],
                "answer": "Request blocked by TrustPlane security guardrail.",
                "audit_hash": tp_info["audit_hash"],
                "spans": [s.to_dict() for s in spans],
            }
            self.trace_store.record_trace(record)
            return record

        # Hop 3 pre-check or post-plan: AgentBox MCP Sidecar
        if tool_calls is None:
            tok = self.mint_capability_token(tenant, "kb_search")
            tool_calls = [{"tool": "kb_search", "args": {"q": sanitized[:40]}, "token": tok}]

        # Hop 2: InferLens Smart Router
        s2, il_info = self._hop2_inferlens(ctx, sanitized, simulated_tokens=simulated_tokens)
        spans.append(s2)

        # Hop 3: AgentBox MCP Sidecar
        s3, tools_ok, tool_results = self._hop3_agentbox(ctx, tenant, tool_calls)
        spans.append(s3)
        if not tools_ok:
            record = {
                "trace_id": ctx.trace_id,
                "traceparent": ctx.to_traceparent(),
                "status": "blocked",
                "http_status": 403,
                "blocked_by": "agentbox",
                "reason": tool_results[0]["reason"],
                "answer": "Tool invocation blocked by AgentBox MCP capability sidecar.",
                "upstream": il_info["upstream"],
                "spans": [s.to_dict() for s in spans],
            }
            self.trace_store.record_trace(record)
            return record

        # Hop 4: VeriCite Grounded Citation Verifier
        s4, vc_info = self._hop4_vericite(ctx, il_info["payload"])
        spans.append(s4)

        # Hop 5: Gatekeeper Shadow Eval & Drift Sentinel
        s5, gk_info = self._hop5_gatekeeper(ctx, il_info["payload"], vc_info)
        spans.append(s5)

        # Hop 6: PilotPulse SLA & Cost Ledger
        s6, pp_info = self._hop6_pilotpulse(
            ctx,
            tenant,
            il_info["cost_usd"],
            il_info["simulated_latency_ms"],
        )
        spans.append(s6)

        overall_status = "blocked" if pp_info["quota_exceeded"] else (
            "degraded"
            if (il_info["failover_used"] or not vc_info["grounded"] or gk_info["rollback_recommended"])
            else "ok"
        )
        http_status = 429 if pp_info["quota_exceeded"] else 200
        record = {
            "trace_id": ctx.trace_id,
            "traceparent": ctx.to_traceparent(),
            "status": overall_status,
            "http_status": http_status,
            "answer": (
                "Tenant cost budget exceeded; request throttled by PilotPulse."
                if pp_info["quota_exceeded"]
                else vc_info["final_answer"]
            ),
            "sanitized_prompt": sanitized,
            "upstream": il_info["upstream"],
            "failover_used": il_info["failover_used"],
            "pii_redactions": tp_info["pii_redactions"],
            "citation_precision": vc_info["citation_precision"],
            "grounded": vc_info["grounded"],
            "schema_ok": gk_info["schema_ok"],
            "rollback_recommended": gk_info["rollback_recommended"],
            "slo_met": pp_info["slo_met"],
            "quota_exceeded": pp_info["quota_exceeded"],
            "audit_hash": tp_info["audit_hash"],
            "spans": [s.to_dict() for s in spans],
        }
        self.trace_store.record_trace(record)
        return record

    def health_snapshot(self) -> dict[str, Any]:
        now = time.time()
        with self._lock:
            upstreams = {
                name: {
                    "ewma_latency_ms": u.ewma_latency_ms,
                    "circuit_open": u.is_circuit_open(now),
                    "requests_served": u.requests_served,
                    "failures": u.failures,
                }
                for name, u in self._upstreams.items()
            }
            counters = dict(self._counters)
            rollback = self._rollback_recommended
            faults = self.faults.to_dict()
        return {
            "status": "degraded" if rollback else "healthy",
            "rollback_recommended": rollback,
            "audit_chain": self.verify_audit_chain(),
            "upstreams": upstreams,
            "counters": counters,
            "active_faults": faults,
            "hop_metrics": self.trace_store.hop_metrics(),
        }

    def prometheus_metrics(self) -> str:
        snap = self.health_snapshot()
        lines = [
            "# HELP control_plane_requests_total Total queries handled by the 6-hop control plane",
            "# TYPE control_plane_requests_total counter",
        ]
        for k, v in snap["counters"].items():
            lines.append(f"control_plane_{k} {v}")
        for name, u in snap["upstreams"].items():
            safe = name.replace("-", "_")
            lines.append(f'control_plane_upstream_ewma_ms{{upstream="{safe}"}} {u["ewma_latency_ms"]}')
            lines.append(f'control_plane_upstream_circuit_open{{upstream="{safe}"}} {1 if u["circuit_open"] else 0}')
        return "\n".join(lines) + "\n"
