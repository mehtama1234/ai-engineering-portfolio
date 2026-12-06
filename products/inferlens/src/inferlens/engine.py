"""InferLens unified serving capacity, KV-cache, quantization, routing & cost engine."""

from __future__ import annotations

import copy
import json
import time
from pathlib import Path
from typing import Any

from ._bootstrap import WRAPPED_PACKAGES, ensure_package_paths

ensure_package_paths()

import batch_slo_sim as bss  # noqa: E402
import kv_cache_planner as kcp  # noqa: E402
import quant_tradeoff_lab as qtl  # noqa: E402
import routing_fallback_sim as rfs  # noqa: E402
from routing_fallback_sim import core as rfs_core  # noqa: E402
import serving_cost_model as scm  # noqa: E402

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "sample_scenarios.json"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def _as_int(value: Any, name: str, *, minimum: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Parameter '{name}' must be an integer >= {minimum}")
    parsed = int(value)
    if parsed < minimum:
        raise ValueError(f"Parameter '{name}' must be >= {minimum}")
    return parsed


def _as_float(value: Any, name: str, *, minimum: float = 0.0, strictly_positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Parameter '{name}' must be numeric")
    parsed = float(value)
    if strictly_positive and parsed <= minimum:
        raise ValueError(f"Parameter '{name}' must be > {minimum}")
    if not strictly_positive and parsed < minimum:
        raise ValueError(f"Parameter '{name}' must be >= {minimum}")
    return parsed


def _require_dict(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"Section '{name}' must be a JSON object")
    return value


class ProductEngine:
    """Composes all 5 serving-domain packages into a single capacity & cost control plane."""

    product_name: str = "inferlens"
    wrapped_packages: tuple[str, ...] = WRAPPED_PACKAGES

    def __init__(self, scenarios_path: Path | None = None) -> None:
        self._scenarios_path = scenarios_path or DATA_PATH
        self._scenarios = self._load_scenarios()

    def _load_scenarios(self) -> list[dict[str, Any]]:
        raw = json.loads(self._scenarios_path.read_text(encoding="utf-8"))
        if not isinstance(raw, list) or not raw:
            raise ValueError("sample_scenarios.json must contain a non-empty list")
        return raw

    def list_scenarios(self) -> list[dict[str, Any]]:
        """Return all realistic sample scenarios for InferLens."""
        return copy.deepcopy(self._scenarios)

    def _resolve_scenario(
        self, payload: dict[str, Any] | None, scenario_id: str | None
    ) -> dict[str, Any]:
        if payload is not None and not isinstance(payload, dict):
            raise ValueError("Workflow payload must be a JSON object")

        requested_id = scenario_id or (payload.get("scenario_id") if payload else None)
        if requested_id is None:
            base = copy.deepcopy(self._scenarios[0])
        else:
            matches = [item for item in self._scenarios if item["id"] == requested_id]
            if not matches:
                known = [item["id"] for item in self._scenarios]
                raise ValueError(f"Unknown scenario_id '{requested_id}'. Valid options: {known}")
            base = copy.deepcopy(matches[0])

        if not payload:
            return base

        # Apply nested section overrides first
        merged = _deep_merge(base, {k: v for k, v in payload.items() if k != "scenario_id"})

        for section in ("kv_cache", "batch_slo", "quantization", "routing", "cost_model"):
            _require_dict(merged.get(section), section)
        if "fault_window" in merged["routing"]:
            _require_dict(merged["routing"]["fault_window"], "routing.fault_window")

        # Support top-level convenience overrides that propagate cleanly across stages
        if "batch_size" in payload:
            bs = _as_int(payload["batch_size"], "batch_size", minimum=1)
            merged["kv_cache"]["batch_size"] = bs
            merged["batch_slo"]["max_batch_size"] = max(bs, 1)
            merged["quantization"]["batch_size"] = bs
        if "prompt_tokens" in payload:
            pt = _as_int(payload["prompt_tokens"], "prompt_tokens", minimum=1)
            merged["kv_cache"]["prompt_tokens"] = pt
            merged["cost_model"]["avg_input_tokens"] = float(pt)
        if "decode_tokens" in payload:
            dt = _as_int(payload["decode_tokens"], "decode_tokens", minimum=1)
            merged["kv_cache"]["decode_tokens"] = dt
            merged["cost_model"]["avg_output_tokens"] = float(dt)
        if "precision" in payload:
            merged["kv_cache"]["precision"] = str(payload["precision"])
        if "arrival_rate_rps" in payload:
            rps = _as_float(payload["arrival_rate_rps"], "arrival_rate_rps", strictly_positive=True)
            merged["batch_slo"]["arrival_rate_rps"] = rps
        if "strategy" in payload:
            merged["routing"]["strategy"] = str(payload["strategy"])
        if "avg_requests_per_sec" in payload:
            avg_rps = _as_float(
                payload["avg_requests_per_sec"], "avg_requests_per_sec", strictly_positive=True
            )
            merged["cost_model"]["avg_requests_per_sec"] = avg_rps
        if "hourly_gpu_cost_usd" in payload:
            merged["cost_model"]["hourly_gpu_cost_usd"] = _as_float(
                payload["hourly_gpu_cost_usd"], "hourly_gpu_cost_usd", strictly_positive=True
            )
        if "seed" in payload:
            seed = _as_int(payload["seed"], "seed", minimum=0)
            merged["batch_slo"]["seed"] = seed
            merged["routing"]["seed"] = seed

        return merged

    def _run_kv_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "kv_cache")
        model_preset = str(cfg["model_preset"])
        if model_preset not in kcp.MODEL_PRESETS:
            raise ValueError(
                f"Unknown kv_cache.model_preset '{model_preset}'. "
                f"Valid: {sorted(kcp.MODEL_PRESETS.keys())}"
            )
        hw_preset = str(cfg["hardware_preset"])
        hw_presets = getattr(kcp, "HARDWARE_PRESETS", {})
        if hw_presets and hw_preset not in hw_presets:
            raise ValueError(
                f"Unknown kv_cache.hardware_preset '{hw_preset}'. "
                f"Valid: {sorted(hw_presets.keys())}"
            )

        precision = str(cfg["precision"])
        if precision not in kcp.PRECISION_BYTES:
            raise ValueError(
                f"Unknown kv_cache.precision '{precision}'. "
                f"Valid: {sorted(kcp.PRECISION_BYTES.keys())}"
            )

        batch_size = _as_int(cfg["batch_size"], "kv_cache.batch_size", minimum=1)
        prompt_tokens = _as_int(cfg["prompt_tokens"], "kv_cache.prompt_tokens", minimum=1)
        decode_tokens = _as_int(cfg["decode_tokens"], "kv_cache.decode_tokens", minimum=0)
        tensor_parallel = _as_int(cfg["tensor_parallel"], "kv_cache.tensor_parallel", minimum=1)
        page_size = _as_int(cfg.get("page_size", 16), "kv_cache.page_size", minimum=1)
        shared_prefix = _as_int(
            cfg.get("shared_prefix_tokens", 0), "kv_cache.shared_prefix_tokens", minimum=0
        )
        vram_budget = _as_float(
            cfg.get("vram_budget_gib", 40.0), "kv_cache.vram_budget_gib", strictly_positive=True
        )
        total_gpus = _as_int(cfg.get("total_gpus", 8), "kv_cache.total_gpus", minimum=1)

        model = kcp.get_preset(model_preset)
        workload = kcp.WorkloadConfig(
            batch_size=batch_size,
            prompt_tokens=prompt_tokens,
            decode_tokens=decode_tokens,
            precision=precision,
            tensor_parallel=tensor_parallel,
            page_size=page_size,
            shared_prefix_tokens=min(shared_prefix, prompt_tokens),
            vram_budget_gib=vram_budget,
        )
        footprint = kcp.compute_kv_footprint(model, workload).to_dict()
        precision_table = kcp.compare_precisions(model, workload)
        max_batch = kcp.max_batch_size_for_budget(
            model,
            prompt_tokens=prompt_tokens,
            decode_tokens=decode_tokens,
            vram_budget_gib=vram_budget,
            precision=precision,
            tensor_parallel=tensor_parallel,
            page_size=page_size,
            shared_prefix_tokens=min(shared_prefix, prompt_tokens),
        )
        seq_lengths = [
            _as_int(s, "kv_cache.sequence_lengths[]", minimum=1)
            for s in cfg.get("sequence_lengths", [prompt_tokens + decode_tokens])
        ]
        paged_cfg = kcp.PagedAttentionConfig(
            block_size=page_size,
            enable_prefix_caching=shared_prefix > 0,
        )
        paged = kcp.analyze_paged_fragmentation(
            model,
            sequence_lengths=seq_lengths,
            precision=precision,
            tensor_parallel=tensor_parallel,
            paged_config=paged_cfg,
            shared_prefix_tokens=min(shared_prefix, min(seq_lengths)),
            vram_budget_gib=vram_budget,
        ).to_dict()
        sharding_plans = [
            plan.to_dict()
            for plan in kcp.recommend_sharding_plans(
                model,
                workload,
                hardware=hw_preset,
                total_gpus=total_gpus,
                weight_precision=precision,
                top_k=3,
            )
        ]

        return {
            "package": "kv-cache-planner",
            "footprint": footprint,
            "max_batch_for_budget": max_batch,
            "precision_comparison": precision_table,
            "paged_fragmentation": paged,
            "sharding_recommendations": sharding_plans,
        }

    def _run_batch_slo_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "batch_slo")
        num_requests = _as_int(cfg["num_requests"], "batch_slo.num_requests", minimum=4)
        arrival_rate_rps = _as_float(
            cfg["arrival_rate_rps"], "batch_slo.arrival_rate_rps", strictly_positive=True
        )
        seed = _as_int(cfg.get("seed", 42), "batch_slo.seed", minimum=0)
        prompt_range = tuple(
            _as_int(v, "batch_slo.prompt_tokens_range", minimum=1)
            for v in cfg.get("prompt_tokens_range", [128, 768])
        )
        output_range = tuple(
            _as_int(v, "batch_slo.output_tokens_range", minimum=1)
            for v in cfg.get("output_tokens_range", [32, 160])
        )
        if len(prompt_range) != 2 or len(output_range) != 2:
            raise ValueError("prompt_tokens_range and output_tokens_range must have 2 entries")

        if cfg.get("bursty", False):
            requests = bss.generate_bursty_poisson_workload(
                num_requests=num_requests,
                base_rate_rps=arrival_rate_rps,
                burst_multiplier=_as_float(
                    cfg.get("burst_multiplier", 3.0),
                    "batch_slo.burst_multiplier",
                    strictly_positive=True,
                ),
                burst_duty_cycle=_as_float(
                    cfg.get("burst_duty_cycle", 0.25),
                    "batch_slo.burst_duty_cycle",
                    strictly_positive=True,
                ),
                prompt_tokens_range=prompt_range,
                output_tokens_range=output_range,
                seed=seed,
            )
        else:
            requests = bss.generate_poisson_workload(
                num_requests=num_requests,
                arrival_rate_rps=arrival_rate_rps,
                prompt_tokens_range=prompt_range,
                output_tokens_range=output_range,
                seed=seed,
            )

        engine_cfg = bss.BatchEngineConfig(
            max_batch_size=_as_int(cfg.get("max_batch_size", 16), "batch_slo.max_batch_size"),
            max_tokens_per_step=_as_int(
                cfg.get("max_tokens_per_step", 1024), "batch_slo.max_tokens_per_step"
            ),
            kv_cache_capacity_tokens=_as_int(
                cfg.get("kv_cache_capacity_tokens", 32768), "batch_slo.kv_cache_capacity_tokens"
            ),
            chunked_prefill=True,
        )
        slo = bss.SLOTargets(
            ttft_p95_ms=_as_float(cfg.get("ttft_p95_ms", 250.0), "batch_slo.ttft_p95_ms", strictly_positive=True),
            tpot_p95_ms=_as_float(cfg.get("tpot_p95_ms", 35.0), "batch_slo.tpot_p95_ms", strictly_positive=True),
            e2e_p95_ms=_as_float(cfg.get("e2e_p95_ms", 3000.0), "batch_slo.e2e_p95_ms", strictly_positive=True),
        )

        colocated = bss.simulate_continuous_batching(requests, config=engine_cfg, slo=slo).to_dict()
        chunked_cfg = bss.ChunkedPrefillConfig(
            max_tokens_per_step=engine_cfg.max_tokens_per_step,
            chunk_size_tokens=min(256, engine_cfg.max_tokens_per_step),
            max_prefill_tokens_per_step=max(256, engine_cfg.max_tokens_per_step // 2),
        )
        chunked = bss.simulate_chunked_prefill(
            requests, config=engine_cfg, scheduler_config=chunked_cfg, slo=slo
        ).to_dict()
        disaggregated = bss.simulate_disaggregated_serving(
            requests, config=bss.DisaggregatedEngineConfig(), slo=slo
        ).to_dict()

        sweep_rates = [
            _as_float(r, "batch_slo.sweep_rates_rps[]", strictly_positive=True)
            for r in cfg.get("sweep_rates_rps", [arrival_rate_rps * 0.5, arrival_rate_rps, arrival_rate_rps * 1.5])
        ]
        attainment_curve = bss.compute_slo_attainment_curve(
            arrival_rates_rps=sweep_rates,
            ttft_slo_ms=slo.ttft_p95_ms,
            tpot_slo_ms=slo.tpot_p95_ms,
            num_requests=min(num_requests, 40),
            mode="colocated",
            engine_config=engine_cfg,
            bursty=bool(cfg.get("bursty", False)),
            prompt_tokens_range=prompt_range,
            output_tokens_range=output_range,
            seed=seed,
        ).to_dict()

        return {
            "package": "batch-slo-sim",
            "arrival_rate_rps": arrival_rate_rps,
            "colocated": colocated,
            "chunked_prefill": chunked,
            "disaggregated": disaggregated,
            "attainment_curve": attainment_curve,
        }

    def _run_quant_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "quantization")
        model_key = str(cfg["model_preset"])
        if model_key not in qtl.PRESET_MODELS:
            raise ValueError(
                f"Unknown quantization.model_preset '{model_key}'. "
                f"Valid: {sorted(qtl.PRESET_MODELS.keys())}"
            )
        hw_key = str(cfg["hardware_preset"])
        if hw_key not in qtl.PRESET_HARDWARE:
            raise ValueError(
                f"Unknown quantization.hardware_preset '{hw_key}'. "
                f"Valid: {sorted(qtl.PRESET_HARDWARE.keys())}"
            )
        objective = str(cfg.get("objective", "throughput"))
        if objective not in ("throughput", "quality", "balanced"):
            raise ValueError("quantization.objective must be 'throughput', 'quality', or 'balanced'")

        model = qtl.PRESET_MODELS[model_key]
        hardware = qtl.PRESET_HARDWARE[hw_key]
        workload = qtl.WorkloadSpec(
            batch_size=_as_int(cfg.get("batch_size", 16), "quantization.batch_size"),
            context_length=_as_int(cfg.get("context_length", 2048), "quantization.context_length"),
            kv_cache_bits=_as_float(
                cfg.get("kv_cache_bits", 8.0), "quantization.kv_cache_bits", strictly_positive=True
            ),
            max_ppl_increase_pct=_as_float(
                cfg.get("max_ppl_increase_pct", 1.5), "quantization.max_ppl_increase_pct", minimum=0.0
            ),
        )
        sweep = qtl.evaluate_sweep(model, hardware, workload).to_dict()
        auto_select = qtl.auto_select_quant_config(
            model,
            hardware,
            workload,
            include_mixed_precision=True,
            vram_headroom_gb=_as_float(
                cfg.get("vram_headroom_gb", 2.0), "quantization.vram_headroom_gb", minimum=0.0
            ),
            objective=objective,
        ).to_dict()
        mixed_plan = qtl.build_mixed_precision_plan(model)
        mixed_metrics = qtl.evaluate_mixed_precision(model, hardware, workload, mixed_plan).to_dict()

        return {
            "package": "quant-tradeoff-lab",
            "sweep": sweep,
            "auto_select": auto_select,
            "mixed_precision": mixed_metrics,
        }

    def _run_routing_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "routing")
        strategy = str(cfg.get("strategy", "slo_balanced"))
        if strategy not in rfs_core.VALID_STRATEGIES:
            raise ValueError(
                f"Unknown routing.strategy '{strategy}'. Valid: {list(rfs_core.VALID_STRATEGIES)}"
            )
        num_requests = _as_int(cfg.get("num_requests", 50), "routing.num_requests", minimum=5)
        seed = _as_int(cfg.get("seed", 42), "routing.seed", minimum=0)

        tiers, policy, default_faults, requests = rfs.build_demo_scenario(
            num_requests=num_requests,
            strategy=strategy,
            seed=seed,
        )
        fault_windows = list(default_faults)
        if "fault_window" in cfg:
            fw_cfg = _require_dict(cfg["fault_window"], "routing.fault_window")
            tier_names = [t.name for t in tiers]
            requested_tier = str(fw_cfg.get("tier_name", tier_names[0]))
            target_tier = requested_tier if requested_tier in tier_names else tier_names[0]
            fault_windows.append(
                rfs.FaultWindow(
                    tier_name=target_tier,
                    start_s=_as_float(fw_cfg.get("start_s", 10.0), "routing.fault_window.start_s"),
                    end_s=_as_float(fw_cfg.get("end_s", 25.0), "routing.fault_window.end_s"),
                    error_rate_override=_as_float(
                        fw_cfg.get("error_rate_override", 0.4),
                        "routing.fault_window.error_rate_override",
                    ),
                    latency_multiplier=_as_float(
                        fw_cfg.get("latency_multiplier", 2.0),
                        "routing.fault_window.latency_multiplier",
                        strictly_positive=True,
                    ),
                )
            )

        baseline = rfs.ModelRouterSimulator(
            tiers=tiers,
            policy=policy,
            fault_windows=fault_windows,
            seed=seed,
        ).run(requests).to_dict()

        shadow_target = tiers[-1].name if len(tiers) > 1 else tiers[0].name
        hedge_policy = rfs.HedgePolicy(
            enabled=bool(cfg.get("hedge_enabled", True)),
            hedge_delay_ms=_as_float(
                cfg.get("hedge_delay_ms", 150.0), "routing.hedge_delay_ms", strictly_positive=True
            ),
        )
        shadow_cfg = rfs.ShadowMirrorConfig(
            target_tier=shadow_target,
            sample_rate=_as_float(
                cfg.get("shadow_sample_rate", 0.2), "routing.shadow_sample_rate", minimum=0.0
            ),
        )
        resilient = rfs.ResilientRouterSimulator(
            tiers=tiers,
            policy=policy,
            fault_windows=fault_windows,
            ewma_config=rfs.EwmaBreakerConfig(),
            hedge_policy=hedge_policy,
            shadow_config=shadow_cfg,
            seed=seed,
        ).run(requests).to_dict()

        return {
            "package": "routing-fallback-sim",
            "strategy": strategy,
            "tier_names": [t.name for t in tiers],
            "baseline_router": baseline,
            "resilient_router": resilient,
        }

    def _run_cost_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "cost_model")
        cluster = scm.GpuClusterSpec(
            gpu_type=str(cfg["gpu_type"]),
            gpus_per_replica=_as_int(cfg["gpus_per_replica"], "cost_model.gpus_per_replica"),
            hourly_gpu_cost_usd=_as_float(
                cfg["hourly_gpu_cost_usd"], "cost_model.hourly_gpu_cost_usd", strictly_positive=True
            ),
            decode_tokens_per_sec_per_replica=_as_float(
                cfg["decode_tokens_per_sec_per_replica"],
                "cost_model.decode_tokens_per_sec_per_replica",
                strictly_positive=True,
            ),
            prefill_tokens_per_sec_per_replica=_as_float(
                cfg["prefill_tokens_per_sec_per_replica"],
                "cost_model.prefill_tokens_per_sec_per_replica",
                strictly_positive=True,
            ),
            fixed_overhead_usd_per_hour=_as_float(
                cfg.get("fixed_overhead_usd_per_hour", 1.0),
                "cost_model.fixed_overhead_usd_per_hour",
                minimum=0.0,
            ),
            cold_start_seconds=_as_float(
                cfg.get("cold_start_seconds", 60.0),
                "cost_model.cold_start_seconds",
                minimum=0.0,
            ),
        )
        traffic = scm.TrafficProfile(
            avg_requests_per_sec=_as_float(
                cfg["avg_requests_per_sec"],
                "cost_model.avg_requests_per_sec",
                strictly_positive=True,
            ),
            peak_to_avg_ratio=_as_float(
                cfg.get("peak_to_avg_ratio", 2.2),
                "cost_model.peak_to_avg_ratio",
                strictly_positive=True,
            ),
            avg_input_tokens=_as_float(
                cfg["avg_input_tokens"], "cost_model.avg_input_tokens", strictly_positive=True
            ),
            avg_output_tokens=_as_float(
                cfg["avg_output_tokens"], "cost_model.avg_output_tokens", strictly_positive=True
            ),
            target_utilization=_as_float(
                cfg.get("target_utilization", 0.7),
                "cost_model.target_utilization",
                strictly_positive=True,
            ),
            min_replicas=_as_int(cfg.get("min_replicas", 1), "cost_model.min_replicas"),
            headroom_buffer_ratio=_as_float(
                cfg.get("headroom_buffer_ratio", 0.15),
                "cost_model.headroom_buffer_ratio",
                minimum=0.0,
            ),
            autoscale_efficiency=_as_float(
                cfg.get("autoscale_efficiency", 0.65),
                "cost_model.autoscale_efficiency",
                strictly_positive=True,
            ),
        )
        pricing = scm.PricingComparison(
            api_input_usd_per_1m=_as_float(
                cfg["api_input_usd_per_1m"], "cost_model.api_input_usd_per_1m", minimum=0.0
            ),
            api_output_usd_per_1m=_as_float(
                cfg["api_output_usd_per_1m"], "cost_model.api_output_usd_per_1m", minimum=0.0
            ),
            selling_price_usd_per_1m_blended=(
                _as_float(
                    cfg["selling_price_usd_per_1m_blended"],
                    "cost_model.selling_price_usd_per_1m_blended",
                    strictly_positive=True,
                )
                if cfg.get("selling_price_usd_per_1m_blended") is not None
                else None
            ),
        )

        unit_econ = scm.calculate_unit_economics(cluster, traffic, pricing).to_dict()
        break_even_rps = scm.find_break_even_rps(cluster, traffic, pricing)
        diurnal = scm.simulate_diurnal_24h(
            cluster,
            traffic,
            scale_down_lag_hours=_as_int(
                cfg.get("scale_down_lag_hours", 1), "cost_model.scale_down_lag_hours", minimum=0
            ),
            prefix_cache_hit_rate=_as_float(
                cfg.get("prefix_cache_hit_rate", 0.4), "cost_model.prefix_cache_hit_rate", minimum=0.0
            ),
        ).to_dict()
        frontier = scm.compute_break_even_frontier(
            cluster,
            traffic,
            pricing,
            rps_grid=[
                max(1.0, round(traffic.avg_requests_per_sec * mult, 2))
                for mult in (0.25, 0.5, 1.0, 1.5, 2.0)
            ],
        ).to_dict()
        prefix_sensitivity = scm.analyze_prefix_cache_sensitivity(
            cluster, traffic, pricing=pricing
        ).to_dict()

        return {
            "package": "serving-cost-model",
            "unit_economics": unit_econ,
            "break_even_rps": break_even_rps,
            "diurnal_24h": diurnal,
            "break_even_frontier": frontier,
            "prefix_cache_sensitivity": prefix_sensitivity,
        }

    def run_workflow(
        self, payload: dict[str, Any] | None = None, *, scenario_id: str | None = None
    ) -> dict[str, Any]:
        """Run the full 5-stage InferLens serving capacity, latency, quant, routing & cost pipeline."""
        resolved = self._resolve_scenario(payload, scenario_id)

        kv_stage = self._run_kv_stage(resolved["kv_cache"])
        batch_stage = self._run_batch_slo_stage(resolved["batch_slo"])
        quant_stage = self._run_quant_stage(resolved["quantization"])
        routing_stage = self._run_routing_stage(resolved["routing"])
        cost_stage = self._run_cost_stage(resolved["cost_model"])

        kv_fits = bool(kv_stage["footprint"].get("fits_budget", True))
        colocated_slo_ok = bool(batch_stage["colocated"].get("slo_passed", False))
        disagg_slo_ok = bool(batch_stage["disaggregated"].get("slo_passed", False))
        quant_feasible = bool(quant_stage["auto_select"].get("feasible", False))
        routing_success = float(routing_stage["resilient_router"].get("success_rate", 0.0))
        routing_slo = float(routing_stage["resilient_router"].get("slo_met_rate", 0.0))
        monthly_savings = float(
            cost_stage["unit_economics"].get("monthly_savings_vs_api_usd") or 0.0
        )

        reasons: list[str] = []
        if not kv_fits:
            reasons.append("KV cache footprint exceeds per-rank VRAM budget")
        if not quant_feasible:
            reasons.append("No quantization candidate meets VRAM and perplexity constraints")
        if routing_success < 0.85:
            reasons.append("Resilient routing success rate dropped below 85%")
        if not colocated_slo_ok and not disagg_slo_ok:
            reasons.append("Neither colocated nor disaggregated serving met p95 SLO targets")
        elif not colocated_slo_ok:
            reasons.append("Colocated batching missed p95 SLO; disaggregated serving recommended")
        if monthly_savings < 0:
            reasons.append("Self-hosted cluster is currently more expensive than API pricing")

        if not kv_fits or not quant_feasible or routing_success < 0.85:
            decision = "block"
        elif reasons:
            decision = "warn"
        else:
            decision = "pass"

        top_sharding = (
            kv_stage["sharding_recommendations"][0]
            if kv_stage["sharding_recommendations"]
            else None
        )
        summary = {
            "decision": decision,
            "reasons": reasons,
            "kv_per_rank_gib": kv_stage["footprint"]["per_rank_gib"],
            "kv_fits_budget": kv_fits,
            "paged_fragmentation_pct": kv_stage["paged_fragmentation"]["internal_fragmentation_pct"],
            "recommended_sharding": (
                f"TP={top_sharding['tensor_parallel']}/PP={top_sharding['pipeline_parallel']}/DP={top_sharding['data_parallel']}"
                if top_sharding
                else "n/a"
            ),
            "colocated_ttft_p95_ms": batch_stage["colocated"]["ttft"]["p95_ms"],
            "colocated_tpot_p95_ms": batch_stage["colocated"]["tpot"]["p95_ms"],
            "colocated_slo_passed": colocated_slo_ok,
            "disaggregated_slo_passed": disagg_slo_ok,
            "goodput_rps": batch_stage["attainment_curve"]["goodput_rps"],
            "selected_quant_config": quant_stage["auto_select"]["selected_name"],
            "quant_feasible": quant_feasible,
            "quant_pareto_frontier": quant_stage["sweep"]["pareto_frontier"],
            "routing_success_rate": routing_success,
            "routing_slo_met_rate": routing_slo,
            "routing_fallback_rate": routing_stage["resilient_router"]["fallback_rate"],
            "routing_p95_ms": routing_stage["resilient_router"]["latency_p95_ms"],
            "monthly_self_hosted_cost_usd": cost_stage["unit_economics"]["monthly_self_hosted_cost_usd"],
            "monthly_api_cost_usd": cost_stage["unit_economics"]["monthly_api_cost_usd"],
            "monthly_savings_vs_api_usd": cost_stage["unit_economics"]["monthly_savings_vs_api_usd"],
            "break_even_rps": cost_stage["break_even_rps"],
            "blended_cost_per_1m_tokens_usd": cost_stage["unit_economics"]["cost_per_1m_blended_tokens_usd"],
            "prefix_cache_max_reduction_pct": cost_stage["prefix_cache_sensitivity"]["max_blended_cost_reduction_pct"],
        }

        return {
            "product": self.product_name,
            "status": "ok",
            "decision": decision,
            "scenario_id": resolved["id"],
            "scenario_name": resolved["name"],
            "wrapped_packages": list(self.wrapped_packages),
            "stages": {
                "kv-cache-planner": kv_stage,
                "batch-slo-sim": batch_stage,
                "quant-tradeoff-lab": quant_stage,
                "routing-fallback-sim": routing_stage,
                "serving-cost-model": cost_stage,
            },
            "summary": summary,
        }

    def run_demo(self, scenario_id: str | None = None) -> dict[str, Any]:
        """Execute the default or named InferLens scenario."""
        return self.run_workflow(scenario_id=scenario_id)

    def run_benchmark(self) -> dict[str, Any]:
        """Run deterministic benchmarks across all 5 wrapped packages plus end-to-end workflow."""
        t0 = time.perf_counter()
        pkg_results = {
            "kv-cache-planner": kcp.run_benchmark(iterations=15),
            "batch-slo-sim": bss.run_benchmark(seed=42),
            "quant-tradeoff-lab": qtl.run_benchmark(iterations=5),
            "routing-fallback-sim": rfs.run_benchmark(num_requests=200, seed=42),
            "serving-cost-model": scm.run_benchmark(scenarios=15),
        }
        wf_t0 = time.perf_counter()
        wf_result = self.run_demo()
        wf_ms = round((time.perf_counter() - wf_t0) * 1000.0, 3)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        return {
            "product": self.product_name,
            "status": "ok",
            "elapsed_ms": elapsed_ms,
            "packages_benchmarked": len(pkg_results),
            "wrapped_packages": list(self.wrapped_packages),
            "results": {
                **pkg_results,
                "end_to_end_workflow": {
                    "scenario_id": wf_result["scenario_id"],
                    "decision": wf_result["decision"],
                    "elapsed_ms": wf_ms,
                },
            },
        }


InferLensEngine = ProductEngine


def run_demo(scenario_id: str | None = None) -> dict[str, Any]:
    return ProductEngine().run_demo(scenario_id=scenario_id)


def run_benchmark() -> dict[str, Any]:
    return ProductEngine().run_benchmark()
