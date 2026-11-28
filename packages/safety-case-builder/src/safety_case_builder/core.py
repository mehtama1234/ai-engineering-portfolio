"""Core Goal-Structuring-Notation (GSN) safety-case model and validator.

Implements structural GSN grammar validation, cycle detection, bottom-up
evidence grounding propagation, evidence expiration checks, and end-to-end
hazard -> mitigation -> goal -> solution traceability.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Any


class NodeType(str, Enum):
    """Standard Goal Structuring Notation (GSN) node types."""

    GOAL = "GOAL"
    STRATEGY = "STRATEGY"
    SOLUTION = "SOLUTION"
    CONTEXT = "CONTEXT"
    ASSUMPTION = "ASSUMPTION"
    JUSTIFICATION = "JUSTIFICATION"


class LinkType(str, Enum):
    """Standard GSN relationship types."""

    SUPPORTED_BY = "SUPPORTED_BY"
    IN_CONTEXT_OF = "IN_CONTEXT_OF"


class EvidenceStatus(str, Enum):
    """Verification status attached to a GSN Solution (evidence) node."""

    VERIFIED = "VERIFIED"
    PENDING = "PENDING"
    STALE = "STALE"
    FAILED = "FAILED"


class HazardSeverity(str, Enum):
    """Hazard severity classification."""

    CATASTROPHIC = "CATASTROPHIC"
    CRITICAL = "CRITICAL"
    MARGINAL = "MARGINAL"
    NEGLIGIBLE = "NEGLIGIBLE"


class Severity(str, Enum):
    """Validation finding severity."""

    ERROR = "ERROR"
    WARNING = "WARNING"


_ALLOWED_SUPPORTED_BY: dict[NodeType, frozenset[NodeType]] = {
    NodeType.GOAL: frozenset({NodeType.GOAL, NodeType.STRATEGY, NodeType.SOLUTION}),
    NodeType.STRATEGY: frozenset({NodeType.GOAL}),
}

_ALLOWED_IN_CONTEXT_OF: dict[NodeType, frozenset[NodeType]] = {
    NodeType.GOAL: frozenset(
        {NodeType.CONTEXT, NodeType.ASSUMPTION, NodeType.JUSTIFICATION}
    ),
    NodeType.STRATEGY: frozenset(
        {NodeType.CONTEXT, NodeType.ASSUMPTION, NodeType.JUSTIFICATION}
    ),
}


@dataclass(frozen=True)
class GSNNode:
    """A single node in a Goal Structuring Notation argument graph."""

    node_id: str
    node_type: NodeType
    statement: str
    undeveloped: bool = False
    artifact_ref: str | None = None
    evidence_status: EvidenceStatus | None = None
    verified_at: str | None = None
    expires_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "node_id": self.node_id,
            "node_type": self.node_type.value,
            "statement": self.statement,
            "undeveloped": self.undeveloped,
        }
        if self.artifact_ref is not None:
            payload["artifact_ref"] = self.artifact_ref
        if self.evidence_status is not None:
            payload["evidence_status"] = self.evidence_status.value
        if self.verified_at is not None:
            payload["verified_at"] = self.verified_at
        if self.expires_at is not None:
            payload["expires_at"] = self.expires_at
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GSNNode:
        status_raw = data.get("evidence_status")
        return cls(
            node_id=str(data["node_id"]),
            node_type=NodeType(data["node_type"]),
            statement=str(data["statement"]),
            undeveloped=bool(data.get("undeveloped", False)),
            artifact_ref=data.get("artifact_ref"),
            evidence_status=EvidenceStatus(status_raw) if status_raw else None,
            verified_at=data.get("verified_at"),
            expires_at=data.get("expires_at"),
        )


@dataclass(frozen=True)
class GSNLink:
    """Directed edge between two GSN nodes."""

    source_id: str
    target_id: str
    link_type: LinkType

    def to_dict(self) -> dict[str, str]:
        return {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "link_type": self.link_type.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GSNLink:
        return cls(
            source_id=str(data["source_id"]),
            target_id=str(data["target_id"]),
            link_type=LinkType(data["link_type"]),
        )


@dataclass(frozen=True)
class Hazard:
    """System hazard requiring documented mitigation and verification."""

    hazard_id: str
    description: str
    severity: HazardSeverity
    mitigation_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "hazard_id": self.hazard_id,
            "description": self.description,
            "severity": self.severity.value,
            "mitigation_ids": list(self.mitigation_ids),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Hazard:
        return cls(
            hazard_id=str(data["hazard_id"]),
            description=str(data["description"]),
            severity=HazardSeverity(data["severity"]),
            mitigation_ids=tuple(str(m) for m in data.get("mitigation_ids", ())),
        )


@dataclass(frozen=True)
class Mitigation:
    """Control or safeguard addressing one or more hazards, linked to GSN goals."""

    mitigation_id: str
    description: str
    goal_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "mitigation_id": self.mitigation_id,
            "description": self.description,
            "goal_ids": list(self.goal_ids),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Mitigation:
        return cls(
            mitigation_id=str(data["mitigation_id"]),
            description=str(data["description"]),
            goal_ids=tuple(str(g) for g in data.get("goal_ids", ())),
        )


@dataclass
class SafetyCase:
    """Complete GSN safety case with hazard and mitigation traceability."""

    case_id: str
    title: str
    nodes: dict[str, GSNNode] = field(default_factory=dict)
    links: list[GSNLink] = field(default_factory=list)
    hazards: dict[str, Hazard] = field(default_factory=dict)
    mitigations: dict[str, Mitigation] = field(default_factory=dict)
    reference_date: str | None = None

    def add_node(self, node: GSNNode) -> None:
        if node.node_id in self.nodes:
            raise ValueError(f"Duplicate node_id: {node.node_id}")
        self.nodes[node.node_id] = node

    def add_link(self, link: GSNLink) -> None:
        self.links.append(link)

    def add_hazard(self, hazard: Hazard) -> None:
        if hazard.hazard_id in self.hazards:
            raise ValueError(f"Duplicate hazard_id: {hazard.hazard_id}")
        self.hazards[hazard.hazard_id] = hazard

    def add_mitigation(self, mitigation: Mitigation) -> None:
        if mitigation.mitigation_id in self.mitigations:
            raise ValueError(f"Duplicate mitigation_id: {mitigation.mitigation_id}")
        self.mitigations[mitigation.mitigation_id] = mitigation

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "title": self.title,
            "reference_date": self.reference_date,
            "nodes": [self.nodes[k].to_dict() for k in sorted(self.nodes)],
            "links": [link.to_dict() for link in self.links],
            "hazards": [self.hazards[k].to_dict() for k in sorted(self.hazards)],
            "mitigations": [
                self.mitigations[k].to_dict() for k in sorted(self.mitigations)
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SafetyCase:
        case = cls(
            case_id=str(data["case_id"]),
            title=str(data["title"]),
            reference_date=data.get("reference_date"),
        )
        for node_data in data.get("nodes", []):
            case.add_node(GSNNode.from_dict(node_data))
        for link_data in data.get("links", []):
            case.add_link(GSNLink.from_dict(link_data))
        for hazard_data in data.get("hazards", []):
            case.add_hazard(Hazard.from_dict(hazard_data))
        for mitigation_data in data.get("mitigations", []):
            case.add_mitigation(Mitigation.from_dict(mitigation_data))
        return case


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation error or warning."""

    code: str
    severity: Severity
    message: str
    subject_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity.value,
            "message": self.message,
            "subject_id": self.subject_id,
        }


