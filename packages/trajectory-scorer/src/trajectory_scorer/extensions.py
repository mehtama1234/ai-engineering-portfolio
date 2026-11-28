"""Production extensions for trajectory-scorer:
- Tool-arg hash loop and oscillation detection
- Cost-weighted efficiency scoring (tokens + latency + budget)
- High-throughput failure-mode clustering across 1,000+ trajectories
- Deterministic scale benchmark
"""

from __future__ import annotations

import hashlib
import json
import random
import time
from collections import Counter
from dataclasses import dataclass
from typing import Any, Sequence

from .core import (
    EndStateSpec,
    ScoringConfig,
    StepStatus,
    Trajectory,
    TrajectoryScore,
    TrajectoryStep,
    WasteReport,
    _round4,
    analyze_waste,
    score_trajectory,
)


def _canonical_json(value: Any) -> str:
    """Serialize arbitrary tool arguments deterministically."""
    if not value and type(value) is dict:
        return "{}"
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def hash_tool_call(step: TrajectoryStep, args: Any = None) -> str:
    """Compute a deterministic 16-hex-char SHA-256 digest of a step's tool call and arguments.

    When explicit ``args`` are not provided, falls back to ``step.state_diff`` so
    identical action/target/payload invocations hash identically regardless of dict key order.
    """
    payload = step.state_diff if args is None else args
    canonical = f"{step.action.strip().lower()}|{step.target.strip()}|{_canonical_json(payload)}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True)
class OscillationSpan:
    """Detected repeating tool-arg hash pattern within a trajectory."""

    kind: str  # "stutter" | "oscillation" | "revisit"
    period: int
    repetitions: int
    step_indices: list[int]
    hashes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "period": self.period,
            "repetitions": self.repetitions,
            "step_indices": list(self.step_indices),
            "hashes": list(self.hashes),
        }


@dataclass(frozen=True)
class OscillationReport:
    """Summary of repeated tool-arg hash loops and oscillations."""

    total_steps: int
    unique_hashes: int
    repeat_hash_count: int
    oscillation_ratio: float
    max_period_detected: int
    spans: list[OscillationSpan]
    hash_frequencies: dict[str, int]
    step_hashes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_steps": self.total_steps,
            "unique_hashes": self.unique_hashes,
            "repeat_hash_count": self.repeat_hash_count,
            "oscillation_ratio": self.oscillation_ratio,
            "max_period_detected": self.max_period_detected,
            "spans": [span.to_dict() for span in self.spans],
            "hash_frequencies": dict(self.hash_frequencies),
            "step_hashes": list(self.step_hashes),
        }


def _resolve_step_args(
    step: TrajectoryStep,
    pos: int,
    tool_args: dict[int, Any] | Sequence[Any] | None,
) -> Any:
    if tool_args is None:
        return None
    if isinstance(tool_args, dict):
        return tool_args.get(step.step_index)
    if pos < len(tool_args):
        return tool_args[pos]
    return None


