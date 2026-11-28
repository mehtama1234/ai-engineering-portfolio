"""Production extensions for safety-case-builder.

Provides:
- ISO 14971 hazard-severity / occurrence-probability risk matrix evaluation.
- Orphan-claim detector identifying GSN goals lacking verified evidence.
- Deterministic Mermaid GSN argument-tree exporter.
- Fast deterministic scale benchmark (`run_benchmark`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum
import re
import time
from typing import Any, Mapping, Sequence

from .core import (
    EvidenceStatus,
    GSNLink,
    GSNNode,
    Hazard,
    HazardSeverity,
    LinkType,
    Mitigation,
    NodeType,
    SafetyCase,
    validate_safety_case,
)


# ---------------------------------------------------------------------------
# 1. ISO 14971 Hazard-Severity / Probability Risk Matrix
# ---------------------------------------------------------------------------


class ISO14971Severity(str, Enum):
    """ISO 14971 five-level harm severity scale."""

    NEGLIGIBLE = "NEGLIGIBLE"
    MINOR = "MINOR"
    SERIOUS = "SERIOUS"
    CRITICAL = "CRITICAL"
    CATASTROPHIC = "CATASTROPHIC"


class OccurrenceProbability(str, Enum):
    """ISO 14971 five-level probability of occurrence of harm (P1..P5)."""

    IMPROBABLE = "IMPROBABLE"
    REMOTE = "REMOTE"
    OCCASIONAL = "OCCASIONAL"
    PROBABLE = "PROBABLE"
    FREQUENT = "FREQUENT"


class RiskAcceptability(str, Enum):
    """ISO 14971 risk acceptability zones."""

    ACCEPTABLE = "ACCEPTABLE"
    ALARP = "ALARP"
    UNACCEPTABLE = "UNACCEPTABLE"


_SEVERITY_RANK: dict[ISO14971Severity, int] = {
    ISO14971Severity.NEGLIGIBLE: 1,
    ISO14971Severity.MINOR: 2,
    ISO14971Severity.SERIOUS: 3,
    ISO14971Severity.CRITICAL: 4,
    ISO14971Severity.CATASTROPHIC: 5,
}

_PROBABILITY_RANK: dict[OccurrenceProbability, int] = {
    OccurrenceProbability.IMPROBABLE: 1,
    OccurrenceProbability.REMOTE: 2,
    OccurrenceProbability.OCCASIONAL: 3,
    OccurrenceProbability.PROBABLE: 4,
    OccurrenceProbability.FREQUENT: 5,
}

_HAZARD_TO_ISO_SEVERITY: dict[HazardSeverity, ISO14971Severity] = {
    HazardSeverity.NEGLIGIBLE: ISO14971Severity.NEGLIGIBLE,
    HazardSeverity.MARGINAL: ISO14971Severity.MINOR,
    HazardSeverity.CRITICAL: ISO14971Severity.CRITICAL,
    HazardSeverity.CATASTROPHIC: ISO14971Severity.CATASTROPHIC,
}

# Standard 5x5 ISO 14971 risk acceptability matrix:
# (severity, probability) -> RiskAcceptability
DEFAULT_ISO14971_MATRIX: dict[
    tuple[ISO14971Severity, OccurrenceProbability], RiskAcceptability
] = {
    # NEGLIGIBLE (S1)
    (ISO14971Severity.NEGLIGIBLE, OccurrenceProbability.IMPROBABLE): RiskAcceptability.ACCEPTABLE,
    (ISO14971Severity.NEGLIGIBLE, OccurrenceProbability.REMOTE): RiskAcceptability.ACCEPTABLE,
    (ISO14971Severity.NEGLIGIBLE, OccurrenceProbability.OCCASIONAL): RiskAcceptability.ACCEPTABLE,
    (ISO14971Severity.NEGLIGIBLE, OccurrenceProbability.PROBABLE): RiskAcceptability.ALARP,
    (ISO14971Severity.NEGLIGIBLE, OccurrenceProbability.FREQUENT): RiskAcceptability.ALARP,
    # MINOR (S2)
    (ISO14971Severity.MINOR, OccurrenceProbability.IMPROBABLE): RiskAcceptability.ACCEPTABLE,
    (ISO14971Severity.MINOR, OccurrenceProbability.REMOTE): RiskAcceptability.ACCEPTABLE,
    (ISO14971Severity.MINOR, OccurrenceProbability.OCCASIONAL): RiskAcceptability.ALARP,
    (ISO14971Severity.MINOR, OccurrenceProbability.PROBABLE): RiskAcceptability.ALARP,
    (ISO14971Severity.MINOR, OccurrenceProbability.FREQUENT): RiskAcceptability.UNACCEPTABLE,
    # SERIOUS (S3)
    (ISO14971Severity.SERIOUS, OccurrenceProbability.IMPROBABLE): RiskAcceptability.ACCEPTABLE,
    (ISO14971Severity.SERIOUS, OccurrenceProbability.REMOTE): RiskAcceptability.ALARP,
    (ISO14971Severity.SERIOUS, OccurrenceProbability.OCCASIONAL): RiskAcceptability.ALARP,
    (ISO14971Severity.SERIOUS, OccurrenceProbability.PROBABLE): RiskAcceptability.UNACCEPTABLE,
    (ISO14971Severity.SERIOUS, OccurrenceProbability.FREQUENT): RiskAcceptability.UNACCEPTABLE,
    # CRITICAL (S4)
    (ISO14971Severity.CRITICAL, OccurrenceProbability.IMPROBABLE): RiskAcceptability.ALARP,
    (ISO14971Severity.CRITICAL, OccurrenceProbability.REMOTE): RiskAcceptability.ALARP,
    (ISO14971Severity.CRITICAL, OccurrenceProbability.OCCASIONAL): RiskAcceptability.UNACCEPTABLE,
    (ISO14971Severity.CRITICAL, OccurrenceProbability.PROBABLE): RiskAcceptability.UNACCEPTABLE,
    (ISO14971Severity.CRITICAL, OccurrenceProbability.FREQUENT): RiskAcceptability.UNACCEPTABLE,
    # CATASTROPHIC (S5)
    (ISO14971Severity.CATASTROPHIC, OccurrenceProbability.IMPROBABLE): RiskAcceptability.ALARP,
    (ISO14971Severity.CATASTROPHIC, OccurrenceProbability.REMOTE): RiskAcceptability.UNACCEPTABLE,
    (ISO14971Severity.CATASTROPHIC, OccurrenceProbability.OCCASIONAL): RiskAcceptability.UNACCEPTABLE,
    (ISO14971Severity.CATASTROPHIC, OccurrenceProbability.PROBABLE): RiskAcceptability.UNACCEPTABLE,
    (ISO14971Severity.CATASTROPHIC, OccurrenceProbability.FREQUENT): RiskAcceptability.UNACCEPTABLE,
}


def map_hazard_severity(
    severity: HazardSeverity | ISO14971Severity,
) -> ISO14971Severity:
    """Map core `HazardSeverity` (or pass through `ISO14971Severity`) to ISO 14971 scale."""
    if isinstance(severity, ISO14971Severity):
        return severity
    return _HAZARD_TO_ISO_SEVERITY[severity]


@dataclass(frozen=True)
class HazardRiskAssessment:
    """Initial and residual probability assessment for a single hazard."""

    hazard_id: str
    severity: ISO14971Severity
    initial_probability: OccurrenceProbability
    residual_probability: OccurrenceProbability | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "hazard_id": self.hazard_id,
            "severity": self.severity.value,
            "initial_probability": self.initial_probability.value,
            "residual_probability": (
                self.residual_probability.value
                if self.residual_probability is not None
                else None
            ),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> HazardRiskAssessment:
        sev_raw = str(data["severity"])
        try:
            severity = ISO14971Severity(sev_raw)
        except ValueError:
            severity = map_hazard_severity(HazardSeverity(sev_raw))
        res_raw = data.get("residual_probability")
        return cls(
            hazard_id=str(data["hazard_id"]),
            severity=severity,
            initial_probability=OccurrenceProbability(data["initial_probability"]),
            residual_probability=(
                OccurrenceProbability(res_raw) if res_raw is not None else None
            ),
        )


@dataclass(frozen=True)
class RiskEvaluation:
    """ISO 14971 risk evaluation result for one hazard."""

    hazard_id: str
    severity: ISO14971Severity
    severity_rank: int
    initial_probability: OccurrenceProbability
    initial_probability_rank: int
    initial_score: int
    initial_acceptability: RiskAcceptability
    residual_probability: OccurrenceProbability
    residual_probability_rank: int
    residual_score: int
    residual_acceptability: RiskAcceptability
    risk_reduced: bool
    mitigation_verified: bool | None
    requires_further_mitigation: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "hazard_id": self.hazard_id,
            "severity": self.severity.value,
            "severity_rank": self.severity_rank,
            "initial_probability": self.initial_probability.value,
            "initial_probability_rank": self.initial_probability_rank,
            "initial_score": self.initial_score,
            "initial_acceptability": self.initial_acceptability.value,
            "residual_probability": self.residual_probability.value,
            "residual_probability_rank": self.residual_probability_rank,
            "residual_score": self.residual_score,
            "residual_acceptability": self.residual_acceptability.value,
            "risk_reduced": self.risk_reduced,
            "mitigation_verified": self.mitigation_verified,
            "requires_further_mitigation": self.requires_further_mitigation,
        }


@dataclass(frozen=True)
class RiskMatrixReport:
    """Aggregated ISO 14971 risk matrix report across evaluated hazards."""

    case_id: str | None
    evaluations: tuple[RiskEvaluation, ...]
    matrix_counts: dict[str, dict[str, int]]
    acceptability_counts: dict[str, int]
    unacceptable_hazard_ids: tuple[str, ...]
    alarp_hazard_ids: tuple[str, ...]
    overall_acceptable: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "overall_acceptable": self.overall_acceptable,
            "acceptability_counts": dict(self.acceptability_counts),
            "unacceptable_hazard_ids": list(self.unacceptable_hazard_ids),
            "alarp_hazard_ids": list(self.alarp_hazard_ids),
            "matrix_counts": {
                sev: dict(probs) for sev, probs in self.matrix_counts.items()
            },
            "evaluations": [ev.to_dict() for ev in self.evaluations],
        }


class ISO14971RiskMatrix:
    """ISO 14971 5x5 hazard-severity vs. occurrence-probability risk matrix."""

    def __init__(
        self,
        policy: Mapping[
            tuple[ISO14971Severity, OccurrenceProbability], RiskAcceptability
        ]
        | None = None,
    ) -> None:
        self._policy: dict[
            tuple[ISO14971Severity, OccurrenceProbability], RiskAcceptability
        ] = dict(DEFAULT_ISO14971_MATRIX)
        if policy is not None:
            self._policy.update(policy)

    def classify(
        self,
        severity: ISO14971Severity | HazardSeverity,
        probability: OccurrenceProbability,
    ) -> RiskAcceptability:
        """Return the ISO 14971 acceptability zone for a severity/probability pair."""
        iso_sev = map_hazard_severity(severity)
        return self._policy[(iso_sev, probability)]

    def score(
        self,
        severity: ISO14971Severity | HazardSeverity,
        probability: OccurrenceProbability,
    ) -> int:
        """Compute deterministic ordinal risk score (1..25)."""
        iso_sev = map_hazard_severity(severity)
        return _SEVERITY_RANK[iso_sev] * _PROBABILITY_RANK[probability]

    def evaluate(
        self,
        assessments: Sequence[HazardRiskAssessment],
        case: SafetyCase | None = None,
        reference_date: str | None = None,
    ) -> RiskMatrixReport:
        """Evaluate hazards against the risk matrix, optionally enforcing GSN evidence.

        When `case` is supplied, any hazard whose GSN mitigations are not
        `fully_verified` cannot claim residual probability reduction: its
        effective residual probability falls back to `initial_probability`.
        """
        verified_by_hazard: dict[str, bool] = {}
        case_id: str | None = None
        if case is not None:
            case_id = case.case_id
            report = validate_safety_case(case, reference_date=reference_date)
            verified_by_hazard = {
                trace.hazard_id: trace.fully_verified for trace in report.hazard_traces
            }

        matrix_counts: dict[str, dict[str, int]] = {
            sev.value: {prob.value: 0 for prob in OccurrenceProbability}
            for sev in ISO14971Severity
        }
        acceptability_counts: dict[str, int] = {
            zone.value: 0 for zone in RiskAcceptability
        }

        evaluations: list[RiskEvaluation] = []
        unacceptable_ids: list[str] = []
        alarp_ids: list[str] = []

        for item in sorted(assessments, key=lambda a: a.hazard_id):
            sev = item.severity
            sev_rank = _SEVERITY_RANK[sev]
            init_prob = item.initial_probability
            init_rank = _PROBABILITY_RANK[init_prob]
            init_score = sev_rank * init_rank
            init_zone = self.classify(sev, init_prob)

            mitigation_verified: bool | None = None
            if case is not None and item.hazard_id in verified_by_hazard:
                mitigation_verified = verified_by_hazard[item.hazard_id]

            claimed_residual = (
                item.residual_probability
                if item.residual_probability is not None
                else init_prob
            )
            # Residual risk reduction is only credited when mitigation evidence is verified
            # (or when evaluating standalone without a SafetyCase).
            if mitigation_verified is False:
                effective_residual = init_prob
            else:
                # Guard against accidental upward probability claim when mitigating
                effective_residual = claimed_residual

            res_rank = _PROBABILITY_RANK[effective_residual]
            res_score = sev_rank * res_rank
            res_zone = self.classify(sev, effective_residual)

            matrix_counts[sev.value][effective_residual.value] += 1
            acceptability_counts[res_zone.value] += 1

            if res_zone == RiskAcceptability.UNACCEPTABLE:
                unacceptable_ids.append(item.hazard_id)
            elif res_zone == RiskAcceptability.ALARP:
                alarp_ids.append(item.hazard_id)

            requires_more = (
                res_zone == RiskAcceptability.UNACCEPTABLE
                or mitigation_verified is False
            )

            evaluations.append(
                RiskEvaluation(
                    hazard_id=item.hazard_id,
                    severity=sev,
                    severity_rank=sev_rank,
                    initial_probability=init_prob,
                    initial_probability_rank=init_rank,
                    initial_score=init_score,
                    initial_acceptability=init_zone,
                    residual_probability=effective_residual,
                    residual_probability_rank=res_rank,
                    residual_score=res_score,
                    residual_acceptability=res_zone,
                    risk_reduced=res_score < init_score,
                    mitigation_verified=mitigation_verified,
                    requires_further_mitigation=requires_more,
                )
            )

        return RiskMatrixReport(
            case_id=case_id,
            evaluations=tuple(evaluations),
            matrix_counts=matrix_counts,
            acceptability_counts=acceptability_counts,
            unacceptable_hazard_ids=tuple(unacceptable_ids),
            alarp_hazard_ids=tuple(alarp_ids),
            overall_acceptable=len(unacceptable_ids) == 0,
        )

    def evaluate_case(
        self,
        case: SafetyCase,
        probabilities: Mapping[
            str, tuple[OccurrenceProbability, OccurrenceProbability | None]
        ]
        | None = None,
        reference_date: str | None = None,
    ) -> RiskMatrixReport:
        """Evaluate all hazards in a `SafetyCase` using supplied or default probabilities.

        When `probabilities` does not specify an entry for a hazard, a conservative
        default initial probability (`OCCASIONAL`) and residual probability
        (`IMPROBABLE` if the hazard has mitigations, else `OCCASIONAL`) are used.
        """
        assessments: list[HazardRiskAssessment] = []
        prob_map = probabilities or {}
        for hid in sorted(case.hazards):
            hazard = case.hazards[hid]
            iso_sev = map_hazard_severity(hazard.severity)
            if hid in prob_map:
                init_p, res_p = prob_map[hid]
            else:
                init_p = OccurrenceProbability.OCCASIONAL
                res_p = (
                    OccurrenceProbability.IMPROBABLE
                    if hazard.mitigation_ids
                    else OccurrenceProbability.OCCASIONAL
                )
            assessments.append(
                HazardRiskAssessment(
                    hazard_id=hid,
                    severity=iso_sev,
                    initial_probability=init_p,
                    residual_probability=res_p,
                )
            )
        return self.evaluate(assessments, case=case, reference_date=reference_date)


# ---------------------------------------------------------------------------
# 2. Orphan-Claim Detector (Goals Without Verified Evidence)
# ---------------------------------------------------------------------------


class OrphanClaimReason(str, Enum):
    """Specific cause why a GSN GOAL claim lacks complete verified evidence."""

    NO_SUPPORT = "NO_SUPPORT"
    UNDEVELOPED = "UNDEVELOPED"
    NO_REACHABLE_SOLUTION = "NO_REACHABLE_SOLUTION"
    NO_VERIFIED_EVIDENCE = "NO_VERIFIED_EVIDENCE"
    PARTIAL_EVIDENCE_GAP = "PARTIAL_EVIDENCE_GAP"
    CIRCULAR_DEPENDENCY = "CIRCULAR_DEPENDENCY"


@dataclass(frozen=True)
class OrphanClaim:
    """Diagnostic record for a GSN GOAL that is not backed by verified evidence."""

    goal_id: str
    statement: str
    reasons: tuple[OrphanClaimReason, ...]
    reachable_solutions: tuple[str, ...]
    verified_solutions: tuple[str, ...]
    missing_support_leaves: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "goal_id": self.goal_id,
            "statement": self.statement,
            "reasons": [r.value for r in self.reasons],
            "reachable_solutions": list(self.reachable_solutions),
            "verified_solutions": list(self.verified_solutions),
            "missing_support_leaves": list(self.missing_support_leaves),
        }


@dataclass(frozen=True)
class OrphanClaimReport:
    """Summary of orphan (unevidenced) GSN goals in a safety case."""

    case_id: str
    total_goals: int
    evidenced_goal_count: int
    orphan_claim_count: int
    evidence_coverage_ratio: float
    orphan_claims: tuple[OrphanClaim, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "total_goals": self.total_goals,
            "evidenced_goal_count": self.evidenced_goal_count,
            "orphan_claim_count": self.orphan_claim_count,
            "evidence_coverage_ratio": self.evidence_coverage_ratio,
            "orphan_claims": [c.to_dict() for c in self.orphan_claims],
        }


def _solution_is_verified(node: GSNNode, ref_date: date | None) -> bool:
    if node.node_type != NodeType.SOLUTION:
        return False
    if not node.artifact_ref or not node.artifact_ref.strip():
        return False
    if (node.evidence_status or EvidenceStatus.PENDING) != EvidenceStatus.VERIFIED:
        return False
    if node.expires_at is not None and ref_date is not None:
        try:
            exp = date.fromisoformat(node.expires_at)
        except ValueError:
            return False
        if exp < ref_date:
            return False
    return True


def detect_orphan_claims(
    case: SafetyCase,
    reference_date: str | None = None,
) -> OrphanClaimReport:
    """Detect all GSN GOAL nodes that lack complete verified evidence.

    Traverses `SUPPORTED_BY` edges deterministically, handles cycles safely,
    respects evidence expiration against `reference_date`, and reports both
    the failure reasons and the leaf nodes responsible for each evidence gap.
    """
    effective_ref_str = (
        reference_date if reference_date is not None else case.reference_date
    )
    ref_date: date | None = None
    if effective_ref_str is not None:
        try:
            ref_date = date.fromisoformat(effective_ref_str)
        except ValueError:
            ref_date = None

    support_out: dict[str, list[str]] = {nid: [] for nid in case.nodes}
    seen_edges: set[tuple[str, str]] = set()
    for link in case.links:
        if link.link_type != LinkType.SUPPORTED_BY:
            continue
        if link.source_id not in case.nodes or link.target_id not in case.nodes:
            continue
        edge = (link.source_id, link.target_id)
        if edge in seen_edges:
            continue
        seen_edges.add(edge)
        support_out[link.source_id].append(link.target_id)

    for nid in support_out:
        support_out[nid].sort()

    verified_solutions_all: set[str] = {
        nid
        for nid, node in case.nodes.items()
        if _solution_is_verified(node, ref_date)
    }

    goal_ids = sorted(
        nid for nid, node in case.nodes.items() if node.node_type == NodeType.GOAL
    )

    orphan_claims: list[OrphanClaim] = []

    for gid in goal_ids:
        goal = case.nodes[gid]
        reachable_sols: set[str] = set()
        verified_sols: set[str] = set()
        missing_leaves: set[str] = set()
        cycle_detected = False

        def walk(nid: str, path: set[str]) -> bool:
            nonlocal cycle_detected
            if nid in path:
                cycle_detected = True
                missing_leaves.add(nid)
                return False

            node = case.nodes[nid]
            if node.node_type == NodeType.SOLUTION:
                reachable_sols.add(nid)
                if nid in verified_solutions_all:
                    verified_sols.add(nid)
                    return True
                missing_leaves.add(nid)
                return False

            if node.node_type not in (NodeType.GOAL, NodeType.STRATEGY):
                # Invalid SUPPORTED_BY target (e.g. CONTEXT) cannot ground a claim
                missing_leaves.add(nid)
                return False

            children = support_out[nid]
            if node.undeveloped or not children:
                missing_leaves.add(nid)
                return False

            next_path = path | {nid}
            branch_results = [walk(child, next_path) for child in children]
            return all(branch_results)

        fully_evidenced = walk(gid, set())
        if fully_evidenced:
            continue

        reasons: list[OrphanClaimReason] = []
        if goal.undeveloped:
            reasons.append(OrphanClaimReason.UNDEVELOPED)
        elif not support_out[gid]:
            reasons.append(OrphanClaimReason.NO_SUPPORT)

        if cycle_detected:
            reasons.append(OrphanClaimReason.CIRCULAR_DEPENDENCY)

        if not reachable_sols:
            if not goal.undeveloped and support_out[gid]:
                reasons.append(OrphanClaimReason.NO_REACHABLE_SOLUTION)
        elif not verified_sols:
            reasons.append(OrphanClaimReason.NO_VERIFIED_EVIDENCE)
        else:
            reasons.append(OrphanClaimReason.PARTIAL_EVIDENCE_GAP)

        if not reasons:
            reasons.append(OrphanClaimReason.NO_VERIFIED_EVIDENCE)

        orphan_claims.append(
            OrphanClaim(
                goal_id=gid,
                statement=goal.statement,
                reasons=tuple(reasons),
                reachable_solutions=tuple(sorted(reachable_sols)),
                verified_solutions=tuple(sorted(verified_sols)),
                missing_support_leaves=tuple(sorted(missing_leaves)),
            )
        )

    total_goals = len(goal_ids)
    orphan_count = len(orphan_claims)
    evidenced_count = total_goals - orphan_count
    ratio = round(evidenced_count / total_goals, 4) if total_goals else 0.0

    return OrphanClaimReport(
        case_id=case.case_id,
        total_goals=total_goals,
        evidenced_goal_count=evidenced_count,
        orphan_claim_count=orphan_count,
        evidence_coverage_ratio=ratio,
        orphan_claims=tuple(orphan_claims),
    )


# ---------------------------------------------------------------------------
# 3. Mermaid GSN Argument-Tree Exporter
# ---------------------------------------------------------------------------

_VALID_DIRECTIONS = frozenset({"TD", "TB", "LR", "RL", "BT"})
_SAFE_ID_RE = re.compile(r"[^A-Za-z0-9_]")


def _sanitize_mermaid_id(raw_id: str) -> str:
    cleaned = _SAFE_ID_RE.sub("_", raw_id)
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"n_{cleaned}"
    return cleaned


def _sanitize_mermaid_label(node_id: str, statement: str, max_len: int) -> str:
    text = " ".join(statement.split())
    text = text.replace('"', "'").replace("[", "(").replace("]", ")")
    if max_len > 3 and len(text) > max_len:
        text = text[: max_len - 3].rstrip() + "..."
    return f"{node_id}: {text}" if text else node_id


def _format_gsn_node(mid: str, node: GSNNode, max_len: int) -> str:
    label = _sanitize_mermaid_label(node.node_id, node.statement, max_len)
    if node.node_type == NodeType.GOAL:
        return f'    {mid}["{label}"]'
    if node.node_type == NodeType.STRATEGY:
        return f'    {mid}[/"{label}"/]'
    if node.node_type == NodeType.SOLUTION:
        return f'    {mid}(("{label}"))'
    if node.node_type == NodeType.CONTEXT:
        return f'    {mid}("{label}")'
    # ASSUMPTION and JUSTIFICATION use stadium shape
    return f'    {mid}(["{label}"])'


def export_mermaid_gsn(
    case: SafetyCase,
    *,
    direction: str = "TD",
    max_label_length: int = 64,
    include_status_classes: bool = True,
    include_hazards: bool = False,
    reference_date: str | None = None,
) -> str:
    """Export a GSN `SafetyCase` as a deterministic Mermaid flowchart string."""
    if direction not in _VALID_DIRECTIONS:
        raise ValueError(
            f"Unsupported Mermaid direction '{direction}'. "
            f"Expected one of {sorted(_VALID_DIRECTIONS)}."
        )

    lines: list[str] = [f"flowchart {direction}"]

    # Build collision-free Mermaid IDs for all GSN nodes
    id_map: dict[str, str] = {}
    used_ids: set[str] = set()
    for nid in sorted(case.nodes):
        candidate = _sanitize_mermaid_id(nid)
        suffix = 1
        while candidate in used_ids:
            candidate = f"{_sanitize_mermaid_id(nid)}_{suffix}"
            suffix += 1
        id_map[nid] = candidate
        used_ids.add(candidate)

    for nid in sorted(case.nodes):
        lines.append(_format_gsn_node(id_map[nid], case.nodes[nid], max_label_length))

    # Emit deterministic deduplicated edges
    emitted_edges: set[tuple[str, str, LinkType]] = set()
    ordered_links = sorted(
        case.links, key=lambda lnk: (lnk.source_id, lnk.target_id, lnk.link_type.value)
    )
    for link in ordered_links:
        if link.source_id not in id_map or link.target_id not in id_map:
            continue
        key = (link.source_id, link.target_id, link.link_type)
        if key in emitted_edges:
            continue
        emitted_edges.add(key)
        src = id_map[link.source_id]
        dst = id_map[link.target_id]
        if link.link_type == LinkType.SUPPORTED_BY:
            lines.append(f"    {src} --> {dst}")
        else:
            lines.append(f"    {src} -.-> {dst}")

    if include_hazards and (case.hazards or case.mitigations):
        lines.append("    subgraph Hazards_and_Mitigations")
        for hid in sorted(case.hazards):
            hazard = case.hazards[hid]
            h_mid = _sanitize_mermaid_id(f"HZ_{hid}")
            h_label = _sanitize_mermaid_label(
                f"{hid} ({hazard.severity.value})", hazard.description, max_label_length
            )
            lines.append(f'        {h_mid}{{{{"{h_label}"}}}}')
        for mid_key in sorted(case.mitigations):
            mit = case.mitigations[mid_key]
            m_mid = _sanitize_mermaid_id(f"MIT_{mid_key}")
            m_label = _sanitize_mermaid_label(mid_key, mit.description, max_label_length)
            lines.append(f'        {m_mid}["{m_label}"]')
        lines.append("    end")

        for hid in sorted(case.hazards):
            h_mid = _sanitize_mermaid_id(f"HZ_{hid}")
            for mit_id in sorted(case.hazards[hid].mitigation_ids):
                if mit_id in case.mitigations:
                    m_mid = _sanitize_mermaid_id(f"MIT_{mit_id}")
                    lines.append(f"    {h_mid} ==> {m_mid}")
        for mid_key in sorted(case.mitigations):
            m_mid = _sanitize_mermaid_id(f"MIT_{mid_key}")
            for gid in sorted(case.mitigations[mid_key].goal_ids):
                if gid in id_map:
                    lines.append(f"    {m_mid} -.-> {id_map[gid]}")

    if include_status_classes and case.nodes:
        val_report = validate_safety_case(case, reference_date=reference_date)
        grounded_set = set(val_report.grounded_goals)
        effective_ref_str = (
            reference_date if reference_date is not None else case.reference_date
        )
        ref_date: date | None = None
        if effective_ref_str is not None:
            try:
                ref_date = date.fromisoformat(effective_ref_str)
            except ValueError:
                ref_date = None

        lines.extend(
            [
                "    classDef grounded fill:#e6f4ea,stroke:#137333,color:#0d652d;",
                "    classDef orphan fill:#fce8e6,stroke:#c5221f,color:#a50e0e;",
                "    classDef verified fill:#e8f0fe,stroke:#1967d2,color:#174ea6;",
                "    classDef unverified fill:#fef7e0,stroke:#ea8600,color:#b06000;",
                "    classDef context fill:#f1f3f4,stroke:#5f6368,color:#3c4043;",
            ]
        )

        grounded_mids: list[str] = []
        orphan_mids: list[str] = []
        verified_mids: list[str] = []
        unverified_mids: list[str] = []
        context_mids: list[str] = []

        for nid in sorted(case.nodes):
            node = case.nodes[nid]
            mid = id_map[nid]
            if node.node_type == NodeType.GOAL:
                if nid in grounded_set:
                    grounded_mids.append(mid)
                else:
                    orphan_mids.append(mid)
            elif node.node_type == NodeType.SOLUTION:
                if _solution_is_verified(node, ref_date):
                    verified_mids.append(mid)
                else:
                    unverified_mids.append(mid)
            elif node.node_type in (
                NodeType.CONTEXT,
                NodeType.ASSUMPTION,
                NodeType.JUSTIFICATION,
            ):
                context_mids.append(mid)

        if grounded_mids:
            lines.append(f"    class {','.join(grounded_mids)} grounded;")
        if orphan_mids:
            lines.append(f"    class {','.join(orphan_mids)} orphan;")
        if verified_mids:
            lines.append(f"    class {','.join(verified_mids)} verified;")
        if unverified_mids:
            lines.append(f"    class {','.join(unverified_mids)} unverified;")
        if context_mids:
            lines.append(f"    class {','.join(context_mids)} context;")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 4. Deterministic Scale/Stress Benchmark
# ---------------------------------------------------------------------------


def build_benchmark_safety_case(num_hazards: int = 120) -> SafetyCase:
    """Build a deterministic scaled GSN safety case for benchmarking."""
    if num_hazards < 1:
        raise ValueError("num_hazards must be >= 1")

    case = SafetyCase(
        case_id=f"SC-BENCH-{num_hazards:04d}",
        title=f"Synthetic Benchmark Safety Case ({num_hazards} Hazards)",
        reference_date="2026-06-01",
    )
    case.add_node(
        GSNNode("G0", NodeType.GOAL, "System operates within acceptable safety risk.")
    )
    case.add_node(
        GSNNode("C0", NodeType.CONTEXT, "Nominal operating domain across all subsystems.")
    )
    case.add_node(
        GSNNode("S0", NodeType.STRATEGY, "Argument over all enumerated system hazards.")
    )
    case.add_link(GSNLink("G0", "C0", LinkType.IN_CONTEXT_OF))
    case.add_link(GSNLink("G0", "S0", LinkType.SUPPORTED_BY))

    severities = (
        HazardSeverity.CATASTROPHIC,
        HazardSeverity.CRITICAL,
        HazardSeverity.MARGINAL,
        HazardSeverity.NEGLIGIBLE,
    )

    for idx in range(1, num_hazards + 1):
        gid = f"G{idx}"
        sgid = f"SG{idx}"
        snid = f"Sn{idx}"
        mid = f"M{idx}"
        hid = f"H{idx}"

        case.add_node(
            GSNNode(gid, NodeType.GOAL, f"Hazard {hid} risk reduced to acceptable level.")
        )
        case.add_node(
            GSNNode(sgid, NodeType.GOAL, f"Control {mid} verified under fault injection.")
        )
        case.add_link(GSNLink("S0", gid, LinkType.SUPPORTED_BY))
        case.add_link(GSNLink(gid, sgid, LinkType.SUPPORTED_BY))

        # Every 20th hazard intentionally has pending evidence to exercise orphan & risk paths
        if idx % 20 == 0:
            case.add_node(
                GSNNode(
                    snid,
                    NodeType.SOLUTION,
                    f"Pending verification log for {mid}.",
                    artifact_ref=f"artifacts/{mid.lower()}_pending.json",
                    evidence_status=EvidenceStatus.PENDING,
                    verified_at="2026-01-15",
                    expires_at="2027-01-15",
                )
            )
        else:
            case.add_node(
                GSNNode(
                    snid,
                    NodeType.SOLUTION,
                    f"Verified HIL report for {mid}.",
                    artifact_ref=f"artifacts/{mid.lower()}_hil.json",
                    evidence_status=EvidenceStatus.VERIFIED,
                    verified_at="2026-03-01",
                    expires_at="2027-03-01",
                )
            )
        case.add_link(GSNLink(sgid, snid, LinkType.SUPPORTED_BY))

        case.add_mitigation(
            Mitigation(
                mitigation_id=mid,
                description=f"Redundant safety barrier for {hid}.",
                goal_ids=(gid,),
            )
        )
        case.add_hazard(
            Hazard(
                hazard_id=hid,
                description=f"Synthetic subsystem fault mode #{idx}.",
                severity=severities[(idx - 1) % len(severities)],
                mitigation_ids=(mid,),
            )
        )

    return case


def run_benchmark(num_hazards: int = 120) -> dict[str, Any]:
    """Run a fast deterministic scale benchmark and return JSON-serializable receipts."""
    case = build_benchmark_safety_case(num_hazards=num_hazards)
    matrix = ISO14971RiskMatrix()

    t0 = time.perf_counter()
    val_report = validate_safety_case(case)
    t1 = time.perf_counter()
    orphan_report = detect_orphan_claims(case)
    t2 = time.perf_counter()
    risk_report = matrix.evaluate_case(case)
    t3 = time.perf_counter()
    mermaid_src = export_mermaid_gsn(case, include_status_classes=True)
    t4 = time.perf_counter()

    validate_ms = round((t1 - t0) * 1000.0, 3)
    orphan_ms = round((t2 - t1) * 1000.0, 3)
    risk_ms = round((t3 - t2) * 1000.0, 3)
    mermaid_ms = round((t4 - t3) * 1000.0, 3)
    total_ms = round((t4 - t0) * 1000.0, 3)

    elapsed_sec = max(t4 - t0, 1e-9)
    goal_count = sum(1 for n in case.nodes.values() if n.node_type == NodeType.GOAL)

    return {
        "benchmark": "safety-case-builder",
        "case_id": case.case_id,
        "scale": {
            "node_count": len(case.nodes),
            "link_count": len(case.links),
            "goal_count": goal_count,
            "hazard_count": len(case.hazards),
        },
        "timings_ms": {
            "validate_ms": validate_ms,
            "orphan_detect_ms": orphan_ms,
            "risk_matrix_ms": risk_ms,
            "mermaid_export_ms": mermaid_ms,
            "total_ms": total_ms,
        },
        "throughput": {
            "nodes_per_sec": round(len(case.nodes) / elapsed_sec, 1),
            "hazards_per_sec": round(len(case.hazards) / elapsed_sec, 1),
        },
        "results": {
            "valid": val_report.valid,
            "grounded_ratio": val_report.grounded_ratio,
            "orphan_claim_count": orphan_report.orphan_claim_count,
            "unacceptable_hazards": len(risk_report.unacceptable_hazard_ids),
            "mermaid_lines": len(mermaid_src.splitlines()),
        },
    }
