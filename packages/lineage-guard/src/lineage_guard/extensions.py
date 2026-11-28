"""Extended lineage analysis: multi-hop cycle detection, staleness propagation,
schema evolution breaking-change detection, Graphviz DOT export, and benchmarking.
"""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
import time
from typing import Any, Sequence

from .core import (
    ColumnSpec,
    DatasetSlice,
    FreshnessPolicy,
    ProvenanceNode,
    SchemaContract,
    parse_utc_timestamp,
    validate_slice,
)

# Safe widening transitions when allow_safe_widening=True.
_SAFE_DTYPE_WIDENING: frozenset[tuple[str, str]] = frozenset(
    {
        ("int", "float"),
    }
)

_KIND_SHAPES: dict[str, str] = {
    "source": "cylinder",
    "transform": "box",
    "snapshot": "folder",
    "index": "hexagon",
}


@dataclass(frozen=True)
class CycleReport:
    """Result of deterministic multi-hop cycle analysis on a provenance graph."""

    has_cycles: bool
    cycles: tuple[tuple[str, ...], ...]
    cyclic_node_ids: tuple[str, ...]
    cyclic_edges: tuple[tuple[str, str], ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "has_cycles": self.has_cycles,
            "cycle_count": len(self.cycles),
            "cycles": [list(c) for c in self.cycles],
            "cyclic_node_ids": list(self.cyclic_node_ids),
            "cyclic_edges": [list(e) for e in self.cyclic_edges],
        }


@dataclass(frozen=True)
class NodeStaleness:
    """Per-node direct and multi-hop propagated staleness status."""

    node_id: str
    kind: str
    direct_age_hours: float
    effective_age_hours: float
    is_directly_stale: bool
    is_propagated_stale: bool
    stale_hop_distance: int | None
    stale_ancestors: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class StalenessPropagationReport:
    """Multi-hop upstream staleness propagation report across a provenance DAG."""

    evaluated_at: str
    max_upstream_age_hours: float
    has_cycles: bool
    directly_stale_ids: tuple[str, ...]
    propagated_stale_ids: tuple[str, ...]
    fresh_ids: tuple[str, ...]
    max_effective_age_hours: float
    nodes: dict[str, NodeStaleness]
    blast_radius: dict[str, tuple[str, ...]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "evaluated_at": self.evaluated_at,
            "max_upstream_age_hours": self.max_upstream_age_hours,
            "has_cycles": self.has_cycles,
            "directly_stale_ids": list(self.directly_stale_ids),
            "propagated_stale_ids": list(self.propagated_stale_ids),
            "fresh_ids": list(self.fresh_ids),
            "max_effective_age_hours": self.max_effective_age_hours,
            "nodes": {nid: info.to_dict() for nid, info in sorted(self.nodes.items())},
            "blast_radius": {
                nid: list(targets) for nid, targets in sorted(self.blast_radius.items())
            },
        }


@dataclass(frozen=True)
class SchemaChange:
    """Single column or contract-level evolution change."""

    code: str
    severity: str  # "BREAKING" | "WARNING" | "NON_BREAKING"
    column: str | None
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SchemaEvolutionReport:
    """Compatibility assessment between two versions of a SchemaContract."""

    old_contract_id: str
    old_version: str
    new_contract_id: str
    new_version: str
    compatible: bool
    breaking_count: int
    warning_count: int
    non_breaking_count: int
    recommended_bump: str  # "major" | "minor" | "patch"
    changes: tuple[SchemaChange, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "old_contract_id": self.old_contract_id,
            "old_version": self.old_version,
            "new_contract_id": self.new_contract_id,
            "new_version": self.new_version,
            "compatible": self.compatible,
            "breaking_count": self.breaking_count,
            "warning_count": self.warning_count,
            "non_breaking_count": self.non_breaking_count,
            "recommended_bump": self.recommended_bump,
            "changes": [c.to_dict() for c in self.changes],
        }