@dataclass(frozen=True)
class HazardTrace:
    """End-to-end traceability summary for one hazard."""

    hazard_id: str
    severity: HazardSeverity
    mitigation_ids: tuple[str, ...]
    goal_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    verified_evidence_ids: tuple[str, ...]
    fully_verified: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "hazard_id": self.hazard_id,
            "severity": self.severity.value,
            "mitigation_ids": list(self.mitigation_ids),
            "goal_ids": list(self.goal_ids),
            "evidence_ids": list(self.evidence_ids),
            "verified_evidence_ids": list(self.verified_evidence_ids),
            "fully_verified": self.fully_verified,
        }


@dataclass(frozen=True)
class ValidationReport:
    """Deterministic validation result for a GSN safety case."""

    case_id: str
    valid: bool
    root_goal_ids: tuple[str, ...]
    node_count: int
    link_count: int
    hazard_count: int
    grounded_goals: tuple[str, ...]
    ungrounded_goals: tuple[str, ...]
    grounded_ratio: float
    issues: tuple[ValidationIssue, ...]
    hazard_traces: tuple[HazardTrace, ...]

    def to_dict(self) -> dict[str, Any]:
        error_count = sum(1 for i in self.issues if i.severity == Severity.ERROR)
        warning_count = sum(1 for i in self.issues if i.severity == Severity.WARNING)
        return {
            "case_id": self.case_id,
            "valid": self.valid,
            "summary": {
                "node_count": self.node_count,
                "link_count": self.link_count,
                "hazard_count": self.hazard_count,
                "root_goal_ids": list(self.root_goal_ids),
                "grounded_goals": list(self.grounded_goals),
                "ungrounded_goals": list(self.ungrounded_goals),
                "grounded_ratio": self.grounded_ratio,
                "error_count": error_count,
                "warning_count": warning_count,
            },
            "issues": [issue.to_dict() for issue in self.issues],
            "hazard_traces": [trace.to_dict() for trace in self.hazard_traces],
        }


