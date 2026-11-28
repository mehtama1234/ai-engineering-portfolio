"""Core mathematical primitives and trajectory simulator for DPO and RLHF baselines."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
from typing import Any, Literal, Sequence

ScheduleKind = Literal["constant", "linear_warmup", "cosine_decay", "kl_adaptive"]
ObjectiveKind = Literal["dpo", "cdpo", "ipo", "sft_baseline"]

VALID_SCHEDULES: frozenset[str] = frozenset(
    {"constant", "linear_warmup", "cosine_decay", "kl_adaptive"}
)
VALID_OBJECTIVES: frozenset[str] = frozenset({"dpo", "cdpo", "ipo", "sft_baseline"})


def _validate_finite(name: str, value: float) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def _validate_positive(name: str, value: float) -> float:
    val = _validate_finite(name, value)
    if val <= 0.0:
        raise ValueError(f"{name} must be strictly positive, got {value!r}")
    return val


def sigmoid(x: float) -> float:
    """Numerically stable logistic sigmoid function."""
    val = _validate_finite("x", x)
    if val >= 0.0:
        return 1.0 / (1.0 + math.exp(-val))
    exp_x = math.exp(val)
    return exp_x / (1.0 + exp_x)


def log_sigmoid(x: float) -> float:
    """Numerically stable log(sigmoid(x)) avoiding overflow/underflow."""
    val = _validate_finite("x", x)
    if val >= 0.0:
        return -math.log1p(math.exp(-val))
    return val - math.log1p(math.exp(val))


def kl_k3_estimate(logp_policy: float, logp_ref: float) -> float:
    """Schulman's k3 unbiased, non-negative KL divergence estimator.

    For r = log(pi_ref / pi_policy) = logp_ref - logp_policy:
        k3 = exp(r) - 1 - r >= 0
    Clamps exponent input to avoid overflow on extreme policy drift.
    """
    lp_pol = _validate_finite("logp_policy", logp_policy)
    lp_ref = _validate_finite("logp_ref", logp_ref)
    log_ratio = max(-40.0, min(40.0, lp_ref - lp_pol))
    k3 = math.expm1(log_ratio) - log_ratio
    return max(0.0, k3)


@dataclass(frozen=True)
class PreferencePair:
    """Single human-preference comparison pair with reference and policy log-probs."""

    pair_id: str
    chosen_logp_ref: float
    rejected_logp_ref: float
    chosen_logp_policy: float
    rejected_logp_policy: float
    true_reward_chosen: float = 1.0
    true_reward_rejected: float = 0.0
    noisy_label: bool = False

    def __post_init__(self) -> None:
        if not self.pair_id or not self.pair_id.strip():
            raise ValueError("pair_id must be a non-empty string")
        for field_name in (
            "chosen_logp_ref",
            "rejected_logp_ref",
            "chosen_logp_policy",
            "rejected_logp_policy",
        ):
            val = _validate_finite(field_name, getattr(self, field_name))
            if val > 0.0:
                raise ValueError(f"{field_name} must be <= 0.0 (log-probability), got {val}")
        _validate_finite("true_reward_chosen", self.true_reward_chosen)
        _validate_finite("true_reward_rejected", self.true_reward_rejected)

    def log_ratio_chosen(self) -> float:
        return self.chosen_logp_policy - self.chosen_logp_ref

    def log_ratio_rejected(self) -> float:
        return self.rejected_logp_policy - self.rejected_logp_ref

    def log_ratio_margin(self) -> float:
        return self.log_ratio_chosen() - self.log_ratio_rejected()

    def to_dict(self) -> dict[str, Any]:
        return {
            "pair_id": self.pair_id,
            "chosen_logp_ref": round(self.chosen_logp_ref, 6),
            "rejected_logp_ref": round(self.rejected_logp_ref, 6),
            "chosen_logp_policy": round(self.chosen_logp_policy, 6),
            "rejected_logp_policy": round(self.rejected_logp_policy, 6),
            "true_reward_chosen": round(self.true_reward_chosen, 6),
            "true_reward_rejected": round(self.true_reward_rejected, 6),
            "noisy_label": self.noisy_label,
        }


def dpo_implicit_rewards(pair: PreferencePair, beta: float) -> tuple[float, float, float]:
    """Return (chosen_reward, rejected_reward, reward_margin) under DPO parameterization."""
    b = _validate_positive("beta", beta)
    r_chosen = b * pair.log_ratio_chosen()
    r_rejected = b * pair.log_ratio_rejected()
    return r_chosen, r_rejected, r_chosen - r_rejected


def dpo_loss(pair: PreferencePair, beta: float, label_smoothing: float = 0.0) -> float:
    """Compute DPO or Conservative DPO (cDPO) loss for a single preference pair."""
    b = _validate_positive("beta", beta)
    eps = _validate_finite("label_smoothing", label_smoothing)
    if eps < 0.0 or eps >= 0.5:
        raise ValueError(f"label_smoothing must be in [0.0, 0.5), got {eps}")
    margin = b * pair.log_ratio_margin()
    if eps == 0.0:
        return -log_sigmoid(margin)
    return -(1.0 - eps) * log_sigmoid(margin) - eps * log_sigmoid(-margin)


def ipo_loss(pair: PreferencePair, beta: float) -> float:
    """Compute Identity Preference Optimization (IPO) squared-margin loss."""
    b = _validate_positive("beta", beta)
    target_margin = 1.0 / (2.0 * b)
    diff = pair.log_ratio_margin() - target_margin
    return diff * diff


def rlhf_kl_objective(
    expected_reward: float,
    kl_divergence: float,
    beta: float,
) -> float:
    """Compute classic RLHF KL-penalized objective: E[r(x, y)] - beta * KL(pi || pi_ref)."""
    rew = _validate_finite("expected_reward", expected_reward)
    kl = _validate_finite("kl_divergence", kl_divergence)
    if kl < 0.0:
        raise ValueError(f"kl_divergence must be >= 0.0, got {kl}")
    b = _validate_positive("beta", beta)
    return rew - b * kl


@dataclass(frozen=True)
class BetaSchedule:
    """Configuration for a DPO/RLHF beta schedule."""

    name: str
    kind: ScheduleKind
    beta_start: float
    beta_end: float | None = None
    target_kl: float = 0.15
    adapt_rate: float = 0.35
    beta_min: float = 0.02
    beta_max: float = 2.0

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("schedule name must be a non-empty string")
        if self.kind not in VALID_SCHEDULES:
            raise ValueError(f"Unsupported schedule kind {self.kind!r}; expected one of {sorted(VALID_SCHEDULES)}")
        _validate_positive("beta_start", self.beta_start)
        if self.beta_end is not None:
            _validate_positive("beta_end", self.beta_end)
        _validate_positive("target_kl", self.target_kl)
        _validate_positive("adapt_rate", self.adapt_rate)
        _validate_positive("beta_min", self.beta_min)
        _validate_positive("beta_max", self.beta_max)
        if self.beta_min > self.beta_max:
            raise ValueError("beta_min must be <= beta_max")

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "beta_start": round(self.beta_start, 6),
            "beta_end": round(self.beta_end, 6) if self.beta_end is not None else None,
            "target_kl": round(self.target_kl, 6),
            "adapt_rate": round(self.adapt_rate, 6),
            "beta_min": round(self.beta_min, 6),
            "beta_max": round(self.beta_max, 6),
        }


def evaluate_beta(
    schedule: BetaSchedule,
    step: int,
    total_steps: int,
    current_beta: float | None = None,
    observed_kl: float | None = None,
) -> float:
    """Compute the beta value for a given training step."""
    if total_steps < 1:
        raise ValueError(f"total_steps must be >= 1, got {total_steps}")
    if step < 0 or step >= total_steps:
        raise ValueError(f"step must be in [0, {total_steps - 1}], got {step}")

    if schedule.kind == "constant":
        return schedule.beta_start

    progress = 0.0 if total_steps == 1 else step / (total_steps - 1)
    end_beta = schedule.beta_end if schedule.beta_end is not None else schedule.beta_start

    if schedule.kind == "linear_warmup":
        return schedule.beta_start + (end_beta - schedule.beta_start) * progress

    if schedule.kind == "cosine_decay":
        cosine_factor = 0.5 * (1.0 + math.cos(math.pi * progress))
        return end_beta + (schedule.beta_start - end_beta) * cosine_factor

    # kl_adaptive
    base_beta = schedule.beta_start if current_beta is None else _validate_positive("current_beta", current_beta)
    if observed_kl is None or step == 0:
        return max(schedule.beta_min, min(schedule.beta_max, base_beta))
    kl_val = _validate_finite("observed_kl", observed_kl)
    rel_error = (kl_val - schedule.target_kl) / schedule.target_kl
    bounded_err = max(-0.5, min(0.5, rel_error))
    updated = base_beta * (1.0 + schedule.adapt_rate * bounded_err)
    return max(schedule.beta_min, min(schedule.beta_max, updated))


@dataclass(frozen=True)
class SimulationConfig:
    """Hyperparameters controlling a deterministic preference-optimization simulation."""

    objective: ObjectiveKind = "dpo"
    num_steps: int = 25
    learning_rate: float = 0.35
    label_smoothing: float = 0.0
    eval_kl_penalty: float = 0.25
    max_logp_shift: float = 6.0

    def __post_init__(self) -> None:
        if self.objective not in VALID_OBJECTIVES:
            raise ValueError(
                f"Unsupported objective {self.objective!r}; expected one of {sorted(VALID_OBJECTIVES)}"
            )
        if self.num_steps < 1:
            raise ValueError(f"num_steps must be >= 1, got {self.num_steps}")
        _validate_positive("learning_rate", self.learning_rate)
        eps = _validate_finite("label_smoothing", self.label_smoothing)
        if eps < 0.0 or eps >= 0.5:
            raise ValueError(f"label_smoothing must be in [0.0, 0.5), got {eps}")
        _validate_positive("eval_kl_penalty", self.eval_kl_penalty)
        _validate_positive("max_logp_shift", self.max_logp_shift)

    def to_dict(self) -> dict[str, Any]:
        return {
            "objective": self.objective,
            "num_steps": self.num_steps,
            "learning_rate": round(self.learning_rate, 6),
            "label_smoothing": round(self.label_smoothing, 6),
            "eval_kl_penalty": round(self.eval_kl_penalty, 6),
            "max_logp_shift": round(self.max_logp_shift, 6),
        }


@dataclass(frozen=True)
class StepMetrics:
    """Snapshot of loss, reward margin, win rate, and KL divergence at a single step."""

    step: int
    beta: float
    mean_loss: float
    mean_reward_margin: float
    mean_log_ratio_margin: float
    win_rate: float
    mean_kl_k3: float
    expected_true_reward: float
    kl_penalized_reward: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "beta": round(self.beta, 6),
            "mean_loss": round(self.mean_loss, 6),
            "mean_reward_margin": round(self.mean_reward_margin, 6),
            "mean_log_ratio_margin": round(self.mean_log_ratio_margin, 6),
            "win_rate": round(self.win_rate, 6),
            "mean_kl_k3": round(self.mean_kl_k3, 6),
            "expected_true_reward": round(self.expected_true_reward, 6),
            "kl_penalized_reward": round(self.kl_penalized_reward, 6),
        }


@dataclass(frozen=True)
class SimulationResult:
    """Complete trajectory and summary statistics for one schedule/objective run."""

    schedule: BetaSchedule
    config: SimulationConfig
    history: tuple[StepMetrics, ...]
    final_metrics: StepMetrics
    peak_kl_penalized_reward: float
    peak_step: int
    kl_drift_ratio: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "schedule": self.schedule.to_dict(),
            "config": self.config.to_dict(),
            "final_metrics": self.final_metrics.to_dict(),
            "peak_kl_penalized_reward": round(self.peak_kl_penalized_reward, 6),
            "peak_step": self.peak_step,
            "kl_drift_ratio": round(self.kl_drift_ratio, 6),
            "history": [m.to_dict() for m in self.history],
        }


@dataclass(frozen=True)
class ScheduleComparisonRow:
    """Compact comparison record for one simulated schedule or baseline."""

    name: str
    objective: ObjectiveKind
    schedule_kind: ScheduleKind
    final_beta: float
    final_loss: float
    final_win_rate: float
    final_kl_k3: float
    final_kl_penalized_reward: float
    peak_kl_penalized_reward: float
    kl_target_error: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "objective": self.objective,
            "schedule_kind": self.schedule_kind,
            "final_beta": round(self.final_beta, 6),
            "final_loss": round(self.final_loss, 6),
            "final_win_rate": round(self.final_win_rate, 6),
            "final_kl_k3": round(self.final_kl_k3, 6),
            "final_kl_penalized_reward": round(self.final_kl_penalized_reward, 6),
            "peak_kl_penalized_reward": round(self.peak_kl_penalized_reward, 6),
            "kl_target_error": round(self.kl_target_error, 6),
        }


@dataclass(frozen=True)
class ComparisonReport:
    """Ranked multi-schedule comparison report."""

    dataset_size: int
    noisy_pair_count: int
    best_by_kl_penalized_reward: str
    best_by_win_rate: str
    lowest_kl: str
    rankings: tuple[ScheduleComparisonRow, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset_size": self.dataset_size,
            "noisy_pair_count": self.noisy_pair_count,
            "best_by_kl_penalized_reward": self.best_by_kl_penalized_reward,
            "best_by_win_rate": self.best_by_win_rate,
            "lowest_kl": self.lowest_kl,
            "rankings": [row.to_dict() for row in self.rankings],
        }


def generate_preference_dataset(
    num_pairs: int = 24,
    noise_rate: float = 0.1,
    seed: int = 42,
) -> list[PreferencePair]:
    """Generate a deterministic synthetic dataset of preference pairs."""
    if num_pairs < 1:
        raise ValueError(f"num_pairs must be >= 1, got {num_pairs}")
    nr = _validate_finite("noise_rate", noise_rate)
    if nr < 0.0 or nr > 0.5:
        raise ValueError(f"noise_rate must be in [0.0, 0.5], got {nr}")

    rng = random.Random(seed)
    pairs: list[PreferencePair] = []
    for idx in range(num_pairs):
        base_ref = rng.uniform(-6.5, -2.5)
        ref_gap = rng.uniform(-0.45, 0.45)
        chosen_ref = min(-0.2, base_ref + 0.5 * ref_gap)
        rejected_ref = min(-0.2, base_ref - 0.5 * ref_gap)

        is_noisy = rng.random() < nr
        if is_noisy:
            # Noisy annotation: true quality favors the rejected item.
            true_r_chosen = rng.uniform(0.1, 0.45)
            true_r_rejected = rng.uniform(0.65, 1.0)
        else:
            true_r_chosen = rng.uniform(0.7, 1.05)
            true_r_rejected = rng.uniform(0.05, 0.4)

        pairs.append(
            PreferencePair(
                pair_id=f"pair-{idx:03d}",
                chosen_logp_ref=chosen_ref,
                rejected_logp_ref=rejected_ref,
                chosen_logp_policy=chosen_ref,
                rejected_logp_policy=rejected_ref,
                true_reward_chosen=true_r_chosen,
                true_reward_rejected=true_r_rejected,
                noisy_label=is_noisy,
            )
        )
    return pairs


def _evaluate_step(
    pairs: Sequence[PreferencePair],
    beta: float,
    config: SimulationConfig,
    step: int,
) -> StepMetrics:
    n = len(pairs)
    total_loss = 0.0
    total_reward_margin = 0.0
    total_log_ratio_margin = 0.0
    wins = 0
    total_kl = 0.0
    total_expected_reward = 0.0

    eps = config.label_smoothing if config.objective == "cdpo" else 0.0

    for pair in pairs:
        if config.objective in ("dpo", "cdpo"):
            loss = dpo_loss(pair, beta=beta, label_smoothing=eps)
        elif config.objective == "ipo":
            loss = ipo_loss(pair, beta=beta)
        else:
            # SFT baseline: negative log-likelihood on chosen response only.
            loss = -pair.chosen_logp_policy

        _, _, reward_margin = dpo_implicit_rewards(pair, beta=beta)
        lr_margin = pair.log_ratio_margin()

        total_loss += loss
        total_reward_margin += reward_margin
        total_log_ratio_margin += lr_margin

        if lr_margin > 0.0:
            wins += 1

        # Pairwise KL average over chosen and rejected responses.
        pair_kl = 0.5 * (
            kl_k3_estimate(pair.chosen_logp_policy, pair.chosen_logp_ref)
            + kl_k3_estimate(pair.rejected_logp_policy, pair.rejected_logp_ref)
        )
        total_kl += pair_kl

        # Policy preference probability induced by current log-prob difference.
        p_choose_w = sigmoid(pair.chosen_logp_policy - pair.rejected_logp_policy)
        total_expected_reward += (
            p_choose_w * pair.true_reward_chosen
            + (1.0 - p_choose_w) * pair.true_reward_rejected
        )

    mean_kl = total_kl / n
    expected_reward = total_expected_reward / n
    penalized = rlhf_kl_objective(expected_reward, mean_kl, config.eval_kl_penalty)

    return StepMetrics(
        step=step,
        beta=beta,
        mean_loss=total_loss / n,
        mean_reward_margin=total_reward_margin / n,
        mean_log_ratio_margin=total_log_ratio_margin / n,
        win_rate=wins / n,
        mean_kl_k3=mean_kl,
        expected_true_reward=expected_reward,
        kl_penalized_reward=penalized,
    )


def _update_pairs(
    pairs: Sequence[PreferencePair],
    beta: float,
    config: SimulationConfig,
) -> list[PreferencePair]:
    """Perform one deterministic gradient step on policy log-probabilities."""
    updated: list[PreferencePair] = []
    lr = config.learning_rate
    eps = config.label_smoothing if config.objective == "cdpo" else 0.0
    max_shift = config.max_logp_shift

    for pair in pairs:
        lr_margin = pair.log_ratio_margin()
        if config.objective in ("dpo", "cdpo"):
            # dL / d(logp_w) = -beta * ((1 - eps) - sigmoid(beta * lr_margin))
            # dL / d(logp_l) = +beta * ((1 - eps) - sigmoid(beta * lr_margin))
            # Include a 1/(1 + beta) effective step damping reflecting KL stiffness.
            prob_w = sigmoid(beta * lr_margin)
            grad_scale = (1.0 - eps) - prob_w
            step_delta = lr * grad_scale / (1.0 + beta)
            new_chosen = pair.chosen_logp_policy + step_delta
            new_rejected = pair.rejected_logp_policy - step_delta
        elif config.objective == "ipo":
            # dL / d(lr_margin) = 2 * (lr_margin - 1 / (2 * beta))
            target_margin = 1.0 / (2.0 * beta)
            grad = 2.0 * (lr_margin - target_margin)
            step_delta = lr * 0.25 * grad
            new_chosen = pair.chosen_logp_policy - step_delta
            new_rejected = pair.rejected_logp_policy + step_delta
        else:
            # SFT baseline: directly increases chosen logp without reference anchor.
            new_chosen = pair.chosen_logp_policy + lr * 0.5
            new_rejected = pair.rejected_logp_policy - lr * 0.1

        # Enforce valid log-probability range (<= 0.0) and bounded shift from reference.
        new_chosen = max(
            pair.chosen_logp_ref - max_shift,
            min(0.0, min(pair.chosen_logp_ref + max_shift, new_chosen)),
        )
        new_rejected = max(
            pair.rejected_logp_ref - max_shift,
            min(0.0, min(pair.rejected_logp_ref + max_shift, new_rejected)),
        )

        updated.append(
            PreferencePair(
                pair_id=pair.pair_id,
                chosen_logp_ref=pair.chosen_logp_ref,
                rejected_logp_ref=pair.rejected_logp_ref,
                chosen_logp_policy=new_chosen,
                rejected_logp_policy=new_rejected,
                true_reward_chosen=pair.true_reward_chosen,
                true_reward_rejected=pair.true_reward_rejected,
                noisy_label=pair.noisy_label,
            )
        )
    return updated


def simulate_schedule(
    pairs: Sequence[PreferencePair],
    schedule: BetaSchedule,
    config: SimulationConfig | None = None,
) -> SimulationResult:
    """Run a deterministic preference-optimization trajectory for a beta schedule."""
    if not pairs:
        raise ValueError("pairs must contain at least one PreferencePair")
    cfg = config if config is not None else SimulationConfig()

    current_pairs = list(pairs)
    history: list[StepMetrics] = []
    current_beta = schedule.beta_start
    observed_kl: float | None = None

    for step in range(cfg.num_steps):
        current_beta = evaluate_beta(
            schedule=schedule,
            step=step,
            total_steps=cfg.num_steps,
            current_beta=current_beta,
            observed_kl=observed_kl,
        )
        metrics = _evaluate_step(current_pairs, beta=current_beta, config=cfg, step=step)
        history.append(metrics)
        observed_kl = metrics.mean_kl_k3

        if step < cfg.num_steps - 1:
            current_pairs = _update_pairs(current_pairs, beta=current_beta, config=cfg)

    peak_step_metric = max(history, key=lambda m: m.kl_penalized_reward)
    final_metrics = history[-1]
    initial_kl = history[0].mean_kl_k3
    kl_drift_ratio = final_metrics.mean_kl_k3 / max(initial_kl, 1e-6)

    return SimulationResult(
        schedule=schedule,
        config=cfg,
        history=tuple(history),
        final_metrics=final_metrics,
        peak_kl_penalized_reward=peak_step_metric.kl_penalized_reward,
        peak_step=peak_step_metric.step,
        kl_drift_ratio=kl_drift_ratio,
    )


def compare_schedules(
    pairs: Sequence[PreferencePair],
    specs: Sequence[tuple[BetaSchedule, SimulationConfig]],
) -> ComparisonReport:
    """Compare multiple (BetaSchedule, SimulationConfig) runs on the same dataset."""
    if not pairs:
        raise ValueError("pairs must contain at least one PreferencePair")
    if not specs:
        raise ValueError("specs must contain at least one (BetaSchedule, SimulationConfig) entry")

    rows: list[ScheduleComparisonRow] = []
    for schedule, cfg in specs:
        result = simulate_schedule(pairs, schedule=schedule, config=cfg)
        fm = result.final_metrics
        rows.append(
            ScheduleComparisonRow(
                name=schedule.name,
                objective=cfg.objective,
                schedule_kind=schedule.kind,
                final_beta=fm.beta,
                final_loss=fm.mean_loss,
                final_win_rate=fm.win_rate,
                final_kl_k3=fm.mean_kl_k3,
                final_kl_penalized_reward=fm.kl_penalized_reward,
                peak_kl_penalized_reward=result.peak_kl_penalized_reward,
                kl_target_error=abs(fm.mean_kl_k3 - schedule.target_kl),
            )
        )

    ranked = sorted(rows, key=lambda r: r.final_kl_penalized_reward, reverse=True)
    best_reward = ranked[0].name
    best_win = max(rows, key=lambda r: (r.final_win_rate, -r.final_kl_k3)).name
    lowest_kl = min(rows, key=lambda r: r.final_kl_k3).name
    noisy_count = sum(1 for p in pairs if p.noisy_label)

    return ComparisonReport(
        dataset_size=len(pairs),
        noisy_pair_count=noisy_count,
        best_by_kl_penalized_reward=best_reward,
        best_by_win_rate=best_win,
        lowest_kl=lowest_kl,
        rankings=tuple(ranked),
    )
