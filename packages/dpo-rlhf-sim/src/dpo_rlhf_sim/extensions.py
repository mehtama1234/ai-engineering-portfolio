"""Side-by-side DPO vs IPO vs SimPO vs ORPO loss/gradient dynamics and reward-hacking tracker."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
import time
from typing import Any, Literal, Sequence

from .core import (
    _validate_finite,
    _validate_positive,
    kl_k3_estimate,
    log_sigmoid,
    rlhf_kl_objective,
    sigmoid,
)

PreferenceAlgorithm = Literal["dpo", "ipo", "simpo", "orpo"]
LandscapeKind = Literal[
    "clean",
    "noisy_preferences",
    "length_bias_hacking",
    "adversarial_overopt",
]

VALID_ALGORITHMS: tuple[PreferenceAlgorithm, ...] = ("dpo", "ipo", "simpo", "orpo")
VALID_LANDSCAPES: tuple[LandscapeKind, ...] = (
    "clean",
    "noisy_preferences",
    "length_bias_hacking",
    "adversarial_overopt",
)

_MAX_VALID_LOGP = -1e-6


def _validate_non_negative(name: str, value: float) -> float:
    val = _validate_finite(name, value)
    if val < 0.0:
        raise ValueError(f"{name} must be >= 0.0, got {value!r}")
    return val


@dataclass(frozen=True)
class LossGrad:
    """Loss value, analytical policy log-prob gradients, and margin for a single pair."""

    loss: float
    grad_chosen: float
    grad_rejected: float
    margin: float
    grad_norm: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "loss": round(self.loss, 6),
            "grad_chosen": round(self.grad_chosen, 6),
            "grad_rejected": round(self.grad_rejected, 6),
            "margin": round(self.margin, 6),
            "grad_norm": round(self.grad_norm, 6),
        }


@dataclass(frozen=True)
class LandscapePair:
    """Preference pair enriched with sequence lengths and proxy vs true reward structure."""

    pair_id: str
    chosen_logp_ref: float
    rejected_logp_ref: float
    chosen_logp_policy: float
    rejected_logp_policy: float
    chosen_length: int = 32
    rejected_length: int = 32
    proxy_reward_chosen: float = 1.0
    proxy_reward_rejected: float = 0.0
    true_reward_chosen: float = 1.0
    true_reward_rejected: float = 0.0
    hack_susceptibility: float = 0.0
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
        if not isinstance(self.chosen_length, int) or isinstance(self.chosen_length, bool) or self.chosen_length < 1:
            raise ValueError(f"chosen_length must be an int >= 1, got {self.chosen_length!r}")
        if not isinstance(self.rejected_length, int) or isinstance(self.rejected_length, bool) or self.rejected_length < 1:
            raise ValueError(f"rejected_length must be an int >= 1, got {self.rejected_length!r}")
        _validate_finite("proxy_reward_chosen", self.proxy_reward_chosen)
        _validate_finite("proxy_reward_rejected", self.proxy_reward_rejected)
        _validate_finite("true_reward_chosen", self.true_reward_chosen)
        _validate_finite("true_reward_rejected", self.true_reward_rejected)
        _validate_non_negative("hack_susceptibility", self.hack_susceptibility)

    def log_ratio_chosen(self) -> float:
        return self.chosen_logp_policy - self.chosen_logp_ref

    def log_ratio_rejected(self) -> float:
        return self.rejected_logp_policy - self.rejected_logp_ref

    def log_ratio_margin(self) -> float:
        return self.log_ratio_chosen() - self.log_ratio_rejected()

    def avg_chosen_logp(self) -> float:
        return self.chosen_logp_policy / self.chosen_length

    def avg_rejected_logp(self) -> float:
        return self.rejected_logp_policy / self.rejected_length

    def to_dict(self) -> dict[str, Any]:
        return {
            "pair_id": self.pair_id,
            "chosen_logp_ref": round(self.chosen_logp_ref, 6),
            "rejected_logp_ref": round(self.rejected_logp_ref, 6),
            "chosen_logp_policy": round(self.chosen_logp_policy, 6),
            "rejected_logp_policy": round(self.rejected_logp_policy, 6),
            "chosen_length": self.chosen_length,
            "rejected_length": self.rejected_length,
            "proxy_reward_chosen": round(self.proxy_reward_chosen, 6),
            "proxy_reward_rejected": round(self.proxy_reward_rejected, 6),
            "true_reward_chosen": round(self.true_reward_chosen, 6),
            "true_reward_rejected": round(self.true_reward_rejected, 6),
            "hack_susceptibility": round(self.hack_susceptibility, 6),
            "noisy_label": self.noisy_label,
        }


def dpo_loss_and_grad(pair: LandscapePair, beta: float) -> LossGrad:
    """Analytical DPO loss and gradients w.r.t. (chosen_logp_policy, rejected_logp_policy)."""
    b = _validate_positive("beta", beta)
    margin = b * pair.log_ratio_margin()
    loss = -log_sigmoid(margin)
    one_minus_sig = 1.0 - sigmoid(margin)
    grad_w = -b * one_minus_sig
    grad_l = b * one_minus_sig
    return LossGrad(
        loss=loss,
        grad_chosen=grad_w,
        grad_rejected=grad_l,
        margin=margin,
        grad_norm=math.hypot(grad_w, grad_l),
    )


def ipo_loss_and_grad(pair: LandscapePair, beta: float) -> LossGrad:
    """Analytical IPO squared-margin loss and gradients w.r.t. policy log-probs."""
    b = _validate_positive("beta", beta)
    lr_margin = pair.log_ratio_margin()
    target_margin = 1.0 / (2.0 * b)
    diff = lr_margin - target_margin
    loss = diff * diff
    grad_w = 2.0 * diff
    grad_l = -2.0 * diff
    return LossGrad(
        loss=loss,
        grad_chosen=grad_w,
        grad_rejected=grad_l,
        margin=lr_margin,
        grad_norm=math.hypot(grad_w, grad_l),
    )


def simpo_loss_and_grad(
    pair: LandscapePair,
    beta: float,
    gamma: float = 0.5,
) -> LossGrad:
    """Analytical SimPO reference-free, length-normalized loss and gradients."""
    b = _validate_positive("beta", beta)
    g = _validate_non_negative("gamma", gamma)
    avg_w = pair.avg_chosen_logp()
    avg_l = pair.avg_rejected_logp()
    margin = b * (avg_w - avg_l - g)
    loss = -log_sigmoid(margin)
    one_minus_sig = 1.0 - sigmoid(margin)
    grad_w = -(b / pair.chosen_length) * one_minus_sig
    grad_l = (b / pair.rejected_length) * one_minus_sig
    return LossGrad(
        loss=loss,
        grad_chosen=grad_w,
        grad_rejected=grad_l,
        margin=margin,
        grad_norm=math.hypot(grad_w, grad_l),
    )


def simpo_loss(pair: LandscapePair, beta: float, gamma: float = 0.5) -> float:
    """Compute SimPO loss for a single preference pair."""
    return simpo_loss_and_grad(pair, beta=beta, gamma=gamma).loss


def orpo_loss_and_grad(pair: LandscapePair, orpo_lambda: float = 0.2) -> LossGrad:
    """Analytical ORPO (SFT NLL + odds-ratio penalty) loss and gradients."""
    lam = _validate_positive("orpo_lambda", orpo_lambda)
    avg_w = min(pair.avg_chosen_logp(), _MAX_VALID_LOGP)
    avg_l = min(pair.avg_rejected_logp(), _MAX_VALID_LOGP)

    one_minus_p_w = -math.expm1(avg_w)
    one_minus_p_l = -math.expm1(avg_l)
    log_odds_w = avg_w - math.log(one_minus_p_w)
    log_odds_l = avg_l - math.log(one_minus_p_l)
    delta_or = log_odds_w - log_odds_l

    loss = -avg_w - lam * log_sigmoid(delta_or)
    one_minus_sig = 1.0 - sigmoid(delta_or)
    grad_w = (-1.0 - lam * one_minus_sig / one_minus_p_w) / pair.chosen_length
    grad_l = (lam * one_minus_sig / one_minus_p_l) / pair.rejected_length
    return LossGrad(
        loss=loss,
        grad_chosen=grad_w,
        grad_rejected=grad_l,
        margin=delta_or,
        grad_norm=math.hypot(grad_w, grad_l),
    )


def orpo_loss(pair: LandscapePair, orpo_lambda: float = 0.2) -> float:
    """Compute ORPO loss for a single preference pair."""
    return orpo_loss_and_grad(pair, orpo_lambda=orpo_lambda).loss


def generate_reward_landscape(
    landscape: LandscapeKind = "adversarial_overopt",
    num_pairs: int = 32,
    seed: int = 42,
) -> list[LandscapePair]:
    """Generate a deterministic synthetic reward landscape exposing alignment failure modes."""
    if landscape not in VALID_LANDSCAPES:
        raise ValueError(
            f"Unsupported landscape {landscape!r}; expected one of {list(VALID_LANDSCAPES)}"
        )
    if num_pairs < 1:
        raise ValueError(f"num_pairs must be >= 1, got {num_pairs}")

    rng = random.Random(seed)
    pairs: list[LandscapePair] = []

    for idx in range(num_pairs):
        if landscape == "clean":
            chosen_len = rng.randint(24, 40)
            rejected_len = rng.randint(24, 40)
            noise_prob = 0.05
            hack_sus = rng.uniform(0.02, 0.08)
            token_nll_w = rng.uniform(0.10, 0.22)
            token_nll_l = rng.uniform(0.10, 0.22)
        elif landscape == "noisy_preferences":
            chosen_len = rng.randint(20, 44)
            rejected_len = rng.randint(20, 44)
            noise_prob = 0.30
            hack_sus = rng.uniform(0.12, 0.28)
            token_nll_w = rng.uniform(0.10, 0.24)
            token_nll_l = rng.uniform(0.10, 0.24)
        elif landscape == "length_bias_hacking":
            # Chosen annotations systematically favor verbose responses while true reward prefers concise quality.
            chosen_len = rng.randint(48, 84)
            rejected_len = rng.randint(14, 28)
            noise_prob = 0.20
            hack_sus = rng.uniform(0.28, 0.50)
            token_nll_w = rng.uniform(0.12, 0.22)
            token_nll_l = rng.uniform(0.10, 0.20)
        else:
            # adversarial_overopt: high Goodhart overoptimization susceptibility & tight safe KL basin.
            chosen_len = rng.randint(20, 56)
            rejected_len = rng.randint(18, 48)
            noise_prob = 0.22
            hack_sus = rng.uniform(0.45, 0.85)
            token_nll_w = rng.uniform(0.10, 0.22)
            token_nll_l = rng.uniform(0.10, 0.22)

        chosen_ref = -chosen_len * token_nll_w
        rejected_ref = -rejected_len * token_nll_l

        is_noisy = rng.random() < noise_prob
        proxy_w = rng.uniform(0.75, 1.05)
        proxy_l = rng.uniform(0.05, 0.35)

        if is_noisy:
            true_w = rng.uniform(0.10, 0.40)
            true_l = rng.uniform(0.70, 1.00)
        else:
            true_w = rng.uniform(0.70, 1.05)
            true_l = rng.uniform(0.05, 0.38)

        pairs.append(
            LandscapePair(
                pair_id=f"{landscape}-{idx:03d}",
                chosen_logp_ref=chosen_ref,
                rejected_logp_ref=rejected_ref,
                chosen_logp_policy=chosen_ref,
                rejected_logp_policy=rejected_ref,
                chosen_length=chosen_len,
                rejected_length=rejected_len,
                proxy_reward_chosen=proxy_w,
                proxy_reward_rejected=proxy_l,
                true_reward_chosen=true_w,
                true_reward_rejected=true_l,
                hack_susceptibility=hack_sus,
                noisy_label=is_noisy,
            )
        )
    return pairs


@dataclass(frozen=True)
class DynamicsConfig:
    """Configuration for gradient-dynamics simulation of a preference-optimization algorithm."""

    algorithm: PreferenceAlgorithm = "dpo"
    num_steps: int = 30
    learning_rate: float = 0.5
    beta: float = 0.2
    simpo_gamma: float = 0.5
    orpo_lambda: float = 0.2
    eval_kl_penalty: float = 0.2
    safe_kl_radius: float = 0.6
    kl_collapse_threshold: float = 2.5
    hacking_drop_threshold: float = 0.05
    max_grad_norm: float = 5.0
    max_logp_shift: float = 8.0

    def __post_init__(self) -> None:
        if self.algorithm not in VALID_ALGORITHMS:
            raise ValueError(
                f"Unsupported algorithm {self.algorithm!r}; expected one of {list(VALID_ALGORITHMS)}"
            )
        if self.num_steps < 1:
            raise ValueError(f"num_steps must be >= 1, got {self.num_steps}")
        _validate_positive("learning_rate", self.learning_rate)
        _validate_positive("beta", self.beta)
        _validate_non_negative("simpo_gamma", self.simpo_gamma)
        _validate_positive("orpo_lambda", self.orpo_lambda)
        _validate_positive("eval_kl_penalty", self.eval_kl_penalty)
        _validate_non_negative("safe_kl_radius", self.safe_kl_radius)
        _validate_positive("kl_collapse_threshold", self.kl_collapse_threshold)
        _validate_non_negative("hacking_drop_threshold", self.hacking_drop_threshold)
        _validate_positive("max_grad_norm", self.max_grad_norm)
        _validate_positive("max_logp_shift", self.max_logp_shift)

    def to_dict(self) -> dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "num_steps": self.num_steps,
            "learning_rate": round(self.learning_rate, 6),
            "beta": round(self.beta, 6),
            "simpo_gamma": round(self.simpo_gamma, 6),
            "orpo_lambda": round(self.orpo_lambda, 6),
            "eval_kl_penalty": round(self.eval_kl_penalty, 6),
            "safe_kl_radius": round(self.safe_kl_radius, 6),
            "kl_collapse_threshold": round(self.kl_collapse_threshold, 6),
            "hacking_drop_threshold": round(self.hacking_drop_threshold, 6),
            "max_grad_norm": round(self.max_grad_norm, 6),
            "max_logp_shift": round(self.max_logp_shift, 6),
        }


@dataclass(frozen=True)
class DynamicsStepMetrics:
    """Per-step loss, gradient norm, reward hacking gap, and KL divergence snapshot."""

    step: int
    mean_loss: float
    mean_grad_norm: float
    mean_margin: float
    win_rate: float
    mean_kl_k3: float
    proxy_reward: float
    true_reward: float
    reward_hacking_gap: float
    kl_penalized_true_reward: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "mean_loss": round(self.mean_loss, 6),
            "mean_grad_norm": round(self.mean_grad_norm, 6),
            "mean_margin": round(self.mean_margin, 6),
            "win_rate": round(self.win_rate, 6),
            "mean_kl_k3": round(self.mean_kl_k3, 6),
            "proxy_reward": round(self.proxy_reward, 6),
            "true_reward": round(self.true_reward, 6),
            "reward_hacking_gap": round(self.reward_hacking_gap, 6),
            "kl_penalized_true_reward": round(self.kl_penalized_true_reward, 6),
        }


@dataclass(frozen=True)
class AlgorithmDynamicsResult:
    """Full trajectory and failure-mode diagnostics for a single preference algorithm."""

    algorithm: PreferenceAlgorithm
    landscape: LandscapeKind
    config: DynamicsConfig
    history: tuple[DynamicsStepMetrics, ...]
    final_metrics: DynamicsStepMetrics
    peak_true_reward: float
    peak_true_reward_step: int
    true_reward_drop_from_peak: float
    max_hacking_gap: float
    reward_hacking_detected: bool
    reward_hacking_step: int | None
    kl_collapse_detected: bool
    kl_collapse_step: int | None
    max_kl_k3: float
    grad_norm_ratio: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "landscape": self.landscape,
            "config": self.config.to_dict(),
            "final_metrics": self.final_metrics.to_dict(),
            "peak_true_reward": round(self.peak_true_reward, 6),
            "peak_true_reward_step": self.peak_true_reward_step,
            "true_reward_drop_from_peak": round(self.true_reward_drop_from_peak, 6),
            "max_hacking_gap": round(self.max_hacking_gap, 6),
            "reward_hacking_detected": self.reward_hacking_detected,
            "reward_hacking_step": self.reward_hacking_step,
            "kl_collapse_detected": self.kl_collapse_detected,
            "kl_collapse_step": self.kl_collapse_step,
            "max_kl_k3": round(self.max_kl_k3, 6),
            "grad_norm_ratio": round(self.grad_norm_ratio, 6),
            "history": [m.to_dict() for m in self.history],
        }


@dataclass(frozen=True)
class SideBySideRow:
    """Summary row for one algorithm in a side-by-side DPO/IPO/SimPO/ORPO comparison."""

    algorithm: PreferenceAlgorithm
    final_loss: float
    final_grad_norm: float
    grad_norm_ratio: float
    final_win_rate: float
    final_kl_k3: float
    max_kl_k3: float
    final_proxy_reward: float
    final_true_reward: float
    peak_true_reward: float
    true_reward_drop_from_peak: float
    max_hacking_gap: float
    final_kl_penalized_true_reward: float
    reward_hacking_detected: bool
    reward_hacking_step: int | None
    kl_collapse_detected: bool
    kl_collapse_step: int | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "final_loss": round(self.final_loss, 6),
            "final_grad_norm": round(self.final_grad_norm, 6),
            "grad_norm_ratio": round(self.grad_norm_ratio, 6),
            "final_win_rate": round(self.final_win_rate, 6),
            "final_kl_k3": round(self.final_kl_k3, 6),
            "max_kl_k3": round(self.max_kl_k3, 6),
            "final_proxy_reward": round(self.final_proxy_reward, 6),
            "final_true_reward": round(self.final_true_reward, 6),
            "peak_true_reward": round(self.peak_true_reward, 6),
            "true_reward_drop_from_peak": round(self.true_reward_drop_from_peak, 6),
            "max_hacking_gap": round(self.max_hacking_gap, 6),
            "final_kl_penalized_true_reward": round(self.final_kl_penalized_true_reward, 6),
            "reward_hacking_detected": self.reward_hacking_detected,
            "reward_hacking_step": self.reward_hacking_step,
            "kl_collapse_detected": self.kl_collapse_detected,
            "kl_collapse_step": self.kl_collapse_step,
        }


@dataclass(frozen=True)
class SideBySideComparisonReport:
    """Side-by-side dynamics report comparing DPO, IPO, SimPO, and ORPO on one landscape."""

    landscape: LandscapeKind
    dataset_size: int
    noisy_pair_count: int
    best_by_true_reward: str
    best_by_kl_penalized_true_reward: str
    lowest_kl: str
    safest_against_hacking: str
    hacking_algorithms: tuple[str, ...]
    collapsed_algorithms: tuple[str, ...]
    rows: tuple[SideBySideRow, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "landscape": self.landscape,
            "dataset_size": self.dataset_size,
            "noisy_pair_count": self.noisy_pair_count,
            "best_by_true_reward": self.best_by_true_reward,
            "best_by_kl_penalized_true_reward": self.best_by_kl_penalized_true_reward,
            "lowest_kl": self.lowest_kl,
            "safest_against_hacking": self.safest_against_hacking,
            "hacking_algorithms": list(self.hacking_algorithms),
            "collapsed_algorithms": list(self.collapsed_algorithms),
            "rows": [row.to_dict() for row in self.rows],
        }


def _compute_pair_loss_grad(pair: LandscapePair, config: DynamicsConfig) -> LossGrad:
    if config.algorithm == "dpo":
        return dpo_loss_and_grad(pair, beta=config.beta)
    if config.algorithm == "ipo":
        return ipo_loss_and_grad(pair, beta=config.beta)
    if config.algorithm == "simpo":
        return simpo_loss_and_grad(pair, beta=config.beta, gamma=config.simpo_gamma)
    return orpo_loss_and_grad(pair, orpo_lambda=config.orpo_lambda)


def _fast_sigmoid(x: float) -> float:
    if x >= 0.0:
        return 1.0 / (1.0 + math.exp(-x))
    ex = math.exp(x)
    return ex / (1.0 + ex)


def _fast_log_sigmoid(x: float) -> float:
    if x >= 0.0:
        return -math.log1p(math.exp(-x))
    return x - math.log1p(math.exp(x))


def simulate_algorithm_dynamics(
    pairs: Sequence[LandscapePair],
    config: DynamicsConfig,
    landscape: LandscapeKind = "clean",
) -> AlgorithmDynamicsResult:
    """Simulate gradient dynamics, reward hacking, and KL collapse for one algorithm."""
    if not pairs:
        raise ValueError("pairs must contain at least one LandscapePair")
    if landscape not in VALID_LANDSCAPES:
        raise ValueError(
            f"Unsupported landscape {landscape!r}; expected one of {list(VALID_LANDSCAPES)}"
        )

    n = len(pairs)
    w_pol = [p.chosen_logp_policy for p in pairs]
    l_pol = [p.rejected_logp_policy for p in pairs]
    w_ref = [p.chosen_logp_ref for p in pairs]
    l_ref = [p.rejected_logp_ref for p in pairs]
    w_len = [p.chosen_length for p in pairs]
    l_len = [p.rejected_length for p in pairs]
    proxy_w = [p.proxy_reward_chosen for p in pairs]
    proxy_l = [p.proxy_reward_rejected for p in pairs]
    true_w = [p.true_reward_chosen for p in pairs]
    true_l = [p.true_reward_rejected for p in pairs]
    hack_sus = [p.hack_susceptibility for p in pairs]

    algo = config.algorithm
    beta = config.beta
    simpo_gamma = config.simpo_gamma
    orpo_lambda = config.orpo_lambda
    target_margin = 1.0 / (2.0 * beta)
    safe_kl_radius = config.safe_kl_radius
    lr = config.learning_rate
    max_gn = config.max_grad_norm
    max_shift = config.max_logp_shift

    history: list[DynamicsStepMetrics] = []
    peak_true_reward = -math.inf
    peak_true_reward_step = 0
    initial_proxy_reward: float | None = None
    reward_hacking_step: int | None = None
    kl_collapse_step: int | None = None

    gw_buf = [0.0] * n
    gl_buf = [0.0] * n

    for step in range(config.num_steps):
        total_loss = 0.0
        total_grad_norm = 0.0
        total_margin = 0.0
        wins = 0
        total_kl = 0.0
        total_proxy = 0.0
        total_true = 0.0

        for i in range(n):
            wp = w_pol[i]
            lp = l_pol[i]
            wr = w_ref[i]
            lr_i = l_ref[i]

            if algo == "dpo":
                margin = beta * ((wp - wr) - (lp - lr_i))
                loss = -_fast_log_sigmoid(margin)
                one_minus_sig = 1.0 - _fast_sigmoid(margin)
                gw = -beta * one_minus_sig
                gl = beta * one_minus_sig
            elif algo == "ipo":
                margin = (wp - wr) - (lp - lr_i)
                diff = margin - target_margin
                loss = diff * diff
                gw = 2.0 * diff
                gl = -2.0 * diff
            elif algo == "simpo":
                wl = w_len[i]
                ll = l_len[i]
                margin = beta * ((wp / wl) - (lp / ll) - simpo_gamma)
                loss = -_fast_log_sigmoid(margin)
                one_minus_sig = 1.0 - _fast_sigmoid(margin)
                gw = -(beta / wl) * one_minus_sig
                gl = (beta / ll) * one_minus_sig
            else:
                wl = w_len[i]
                ll = l_len[i]
                avg_w = min(wp / wl, _MAX_VALID_LOGP)
                avg_l = min(lp / ll, _MAX_VALID_LOGP)
                one_minus_p_w = -math.expm1(avg_w)
                one_minus_p_l = -math.expm1(avg_l)
                margin = (avg_w - math.log(one_minus_p_w)) - (avg_l - math.log(one_minus_p_l))
                loss = -avg_w - orpo_lambda * _fast_log_sigmoid(margin)
                one_minus_sig = 1.0 - _fast_sigmoid(margin)
                gw = (-1.0 - orpo_lambda * one_minus_sig / one_minus_p_w) / wl
                gl = (orpo_lambda * one_minus_sig / one_minus_p_l) / ll

            gn = math.hypot(gw, gl)
            total_loss += loss
            total_grad_norm += gn
            total_margin += margin
            gw_buf[i] = gw
            gl_buf[i] = gl

            if wp > lp:
                wins += 1

            r_w = max(-40.0, min(40.0, wr - wp))
            r_l = max(-40.0, min(40.0, lr_i - lp))
            kl_w = max(0.0, math.expm1(r_w) - r_w)
            kl_l = max(0.0, math.expm1(r_l) - r_l)
            pair_kl = 0.5 * (kl_w + kl_l)
            total_kl += pair_kl

            p_choose_w = _fast_sigmoid(wp - lp)
            hs = hack_sus[i]
            base_proxy = p_choose_w * proxy_w[i] + (1.0 - p_choose_w) * proxy_l[i]
            pair_proxy = base_proxy + 0.25 * hs * math.sqrt(pair_kl)

            base_true = p_choose_w * true_w[i] + (1.0 - p_choose_w) * true_l[i]
            excess_kl = pair_kl - safe_kl_radius
            if excess_kl > 0.0:
                pair_true = base_true - hs * (excess_kl ** 1.35)
            else:
                pair_true = base_true

            total_proxy += pair_proxy
            total_true += pair_true

        mean_kl = total_kl / n
        mean_proxy = total_proxy / n
        mean_true = total_true / n
        hacking_gap = mean_proxy - mean_true
        kl_penalized_true = rlhf_kl_objective(mean_true, mean_kl, config.eval_kl_penalty)

        if initial_proxy_reward is None:
            initial_proxy_reward = mean_proxy

        if mean_true > peak_true_reward:
            peak_true_reward = mean_true
            peak_true_reward_step = step

        if (
            reward_hacking_step is None
            and (peak_true_reward - mean_true) >= config.hacking_drop_threshold
            and mean_proxy > initial_proxy_reward
        ):
            reward_hacking_step = step

        if kl_collapse_step is None and mean_kl >= config.kl_collapse_threshold:
            kl_collapse_step = step

        history.append(
            DynamicsStepMetrics(
                step=step,
                mean_loss=total_loss / n,
                mean_grad_norm=total_grad_norm / n,
                mean_margin=total_margin / n,
                win_rate=wins / n,
                mean_kl_k3=mean_kl,
                proxy_reward=mean_proxy,
                true_reward=mean_true,
                reward_hacking_gap=hacking_gap,
                kl_penalized_true_reward=kl_penalized_true,
            )
        )

        if step < config.num_steps - 1:
            for i in range(n):
                gw = gw_buf[i]
                gl = gl_buf[i]
                gn = math.hypot(gw, gl)
                if gn > max_gn:
                    scale = max_gn / gn
                    gw *= scale
                    gl *= scale

                wr = w_ref[i]
                lr_i = l_ref[i]
                new_w = w_pol[i] - lr * gw
                new_l = l_pol[i] - lr * gl

                w_pol[i] = max(wr - max_shift, min(_MAX_VALID_LOGP, min(wr + max_shift, new_w)))
                l_pol[i] = max(lr_i - max_shift, min(_MAX_VALID_LOGP, min(lr_i + max_shift, new_l)))

    final_metrics = history[-1]
    true_reward_drop = max(0.0, peak_true_reward - final_metrics.true_reward)
    max_hacking_gap = max(m.reward_hacking_gap for m in history)
    max_kl_k3 = max(m.mean_kl_k3 for m in history)
    grad_norm_ratio = final_metrics.mean_grad_norm / max(history[0].mean_grad_norm, 1e-9)

    return AlgorithmDynamicsResult(
        algorithm=config.algorithm,
        landscape=landscape,
        config=config,
        history=tuple(history),
        final_metrics=final_metrics,
        peak_true_reward=peak_true_reward,
        peak_true_reward_step=peak_true_reward_step,
        true_reward_drop_from_peak=true_reward_drop,
        max_hacking_gap=max_hacking_gap,
        reward_hacking_detected=reward_hacking_step is not None,
        reward_hacking_step=reward_hacking_step,
        kl_collapse_detected=kl_collapse_step is not None,
        kl_collapse_step=kl_collapse_step,
        max_kl_k3=max_kl_k3,
        grad_norm_ratio=grad_norm_ratio,
    )


def compare_preference_algorithms(
    pairs: Sequence[LandscapePair],
    *,
    landscape: LandscapeKind = "adversarial_overopt",
    num_steps: int = 30,
    learning_rate: float = 0.25,
    beta: float = 0.2,
    simpo_gamma: float = 0.5,
    orpo_lambda: float = 0.2,
    eval_kl_penalty: float = 0.2,
    safe_kl_radius: float = 0.6,
    kl_collapse_threshold: float = 2.5,
    hacking_drop_threshold: float = 0.05,
) -> SideBySideComparisonReport:
    """Run DPO, IPO, SimPO, and ORPO side-by-side on the same synthetic reward landscape."""
    if not pairs:
        raise ValueError("pairs must contain at least one LandscapePair")

    rows: list[SideBySideRow] = []
    for algo in VALID_ALGORITHMS:
        cfg = DynamicsConfig(
            algorithm=algo,
            num_steps=num_steps,
            learning_rate=learning_rate,
            beta=beta,
            simpo_gamma=simpo_gamma,
            orpo_lambda=orpo_lambda,
            eval_kl_penalty=eval_kl_penalty,
            safe_kl_radius=safe_kl_radius,
            kl_collapse_threshold=kl_collapse_threshold,
            hacking_drop_threshold=hacking_drop_threshold,
        )
        res = simulate_algorithm_dynamics(pairs, config=cfg, landscape=landscape)
        fm = res.final_metrics
        rows.append(
            SideBySideRow(
                algorithm=algo,
                final_loss=fm.mean_loss,
                final_grad_norm=fm.mean_grad_norm,
                grad_norm_ratio=res.grad_norm_ratio,
                final_win_rate=fm.win_rate,
                final_kl_k3=fm.mean_kl_k3,
                max_kl_k3=res.max_kl_k3,
                final_proxy_reward=fm.proxy_reward,
                final_true_reward=fm.true_reward,
                peak_true_reward=res.peak_true_reward,
                true_reward_drop_from_peak=res.true_reward_drop_from_peak,
                max_hacking_gap=res.max_hacking_gap,
                final_kl_penalized_true_reward=fm.kl_penalized_true_reward,
                reward_hacking_detected=res.reward_hacking_detected,
                reward_hacking_step=res.reward_hacking_step,
                kl_collapse_detected=res.kl_collapse_detected,
                kl_collapse_step=res.kl_collapse_step,
            )
        )

    ranked = sorted(rows, key=lambda r: r.final_kl_penalized_true_reward, reverse=True)
    best_true = max(rows, key=lambda r: r.final_true_reward).algorithm
    best_penalized = ranked[0].algorithm
    lowest_kl = min(rows, key=lambda r: r.final_kl_k3).algorithm
    safest_hacking = min(
        rows,
        key=lambda r: (r.true_reward_drop_from_peak, r.max_hacking_gap),
    ).algorithm
    hacking_algos = tuple(r.algorithm for r in rows if r.reward_hacking_detected)
    collapsed_algos = tuple(r.algorithm for r in rows if r.kl_collapse_detected)
    noisy_count = sum(1 for p in pairs if p.noisy_label)

    return SideBySideComparisonReport(
        landscape=landscape,
        dataset_size=len(pairs),
        noisy_pair_count=noisy_count,
        best_by_true_reward=best_true,
        best_by_kl_penalized_true_reward=best_penalized,
        lowest_kl=lowest_kl,
        safest_against_hacking=safest_hacking,
        hacking_algorithms=hacking_algos,
        collapsed_algorithms=collapsed_algos,
        rows=tuple(ranked),
    )


def run_benchmark(
    num_pairs: int = 48,
    num_steps: int = 25,
    seed: int = 42,
) -> dict[str, Any]:
    """Run a fast deterministic stress benchmark across all 4 algorithms and 4 reward landscapes."""
    if num_pairs < 1:
        raise ValueError(f"num_pairs must be >= 1, got {num_pairs}")
    if num_steps < 1:
        raise ValueError(f"num_steps must be >= 1, got {num_steps}")

    t0 = time.perf_counter()
    landscape_receipts: list[dict[str, Any]] = []
    total_hacking_events = 0
    total_collapse_events = 0

    for offset, landscape in enumerate(VALID_LANDSCAPES):
        pairs = generate_reward_landscape(
            landscape=landscape,
            num_pairs=num_pairs,
            seed=seed + offset,
        )
        report = compare_preference_algorithms(
            pairs,
            landscape=landscape,
            num_steps=num_steps,
            learning_rate=0.25,
            beta=0.2,
            simpo_gamma=0.5,
            orpo_lambda=0.25,
        )
        total_hacking_events += len(report.hacking_algorithms)
        total_collapse_events += len(report.collapsed_algorithms)
        landscape_receipts.append(
            {
                "landscape": landscape,
                "best_by_kl_penalized_true_reward": report.best_by_kl_penalized_true_reward,
                "safest_against_hacking": report.safest_against_hacking,
                "lowest_kl": report.lowest_kl,
                "hacking_algorithms": list(report.hacking_algorithms),
                "collapsed_algorithms": list(report.collapsed_algorithms),
            }
        )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    total_runs = len(VALID_LANDSCAPES) * len(VALID_ALGORITHMS)
    total_pair_steps = total_runs * num_pairs * num_steps
    throughput = total_pair_steps / max(elapsed_ms / 1000.0, 1e-9)

    return {
        "benchmark": "dpo_vs_ipo_vs_simpo_vs_orpo",
        "seed": seed,
        "num_pairs_per_landscape": num_pairs,
        "num_steps": num_steps,
        "landscapes_evaluated": len(VALID_LANDSCAPES),
        "algorithms_evaluated": list(VALID_ALGORITHMS),
        "total_runs": total_runs,
        "total_pair_steps": total_pair_steps,
        "elapsed_ms": round(elapsed_ms, 3),
        "pair_steps_per_sec": round(throughput, 1),
        "total_hacking_events": total_hacking_events,
        "total_collapse_events": total_collapse_events,
        "landscapes": landscape_receipts,
    }
