"""Core orchestration engine for PilotPulse (AI Workflow ROI & Canary Rollout Studio).

Composes all 5 wrapped zero-dependency packages:
1. ``workflow-roi-calc`` — unit economics, NPV, payback, Monte Carlo sensitivity
2. ``adoption-rework-sim`` — discrete-event rework queueing & multi-stage M/M/c simulation
3. ``ai-prd-scorer`` — 4-dimension PRD readiness rubric & structured markdown extraction
4. ``rollout-gatekeeper`` — Wilson-bound stage gatekeeper & sequential Bernoulli SPRT canary
5. ``tco-build-vs-buy`` — 12-month & 36-month hosted vs. fine-tuned vs. self-hosted TCO
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
import time
from typing import Any

from pilotpulse._bootstrap import (
    PRODUCT_ROOT,
    WRAPPED_PACKAGES,
    ensure_packages_on_path,
)

ensure_packages_on_path()

import adoption_rework_sim  # noqa: E402
from adoption_rework_sim import (  # noqa: E402
    SimulationConfig,
    compute_break_even,
    default_multistage_config,
    run_comparison,
    simulate_multistage_mmc,
)
import ai_prd_scorer  # noqa: E402
from ai_prd_scorer import (  # noqa: E402
    PRDSpec,
    analyze_markdown_prd,
    lint_prd,
)
import rollout_gatekeeper  # noqa: E402
from rollout_gatekeeper import (  # noqa: E402
    BernoulliSPRT,
    RolloutGatekeeper,
    RolloutStage,
    SPRTConfig,
    TelemetryWindow,
)
import tco_build_vs_buy  # noqa: E402
from tco_build_vs_buy import (  # noqa: E402
    Extended36mConfig,
    FinetunedOpenConfig,
    HostedApiConfig,
    SelfHostedGpuConfig,
    WorkloadProfile,
    compare_36m_tco,
    compare_tco,
)
import workflow_roi_calc  # noqa: E402
from workflow_roi_calc import (  # noqa: E402
    AdoptionCurve,
    InvestmentProfile,
    UncertaintySpec,
    WorkflowScenario,
    WorkflowState,
    evaluate_workflow_roi,
    run_monte_carlo_sensitivity,
)

SCENARIOS_PATH = PRODUCT_ROOT / "data" / "sample_scenarios.json"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Return a new dict merging ``override`` recursively onto ``base``."""
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if (
            key in merged
            and isinstance(merged[key], dict)
            and isinstance(value, dict)
        ):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def _require_dict(obj: Any, field_name: str) -> dict[str, Any]:
    if not isinstance(obj, dict):
        raise ValueError(f"Expected JSON object for '{field_name}', got {type(obj).__name__}")
    return obj


def _synthesize_markdown_prd(prd_data: dict[str, Any]) -> str:
    title = str(prd_data.get("title") or "Untitled AI PRD").strip()
    return (
        f"# {title}\n\n"
        f"## Named User\n{prd_data.get('named_user', '')}\n\n"
        f"## Non-AI Baseline\n{prd_data.get('non_ai_baseline', '')}\n\n"
        f"## Failure Cost\n{prd_data.get('failure_cost', '')}\n\n"
        f"## Exit Criteria\n{prd_data.get('exit_criteria', '')}\n"
    )


