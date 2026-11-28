"""Cascading right-to-be-forgotten (RTBF) propagation planner and benchmark utilities."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import hashlib
import json
import time
from typing import Any, Sequence

from .core import ConsentLineageLedger, format_utc_timestamp, parse_utc_timestamp

ARTIFACT_KIND_TO_CATEGORY: dict[str, str] = {
    "raw_record": "dataset",
    "cohort_extract": "dataset",
    "feature_store": "dataset",
    "dataset": "dataset",
    "chunk": "chunk",
    "embedding_index": "chunk",
    "fine_tuned_checkpoint": "checkpoint",
    "model_artifact": "checkpoint",
    "lora_adapter": "checkpoint",
}

VALID_ARTIFACT_KINDS = frozenset(ARTIFACT_KIND_TO_CATEGORY.keys())

REMEDIATION_ACTION_BY_CATEGORY: dict[str, str] = {
    "dataset": "PURGE_DATASET",
    "chunk": "DELETE_CHUNK_AND_REINDEX",
    "checkpoint": "UNLEARN_OR_RETRAIN_CHECKPOINT",
}

DEFAULT_COST_BY_CATEGORY: dict[str, float] = {
    "dataset": 1.0,
    "chunk": 2.5,
    "checkpoint": 25.0,
}


def _plan_digest(payload: dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class RTBFArtifact:
    """A dataset, retrieval chunk, or fine-tuned checkpoint tracked for RTBF propagation."""

    artifact_id: str
    artifact_kind: str
    created_at: str
    parent_ids: tuple[str, ...] = ()
    subject_ids: tuple[str, ...] = ()
    purged_at: str | None = None
    remediation_cost: float | None = None
    purpose: str = "general"

    def __post_init__(self) -> None:
        if not self.artifact_id.strip():
            raise ValueError("artifact_id must be non-empty.")

        normalized_kind = self.artifact_kind.strip().lower()
        if normalized_kind not in VALID_ARTIFACT_KINDS:
            raise ValueError(
                f"Invalid artifact_kind {self.artifact_kind!r}; "
                f"expected one of {sorted(VALID_ARTIFACT_KINDS)}."
            )
        object.__setattr__(self, "artifact_kind", normalized_kind)

        normalized_purpose = self.purpose.strip().lower()
        if not normalized_purpose:
            raise ValueError("purpose must be non-empty.")
        object.__setattr__(self, "purpose", normalized_purpose)

        created_dt = parse_utc_timestamp(self.created_at)
        object.__setattr__(self, "created_at", format_utc_timestamp(created_dt))

        parents = tuple(dict.fromkeys(p.strip() for p in self.parent_ids if p.strip()))
        subjects = tuple(sorted({s.strip() for s in self.subject_ids if s.strip()}))
        if self.artifact_id in parents:
            raise ValueError("An artifact cannot list itself as a parent.")
        object.__setattr__(self, "parent_ids", parents)
        object.__setattr__(self, "subject_ids", subjects)

        if self.purged_at is not None:
            purged_dt = parse_utc_timestamp(self.purged_at)
            if purged_dt < created_dt:
                raise ValueError("purged_at cannot precede created_at.")
            object.__setattr__(self, "purged_at", format_utc_timestamp(purged_dt))

        if self.remediation_cost is not None:
            if self.remediation_cost < 0:
                raise ValueError("remediation_cost must be non-negative.")
            object.__setattr__(self, "remediation_cost", float(self.remediation_cost))

    @property
    def category(self) -> str:
        return ARTIFACT_KIND_TO_CATEGORY[self.artifact_kind]

    @property
    def effective_cost(self) -> float:
        if self.remediation_cost is not None:
            return self.remediation_cost
        return DEFAULT_COST_BY_CATEGORY[self.category]

    def is_purged(self, as_of: str) -> bool:
        if self.purged_at is None:
            return False
        return parse_utc_timestamp(self.purged_at) <= parse_utc_timestamp(as_of)


@dataclass(frozen=True)
class RevocationOrder:
    """Right-to-be-forgotten revocation order for a data subject."""

    order_id: str
    subject_id: str
    revoked_at: str
    reason: str = "right_to_be_forgotten"
    purposes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.order_id.strip():
            raise ValueError("order_id must be non-empty.")
        if not self.subject_id.strip():
            raise ValueError("subject_id must be non-empty.")
        revoked_dt = parse_utc_timestamp(self.revoked_at)
        object.__setattr__(self, "revoked_at", format_utc_timestamp(revoked_dt))
        cleaned_purposes = tuple(
            sorted({p.strip().lower() for p in self.purposes if p and p.strip()})
        )
        object.__setattr__(self, "purposes", cleaned_purposes)

    def applies_to_purpose(self, purpose: str) -> bool:
        if not self.purposes:
            return True
        return purpose.strip().lower() in self.purposes

    def is_effective(self, as_of: str) -> bool:
        return parse_utc_timestamp(self.revoked_at) <= parse_utc_timestamp(as_of)


@dataclass(frozen=True)
class TaintedArtifact:
    """Downstream artifact tainted by one or more revoked consent orders."""

    artifact_id: str
    artifact_kind: str
    category: str
    taint_depth: int
    tainted_by_subjects: tuple[str, ...]
    taint_paths: tuple[tuple[str, ...], ...]
    remediation_action: str
    priority: str
    sla_deadline: str
    overdue: bool
    estimated_remediation_cost: float
    already_purged: bool


@dataclass(frozen=True)
class ErasureWave:
    """Topological execution wave of independent RTBF remediation tasks."""

    wave_index: int
    category_focus: tuple[str, ...]
    artifact_ids: tuple[str, ...]
    depends_on_waves: tuple[int, ...]
    estimated_wave_cost: float


@dataclass(frozen=True)
class CascadingRTBFPlan:
    """Complete deterministic plan for cascading right-to-be-forgotten erasure."""

    as_of: str
    sla_hours: int
    revoked_subjects: tuple[str, ...]
    tainted_datasets: tuple[str, ...]
    tainted_chunks: tuple[str, ...]
    tainted_checkpoints: tuple[str, ...]
    tainted_artifacts: tuple[TaintedArtifact, ...]
    execution_waves: tuple[ErasureWave, ...]
    total_tainted: int
    active_tainted: int
    already_purged_count: int
    overdue_count: int
    total_estimated_cost: float
    plan_digest: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


class RTBFPropagationPlanner:
    """Cascading right-to-be-forgotten planner across datasets, chunks, and checkpoints."""

    def __init__(self) -> None:
        self._artifacts: dict[str, RTBFArtifact] = {}
        self._created_dt: dict[str, datetime] = {}
        self._purged_dt: dict[str, datetime | None] = {}
        self._children: dict[str, list[str]] = {}
        self._revocations: dict[str, RevocationOrder] = {}

    @property
    def artifacts(self) -> dict[str, RTBFArtifact]:
        return dict(self._artifacts)

    @property
    def revocations(self) -> dict[str, RevocationOrder]:
        return dict(self._revocations)

    def register_artifact(self, artifact: RTBFArtifact) -> RTBFArtifact:
        """Register an artifact in the lineage DAG, enforcing causal creation order."""
        if artifact.artifact_id in self._artifacts:
            raise ValueError(f"Duplicate artifact_id: {artifact.artifact_id!r}")

        artifact_created = parse_utc_timestamp(artifact.created_at)
        for parent_id in artifact.parent_ids:
            if parent_id not in self._artifacts:
                raise ValueError(
                    f"Parent artifact {parent_id!r} must be registered before "
                    f"{artifact.artifact_id!r}."
                )
            if artifact_created < self._created_dt[parent_id]:
                raise ValueError(
                    f"Child artifact {artifact.artifact_id!r} created_at "
                    f"({artifact.created_at}) precedes parent {parent_id!r} created_at "
                    f"({self._artifacts[parent_id].created_at})."
                )

        self._artifacts[artifact.artifact_id] = artifact
        self._created_dt[artifact.artifact_id] = artifact_created
        self._purged_dt[artifact.artifact_id] = (
            parse_utc_timestamp(artifact.purged_at)
            if artifact.purged_at is not None
            else None
        )
        self._children.setdefault(artifact.artifact_id, [])
        for parent_id in artifact.parent_ids:
            self._children.setdefault(parent_id, []).append(artifact.artifact_id)
            self._children[parent_id].sort()

        return artifact

    def record_revocation(self, order: RevocationOrder) -> RevocationOrder:
        """Record a subject's right-to-be-forgotten revocation order."""
        if order.order_id in self._revocations:
            raise ValueError(f"Duplicate order_id: {order.order_id!r}")
        self._revocations[order.order_id] = order
        return order

    def mark_purged(self, artifact_id: str, purged_at: str) -> RTBFArtifact:
        """Mark an artifact as purged, unlearned, or deleted at a UTC timestamp."""
        if artifact_id not in self._artifacts:
            raise KeyError(f"Unknown artifact_id: {artifact_id!r}")
        existing = self._artifacts[artifact_id]
        updated = RTBFArtifact(
            artifact_id=existing.artifact_id,
            artifact_kind=existing.artifact_kind,
            created_at=existing.created_at,
            parent_ids=existing.parent_ids,
            subject_ids=existing.subject_ids,
            purged_at=purged_at,
            remediation_cost=existing.remediation_cost,
            purpose=existing.purpose,
        )
        self._artifacts[artifact_id] = updated
        self._purged_dt[artifact_id] = (
            parse_utc_timestamp(updated.purged_at)
            if updated.purged_at is not None
            else None
        )
        return updated

    @classmethod
    def from_ledger(cls, ledger: ConsentLineageLedger) -> RTBFPropagationPlanner:
        """Hydrate an RTBFPropagationPlanner from an existing ConsentLineageLedger."""
        planner = cls()
        nodes = ledger.nodes

        # Register nodes in topological order so parents precede children.
        in_degree: dict[str, int] = {
            nid: len(node.parent_ids) for nid, node in nodes.items()
        }
        children_map: dict[str, list[str]] = {nid: [] for nid in nodes}
        for nid, node in nodes.items():
            for pid in node.parent_ids:
                children_map[pid].append(nid)

        ready = deque(sorted(nid for nid, deg in in_degree.items() if deg == 0))
        while ready:
            nid = ready.popleft()
            node = nodes[nid]
            planner.register_artifact(
                RTBFArtifact(
                    artifact_id=node.node_id,
                    artifact_kind=node.node_type,
                    created_at=node.created_at,
                    parent_ids=node.parent_ids,
                    subject_ids=node.patient_ids,
                    purged_at=node.purged_at,
                    purpose=node.purpose,
                )
            )
            for child_id in sorted(children_map[nid]):
                in_degree[child_id] -= 1
                if in_degree[child_id] == 0:
                    ready.append(child_id)

        for grant in sorted(ledger.grants.values(), key=lambda g: g.grant_id):
            if grant.revoked_at is not None:
                planner.record_revocation(
                    RevocationOrder(
                        order_id=f"rev-{grant.grant_id}",
                        subject_id=grant.patient_id,
                        revoked_at=grant.revoked_at,
                        reason=grant.revocation_reason or "patient_request",
                        purposes=grant.purposes,
                    )
                )

        return planner

    def _edge_propagates_taint(self, parent_id: str, child_id: str) -> bool:
        """Return True if parent_id can causally taint child_id.

        If parent_id was already purged at or before child_id was created,
        child_id was built from clean/rebuilt data and does not inherit taint
        from parent_id. Otherwise, taint cascades even if parent_id was purged
        after child_id was materialized.
        """
        parent_purged = self._purged_dt[parent_id]
        if parent_purged is None:
            return True
        return self._created_dt[child_id] < parent_purged

    def plan_propagation(
        self,
        as_of: str,
        sla_hours: int = 72,
        subject_ids: Sequence[str] | None = None,
    ) -> CascadingRTBFPlan:
        """Compute every downstream dataset, chunk, and checkpoint tainted by revocations."""
        if sla_hours <= 0:
            raise ValueError("sla_hours must be a positive integer.")

        as_of_dt = parse_utc_timestamp(as_of)
        as_of_norm = format_utc_timestamp(as_of_dt)

        subject_filter = (
            {s.strip() for s in subject_ids if s.strip()}
            if subject_ids is not None
            else None
        )

        # Group effective revocation orders per subject.
        orders_by_subject: dict[str, list[RevocationOrder]] = {}
        for order in self._revocations.values():
            if not order.is_effective(as_of_norm):
                continue
            if subject_filter is not None and order.subject_id not in subject_filter:
                continue
            orders_by_subject.setdefault(order.subject_id, []).append(order)

        revoked_subjects = tuple(sorted(orders_by_subject.keys()))

        # Index artifacts by subject_id for fast seeding.
        seeds_by_subject: dict[str, list[str]] = {}
        for artifact_id, artifact in self._artifacts.items():
            for subj in artifact.subject_ids:
                if subj in orders_by_subject:
                    seeds_by_subject.setdefault(subj, []).append(artifact_id)

        # Track per-artifact taint metadata across all revoked subjects.
        artifact_subjects: dict[str, set[str]] = {}
        artifact_paths: dict[str, set[tuple[str, ...]]] = {}
        artifact_min_depth: dict[str, int] = {}
        taint_edges: set[tuple[str, str]] = set()
        subject_earliest_revoked: dict[str, datetime] = {}

        for subj in revoked_subjects:
            orders = orders_by_subject[subj]
            earliest_dt = min(parse_utc_timestamp(o.revoked_at) for o in orders)
            subject_earliest_revoked[subj] = earliest_dt

            visited: dict[str, tuple[str, ...]] = {}
            queue: deque[tuple[str, tuple[str, ...]]] = deque()

            for seed_id in sorted(seeds_by_subject.get(subj, ())):
                seed_artifact = self._artifacts[seed_id]
                if any(o.applies_to_purpose(seed_artifact.purpose) for o in orders):
                    path = (seed_id,)
                    visited[seed_id] = path
                    queue.append((seed_id, path))

            while queue:
                current_id, path = queue.popleft()
                for child_id in self._children.get(current_id, ()):
                    if not self._edge_propagates_taint(current_id, child_id):
                        continue
                    taint_edges.add((current_id, child_id))
                    if child_id not in visited:
                        child_path = path + (child_id,)
                        visited[child_id] = child_path
                        queue.append((child_id, child_path))

            for aid, path in visited.items():
                artifact_subjects.setdefault(aid, set()).add(subj)
                artifact_paths.setdefault(aid, set()).add(path)
                depth = len(path) - 1
                prev_depth = artifact_min_depth.get(aid)
                if prev_depth is None or depth < prev_depth:
                    artifact_min_depth[aid] = depth

        tainted_records: list[TaintedArtifact] = []
        tainted_datasets: list[str] = []
        tainted_chunks: list[str] = []
        tainted_checkpoints: list[str] = []

        for aid in sorted(
            artifact_subjects.keys(),
            key=lambda item: (artifact_min_depth[item], item),
        ):
            artifact = self._artifacts[aid]
            subjects = tuple(sorted(artifact_subjects[aid]))
            paths = tuple(sorted(artifact_paths[aid], key=lambda p: (len(p), p)))
            purged_dt = self._purged_dt[aid]
            already_purged = purged_dt is not None and purged_dt <= as_of_dt

            earliest_revoked = min(subject_earliest_revoked[s] for s in subjects)
            sla_deadline_dt = earliest_revoked + timedelta(hours=sla_hours)
            sla_deadline_str = format_utc_timestamp(sla_deadline_dt)
            overdue = (not already_purged) and (as_of_dt > sla_deadline_dt)

            category = artifact.category
            if already_purged:
                action = "ALREADY_PURGED"
                priority = "DONE"
                cost = 0.0
            else:
                action = REMEDIATION_ACTION_BY_CATEGORY[category]
                if overdue or category == "checkpoint":
                    priority = "CRITICAL"
                elif category == "chunk":
                    priority = "HIGH"
                else:
                    priority = "MEDIUM"
                cost = round(artifact.effective_cost, 4)

            if category == "dataset":
                tainted_datasets.append(aid)
            elif category == "chunk":
                tainted_chunks.append(aid)
            else:
                tainted_checkpoints.append(aid)

            tainted_records.append(
                TaintedArtifact(
                    artifact_id=aid,
                    artifact_kind=artifact.artifact_kind,
                    category=category,
                    taint_depth=artifact_min_depth[aid],
                    tainted_by_subjects=subjects,
                    taint_paths=paths,
                    remediation_action=action,
                    priority=priority,
                    sla_deadline=sla_deadline_str,
                    overdue=overdue,
                    estimated_remediation_cost=cost,
                    already_purged=already_purged,
                )
            )

        # Build topological execution waves for active (non-purged) tainted artifacts.
        active_ids = {rec.artifact_id for rec in tainted_records if not rec.already_purged}
        active_by_id = {rec.artifact_id: rec for rec in tainted_records if not rec.already_purged}

        in_degree: dict[str, int] = {aid: 0 for aid in active_ids}
        active_children: dict[str, list[str]] = {aid: [] for aid in active_ids}
        active_parents: dict[str, list[str]] = {aid: [] for aid in active_ids}

        for parent_id, child_id in sorted(taint_edges):
            if parent_id in active_ids and child_id in active_ids:
                active_children[parent_id].append(child_id)
                active_parents[child_id].append(parent_id)
                in_degree[child_id] += 1

        waves: list[ErasureWave] = []
        wave_of: dict[str, int] = {}
        current_layer = sorted(aid for aid, deg in in_degree.items() if deg == 0)

        while current_layer:
            wave_idx = len(waves)
            dep_waves: set[int] = set()
            categories: set[str] = set()
            wave_cost = 0.0

            for aid in current_layer:
                wave_of[aid] = wave_idx
                rec = active_by_id[aid]
                categories.add(rec.category)
                wave_cost += rec.estimated_remediation_cost
                for pid in active_parents[aid]:
                    dep_waves.add(wave_of[pid])

            waves.append(
                ErasureWave(
                    wave_index=wave_idx,
                    category_focus=tuple(sorted(categories)),
                    artifact_ids=tuple(current_layer),
                    depends_on_waves=tuple(sorted(dep_waves)),
                    estimated_wave_cost=round(wave_cost, 4),
                )
            )

            next_layer_set: set[str] = set()
            for aid in current_layer:
                for child_id in active_children[aid]:
                    in_degree[child_id] -= 1
                    if in_degree[child_id] == 0:
                        next_layer_set.add(child_id)
            current_layer = sorted(next_layer_set)

        total_tainted = len(tainted_records)
        active_tainted = len(active_ids)
        already_purged_count = total_tainted - active_tainted
        overdue_count = sum(1 for rec in tainted_records if rec.overdue)
        total_cost = round(sum(rec.estimated_remediation_cost for rec in tainted_records), 4)

        digest_payload = {
            "as_of": as_of_norm,
            "sla_hours": sla_hours,
            "revoked_subjects": revoked_subjects,
            "tainted_datasets": sorted(tainted_datasets),
            "tainted_chunks": sorted(tainted_chunks),
            "tainted_checkpoints": sorted(tainted_checkpoints),
            "tainted_artifacts": [asdict(r) for r in tainted_records],
            "execution_waves": [asdict(w) for w in waves],
        }
        digest = _plan_digest(digest_payload)

        return CascadingRTBFPlan(
            as_of=as_of_norm,
            sla_hours=sla_hours,
            revoked_subjects=revoked_subjects,
            tainted_datasets=tuple(sorted(tainted_datasets)),
            tainted_chunks=tuple(sorted(tainted_chunks)),
            tainted_checkpoints=tuple(sorted(tainted_checkpoints)),
            tainted_artifacts=tuple(tainted_records),
            execution_waves=tuple(waves),
            total_tainted=total_tainted,
            active_tainted=active_tainted,
            already_purged_count=already_purged_count,
            overdue_count=overdue_count,
            total_estimated_cost=total_cost,
            plan_digest=digest,
        )

    def verify_erasure_complete(
        self,
        as_of: str,
        subject_ids: Sequence[str] | None = None,
    ) -> bool:
        """Return True when no active downstream artifacts remain tainted."""
        plan = self.plan_propagation(as_of=as_of, subject_ids=subject_ids)
        return plan.active_tainted == 0