def _build_graph_maps(
    nodes: Sequence[ProvenanceNode],
) -> tuple[dict[str, ProvenanceNode], dict[str, list[str]], dict[str, list[str]]]:
    """Build node_map, forward adjacency (upstream -> downstream), and reverse adjacency."""
    node_map: dict[str, ProvenanceNode] = {}
    for node in nodes:
        if node.node_id not in node_map:
            node_map[node.node_id] = node

    downstream: dict[str, list[str]] = {nid: [] for nid in node_map}
    upstream: dict[str, list[str]] = {nid: [] for nid in node_map}

    for nid in sorted(node_map.keys()):
        node = node_map[nid]
        seen_up: set[str] = set()
        for up_id in node.upstream_ids:
            if up_id in node_map and up_id not in seen_up:
                seen_up.add(up_id)
                upstream[nid].append(up_id)
                downstream[up_id].append(nid)

    for nid in node_map:
        downstream[nid].sort()
        upstream[nid].sort()

    return node_map, downstream, upstream


def _canonicalize_cycle(cycle: list[str]) -> tuple[str, ...]:
    """Rotate a cycle (without repeating the start node) so the lexicographically smallest node is first."""
    if not cycle:
        return ()
    min_idx = min(range(len(cycle)), key=lambda i: cycle[i])
    rotated = cycle[min_idx:] + cycle[:min_idx]
    return tuple(rotated + [rotated[0]])


def detect_lineage_cycles(
    graph: DatasetSlice | Sequence[ProvenanceNode],
) -> CycleReport:
    """Detect all multi-hop cycles in a provenance graph deterministically.

    Uses iterative Tarjan's strongly connected components to isolate cyclic subgraphs
    and extracts deterministic elementary cycles (upstream -> downstream direction)
    without risk of Python recursion limit errors on deep graphs.
    """
    nodes = graph.provenance_graph if isinstance(graph, DatasetSlice) else graph
    node_map, downstream, _ = _build_graph_maps(nodes)

    # Iterative Tarjan's SCC algorithm
    index_counter = 0
    indices: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    sccs: list[list[str]] = []

    for root in sorted(node_map.keys()):
        if root in indices:
            continue
        # Call stack frames: (node_id, next_neighbor_index)
        call_stack: list[tuple[str, int]] = [(root, 0)]
        indices[root] = lowlink[root] = index_counter
        index_counter += 1
        stack.append(root)
        on_stack.add(root)

        while call_stack:
            v, ni = call_stack[-1]
            neighbors = downstream[v]
            if ni < len(neighbors):
                call_stack[-1] = (v, ni + 1)
                w = neighbors[ni]
                if w not in indices:
                    indices[w] = lowlink[w] = index_counter
                    index_counter += 1
                    stack.append(w)
                    on_stack.add(w)
                    call_stack.append((w, 0))
                elif w in on_stack:
                    if indices[w] < lowlink[v]:
                        lowlink[v] = indices[w]
            else:
                call_stack.pop()
                if lowlink[v] == indices[v]:
                    comp: list[str] = []
                    while True:
                        w = stack.pop()
                        on_stack.remove(w)
                        comp.append(w)
                        if w == v:
                            break
                    sccs.append(comp)
                if call_stack:
                    parent = call_stack[-1][0]
                    if lowlink[v] < lowlink[parent]:
                        lowlink[parent] = lowlink[v]

    cyclic_nodes_set: set[str] = set()
    cyclic_edges_set: set[tuple[str, str]] = set()
    found_cycles: set[tuple[str, ...]] = set()

    for comp in sccs:
        comp_set = set(comp)
        if len(comp) == 1:
            nid = comp[0]
            if nid in downstream[nid]:
                cyclic_nodes_set.add(nid)
                cyclic_edges_set.add((nid, nid))
                found_cycles.add((nid, nid))
            continue

        # Multi-node SCC: every node and intra-SCC edge participates in at least one cycle.
        cyclic_nodes_set.update(comp_set)
        for u in comp_set:
            for v in downstream[u]:
                if v in comp_set:
                    cyclic_edges_set.add((u, v))

        # Extract deterministic elementary cycles within this SCC (bounded to keep worst-case fast).
        sorted_comp = sorted(comp_set)
        max_cycles_per_scc = 64
        scc_cycles_found = 0
        for start in sorted_comp:
            if scc_cycles_found >= max_cycles_per_scc:
                break
            # Iterative DFS from `start` only visiting nodes >= `start` to avoid duplicates.
            dfs_stack: list[tuple[str, list[str], set[str], int]] = [
                (start, [start], {start}, 0)
            ]
            while dfs_stack and scc_cycles_found < max_cycles_per_scc:
                curr, path, in_path, idx = dfs_stack[-1]
                nbrs = [n for n in downstream[curr] if n in comp_set and n >= start]
                if idx < len(nbrs):
                    dfs_stack[-1] = (curr, path, in_path, idx + 1)
                    nxt = nbrs[idx]
                    if nxt == start:
                        found_cycles.add(_canonicalize_cycle(path))
                        scc_cycles_found += 1
                    elif nxt not in in_path:
                        dfs_stack.append((nxt, path + [nxt], in_path | {nxt}, 0))
                else:
                    dfs_stack.pop()

    sorted_cycles = tuple(sorted(found_cycles))
    return CycleReport(
        has_cycles=bool(cyclic_nodes_set),
        cycles=sorted_cycles,
        cyclic_node_ids=tuple(sorted(cyclic_nodes_set)),
        cyclic_edges=tuple(sorted(cyclic_edges_set)),
    )