def _parse_iso_date(value: str, field_name: str, subject_id: str, issues: list[ValidationIssue]) -> date | None:
    try:
        return date.fromisoformat(value)
    except ValueError:
        issues.append(
            ValidationIssue(
                code="INVALID_DATE",
                severity=Severity.ERROR,
                message=f"Invalid ISO date '{value}' in field '{field_name}'.",
                subject_id=subject_id,
            )
        )
        return None


def _detect_cycles(adj: dict[str, list[str]]) -> list[list[str]]:
    """Detect directed cycles in the SUPPORTED_BY graph using 3-color DFS."""
    white, gray, black = 0, 1, 2
    color: dict[str, int] = {node_id: white for node_id in adj}
    stack: list[str] = []
    cycles: list[list[str]] = []
    seen_signatures: set[tuple[str, ...]] = set()

    def dfs(u: str) -> None:
        color[u] = gray
        stack.append(u)
        for v in sorted(adj.get(u, [])):
            if color.get(v, white) == gray:
                idx = stack.index(v)
                cycle = stack[idx:] + [v]
                # Normalize cycle signature to avoid duplicates
                core = cycle[:-1]
                min_idx = core.index(min(core))
                sig = tuple(core[min_idx:] + core[:min_idx])
                if sig not in seen_signatures:
                    seen_signatures.add(sig)
                    cycles.append(cycle)
            elif color.get(v, white) == white:
                dfs(v)
        stack.pop()
        color[u] = black

    for node_id in sorted(adj):
        if color[node_id] == white:
            dfs(node_id)
    return cycles


