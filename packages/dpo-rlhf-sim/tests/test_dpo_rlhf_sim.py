"""Tests for dpo_rlhf_sim core primitives, schedules, simulation, and CLI."""

from __future__ import annotations

import json
import math
import pytest

from dpo_rlhf_sim import (
    BetaSchedule,
    PreferencePair,
    SimulationConfig,
    __version__,
    compare_schedules,
    dpo_implicit_rewards,
    dpo_loss,
    evaluate_beta,
    generate_preference_dataset,
    ipo_loss,
    kl_k3_estimate,
    log_sigmoid,
    rlhf_kl_objective,
    sigmoid,
    simulate_schedule,
)
from dpo_rlhf_sim.cli import main as cli_main


def test_numeric_primitives_and_losses() -> None:
    assert __version__ == "0.1.0"
    assert math.isclose(sigmoid(0.0), 0.5, rel_tol=1e-9)
    assert math.isclose(log_sigmoid(0.0), -math.log(2.0), rel_tol=1e-9)
    # Extreme values remain finite without overflow.
    assert math.isfinite(log_sigmoid(-1000.0))
    assert math.isfinite(log_sigmoid(1000.0))
    assert kl_k3_estimate(-3.0, -3.0) == 0.0
    assert kl_k3_estimate(-2.0, -3.0) > 0.0

    pair = PreferencePair(
        pair_id="p1",
        chosen_logp_ref=-3.0,
        rejected_logp_ref=-3.0,
        chosen_logp_policy=-2.0,
        rejected_logp_policy=-4.0,
    )
    r_w, r_l, margin = dpo_implicit_rewards(pair, beta=0.2)
    assert math.isclose(r_w, 0.2, rel_tol=1e-9)
    assert math.isclose(r_l, -0.2, rel_tol=1e-9)
    assert math.isclose(margin, 0.4, rel_tol=1e-9)

    loss_dpo = dpo_loss(pair, beta=0.2)
    loss_cdpo = dpo_loss(pair, beta=0.2, label_smoothing=0.1)
    assert loss_dpo < math.log(2.0)
    assert loss_cdpo > loss_dpo

    # IPO loss is zero exactly when log_ratio_margin == 1 / (2 * beta).
    assert math.isclose(ipo_loss(pair, beta=0.25), 0.0, abs_tol=1e-12)
    assert math.isclose(rlhf_kl_objective(0.8, 0.2, 0.5), 0.7, rel_tol=1e-9)


def test_beta_schedules_progression_and_adaptation() -> None:
    warmup = BetaSchedule(name="warmup", kind="linear_warmup", beta_start=0.1, beta_end=0.5)
    assert math.isclose(evaluate_beta(warmup, step=0, total_steps=5), 0.1, rel_tol=1e-9)
    assert math.isclose(evaluate_beta(warmup, step=2, total_steps=5), 0.3, rel_tol=1e-9)
    assert math.isclose(evaluate_beta(warmup, step=4, total_steps=5), 0.5, rel_tol=1e-9)

    cosine = BetaSchedule(name="cosine", kind="cosine_decay", beta_start=0.5, beta_end=0.1)
    assert math.isclose(evaluate_beta(cosine, step=0, total_steps=5), 0.5, rel_tol=1e-9)
    assert math.isclose(evaluate_beta(cosine, step=2, total_steps=5), 0.3, rel_tol=1e-9)
    assert math.isclose(evaluate_beta(cosine, step=4, total_steps=5), 0.1, rel_tol=1e-9)

    adaptive = BetaSchedule(
        name="adaptive",
        kind="kl_adaptive",
        beta_start=0.2,
        target_kl=0.1,
        adapt_rate=0.5,
    )
    # High observed KL should raise beta; low observed KL should lower beta.
    raised = evaluate_beta(adaptive, step=1, total_steps=10, current_beta=0.2, observed_kl=0.2)
    lowered = evaluate_beta(adaptive, step=1, total_steps=10, current_beta=0.2, observed_kl=0.02)
    assert raised > 0.2
    assert lowered < 0.2


def test_higher_beta_constrains_kl_and_comparison_is_deterministic() -> None:
    pairs = generate_preference_dataset(num_pairs=20, noise_rate=0.1, seed=7)
    cfg = SimulationConfig(objective="dpo", num_steps=20, learning_rate=0.3)

    low_beta_res = simulate_schedule(
        pairs,
        BetaSchedule(name="low-beta", kind="constant", beta_start=0.05),
        cfg,
    )
    high_beta_res = simulate_schedule(
        pairs,
        BetaSchedule(name="high-beta", kind="constant", beta_start=0.8),
        cfg,
    )

    assert low_beta_res.final_metrics.mean_kl_k3 > high_beta_res.final_metrics.mean_kl_k3
    assert low_beta_res.final_metrics.win_rate >= 0.8

    specs = [
        (BetaSchedule(name="dpo-low", kind="constant", beta_start=0.05), cfg),
        (BetaSchedule(name="dpo-high", kind="constant", beta_start=0.8), cfg),
        (
            BetaSchedule(name="sft", kind="constant", beta_start=0.2),
            SimulationConfig(objective="sft_baseline", num_steps=20, learning_rate=0.3),
        ),
    ]
    report_a = compare_schedules(pairs, specs)
    report_b = compare_schedules(pairs, specs)
    assert report_a.to_dict() == report_b.to_dict()
    assert len(report_a.rankings) == 3
    assert report_a.rankings[0].name == report_a.best_by_kl_penalized_reward


def test_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError):
        PreferencePair(
            pair_id="bad-logp",
            chosen_logp_ref=0.5,  # log-prob cannot be positive
            rejected_logp_ref=-1.0,
            chosen_logp_policy=-1.0,
            rejected_logp_policy=-1.0,
        )

    pair = generate_preference_dataset(num_pairs=1, seed=1)[0]
    with pytest.raises(ValueError):
        dpo_loss(pair, beta=0.0)
    with pytest.raises(ValueError):
        dpo_loss(pair, beta=0.1, label_smoothing=0.5)
    with pytest.raises(ValueError):
        simulate_schedule([], BetaSchedule(name="c", kind="constant", beta_start=0.1))
    with pytest.raises(ValueError):
        BetaSchedule(name="bad", kind="constant", beta_start=0.1, beta_min=0.5, beta_max=0.2)


def test_cli_demo_and_single_schedule(capsys: pytest.CaptureFixture[str]) -> None:
    rc_demo = cli_main(["--demo", "--steps", "10", "--pairs", "12", "--seed", "11"])
    assert rc_demo == 0
    demo_payload = json.loads(capsys.readouterr().out)
    assert demo_payload["dataset_size"] == 12
    assert len(demo_payload["rankings"]) == 8

    rc_single = cli_main(
        ["--schedule", "kl_adaptive", "--objective", "dpo", "--steps", "8", "--pairs", "10"]
    )
    assert rc_single == 0
    single_payload = json.loads(capsys.readouterr().out)
    assert single_payload["schedule"]["kind"] == "kl_adaptive"
    assert len(single_payload["history"]) == 8