def run_rtbf_benchmark(
    num_datasets: int = 120,
    chunks_per_dataset: int = 4,
    num_checkpoints: int = 60,
    num_subjects: int = 300,
    revoked_count: int = 30,
) -> dict[str, Any]:
    """Run a fast, deterministic scale benchmark for cascading RTBF propagation."""
    if num_datasets <= 0 or chunks_per_dataset <= 0 or num_checkpoints <= 0:
        raise ValueError("Benchmark counts must be positive integers.")
    if num_subjects <= 0 or revoked_count <= 0 or revoked_count > num_subjects:
        raise ValueError("revoked_count must be between 1 and num_subjects.")

    t0 = time.perf_counter()
    planner = RTBFPropagationPlanner()
    edge_count = 0

    # Layer 0: datasets containing deterministic subject slices.
    for d_idx in range(num_datasets):
        s_start = (d_idx * 5) % num_subjects
        subjects = tuple(f"S-{(s_start + k) % num_subjects:04d}" for k in range(5))
        planner.register_artifact(
            RTBFArtifact(
                artifact_id=f"ds_{d_idx:04d}",
                artifact_kind="dataset",
                created_at="2026-01-01T00:00:00Z",
                subject_ids=subjects,
                purpose="training",
            )
        )

    # Layer 1: retrieval/training chunks derived from 1-2 datasets (diamond merges).
    chunk_ids: list[str] = []
    for d_idx in range(num_datasets):
        for c_idx in range(chunks_per_dataset):
            cid = f"chunk_{d_idx:04d}_{c_idx:02d}"
            parents = [f"ds_{d_idx:04d}"]
            if c_idx % 2 == 1:
                parents.append(f"ds_{(d_idx + 1) % num_datasets:04d}")
            edge_count += len(parents)
            planner.register_artifact(
                RTBFArtifact(
                    artifact_id=cid,
                    artifact_kind="chunk",
                    created_at="2026-01-05T00:00:00Z",
                    parent_ids=tuple(parents),
                    purpose="training",
                )
            )
            chunk_ids.append(cid)

    # Layer 2: base fine-tuned checkpoints derived from chunk windows.
    base_ckpts = num_checkpoints // 2
    for m_idx in range(base_ckpts):
        step = max(1, len(chunk_ids) // max(1, base_ckpts))
        start = (m_idx * step) % len(chunk_ids)
        parents = tuple(
            chunk_ids[(start + k) % len(chunk_ids)] for k in range(min(4, len(chunk_ids)))
        )
        edge_count += len(parents)
        planner.register_artifact(
            RTBFArtifact(
                artifact_id=f"ckpt_base_{m_idx:03d}",
                artifact_kind="fine_tuned_checkpoint",
                created_at="2026-01-10T00:00:00Z",
                parent_ids=parents,
                purpose="training",
            )
        )

    # Layer 3: downstream LoRA/DPO checkpoints derived from base checkpoints + fresh chunks.
    for m_idx in range(num_checkpoints - base_ckpts):
        base_parent = f"ckpt_base_{m_idx % max(1, base_ckpts):03d}"
        chunk_parent = chunk_ids[(m_idx * 7) % len(chunk_ids)]
        edge_count += 2
        planner.register_artifact(
            RTBFArtifact(
                artifact_id=f"ckpt_ft_{m_idx:03d}",
                artifact_kind="fine_tuned_checkpoint",
                created_at="2026-01-15T00:00:00Z",
                parent_ids=(base_parent, chunk_parent),
                purpose="training",
            )
        )

    # Purge a subset of root datasets AFTER chunks were created (taint must still cascade).
    for d_idx in range(0, num_datasets, 10):
        planner.mark_purged(f"ds_{d_idx:04d}", "2026-02-02T00:00:00Z")

    # Record deterministic revocations.
    for r_idx in range(revoked_count):
        subj = f"S-{(r_idx * (num_subjects // revoked_count)) % num_subjects:04d}"
        planner.record_revocation(
            RevocationOrder(
                order_id=f"rtbf-{r_idx:04d}",
                subject_id=subj,
                revoked_at="2026-02-01T00:00:00Z",
                reason="gdpr_article_17",
            )
        )

    t1 = time.perf_counter()
    plan = planner.plan_propagation(as_of="2026-02-05T00:00:00Z", sla_hours=72)
    t2 = time.perf_counter()

    build_ms = round((t1 - t0) * 1000.0, 3)
    plan_ms = round((t2 - t1) * 1000.0, 3)
    total_ms = round((t2 - t0) * 1000.0, 3)
    total_artifacts = len(planner.artifacts)
    artifacts_per_sec = round(
        total_artifacts / max((t2 - t1), 1e-6), 1
    )

    return {
        "benchmark": "cascading_rtbf_propagation",
        "deterministic": True,
        "scale": {
            "total_artifacts": total_artifacts,
            "total_edges": edge_count,
            "total_subjects": num_subjects,
            "revoked_subjects": len(plan.revoked_subjects),
        },
        "results": {
            "total_tainted": plan.total_tainted,
            "active_tainted": plan.active_tainted,
            "already_purged": plan.already_purged_count,
            "tainted_datasets": len(plan.tainted_datasets),
            "tainted_chunks": len(plan.tainted_chunks),
            "tainted_checkpoints": len(plan.tainted_checkpoints),
            "execution_waves": len(plan.execution_waves),
            "overdue_count": plan.overdue_count,
            "total_estimated_cost": plan.total_estimated_cost,
        },
        "performance": {
            "build_ms": build_ms,
            "plan_ms": plan_ms,
            "total_ms": total_ms,
            "artifacts_per_sec": artifacts_per_sec,
        },
        "plan_digest": plan.plan_digest,
    }