def validate_safety_case(
    case: SafetyCase,
    reference_date: str | None = None,
) -> ValidationReport:
    """Validate a GSN safety case and compute hazard-to-evidence traceability."""
    issues: list[ValidationIssue] = []

    effective_ref_str = reference_date if reference_date is not None else case.reference_date
    ref_date: date | None = None
    if effective_ref_str is not None:
        ref_date = _parse_iso_date(
            effective_ref_str, "reference_date", case.case_id, issues
        )

    support_out: dict[str, list[str]] = {nid: [] for nid in case.nodes}
    support_in: dict[str, list[str]] = {nid: [] for nid in case.nodes}
    all_out: dict[str, list[str]] = {nid: [] for nid in case.nodes}

    # 1. Validate links and build adjacency lists
    seen_links: set[tuple[str, str, LinkType]] = set()
    for link in case.links:
        key = (link.source_id, link.target_id, link.link_type)
        if key in seen_links:
            issues.append(
                ValidationIssue(
                    code="DUPLICATE_LINK",
                    severity=Severity.WARNING,
                    message=(
                        f"Duplicate {link.link_type.value} link from "
                        f"'{link.source_id}' to '{link.target_id}'."
                    ),
                    subject_id=link.source_id,
                )
            )
            continue
        seen_links.add(key)

        if link.source_id not in case.nodes:
            issues.append(
                ValidationIssue(
                    code="DANGLING_LINK_SOURCE",
                    severity=Severity.ERROR,
                    message=f"Link references unknown source node '{link.source_id}'.",
                    subject_id=link.source_id,
                )
            )
            continue
        if link.target_id not in case.nodes:
            issues.append(
                ValidationIssue(
                    code="DANGLING_LINK_TARGET",
                    severity=Severity.ERROR,
                    message=f"Link references unknown target node '{link.target_id}'.",
                    subject_id=link.target_id,
                )
            )
            continue
        if link.source_id == link.target_id:
            issues.append(
                ValidationIssue(
                    code="SELF_LOOP",
                    severity=Severity.ERROR,
                    message=f"Node '{link.source_id}' cannot link to itself.",
                    subject_id=link.source_id,
                )
            )
            continue

        src_node = case.nodes[link.source_id]
        dst_node = case.nodes[link.target_id]

        if link.link_type == LinkType.SUPPORTED_BY:
            allowed = _ALLOWED_SUPPORTED_BY.get(src_node.node_type, frozenset())
            if dst_node.node_type not in allowed:
                issues.append(
                    ValidationIssue(
                        code="INVALID_GSN_LINK",
                        severity=Severity.ERROR,
                        message=(
                            f"SUPPORTED_BY link from {src_node.node_type.value} "
                            f"'{src_node.node_id}' to {dst_node.node_type.value} "
                            f"'{dst_node.node_id}' violates GSN grammar."
                        ),
                        subject_id=src_node.node_id,
                    )
                )
                continue
            support_out[link.source_id].append(link.target_id)
            support_in[link.target_id].append(link.source_id)
            all_out[link.source_id].append(link.target_id)
        elif link.link_type == LinkType.IN_CONTEXT_OF:
            allowed = _ALLOWED_IN_CONTEXT_OF.get(src_node.node_type, frozenset())
            if dst_node.node_type not in allowed:
                issues.append(
                    ValidationIssue(
                        code="INVALID_GSN_LINK",
                        severity=Severity.ERROR,
                        message=(
                            f"IN_CONTEXT_OF link from {src_node.node_type.value} "
                            f"'{src_node.node_id}' to {dst_node.node_type.value} "
                            f"'{dst_node.node_id}' violates GSN grammar."
                        ),
                        subject_id=src_node.node_id,
                    )
                )
                continue
            all_out[link.source_id].append(link.target_id)

    # 2. Detect cycles in SUPPORTED_BY graph
    cycles = _detect_cycles(support_out)
    cyclic_nodes: set[str] = set()
    for cycle in cycles:
        cyclic_nodes.update(cycle)
        issues.append(
            ValidationIssue(
                code="CIRCULAR_ARGUMENT",
                severity=Severity.ERROR,
                message=f"Circular SUPPORTED_BY argument detected: {' -> '.join(cycle)}.",
                subject_id=cycle[0],
            )
        )

    # 3. Root goals and reachability
    goal_ids = sorted(
        nid for nid, node in case.nodes.items() if node.node_type == NodeType.GOAL
    )
    root_goal_ids = tuple(nid for nid in goal_ids if not support_in[nid])

    if not root_goal_ids:
        issues.append(
            ValidationIssue(
                code="NO_ROOT_GOAL",
                severity=Severity.ERROR,
                message="Safety case has no top-level (root) GOAL node.",
                subject_id=case.case_id,
            )
        )
    elif len(root_goal_ids) > 1:
        issues.append(
            ValidationIssue(
                code="MULTIPLE_ROOT_GOALS",
                severity=Severity.WARNING,
                message=(
                    f"Safety case has multiple root goals: {', '.join(root_goal_ids)}."
                ),
                subject_id=case.case_id,
            )
        )

    reachable: set[str] = set()
    stack = list(root_goal_ids)
    while stack:
        curr = stack.pop()
        if curr in reachable:
            continue
        reachable.add(curr)
        for nxt in all_out.get(curr, []):
            if nxt not in reachable:
                stack.append(nxt)

    for nid in sorted(case.nodes):
        if nid not in reachable:
            issues.append(
                ValidationIssue(
                    code="ORPHAN_NODE",
                    severity=Severity.WARNING,
                    message=f"Node '{nid}' is not reachable from any root goal.",
                    subject_id=nid,
                )
            )

    # 4. Node-level checks (solutions & undeveloped goals/strategies)
    valid_solution_ids: set[str] = set()
    for nid in sorted(case.nodes):
        node = case.nodes[nid]
        if not node.statement.strip():
            issues.append(
                ValidationIssue(
                    code="EMPTY_STATEMENT",
                    severity=Severity.ERROR,
                    message=f"Node '{nid}' has an empty statement.",
                    subject_id=nid,
                )
            )

        if node.node_type == NodeType.SOLUTION:
            if not node.artifact_ref or not node.artifact_ref.strip():
                issues.append(
                    ValidationIssue(
                        code="MISSING_ARTIFACT_REF",
                        severity=Severity.ERROR,
                        message=f"Solution '{nid}' must specify an artifact_ref.",
                        subject_id=nid,
                    )
                )
            status = node.evidence_status or EvidenceStatus.PENDING
            expired = False
            if node.verified_at is not None:
                _parse_iso_date(node.verified_at, "verified_at", nid, issues)
            if node.expires_at is not None:
                exp_date = _parse_iso_date(node.expires_at, "expires_at", nid, issues)
                if exp_date is not None and ref_date is not None and exp_date < ref_date:
                    expired = True
                    issues.append(
                        ValidationIssue(
                            code="EVIDENCE_EXPIRED",
                            severity=Severity.ERROR,
                            message=(
                                f"Solution '{nid}' expired on {node.expires_at} "
                                f"(reference date {effective_ref_str})."
                            ),
                            subject_id=nid,
                        )
                    )
            if status != EvidenceStatus.VERIFIED:
                issues.append(
                    ValidationIssue(
                        code="EVIDENCE_NOT_VERIFIED",
                        severity=Severity.ERROR,
                        message=(
                            f"Solution '{nid}' has status {status.value}; "
                            "must be VERIFIED."
                        ),
                        subject_id=nid,
                    )
                )
            elif not expired and node.artifact_ref and node.artifact_ref.strip():
                valid_solution_ids.add(nid)

        elif node.node_type in (NodeType.GOAL, NodeType.STRATEGY):
            children = support_out[nid]
            if node.undeveloped:
                issues.append(
                    ValidationIssue(
                        code="UNDEVELOPED_NODE",
                        severity=Severity.WARNING,
                        message=f"{node.node_type.value} '{nid}' is marked undeveloped.",
                        subject_id=nid,
                    )
                )
            elif not children:
                issues.append(
                    ValidationIssue(
                        code="UNSUPPORTED_CLAIM",
                        severity=Severity.ERROR,
                        message=(
                            f"{node.node_type.value} '{nid}' has no SUPPORTED_BY "
                            "children and is not marked undeveloped."
                        ),
                        subject_id=nid,
                    )
                )

    # 5. Bottom-up evidence grounding propagation
    grounded_memo: dict[str, bool] = {}

    def is_grounded(nid: str, visiting: set[str]) -> bool:
        if nid in grounded_memo:
            return grounded_memo[nid]
        if nid in visiting or nid in cyclic_nodes:
            grounded_memo[nid] = False
            return False

        node = case.nodes[nid]
        if node.node_type == NodeType.SOLUTION:
            result = nid in valid_solution_ids
            grounded_memo[nid] = result
            return result

        if node.node_type in (NodeType.GOAL, NodeType.STRATEGY):
            children = support_out[nid]
            if node.undeveloped or not children:
                grounded_memo[nid] = False
                return False
            visiting.add(nid)
            result = all(is_grounded(child, visiting) for child in children)
            visiting.remove(nid)
            grounded_memo[nid] = result
            return result

        grounded_memo[nid] = False
        return False

    grounded_goals = tuple(nid for nid in goal_ids if is_grounded(nid, set()))
    ungrounded_goals = tuple(nid for nid in goal_ids if nid not in grounded_goals)
    grounded_ratio = (
        round(len(grounded_goals) / len(goal_ids), 4) if goal_ids else 0.0
    )

    # Helper: collect all reachable SOLUTION nodes under a given node via SUPPORTED_BY
    def reachable_solutions(start_id: str) -> set[str]:
        found: set[str] = set()
        seen: set[str] = set()
        work = [start_id]
        while work:
            curr = work.pop()
            if curr in seen or curr not in case.nodes:
                continue
            seen.add(curr)
            if case.nodes[curr].node_type == NodeType.SOLUTION:
                found.add(curr)
            else:
                for nxt in support_out.get(curr, []):
                    if nxt not in seen:
                        work.append(nxt)
        return found

    # 6. Validate mitigations and hazard traceability
    for mid in sorted(case.mitigations):
        mit = case.mitigations[mid]
        if not mit.goal_ids:
            issues.append(
                ValidationIssue(
                    code="UNLINKED_MITIGATION",
                    severity=Severity.ERROR,
                    message=f"Mitigation '{mid}' is not linked to any GSN GOAL.",
                    subject_id=mid,
                )
            )
            continue
        for gid in mit.goal_ids:
            if gid not in case.nodes:
                issues.append(
                    ValidationIssue(
                        code="MITIGATION_UNKNOWN_GOAL",
                        severity=Severity.ERROR,
                        message=(
                            f"Mitigation '{mid}' references unknown goal '{gid}'."
                        ),
                        subject_id=mid,
                    )
                )
            elif case.nodes[gid].node_type != NodeType.GOAL:
                issues.append(
                    ValidationIssue(
                        code="MITIGATION_NON_GOAL_TARGET",
                        severity=Severity.ERROR,
                        message=(
                            f"Mitigation '{mid}' must reference a GOAL node, "
                            f"not {case.nodes[gid].node_type.value} '{gid}'."
                        ),
                        subject_id=mid,
                    )
                )

    hazard_traces: list[HazardTrace] = []
    for hid in sorted(case.hazards):
        hazard = case.hazards[hid]
        if not hazard.mitigation_ids:
            issues.append(
                ValidationIssue(
                    code="UNMITIGATED_HAZARD",
                    severity=Severity.ERROR,
                    message=(
                        f"Hazard '{hid}' ({hazard.severity.value}) has no "
                        "assigned mitigations."
                    ),
                    subject_id=hid,
                )
            )
            hazard_traces.append(
                HazardTrace(
                    hazard_id=hid,
                    severity=hazard.severity,
                    mitigation_ids=(),
                    goal_ids=(),
                    evidence_ids=(),
                    verified_evidence_ids=(),
                    fully_verified=False,
                )
            )
            continue

        linked_goals: set[str] = set()
        missing_mitigation = False
        for mid in hazard.mitigation_ids:
            if mid not in case.mitigations:
                missing_mitigation = True
                issues.append(
                    ValidationIssue(
                        code="HAZARD_UNKNOWN_MITIGATION",
                        severity=Severity.ERROR,
                        message=(
                            f"Hazard '{hid}' references unknown mitigation '{mid}'."
                        ),
                        subject_id=hid,
                    )
                )
                continue
            for gid in case.mitigations[mid].goal_ids:
                if gid in case.nodes and case.nodes[gid].node_type == NodeType.GOAL:
                    linked_goals.add(gid)

        evidence_ids: set[str] = set()
        for gid in linked_goals:
            evidence_ids.update(reachable_solutions(gid))
        verified_ids = evidence_ids & valid_solution_ids

        all_goals_grounded = (
            bool(linked_goals)
            and not missing_mitigation
            and all(gid in grounded_goals for gid in linked_goals)
        )

        if not all_goals_grounded:
            issues.append(
                ValidationIssue(
                    code="UNVERIFIED_HAZARD_MITIGATION",
                    severity=Severity.ERROR,
                    message=(
                        f"Hazard '{hid}' ({hazard.severity.value}) is not fully "
                        "grounded by verified mitigation evidence."
                    ),
                    subject_id=hid,
                )
            )

        hazard_traces.append(
            HazardTrace(
                hazard_id=hid,
                severity=hazard.severity,
                mitigation_ids=tuple(sorted(hazard.mitigation_ids)),
                goal_ids=tuple(sorted(linked_goals)),
                evidence_ids=tuple(sorted(evidence_ids)),
                verified_evidence_ids=tuple(sorted(verified_ids)),
                fully_verified=all_goals_grounded,
            )
        )

    has_errors = any(issue.severity == Severity.ERROR for issue in issues)
    return ValidationReport(
        case_id=case.case_id,
        valid=not has_errors,
        root_goal_ids=root_goal_ids,
        node_count=len(case.nodes),
        link_count=len(case.links),
        hazard_count=len(case.hazards),
        grounded_goals=grounded_goals,
        ungrounded_goals=ungrounded_goals,
        grounded_ratio=grounded_ratio,
        issues=tuple(issues),
        hazard_traces=tuple(hazard_traces),
    )


