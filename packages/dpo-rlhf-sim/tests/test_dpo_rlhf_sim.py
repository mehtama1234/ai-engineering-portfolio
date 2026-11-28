"""Tests for dpo_rlhf_sim core primitives, schedules, simulation, and CLI."""

from __future__ import annotations

import json
import math
import pytest

from dpo_rlhf_sim import (
    VALID_ALGORITHMS,
    VALID_LANDSCAPES,
    BetaSchedule,
    DynamicsConfig,
    LandscapePair,
    PreferencePair,
    SimulationConfig,
    __version__,
    compare_preference_algorithms,
    compare_schedules,
    dpo_implicit_rewards,
    dpo_loss,
    dpo_loss_and_grad,
    evaluate_beta,
    generate_preference_dataset,
    generate_reward_landscape,
    ipo_loss,
    ipo_loss_and_grad,
    kl_k3_estimate,
    log_sigmoid,
    orpo_loss,
    orpo_loss_and_grad,
    rlhf_kl_objective,
    run_benchmark,
    sigmoid,
    simpo_loss,
    simpo_loss_and_grad,
    simulate_algorithm_dynamics,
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


def test_analytical_gradients_match_finite_differences_for_all_algorithms() -> None:
    pair = LandscapePair(
        pair_id="grad-check",
        chosen_logp_ref=-6.4,
        rejected_logp_ref=-3.1,
        chosen_logp_policy=-5.2,
        rejected_logp_policy=-3.8,
        chosen_length=40,
        rejected_length=15,
    )
    eps = 1e-6

    def _check_fd(loss_grad_fn) -> None:
        lg = loss_grad_fn(pair)
        p_w_plus = LandscapePair(
            pair_id=pair.pair_id,
            chosen_logp_ref=pair.chosen_logp_ref,
            rejected_logp_ref=pair.rejected_logp_ref,
            chosen_logp_policy=pair.chosen_logp_policy + eps,
            rejected_logp_policy=pair.rejected_logp_policy,
            chosen_length=pair.chosen_length,
            rejected_length=pair.rejected_length,
        )
        p_w_minus = LandscapePair(
            pair_id=pair.pair_id,
            chosen_logp_ref=pair.chosen_logp_ref,
            rejected_logp_ref=pair.rejected_logp_ref,
            chosen_logp_policy=pair.chosen_logp_policy - eps,
            rejected_logp_policy=pair.rejected_logp_policy,
            chosen_length=pair.chosen_length,
            rejected_length=pair.rejected_length,
        )
        fd_w = (loss_grad_fn(p_w_plus).loss - loss_grad_fn(p_w_minus).loss) / (2.0 * eps)

        p_l_plus = LandscapePair(
            pair_id=pair.pair_id,
            chosen_logp_ref=pair.chosen_logp_ref,
            rejected_logp_ref=pair.rejected_logp_ref,
            chosen_logp_policy=pair.chosen_logp_policy,
            rejected_logp_policy=pair.rejected_logp_policy + eps,
            chosen_length=pair.chosen_length,
            rejected_length=pair.rejected_length,
        )
        p_l_minus = LandscapePair(
            pair_id=pair.pair_id,
            chosen_logp_ref=pair.chosen_logp_ref,
            rejected_logp_ref=pair.rejected_logp_ref,
            chosen_logp_policy=pair.chosen_logp_policy,
            rejected_logp_policy=pair.rejected_logp_policy - eps,
            chosen_length=pair.chosen_length,
            rejected_length=pair.rejected_length,
        )
        fd_l = (loss_grad_fn(p_l_plus).loss - loss_grad_fn(p_l_minus).loss) / (2.0 * eps)

        assert math.isclose(lg.grad_chosen, fd_w, rel_tol=1e-5, abs_tol=1e-6)
        assert math.isclose(lg.grad_rejected, fd_l, rel_tol=1e-5, abs_tol=1e-6)
        assert math.isclose(lg.grad_norm, math.hypot(lg.grad_chosen, lg.grad_rejected), rel_tol=1e-9)

    _check_fd(lambda p: dpo_loss_and_grad(p, beta=0.25))
    _check_fd(lambda p: ipo_loss_and_grad(p, beta=0.25))
    _check_fd(lambda p: simpo_loss_and_grad(p, beta=0.4, gamma=0.3))
    _check_fd(lambda p: orpo_loss_and_grad(p, orpo_lambda=0.3))

    assert math.isclose(
        simpo_loss(pair, beta=0.4, gamma=0.3),
        simpo_loss_and_grad(pair, beta=0.4, gamma=0.3).loss,
        rel_tol=1e-12,
    )
    assert math.isclose(
        orpo_loss(pair, orpo_lambda=0.3),
        orpo_loss_and_grad(pair, orpo_lambda=0.3).loss,
        rel_tol=1e-12,
    )


def test_side_by_side_dynamics_determinism_and_all_landscapes() -> None:
    for landscape in VALID_LANDSCAPES:
        pairs = generate_reward_landscape(landscape=landscape, num_pairs=16, seed=19)
        rep_a = compare_preference_algorithms(pairs, landscape=landscape, num_steps=15)
        rep_b = compare_preference_algorithms(pairs, landscape=landscape, num_steps=15)
        assert rep_a.to_dict() == rep_b.to_dict()
        assert len(rep_a.rows) == 4
        assert {r.algorithm for r in rep_a.rows} == set(VALID_ALGORITHMS)
        # Rows are ranked descending by final_kl_penalized_true_reward.
        penalized_scores = [r.final_kl_penalized_true_reward for r in rep_a.rows]
        assert penalized_scores == sorted(penalized_scores, reverse=True)
        assert rep_a.rows[0].algorithm == rep_a.best_by_kl_penalized_true_reward


def test_adversarial_reward_hacking_kl_collapse_and_edge_cases() -> None:
    # Adversarial overoptimization landscape with tight safe KL radius and aggressive LR triggers
    # both reward hacking (proxy rises while true reward drops) and KL divergence collapse.
    pairs = generate_reward_landscape(landscape="adversarial_overopt", num_pairs=20, seed=99)
    cfg = DynamicsConfig(
        algorithm="dpo",
        num_steps=35,
        learning_rate=1.2,
        beta=0.3,
        safe_kl_radius=0.15,
        kl_collapse_threshold=1.5,
        hacking_drop_threshold=0.05,
    )
    res = simulate_algorithm_dynamics(pairs, config=cfg, landscape="adversarial_overopt")
    assert res.reward_hacking_detected is True
    assert res.reward_hacking_step is not None
    assert res.true_reward_drop_from_peak >= 0.05
    assert res.max_hacking_gap > 0.0
    assert res.kl_collapse_detected is True
    assert res.kl_collapse_step is not None
    assert res.max_kl_k3 >= 1.5

    # Boundary stability: near-zero log-probabilities stay finite for ORPO.
    near_zero_pair = LandscapePair(
        pair_id="near-zero",
        chosen_logp_ref=-1e-9,
        rejected_logp_ref=-0.5,
        chosen_logp_policy=-1e-9,
        rejected_logp_policy=-0.5,
        chosen_length=1,
        rejected_length=1,
    )
    orpo_lg = orpo_loss_and_grad(near_zero_pair, orpo_lambda=0.2)
    assert math.isfinite(orpo_lg.loss)
    assert math.isfinite(orpo_lg.grad_chosen)
    assert math.isfinite(orpo_lg.grad_rejected)

    # Input validation on invalid landscapes, lengths, and configs.
    with pytest.raises(ValueError):
        generate_reward_landscape(landscape="unknown", num_pairs=4)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        LandscapePair(
            pair_id="bad-len",
            chosen_logp_ref=-1.0,
            rejected_logp_ref=-1.0,
            chosen_logp_policy=-1.0,
            rejected_logp_policy=-1.0,
            chosen_length=0,
        )
    with pytest.raises(ValueError):
        DynamicsConfig(algorithm="ppo")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        simulate_algorithm_dynamics([], DynamicsConfig())


def test_cli_compare_algorithms_and_bench(capsys: pytest.CaptureFixture[str]) -> None:
    rc_cmp = cli_main(
        [
            "--compare-algorithms",
            "--landscape",
            "length_bias_hacking",
            "--steps",
            "12",
            "--pairs",
            "16",
            "--seed",
            "7",
        ]
    )
    assert rc_cmp == 0
    cmp_payload = json.loads(capsys.readouterr().out)
    assert cmp_payload["landscape"] == "length_bias_hacking"
    assert cmp_payload["dataset_size"] == 16
    assert len(cmp_payload["rows"]) == 4

    rc_bench = cli_main(["--bench", "--pairs", "16", "--steps", "10", "--seed", "42"])
    assert rc_bench == 0
    bench_payload = json.loads(capsys.readouterr().out)
    assert bench_payload["benchmark"] == "dpo_vs_ipo_vs_simpo_vs_orpo"
    assert bench_payload["landscapes_evaluated"] == 4
    assert bench_payload["algorithms_evaluated"] == ["dpo", "ipo", "simpo", "orpo"]
    assert bench_payload["total_pair_steps"] == 4 * 4 * 16 * 10
    assert bench_payload["elapsed_ms"] >= 0.0
    assert bench_payload["pair_steps_per_sec"] > 0.0
    assert len(bench_payload["landscapes"]) == 4

    # Direct API benchmark receipt matches deterministic structure.
    direct = run_benchmark(num_pairs=16, num_steps=10, seed=42)
    assert direct["landscapes"] == bench_payload["landscapes"]