def propagate_upstream_staleness(
    graph: DatasetSlice | Sequence[ProvenanceNode],
    policy: FreshnessPolicy,
    evaluated_at: str | None = None,
) -> StalenessPropagationReport:
    """Propagate upstream staleness downstream across multiple hops in a provenance DAG.

    A node is marked `is_directly_stale` when its own age exceeds
    `policy.max_upstream_age_hours`. Staleness then propagates along all directed
    `upstream -> downstream` edges so downstream transforms/snapshots/indices inherit
    the oldest ancestor's effective age and record all stale ancestors plus minimum
    hop distance from any directly stale node. Handles cycles safely without hanging.
    """
    eval_dt = (
        parse_utc_timestamp(evaluated_at)
        if evaluated_at is not None
        else datetime.now(timezone.utc)
    )
    eval_iso = eval_dt.isoformat().replace("+00:00", "Z")

    nodes = graph.provenance_graph if isinstance(graph, DatasetSlice) else graph
    node_map, downstream, upstream = _build_graph_maps(nodes)
    cycle_report = detect_lineage_cycles(nodes)

    direct_age: dict[str, float] = {}
    directly_stale: set[str] = set()
    for nid, node in node_map.items():
        node_dt = parse_utc_timestamp(node.produced_at)
        age_hours = round((eval_dt - node_dt).total_seconds() / 3600.0, 4)
        direct_age[nid] = age_hours
        if age_hours > policy.max_upstream_age_hours:
            directly_stale.add(nid)

    # Propagate effective age using Bellman-Ford / fixed-point relaxation (cycle-safe).
    effective_age: dict[str, float] = dict(direct_age)
    work_queue: deque[str] = deque(sorted(node_map.keys()))
    in_queue: set[str] = set(node_map.keys())
    while work_queue:
        u = work_queue.popleft()
        in_queue.remove(u)
        u_eff = effective_age[u]
        for v in downstream[u]:
            if u_eff > effective_age[v]:
                effective_age[v] = u_eff
                if v not in in_queue:
                    work_queue.append(v)
                    in_queue.add(v)

    # Multi-source BFS from each directly stale node to compute stale ancestors,
    # blast radius, and minimum hop distance.
    stale_ancestors: dict[str, set[str]] = {nid: set() for nid in node_map}
    hop_distance: dict[str, int | None] = {nid: None for nid in node_map}
    blast_radius: dict[str, tuple[str, ...]] = {}

    for stale_root in sorted(directly_stale):
        visited_dist: dict[str, int] = {stale_root: 0}
        q: deque[str] = deque([stale_root])
        impacted: list[str] = []
        while q:
            curr = q.popleft()
            dist = visited_dist[curr]
            if hop_distance[curr] is None or dist < hop_distance[curr]:
                hop_distance[curr] = dist
            if curr != stale_root:
                stale_ancestors[curr].add(stale_root)
                impacted.append(curr)
            for nxt in downstream[curr]:
                if nxt not in visited_dist:
                    visited_dist[nxt] = dist + 1
                    q.append(nxt)
        blast_radius[stale_root] = tuple(sorted(impacted))

    node_reports: dict[str, NodeStaleness] = {}
    propagated_only: list[str] = []
    fresh: list[str] = []
    max_eff = 0.0

    for nid in sorted(node_map.keys()):
        eff = effective_age[nid]
        if eff > max_eff:
            max_eff = eff
        is_dir = nid in directly_stale
        is_prop = bool(stale_ancestors[nid])
        if not is_dir and is_prop:
            propagated_only.append(nid)
        elif not is_dir and not is_prop:
            fresh.append(nid)

        node_reports[nid] = NodeStaleness(
            node_id=nid,
            kind=node_map[nid].kind,
            direct_age_hours=direct_age[nid],
            effective_age_hours=eff,
            is_directly_stale=is_dir,
            is_propagated_stale=is_prop,
            stale_hop_distance=hop_distance[nid],
            stale_ancestors=tuple(sorted(stale_ancestors[nid])),
        )

    return StalenessPropagationReport(
        evaluated_at=eval_iso,
        max_upstream_age_hours=policy.max_upstream_age_hours,
        has_cycles=cycle_report.has_cycles,
        directly_stale_ids=tuple(sorted(directly_stale)),
        propagated_stale_ids=tuple(propagated_only),
        fresh_ids=tuple(fresh),
        max_effective_age_hours=round(max_eff, 4),
        nodes=node_reports,
        blast_radius=blast_radius,
    )