def build_demo_safety_case() -> SafetyCase:
    """Build a complete, valid GSN safety case for an autonomous braking controller."""
    case = SafetyCase(
        case_id="SC-AEB-001",
        title="Autonomous Emergency Braking (AEB) Safety Case",
        reference_date="2026-06-01",
    )

    nodes = [
        GSNNode(
            node_id="G1",
            node_type=NodeType.GOAL,
            statement="AEB controller operates within acceptable risk across its ODD.",
        ),
        GSNNode(
            node_id="C1",
            node_type=NodeType.CONTEXT,
            statement="ODD: Urban roads <= 50 km/h, dry or wet asphalt, daylight.",
        ),
        GSNNode(
            node_id="A1",
            node_type=NodeType.ASSUMPTION,
            statement="Brake-by-wire hydraulic actuator maintains nominal pressure.",
        ),
        GSNNode(
            node_id="S1",
            node_type=NodeType.STRATEGY,
            statement="Argument over all identified perception and actuation hazards.",
        ),
        GSNNode(
            node_id="J1",
            node_type=NodeType.JUSTIFICATION,
            statement="Hazard list derived from ISO 26262 HARA and STPA review.",
        ),
        GSNNode(
            node_id="G2",
            node_type=NodeType.GOAL,
            statement="Missed-obstacle false-negative rate stays below 1e-5 per hour.",
        ),
        GSNNode(
            node_id="G3",
            node_type=NodeType.GOAL,
            statement="Spurious braking false-positive rate stays below 1e-4 per hour.",
        ),
        GSNNode(
            node_id="Sn1",
            node_type=NodeType.SOLUTION,
            statement="Closed-course radar+camera fusion recall test report.",
            artifact_ref="artifacts/aeb_recall_report_v2.4.pdf",
            evidence_status=EvidenceStatus.VERIFIED,
            verified_at="2026-03-15",
            expires_at="2027-03-15",
        ),
        GSNNode(
            node_id="Sn2",
            node_type=NodeType.SOLUTION,
            statement="Dual-channel radar cross-check fault-injection verification log.",
            artifact_ref="artifacts/aeb_false_positive_hil_v2.4.json",
            evidence_status=EvidenceStatus.VERIFIED,
            verified_at="2026-04-01",
            expires_at="2027-04-01",
        ),
    ]
    for node in nodes:
        case.add_node(node)

    links = [
        GSNLink("G1", "C1", LinkType.IN_CONTEXT_OF),
        GSNLink("G1", "A1", LinkType.IN_CONTEXT_OF),
        GSNLink("G1", "S1", LinkType.SUPPORTED_BY),
        GSNLink("S1", "J1", LinkType.IN_CONTEXT_OF),
        GSNLink("S1", "G2", LinkType.SUPPORTED_BY),
        GSNLink("S1", "G3", LinkType.SUPPORTED_BY),
        GSNLink("G2", "Sn1", LinkType.SUPPORTED_BY),
        GSNLink("G3", "Sn2", LinkType.SUPPORTED_BY),
    ]
    for link in links:
        case.add_link(link)

    case.add_mitigation(
        Mitigation(
            mitigation_id="M1",
            description="Redundant radar-camera sensor fusion with conservative TTC threshold.",
            goal_ids=("G2",),
        )
    )
    case.add_mitigation(
        Mitigation(
            mitigation_id="M2",
            description="Dual-channel confirmation gate before full deceleration command.",
            goal_ids=("G3",),
        )
    )

    case.add_hazard(
        Hazard(
            hazard_id="H1",
            description="Failure to brake for stationary pedestrian in lane.",
            severity=HazardSeverity.CATASTROPHIC,
            mitigation_ids=("M1",),
        )
    )
    case.add_hazard(
        Hazard(
            hazard_id="H2",
            description="Uncommanded emergency braking in moving traffic.",
            severity=HazardSeverity.CRITICAL,
            mitigation_ids=("M2",),
        )
    )

    return case