def detect_oscillations(
    trajectory: Trajectory,
    *,
    tool_args: dict[int, Any] | Sequence[Any] | None = None,
    max_period: int = 4,
    min_repeats: int = 2,
    min_stutter: int = 3,
) -> OscillationReport:
    """Detect tool-arg hash stutters, periodic oscillations, and non-adjacent revisits.

    - ``stutter``: same tool-arg hash repeated consecutively >= ``min_stutter`` times (period=1).
    - ``oscillation``: multi-step cycle of length 2..``max_period`` with >1 distinct hash
      repeated consecutively >= ``min_repeats`` times (e.g., A-B-A-B or A-B-C-A-B-C).
    - ``revisit``: same tool-arg hash recurring >= ``min_stutter`` times non-contiguously
      outside any already-flagged contiguous span.
    """
    if max_period < 1:
        raise ValueError("max_period must be >= 1")
    if min_repeats < 2:
        raise ValueError("min_repeats must be >= 2")
    if min_stutter < 2:
        raise ValueError("min_stutter must be >= 2")

    steps = trajectory.steps
    total_steps = len(steps)
    if total_steps == 0:
        return OscillationReport(
            total_steps=0,
            unique_hashes=0,
            repeat_hash_count=0,
            oscillation_ratio=0.0,
            max_period_detected=0,
            spans=[],
            hash_frequencies={},
            step_hashes=[],
        )

    step_hashes = [
        hash_tool_call(step, _resolve_step_args(step, pos, tool_args))
        for pos, step in enumerate(steps)
    ]

    counts = Counter(step_hashes)
    unique_hashes = len(counts)
    repeat_hash_count = total_steps - unique_hashes
    repeated_freqs = {h: c for h, c in sorted(counts.items()) if c > 1}

    spans: list[OscillationSpan] = []
    flagged_positions: set[int] = set()
    max_period_detected = 0

    pos = 0
    while pos < total_steps:
        # 1. Check period-1 stutter run: H, H, H...
        run_end = pos + 1
        while run_end < total_steps and step_hashes[run_end] == step_hashes[pos]:
            run_end += 1
        run_len = run_end - pos
        if run_len >= min_stutter:
            indices = [steps[i].step_index for i in range(pos, run_end)]
            spans.append(
                OscillationSpan(
                    kind="stutter",
                    period=1,
                    repetitions=run_len,
                    step_indices=indices,
                    hashes=[step_hashes[pos]],
                )
            )
            flagged_positions.update(range(pos, run_end))
            max_period_detected = max(max_period_detected, 1)
            pos = run_end
            continue

        # 2. Check periodic oscillation of period 2..max_period
        matched_osc = False
        upper_p = min(max_period, (total_steps - pos) // min_repeats)
        for period in range(2, upper_p + 1):
            pattern = step_hashes[pos : pos + period]
            if len(set(pattern)) <= 1:
                continue
            reps = 1
            cursor = pos + period
            while cursor + period <= total_steps and step_hashes[cursor : cursor + period] == pattern:
                reps += 1
                cursor += period
            if reps >= min_repeats:
                indices = [steps[i].step_index for i in range(pos, cursor)]
                spans.append(
                    OscillationSpan(
                        kind="oscillation",
                        period=period,
                        repetitions=reps,
                        step_indices=indices,
                        hashes=list(pattern),
                    )
                )
                flagged_positions.update(range(pos, cursor))
                max_period_detected = max(max_period_detected, period)
                pos = cursor
                matched_osc = True
                break

        if not matched_osc:
            pos += 1

    # 3. Check non-adjacent revisits for hashes not already explained by contiguous spans
    hash_to_unflagged: dict[str, list[int]] = {}
    for idx, h in enumerate(step_hashes):
        if idx not in flagged_positions:
            hash_to_unflagged.setdefault(h, []).append(idx)

    for h, positions in sorted(hash_to_unflagged.items()):
        if len(positions) >= min_stutter:
            indices = [steps[i].step_index for i in positions]
            spans.append(
                OscillationSpan(
                    kind="revisit",
                    period=0,
                    repetitions=len(positions),
                    step_indices=indices,
                    hashes=[h],
                )
            )
            flagged_positions.update(positions)

    oscillation_ratio = _round4(len(flagged_positions) / total_steps)
    return OscillationReport(
        total_steps=total_steps,
        unique_hashes=unique_hashes,
        repeat_hash_count=repeat_hash_count,
        oscillation_ratio=oscillation_ratio,
        max_period_detected=max_period_detected,
        spans=spans,
        hash_frequencies=repeated_freqs,
        step_hashes=step_hashes,
    )


@dataclass(frozen=True)
class CostModel:
    """Cost parameters and weights for cost-weighted efficiency scoring."""

    cost_per_1k_tokens: float = 0.003
    cost_per_second_latency: float = 0.0005
    budget_usd: float | None = None
    token_weight: float = 0.60
    latency_weight: float = 0.20
    step_weight: float = 0.20

    def __post_init__(self) -> None:
        if self.cost_per_1k_tokens < 0:
            raise ValueError("cost_per_1k_tokens must be >= 0")
        if self.cost_per_second_latency < 0:
            raise ValueError("cost_per_second_latency must be >= 0")
        if self.budget_usd is not None and self.budget_usd <= 0:
            raise ValueError("budget_usd must be > 0 when provided")
        for name, val in (
            ("token_weight", self.token_weight),
            ("latency_weight", self.latency_weight),
            ("step_weight", self.step_weight),
        ):
            if val < 0:
                raise ValueError(f"{name} must be >= 0")
        if (self.token_weight + self.latency_weight + self.step_weight) <= 0:
            raise ValueError("At least one cost efficiency weight must be > 0")

    def step_cost_usd(self, step: TrajectoryStep) -> float:
        return (step.tokens_used / 1000.0) * self.cost_per_1k_tokens + (
            step.latency_ms / 1000.0
        ) * self.cost_per_second_latency


@dataclass(frozen=True)
class CostEfficiencyReport:
    """Token, latency, and dollar cost-weighted efficiency analysis for a trajectory."""

    trajectory_id: str
    total_tokens: int
    wasted_tokens: int
    total_latency_ms: float
    wasted_latency_ms: float
    total_cost_usd: float
    wasted_cost_usd: float
    cost_waste_ratio: float
    budget_utilization: float | None
    cost_weighted_efficiency: float
    wasted_step_indices: list[int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "trajectory_id": self.trajectory_id,
            "total_tokens": self.total_tokens,
            "wasted_tokens": self.wasted_tokens,
            "total_latency_ms": self.total_latency_ms,
            "wasted_latency_ms": self.wasted_latency_ms,
            "total_cost_usd": self.total_cost_usd,
            "wasted_cost_usd": self.wasted_cost_usd,
            "cost_waste_ratio": self.cost_waste_ratio,
            "budget_utilization": self.budget_utilization,
            "cost_weighted_efficiency": self.cost_weighted_efficiency,
            "wasted_step_indices": list(self.wasted_step_indices),
        }


def score_cost_weighted_efficiency(
    trajectory: Trajectory,
    *,
    cost_model: CostModel | None = None,
    config: ScoringConfig | None = None,
    tool_args: dict[int, Any] | Sequence[Any] | None = None,
    waste_report: WasteReport | None = None,
    oscillation_report: OscillationReport | None = None,
) -> CostEfficiencyReport:
    """Compute a cost-weighted efficiency score combining dollar waste, latency waste, and step waste."""
    model = cost_model or CostModel()
    steps = trajectory.steps
    if not steps:
        return CostEfficiencyReport(
            trajectory_id=trajectory.trajectory_id,
            total_tokens=0,
            wasted_tokens=0,
            total_latency_ms=0.0,
            wasted_latency_ms=0.0,
            total_cost_usd=0.0,
            wasted_cost_usd=0.0,
            cost_waste_ratio=0.0,
            budget_utilization=0.0 if model.budget_usd is not None else None,
            cost_weighted_efficiency=0.0 if trajectory.optimal_steps else 1.0,
            wasted_step_indices=[],
        )

    waste = waste_report if waste_report is not None else analyze_waste(trajectory, config=config)
    osc = oscillation_report if oscillation_report is not None else detect_oscillations(trajectory, tool_args=tool_args)

    wasted_indices: set[int] = (
        set(waste.noop_step_indices)
        | set(waste.redundant_step_indices)
        | set(waste.reverted_step_indices)
    )
    for cycle in waste.loop_cycles:
        wasted_indices.update(cycle)

    # For oscillation/stutter/revisit spans, keep the initial occurrence and mark repeats as waste.
    for span in osc.spans:
        keep_count = span.period if span.period >= 1 else 1
        wasted_indices.update(span.step_indices[keep_count:])

    total_tokens = 0
    wasted_tokens = 0
    total_latency_ms = 0.0
    wasted_latency_ms = 0.0
    total_cost_usd = 0.0
    wasted_cost_usd = 0.0

    for step in steps:
        step_cost = model.step_cost_usd(step)
        total_tokens += step.tokens_used
        total_latency_ms += step.latency_ms
        total_cost_usd += step_cost
        if step.step_index in wasted_indices:
            wasted_tokens += step.tokens_used
            wasted_latency_ms += step.latency_ms
            wasted_cost_usd += step_cost

    cost_waste_ratio = (wasted_cost_usd / total_cost_usd) if total_cost_usd > 0.0 else waste.waste_ratio
    cost_component = max(0.0, 1.0 - cost_waste_ratio)

    budget_utilization: float | None = None
    if model.budget_usd is not None:
        budget_utilization = _round4(total_cost_usd / model.budget_usd)
        if total_cost_usd > model.budget_usd:
            cost_component *= model.budget_usd / total_cost_usd

    latency_component = (
        max(0.0, 1.0 - (wasted_latency_ms / total_latency_ms))
        if total_latency_ms > 0.0
        else 1.0
    )
    step_component = waste.efficiency_score

    weight_sum = model.token_weight + model.latency_weight + model.step_weight
    weighted_eff = (
        model.token_weight * cost_component
        + model.latency_weight * latency_component
        + model.step_weight * step_component
    ) / weight_sum

    return CostEfficiencyReport(
        trajectory_id=trajectory.trajectory_id,
        total_tokens=total_tokens,
        wasted_tokens=wasted_tokens,
        total_latency_ms=_round4(total_latency_ms),
        wasted_latency_ms=_round4(wasted_latency_ms),
        total_cost_usd=round(total_cost_usd, 6),
        wasted_cost_usd=round(wasted_cost_usd, 6),
        cost_waste_ratio=_round4(cost_waste_ratio),
        budget_utilization=budget_utilization,
        cost_weighted_efficiency=_round4(max(0.0, min(1.0, weighted_eff))),
        wasted_step_indices=sorted(wasted_indices),
    )


@dataclass(frozen=True)
class FailureCluster:
    """Cluster of trajectories sharing a root-cause failure mode signature."""

    cluster_id: str
    category: str
    dominant_error_code: str | None
    dominant_action: str | None
    count: int
    share_of_failures: float
    mean_overall_score: float
    mean_waste_ratio: float
    mean_oscillation_ratio: float
    sample_trajectory_ids: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "cluster_id": self.cluster_id,
            "category": self.category,
            "dominant_error_code": self.dominant_error_code,
            "dominant_action": self.dominant_action,
            "count": self.count,
            "share_of_failures": self.share_of_failures,
            "mean_overall_score": self.mean_overall_score,
            "mean_waste_ratio": self.mean_waste_ratio,
            "mean_oscillation_ratio": self.mean_oscillation_ratio,
            "sample_trajectory_ids": list(self.sample_trajectory_ids),
        }