def detect_schema_evolution(
    old_contract: SchemaContract,
    new_contract: SchemaContract,
    *,
    allow_safe_widening: bool = False,
) -> SchemaEvolutionReport:
    """Detect breaking and non-breaking schema evolution between two contracts."""
    changes: list[SchemaChange] = []
    old_cols = {c.name: c for c in old_contract.columns}
    new_cols = {c.name: c for c in new_contract.columns}

    all_names = sorted(set(old_cols.keys()) | set(new_cols.keys()))

    for name in all_names:
        in_old = name in old_cols
        in_new = name in new_cols

        if in_old and not in_new:
            old_col = old_cols[name]
            changes.append(
                SchemaChange(
                    code="COLUMN_REMOVED",
                    severity="BREAKING",
                    column=name,
                    message=f"Column {name!r} (dtype={old_col.dtype!r}) was removed.",
                    details={
                        "old_dtype": old_col.dtype,
                        "old_required": old_col.required,
                        "old_nullable": old_col.nullable,
                    },
                )
            )
            continue

        if not in_old and in_new:
            new_col = new_cols[name]
            if new_col.required:
                changes.append(
                    SchemaChange(
                        code="REQUIRED_COLUMN_ADDED",
                        severity="BREAKING",
                        column=name,
                        message=(
                            f"Required column {name!r} (dtype={new_col.dtype!r}) was added; "
                            "existing slices without it will fail validation."
                        ),
                        details={
                            "new_dtype": new_col.dtype,
                            "new_nullable": new_col.nullable,
                        },
                    )
                )
            else:
                changes.append(
                    SchemaChange(
                        code="OPTIONAL_COLUMN_ADDED",
                        severity="NON_BREAKING",
                        column=name,
                        message=f"Optional column {name!r} (dtype={new_col.dtype!r}) was added.",
                        details={
                            "new_dtype": new_col.dtype,
                            "new_nullable": new_col.nullable,
                        },
                    )
                )
            continue

        old_col = old_cols[name]
        new_col = new_cols[name]

        if old_col.dtype != new_col.dtype:
            is_safe_widen = (
                allow_safe_widening
                and (old_col.dtype, new_col.dtype) in _SAFE_DTYPE_WIDENING
            )
            if is_safe_widen:
                changes.append(
                    SchemaChange(
                        code="DTYPE_SAFE_WIDENING",
                        severity="WARNING",
                        column=name,
                        message=(
                            f"Column {name!r} dtype widened from {old_col.dtype!r} "
                            f"to {new_col.dtype!r}."
                        ),
                        details={"old_dtype": old_col.dtype, "new_dtype": new_col.dtype},
                    )
                )
            else:
                changes.append(
                    SchemaChange(
                        code="DTYPE_INCOMPATIBLE_CHANGE",
                        severity="BREAKING",
                        column=name,
                        message=(
                            f"Column {name!r} dtype changed from {old_col.dtype!r} "
                            f"to {new_col.dtype!r}."
                        ),
                        details={"old_dtype": old_col.dtype, "new_dtype": new_col.dtype},
                    )
                )

        if old_col.nullable and not new_col.nullable:
            changes.append(
                SchemaChange(
                    code="NULLABILITY_TIGHTENED",
                    severity="BREAKING",
                    column=name,
                    message=f"Column {name!r} changed from nullable to non-nullable.",
                    details={"old_nullable": True, "new_nullable": False},
                )
            )
        elif not old_col.nullable and new_col.nullable:
            changes.append(
                SchemaChange(
                    code="NULLABILITY_LOOSENED",
                    severity="NON_BREAKING",
                    column=name,
                    message=f"Column {name!r} changed from non-nullable to nullable.",
                    details={"old_nullable": False, "new_nullable": True},
                )
            )

        if not old_col.required and new_col.required:
            changes.append(
                SchemaChange(
                    code="REQUIREDNESS_TIGHTENED",
                    severity="BREAKING",
                    column=name,
                    message=f"Column {name!r} changed from optional to required.",
                    details={"old_required": False, "new_required": True},
                )
            )
        elif old_col.required and not new_col.required:
            changes.append(
                SchemaChange(
                    code="REQUIREDNESS_LOOSENED",
                    severity="NON_BREAKING",
                    column=name,
                    message=f"Column {name!r} changed from required to optional.",
                    details={"old_required": True, "new_required": False},
                )
            )

    if old_contract.allow_extra_columns and not new_contract.allow_extra_columns:
        changes.append(
            SchemaChange(
                code="EXTRA_COLUMNS_DISALLOWED",
                severity="BREAKING",
                column=None,
                message="Contract tightened allow_extra_columns from True to False.",
                details={"old_allow_extra_columns": True, "new_allow_extra_columns": False},
            )
        )
    elif not old_contract.allow_extra_columns and new_contract.allow_extra_columns:
        changes.append(
            SchemaChange(
                code="EXTRA_COLUMNS_ALLOWED",
                severity="NON_BREAKING",
                column=None,
                message="Contract loosened allow_extra_columns from False to True.",
                details={"old_allow_extra_columns": False, "new_allow_extra_columns": True},
            )
        )

    breaking_count = sum(1 for c in changes if c.severity == "BREAKING")
    warning_count = sum(1 for c in changes if c.severity == "WARNING")
    non_breaking_count = sum(1 for c in changes if c.severity == "NON_BREAKING")

    if breaking_count > 0:
        recommended_bump = "major"
    elif non_breaking_count > 0 or warning_count > 0:
        recommended_bump = "minor"
    else:
        recommended_bump = "patch"

    return SchemaEvolutionReport(
        old_contract_id=old_contract.contract_id,
        old_version=old_contract.version,
        new_contract_id=new_contract.contract_id,
        new_version=new_contract.version,
        compatible=breaking_count == 0,
        breaking_count=breaking_count,
        warning_count=warning_count,
        non_breaking_count=non_breaking_count,
        recommended_bump=recommended_bump,
        changes=tuple(changes),
    )


