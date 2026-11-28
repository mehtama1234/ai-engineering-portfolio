"""Governance extensions for model-card-auditor:
- EU AI Act & NIST AI RMF 1.0 control-mapping checks
- Automated staleness and expiry alerting
- Tamper-evident signed JSON-LD compliance attestations
- Deterministic scale/stress benchmark runner
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
import hashlib
import hmac
import json
import time
from typing import Any

from .core import (
    AuditPolicy,
    AuditReport,
    _normalize_term,
    _parse_iso_date,
    _resolve_reference_date,
    audit_model_card,
    audit_registry,
)

EU_PROHIBITED_DOMAINS = frozenset(
    {
        "social scoring",
        "subliminal manipulation",
        "untargeted facial scraping",
        "emotion recognition workplace",
        "biometric categorization sensitive",
        "predictive policing profiling",
    }
)

EU_ANNEX_III_HIGH_RISK_DOMAINS = frozenset(
    {
        "credit underwriting",
        "credit scoring",
        "hiring",
        "employment screening",
        "medical diagnosis",
        "biometric identification",
        "law enforcement",
        "critical infrastructure",
        "education admissions",
        "payment fraud detection",
    }
)

_SEVERITY_RANK = {"critical": 0, "warning": 1, "notice": 2}


@dataclass(frozen=True)
class ControlCheckResult:
    """Evaluation result for a single regulatory or governance control."""

    framework: str  # "EU_AI_ACT" | "NIST_AI_RMF"
    control_id: str
    title: str
    status: str  # "pass" | "fail" | "warning" | "not_applicable"
    severity: str  # "error" | "warning" | "info"
    evidence_fields: tuple[str, ...]
    finding_codes: tuple[str, ...]
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "framework": self.framework,
            "control_id": self.control_id,
            "title": self.title,
            "status": self.status,
            "severity": self.severity,
            "evidence_fields": list(self.evidence_fields),
            "finding_codes": list(self.finding_codes),
            "rationale": self.rationale,
        }


@dataclass(frozen=True)
class ControlMappingReport:
    """EU AI Act and NIST AI RMF control-mapping summary for a model card."""

    model_id: str
    version: str
    risk_tier: str
    reference_date: str
    eu_ai_act_risk_category: str  # "unacceptable" | "high" | "limited" | "minimal"
    overall_compliant: bool
    controls_passed: int
    controls_failed: int
    controls_warning: int
    framework_coverage: dict[str, dict[str, int]]
    checks: list[ControlCheckResult]

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "version": self.version,
            "risk_tier": self.risk_tier,
            "reference_date": self.reference_date,
            "eu_ai_act_risk_category": self.eu_ai_act_risk_category,
            "overall_compliant": self.overall_compliant,
            "controls_passed": self.controls_passed,
            "controls_failed": self.controls_failed,
            "controls_warning": self.controls_warning,
            "framework_coverage": self.framework_coverage,
            "checks": [c.to_dict() for c in self.checks],
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=False)


@dataclass(frozen=True)
class StalenessPolicy:
    """Thresholds governing automated staleness and expiry alerts."""

    critical_expiry_days: int = 7
    warning_expiry_days: int = 30
    notice_expiry_days: int = 60
    escalate_overdue_after_days: int = 14
    max_signoff_age_days_by_tier: dict[str, int] = field(
        default_factory=lambda: {
            "low": 730,
            "medium": 365,
            "high": 180,
            "critical": 90,
        }
    )


@dataclass(frozen=True)
class StalenessAlert:
    """Single actionable staleness or expiry alert for a model card."""

    alert_id: str
    model_id: str
    version: str
    risk_tier: str
    alert_type: str
    severity: str  # "critical" | "warning" | "notice"
    days_until_expiry: int | None
    days_overdue: int
    escalation_required: bool
    owner_email: str
    recommended_action: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class StalenessDigest:
    """Aggregated staleness and expiry alert digest across a model registry."""

    reference_date: str
    total_cards_scanned: int
    total_alerts: int
    critical_alerts: int
    warning_alerts: int
    notice_alerts: int
    escalations_required: int
    alerts: list[StalenessAlert]

    def to_dict(self) -> dict[str, Any]:
        return {
            "reference_date": self.reference_date,
            "total_cards_scanned": self.total_cards_scanned,
            "total_alerts": self.total_alerts,
            "critical_alerts": self.critical_alerts,
            "warning_alerts": self.warning_alerts,
            "notice_alerts": self.notice_alerts,
            "escalations_required": self.escalations_required,
            "alerts": [a.to_dict() for a in self.alerts],
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=False)


def _canonical_json_bytes(obj: Any) -> bytes:
    """Serialize a JSON-compatible object deterministically for hashing/signing."""
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def _extract_primary_domains_normalized(card: dict[str, Any]) -> list[str]:
    intended = card.get("intended_use")
    if not isinstance(intended, dict):
        return []
    domains = intended.get("primary_domains")
    if not isinstance(domains, list):
        return []
    return [_normalize_term(d) for d in domains if isinstance(d, str) and _normalize_term(d)]


def classify_eu_ai_act_risk(card: dict[str, Any]) -> str:
    """Classify a model card into an EU AI Act risk tier."""
    norm_domains = set(_extract_primary_domains_normalized(card))
    if norm_domains & EU_PROHIBITED_DOMAINS:
        return "unacceptable"

    raw_tier = card.get("risk_tier")
    risk_tier = raw_tier.strip().lower() if isinstance(raw_tier, str) else ""
    if risk_tier in {"high", "critical"} or (norm_domains & EU_ANNEX_III_HIGH_RISK_DOMAINS):
        return "high"
    if risk_tier == "medium":
        return "limited"
    return "minimal"


def _matching_codes(report: AuditReport, target_codes: set[str]) -> tuple[str, ...]:
    found = sorted({f.code for f in report.findings if f.code in target_codes})
    return tuple(found)


def evaluate_regulatory_controls(
    card: dict[str, Any],
    *,
    audit_report: AuditReport | None = None,
    reference_date: date | str | None = None,
    policy: AuditPolicy | None = None,
) -> ControlMappingReport:
    """Evaluate a model card against EU AI Act and NIST AI RMF 1.0 controls."""
    if not isinstance(card, dict):
        raise TypeError("card must be a dictionary.")

    report = audit_report or audit_model_card(
        card, reference_date=reference_date, policy=policy
    )
    eu_category = classify_eu_ai_act_risk(card)
    norm_domains = set(_extract_primary_domains_normalized(card))
    prohibited_hits = sorted(norm_domains & EU_PROHIBITED_DOMAINS)

    checks: list[ControlCheckResult] = []

    # 1. EU AI Act Art. 5 — Prohibited AI Practices
    if prohibited_hits:
        checks.append(
            ControlCheckResult(
                framework="EU_AI_ACT",
                control_id="EU-AI-ACT-ART-5",
                title="Prohibited AI Practices",
                status="fail",
                severity="error",
                evidence_fields=("intended_use.primary_domains",),
                finding_codes=("EU_PROHIBITED_USE_DETECTED",),
                rationale=(
                    f"Prohibited domain(s) declared in primary_domains: {prohibited_hits}."
                ),
            )
        )
    else:
        checks.append(
            ControlCheckResult(
                framework="EU_AI_ACT",
                control_id="EU-AI-ACT-ART-5",
                title="Prohibited AI Practices",
                status="pass",
                severity="info",
                evidence_fields=("intended_use.primary_domains",),
                finding_codes=(),
                rationale="No prohibited EU AI Act Art. 5 domains detected in primary_domains.",
            )
        )

    # 2. EU AI Act Art. 9 — Risk Management System
    art9_err_codes = _matching_codes(
        report,
        {
            "INVALID_RISK_TIER",
            "MISSING_REVIEW_METADATA",
            "INVALID_REVIEW_EXPIRES_AT",
            "REVIEW_EXPIRED",
            "REVIEW_CADENCE_EXCEEDED",
            "EXPIRY_NOT_AFTER_REVIEW",
        },
    )
    art9_warn_codes = _matching_codes(report, {"REVIEW_EXPIRING_SOON"})
    if art9_err_codes:
        checks.append(
            ControlCheckResult(
                framework="EU_AI_ACT",
                control_id="EU-AI-ACT-ART-9",
                title="Risk Management System",
                status="fail",
                severity="error",
                evidence_fields=("risk_tier", "review"),
                finding_codes=art9_err_codes,
                rationale="Risk classification or continuous review lifecycle requirements failed.",
            )
        )
    elif art9_warn_codes:
        checks.append(
            ControlCheckResult(
                framework="EU_AI_ACT",
                control_id="EU-AI-ACT-ART-9",
                title="Risk Management System",
                status="warning",
                severity="warning",
                evidence_fields=("risk_tier", "review"),
                finding_codes=art9_warn_codes,
                rationale="Risk management review is approaching expiry and requires renewal.",
            )
        )
    else:
        checks.append(
            ControlCheckResult(
                framework="EU_AI_ACT",
                control_id="EU-AI-ACT-ART-9",
                title="Risk Management System",
                status="pass",
                severity="info",
                evidence_fields=("risk_tier", "review"),
                finding_codes=(),
                rationale="Risk tier and review cadence satisfy continuous risk management rules.",
            )
        )

    # 3. EU AI Act Art. 11 — Technical Documentation
    art11_codes = _matching_codes(
        report,
        {
            "INVALID_MODEL_ID",
            "INVALID_VERSION",
            "MISSING_REGISTRY_URI",
            "INVALID_REGISTRY_URI",
            "MISSING_INTENDED_USE",
            "PRIMARY_DOMAINS_MISSING",
            "OUT_OF_SCOPE_USES_MISSING",
            "GEOGRAPHIC_REGIONS_MISSING",
        },
    )
    checks.append(
        ControlCheckResult(
            framework="EU_AI_ACT",
            control_id="EU-AI-ACT-ART-11",
            title="Technical Documentation",
            status="fail" if art11_codes else "pass",
            severity="error" if art11_codes else "info",
            evidence_fields=("model_id", "version", "registry_uri", "intended_use"),
            finding_codes=art11_codes,
            rationale=(
                "Technical registration or intended-use documentation is incomplete."
                if art11_codes
                else "Registration identifiers, registry URI, and intended-use scope are documented."
            ),
        )
    )

    # 4. EU AI Act Art. 14 — Human Oversight
    art14_codes = _matching_codes(
        report,
        {
            "MISSING_INTENDED_USE",
            "INVALID_AUTONOMY_LEVEL",
            "AUTONOMOUS_DISALLOWED_FOR_TIER",
            "INVALID_CONFIDENCE_THRESHOLD",
        },
    )
    intended = card.get("intended_use") if isinstance(card.get("intended_use"), dict) else {}
    autonomy = str(intended.get("max_autonomy_level", "")).strip().lower()
    if not art14_codes and eu_category in {"high", "unacceptable"} and autonomy == "autonomous":
        art14_codes = ("EU_HIGH_RISK_AUTONOMOUS_DISALLOWED",)

    checks.append(
        ControlCheckResult(
            framework="EU_AI_ACT",
            control_id="EU-AI-ACT-ART-14",
            title="Human Oversight",
            status="fail" if art14_codes else "pass",
            severity="error" if art14_codes else "info",
            evidence_fields=(
                "intended_use.max_autonomy_level",
                "intended_use.min_confidence_threshold",
            ),
            finding_codes=art14_codes,
            rationale=(
                "Human oversight constraints violated for model risk category."
                if art14_codes
                else "Human oversight and autonomy bounds satisfy EU AI Act Art. 14."
            ),
        )
    )

    # 5. EU AI Act Art. 15 — Accuracy, Robustness & Cybersecurity
    art15_err = _matching_codes(
        report,
        {
            "MISSING_ARTIFACT_SHA256",
            "INVALID_ARTIFACT_SHA256",
            "INVALID_CONFIDENCE_THRESHOLD",
        },
    )
    art15_warn = _matching_codes(report, {"ARTIFACT_SHA256_RECOMMENDED"})
    if art15_err:
        checks.append(
            ControlCheckResult(
                framework="EU_AI_ACT",
                control_id="EU-AI-ACT-ART-15",
                title="Accuracy, Robustness & Cybersecurity",
                status="fail",
                severity="error",
                evidence_fields=("artifact_sha256", "intended_use.min_confidence_threshold"),
                finding_codes=art15_err,
                rationale="Artifact integrity digest or confidence threshold validation failed.",
            )
        )
    elif art15_warn:
        checks.append(
            ControlCheckResult(
                framework="EU_AI_ACT",
                control_id="EU-AI-ACT-ART-15",
                title="Accuracy, Robustness & Cybersecurity",
                status="warning",
                severity="warning",
                evidence_fields=("artifact_sha256",),
                finding_codes=art15_warn,
                rationale="Artifact SHA-256 digest is recommended to guarantee artifact integrity.",
            )
        )
    else:
        checks.append(
            ControlCheckResult(
                framework="EU_AI_ACT",
                control_id="EU-AI-ACT-ART-15",
                title="Accuracy, Robustness & Cybersecurity",
                status="pass",
                severity="info",
                evidence_fields=("artifact_sha256", "intended_use.min_confidence_threshold"),
                finding_codes=(),
                rationale="Cryptographic artifact digest and operational thresholds verified.",
            )
        )

    # 6. NIST AI RMF GOVERN 1.2 — Accountability & Separation of Duties
    gov_codes = _matching_codes(
        report,
        {
            "MISSING_OWNER",
            "MISSING_OWNER_NAME",
            "MISSING_OWNER_TEAM",
            "INVALID_OWNER_EMAIL",
            "MISSING_SIGNOFFS",
            "INVALID_SIGNOFF_ENTRY",
            "MISSING_SIGNOFF_REVIEWER",
            "MISSING_SIGNOFF_ROLE",
            "INVALID_SIGNOFF_EMAIL",
            "INVALID_SIGNOFF_DATE",
            "FUTURE_SIGNOFF_DATE",
            "INVALID_SIGNOFF_APPROVAL",
            "SIGNOFF_REJECTED",
            "INSUFFICIENT_SIGNOFFS",
            "MISSING_REQUIRED_SIGNOFF_ROLES",
            "SEPARATION_OF_DUTIES_VIOLATION",
        },
    )
    checks.append(
        ControlCheckResult(
            framework="NIST_AI_RMF",
            control_id="NIST-GOVERN-1.2",
            title="Accountability, Roles & Separation of Duties",
            status="fail" if gov_codes else "pass",
            severity="error" if gov_codes else "info",
            evidence_fields=("owner", "signoffs"),
            finding_codes=gov_codes,
            rationale=(
                "Ownership, reviewer role coverage, or separation-of-duties checks failed."
                if gov_codes
                else "Owner accountability and required multi-role signoffs verified."
            ),
        )
    )

    # 7. NIST AI RMF MAP 1.1 — Intended Purpose & Operational Context
    map_codes = _matching_codes(
        report,
        {
            "MISSING_INTENDED_USE",
            "PRIMARY_DOMAINS_MISSING",
            "PRIMARY_DOMAINS_INVALID_ITEM",
            "OUT_OF_SCOPE_USES_MISSING",
            "OUT_OF_SCOPE_USES_INVALID_ITEM",
            "GEOGRAPHIC_REGIONS_MISSING",
            "GEOGRAPHIC_REGIONS_INVALID_ITEM",
            "INTENDED_USE_CONFLICT",
        },
    )
    checks.append(
        ControlCheckResult(
            framework="NIST_AI_RMF",
            control_id="NIST-MAP-1.1",
            title="Intended Purpose & Context of Use",
            status="fail" if map_codes else "pass",
            severity="error" if map_codes else "info",
            evidence_fields=(
                "intended_use.primary_domains",
                "intended_use.out_of_scope_uses",
                "intended_use.geographic_regions",
            ),
            finding_codes=map_codes,
            rationale=(
                "Intended-use context is incomplete or contains contradictory scope definitions."
                if map_codes
                else "Intended domains, out-of-scope exclusions, and regions are consistent."
            ),
        )
    )

    # 8. NIST AI RMF MEASURE 2.5 — Verification & Evaluation Integrity
    measure_codes = _matching_codes(
        report,
        {
            "MISSING_ARTIFACT_SHA256",
            "INVALID_ARTIFACT_SHA256",
            "INVALID_CONFIDENCE_THRESHOLD",
            "DUPLICATE_REGISTRATION",
        },
    )
    eval_metrics = card.get("evaluation_metrics")
    if measure_codes:
        checks.append(
            ControlCheckResult(
                framework="NIST_AI_RMF",
                control_id="NIST-MEASURE-2.5",
                title="Verification & Artifact Reproducibility",
                status="fail",
                severity="error",
                evidence_fields=(
                    "artifact_sha256",
                    "intended_use.min_confidence_threshold",
                    "evaluation_metrics",
                ),
                finding_codes=measure_codes,
                rationale="Artifact reproducibility or threshold verification failed.",
            )
        )
    elif eval_metrics is not None and (not isinstance(eval_metrics, dict) or len(eval_metrics) == 0):
        checks.append(
            ControlCheckResult(
                framework="NIST_AI_RMF",
                control_id="NIST-MEASURE-2.5",
                title="Verification & Artifact Reproducibility",
                status="warning",
                severity="warning",
                evidence_fields=("evaluation_metrics",),
                finding_codes=("EMPTY_EVALUATION_METRICS",),
                rationale="evaluation_metrics was supplied as an empty or non-object value.",
            )
        )
    else:
        checks.append(
            ControlCheckResult(
                framework="NIST_AI_RMF",
                control_id="NIST-MEASURE-2.5",
                title="Verification & Artifact Reproducibility",
                status="pass",
                severity="info",
                evidence_fields=("artifact_sha256", "intended_use.min_confidence_threshold"),
                finding_codes=(),
                rationale="Artifact digest and operational verification bounds are valid.",
            )
        )

    # 9. NIST AI RMF MANAGE 4.1 — Post-Deployment Review & Lifecycle
    manage_err = _matching_codes(
        report,
        {
            "MISSING_REVIEW_METADATA",
            "INVALID_REGISTERED_AT",
            "INVALID_LAST_REVIEWED_AT",
            "INVALID_REVIEW_EXPIRES_AT",
            "REVIEW_BEFORE_REGISTRATION",
            "FUTURE_LAST_REVIEWED_AT",
            "EXPIRY_NOT_AFTER_REVIEW",
            "REVIEW_CADENCE_EXCEEDED",
            "REVIEW_EXPIRED",
        },
    )
    manage_warn = _matching_codes(report, {"REVIEW_EXPIRING_SOON"})
    if manage_err:
        checks.append(
            ControlCheckResult(
                framework="NIST_AI_RMF",
                control_id="NIST-MANAGE-4.1",
                title="Post-Deployment Monitoring & Review Cadence",
                status="fail",
                severity="error",
                evidence_fields=("review",),
                finding_codes=manage_err,
                rationale="Post-deployment review schedule or expiry governance failed.",
            )
        )
    elif manage_warn:
        checks.append(
            ControlCheckResult(
                framework="NIST_AI_RMF",
                control_id="NIST-MANAGE-4.1",
                title="Post-Deployment Monitoring & Review Cadence",
                status="warning",
                severity="warning",
                evidence_fields=("review",),
                finding_codes=manage_warn,
                rationale="Model card review is nearing expiry and needs scheduled recertification.",
            )
        )
    else:
        checks.append(
            ControlCheckResult(
                framework="NIST_AI_RMF",
                control_id="NIST-MANAGE-4.1",
                title="Post-Deployment Monitoring & Review Cadence",
                status="pass",
                severity="info",
                evidence_fields=("review",),
                finding_codes=(),
                rationale="Model card lifecycle timestamps and review cadence are current.",
            )
        )

    passed_cnt = sum(1 for c in checks if c.status == "pass")
    failed_cnt = sum(1 for c in checks if c.status == "fail")
    warning_cnt = sum(1 for c in checks if c.status == "warning")

    coverage: dict[str, dict[str, int]] = {}
    for fw in ("EU_AI_ACT", "NIST_AI_RMF"):
        fw_checks = [c for c in checks if c.framework == fw]
        coverage[fw] = {
            "total": len(fw_checks),
            "passed": sum(1 for c in fw_checks if c.status == "pass"),
            "failed": sum(1 for c in fw_checks if c.status == "fail"),
            "warning": sum(1 for c in fw_checks if c.status == "warning"),
        }

    return ControlMappingReport(
        model_id=report.model_id,
        version=report.version,
        risk_tier=report.risk_tier,
        reference_date=report.reference_date,
        eu_ai_act_risk_category=eu_category,
        overall_compliant=(failed_cnt == 0),
        controls_passed=passed_cnt,
        controls_failed=failed_cnt,
        controls_warning=warning_cnt,
        framework_coverage=coverage,
        checks=checks,
    )


def evaluate_staleness_alerts(
    card: dict[str, Any],
    *,
    reference_date: date | str | None = None,
    staleness_policy: StalenessPolicy | None = None,
) -> list[StalenessAlert]:
    """Generate automated staleness and expiry alerts for a single model card."""
    if not isinstance(card, dict):
        raise TypeError("card must be a dictionary.")

    ref_date = _resolve_reference_date(reference_date)
    pol = staleness_policy or StalenessPolicy()

    model_id = str(card.get("model_id") or "<missing>").strip() or "<missing>"
    version = str(card.get("version") or "<missing>").strip() or "<missing>"
    risk_tier = str(card.get("risk_tier") or "<unknown>").strip().lower() or "<unknown>"
    owner = card.get("owner") if isinstance(card.get("owner"), dict) else {}
    owner_email = str(owner.get("email") or "").strip().lower()

    alerts: list[StalenessAlert] = []
    review = card.get("review")
    expires_at = _parse_iso_date(review.get("review_expires_at")) if isinstance(review, dict) else None

    if expires_at is None:
        alerts.append(
            StalenessAlert(
                alert_id=f"{model_id}@{version}:missing_review_dates",
                model_id=model_id,
                version=version,
                risk_tier=risk_tier,
                alert_type="missing_review_dates",
                severity="critical",
                days_until_expiry=None,
                days_overdue=0,
                escalation_required=True,
                owner_email=owner_email,
                recommended_action="populate_review_schedule",
                message="Missing or invalid review.review_expires_at; expiry cannot be tracked.",
            )
        )
    else:
        days_left = (expires_at - ref_date).days
        if days_left < 0:
            overdue = -days_left
            escalate = overdue >= pol.escalate_overdue_after_days or risk_tier in {"high", "critical"}
            action = "suspend_deployment" if escalate else "immediate_recertification"
            alerts.append(
                StalenessAlert(
                    alert_id=f"{model_id}@{version}:review_expired",
                    model_id=model_id,
                    version=version,
                    risk_tier=risk_tier,
                    alert_type="review_expired",
                    severity="critical",
                    days_until_expiry=days_left,
                    days_overdue=overdue,
                    escalation_required=escalate,
                    owner_email=owner_email,
                    recommended_action=action,
                    message=(
                        f"Review expired {overdue} day(s) ago on {expires_at.isoformat()}."
                    ),
                )
            )
        elif days_left <= pol.critical_expiry_days:
            alerts.append(
                StalenessAlert(
                    alert_id=f"{model_id}@{version}:review_expiring_critical",
                    model_id=model_id,
                    version=version,
                    risk_tier=risk_tier,
                    alert_type="review_expiring_critical",
                    severity="critical",
                    days_until_expiry=days_left,
                    days_overdue=0,
                    escalation_required=(risk_tier in {"high", "critical"}),
                    owner_email=owner_email,
                    recommended_action="immediate_recertification",
                    message=(
                        f"Review expires in {days_left} day(s) on {expires_at.isoformat()} "
                        f"(within {pol.critical_expiry_days}-day critical window)."
                    ),
                )
            )
        elif days_left <= pol.warning_expiry_days:
            alerts.append(
                StalenessAlert(
                    alert_id=f"{model_id}@{version}:review_expiring_warning",
                    model_id=model_id,
                    version=version,
                    risk_tier=risk_tier,
                    alert_type="review_expiring_warning",
                    severity="warning",
                    days_until_expiry=days_left,
                    days_overdue=0,
                    escalation_required=False,
                    owner_email=owner_email,
                    recommended_action="schedule_review",
                    message=(
                        f"Review expires in {days_left} day(s) on {expires_at.isoformat()} "
                        f"(within {pol.warning_expiry_days}-day warning window)."
                    ),
                )
            )
        elif days_left <= pol.notice_expiry_days:
            alerts.append(
                StalenessAlert(
                    alert_id=f"{model_id}@{version}:review_expiring_notice",
                    model_id=model_id,
                    version=version,
                    risk_tier=risk_tier,
                    alert_type="review_expiring_notice",
                    severity="notice",
                    days_until_expiry=days_left,
                    days_overdue=0,
                    escalation_required=False,
                    owner_email=owner_email,
                    recommended_action="plan_review",
                    message=(
                        f"Review expires in {days_left} day(s) on {expires_at.isoformat()} "
                        f"(within {pol.notice_expiry_days}-day notice window)."
                    ),
                )
            )

    # Check signoff staleness against tier max signoff age
    max_signoff_age = pol.max_signoff_age_days_by_tier.get(risk_tier)
    signoffs = card.get("signoffs")
    if max_signoff_age is not None and isinstance(signoffs, list):
        oldest_stale_age = 0
        stale_roles: list[str] = []
        for entry in signoffs:
            if not isinstance(entry, dict) or entry.get("approved") is not True:
                continue
            signed_at = _parse_iso_date(entry.get("signed_at"))
            if signed_at is None:
                continue
            age_days = (ref_date - signed_at).days
            if age_days > max_signoff_age:
                oldest_stale_age = max(oldest_stale_age, age_days)
                role = str(entry.get("role") or "unknown").strip().lower()
                if role not in stale_roles:
                    stale_roles.append(role)
        if stale_roles:
            stale_roles.sort()
            overdue_signoff = oldest_stale_age - max_signoff_age
            alerts.append(
                StalenessAlert(
                    alert_id=f"{model_id}@{version}:stale_signoff",
                    model_id=model_id,
                    version=version,
                    risk_tier=risk_tier,
                    alert_type="stale_signoff",
                    severity="warning" if risk_tier not in {"high", "critical"} else "critical",
                    days_until_expiry=(expires_at - ref_date).days if expires_at else None,
                    days_overdue=overdue_signoff,
                    escalation_required=(risk_tier in {"high", "critical"}),
                    owner_email=owner_email,
                    recommended_action="renew_signoff",
                    message=(
                        f"Approved signoff(s) for role(s) {stale_roles} exceed max age of "
                        f"{max_signoff_age} days (oldest: {oldest_stale_age} days)."
                    ),
                )
            )

    return alerts


def generate_staleness_digest(
    cards: list[dict[str, Any]],
    *,
    reference_date: date | str | None = None,
    staleness_policy: StalenessPolicy | None = None,
) -> StalenessDigest:
    """Scan a batch of model cards and produce a prioritized staleness digest."""
    if not isinstance(cards, list):
        raise TypeError("cards must be a list of dictionaries.")

    ref_date = _resolve_reference_date(reference_date)
    pol = staleness_policy or StalenessPolicy()

    all_alerts: list[StalenessAlert] = []
    for card in cards:
        all_alerts.extend(
            evaluate_staleness_alerts(
                card, reference_date=ref_date, staleness_policy=pol
            )
        )

    all_alerts.sort(
        key=lambda a: (
            _SEVERITY_RANK.get(a.severity, 99),
            a.days_until_expiry if a.days_until_expiry is not None else -999999,
            a.model_id,
            a.version,
            a.alert_type,
        )
    )

    return StalenessDigest(
        reference_date=ref_date.isoformat(),
        total_cards_scanned=len(cards),
        total_alerts=len(all_alerts),
        critical_alerts=sum(1 for a in all_alerts if a.severity == "critical"),
        warning_alerts=sum(1 for a in all_alerts if a.severity == "warning"),
        notice_alerts=sum(1 for a in all_alerts if a.severity == "notice"),
        escalations_required=sum(1 for a in all_alerts if a.escalation_required),
        alerts=all_alerts,
    )


def _normalize_signing_key(signing_key: str | bytes) -> bytes:
    if isinstance(signing_key, str):
        key_bytes = signing_key.encode("utf-8")
    elif isinstance(signing_key, (bytes, bytearray)):
        key_bytes = bytes(signing_key)
    else:
        raise TypeError("signing_key must be str or bytes.")
    if not key_bytes:
        raise ValueError("signing_key must be non-empty.")
    return key_bytes


def build_signed_attestation(
    card: dict[str, Any],
    *,
    signing_key: str | bytes,
    issuer: str = "urn:mca:issuer:model-card-auditor",
    key_id: str = "default",
    reference_date: date | str | None = None,
    policy: AuditPolicy | None = None,
    staleness_policy: StalenessPolicy | None = None,
) -> dict[str, Any]:
    """Build a deterministic, HMAC-SHA256-signed JSON-LD compliance attestation."""
    if not isinstance(card, dict):
        raise TypeError("card must be a dictionary.")
    key_bytes = _normalize_signing_key(signing_key)
    ref_date = _resolve_reference_date(reference_date)

    audit_report = audit_model_card(card, reference_date=ref_date, policy=policy)
    control_report = evaluate_regulatory_controls(
        card, audit_report=audit_report, reference_date=ref_date, policy=policy
    )
    alerts = evaluate_staleness_alerts(
        card, reference_date=ref_date, staleness_policy=staleness_policy
    )

    review = card.get("review") if isinstance(card.get("review"), dict) else {}
    expires_at = _parse_iso_date(review.get("review_expires_at"))
    valid_until = expires_at.isoformat() if expires_at is not None else ref_date.isoformat()

    card_digest = hashlib.sha256(_canonical_json_bytes(card)).hexdigest()
    attestation_seed = f"{audit_report.model_id}:{audit_report.version}:{ref_date.isoformat()}:{card_digest}"
    attestation_id = f"urn:mca:attestation:{hashlib.sha256(attestation_seed.encode('utf-8')).hexdigest()[:16]}"

    unsigned_doc: dict[str, Any] = {
        "@context": [
            "https://www.w3.org/ns/credentials/v2",
            "https://schema.org",
            {"mca": "https://model-card-auditor.local/ns/v1#"},
        ],
        "id": attestation_id,
        "type": ["VerifiableCredential", "ModelCardComplianceAttestation"],
        "issuer": issuer,
        "validFrom": ref_date.isoformat(),
        "validUntil": valid_until,
        "credentialSubject": {
            "id": f"urn:mca:model:{audit_report.model_id}@{audit_report.version}",
            "modelId": audit_report.model_id,
            "version": audit_report.version,
            "riskTier": audit_report.risk_tier,
            "registryUri": card.get("registry_uri"),
            "artifactSha256": card.get("artifact_sha256"),
            "cardDigestSha256": card_digest,
            "auditStatus": audit_report.status,
            "passed": audit_report.passed,
            "complianceScore": audit_report.compliance_score,
            "errorCount": sum(1 for f in audit_report.findings if f.severity == "error"),
            "warningCount": sum(1 for f in audit_report.findings if f.severity == "warning"),
            "euAiActRiskCategory": control_report.eu_ai_act_risk_category,
            "regulatoryCompliant": control_report.overall_compliant,
            "frameworkCoverage": control_report.framework_coverage,
            "activeAlertsCount": len(alerts),
            "criticalAlertsCount": sum(1 for a in alerts if a.severity == "critical"),
            "controlResults": [
                {
                    "framework": c.framework,
                    "controlId": c.control_id,
                    "status": c.status,
                }
                for c in control_report.checks
            ],
        },
    }

    canonical_payload = _canonical_json_bytes(unsigned_doc)
    payload_sha256 = hashlib.sha256(canonical_payload).hexdigest()
    signature_hex = hmac.new(key_bytes, canonical_payload, hashlib.sha256).hexdigest()

    signed_doc = dict(unsigned_doc)
    signed_doc["proof"] = {
        "type": "HmacSha256Signature2026",
        "created": f"{ref_date.isoformat()}T00:00:00Z",
        "verificationMethod": f"{issuer}#key-{key_id}",
        "proofPurpose": "assertionMethod",
        "canonicalPayloadSha256": payload_sha256,
        "signatureHex": signature_hex,
    }
    return signed_doc


def verify_signed_attestation(
    attestation: dict[str, Any],
    *,
    signing_key: str | bytes,
) -> tuple[bool, str]:
    """Verify integrity and HMAC-SHA256 signature of a JSON-LD compliance attestation."""
    if not isinstance(attestation, dict):
        return False, "attestation_not_object"
    try:
        key_bytes = _normalize_signing_key(signing_key)
    except (TypeError, ValueError) as exc:
        return False, f"invalid_signing_key:{exc}"

    proof = attestation.get("proof")
    if not isinstance(proof, dict):
        return False, "missing_proof"

    claimed_sha = proof.get("canonicalPayloadSha256")
    claimed_sig = proof.get("signatureHex")
    if not isinstance(claimed_sha, str) or not isinstance(claimed_sig, str):
        return False, "malformed_proof"

    unsigned_doc = {k: v for k, v in attestation.items() if k != "proof"}
    canonical_payload = _canonical_json_bytes(unsigned_doc)
    computed_sha = hashlib.sha256(canonical_payload).hexdigest()
    if not hmac.compare_digest(computed_sha, claimed_sha):
        return False, "payload_digest_mismatch"

    expected_sig = hmac.new(key_bytes, canonical_payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_sig, claimed_sig):
        return False, "signature_mismatch"

    return True, "valid"


def _synthetic_benchmark_cards(count: int, ref_date: date) -> list[dict[str, Any]]:
    tiers = ("low", "medium", "high", "critical")
    domains = (
        "customer-support",
        "recommendation-ranking",
        "payment-fraud-detection",
        "credit-underwriting",
    )
    cards: list[dict[str, Any]] = []
    for idx in range(count):
        tier = tiers[idx % len(tiers)]
        domain = domains[idx % len(domains)]
        # Mix fresh, expiring-soon, and expired cards deterministically
        expiry_offset = (idx % 90) - 10
        last_reviewed = ref_date - timedelta(days=30)
        registered = ref_date - timedelta(days=60)
        expires = ref_date + timedelta(days=expiry_offset)
        signoffs = [
            {
                "reviewer": f"Owner {idx}",
                "role": "model_owner",
                "email": f"owner{idx}@example.com",
                "approved": True,
                "signed_at": last_reviewed.isoformat(),
            }
        ]
        if tier in {"high", "critical"}:
            signoffs.append(
                {
                    "reviewer": f"Risk {idx}",
                    "role": "risk_officer",
                    "email": f"risk{idx}@example.com",
                    "approved": True,
                    "signed_at": last_reviewed.isoformat(),
                }
            )
        if tier == "critical":
            signoffs.append(
                {
                    "reviewer": f"Sec {idx}",
                    "role": "security_reviewer",
                    "email": f"sec{idx}@example.com",
                    "approved": True,
                    "signed_at": last_reviewed.isoformat(),
                }
            )

        cards.append(
            {
                "model_id": f"bench-model-{idx:04d}",
                "version": f"1.{idx % 10}.0",
                "risk_tier": tier,
                "registry_uri": f"s3://bench-registry/bench-model-{idx:04d}/1.{idx % 10}.0",
                "artifact_sha256": f"{idx:064x}",
                "intended_use": {
                    "primary_domains": [domain],
                    "out_of_scope_uses": ["biometric-identification"],
                    "geographic_regions": ["US", "EU"],
                    "max_autonomy_level": "human_in_the_loop",
                    "min_confidence_threshold": 0.8,
                },
                "owner": {
                    "name": f"Owner {idx}",
                    "email": f"owner{idx}@example.com",
                    "team": "ML Governance",
                },
                "signoffs": signoffs,
                "review": {
                    "registered_at": registered.isoformat(),
                    "last_reviewed_at": last_reviewed.isoformat(),
                    "review_expires_at": expires.isoformat(),
                },
            }
        )
    return cards


def run_benchmark(
    card_count: int = 100,
    *,
    reference_date: date | str = "2026-06-01",
    signing_key: str = "bench-deterministic-key-v1",
) -> dict[str, Any]:
    """Run a deterministic scale/stress benchmark across audit, controls, alerts, and signing."""
    if card_count <= 0:
        raise ValueError("card_count must be positive.")

    ref_date = _resolve_reference_date(reference_date)
    cards = _synthetic_benchmark_cards(card_count, ref_date)

    t0 = time.perf_counter()
    summary = audit_registry(cards, reference_date=ref_date)
    t1 = time.perf_counter()

    control_reports = [
        evaluate_regulatory_controls(card, audit_report=rep, reference_date=ref_date)
        for card, rep in zip(cards, summary.reports)
    ]
    t2 = time.perf_counter()

    digest = generate_staleness_digest(cards, reference_date=ref_date)
    t3 = time.perf_counter()

    verified_count = 0
    sample_attestations = min(25, card_count)
    for card in cards[:sample_attestations]:
        att = build_signed_attestation(
            card, signing_key=signing_key, reference_date=ref_date
        )
        ok, _ = verify_signed_attestation(att, signing_key=signing_key)
        if ok:
            verified_count += 1
    t4 = time.perf_counter()

    total_ms = (t4 - t0) * 1000.0
    return {
        "benchmark": "model-card-auditor",
        "reference_date": ref_date.isoformat(),
        "card_count": card_count,
        "attestations_signed_and_verified": verified_count,
        "timings_ms": {
            "registry_audit_ms": round((t1 - t0) * 1000.0, 3),
            "control_mapping_ms": round((t2 - t1) * 1000.0, 3),
            "staleness_digest_ms": round((t3 - t2) * 1000.0, 3),
            "attestation_sign_verify_ms": round((t4 - t3) * 1000.0, 3),
            "total_ms": round(total_ms, 3),
        },
        "throughput_cards_per_sec": round(card_count / max(t4 - t0, 1e-6), 1),
        "receipts": {
            "passed_cards": summary.passed_cards,
            "failed_cards": summary.failed_cards,
            "eu_high_risk_cards": sum(
                1 for r in control_reports if r.eu_ai_act_risk_category == "high"
            ),
            "regulatory_compliant_cards": sum(
                1 for r in control_reports if r.overall_compliant
            ),
            "total_alerts": digest.total_alerts,
            "critical_alerts": digest.critical_alerts,
            "escalations_required": digest.escalations_required,
        },
    }