class ProductEngine:
    """Unified workflow engine composing all 5 PilotPulse packages."""

    product_name: str = "pilotpulse"
    wrapped_packages: tuple[str, ...] = WRAPPED_PACKAGES

    def __init__(self, scenarios_path: Path | None = None) -> None:
        self._scenarios_path = scenarios_path or SCENARIOS_PATH
        self._scenarios = self._load_scenarios()

    def _load_scenarios(self) -> list[dict[str, Any]]:
        raw = json.loads(self._scenarios_path.read_text(encoding="utf-8"))
        if not isinstance(raw, list) or not raw:
            raise ValueError(f"Invalid scenarios dataset at {self._scenarios_path}")
        return raw

    def list_scenarios(self) -> list[dict[str, Any]]:
        """Return copies of all sample scenarios."""
        return copy.deepcopy(self._scenarios)

    def _get_scenario(self, scenario_id: str | None) -> dict[str, Any]:
        if scenario_id is None:
            return copy.deepcopy(self._scenarios[0])
        for item in self._scenarios:
            if item.get("id") == scenario_id:
                return copy.deepcopy(item)
        valid_ids = [str(item.get("id")) for item in self._scenarios]
        raise ValueError(
            f"Unknown scenario_id {scenario_id!r}. Valid scenarios: {', '.join(valid_ids)}"
        )

    def _run_workflow_roi_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "workflow_roi")
        baseline_d = _require_dict(cfg.get("baseline"), "workflow_roi.baseline")
        assisted_d = _require_dict(cfg.get("assisted"), "workflow_roi.assisted")
        adoption_d = _require_dict(cfg.get("adoption"), "workflow_roi.adoption")
        invest_d = _require_dict(cfg.get("investment"), "workflow_roi.investment")

        scenario = WorkflowScenario(
            name=str(cfg.get("name", "Pilot Workflow")),
            monthly_volume=float(cfg["monthly_volume"]),
            baseline=WorkflowState(
                handle_time_minutes=float(baseline_d["handle_time_minutes"]),
                rework_rate=float(baseline_d.get("rework_rate", 0.0)),
                rework_time_multiplier=float(baseline_d.get("rework_time_multiplier", 1.0)),
                qa_review_minutes=float(baseline_d.get("qa_review_minutes", 0.0)),
                hourly_labor_cost=float(baseline_d.get("hourly_labor_cost", 75.0)),
                variable_tool_cost_per_unit=float(
                    baseline_d.get("variable_tool_cost_per_unit", 0.0)
                ),
            ),
            assisted=WorkflowState(
                handle_time_minutes=float(assisted_d["handle_time_minutes"]),
                rework_rate=float(assisted_d.get("rework_rate", 0.0)),
                rework_time_multiplier=float(assisted_d.get("rework_time_multiplier", 1.0)),
                qa_review_minutes=float(assisted_d.get("qa_review_minutes", 0.0)),
                hourly_labor_cost=float(assisted_d.get("hourly_labor_cost", 75.0)),
                variable_tool_cost_per_unit=float(
                    assisted_d.get("variable_tool_cost_per_unit", 0.0)
                ),
            ),
            adoption=AdoptionCurve(
                start_rate=float(adoption_d["start_rate"]),
                target_rate=float(adoption_d["target_rate"]),
                ramp_months=int(adoption_d["ramp_months"]),
                curve_type=str(adoption_d.get("curve_type", "linear")),
            ),
            investment=InvestmentProfile(
                upfront_implementation_cost=float(invest_d["upfront_implementation_cost"]),
                monthly_fixed_cost=float(invest_d["monthly_fixed_cost"]),
                discount_rate_annual=float(invest_d.get("discount_rate_annual", 0.08)),
            ),
            horizon_months=int(cfg.get("horizon_months", 24)),
            rework_model=str(cfg.get("rework_model", "geometric")),
        )
        report = evaluate_workflow_roi(scenario)
        trials = int(cfg.get("monte_carlo_trials", 120))
        seed = int(cfg.get("seed", 42))
        mc = run_monte_carlo_sensitivity(
            scenario,
            UncertaintySpec(trials=max(20, trials), seed=seed),
        )
        return {
            "report": report.to_dict(include_schedule=False),
            "monte_carlo": mc.to_dict(),
        }

    def _run_adoption_rework_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "adoption_rework")
        sim_cfg = SimulationConfig(
            arrival_rate_per_hour=float(cfg.get("arrival_rate_per_hour", 12.0)),
            horizon_hours=float(cfg.get("horizon_hours", 40.0)),
            num_humans=int(cfg.get("num_humans", 4)),
            human_exec_minutes=float(cfg.get("human_exec_minutes", 18.0)),
            baseline_review_minutes=float(cfg.get("baseline_review_minutes", 2.0)),
            human_error_rate=float(cfg.get("human_error_rate", 0.05)),
            human_rework_minutes=float(cfg.get("human_rework_minutes", 10.0)),
            ai_adoption_rate=float(cfg.get("ai_adoption_rate", 0.80)),
            ai_draft_minutes=float(cfg.get("ai_draft_minutes", 1.0)),
            human_prompt_minutes=float(cfg.get("human_prompt_minutes", 2.0)),
            ai_review_minutes=float(cfg.get("ai_review_minutes", 6.0)),
            ai_error_rate=float(cfg.get("ai_error_rate", 0.25)),
            error_detection_rate=float(cfg.get("error_detection_rate", 0.85)),
            ai_rework_minutes=float(cfg.get("ai_rework_minutes", 24.0)),
            re_review_minutes=float(cfg.get("re_review_minutes", 4.0)),
            escaped_defect_minutes=float(cfg.get("escaped_defect_minutes", 45.0)),
            induced_demand_multiplier=float(cfg.get("induced_demand_multiplier", 1.0)),
            service_time_cv=float(cfg.get("service_time_cv", 0.25)),
            seed=int(cfg.get("seed", 42)),
        )
        break_even = compute_break_even(sim_cfg)
        comparison = run_comparison(sim_cfg)
        ms_cfg = default_multistage_config(
            arrival_rate_per_hour=sim_cfg.arrival_rate_per_hour,
            horizon_hours=sim_cfg.horizon_hours,
            ai_error_rate=sim_cfg.ai_error_rate,
            seed=sim_cfg.seed,
        )
        ms_result = simulate_multistage_mmc(ms_cfg)
        return {
            "break_even": break_even.to_dict(),
            "comparison": comparison.to_dict(),
            "multistage_mmc": ms_result.to_dict(),
        }

    def _run_prd_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "prd")
        spec = PRDSpec.from_dict(cfg)
        pass_threshold = float(cfg.get("pass_threshold", 70.0))
        lint_report = lint_prd(spec, pass_threshold=pass_threshold)
        markdown_text = str(cfg.get("markdown") or "").strip() or _synthesize_markdown_prd(cfg)
        structured = analyze_markdown_prd(markdown_text, pass_threshold=pass_threshold)
        return {
            "lint_report": lint_report.to_dict(),
            "structured_analysis": structured,
        }

    def _run_rollout_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "rollout")
        stage_raw = str(cfg.get("stage", "canary")).strip().lower()
        try:
            stage = RolloutStage(stage_raw)
        except ValueError as exc:
            valid_stages = [s.value for s in RolloutStage]
            raise ValueError(
                f"Invalid rollout stage {stage_raw!r}. Valid stages: {', '.join(valid_stages)}"
            ) from exc

        shadow_agree = cfg.get("shadow_agreement_count")
        window = TelemetryWindow(
            stage=stage,
            sample_count=int(cfg["sample_count"]),
            quality_passes=int(cfg["quality_passes"]),
            override_count=int(cfg["override_count"]),
            critical_error_count=int(cfg.get("critical_error_count", 0)),
            latency_p95_ms=float(cfg["latency_p95_ms"]),
            baseline_quality=float(cfg["baseline_quality"]),
            shadow_agreement_count=int(shadow_agree) if shadow_agree is not None else None,
            window_minutes=int(cfg.get("window_minutes", 60)),
        )
        gatekeeper = RolloutGatekeeper()
        decision = gatekeeper.evaluate(window)

        sprt_cfg_d = cfg.get("sprt") if isinstance(cfg.get("sprt"), dict) else {}
        sprt_config = SPRTConfig(
            p0=float(sprt_cfg_d.get("p0", 0.01)),
            p1=float(sprt_cfg_d.get("p1", 0.03)),
            alpha=float(sprt_cfg_d.get("alpha", 0.01)),
            beta=float(sprt_cfg_d.get("beta", 0.05)),
        )
        sprt = BernoulliSPRT(sprt_config)
        sprt_trials = int(sprt_cfg_d.get("trials", window.sample_count))
        sprt_events = int(sprt_cfg_d.get("events", window.critical_error_count))
        sprt_state = sprt.update(trials=sprt_trials, events=sprt_events)

        return {
            "gatekeeper_decision": decision.to_dict(),
            "sprt": sprt_state.to_dict(),
        }

    def _run_tco_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "tco")
        workload_12m = WorkloadProfile(
            monthly_requests=int(cfg["monthly_requests"]),
            avg_input_tokens=int(cfg["avg_input_tokens"]),
            avg_output_tokens=int(cfg["avg_output_tokens"]),
            monthly_growth_rate=float(cfg.get("monthly_growth_rate", 0.06)),
            peak_to_average_ratio=float(cfg.get("peak_to_average_ratio", 2.5)),
            horizon_months=int(cfg.get("horizon_months", 12)),
        )
        hosted_d = cfg.get("hosted_api") if isinstance(cfg.get("hosted_api"), dict) else {}
        ft_d = cfg.get("finetuned_open") if isinstance(cfg.get("finetuned_open"), dict) else {}
        gpu_d = cfg.get("self_hosted_gpu") if isinstance(cfg.get("self_hosted_gpu"), dict) else {}

        hosted = HostedApiConfig(
            input_cost_per_million=float(hosted_d.get("input_cost_per_million", 2.5)),
            output_cost_per_million=float(hosted_d.get("output_cost_per_million", 10.0)),
            cache_hit_rate=float(hosted_d.get("cache_hit_rate", 0.25)),
            monthly_platform_fee=float(hosted_d.get("monthly_platform_fee", 1000.0)),
        )
        finetuned = FinetunedOpenConfig(
            input_cost_per_million=float(ft_d.get("input_cost_per_million", 0.45)),
            output_cost_per_million=float(ft_d.get("output_cost_per_million", 1.2)),
            upfront_data_and_training_cost=float(
                ft_d.get("upfront_data_and_training_cost", 35000.0)
            ),
        )
        self_hosted = SelfHostedGpuConfig(
            gpu_hourly_rate=float(gpu_d.get("gpu_hourly_rate", 3.2)),
            gpu_tokens_per_second=float(gpu_d.get("gpu_tokens_per_second", 12000.0)),
            min_gpus=int(gpu_d.get("min_gpus", 2)),
        )

        report_12m = compare_tco(
            workload_12m,
            hosted=hosted,
            finetuned=finetuned,
            self_hosted=self_hosted,
        )
        workload_36m = WorkloadProfile(
            monthly_requests=workload_12m.monthly_requests,
            avg_input_tokens=workload_12m.avg_input_tokens,
            avg_output_tokens=workload_12m.avg_output_tokens,
            monthly_growth_rate=workload_12m.monthly_growth_rate,
            peak_to_average_ratio=workload_12m.peak_to_average_ratio,
            horizon_months=36,
        )
        ext_cfg = Extended36mConfig(
            hosted_api=hosted,
            finetuned_open=finetuned,
            self_hosted_gpu=self_hosted,
        )
        report_36m = compare_36m_tco(workload=workload_36m, config=ext_cfg)
        return {
            "tco_12m": report_12m.to_dict(),
            "tco_36m": report_36m.to_dict(),
        }

    def run_workflow(
        self,
        payload: dict[str, Any] | None = None,
        *,
        scenario_id: str | None = None,
    ) -> dict[str, Any]:
        """Run the full 5-stage PilotPulse ROI, rework, PRD, canary, and TCO pipeline."""
        if payload is not None and not isinstance(payload, dict):
            raise ValueError(
                f"payload must be a dict or None, got {type(payload).__name__}"
            )

        effective_scenario_id = scenario_id
        if effective_scenario_id is None and isinstance(payload, dict):
            raw_sid = payload.get("scenario_id")
            if raw_sid is not None:
                if not isinstance(raw_sid, str) or not raw_sid.strip():
                    raise ValueError("scenario_id must be a non-empty string")
                effective_scenario_id = raw_sid.strip()

        base_scenario = self._get_scenario(effective_scenario_id)
        merged = _deep_merge(base_scenario, payload) if payload else base_scenario
        resolved_id = str(merged.get("id") or effective_scenario_id or "custom")

        roi_stage = self._run_workflow_roi_stage(merged.get("workflow_roi"))
        rework_stage = self._run_adoption_rework_stage(merged.get("adoption_rework"))
        prd_stage = self._run_prd_stage(merged.get("prd"))
        rollout_stage = self._run_rollout_stage(merged.get("rollout"))
        tco_stage = self._run_tco_stage(merged.get("tco"))

        roi_report = roi_stage["report"]
        rework_be = rework_stage["break_even"]
        rework_cmp = rework_stage["comparison"]
        prd_lint = prd_stage["lint_report"]
        gate_dec = rollout_stage["gatekeeper_decision"]
        sprt_res = rollout_stage["sprt"]
        tco_36m = tco_stage["tco_36m"]

        rollout_action = str(gate_dec["action"])
        sprt_verdict = str(sprt_res["verdict"])
        npv_usd = float(roi_report["net_present_value"])
        prd_score = float(prd_lint["overall_score"])
        prd_status = str(prd_lint["status"])
        creates_extra_work = bool(rework_be["creates_net_extra_work"])
        queue_unstable = bool(rework_cmp["ai_assisted"]["queue_unstable"])

        if (
            rollout_action in ("rollback", "freeze")
            or sprt_verdict == "accept_h1"
            or prd_score < 55.0
            or (npv_usd < 0.0 and creates_extra_work)
        ):
            decision = "block"
        elif (
            rollout_action == "hold"
            or prd_status != "pass"
            or npv_usd <= 0.0
            or creates_extra_work
            or queue_unstable
        ):
            decision = "warn"
        else:
            decision = "pass"

        return {
            "product": self.product_name,
            "status": "ok",
            "decision": decision,
            "scenario_id": resolved_id,
            "scenario_title": str(merged.get("title", resolved_id)),
            "wrapped_packages": list(self.wrapped_packages),
            "stages": {
                "workflow-roi-calc": roi_stage,
                "adoption-rework-sim": rework_stage,
                "ai-prd-scorer": prd_stage,
                "rollout-gatekeeper": rollout_stage,
                "tco-build-vs-buy": tco_stage,
            },
            "summary": {
                "decision": decision,
                "npv_usd": roi_report["net_present_value"],
                "roi_percent": roi_report["roi_percent"],
                "payback_month": roi_report["payback_month"],
                "rework_break_even_error_rate": rework_be["break_even_ai_error_rate"],
                "net_human_hours_saved": rework_cmp["net_human_hours_saved"],
                "creates_net_extra_work": creates_extra_work,
                "prd_score": prd_score,
                "prd_grade": prd_lint["grade"],
                "prd_status": prd_status,
                "rollout_action": rollout_action,
                "recommended_stage": gate_dec["recommended_stage"],
                "sprt_verdict": sprt_verdict,
                "tco_12m_winner": tco_stage["tco_12m"]["recommended_option"],
                "tco_36m_winner": tco_36m["recommended_option"],
                "tco_36m_savings_vs_runner_up": tco_36m["savings_vs_runner_up"],
            },
        }

    def run_demo(self, scenario_id: str | None = None) -> dict[str, Any]:
        """Execute the default or specified scenario end-to-end."""
        return self.run_workflow(scenario_id=scenario_id)

    def run_benchmark(self) -> dict[str, Any]:
        """Run deterministic benchmarks across all 5 wrapped packages."""
        t0 = time.perf_counter()
        results: dict[str, Any] = {
            "workflow-roi-calc": workflow_roi_calc.extensions.run_benchmark(
                trials=200, seed=42
            ),
            "adoption-rework-sim": adoption_rework_sim.extensions.run_benchmark(seed=42),
            "ai-prd-scorer": ai_prd_scorer.extensions.run_benchmark(iterations=40),
            "rollout-gatekeeper": rollout_gatekeeper.extensions.run_sprt_benchmark(
                num_simulations=40, batch_size=40, seed=42
            ),
            "tco-build-vs-buy": tco_build_vs_buy.extensions.run_benchmark(iterations=1),
        }
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "product": self.product_name,
            "status": "ok",
            "elapsed_ms": elapsed_ms,
            "packages_benchmarked": len(results),
            "wrapped_packages": list(self.wrapped_packages),
            "results": results,
        }


PilotPulseEngine = ProductEngine


def run_demo(scenario_id: str | None = None) -> dict[str, Any]:
    """Module-level convenience helper for running a PilotPulse demo scenario."""
    return ProductEngine().run_demo(scenario_id=scenario_id)


def run_benchmark() -> dict[str, Any]:
    """Module-level convenience helper for running all 5 wrapped benchmarks."""
    return ProductEngine().run_benchmark()