def _escape_dot_string(value: str) -> str:
    """Escape a string for safe inclusion inside Graphviz DOT double quotes."""
    return (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", "\\r")
        .replace("\n", "\\n")
    )


def export_lineage_dot(
    graph: DatasetSlice | Sequence[ProvenanceNode],
    *,
    staleness_report: StalenessPropagationReport | None = None,
    cycle_report: CycleReport | None = None,
    graph_name: str | None = None,
) -> str:
    """Export a provenance graph as a deterministic Graphviz DOT digraph.

    Highlights directly stale nodes (red), propagated-stale nodes (amber),
    fresh nodes (green), cyclic nodes/edges, and the slice leaf node.
    """
    is_slice = isinstance(graph, DatasetSlice)
    nodes = graph.provenance_graph if is_slice else graph
    leaf_id = graph.leaf_node_id if is_slice else None
    resolved_name = graph_name or (graph.slice_id if is_slice else "lineage_dag")

    node_map, downstream, _ = _build_graph_maps(nodes)
    resolved_cycles = cycle_report if cycle_report is not None else detect_lineage_cycles(nodes)
    cyclic_nodes = set(resolved_cycles.cyclic_node_ids)
    cyclic_edges = set(resolved_cycles.cyclic_edges)

    lines: list[str] = [
        f'digraph "{_escape_dot_string(resolved_name)}" {{',
        "  rankdir=LR;",
        '  node [style="filled", fontname="Helvetica", fontsize=10];',
        '  edge [fontname="Helvetica", fontsize=9];',
    ]

    for nid in sorted(node_map.keys()):
        node = node_map[nid]
        shape = _KIND_SHAPES.get(node.kind, "box")
        digest_short = node.digest[:14] if node.digest else "no-digest"

        label_parts = [nid, f"kind={node.kind}", f"digest={digest_short}"]
        if leaf_id is not None and nid == leaf_id:
            label_parts[0] = f"{nid} [LEAF]"

        fillcolor = "#e2e8f0"
        color = "#475569"
        penwidth = "1.2"

        if staleness_report is not None and nid in staleness_report.nodes:
            info = staleness_report.nodes[nid]
            label_parts.append(
                f"age={info.direct_age_hours:.1f}h (eff={info.effective_age_hours:.1f}h)"
            )
            if info.is_directly_stale:
                fillcolor = "#fecaca"
                color = "#dc2626"
                penwidth = "2.2"
            elif info.is_propagated_stale:
                fillcolor = "#fef08a"
                color = "#ca8a04"
                penwidth = "1.8"
            else:
                fillcolor = "#dcfce7"
                color = "#16a34a"

        if nid in cyclic_nodes:
            color = "#dc2626"
            penwidth = "2.5"
            label_parts.append("CYCLE")

        label = "\\n".join(_escape_dot_string(part) for part in label_parts)
        node_esc = _escape_dot_string(nid)
        lines.append(
            f'  "{node_esc}" [label="{label}", shape="{shape}", '
            f'fillcolor="{fillcolor}", color="{color}", penwidth={penwidth}];'
        )

    for u in sorted(downstream.keys()):
        u_esc = _escape_dot_string(u)
        for v in downstream[u]:
            v_esc = _escape_dot_string(v)
            if (u, v) in cyclic_edges:
                lines.append(
                    f'  "{u_esc}" -> "{v_esc}" [color="#dc2626", style="dashed", label="cycle"];'
                )
            else:
                lines.append(f'  "{u_esc}" -> "{v_esc}";')

    lines.append("}")
    return "\n".join(lines) + "\n"


