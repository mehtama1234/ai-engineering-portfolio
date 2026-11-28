"""Core severity classification and AI incident runbook packet generation."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class SeverityLevel(str, Enum):
    """Standardized incident severity tiers."""

    SEV1 = "SEV1"
    SEV2 = "SEV2"
    SEV3 = "SEV3"
    SEV4 = "SEV4"


class FailureMode(str, Enum):
    """Supported AI system incident failure modes."""

    HALLUCINATION = "hallucination"
    PII_LEAK = "pii_leak"
    PROMPT_INJECTION = "prompt_injection"
    LATENCY_SPIKE = "latency_spike"
    DRIFT_DEGRADATION = "drift_degradation"
    BIAS_DISPARITY = "bias_disparity"
    TOOL_MISUSE = "tool_misuse"
    AVAILABILITY_OUTAGE = "availability_outage"


class RollbackStrategy(str, Enum):
    """Deterministic mitigation and rollback playbooks."""

    TRAFFIC_DRAIN_AND_PIN_PREVIOUS_MODEL = "traffic_drain_and_pin_previous_model"
    KILL_SWITCH_FALLBACK_RULES = "kill_switch_fallback_rules"
    DISABLE_TOOL_EXECUTION_SANDBOX = "disable_tool_execution_sandbox"
    REVOKE_CREDENTIALS_AND_ISOLATE = "revoke_credentials_and_isolate"
    PROMPT_TEMPLATE_REVERT = "prompt_template_revert"
    CANARY_HALT_AND_MONITOR = "canary_halt_and_monitor"


VALID_ENVIRONMENTS: dict[str, float] = {
    "production": 1.0,
    "canary": 0.8,
    "staging": 0.55,
    "development": 0.35,
}

_FAILURE_MODE_BASE_WEIGHTS: dict[FailureMode, float] = {
    FailureMode.PII_LEAK: 45.0,
    FailureMode.TOOL_MISUSE: 40.0,
    FailureMode.PROMPT_INJECTION: 35.0,
    FailureMode.AVAILABILITY_OUTAGE: 35.0,
    FailureMode.HALLUCINATION: 25.0,
    FailureMode.BIAS_DISPARITY: 25.0,
    FailureMode.DRIFT_DEGRADATION: 18.0,
    FailureMode.LATENCY_SPIKE: 15.0,
}

_SEVERITY_SLAS: dict[SeverityLevel, tuple[int, int, int]] = {
    # (ack_minutes, mitigate_minutes, postmortem_deadline_hours)
    SeverityLevel.SEV1: (5, 30, 24),
    SeverityLevel.SEV2: (15, 120, 48),
    SeverityLevel.SEV3: (60, 480, 120),
    SeverityLevel.SEV4: (240, 1440, 168),
}


@dataclass(frozen=True)
class IncidentSignal:
    """Validated input telemetry describing an AI incident."""

    incident_id: str
    title: str
    model_id: str
    environment: str
    failure_mode: FailureMode
    affected_user_pct: float
    error_rate_pct: float
    p99_latency_ms: float
    data_exposure: bool = False
    regulatory_scope: tuple[str, ...] = ()
    safety_policy_breach: bool = False
    previous_stable_model_id: str | None = None
    detected_at: str = "2026-01-01T00:00:00Z"
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.incident_id or not self.incident_id.strip():
            raise ValueError("incident_id must be a non-empty string")
        if not self.title or not self.title.strip():
            raise ValueError("title must be a non-empty string")
        if not self.model_id or not self.model_id.strip():
            raise ValueError("model_id must be a non-empty string")
        env = self.environment.lower().strip()
        if env not in VALID_ENVIRONMENTS:
            allowed = ", ".join(sorted(VALID_ENVIRONMENTS))
            raise ValueError(f"environment must be one of: {allowed}")
        object.__setattr__(self, "environment", env)
        if not isinstance(self.failure_mode, FailureMode):
            object.__setattr__(self, "failure_mode", FailureMode(str(self.failure_mode)))
        if not (0.0 <= self.affected_user_pct <= 100.0):
            raise ValueError("affected_user_pct must be between 0.0 and 100.0")
        if not (0.0 <= self.error_rate_pct <= 100.0):
            raise ValueError("error_rate_pct must be between 0.0 and 100.0")
        if self.p99_latency_ms < 0.0:
            raise ValueError("p99_latency_ms must be >= 0.0")
        normalized_regs = tuple(sorted({r.strip().upper() for r in self.regulatory_scope if r.strip()}))
        object.__setattr__(self, "regulatory_scope", normalized_regs)


@dataclass(frozen=True)
class SeverityAssessment:
    """Result of deterministic incident severity scoring."""

    severity: SeverityLevel
    risk_score: float
    sla_ack_minutes: int
    sla_mitigate_minutes: int
    contributing_factors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity.value,
            "risk_score": self.risk_score,
            "sla_ack_minutes": self.sla_ack_minutes,
            "sla_mitigate_minutes": self.sla_mitigate_minutes,
            "contributing_factors": list(self.contributing_factors),
        }


@dataclass(frozen=True)
class RollbackStep:
    """Single actionable step in a rollback or containment procedure."""

    order: int
    action: str
    owner_role: str
    verification_check: str
    estimated_minutes: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "order": self.order,
            "action": self.action,
            "owner_role": self.owner_role,
            "verification_check": self.verification_check,
            "estimated_minutes": self.estimated_minutes,
        }


@dataclass(frozen=True)
class EscalationContact:
    """Escalation target with response window and routing channel."""

    tier: int
    role: str
    notify_within_minutes: int
    channel: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "tier": self.tier,
            "role": self.role,
            "notify_within_minutes": self.notify_within_minutes,
            "channel": self.channel,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class IncidentPacket:
    """Structured AI incident response packet ready for runbook execution."""

    packet_id: str
    incident_id: str
    title: str
    model_id: str
    environment: str
    failure_mode: str
    detected_at: str
    assessment: SeverityAssessment
    rollback_strategy: str
    rollback_steps: list[RollbackStep]
    escalation_chain: list[EscalationContact]
    evidence_checklist: list[str]
    comms_template: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "packet_id": self.packet_id,
            "incident_id": self.incident_id,
            "title": self.title,
            "model_id": self.model_id,
            "environment": self.environment,
            "failure_mode": self.failure_mode,
            "detected_at": self.detected_at,
            "assessment": self.assessment.to_dict(),
            "rollback_strategy": self.rollback_strategy,
            "rollback_steps": [step.to_dict() for step in self.rollback_steps],
            "escalation_chain": [contact.to_dict() for contact in self.escalation_chain],
            "evidence_checklist": list(self.evidence_checklist),
            "comms_template": dict(self.comms_template),
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=False)

    def to_markdown(self) -> str:
        lines = [
            f"# Incident Response Packet: {self.incident_id}",
            "",
            f"- **Packet ID:** `{self.packet_id}`",
            f"- **Title:** {self.title}",
            f"- **Severity:** `{self.assessment.severity.value}` (risk score: {self.assessment.risk_score}/100)",
            f"- **Model:** `{self.model_id}` ({self.environment})",
            f"- **Failure Mode:** `{self.failure_mode}`",
            f"- **Detected At:** `{self.detected_at}`",
            f"- **SLAs:** Ack within {self.assessment.sla_ack_minutes}m | Mitigate within {self.assessment.sla_mitigate_minutes}m",
            "",
            "## Contributing Risk Factors",
        ]
        for factor in self.assessment.contributing_factors:
            lines.append(f"- {factor}")
        lines.extend(
            [
                "",
                f"## Rollback Strategy: `{self.rollback_strategy}`",
            ]
        )
        for step in self.rollback_steps:
            lines.append(
                f"{step.order}. **{step.action}** ({step.owner_role}, ~{step.estimated_minutes}m) — Verify: {step.verification_check}"
            )
        lines.extend(["", "## Escalation Chain"])
        for contact in self.escalation_chain:
            lines.append(
                f"- Tier {contact.tier}: **{contact.role}** via `{contact.channel}` within {contact.notify_within_minutes}m ({contact.reason})"
            )
        lines.extend(["", "## Evidence Preservation Checklist"])
        for item in self.evidence_checklist:
            lines.append(f"- [ ] {item}")
        lines.extend(
            [
                "",
                "## Communications",
                f"- **Internal:** {self.comms_template['internal_update']}",
                f"- **External:** {self.comms_template['external_status']}",
                f"- **Postmortem Due:** {self.comms_template['postmortem_deadline_hours']} hours after mitigation",
            ]
        )
        return "\n".join(lines)


def incident_from_dict(payload: dict[str, Any]) -> IncidentSignal:
    """Build a validated IncidentSignal from a JSON-compatible dictionary."""
    if not isinstance(payload, dict):
        raise ValueError("Incident payload must be a JSON object")
    required = (
        "incident_id",
        "title",
        "model_id",
        "environment",
        "failure_mode",
        "affected_user_pct",
        "error_rate_pct",
        "p99_latency_ms",
    )
    missing = [key for key in required if key not in payload]
    if missing:
        raise ValueError(f"Missing required incident fields: {', '.join(missing)}")

    raw_regs = payload.get("regulatory_scope", ())
    if isinstance(raw_regs, str):
        regs = tuple(item.strip() for item in raw_regs.split(",") if item.strip())
    elif isinstance(raw_regs, (list, tuple)):
        regs = tuple(str(item) for item in raw_regs)
    else:
        raise ValueError("regulatory_scope must be a list of strings or comma-separated string")

    return IncidentSignal(
        incident_id=str(payload["incident_id"]),
        title=str(payload["title"]),
        model_id=str(payload["model_id"]),
        environment=str(payload["environment"]),
        failure_mode=FailureMode(str(payload["failure_mode"])),
        affected_user_pct=float(payload["affected_user_pct"]),
        error_rate_pct=float(payload["error_rate_pct"]),
        p99_latency_ms=float(payload["p99_latency_ms"]),
        data_exposure=bool(payload.get("data_exposure", False)),
        regulatory_scope=regs,
        safety_policy_breach=bool(payload.get("safety_policy_breach", False)),
        previous_stable_model_id=(
            str(payload["previous_stable_model_id"])
            if payload.get("previous_stable_model_id")
            else None
        ),
        detected_at=str(payload.get("detected_at", "2026-01-01T00:00:00Z")),
        notes=str(payload.get("notes", "")),
    )


def classify_severity(signal: IncidentSignal) -> SeverityAssessment:
    """Deterministically score incident risk and assign a severity tier."""
    factors: list[str] = []

    base = _FAILURE_MODE_BASE_WEIGHTS[signal.failure_mode]
    factors.append(f"failure_mode={signal.failure_mode.value} (+{base:.1f})")
    raw_score = base

    user_pts = min(25.0, signal.affected_user_pct * 0.25)
    if user_pts > 0:
        raw_score += user_pts
        factors.append(f"affected_users={signal.affected_user_pct:.1f}% (+{user_pts:.1f})")

    err_pts = min(20.0, signal.error_rate_pct * 0.25)
    if err_pts > 0:
        raw_score += err_pts
        factors.append(f"error_rate={signal.error_rate_pct:.1f}% (+{err_pts:.1f})")

    if signal.p99_latency_ms >= 5000.0:
        raw_score += 15.0
        factors.append(f"p99_latency={signal.p99_latency_ms:.0f}ms (+15.0)")
    elif signal.p99_latency_ms >= 2000.0:
        raw_score += 8.0
        factors.append(f"p99_latency={signal.p99_latency_ms:.0f}ms (+8.0)")
    elif signal.p99_latency_ms >= 1000.0:
        raw_score += 3.0
        factors.append(f"p99_latency={signal.p99_latency_ms:.0f}ms (+3.0)")

    if signal.data_exposure:
        raw_score += 25.0
        factors.append("data_exposure=true (+25.0)")

    if signal.safety_policy_breach:
        raw_score += 20.0
        factors.append("safety_policy_breach=true (+20.0)")

    if signal.regulatory_scope:
        reg_pts = min(16.0, 10.0 + 2.0 * (len(signal.regulatory_scope) - 1))
        raw_score += reg_pts
        factors.append(f"regulatory_scope={','.join(signal.regulatory_scope)} (+{reg_pts:.1f})")

    env_mult = VALID_ENVIRONMENTS[signal.environment]
    adjusted_score = round(min(100.0, raw_score * env_mult), 2)
    if env_mult != 1.0:
        factors.append(f"environment={signal.environment} (x{env_mult:.2f})")

    if adjusted_score >= 75.0:
        severity = SeverityLevel.SEV1
    elif adjusted_score >= 50.0:
        severity = SeverityLevel.SEV2
    elif adjusted_score >= 25.0:
        severity = SeverityLevel.SEV3
    else:
        severity = SeverityLevel.SEV4

    # Hard production guardrails for data exposure or broad safety breaches.
    if signal.environment == "production" and (
        signal.data_exposure
        or (signal.safety_policy_breach and signal.affected_user_pct >= 5.0)
    ):
        if severity != SeverityLevel.SEV1:
            severity = SeverityLevel.SEV1
            adjusted_score = max(adjusted_score, 80.0)
            factors.append("guardrail_override=production_exposure_or_safety_floor (SEV1)")

    ack_min, mitigate_min, _ = _SEVERITY_SLAS[severity]
    return SeverityAssessment(
        severity=severity,
        risk_score=adjusted_score,
        sla_ack_minutes=ack_min,
        sla_mitigate_minutes=mitigate_min,
        contributing_factors=factors,
    )


def select_rollback_strategy(
    signal: IncidentSignal, assessment: SeverityAssessment
) -> RollbackStrategy:
    """Choose the primary rollback or containment strategy for the incident."""
    if signal.failure_mode == FailureMode.PII_LEAK or signal.data_exposure:
        return RollbackStrategy.REVOKE_CREDENTIALS_AND_ISOLATE
    if signal.failure_mode == FailureMode.TOOL_MISUSE:
        return RollbackStrategy.DISABLE_TOOL_EXECUTION_SANDBOX
    if signal.failure_mode == FailureMode.PROMPT_INJECTION:
        if assessment.severity == SeverityLevel.SEV1:
            return RollbackStrategy.KILL_SWITCH_FALLBACK_RULES
        return RollbackStrategy.PROMPT_TEMPLATE_REVERT
    if signal.previous_stable_model_id and assessment.severity in (
        SeverityLevel.SEV1,
        SeverityLevel.SEV2,
    ):
        return RollbackStrategy.TRAFFIC_DRAIN_AND_PIN_PREVIOUS_MODEL
    if assessment.severity == SeverityLevel.SEV1:
        return RollbackStrategy.KILL_SWITCH_FALLBACK_RULES
    return RollbackStrategy.CANARY_HALT_AND_MONITOR


def build_rollback_steps(
    signal: IncidentSignal,
    assessment: SeverityAssessment,
    strategy: RollbackStrategy,
) -> list[RollbackStep]:
    """Generate ordered, verifiable rollback steps tailored to the strategy."""
    target_prev = signal.previous_stable_model_id or "last-known-good-release"

    if strategy == RollbackStrategy.REVOKE_CREDENTIALS_AND_ISOLATE:
        return [
            RollbackStep(
                order=1,
                action=f"Isolate serving endpoint for `{signal.model_id}` in `{signal.environment}` and halt external egress",
                owner_role="On-Call ML Engineer",
                verification_check="Active inference RPS drops to 0 and egress firewall rule is confirmed active",
                estimated_minutes=3,
            ),
            RollbackStep(
                order=2,
                action="Rotate API keys, retrieval store tokens, and session signing secrets touched by the model pipeline",
                owner_role="Security Engineer",
                verification_check="Previous credential IDs return HTTP 401 on probe checks",
                estimated_minutes=10,
            ),
            RollbackStep(
                order=3,
                action="Snapshot prompt/response audit logs into restricted forensic storage before purging caches",
                owner_role="Security Engineer",
                verification_check="SHA-256 manifest recorded in incident ticket and Redis/CDN caches flushed",
                estimated_minutes=12,
            ),
            RollbackStep(
                order=4,
                action=f"Route traffic to deterministic fallback or verified `{target_prev}` after privacy sign-off",
                owner_role="Incident Commander",
                verification_check="Synthetic PII canary probes show 0% leakage over 5 consecutive minutes",
                estimated_minutes=10,
            ),
        ]

    if strategy == RollbackStrategy.DISABLE_TOOL_EXECUTION_SANDBOX:
        return [
            RollbackStep(
                order=1,
                action=f"Flip tool-execution kill switch to read-only mode for `{signal.model_id}`",
                owner_role="On-Call ML Engineer",
                verification_check="All mutating tool calls return blocked status in gateway logs",
                estimated_minutes=2,
            ),
            RollbackStep(
                order=2,
                action="Audit and revert unauthorized downstream state mutations triggered during the incident window",
                owner_role="Platform SRE",
                verification_check="Reconciliation report confirms zero pending anomalous transactions",
                estimated_minutes=15,
            ),
            RollbackStep(
                order=3,
                action=f"Pin agent policy bundle to `{target_prev}` with strict schema allowlist enforcement",
                owner_role="On-Call ML Engineer",
                verification_check="Regression suite passes 100% of tool-boundary adversarial tests",
                estimated_minutes=10,
            ),
        ]

    if strategy == RollbackStrategy.PROMPT_TEMPLATE_REVERT:
        return [
            RollbackStep(
                order=1,
                action=f"Revert system prompt and guardrail filter config for `{signal.model_id}` to previous signed revision",
                owner_role="On-Call ML Engineer",
                verification_check="Config hash matches last verified release tag in deployment registry",
                estimated_minutes=5,
            ),
            RollbackStep(
                order=2,
                action="Enable strict input sanitizer and output policy classifier at the inference gateway",
                owner_role="Security Engineer",
                verification_check="Known injection payloads from incident logs are rejected with HTTP 422",
                estimated_minutes=8,
            ),
            RollbackStep(
                order=3,
                action="Monitor blocked-request ratio and false-positive rate for 15 minutes",
                owner_role="On-Call ML Engineer",
                verification_check="Injection success rate is 0% and false-positive rate remains below 1%",
                estimated_minutes=15,
            ),
        ]

    if strategy == RollbackStrategy.TRAFFIC_DRAIN_AND_PIN_PREVIOUS_MODEL:
        return [
            RollbackStep(
                order=1,
                action=f"Freeze all model rollouts and shift 100% of `{signal.environment}` traffic from `{signal.model_id}` to `{target_prev}`",
                owner_role="On-Call ML Engineer",
                verification_check=f"Router telemetry shows 100% of requests served by `{target_prev}`",
                estimated_minutes=5,
            ),
            RollbackStep(
                order=2,
                action="Flush semantic/response caches populated by the faulty model revision",
                owner_role="Platform SRE",
                verification_check="Cache namespace generation counter incremented and stale keys evicted",
                estimated_minutes=5,
            ),
            RollbackStep(
                order=3,
                action=f"Verify error rate, p99 latency, and quality monitors recover within {assessment.sla_mitigate_minutes}m SLA",
                owner_role="Incident Commander",
                verification_check="Error rate < 1%, p99 latency within baseline, and alert monitors green for 10m",
                estimated_minutes=10,
            ),
        ]

    if strategy == RollbackStrategy.KILL_SWITCH_FALLBACK_RULES:
        return [
            RollbackStep(
                order=1,
                action=f"Activate inference kill switch for `{signal.model_id}` and route to deterministic rule-based fallback",
                owner_role="On-Call ML Engineer",
                verification_check="100% of traffic handled by fallback service with HTTP 200 responses",
                estimated_minutes=3,
            ),
            RollbackStep(
                order=2,
                action="Capture failing request payloads, model weights digest, and feature store snapshot",
                owner_role="Platform SRE",
                verification_check="Diagnostic bundle uploaded to incident artifact bucket",
                estimated_minutes=8,
            ),
            RollbackStep(
                order=3,
                action="Hold fallback mode until root cause is reproduced in staging and patched",
                owner_role="Incident Commander",
                verification_check="Staging replay confirms issue resolved before re-enabling model traffic",
                estimated_minutes=15,
            ),
        ]

    # CANARY_HALT_AND_MONITOR
    return [
        RollbackStep(
            order=1,
            action=f"Halt automated promotion for `{signal.model_id}` in `{signal.environment}`",
            owner_role="On-Call ML Engineer",
            verification_check="CI/CD deployment pipeline status shows promotion locked",
            estimated_minutes=3,
        ),
        RollbackStep(
            order=2,
            action="Sample 200 recent failing or degraded traces and run offline evaluation harness",
            owner_role="ML Evaluation Engineer",
            verification_check="Evaluation diff report attached to incident ticket",
            estimated_minutes=20,
        ),
        RollbackStep(
            order=3,
            action=f"Prepare rollback PR to `{target_prev}` if degradation exceeds threshold on next check",
            owner_role="On-Call ML Engineer",
            verification_check="Rollback PR approved and ready for one-click deploy",
            estimated_minutes=15,
        ),
    ]


def build_escalation_chain(
    signal: IncidentSignal, assessment: SeverityAssessment
) -> list[EscalationContact]:
    """Construct tiered escalation contacts based on severity, security, and compliance."""
    contacts: list[EscalationContact] = []
    urgent_channel = "pagerduty:ai-oncall" if assessment.severity in (SeverityLevel.SEV1, SeverityLevel.SEV2) else "slack:#ai-incident-ops"

    contacts.append(
        EscalationContact(
            tier=1,
            role="On-Call ML Engineer",
            notify_within_minutes=assessment.sla_ack_minutes,
            channel=urgent_channel,
            reason=f"Primary responder for {assessment.severity.value} {signal.failure_mode.value} incident",
        )
    )

    if assessment.severity in (SeverityLevel.SEV1, SeverityLevel.SEV2):
        contacts.append(
            EscalationContact(
                tier=2,
                role="Incident Commander",
                notify_within_minutes=10 if assessment.severity == SeverityLevel.SEV1 else 30,
                channel="pagerduty:incident-commander",
                reason="Coordinate mitigation timeline, rollback authorization, and stakeholder updates",
            )
        )

    security_modes = {
        FailureMode.PII_LEAK,
        FailureMode.PROMPT_INJECTION,
        FailureMode.TOOL_MISUSE,
    }
    if signal.data_exposure or signal.safety_policy_breach or signal.failure_mode in security_modes:
        contacts.append(
            EscalationContact(
                tier=3,
                role="Security & AI Safety Lead",
                notify_within_minutes=15 if assessment.severity == SeverityLevel.SEV1 else 45,
                channel="pagerduty:security-response",
                reason="Assess exploitability, data exposure scope, and containment boundaries",
            )
        )

    if signal.regulatory_scope and assessment.severity in (SeverityLevel.SEV1, SeverityLevel.SEV2):
        contacts.append(
            EscalationContact(
                tier=4,
                role="Legal & Compliance Officer",
                notify_within_minutes=30 if assessment.severity == SeverityLevel.SEV1 else 120,
                channel="email:compliance-incident@company.internal",
                reason=f"Evaluate statutory notification duties for {', '.join(signal.regulatory_scope)}",
            )
        )

    if assessment.severity == SeverityLevel.SEV1 and signal.environment == "production":
        contacts.append(
            EscalationContact(
                tier=5,
                role="VP of Engineering / Executive Sponsor",
                notify_within_minutes=30,
                channel="sms:exec-escalation-bridge",
                reason="Executive oversight for production SEV1 incident and external communications",
            )
        )

    return contacts


def _build_evidence_checklist(signal: IncidentSignal, assessment: SeverityAssessment) -> list[str]:
    checklist = [
        f"Record exact model artifact digest and deployment revision for `{signal.model_id}`",
        "Export time-bounded metrics snapshot (error rate, p99 latency, traffic volume)",
        "Preserve representative failing request/response trace IDs with timestamps",
    ]
    if signal.data_exposure or signal.failure_mode == FailureMode.PII_LEAK:
        checklist.append("Capture access logs and affected record count for breach assessment")
    if signal.failure_mode in (FailureMode.HALLUCINATION, FailureMode.BIAS_DISPARITY, FailureMode.DRIFT_DEGRADATION):
        checklist.append("Freeze feature store / retrieval index snapshot used during incident window")
    if signal.failure_mode in (FailureMode.PROMPT_INJECTION, FailureMode.TOOL_MISUSE):
        checklist.append("Archive raw adversarial prompt payloads and tool invocation audit trail")
    if assessment.severity == SeverityLevel.SEV1:
        checklist.append("Open dedicated war-room timeline log with UTC timestamps for all actions")
    return checklist


def generate_incident_packet(signal: IncidentSignal) -> IncidentPacket:
    """Classify an AI incident and assemble a complete response packet."""
    assessment = classify_severity(signal)
    strategy = select_rollback_strategy(signal, assessment)
    steps = build_rollback_steps(signal, assessment, strategy)
    escalation = build_escalation_chain(signal, assessment)
    checklist = _build_evidence_checklist(signal, assessment)
    _, _, postmortem_hours = _SEVERITY_SLAS[assessment.severity]

    digest = hashlib.sha256(
        f"{signal.incident_id}:{signal.model_id}:{signal.environment}:{assessment.severity.value}".encode("utf-8")
    ).hexdigest()[:8]
    packet_id = f"pkt-{signal.incident_id.lower()}-{digest}"

    external_status = (
        f"We are investigating elevated issues affecting AI-assisted features ({signal.incident_id}) "
        f"and have initiated containment measures."
        if assessment.severity in (SeverityLevel.SEV1, SeverityLevel.SEV2) and signal.environment == "production"
        else "No external status page notice required at current severity/environment."
    )
    internal_update = (
        f"[{assessment.severity.value}] {signal.incident_id} ({signal.title}) on `{signal.model_id}` "
        f"in `{signal.environment}`. Strategy: `{strategy.value}`. "
        f"Ack SLA: {assessment.sla_ack_minutes}m, Mitigate SLA: {assessment.sla_mitigate_minutes}m."
    )

    return IncidentPacket(
        packet_id=packet_id,
        incident_id=signal.incident_id,
        title=signal.title,
        model_id=signal.model_id,
        environment=signal.environment,
        failure_mode=signal.failure_mode.value,
        detected_at=signal.detected_at,
        assessment=assessment,
        rollback_strategy=strategy.value,
        rollback_steps=steps,
        escalation_chain=escalation,
        evidence_checklist=checklist,
        comms_template={
            "internal_update": internal_update,
            "external_status": external_status,
            "postmortem_deadline_hours": postmortem_hours,
        },
    )
