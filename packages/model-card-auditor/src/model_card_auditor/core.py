"""Core validation engine for model card registrations, intended-use bounds,
owner signoffs, and review expiry dates.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime
import json
import re
from typing import Any
from urllib.parse import urlparse

VALID_RISK_TIERS = frozenset({"low", "medium", "high", "critical"})
VALID_AUTONOMY_LEVELS = frozenset(
    {"advisory", "human_in_the_loop", "human_on_the_loop", "autonomous"}
)
VALID_URI_SCHEMES = frozenset({"https", "http", "s3", "gs", "az", "mlflow", "registry"})

_MODEL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,63}$")
_SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class AuditFinding:
    """Single validation issue or advisory raised during an audit."""

    code: str
    severity: str  # "error" | "warning" | "info"
    field_path: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AuditPolicy:
    """Configurable governance policy applied when auditing model cards."""

    expiry_warning_days: int = 30
    max_cadence_days_by_tier: dict[str, int] = field(
        default_factory=lambda: {
            "low": 730,
            "medium": 365,
            "high": 180,
            "critical": 90,
        }
    )
    min_signoffs_by_tier: dict[str, int] = field(
        default_factory=lambda: {
            "low": 1,
            "medium": 1,
            "high": 2,
            "critical": 2,
        }
    )
    required_roles_by_tier: dict[str, tuple[str, ...]] = field(
        default_factory=lambda: {
            "low": ("model_owner",),
            "medium": ("model_owner",),
            "high": ("model_owner", "risk_officer"),
            "critical": ("model_owner", "risk_officer", "security_reviewer"),
        }
    )
    require_artifact_hash_tiers: frozenset[str] = frozenset({"high", "critical"})
    disallow_autonomous_tiers: frozenset[str] = frozenset({"high", "critical"})
    enforce_separation_of_duties_tiers: frozenset[str] = frozenset({"high", "critical"})


@dataclass(frozen=True)
class AuditReport:
    """Deterministic audit result for a single model card."""

    model_id: str
    version: str
    risk_tier: str
    status: str  # "pass" | "pass_with_warnings" | "fail"
    passed: bool
    compliance_score: int
    days_until_expiry: int | None
    reference_date: str
    findings: list[AuditFinding]

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "version": self.version,
            "risk_tier": self.risk_tier,
            "status": self.status,
            "passed": self.passed,
            "compliance_score": self.compliance_score,
            "days_until_expiry": self.days_until_expiry,
            "reference_date": self.reference_date,
            "error_count": sum(1 for f in self.findings if f.severity == "error"),
            "warning_count": sum(1 for f in self.findings if f.severity == "warning"),
            "findings": [f.to_dict() for f in self.findings],
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=False)


@dataclass(frozen=True)
class RegistryAuditSummary:
    """Batch audit summary across multiple model cards."""

    reference_date: str
    total_cards: int
    passed_cards: int
    failed_cards: int
    warning_cards: int
    duplicate_registrations: list[str]
    reports: list[AuditReport]

    def to_dict(self) -> dict[str, Any]:
        return {
            "reference_date": self.reference_date,
            "total_cards": self.total_cards,
            "passed_cards": self.passed_cards,
            "failed_cards": self.failed_cards,
            "warning_cards": self.warning_cards,
            "duplicate_registrations": list(self.duplicate_registrations),
            "reports": [r.to_dict() for r in self.reports],
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=False)


def _parse_iso_date(value: Any) -> date | None:
    """Parse an ISO-8601 date or datetime string into a date object."""
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    raw = value.strip()
    if len(raw) == 10:
        try:
            return date.fromisoformat(raw)
        except ValueError:
            return None
    # Support full ISO timestamps including trailing 'Z'
    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        return datetime.fromisoformat(normalized).date()
    except ValueError:
        return None


def _resolve_reference_date(reference_date: date | str | None) -> date:
    if reference_date is None:
        return date.today()
    parsed = _parse_iso_date(reference_date)
    if parsed is None:
        raise ValueError(f"Invalid reference_date: {reference_date!r}. Expected YYYY-MM-DD.")
    return parsed


def _normalize_term(term: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", term.lower()).strip()


def _validate_non_empty_str_list(
    value: Any,
    field_path: str,
    code_prefix: str,
    findings: list[AuditFinding],
) -> list[str]:
    if not isinstance(value, list) or len(value) == 0:
        findings.append(
            AuditFinding(
                code=f"{code_prefix}_MISSING",
                severity="error",
                field_path=field_path,
                message=f"{field_path} must be a non-empty list of strings.",
            )
        )
        return []
    cleaned: list[str] = []
    for idx, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            findings.append(
                AuditFinding(
                    code=f"{code_prefix}_INVALID_ITEM",
                    severity="error",
                    field_path=f"{field_path}[{idx}]",
                    message=f"Item at {field_path}[{idx}] must be a non-empty string.",
                )
            )
        else:
            cleaned.append(item.strip())
    return cleaned


def _validate_registration(
    card: dict[str, Any],
    policy: AuditPolicy,
    findings: list[AuditFinding],
) -> tuple[str, str, str]:
    raw_id = card.get("model_id")
    model_id = raw_id.strip() if isinstance(raw_id, str) else ""
    if not model_id or not _MODEL_ID_RE.match(model_id):
        findings.append(
            AuditFinding(
                code="INVALID_MODEL_ID",
                severity="error",
                field_path="model_id",
                message=(
                    "model_id must be 2-64 lowercase alphanumeric characters "
                    "(may contain '.', '_', '-')."
                ),
            )
        )

    raw_version = card.get("version")
    version = raw_version.strip() if isinstance(raw_version, str) else ""
    if not version or not _SEMVER_RE.match(version):
        findings.append(
            AuditFinding(
                code="INVALID_VERSION",
                severity="error",
                field_path="version",
                message="version must follow semantic versioning (e.g., '1.2.0').",
            )
        )

    raw_tier = card.get("risk_tier")
    risk_tier = raw_tier.strip().lower() if isinstance(raw_tier, str) else ""
    if risk_tier not in VALID_RISK_TIERS:
        findings.append(
            AuditFinding(
                code="INVALID_RISK_TIER",
                severity="error",
                field_path="risk_tier",
                message=f"risk_tier must be one of {sorted(VALID_RISK_TIERS)}.",
            )
        )

    raw_uri = card.get("registry_uri")
    if not isinstance(raw_uri, str) or not raw_uri.strip():
        findings.append(
            AuditFinding(
                code="MISSING_REGISTRY_URI",
                severity="error",
                field_path="registry_uri",
                message="registry_uri is required.",
            )
        )
    else:
        parsed = urlparse(raw_uri.strip())
        if parsed.scheme.lower() not in VALID_URI_SCHEMES or not (parsed.netloc or parsed.path.strip("/")):
            findings.append(
                AuditFinding(
                    code="INVALID_REGISTRY_URI",
                    severity="error",
                    field_path="registry_uri",
                    message=(
                        f"registry_uri must use a supported scheme {sorted(VALID_URI_SCHEMES)} "
                        "with a non-empty location."
                    ),
                )
            )

    raw_hash = card.get("artifact_sha256")
    if raw_hash is None or (isinstance(raw_hash, str) and not raw_hash.strip()):
        if risk_tier in policy.require_artifact_hash_tiers:
            findings.append(
                AuditFinding(
                    code="MISSING_ARTIFACT_SHA256",
                    severity="error",
                    field_path="artifact_sha256",
                    message=f"artifact_sha256 is required for risk_tier='{risk_tier}'.",
                )
            )
        else:
            findings.append(
                AuditFinding(
                    code="ARTIFACT_SHA256_RECOMMENDED",
                    severity="warning",
                    field_path="artifact_sha256",
                    message="artifact_sha256 is recommended for reproducible artifact verification.",
                )
            )
    elif not isinstance(raw_hash, str) or not _SHA256_RE.match(raw_hash.strip()):
        findings.append(
            AuditFinding(
                code="INVALID_ARTIFACT_SHA256",
                severity="error",
                field_path="artifact_sha256",
                message="artifact_sha256 must be a 64-character lowercase hexadecimal SHA-256 digest.",
            )
        )

    return model_id or "<missing>", version or "<missing>", risk_tier or "<unknown>"


def _validate_intended_use(
    card: dict[str, Any],
    risk_tier: str,
    policy: AuditPolicy,
    findings: list[AuditFinding],
) -> None:
    intended = card.get("intended_use")
    if not isinstance(intended, dict):
        findings.append(
            AuditFinding(
                code="MISSING_INTENDED_USE",
                severity="error",
                field_path="intended_use",
                message="intended_use must be an object specifying scope and operational bounds.",
            )
        )
        return

    primary_domains = _validate_non_empty_str_list(
        intended.get("primary_domains"),
        "intended_use.primary_domains",
        "PRIMARY_DOMAINS",
        findings,
    )
    out_of_scope = _validate_non_empty_str_list(
        intended.get("out_of_scope_uses"),
        "intended_use.out_of_scope_uses",
        "OUT_OF_SCOPE_USES",
        findings,
    )
    _validate_non_empty_str_list(
        intended.get("geographic_regions"),
        "intended_use.geographic_regions",
        "GEOGRAPHIC_REGIONS",
        findings,
    )

    # Detect contradictions between primary_domains and out_of_scope_uses
    primary_norm = {_normalize_term(d): d for d in primary_domains if _normalize_term(d)}
    for blocked in out_of_scope:
        norm_blocked = _normalize_term(blocked)
        if norm_blocked in primary_norm:
            findings.append(
                AuditFinding(
                    code="INTENDED_USE_CONFLICT",
                    severity="error",
                    field_path="intended_use",
                    message=(
                        f"Scope contradiction: '{primary_norm[norm_blocked]}' appears in both "
                        "primary_domains and out_of_scope_uses."
                    ),
                )
            )

    raw_autonomy = intended.get("max_autonomy_level")
    autonomy = raw_autonomy.strip().lower() if isinstance(raw_autonomy, str) else ""
    if autonomy not in VALID_AUTONOMY_LEVELS:
        findings.append(
            AuditFinding(
                code="INVALID_AUTONOMY_LEVEL",
                severity="error",
                field_path="intended_use.max_autonomy_level",
                message=(
                    f"max_autonomy_level must be one of {sorted(VALID_AUTONOMY_LEVELS)}."
                ),
            )
        )
    elif autonomy == "autonomous" and risk_tier in policy.disallow_autonomous_tiers:
        findings.append(
            AuditFinding(
                code="AUTONOMOUS_DISALLOWED_FOR_TIER",
                severity="error",
                field_path="intended_use.max_autonomy_level",
                message=(
                    f"max_autonomy_level='autonomous' is prohibited for risk_tier='{risk_tier}'."
                ),
            )
        )

    if "min_confidence_threshold" in intended and intended["min_confidence_threshold"] is not None:
        thresh = intended["min_confidence_threshold"]
        if isinstance(thresh, bool) or not isinstance(thresh, (int, float)) or not (0.0 <= float(thresh) <= 1.0):
            findings.append(
                AuditFinding(
                    code="INVALID_CONFIDENCE_THRESHOLD",
                    severity="error",
                    field_path="intended_use.min_confidence_threshold",
                    message="min_confidence_threshold must be a number between 0.0 and 1.0.",
                )
            )


def _validate_owner_and_signoffs(
    card: dict[str, Any],
    risk_tier: str,
    ref_date: date,
    policy: AuditPolicy,
    findings: list[AuditFinding],
) -> None:
    owner = card.get("owner")
    owner_email = ""
    if not isinstance(owner, dict):
        findings.append(
            AuditFinding(
                code="MISSING_OWNER",
                severity="error",
                field_path="owner",
                message="owner must be an object with name, email, and team.",
            )
        )
    else:
        for req_key in ("name", "team"):
            val = owner.get(req_key)
            if not isinstance(val, str) or not val.strip():
                findings.append(
                    AuditFinding(
                        code=f"MISSING_OWNER_{req_key.upper()}",
                        severity="error",
                        field_path=f"owner.{req_key}",
                        message=f"owner.{req_key} must be a non-empty string.",
                    )
                )
        raw_email = owner.get("email")
        if not isinstance(raw_email, str) or not _EMAIL_RE.match(raw_email.strip()):
            findings.append(
                AuditFinding(
                    code="INVALID_OWNER_EMAIL",
                    severity="error",
                    field_path="owner.email",
                    message="owner.email must be a valid email address.",
                )
            )
        else:
            owner_email = raw_email.strip().lower()

    signoffs = card.get("signoffs")
    if not isinstance(signoffs, list) or len(signoffs) == 0:
        findings.append(
            AuditFinding(
                code="MISSING_SIGNOFFS",
                severity="error",
                field_path="signoffs",
                message="At least one signoff record is required.",
            )
        )
        return

    approved_emails: set[str] = set()
    approved_roles: set[str] = set()

    for idx, entry in enumerate(signoffs):
        prefix = f"signoffs[{idx}]"
        if not isinstance(entry, dict):
            findings.append(
                AuditFinding(
                    code="INVALID_SIGNOFF_ENTRY",
                    severity="error",
                    field_path=prefix,
                    message=f"{prefix} must be an object.",
                )
            )
            continue

        reviewer = entry.get("reviewer")
        if not isinstance(reviewer, str) or not reviewer.strip():
            findings.append(
                AuditFinding(
                    code="MISSING_SIGNOFF_REVIEWER",
                    severity="error",
                    field_path=f"{prefix}.reviewer",
                    message=f"{prefix}.reviewer must be a non-empty string.",
                )
            )

        role_raw = entry.get("role")
        role = role_raw.strip().lower() if isinstance(role_raw, str) else ""
        if not role:
            findings.append(
                AuditFinding(
                    code="MISSING_SIGNOFF_ROLE",
                    severity="error",
                    field_path=f"{prefix}.role",
                    message=f"{prefix}.role must be a non-empty string.",
                )
            )

        email_raw = entry.get("email")
        email = email_raw.strip().lower() if isinstance(email_raw, str) else ""
        if not _EMAIL_RE.match(email):
            findings.append(
                AuditFinding(
                    code="INVALID_SIGNOFF_EMAIL",
                    severity="error",
                    field_path=f"{prefix}.email",
                    message=f"{prefix}.email must be a valid email address.",
                )
            )

        signed_at = _parse_iso_date(entry.get("signed_at"))
        if signed_at is None:
            findings.append(
                AuditFinding(
                    code="INVALID_SIGNOFF_DATE",
                    severity="error",
                    field_path=f"{prefix}.signed_at",
                    message=f"{prefix}.signed_at must be a valid ISO-8601 date.",
                )
            )
        elif signed_at > ref_date:
            findings.append(
                AuditFinding(
                    code="FUTURE_SIGNOFF_DATE",
                    severity="error",
                    field_path=f"{prefix}.signed_at",
                    message=(
                        f"{prefix}.signed_at ({signed_at.isoformat()}) cannot be after "
                        f"reference_date ({ref_date.isoformat()})."
                    ),
                )
            )

        approved = entry.get("approved")
        if not isinstance(approved, bool):
            findings.append(
                AuditFinding(
                    code="INVALID_SIGNOFF_APPROVAL",
                    severity="error",
                    field_path=f"{prefix}.approved",
                    message=f"{prefix}.approved must be a boolean.",
                )
            )
        elif not approved:
            findings.append(
                AuditFinding(
                    code="SIGNOFF_REJECTED",
                    severity="error",
                    field_path=f"{prefix}.approved",
                    message=f"Signoff by '{reviewer or email or prefix}' was rejected (approved=false).",
                )
            )
        else:
            if email:
                approved_emails.add(email)
            if role:
                approved_roles.add(role)

    min_signoffs = policy.min_signoffs_by_tier.get(risk_tier, 1)
    if len(approved_emails) < min_signoffs:
        findings.append(
            AuditFinding(
                code="INSUFFICIENT_SIGNOFFS",
                severity="error",
                field_path="signoffs",
                message=(
                    f"risk_tier='{risk_tier}' requires at least {min_signoffs} distinct "
                    f"approved signoffs; found {len(approved_emails)}."
                ),
            )
        )

    required_roles = policy.required_roles_by_tier.get(risk_tier, ())
    missing_roles = [r for r in required_roles if r not in approved_roles]
    if missing_roles:
        findings.append(
            AuditFinding(
                code="MISSING_REQUIRED_SIGNOFF_ROLES",
                severity="error",
                field_path="signoffs",
                message=(
                    f"risk_tier='{risk_tier}' is missing approved signoffs for required "
                    f"roles: {missing_roles}."
                ),
            )
        )

    if (
        risk_tier in policy.enforce_separation_of_duties_tiers
        and owner_email
        and approved_emails
        and approved_emails == {owner_email}
    ):
        findings.append(
            AuditFinding(
                code="SEPARATION_OF_DUTIES_VIOLATION",
                severity="error",
                field_path="signoffs",
                message=(
                    f"Model owner '{owner_email}' cannot be the sole approver for "
                    f"risk_tier='{risk_tier}'."
                ),
            )
        )


def _validate_review_dates(
    card: dict[str, Any],
    risk_tier: str,
    ref_date: date,
    policy: AuditPolicy,
    findings: list[AuditFinding],
) -> int | None:
    review = card.get("review")
    if not isinstance(review, dict):
        findings.append(
            AuditFinding(
                code="MISSING_REVIEW_METADATA",
                severity="error",
                field_path="review",
                message="review object with registered_at, last_reviewed_at, and review_expires_at is required.",
            )
        )
        return None

    registered_at = _parse_iso_date(review.get("registered_at"))
    last_reviewed_at = _parse_iso_date(review.get("last_reviewed_at"))
    expires_at = _parse_iso_date(review.get("review_expires_at"))

    if registered_at is None:
        findings.append(
            AuditFinding(
                code="INVALID_REGISTERED_AT",
                severity="error",
                field_path="review.registered_at",
                message="review.registered_at must be a valid ISO-8601 date.",
            )
        )
    if last_reviewed_at is None:
        findings.append(
            AuditFinding(
                code="INVALID_LAST_REVIEWED_AT",
                severity="error",
                field_path="review.last_reviewed_at",
                message="review.last_reviewed_at must be a valid ISO-8601 date.",
            )
        )
    if expires_at is None:
        findings.append(
            AuditFinding(
                code="INVALID_REVIEW_EXPIRES_AT",
                severity="error",
                field_path="review.review_expires_at",
                message="review.review_expires_at must be a valid ISO-8601 date.",
            )
        )

    if registered_at and last_reviewed_at and last_reviewed_at < registered_at:
        findings.append(
            AuditFinding(
                code="REVIEW_BEFORE_REGISTRATION",
                severity="error",
                field_path="review.last_reviewed_at",
                message=(
                    f"review.last_reviewed_at ({last_reviewed_at.isoformat()}) precedes "
                    f"review.registered_at ({registered_at.isoformat()})."
                ),
            )
        )

    if last_reviewed_at and last_reviewed_at > ref_date:
        findings.append(
            AuditFinding(
                code="FUTURE_LAST_REVIEWED_AT",
                severity="error",
                field_path="review.last_reviewed_at",
                message=(
                    f"review.last_reviewed_at ({last_reviewed_at.isoformat()}) cannot be after "
                    f"reference_date ({ref_date.isoformat()})."
                ),
            )
        )

    days_until_expiry: int | None = None
    if expires_at is not None:
        days_until_expiry = (expires_at - ref_date).days
        if last_reviewed_at is not None and expires_at <= last_reviewed_at:
            findings.append(
                AuditFinding(
                    code="EXPIRY_NOT_AFTER_REVIEW",
                    severity="error",
                    field_path="review.review_expires_at",
                    message=(
                        f"review.review_expires_at ({expires_at.isoformat()}) must be after "
                        f"review.last_reviewed_at ({last_reviewed_at.isoformat()})."
                    ),
                )
            )
        elif last_reviewed_at is not None:
            max_cadence = policy.max_cadence_days_by_tier.get(risk_tier)
            cadence_days = (expires_at - last_reviewed_at).days
            if max_cadence is not None and cadence_days > max_cadence:
                findings.append(
                    AuditFinding(
                        code="REVIEW_CADENCE_EXCEEDED",
                        severity="error",
                        field_path="review.review_expires_at",
                        message=(
                            f"Review window of {cadence_days} days exceeds maximum allowed "
                            f"{max_cadence} days for risk_tier='{risk_tier}'."
                        ),
                    )
                )

        if days_until_expiry < 0:
            findings.append(
                AuditFinding(
                    code="REVIEW_EXPIRED",
                    severity="error",
                    field_path="review.review_expires_at",
                    message=(
                        f"Model review expired {-days_until_expiry} day(s) ago "
                        f"(expired {expires_at.isoformat()})."
                    ),
                )
            )
        elif days_until_expiry <= policy.expiry_warning_days:
            findings.append(
                AuditFinding(
                    code="REVIEW_EXPIRING_SOON",
                    severity="warning",
                    field_path="review.review_expires_at",
                    message=(
                        f"Model review expires in {days_until_expiry} day(s) "
                        f"on {expires_at.isoformat()}."
                    ),
                )
            )

    return days_until_expiry


def audit_model_card(
    card: dict[str, Any],
    *,
    reference_date: date | str | None = None,
    policy: AuditPolicy | None = None,
) -> AuditReport:
    """Validate a single model card dictionary against schema and governance policy."""
    if not isinstance(card, dict):
        raise TypeError("card must be a dictionary.")

    ref_date = _resolve_reference_date(reference_date)
    active_policy = policy or AuditPolicy()
    findings: list[AuditFinding] = []

    model_id, version, risk_tier = _validate_registration(card, active_policy, findings)
    _validate_intended_use(card, risk_tier, active_policy, findings)
    _validate_owner_and_signoffs(card, risk_tier, ref_date, active_policy, findings)
    days_until_expiry = _validate_review_dates(card, risk_tier, ref_date, active_policy, findings)

    error_count = sum(1 for f in findings if f.severity == "error")
    warning_count = sum(1 for f in findings if f.severity == "warning")

    if error_count > 0:
        status = "fail"
        passed = False
    elif warning_count > 0:
        status = "pass_with_warnings"
        passed = True
    else:
        status = "pass"
        passed = True

    # Deterministic compliance score: 100 minus 20 per error and 5 per warning, clamped to [0, 100]
    score = max(0, min(100, 100 - (error_count * 20) - (warning_count * 5)))

    return AuditReport(
        model_id=model_id,
        version=version,
        risk_tier=risk_tier,
        status=status,
        passed=passed,
        compliance_score=score,
        days_until_expiry=days_until_expiry,
        reference_date=ref_date.isoformat(),
        findings=findings,
    )


def audit_registry(
    cards: list[dict[str, Any]],
    *,
    reference_date: date | str | None = None,
    policy: AuditPolicy | None = None,
) -> RegistryAuditSummary:
    """Audit a batch of model cards and flag duplicate (model_id, version) registrations."""
    if not isinstance(cards, list):
        raise TypeError("cards must be a list of dictionaries.")

    ref_date = _resolve_reference_date(reference_date)
    active_policy = policy or AuditPolicy()

    seen: set[tuple[str, str]] = set()
    duplicates: list[str] = []
    reports: list[AuditReport] = []

    for card in cards:
        report = audit_model_card(card, reference_date=ref_date, policy=active_policy)
        key = (report.model_id, report.version)
        if report.model_id != "<missing>" and report.version != "<missing>":
            if key in seen:
                dup_label = f"{report.model_id}@{report.version}"
                if dup_label not in duplicates:
                    duplicates.append(dup_label)
                dup_finding = AuditFinding(
                    code="DUPLICATE_REGISTRATION",
                    severity="error",
                    field_path="model_id",
                    message=f"Duplicate model registration detected for '{dup_label}'.",
                )
                updated_findings = [*report.findings, dup_finding]
                err_cnt = sum(1 for f in updated_findings if f.severity == "error")
                warn_cnt = sum(1 for f in updated_findings if f.severity == "warning")
                report = AuditReport(
                    model_id=report.model_id,
                    version=report.version,
                    risk_tier=report.risk_tier,
                    status="fail",
                    passed=False,
                    compliance_score=max(0, 100 - err_cnt * 20 - warn_cnt * 5),
                    days_until_expiry=report.days_until_expiry,
                    reference_date=report.reference_date,
                    findings=updated_findings,
                )
            else:
                seen.add(key)
        reports.append(report)

    passed_cards = sum(1 for r in reports if r.passed)
    failed_cards = sum(1 for r in reports if not r.passed)
    warning_cards = sum(1 for r in reports if r.status == "pass_with_warnings")

    return RegistryAuditSummary(
        reference_date=ref_date.isoformat(),
        total_cards=len(reports),
        passed_cards=passed_cards,
        failed_cards=failed_cards,
        warning_cards=warning_cards,
        duplicate_registrations=duplicates,
        reports=reports,
    )


def sample_model_cards() -> list[dict[str, Any]]:
    """Return representative sample model cards for CLI demo and testing."""
    return [
        {
            "model_id": "support-ticket-router",
            "version": "1.4.0",
            "risk_tier": "medium",
            "registry_uri": "s3://ml-registry-prod/support-ticket-router/1.4.0",
            "artifact_sha256": "a" * 64,
            "intended_use": {
                "primary_domains": ["customer-support", "ticket-triage"],
                "out_of_scope_uses": ["medical-diagnosis", "legal-advice"],
                "geographic_regions": ["US", "EU"],
                "max_autonomy_level": "human_in_the_loop",
                "min_confidence_threshold": 0.75,
            },
            "owner": {
                "name": "Maya Lin",
                "email": "maya.lin@example.com",
                "team": "Support ML",
            },
            "signoffs": [
                {
                    "reviewer": "Maya Lin",
                    "role": "model_owner",
                    "email": "maya.lin@example.com",
                    "approved": True,
                    "signed_at": "2026-01-15",
                }
            ],
            "review": {
                "registered_at": "2025-11-01",
                "last_reviewed_at": "2026-01-15",
                "review_expires_at": "2026-10-15",
            },
        },
        {
            "model_id": "credit-limit-scorer",
            "version": "2.0.1",
            "risk_tier": "high",
            "registry_uri": "mlflow://risk-models/credit-limit-scorer/2.0.1",
            "artifact_sha256": "b" * 64,
            "intended_use": {
                "primary_domains": ["credit-underwriting"],
                "out_of_scope_uses": ["employment-screening", "credit-underwriting"],
                "geographic_regions": ["US"],
                "max_autonomy_level": "autonomous",
                "min_confidence_threshold": 0.85,
            },
            "owner": {
                "name": "Devon Patel",
                "email": "devon.patel@example.com",
                "team": "Credit Risk",
            },
            "signoffs": [
                {
                    "reviewer": "Devon Patel",
                    "role": "model_owner",
                    "email": "devon.patel@example.com",
                    "approved": True,
                    "signed_at": "2025-05-01",
                }
            ],
            "review": {
                "registered_at": "2025-01-10",
                "last_reviewed_at": "2025-05-01",
                "review_expires_at": "2025-11-01",
            },
        },
    ]