def run_benchmark(
    *,
    num_layers: int = 20,
    width: int = 10,
    num_columns: int = 40,
) -> dict[str, Any]:
    """Run a deterministic scale/stress benchmark across all lineage-guard engines."""
    t0 = time.perf_counter()

    eval_dt = datetime(2026, 6, 15, 12, 0, 0, tzinfo=timezone.utc)
    eval_iso = eval_dt.isoformat().replace("+00:00", "Z")

    # 1. Build a deterministic multi-hop layered DAG (num_layers * width nodes)
    #    with stale sources in layer 0 so staleness propagates across all hops.
    dag_nodes: list[ProvenanceNode] = []
    for layer in range(num_layers):
        for col in range(width):
            nid = f"L{layer:02d}_N{col:02d}"
            if layer == 0:
                kind = "source"
                # Make col 0 and col 1 stale (72h old), rest fresh (20h old)
                age_h = 72.0 if col < 2 else 20.0
                ups: tuple[str, ...] = ()
            elif layer == num_layers - 1:
                kind = "index"
                age_h = 1.0
                ups = (
                    f"L{layer - 1:02d}_N{col:02d}",
                    f"L{layer - 1:02d}_N{(col + 1) % width:02d}",
                )
            else:
                kind = "transform" if layer % 2 == 1 else "snapshot"
                age_h = max(1.5, float(num_layers - layer))
                ups = (
                    f"L{layer - 1:02d}_N{col:02d}",
                    f"L{layer - 1:02d}_N{(col + 1) % width:02d}",
                )
            prod_iso = (
                (eval_dt - timedelta(hours=age_h))
                .isoformat()
                .replace("+00:00", "Z")
            )
            dag_nodes.append(
                ProvenanceNode(
                    node_id=nid,
                    kind=kind,
                    digest=f"sha256:{layer:02d}{col:02d}deadbeef",
                    produced_at=prod_iso,
                    upstream_ids=ups,
                )
            )

    leaf_id = f"L{num_layers - 1:02d}_N00"
    columns_v1 = tuple(
        ColumnSpec(
            name=f"col_{i:02d}",
            dtype="int" if i % 3 == 0 else ("float" if i % 3 == 1 else "string"),
            nullable=(i % 2 == 0),
            required=True,
        )
        for i in range(num_columns)
    )
    contract_v1 = SchemaContract(
        contract_id="bench-corpus",
        version="1.0.0",
        columns=columns_v1,
        allow_extra_columns=False,
    )
    # Build evolved contract with breaking & non-breaking changes
    evolved_cols: list[ColumnSpec] = []
    for i, col in enumerate(columns_v1):
        if i == 0:
            continue  # removed column (BREAKING)
        if i == 1:
            evolved_cols.append(
                ColumnSpec(name=col.name, dtype="string", nullable=col.nullable, required=True)
            )  # incompatible dtype change (BREAKING)
        elif i == 2:
            evolved_cols.append(
                ColumnSpec(name=col.name, dtype=col.dtype, nullable=False, required=True)
            )  # nullability tightened (BREAKING)
        else:
            evolved_cols.append(col)
    evolved_cols.append(
        ColumnSpec(name="extra_optional", dtype="json", nullable=True, required=False)
    )
    contract_v2 = SchemaContract(
        contract_id="bench-corpus",
        version="2.0.0",
        columns=tuple(evolved_cols),
        allow_extra_columns=False,
    )

    schema_observed = {
        c.name: {"dtype": c.dtype, "null_ratio": 0.0} for c in columns_v1
    }
    policy = FreshnessPolicy(
        max_slice_age_hours=24.0,
        max_upstream_age_hours=48.0,
        max_clock_skew_seconds=300.0,
        min_row_count=100,
    )
    bench_slice = DatasetSlice(
        slice_id="bench-slice-200",
        purpose="retrieval",
        schema_columns=schema_observed,
        produced_at=(eval_dt - timedelta(hours=1)).isoformat().replace("+00:00", "Z"),
        row_count=50_000,
        provenance_graph=tuple(dag_nodes),
        leaf_node_id=leaf_id,
    )

    t_val_start = time.perf_counter()
    validation_report = validate_slice(bench_slice, contract_v1, policy, evaluated_at=eval_iso)
    t_val_ms = (time.perf_counter() - t_val_start) * 1000.0

    t_prop_start = time.perf_counter()
    staleness_report = propagate_upstream_staleness(bench_slice, policy, evaluated_at=eval_iso)
    t_prop_ms = (time.perf_counter() - t_prop_start) * 1000.0

    # 2. Multi-hop cycle detection stress case (3-hop + 5-hop cycles)
    cyclic_nodes = list(dag_nodes[:40])
    # Inject a 4-hop cycle: L00_N00 -> L01_N00 -> L02_N00 -> L03_N00 -> L00_N00
    cyclic_nodes[0] = ProvenanceNode(
        node_id="L00_N00",
        kind="source",
        digest="sha256:cyc0",
        produced_at=dag_nodes[0].produced_at,
        upstream_ids=("L03_N00",),
    )
    t_cyc_start = time.perf_counter()
    cycle_report = detect_lineage_cycles(cyclic_nodes)
    t_cyc_ms = (time.perf_counter() - t_cyc_start) * 1000.0

    # 3. Schema evolution detection
    t_evo_start = time.perf_counter()
    evolution_report = detect_schema_evolution(contract_v1, contract_v2)
    t_evo_ms = (time.perf_counter() - t_evo_start) * 1000.0

    # 4. Graphviz DOT export
    t_dot_start = time.perf_counter()
    dot_output = export_lineage_dot(bench_slice, staleness_report=staleness_report)
    t_dot_ms = (time.perf_counter() - t_dot_start) * 1000.0

    total_ms = (time.perf_counter() - t0) * 1000.0
    total_nodes = len(dag_nodes)

    return {
        "benchmark": "lineage-guard-scale",
        "dag_nodes": total_nodes,
        "dag_layers": num_layers,
        "schema_columns": num_columns,
        "timings_ms": {
            "validate_slice": round(t_val_ms, 3),
            "propagate_staleness": round(t_prop_ms, 3),
            "detect_cycles": round(t_cyc_ms, 3),
            "schema_evolution": round(t_evo_ms, 3),
            "export_dot": round(t_dot_ms, 3),
            "total": round(total_ms, 3),
        },
        "receipts": {
            "validation_allowed": validation_report.allowed,
            "directly_stale_nodes": len(staleness_report.directly_stale_ids),
            "propagated_stale_nodes": len(staleness_report.propagated_stale_ids),
            "max_effective_age_hours": staleness_report.max_effective_age_hours,
            "cycles_detected": len(cycle_report.cycles),
            "cyclic_nodes_count": len(cycle_report.cyclic_node_ids),
            "schema_compatible": evolution_report.compatible,
            "breaking_changes": evolution_report.breaking_count,
            "recommended_bump": evolution_report.recommended_bump,
            "dot_bytes": len(dot_output.encode("utf-8")),
            "nodes_per_sec": round(total_nodes / max(total_ms / 1000.0, 1e-6), 1),
        },
    }