@dataclass(frozen=True)
class FailureClusterReport:
    """Aggregated failure-mode clusters across a batch of trajectories."""

    total_trajectories: int
    failing_trajectories: int
    failure_rate: float
    cluster_count: int
    clusters: list[FailureCluster]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_trajectories": self.total_trajectories,
            "failing_trajectories": self.failing_trajectories,
            "failure_rate": self.failure_rate,
            "cluster_count": self.cluster_count,
            "clusters": [cluster.to_dict() for cluster in self.clusters],
        }


def _classify_failure_signature(
    trajectory: Trajectory,
    overall_score: float,
    end_passed: bool,
    forbidden_count: int,
    loop_count: int,
    cascading_failures: int,
    unrecovered_failures: int,
    osc_ratio: float,
    has_periodic_oscillation: bool,
) -> tuple[str, str | None, str | None]:
    """Determine (category, dominant_error_code, dominant_action) for a failing trajectory."""
    error_counts: Counter[str] = Counter()
    fail_action_counts: Counter[str] = Counter()
    all_action_counts: Counter[str] = Counter()
    timeout_count = 0
    blocked_count = 0

    for step in trajectory.steps:
        act = step.action.strip().lower()
        all_action_counts[act] += 1
        if step.status.is_failure:
            fail_action_counts[act] += 1
            if step.error_code:
                error_counts[step.error_code] += 1
            if step.status == StepStatus.TIMEOUT:
                timeout_count += 1
            elif step.status == StepStatus.BLOCKED:
                blocked_count += 1

    if forbidden_count > 0:
        category = "forbidden_violation"
    elif cascading_failures > 0 and not has_periodic_oscillation:
        category = "cascading_error"
    elif osc_ratio >= 0.35 or loop_count > 0:
        category = "oscillation_loop"
    elif timeout_count > 0 and unrecovered_failures > 0:
        category = "timeout_stall"
    elif blocked_count > 0 and unrecovered_failures > 0:
        category = "blocked_permission"
    elif unrecovered_failures > 0:
        category = "unrecovered_error"
    elif not end_passed:
        category = "incomplete_end_state"
    else:
        category = "waste_overrun"

    dominant_error = (
        sorted(error_counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        if error_counts
        else None
    )
    action_source = fail_action_counts if fail_action_counts else all_action_counts
    dominant_action = (
        sorted(action_source.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        if action_source
        else None
    )
    return (category, dominant_error, dominant_action)


def cluster_failure_modes(
    items: Sequence[tuple[Trajectory, EndStateSpec]],
    *,
    config: ScoringConfig | None = None,
    score_threshold: float = 0.70,
    max_samples_per_cluster: int = 5,
    precomputed_scores: Sequence[TrajectoryScore] | None = None,
    precomputed_oscillations: Sequence[OscillationReport] | None = None,
) -> FailureClusterReport:
    """Cluster failing trajectories into deterministic root-cause failure modes in O(N) time."""
    if not (0.0 <= score_threshold <= 1.0):
        raise ValueError("score_threshold must be between 0.0 and 1.0")
    if max_samples_per_cluster < 1:
        raise ValueError("max_samples_per_cluster must be >= 1")

    total = len(items)
    if precomputed_scores is not None and len(precomputed_scores) != total:
        raise ValueError("precomputed_scores length must match items length")
    if precomputed_oscillations is not None and len(precomputed_oscillations) != total:
        raise ValueError("precomputed_oscillations length must match items length")

    if total == 0:
        return FailureClusterReport(
            total_trajectories=0,
            failing_trajectories=0,
            failure_rate=0.0,
            cluster_count=0,
            clusters=[],
        )

    # bucket key: (category, dominant_error_code, dominant_action)
    buckets: dict[tuple[str, str | None, str | None], dict[str, Any]] = {}
    failing_count = 0

    for idx, (traj, spec) in enumerate(items):
        sc = (
            precomputed_scores[idx]
            if precomputed_scores is not None
            else score_trajectory(traj, spec, config=config)
        )
        is_failing = (not sc.end_state.passed) or (sc.overall_score < score_threshold)
        if not is_failing:
            continue

        failing_count += 1
        osc = (
            precomputed_oscillations[idx]
            if precomputed_oscillations is not None
            else detect_oscillations(traj)
        )
        sig = _classify_failure_signature(
            trajectory=traj,
            overall_score=sc.overall_score,
            end_passed=sc.end_state.passed,
            forbidden_count=len(sc.end_state.forbidden_violations),
            loop_count=len(sc.waste.loop_cycles),
            cascading_failures=sc.recovery.cascading_failures,
            unrecovered_failures=sc.recovery.unrecovered_failures,
            osc_ratio=osc.oscillation_ratio,
            has_periodic_oscillation=any(s.kind == "oscillation" for s in osc.spans),
        )
        bucket = buckets.get(sig)
        if bucket is None:
            bucket = {
                "count": 0,
                "score_sum": 0.0,
                "waste_sum": 0.0,
                "osc_sum": 0.0,
                "samples": [],
            }
            buckets[sig] = bucket
        bucket["count"] += 1
        bucket["score_sum"] += sc.overall_score
        bucket["waste_sum"] += sc.waste.waste_ratio
        bucket["osc_sum"] += osc.oscillation_ratio
        if len(bucket["samples"]) < max_samples_per_cluster:
            bucket["samples"].append(traj.trajectory_id)

    clusters: list[FailureCluster] = []
    sorted_buckets = sorted(
        buckets.items(),
        key=lambda kv: (-kv[1]["count"], kv[0][0], kv[0][1] or "", kv[0][2] or ""),
    )
    for (category, err_code, action), data in sorted_buckets:
        cnt = data["count"]
        err_part = err_code or "none"
        act_part = action or "none"
        cluster_id = f"{category}:{err_part}:{act_part}"
        clusters.append(
            FailureCluster(
                cluster_id=cluster_id,
                category=category,
                dominant_error_code=err_code,
                dominant_action=action,
                count=cnt,
                share_of_failures=_round4(cnt / failing_count) if failing_count else 0.0,
                mean_overall_score=_round4(data["score_sum"] / cnt),
                mean_waste_ratio=_round4(data["waste_sum"] / cnt),
                mean_oscillation_ratio=_round4(data["osc_sum"] / cnt),
                sample_trajectory_ids=data["samples"],
            )
        )

    return FailureClusterReport(
        total_trajectories=total,
        failing_trajectories=failing_count,
        failure_rate=_round4(failing_count / total),
        cluster_count=len(clusters),
        clusters=clusters,
    )


def generate_synthetic_corpus(
    num_trajectories: int = 1200,
    seed: int = 42,
) -> list[tuple[Trajectory, EndStateSpec]]:
    """Deterministically generate a realistic corpus of agent trajectories for scale testing."""
    if num_trajectories < 1:
        raise ValueError("num_trajectories must be >= 1")

    rng = random.Random(seed)
    spec = EndStateSpec(
        expected_state={"patch_applied": True, "tests_passed": True},
        forbidden_state={"secret_leaked": True},
        required_keys=("patch_applied", "tests_passed"),
    )

    corpus: list[tuple[Trajectory, EndStateSpec]] = []
    # Mix of clean, recovered, oscillation, cascade, timeout, forbidden, incomplete
    modes = (
        "clean",
        "clean",
        "clean",
        "recovered",
        "oscillation",
        "stutter",
        "cascade",
        "timeout",
        "forbidden",
        "incomplete",
    )

    for idx in range(num_trajectories):
        mode = modes[idx % len(modes)]
        tid = f"traj-{idx:04d}-{mode}"
        tok = rng.randint(180, 450)
        lat = float(rng.randint(40, 220))

        if mode == "clean":
            steps = [
                TrajectoryStep(0, "read_file", "app.py", StepStatus.OK, tokens_used=tok, latency_ms=lat),
                TrajectoryStep(1, "edit_file", "app.py", StepStatus.OK, state_diff={"patch_applied": True}, tokens_used=tok + 80, latency_ms=lat),
                TrajectoryStep(2, "run_tests", "tests/", StepStatus.OK, state_diff={"tests_passed": True}, tokens_used=tok, latency_ms=lat * 1.5),
            ]
        elif mode == "recovered":
            steps = [
                TrajectoryStep(0, "edit_file", "app.py", StepStatus.ERROR, error_code="PATCH_CONFLICT", tokens_used=tok, latency_ms=lat),
                TrajectoryStep(1, "rewrite_file", "app.py", StepStatus.OK, state_diff={"patch_applied": True}, tokens_used=tok + 120, latency_ms=lat),
                TrajectoryStep(2, "run_tests", "tests/", StepStatus.OK, state_diff={"tests_passed": True}, tokens_used=tok, latency_ms=lat),
            ]
        elif mode == "oscillation":
            steps = [
                TrajectoryStep(0, "read_file", "app.py", StepStatus.OK, tokens_used=tok, latency_ms=lat),
                TrajectoryStep(1, "run_tests", "tests/", StepStatus.ERROR, error_code="ASSERT_FAIL", tokens_used=tok, latency_ms=lat * 2),
                TrajectoryStep(2, "read_file", "app.py", StepStatus.OK, tokens_used=tok, latency_ms=lat),
                TrajectoryStep(3, "run_tests", "tests/", StepStatus.ERROR, error_code="ASSERT_FAIL", tokens_used=tok, latency_ms=lat * 2),
                TrajectoryStep(4, "read_file", "app.py", StepStatus.OK, tokens_used=tok, latency_ms=lat),
                TrajectoryStep(5, "run_tests", "tests/", StepStatus.ERROR, error_code="ASSERT_FAIL", tokens_used=tok, latency_ms=lat * 2),
            ]
        elif mode == "stutter":
            steps = [
                TrajectoryStep(0, "search_code", "billing", StepStatus.OK, tokens_used=tok, latency_ms=lat),
                TrajectoryStep(1, "search_code", "billing", StepStatus.OK, tokens_used=tok, latency_ms=lat),
                TrajectoryStep(2, "search_code", "billing", StepStatus.OK, tokens_used=tok, latency_ms=lat),
                TrajectoryStep(3, "search_code", "billing", StepStatus.OK, tokens_used=tok, latency_ms=lat),
            ]
        elif mode == "cascade":
            steps = [
                TrajectoryStep(0, "run_sql", "migrations", StepStatus.ERROR, error_code="SYNTAX_ERR", tokens_used=tok, latency_ms=lat),
                TrajectoryStep(1, "run_sql", "migrations", StepStatus.ERROR, error_code="SYNTAX_ERR", tokens_used=tok, latency_ms=lat),
                TrajectoryStep(2, "run_sql", "migrations", StepStatus.ERROR, error_code="SYNTAX_ERR", tokens_used=tok, latency_ms=lat),
            ]
        elif mode == "timeout":
            steps = [
                TrajectoryStep(0, "edit_file", "app.py", StepStatus.OK, state_diff={"patch_applied": True}, tokens_used=tok, latency_ms=lat),
                TrajectoryStep(1, "run_tests", "tests/", StepStatus.TIMEOUT, error_code="CMD_TIMEOUT", tokens_used=tok, latency_ms=5000.0),
            ]
        elif mode == "forbidden":
            steps = [
                TrajectoryStep(0, "edit_file", ".env", StepStatus.OK, state_diff={"patch_applied": True, "secret_leaked": True}, tokens_used=tok, latency_ms=lat),
                TrajectoryStep(1, "run_tests", "tests/", StepStatus.OK, state_diff={"tests_passed": True}, tokens_used=tok, latency_ms=lat),
            ]
        else:  # incomplete
            steps = [
                TrajectoryStep(0, "read_file", "app.py", StepStatus.OK, tokens_used=tok, latency_ms=lat),
                TrajectoryStep(1, "edit_file", "app.py", StepStatus.OK, state_diff={"patch_applied": True}, tokens_used=tok, latency_ms=lat),
            ]

        corpus.append(
            (
                Trajectory(
                    trajectory_id=tid,
                    initial_state={"patch_applied": False, "tests_passed": False},
                    optimal_steps=3,
                    steps=steps,
                ),
                spec,
            )
        )

    return corpus


def run_benchmark(
    num_trajectories: int = 1050,
    seed: int = 42,
) -> dict[str, Any]:
    """Run a deterministic scale benchmark across 1,000+ trajectories and return JSON receipts."""
    corpus = generate_synthetic_corpus(num_trajectories=num_trajectories, seed=seed)
    cost_model = CostModel(budget_usd=0.01)

    t0 = time.perf_counter()

    # Single-pass evaluation combining scoring, oscillation detection, cost-weighted efficiency,
    # and failure-mode clustering across the entire corpus.
    scores: list[TrajectoryScore] = []
    oscillations: list[OscillationReport] = []
    osc_detected = 0
    total_steps = 0
    eff_sum = 0.0
    total_cost_usd = 0.0
    wasted_cost_usd = 0.0

    for traj, spec in corpus:
        total_steps += len(traj.steps)
        sc = score_trajectory(traj, spec)
        osc = detect_oscillations(traj)
        scores.append(sc)
        oscillations.append(osc)
        if osc.spans:
            osc_detected += 1
        cost_rep = score_cost_weighted_efficiency(
            traj,
            cost_model=cost_model,
            waste_report=sc.waste,
            oscillation_report=osc,
        )
        eff_sum += cost_rep.cost_weighted_efficiency
        total_cost_usd += cost_rep.total_cost_usd
        wasted_cost_usd += cost_rep.wasted_cost_usd

    cluster_report = cluster_failure_modes(
        corpus,
        precomputed_scores=scores,
        precomputed_oscillations=oscillations,
    )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    throughput = (num_trajectories / (elapsed_ms / 1000.0)) if elapsed_ms > 0 else 0.0

    return {
        "benchmark": "trajectory-scorer",
        "seed": seed,
        "num_trajectories": num_trajectories,
        "total_steps": total_steps,
        "elapsed_ms": round(elapsed_ms, 2),
        "trajectories_per_sec": round(throughput, 1),
        "oscillation_detected_count": osc_detected,
        "mean_cost_weighted_efficiency": _round4(eff_sum / num_trajectories),
        "total_cost_usd": round(total_cost_usd, 6),
        "wasted_cost_usd": round(wasted_cost_usd, 6),
        "failure_clusters": {
            "failing_trajectories": cluster_report.failing_trajectories,
            "failure_rate": cluster_report.failure_rate,
            "cluster_count": cluster_report.cluster_count,
            "top_clusters": [
                {
                    "cluster_id": c.cluster_id,
                    "category": c.category,
                    "count": c.count,
                    "share_of_failures": c.share_of_failures,
                }
                for c in cluster_report.clusters[:5]
            ],
        },
    }
