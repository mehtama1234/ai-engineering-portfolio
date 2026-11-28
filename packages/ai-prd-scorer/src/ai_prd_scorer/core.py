"""Core domain logic for linting AI product requirement documents (PRDs).

Evaluates four required dimensions of a rigorous AI product specification:
1. Named user: concrete role, workflow context, and avoidance of vague catch-all personas.
2. Non-AI baseline: documented deterministic/manual alternative with measured performance.
3. Failure cost: explicit error modes, quantified blast radius, and fallback/mitigation path.
4. Exit criteria: measurable launch thresholds, evaluation scope, and rollback/kill triggers.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Any


VAGUE_USER_TERMS = (
    "everyone",
    "anyone",
    "all users",
    "general users",
    "the user",
    "users",
    "customers",
    "stakeholders",
    "people",
    "teams",
)

SPECIFIC_ROLE_PATTERNS = (
    r"\b(?:tier-[123]|l[123])\s+[a-z][a-z\s-]{2,25}\b",
    r"\b(?:senior|junior|lead|staff|on-call|clinical|claims|billing|compliance|support|sales|operations|security|fraud|underwriting|warehouse|logistics|field)\s+"
    r"(?:agent|analyst|engineer|sre|reviewer|adjuster|nurse|pharmacist|specialist|coordinator|manager|operator|auditor|counsel|representative)\b",
    r"\b(?:account\s+executive|customer\s+success\s+manager|product\s+manager|data\s+engineer|devops\s+engineer|qa\s+engineer|triage\s+nurse|paralegal|dispatcher|underwriter|radiologist)\b",
)

WORKFLOW_CONTEXT_PATTERNS = (
    r"\b(?:during|when|before|after|while)\s+[a-z][a-z0-9\s-]{3,40}\b",
    r"\b(?:queue|ticket|triage|intake|checkout|review|escalation|incident|shift|handoff|onboarding|audit|dispatch|reconciliation|claim)\b",
)

NON_AI_BASELINE_PATTERNS = (
    r"\b(?:regex|regular\s+expression|rule-based|rules?\s+engine|heuristic|keyword\s+search|bm25|sql|lookup\s+table|decision\s+tree|static\s+template|macro|checklist|manual\s+review|human\s+triage|existing\s+workflow|current\s+process|spreadsheet|cron|deterministic)\b",
)

METRIC_PATTERNS = (
    r"\b\d+(?:\.\d+)?\s*(?:%|percent|ms|s|sec|seconds|min|mins|minutes|hr|hrs|hours|days?)\b",
    r"\$\s*\d+(?:,\d{3})*(?:\.\d+)?(?:\s*[kmb])?",
    r"\b(?:p50|p90|p95|p99|sla|f1|precision|recall|accuracy|auc|latency|throughput|err(?:or)?\s+rate)\s*(?:=|<=|>=|<|>|of|at|is)?\s*\d+(?:\.\d+)?%?\b",
    r"\b\d+(?:,\d{3})*\s*(?:tickets|requests|cases|records|docs|documents|samples|queries|calls)\b",
)

BASELINE_GAP_PATTERNS = (
    r"\b(?:fails?\s+on|misses?|cannot\s+handle|plateau|ceiling|bottleneck|backlog|insufficient|too\s+slow|high\s+false|manual\s+overhead|only\s+covers?|breaks?\s+when)\b",
)

FAILURE_MODE_PATTERNS = (
    r"\b(?:hallucinat\w*|false\s+positives?|false\s+negatives?|misclassif\w*|omissions?|stale\s+context|timeouts?|latency\s+spikes?|data\s+leaks?|pii\s+exposure|wrong\s+citations?|fabricat\w*|refusals?|drift|bias)\b",
)

COST_IMPACT_PATTERNS = (
    r"\$\s*\d+(?:,\d{3})*(?:\.\d+)?(?:\s*[kmb])?",
    r"\b\d+(?:\.\d+)?\s*(?:min|mins|minutes|hrs|hours)\s+(?:of\s+)?(?:rework|delay|downtime|review)\b",
    r"\b(?:sla\s+breach|regulatory\s+fine|compliance\s+violation|chargeback|churn|patient\s+safety|legal\s+liability|pager\s+fatigue|lost\s+revenue|escalation\s+cost|rework\s+cost)\b",
)

MITIGATION_PATTERNS = (
    r"\b(?:fallback|human-in-the-loop|human\s+review|manual\s+override|circuit\s+breaker|abstain|abstention|confidence\s+threshold|deterministic\s+guardrail|shadow\s+mode|canary|rate\s+limit|escalation|verify|audit\s+log|citation\s+check)\b",
)

THRESHOLD_PATTERNS = (
    r"(?:>=|<=|>|<|at\s+least|at\s+most|no\s+more\s+than|under|below|above|minimum\s+of|maximum\s+of)\s*\$?\d+(?:\.\d+)?\s*(?:%|ms|s|sec|seconds|min|minutes|hrs|hours)?",
    r"\b\d+(?:\.\d+)?%\s*(?:precision|recall|accuracy|agreement|pass\s+rate|resolution|containment)\b",
)

KILL_ROLLBACK_PATTERNS = (
    r"\b(?:rollback|roll\s+back|kill\s+switch|abort|halt|pause\s+rollout|revert|disable\s+feature|sunset|decommission|stop\s+ship|no-go|demote\s+to\s+shadow)\b",
)

EVAL_SCOPE_PATTERNS = (
    r"\b(?:n\s*=\s*\d+|\d+(?:,\d{3})*\s+(?:labeled|golden|historical|sampled|annotated|test|eval|evaluation)\s+(?:cases|examples|tickets|queries|records|conversations|documents))\b",
    r"\b(?:over|for|across)\s+(?:a\s+)?\d+\s*(?:day|days|week|weeks|hour|hours|month|months)\b",
    r"\b(?:shadow\s+run|canary|a/b\s+test|holdout\s+set|golden\s+set|offline\s+eval)\b",
)

SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "named_user": ("named user", "target user", "primary user", "user persona", "user"),
    "non_ai_baseline": ("non-ai baseline", "non ai baseline", "baseline", "current baseline", "status quo"),
    "failure_cost": ("failure cost", "failure modes", "failure mode", "risk and failure cost", "risks"),
    "exit_criteria": ("exit criteria", "launch criteria", "success and exit criteria", "kill criteria", "go/no-go"),
}


@dataclass(frozen=True)
class RubricWeights:
    """Relative scoring weights for the four PRD lint dimensions."""

    named_user: float = 25.0
    non_ai_baseline: float = 25.0
    failure_cost: float = 25.0
    exit_criteria: float = 25.0

    def __post_init__(self) -> None:
        values = (self.named_user, self.non_ai_baseline, self.failure_cost, self.exit_criteria)
        if any(v < 0 for v in values):
            raise ValueError("Rubric weights must be non-negative.")
        if sum(values) <= 0:
            raise ValueError("Sum of rubric weights must be greater than zero.")

    def as_map(self) -> dict[str, float]:
        return {
            "named_user": self.named_user,
            "non_ai_baseline": self.non_ai_baseline,
            "failure_cost": self.failure_cost,
            "exit_criteria": self.exit_criteria,
        }


@dataclass(frozen=True)
class PRDSpec:
    """Structured representation of an AI product specification."""

    title: str
    named_user: str = ""
    non_ai_baseline: str = ""
    failure_cost: str = ""
    exit_criteria: str = ""
    problem_statement: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PRDSpec":
        if not isinstance(data, dict):
            raise ValueError("PRD payload must be a JSON object.")
        title = str(data.get("title", "")).strip()
        if not title:
            title = "Untitled AI PRD"
        return cls(
            title=title,
            named_user=str(data.get("named_user", "") or "").strip(),
            non_ai_baseline=str(data.get("non_ai_baseline", "") or "").strip(),
            failure_cost=str(data.get("failure_cost", "") or "").strip(),
            exit_criteria=str(data.get("exit_criteria", "") or "").strip(),
            problem_statement=str(data.get("problem_statement", "") or "").strip(),
            metadata=dict(data.get("metadata", {}) or {}),
        )


@dataclass(frozen=True)
class LintFinding:
    """Single actionable diagnostic produced by the linter."""

    code: str
    severity: str  # "error" | "warning" | "info"
    dimension: str
    message: str
    remediation: str


@dataclass(frozen=True)
class DimensionResult:
    """Evaluation summary for one PRD dimension."""

    dimension: str
    score: float
    weight: float
    passed: bool
    signals_found: list[str]
    findings: list[LintFinding]


@dataclass(frozen=True)
class LintReport:
    """Complete deterministic lint report for a PRD specification."""

    title: str
    overall_score: float
    grade: str
    status: str  # "pass" | "needs_revision" | "block"
    blocking_issues: list[str]
    dimensions: list[DimensionResult]
    findings: list[LintFinding]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _matches_any(text: str, patterns: tuple[str, ...]) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def _count_pattern_hits(text: str, patterns: tuple[str, ...]) -> int:
    hits = 0
    for pattern in patterns:
        hits += len(re.findall(pattern, text, flags=re.IGNORECASE))
    return hits


def _contains_vague_user(text: str) -> list[str]:
    lowered = text.lower()
    found: list[str] = []
    for term in VAGUE_USER_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", lowered):
            found.append(term)
    return found


def _evaluate_named_user(text: str, weight: float, pass_threshold: float) -> DimensionResult:
    findings: list[LintFinding] = []
    signals: list[str] = []
    cleaned = text.strip()

    if not cleaned:
        findings.append(
            LintFinding(
                code="USER_MISSING",
                severity="error",
                dimension="named_user",
                message="Named user section is empty.",
                remediation="Specify a concrete job role, team, and the workflow step where the AI output is consumed.",
            )
        )
        return DimensionResult("named_user", 0.0, weight, False, signals, findings)

    score = 0.0
    has_specific_role = _matches_any(cleaned, SPECIFIC_ROLE_PATTERNS)
    has_workflow = _matches_any(cleaned, WORKFLOW_CONTEXT_PATTERNS)
    vague_terms = _contains_vague_user(cleaned)
    word_count = len(cleaned.split())

    if has_specific_role:
        score += 55.0
        signals.append("specific_role")
    else:
        findings.append(
            LintFinding(
                code="USER_ROLE_UNSPECIFIC",
                severity="error",
                dimension="named_user",
                message="No concrete operational role or persona detected.",
                remediation="Name the exact role (for example, 'Tier-2 billing support agent' or 'on-call SRE') instead of generic labels.",
            )
        )

    if has_workflow:
        score += 30.0
        signals.append("workflow_context")
    else:
        findings.append(
            LintFinding(
                code="USER_WORKFLOW_MISSING",
                severity="warning",
                dimension="named_user",
                message="User workflow trigger or decision context is not described.",
                remediation="State when and where the user interacts with the output (for example, 'during ticket triage before escalation').",
            )
        )

    if word_count >= 12:
        score += 15.0
        signals.append("sufficient_detail")
    else:
        findings.append(
            LintFinding(
                code="USER_TOO_BRIEF",
                severity="warning",
                dimension="named_user",
                message="Named user description is too brief to bound scope.",
                remediation="Add team size, volume, or constraints faced by the primary user.",
            )
        )

    if vague_terms and not has_specific_role:
        score = max(0.0, score - 25.0)
        findings.append(
            LintFinding(
                code="USER_VAGUE_PERSONA",
                severity="error",
                dimension="named_user",
                message=f"Uses generic user label(s) without a concrete role: {', '.join(vague_terms)}.",
                remediation="Replace generic references with the single accountable role whose workflow changes.",
            )
        )
    elif vague_terms:
        score = max(0.0, score - 5.0)
        findings.append(
            LintFinding(
                code="USER_VAGUE_TERM_PRESENT",
                severity="info",
                dimension="named_user",
                message=f"Contains generic term(s) alongside specific role: {', '.join(vague_terms)}.",
                remediation="Tighten wording so the primary accountable operator is unambiguous.",
            )
        )

    final_score = round(min(100.0, max(0.0, score)), 2)
    return DimensionResult(
        dimension="named_user",
        score=final_score,
        weight=weight,
        passed=final_score >= pass_threshold and not any(f.severity == "error" for f in findings),
        signals_found=signals,
        findings=findings,
    )


def _evaluate_non_ai_baseline(text: str, weight: float, pass_threshold: float) -> DimensionResult:
    findings: list[LintFinding] = []
    signals: list[str] = []
    cleaned = text.strip()

    if not cleaned:
        findings.append(
            LintFinding(
                code="BASELINE_MISSING",
                severity="error",
                dimension="non_ai_baseline",
                message="Non-AI baseline section is empty.",
                remediation="Document the deterministic, heuristic, or manual baseline and its measured performance.",
            )
        )
        return DimensionResult("non_ai_baseline", 0.0, weight, False, signals, findings)

    score = 0.0
    has_baseline_method = _matches_any(cleaned, NON_AI_BASELINE_PATTERNS)
    metric_hits = _count_pattern_hits(cleaned, METRIC_PATTERNS)
    has_gap = _matches_any(cleaned, BASELINE_GAP_PATTERNS)

    if has_baseline_method:
        score += 45.0
        signals.append("non_ai_method")
    else:
        findings.append(
            LintFinding(
                code="BASELINE_METHOD_MISSING",
                severity="error",
                dimension="non_ai_baseline",
                message="No concrete non-AI baseline mechanism (rules, SQL, keyword search, or manual workflow) identified.",
                remediation="Describe the simplest non-AI system or current manual process that solves part of the problem.",
            )
        )

    if metric_hits >= 1:
        score += 35.0
        signals.append("baseline_metrics")
    else:
        findings.append(
            LintFinding(
                code="BASELINE_UNMEASURED",
                severity="error",
                dimension="non_ai_baseline",
                message="Baseline lacks quantitative performance measurements.",
                remediation="Include measured accuracy, latency, resolution time, or cost for the non-AI baseline.",
            )
        )

    if has_gap:
        score += 20.0
        signals.append("baseline_limitation")
    else:
        findings.append(
            LintFinding(
                code="BASELINE_GAP_UNCLEAR",
                severity="warning",
                dimension="non_ai_baseline",
                message="Does not explain why the non-AI baseline is insufficient.",
                remediation="State the specific failure or ceiling of the baseline that justifies adding AI complexity.",
            )
        )

    final_score = round(min(100.0, max(0.0, score)), 2)
    return DimensionResult(
        dimension="non_ai_baseline",
        score=final_score,
        weight=weight,
        passed=final_score >= pass_threshold and not any(f.severity == "error" for f in findings),
        signals_found=signals,
        findings=findings,
    )


def _evaluate_failure_cost(text: str, weight: float, pass_threshold: float) -> DimensionResult:
    findings: list[LintFinding] = []
    signals: list[str] = []
    cleaned = text.strip()

    if not cleaned:
        findings.append(
            LintFinding(
                code="FAILURE_COST_MISSING",
                severity="error",
                dimension="failure_cost",
                message="Failure cost section is empty.",
                remediation="List key AI failure modes, their quantified operational/financial cost, and the fallback path.",
            )
        )
        return DimensionResult("failure_cost", 0.0, weight, False, signals, findings)

    score = 0.0
    has_failure_mode = _matches_any(cleaned, FAILURE_MODE_PATTERNS)
    has_cost_impact = _matches_any(cleaned, COST_IMPACT_PATTERNS)
    has_mitigation = _matches_any(cleaned, MITIGATION_PATTERNS)

    if has_failure_mode:
        score += 35.0
        signals.append("failure_modes")
    else:
        findings.append(
            LintFinding(
                code="FAILURE_MODE_MISSING",
                severity="error",
                dimension="failure_cost",
                message="Specific AI failure modes (false positives, false negatives, hallucinations, timeouts) are not named.",
                remediation="Enumerate the concrete ways the model can fail in production.",
            )
        )

    if has_cost_impact:
        score += 35.0
        signals.append("quantified_impact")
    else:
        findings.append(
            LintFinding(
                code="FAILURE_IMPACT_UNQUANTIFIED",
                severity="error",
                dimension="failure_cost",
                message="Consequence of failure is not quantified in dollars, rework time, SLA, or compliance risk.",
                remediation="Estimate the cost per error (e.g., '$45 chargeback', '15 min agent rework', or 'SLA breach').",
            )
        )

    if has_mitigation:
        score += 30.0
        signals.append("fallback_mitigation")
    else:
        findings.append(
            LintFinding(
                code="FAILURE_MITIGATION_MISSING",
                severity="warning",
                dimension="failure_cost",
                message="No fallback, abstention, or human-review mitigation path is specified.",
                remediation="Define how the system detects or contains errors (confidence threshold, abstention, human review, or deterministic fallback).",
            )
        )

    final_score = round(min(100.0, max(0.0, score)), 2)
    return DimensionResult(
        dimension="failure_cost",
        score=final_score,
        weight=weight,
        passed=final_score >= pass_threshold and not any(f.severity == "error" for f in findings),
        signals_found=signals,
        findings=findings,
    )


def _evaluate_exit_criteria(text: str, weight: float, pass_threshold: float) -> DimensionResult:
    findings: list[LintFinding] = []
    signals: list[str] = []
    cleaned = text.strip()

    if not cleaned:
        findings.append(
            LintFinding(
                code="EXIT_CRITERIA_MISSING",
                severity="error",
                dimension="exit_criteria",
                message="Exit criteria section is empty.",
                remediation="Define numeric launch thresholds, evaluation sample/window, and explicit rollback or kill triggers.",
            )
        )
        return DimensionResult("exit_criteria", 0.0, weight, False, signals, findings)

    score = 0.0
    threshold_hits = _count_pattern_hits(cleaned, THRESHOLD_PATTERNS)
    has_kill_rollback = _matches_any(cleaned, KILL_ROLLBACK_PATTERNS)
    has_eval_scope = _matches_any(cleaned, EVAL_SCOPE_PATTERNS)

    if threshold_hits >= 1:
        score += 40.0
        signals.append("numeric_thresholds")
    else:
        findings.append(
            LintFinding(
                code="EXIT_THRESHOLDS_MISSING",
                severity="error",
                dimension="exit_criteria",
                message="No measurable go/no-go numeric thresholds found.",
                remediation="Add explicit metric gates (for example, 'precision >= 92%', 'p95 latency <= 1.5s').",
            )
        )

    if has_kill_rollback:
        score += 35.0
        signals.append("kill_or_rollback_trigger")
    else:
        findings.append(
            LintFinding(
                code="EXIT_ROLLBACK_MISSING",
                severity="error",
                dimension="exit_criteria",
                message="No rollback, pause, or kill-switch condition is specified.",
                remediation="State the exact condition under which the launch is halted or rolled back to the non-AI baseline.",
            )
        )

    if has_eval_scope:
        score += 25.0
        signals.append("evaluation_scope")
    else:
        findings.append(
            LintFinding(
                code="EXIT_EVAL_SCOPE_MISSING",
                severity="warning",
                dimension="exit_criteria",
                message="Evaluation sample size or observation window is not specified.",
                remediation="Specify the golden-set size (e.g., '500 labeled tickets') or canary window (e.g., 'over 14 days').",
            )
        )

    final_score = round(min(100.0, max(0.0, score)), 2)
    return DimensionResult(
        dimension="exit_criteria",
        score=final_score,
        weight=weight,
        passed=final_score >= pass_threshold and not any(f.severity == "error" for f in findings),
        signals_found=signals,
        findings=findings,
    )


def _score_to_grade(score: float) -> str:
    if score >= 90.0:
        return "A"
    if score >= 80.0:
        return "B"
    if score >= 70.0:
        return "C"
    if score >= 60.0:
        return "D"
    return "F"


def lint_prd(
    spec: PRDSpec,
    weights: RubricWeights | None = None,
    pass_threshold: float = 70.0,
) -> LintReport:
    """Lint a structured AI PRD and return a deterministic LintReport."""
    if not (0.0 <= pass_threshold <= 100.0):
        raise ValueError("pass_threshold must be between 0 and 100.")

    active_weights = weights or RubricWeights()
    weight_map = active_weights.as_map()

    dimensions = [
        _evaluate_named_user(spec.named_user, weight_map["named_user"], pass_threshold),
        _evaluate_non_ai_baseline(spec.non_ai_baseline, weight_map["non_ai_baseline"], pass_threshold),
        _evaluate_failure_cost(spec.failure_cost, weight_map["failure_cost"], pass_threshold),
        _evaluate_exit_criteria(spec.exit_criteria, weight_map["exit_criteria"], pass_threshold),
    ]

    total_weight = sum(d.weight for d in dimensions)
    overall_score = round(sum(d.score * d.weight for d in dimensions) / total_weight, 2)
    grade = _score_to_grade(overall_score)

    all_findings: list[LintFinding] = []
    for dim in dimensions:
        all_findings.extend(dim.findings)

    blocking_issues = [f.code for f in all_findings if f.severity == "error"]

    if not blocking_issues and all(d.passed for d in dimensions) and overall_score >= pass_threshold:
        status = "pass"
    elif overall_score >= 50.0 and len(blocking_issues) <= 2:
        status = "needs_revision"
    else:
        status = "block"

    return LintReport(
        title=spec.title,
        overall_score=overall_score,
        grade=grade,
        status=status,
        blocking_issues=blocking_issues,
        dimensions=dimensions,
        findings=all_findings,
    )


def parse_markdown_prd(markdown_text: str) -> PRDSpec:
    """Parse a Markdown PRD with H1 title and H2/H3 section headings into a PRDSpec."""
    title = "Untitled AI PRD"
    sections: dict[str, list[str]] = {
        "named_user": [],
        "non_ai_baseline": [],
        "failure_cost": [],
        "exit_criteria": [],
        "problem_statement": [],
    }

    current_key: str | None = None
    for raw_line in markdown_text.splitlines():
        line = raw_line.strip()
        if line.startswith("# ") and title == "Untitled AI PRD":
            title = line[2:].strip() or title
            continue

        heading_match = re.match(r"^#{2,3}\s+(.+)$", line)
        if heading_match:
            heading_norm = re.sub(r"[^a-z0-9\s/-]", "", heading_match.group(1).lower()).strip()
            matched_key: str | None = None
            for field_name, aliases in SECTION_ALIASES.items():
                if any(alias in heading_norm for alias in aliases):
                    matched_key = field_name
                    break
            if matched_key is None and "problem" in heading_norm:
                matched_key = "problem_statement"
            current_key = matched_key
            continue

        if current_key is not None and line:
            sections[current_key].append(line)

    return PRDSpec(
        title=title,
        named_user=" ".join(sections["named_user"]).strip(),
        non_ai_baseline=" ".join(sections["non_ai_baseline"]).strip(),
        failure_cost=" ".join(sections["failure_cost"]).strip(),
        exit_criteria=" ".join(sections["exit_criteria"]).strip(),
        problem_statement=" ".join(sections["problem_statement"]).strip(),
    )


def get_demo_specs() -> dict[str, PRDSpec]:
    """Return deterministic strong and weak sample PRDs for CLI demos and testing."""
    strong = PRDSpec(
        title="Billing Dispute Triage Assistant",
        named_user=(
            "Tier-2 billing support agent working the dispute queue during ticket triage "
            "before escalation to finance operations."
        ),
        non_ai_baseline=(
            "Current rule-based regex routing and keyword search handles 62% of 4,000 monthly "
            "tickets at 120ms latency and 9 minutes manual review per ticket, but fails on "
            "multi-invoice disputes with unstructured attachments."
        ),
        failure_cost=(
            "False positives route valid disputes to auto-close causing $45 chargeback risk "
            "and 20 min rework; hallucinations in policy citations risk compliance violation. "
            "Mitigation: confidence threshold abstention with human-in-the-loop review and "
            "deterministic fallback to existing rules."
        ),
        exit_criteria=(
            "Ship only if precision >= 94%, recall >= 88%, and p95 latency <= 1.2s across "
            "500 labeled tickets in a 14 day shadow run. Trigger kill switch and rollback to "
            "rule-based routing if false positive rate > 2% or SLA breach occurs."
        ),
    )

    weak = PRDSpec(
        title="AI Assistant for Everything",
        named_user="All users and customers who want faster answers.",
        non_ai_baseline="We want to replace the old system with an LLM.",
        failure_cost="Sometimes the model might be slightly wrong.",
        exit_criteria="Launch when the team feels good about quality.",
    )

    return {"strong_prd": strong, "weak_prd": weak}
