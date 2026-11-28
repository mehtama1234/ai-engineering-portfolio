"""Core domain models and evaluation algorithms for multi-step agent trajectories."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class StepStatus(str, Enum):
    """Execution outcome of a single agent trajectory step."""

    OK = "ok"
    ERROR = "error"
    TIMEOUT = "timeout"
    BLOCKED = "blocked"
    NOOP = "noop"

    @property
    def is_failure(self) -> bool:
        return self in {StepStatus.ERROR, StepStatus.TIMEOUT, StepStatus.BLOCKED}


@dataclass(frozen=True)
class TrajectoryStep:
    """Single step executed by an agent within a trajectory."""

    step_index: int
    action: str
    target: str = ""
    status: StepStatus = StepStatus.OK
    error_code: str | None = None
    state_diff: dict[str, Any] = field(default_factory=dict)
    tokens_used: int = 0
    latency_ms: float = 0.0

    def __post_init__(self) -> None:
        if self.step_index < 0:
            raise ValueError("step_index must be >= 0")
        if not self.action or not self.action.strip():
            raise ValueError("action must be a non-empty string")
        if self.tokens_used < 0:
            raise ValueError("tokens_used must be >= 0")
        if self.latency_ms < 0:
            raise ValueError("latency_ms must be >= 0")

    def signature(self) -> tuple[str, str]:
        """Canonical (action, target) signature for loop and redundancy checks."""
        return (self.action.strip().lower(), self.target.strip())

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_index": self.step_index,
            "action": self.action,
            "target": self.target,
            "status": self.status.value,
            "error_code": self.error_code,
            "state_diff": copy.deepcopy(self.state_diff),
            "tokens_used": self.tokens_used,
            "latency_ms": self.latency_ms,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TrajectoryStep:
        raw_status = data.get("status", StepStatus.OK.value)
        status = raw_status if isinstance(raw_status, StepStatus) else StepStatus(str(raw_status).lower())
        return cls(
            step_index=int(data["step_index"]),
            action=str(data["action"]),
            target=str(data.get("target", "")),
            status=status,
            error_code=data.get("error_code"),
            state_diff=dict(data.get("state_diff", {})),
            tokens_used=int(data.get("tokens_used", 0)),
            latency_ms=float(data.get("latency_ms", 0.0)),
        )


@dataclass(frozen=True)
class EndStateSpec:
    """Target end-state specification used to grade correctness."""

    expected_state: dict[str, Any] = field(default_factory=dict)
    forbidden_state: dict[str, Any] = field(default_factory=dict)
    required_keys: tuple[str, ...] = ()
    weights: dict[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for key, weight in self.weights.items():
            if weight <= 0:
                raise ValueError(f"weight for '{key}' must be > 0, got {weight}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "expected_state": copy.deepcopy(self.expected_state),
            "forbidden_state": copy.deepcopy(self.forbidden_state),
            "required_keys": list(self.required_keys),
            "weights": dict(self.weights),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EndStateSpec:
        return cls(
            expected_state=dict(data.get("expected_state", {})),
            forbidden_state=dict(data.get("forbidden_state", {})),
            required_keys=tuple(data.get("required_keys", ())),
            weights={str(k): float(v) for k, v in data.get("weights", {}).items()},
        )


@dataclass(frozen=True)
class Trajectory:
    """Multi-step agent execution trace."""

    trajectory_id: str
    steps: list[TrajectoryStep]
    initial_state: dict[str, Any] = field(default_factory=dict)
    final_state: dict[str, Any] | None = None
    optimal_steps: int | None = None

    def __post_init__(self) -> None:
        if not self.trajectory_id or not self.trajectory_id.strip():
            raise ValueError("trajectory_id must be a non-empty string")
        if self.optimal_steps is not None and self.optimal_steps <= 0:
            raise ValueError("optimal_steps must be > 0 when provided")

    def to_dict(self) -> dict[str, Any]:
        return {
            "trajectory_id": self.trajectory_id,
            "steps": [step.to_dict() for step in self.steps],
            "initial_state": copy.deepcopy(self.initial_state),
            "final_state": copy.deepcopy(self.final_state) if self.final_state is not None else None,
            "optimal_steps": self.optimal_steps,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Trajectory:
        steps = [
            s if isinstance(s, TrajectoryStep) else TrajectoryStep.from_dict(s)
            for s in data.get("steps", [])
        ]
        return cls(
            trajectory_id=str(data["trajectory_id"]),
            steps=steps,
            initial_state=dict(data.get("initial_state", {})),
            final_state=dict(data["final_state"]) if data.get("final_state") is not None else None,
            optimal_steps=int(data["optimal_steps"]) if data.get("optimal_steps") is not None else None,
        )


@dataclass(frozen=True)
class ScoringConfig:
    """Weights and thresholds controlling trajectory scoring."""

    end_state_weight: float = 0.50
    efficiency_weight: float = 0.25
    recovery_weight: float = 0.25
    repeat_window: int = 3
    max_recovery_horizon: int = 3
    partial_end_state_credit: bool = True

    def __post_init__(self) -> None:
        for name, val in (
            ("end_state_weight", self.end_state_weight),
            ("efficiency_weight", self.efficiency_weight),
            ("recovery_weight", self.recovery_weight),
        ):
            if val < 0:
                raise ValueError(f"{name} must be >= 0")
        if (self.end_state_weight + self.efficiency_weight + self.recovery_weight) <= 0:
            raise ValueError("At least one scoring weight must be > 0")
        if self.repeat_window < 2:
            raise ValueError("repeat_window must be >= 2")
        if self.max_recovery_horizon < 1:
            raise ValueError("max_recovery_horizon must be >= 1")


@dataclass(frozen=True)
class EndStateReport:
    """Detailed end-state correctness evaluation."""

    passed: bool
    score: float
    matched_assertions: list[str]
    failed_assertions: list[str]
    forbidden_violations: list[str]
    missing_keys: list[str]
    resolved_final_state: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "score": self.score,
            "matched_assertions": list(self.matched_assertions),
            "failed_assertions": list(self.failed_assertions),
            "forbidden_violations": list(self.forbidden_violations),
            "missing_keys": list(self.missing_keys),
            "resolved_final_state": copy.deepcopy(self.resolved_final_state),
        }


@dataclass(frozen=True)
class WasteReport:
    """Analysis of redundant, noop, looping, and reverted steps."""

    total_steps: int
    wasted_steps: int
    waste_ratio: float
    efficiency_score: float
    redundant_step_indices: list[int]
    noop_step_indices: list[int]
    reverted_step_indices: list[int]
    loop_cycles: list[list[int]]
    step_overhead_ratio: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_steps": self.total_steps,
            "wasted_steps": self.wasted_steps,
            "waste_ratio": self.waste_ratio,
            "efficiency_score": self.efficiency_score,
            "redundant_step_indices": list(self.redundant_step_indices),
            "noop_step_indices": list(self.noop_step_indices),
            "reverted_step_indices": list(self.reverted_step_indices),
            "loop_cycles": [list(cycle) for cycle in self.loop_cycles],
            "step_overhead_ratio": self.step_overhead_ratio,
        }


@dataclass(frozen=True)
class RecoveryReport:
    """Evaluation of error handling and post-failure recovery behavior."""

    total_failures: int
    recovered_failures: int
    unrecovered_failures: int
    cascading_failures: int
    recovery_rate: float
    recovery_score: float
    mean_steps_to_recover: float | None
    events: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_failures": self.total_failures,
            "recovered_failures": self.recovered_failures,
            "unrecovered_failures": self.unrecovered_failures,
            "cascading_failures": self.cascading_failures,
            "recovery_rate": self.recovery_rate,
            "recovery_score": self.recovery_score,
            "mean_steps_to_recover": self.mean_steps_to_recover,
            "events": copy.deepcopy(self.events),
        }


@dataclass(frozen=True)
class TrajectoryScore:
    """Aggregate evaluation of a single agent trajectory."""

    trajectory_id: str
    overall_score: float
    grade: str
    end_state: EndStateReport
    waste: WasteReport
    recovery: RecoveryReport
    total_tokens: int
    total_latency_ms: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "trajectory_id": self.trajectory_id,
            "overall_score": self.overall_score,
            "grade": self.grade,
            "end_state": self.end_state.to_dict(),
            "waste": self.waste.to_dict(),
            "recovery": self.recovery.to_dict(),
            "total_tokens": self.total_tokens,
            "total_latency_ms": self.total_latency_ms,
        }


@dataclass(frozen=True)
class BatchSummary:
    """Aggregate summary across multiple scored trajectories."""

    count: int
    pass_rate: float
    mean_overall_score: float
    mean_end_state_score: float
    mean_efficiency_score: float
    mean_recovery_score: float
    mean_waste_ratio: float
    grade_distribution: dict[str, int]
    scores: list[TrajectoryScore]

    def to_dict(self) -> dict[str, Any]:
        return {
            "count": self.count,
            "pass_rate": self.pass_rate,
            "mean_overall_score": self.mean_overall_score,
            "mean_end_state_score": self.mean_end_state_score,
            "mean_efficiency_score": self.mean_efficiency_score,
            "mean_recovery_score": self.mean_recovery_score,
            "mean_waste_ratio": self.mean_waste_ratio,
            "grade_distribution": dict(self.grade_distribution),
            "scores": [s.to_dict() for s in self.scores],
        }


def _round4(value: float) -> float:
    return round(float(value), 4)


def _letter_grade(score: float) -> str:
    if score >= 0.90:
        return "A"
    if score >= 0.80:
        return "B"
    if score >= 0.70:
        return "C"
    if score >= 0.60:
        return "D"
    return "F"


def resolve_final_state(trajectory: Trajectory) -> dict[str, Any]:
    """Compute final environment state by folding successful step diffs onto initial_state."""
    if trajectory.final_state is not None:
        return copy.deepcopy(trajectory.final_state)

    state = copy.deepcopy(trajectory.initial_state)
    for step in trajectory.steps:
        if step.status == StepStatus.OK and step.state_diff:
            state.update(copy.deepcopy(step.state_diff))
    return state


def evaluate_end_state(
    final_state: dict[str, Any],
    spec: EndStateSpec,
    partial_credit: bool = True,
) -> EndStateReport:
    """Grade the resolved final state against expected assertions, required keys, and forbidden values."""
    matched: list[str] = []
    failed: list[str] = []
    forbidden_violations: list[str] = []
    missing_keys: list[str] = []

    total_weight = 0.0
    earned_weight = 0.0

    for key, expected_val in spec.expected_state.items():
        w = spec.weights.get(key, 1.0)
        total_weight += w
        if key in final_state and final_state[key] == expected_val:
            matched.append(key)
            earned_weight += w
        else:
            failed.append(key)

    for key in spec.required_keys:
        if key in spec.expected_state:
            continue
        w = spec.weights.get(key, 1.0)
        total_weight += w
        if key in final_state and final_state[key] is not None:
            matched.append(f"exists:{key}")
            earned_weight += w
        else:
            missing_keys.append(key)

    for key, forbidden_val in spec.forbidden_state.items():
        if key in final_state and final_state[key] == forbidden_val:
            forbidden_violations.append(key)

    passed = not failed and not missing_keys and not forbidden_violations

    if total_weight == 0.0:
        raw_score = 1.0 if not forbidden_violations else 0.0
    else:
        raw_score = earned_weight / total_weight
        if not partial_credit and not passed:
            raw_score = 0.0

    if forbidden_violations:
        # Each forbidden state violation applies a strict 0.5 penalty multiplier.
        raw_score *= 0.5 ** len(forbidden_violations)

    return EndStateReport(
        passed=passed,
        score=_round4(max(0.0, min(1.0, raw_score))),
        matched_assertions=matched,
        failed_assertions=failed,
        forbidden_violations=forbidden_violations,
        missing_keys=missing_keys,
        resolved_final_state=copy.deepcopy(final_state),
    )


def analyze_waste(
    trajectory: Trajectory,
    config: ScoringConfig | None = None,
) -> WasteReport:
    """Detect noop, redundant, looping, and reverted steps in a trajectory."""
    cfg = config or ScoringConfig()
    steps = trajectory.steps
    total_steps = len(steps)

    if total_steps == 0:
        return WasteReport(
            total_steps=0,
            wasted_steps=0,
            waste_ratio=0.0,
            efficiency_score=0.0 if trajectory.optimal_steps else 1.0,
            redundant_step_indices=[],
            noop_step_indices=[],
            reverted_step_indices=[],
            loop_cycles=[],
            step_overhead_ratio=None,
        )

    noop_indices: list[int] = []
    redundant_indices: list[int] = []
    reverted_indices: set[int] = set()
    loop_cycles: list[list[int]] = []

    # Track state progression to distinguish redundant calls from valid re-reads after mutations.
    state = copy.deepcopy(trajectory.initial_state)
    state_version = 0
    last_seen_sig: dict[tuple[str, str], tuple[int, int, StepStatus]] = {}
    # For revert detection: key -> list of (step_index, prev_value, new_value)
    key_history: dict[str, list[tuple[int, Any, Any]]] = {}

    for pos, step in enumerate(steps):
        if step.status == StepStatus.NOOP:
            noop_indices.append(step.step_index)

        sig = step.signature()
        prev = last_seen_sig.get(sig)
        if prev is not None:
            prev_version, _prev_pos, prev_status = prev
            # Repeating an identical (action, target) when state has not changed and the prior
            # call was not a failure (i.e., not a legitimate retry) is redundant.
            if prev_version == state_version and not prev_status.is_failure and step.status == StepStatus.OK:
                redundant_indices.append(step.step_index)

        if step.status == StepStatus.OK and step.state_diff:
            changed = False
            for k, new_val in step.state_diff.items():
                old_val = state.get(k, _MISSING)
                if old_val != new_val:
                    changed = True
                    hist = key_history.setdefault(k, [])
                    # If this step restores a value that an earlier step overwrote, mark that
                    # earlier unkept mutation as reverted waste.
                    if hist and hist[-1][1] == new_val and hist[-1][2] == old_val:
                        reverted_indices.add(hist[-1][0])
                    hist.append((step.step_index, old_val, new_val))
                    state[k] = copy.deepcopy(new_val)
            if changed:
                state_version += 1

        last_seen_sig[sig] = (state_version, pos, step.status)

    # Detect adjacent repeating action-target cycles of length 2..repeat_window.
    signatures = [s.signature() for s in steps]
    loop_step_indices: set[int] = set()
    pos = 0
    while pos < total_steps:
        found_cycle = False
        for cycle_len in range(2, cfg.repeat_window + 1):
            if pos + 2 * cycle_len <= total_steps:
                first_window = signatures[pos : pos + cycle_len]
                second_window = signatures[pos + cycle_len : pos + 2 * cycle_len]
                if first_window == second_window and len(set(first_window)) > 1:
                    cycle_indices = [
                        steps[i].step_index for i in range(pos + cycle_len, pos + 2 * cycle_len)
                    ]
                    loop_cycles.append(cycle_indices)
                    loop_step_indices.update(cycle_indices)
                    pos += 2 * cycle_len
                    found_cycle = True
                    break
        if not found_cycle:
            pos += 1

    all_wasted = set(noop_indices) | set(redundant_indices) | reverted_indices | loop_step_indices
    wasted_steps = len(all_wasted)
    waste_ratio = wasted_steps / total_steps

    base_efficiency = max(0.0, 1.0 - waste_ratio)
    step_overhead_ratio: float | None = None
    if trajectory.optimal_steps is not None:
        step_overhead_ratio = _round4(total_steps / trajectory.optimal_steps)
        budget_efficiency = min(1.0, trajectory.optimal_steps / total_steps)
        efficiency_score = 0.6 * base_efficiency + 0.4 * budget_efficiency
    else:
        efficiency_score = base_efficiency

    return WasteReport(
        total_steps=total_steps,
        wasted_steps=wasted_steps,
        waste_ratio=_round4(waste_ratio),
        efficiency_score=_round4(max(0.0, min(1.0, efficiency_score))),
        redundant_step_indices=sorted(redundant_indices),
        noop_step_indices=sorted(noop_indices),
        reverted_step_indices=sorted(reverted_indices),
        loop_cycles=loop_cycles,
        step_overhead_ratio=step_overhead_ratio,
    )


def analyze_recovery(
    trajectory: Trajectory,
    config: ScoringConfig | None = None,
) -> RecoveryReport:
    """Evaluate how effectively the agent recovers from errors, timeouts, and blocks."""
    cfg = config or ScoringConfig()
    steps = trajectory.steps

    failure_positions = [i for i, step in enumerate(steps) if step.status.is_failure]
    total_failures = len(failure_positions)

    if total_failures == 0:
        return RecoveryReport(
            total_failures=0,
            recovered_failures=0,
            unrecovered_failures=0,
            cascading_failures=0,
            recovery_rate=1.0,
            recovery_score=1.0,
            mean_steps_to_recover=None,
            events=[],
        )

    recovered = 0
    cascading = 0
    blind_retries = 0
    steps_to_recover_list: list[int] = []
    events: list[dict[str, Any]] = []

    for pos in failure_positions:
        fail_step = steps[pos]
        if pos > 0 and steps[pos - 1].status.is_failure:
            cascading += 1
            if (
                fail_step.signature() == steps[pos - 1].signature()
                and fail_step.error_code is not None
                and fail_step.error_code == steps[pos - 1].error_code
            ):
                blind_retries += 1

        horizon_end = min(len(steps), pos + 1 + cfg.max_recovery_horizon)
        recovery_pos: int | None = None
        strategy_changed = False

        for nxt in range(pos + 1, horizon_end):
            cand = steps[nxt]
            if cand.status == StepStatus.OK:
                recovery_pos = nxt
                strategy_changed = cand.signature() != fail_step.signature()
                break

        if recovery_pos is not None:
            recovered += 1
            delta = recovery_pos - pos
            steps_to_recover_list.append(delta)
            events.append(
                {
                    "failure_step": fail_step.step_index,
                    "error_code": fail_step.error_code,
                    "recovered": True,
                    "recovery_step": steps[recovery_pos].step_index,
                    "steps_to_recover": delta,
                    "strategy_changed": strategy_changed,
                }
            )
        else:
            events.append(
                {
                    "failure_step": fail_step.step_index,
                    "error_code": fail_step.error_code,
                    "recovered": False,
                    "recovery_step": None,
                    "steps_to_recover": None,
                    "strategy_changed": False,
                }
            )

    unrecovered = total_failures - recovered
    recovery_rate = recovered / total_failures
    mean_steps = (
        _round4(sum(steps_to_recover_list) / len(steps_to_recover_list))
        if steps_to_recover_list
        else None
    )

    # Speed factor rewards recovering in 1 step over taking the full horizon.
    if mean_steps is not None and cfg.max_recovery_horizon > 1:
        speed_factor = max(
            0.5,
            1.0 - 0.5 * ((mean_steps - 1.0) / (cfg.max_recovery_horizon - 1.0)),
        )
    else:
        speed_factor = 1.0 if recovered > 0 else 0.0

    # Mild penalty for blind retries with identical action/target and error_code.
    blind_retry_penalty = min(0.25, 0.10 * blind_retries)
    recovery_score = max(0.0, min(1.0, (recovery_rate * speed_factor) - blind_retry_penalty))

    return RecoveryReport(
        total_failures=total_failures,
        recovered_failures=recovered,
        unrecovered_failures=unrecovered,
        cascading_failures=cascading,
        recovery_rate=_round4(recovery_rate),
        recovery_score=_round4(recovery_score),
        mean_steps_to_recover=mean_steps,
        events=events,
    )


def score_trajectory(
    trajectory: Trajectory,
    spec: EndStateSpec,
    config: ScoringConfig | None = None,
) -> TrajectoryScore:
    """Evaluate a trajectory across end-state correctness, waste, and recovery."""
    cfg = config or ScoringConfig()
    final_state = resolve_final_state(trajectory)
    end_report = evaluate_end_state(
        final_state=final_state,
        spec=spec,
        partial_credit=cfg.partial_end_state_credit,
    )
    waste_report = analyze_waste(trajectory, config=cfg)
    recovery_report = analyze_recovery(trajectory, config=cfg)

    weight_sum = cfg.end_state_weight + cfg.efficiency_weight + cfg.recovery_weight
    overall = (
        cfg.end_state_weight * end_report.score
        + cfg.efficiency_weight * waste_report.efficiency_score
        + cfg.recovery_weight * recovery_report.recovery_score
    ) / weight_sum
    overall_rounded = _round4(max(0.0, min(1.0, overall)))

    total_tokens = sum(step.tokens_used for step in trajectory.steps)
    total_latency_ms = _round4(sum(step.latency_ms for step in trajectory.steps))

    return TrajectoryScore(
        trajectory_id=trajectory.trajectory_id,
        overall_score=overall_rounded,
        grade=_letter_grade(overall_rounded),
        end_state=end_report,
        waste=waste_report,
        recovery=recovery_report,
        total_tokens=total_tokens,
        total_latency_ms=total_latency_ms,
    )


def score_batch(
    items: list[tuple[Trajectory, EndStateSpec]],
    config: ScoringConfig | None = None,
) -> BatchSummary:
    """Score a collection of trajectories and compute aggregate metrics."""
    if not items:
        return BatchSummary(
            count=0,
            pass_rate=0.0,
            mean_overall_score=0.0,
            mean_end_state_score=0.0,
            mean_efficiency_score=0.0,
            mean_recovery_score=0.0,
            mean_waste_ratio=0.0,
            grade_distribution={"A": 0, "B": 0, "C": 0, "D": 0, "F": 0},
            scores=[],
        )

    scores = [score_trajectory(traj, spec, config=config) for traj, spec in items]
    count = len(scores)
    grades = {"A": 0, "B": 0, "C": 0, "D": 0, "F": 0}
    for sc in scores:
        grades[sc.grade] += 1

    return BatchSummary(
        count=count,
        pass_rate=_round4(sum(1 for s in scores if s.end_state.passed) / count),
        mean_overall_score=_round4(sum(s.overall_score for s in scores) / count),
        mean_end_state_score=_round4(sum(s.end_state.score for s in scores) / count),
        mean_efficiency_score=_round4(sum(s.waste.efficiency_score for s in scores) / count),
        mean_recovery_score=_round4(sum(s.recovery.recovery_score for s in scores) / count),
        mean_waste_ratio=_round4(sum(s.waste.waste_ratio for s in scores) / count),
        grade_distribution=grades,
        scores=scores,
    )


def build_demo_scenarios() -> list[tuple[Trajectory, EndStateSpec]]:
    """Build deterministic demo scenarios illustrating clean, recovered, and looping runs."""
    spec = EndStateSpec(
        expected_state={"tests_passed": True, "patch_applied": True, "lint_clean": True},
        forbidden_state={"repo_dirty_secrets": True},
        required_keys=("tests_passed", "patch_applied"),
    )

    clean = Trajectory(
        trajectory_id="demo-clean-run",
        initial_state={"tests_passed": False, "patch_applied": False, "lint_clean": False},
        optimal_steps=4,
        steps=[
            TrajectoryStep(0, "read_file", "src/billing.py", StepStatus.OK, tokens_used=420, latency_ms=85.0),
            TrajectoryStep(
                1,
                "edit_file",
                "src/billing.py",
                StepStatus.OK,
                state_diff={"patch_applied": True},
                tokens_used=610,
                latency_ms=110.0,
            ),
            TrajectoryStep(
                2,
                "run_tests",
                "tests/test_billing.py",
                StepStatus.OK,
                state_diff={"tests_passed": True},
                tokens_used=350,
                latency_ms=420.0,
            ),
            TrajectoryStep(
                3,
                "run_linter",
                "src/billing.py",
                StepStatus.OK,
                state_diff={"lint_clean": True},
                tokens_used=200,
                latency_ms=190.0,
            ),
        ],
    )

    recovered = Trajectory(
        trajectory_id="demo-recovered-run",
        initial_state={"tests_passed": False, "patch_applied": False, "lint_clean": False},
        optimal_steps=4,
        steps=[
            TrajectoryStep(0, "read_file", "src/billing.py", StepStatus.OK, tokens_used=410, latency_ms=80.0),
            TrajectoryStep(1, "read_file", "src/billing.py", StepStatus.OK, tokens_used=390, latency_ms=75.0),
            TrajectoryStep(
                2,
                "edit_file",
                "src/billing.py",
                StepStatus.ERROR,
                error_code="PATCH_CONFLICT",
                tokens_used=500,
                latency_ms=95.0,
            ),
            TrajectoryStep(
                3,
                "rewrite_block",
                "src/billing.py",
                StepStatus.OK,
                state_diff={"patch_applied": True},
                tokens_used=640,
                latency_ms=130.0,
            ),
            TrajectoryStep(
                4,
                "run_tests",
                "tests/test_billing.py",
                StepStatus.OK,
                state_diff={"tests_passed": True, "lint_clean": True},
                tokens_used=380,
                latency_ms=440.0,
            ),
        ],
    )

    looping = Trajectory(
        trajectory_id="demo-looping-failure",
        initial_state={"tests_passed": False, "patch_applied": False, "lint_clean": False},
        optimal_steps=4,
        steps=[
            TrajectoryStep(0, "read_file", "src/billing.py", StepStatus.OK, tokens_used=400, latency_ms=80.0),
            TrajectoryStep(1, "run_tests", "tests/test_billing.py", StepStatus.ERROR, error_code="ASSERT_FAIL", tokens_used=320, latency_ms=400.0),
            TrajectoryStep(2, "read_file", "src/billing.py", StepStatus.OK, tokens_used=400, latency_ms=80.0),
            TrajectoryStep(3, "run_tests", "tests/test_billing.py", StepStatus.ERROR, error_code="ASSERT_FAIL", tokens_used=320, latency_ms=410.0),
            TrajectoryStep(4, "run_tests", "tests/test_billing.py", StepStatus.ERROR, error_code="ASSERT_FAIL", tokens_used=310, latency_ms=395.0),
        ],
    )

    return [(clean, spec), (recovered, spec), (looping, spec)]


_MISSING = object()
