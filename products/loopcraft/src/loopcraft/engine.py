"""LoopCraft core engine composing all 5 real zero-dependency closed-loop packages."""

from __future__ import annotations

import copy
import dataclasses
import json
import time
from pathlib import Path
from typing import Any

from ._bootstrap import WRAPPED_PACKAGES, bootstrap_packages, find_product_root

bootstrap_packages()

import ats_skill_mapper as asm  # noqa: E402
import bio_assay_loop as bal  # noqa: E402
import grid_forecast_dispatch as gfd  # noqa: E402
import portfolio_proof_cli as ppc  # noqa: E402
import voice_turn_latency as vtl  # noqa: E402

PRODUCT_NAME = "loopcraft"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge dict overrides without mutating inputs."""
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def _require_dict(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"Expected '{name}' to be a JSON object/dict.")
    return value


def _require_list(value: Any, name: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(f"Expected '{name}' to be a JSON list.")
    return value


class ProductEngine:
    """Unified orchestration engine for LoopCraft's 5 wrapped packages."""

    product_name: str = PRODUCT_NAME
    wrapped_packages: tuple[str, ...] = WRAPPED_PACKAGES

    def __init__(self, scenarios_path: Path | None = None) -> None:
        self._scenarios_path = (
            scenarios_path
            or find_product_root() / "data" / "sample_scenarios.json"
        )
        self._scenarios_cache: list[dict[str, Any]] | None = None

    def _load_scenarios(self) -> list[dict[str, Any]]:
        if self._scenarios_cache is None:
            raw = json.loads(self._scenarios_path.read_text(encoding="utf-8"))
            scenarios = raw.get("scenarios")
            if not isinstance(scenarios, list) or not scenarios:
                raise ValueError(
                    f"Scenario file {self._scenarios_path} must contain a non-empty 'scenarios' list."
                )
            self._scenarios_cache = scenarios
        return self._scenarios_cache

    def list_scenarios(self) -> list[dict[str, Any]]:
        """Return deep-copied sample scenarios from ``data/sample_scenarios.json``."""
        return copy.deepcopy(self._load_scenarios())

    def _resolve_scenario(
        self,
        payload: dict[str, Any] | None,
        scenario_id: str | None,
    ) -> tuple[str, dict[str, Any]]:
        if payload is not None and not isinstance(payload, dict):
            raise ValueError("Workflow payload must be a dict or None.")

        scenarios = self._load_scenarios()
        by_id = {s["scenario_id"]: s for s in scenarios}

        requested_id = scenario_id
        if requested_id is None and isinstance(payload, dict):
            raw_id = payload.get("scenario_id")
            if raw_id is not None:
                if not isinstance(raw_id, str) or not raw_id.strip():
                    raise ValueError("'scenario_id' must be a non-empty string.")
                requested_id = raw_id.strip()

        if requested_id is None:
            base = scenarios[0]
            resolved_id = base["scenario_id"]
        else:
            if requested_id not in by_id:
                valid = ", ".join(sorted(by_id))
                raise ValueError(
                    f"Unknown scenario_id '{requested_id}'. Valid options: {valid}"
                )
            base = by_id[requested_id]
            resolved_id = requested_id

        if payload:
            merged = _deep_merge(base, payload)
        else:
            merged = copy.deepcopy(base)
        merged["scenario_id"] = resolved_id
        return resolved_id, merged

    def _run_voice_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "voice")
        preset_name = str(cfg.get("preset", "edge_low_latency"))
        valid_presets = vtl.list_presets()
        if preset_name not in valid_presets:
            raise ValueError(
                f"Unknown voice preset '{preset_name}'. Valid presets: {', '.join(valid_presets)}"
            )

        samples = int(cfg.get("samples", 400))
        if samples < 10 or samples > 10000:
            raise ValueError("voice.samples must be between 10 and 10000.")
        seed = int(cfg.get("seed", 42))
        target_turn_ms = float(cfg.get("target_turn_ms", 900.0))
        barge_in_cutoff_ms = float(cfg.get("barge_in_target_cutoff_ms", 280.0))
        burst_prob = float(cfg.get("burst_probability", 0.05))
        burst_mult = float(cfg.get("burst_multiplier", 1.5))

        base_pipeline = vtl.get_preset(preset_name)
        barge_cfg = dataclasses.replace(
            base_pipeline.barge_in,
            target_cutoff_ms=barge_in_cutoff_ms,
        )
        pipeline_cfg = dataclasses.replace(
            base_pipeline,
            target_turn_ms=target_turn_ms,
            barge_in=barge_cfg,
        )

        pipeline_report = vtl.analyze_pipeline(pipeline_cfg, samples=samples, seed=seed)
        barge_report = vtl.analyze_barge_in(barge_cfg, samples=samples, seed=seed)
        jitter_report = vtl.analyze_turn_and_barge_in_jitter(
            pipeline_cfg,
            samples=samples,
            seed=seed,
            burst_probability=burst_prob,
            burst_multiplier=burst_mult,
        )

        return {
            "preset": preset_name,
            "samples": samples,
            "seed": seed,
            "target_turn_ms": round(target_turn_ms, 2),
            "p50_ms": round(pipeline_report.p50_ms, 2),
            "p95_ms": round(pipeline_report.p95_ms, 2),
            "p99_ms": round(pipeline_report.p99_ms, 2),
            "sla_pass_rate_pct": round(pipeline_report.sla_pass_rate_pct, 2),
            "meets_p95_target": bool(pipeline_report.meets_p95_target),
            "conversational_grade": pipeline_report.conversational_grade,
            "bottleneck_stage": pipeline_report.bottleneck_stage,
            "barge_in": {
                "p50_ms": round(barge_report.p50_ms, 2),
                "p95_ms": round(barge_report.p95_ms, 2),
                "target_cutoff_ms": round(barge_report.target_cutoff_ms, 2),
                "meets_p95_target": bool(barge_report.meets_p95_target),
                "sla_pass_rate_pct": round(barge_report.sla_pass_rate_pct, 2),
            },
            "jitter": {
                "burst_probability": burst_prob,
                "burst_multiplier": burst_mult,
                "turn_p95_ms": round(jitter_report.turn_p95_ms, 2),
                "turn_jitter_p95_ms": round(jitter_report.turn_jitter_p95_ms, 2),
                "jitter_stability_grade": jitter_report.jitter_stability_grade,
            },
            "recommendations": list(pipeline_report.recommendations),
        }

    def _run_bio_assay_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "bio_assay")
        strategy = str(cfg.get("strategy", "ucb"))
        batch_size = int(cfg.get("batch_size", 3))
        hit_threshold = float(cfg.get("hit_threshold", 7.0))
        target_hit_rate = float(cfg.get("target_hit_rate", 0.30))
        base_beta = float(cfg.get("base_beta", 1.5))
        diversity_weight = float(cfg.get("diversity_weight", 0.25))

        raw_candidates = _require_list(cfg.get("candidates", []), "bio_assay.candidates")
        raw_measurements = _require_list(cfg.get("measurements", []), "bio_assay.measurements")
        if not raw_candidates:
            raise ValueError("bio_assay.candidates must contain at least one candidate.")

        ranker = bal.AssayLoopRanker(
            hit_threshold=hit_threshold,
            target_hit_rate=target_hit_rate,
            base_beta=base_beta,
            cost_aware=True,
        )

        priors: list[bal.CandidatePrior] = []
        feature_map: dict[str, tuple[float, ...]] = {}
        for idx, item in enumerate(raw_candidates):
            item = _require_dict(item, f"bio_assay.candidates[{idx}]")
            cid = str(item["candidate_id"])
            priors.append(
                bal.CandidatePrior(
                    candidate_id=cid,
                    predicted_mean=float(item["predicted_mean"]),
                    predicted_std=float(item["predicted_std"]),
                    cost_units=float(item.get("cost_units", 1.0)),
                )
            )
            feats = item.get("features", [])
            feature_map[cid] = tuple(float(x) for x in feats)
        ranker.register_candidates(priors)

        measurements: list[bal.AssayMeasurement] = []
        for idx, m in enumerate(raw_measurements):
            m = _require_dict(m, f"bio_assay.measurements[{idx}]")
            prov = _require_dict(m.get("provenance"), f"bio_assay.measurements[{idx}].provenance")
            measurements.append(
                bal.AssayMeasurement(
                    candidate_id=str(m["candidate_id"]),
                    measured_activity=float(m["measured_activity"]),
                    measurement_std=float(m["measurement_std"]),
                    is_hit=bool(m["is_hit"]),
                    provenance=bal.AssayProvenance(
                        assay_id=str(prov["assay_id"]),
                        protocol_version=str(prov.get("protocol_version", "v1.0")),
                        instrument_id=str(prov.get("instrument_id", "INST-01")),
                        operator=str(prov.get("operator", "op_01")),
                        batch_id=str(prov.get("batch_id", "BATCH-01")),
                        control_z_prime=float(prov["control_z_prime"]),
                        timestamp_iso=str(prov.get("timestamp_iso", "2026-06-01T00:00:00Z")),
                        replicate_count=int(prov.get("replicate_count", 1)),
                    ),
                )
            )
        if measurements:
            ranker.record_measurements(measurements)

        round_report = ranker.rank(strategy=strategy, batch_size=batch_size)

        numeric_candidates = [
            bal.NumericCandidate(
                candidate_id=rc.candidate_id,
                mean=rc.posterior_mean,
                std=rc.posterior_std,
                features=feature_map.get(rc.candidate_id, ()),
                cost=rc.cost_units,
            )
            for rc in round_report.ranked_candidates
        ]
        selector_strategy = strategy if strategy in ("ucb", "ei", "pi") else "ucb"
        selector = bal.BatchAcquisitionSelector(
            strategy=selector_strategy,
            beta=round_report.effective_beta,
            diversity_weight=diversity_weight,
            cost_aware=True,
        )
        batch_result = selector.select_batch(
            numeric_candidates,
            batch_size=min(batch_size, len(numeric_candidates)),
            incumbent=hit_threshold,
        )

        top_candidate = (
            round_report.ranked_candidates[0].candidate_id
            if round_report.ranked_candidates
            else None
        )

        return {
            "strategy": round_report.strategy,
            "hit_threshold": round_report.hit_threshold,
            "effective_beta": round(round_report.effective_beta, 4),
            "top_candidate": top_candidate,
            "recommended_batch": list(round_report.recommended_batch),
            "diverse_batch_picks": [p.to_dict() for p in batch_result.picks],
            "diverse_batch_total_cost": round(batch_result.total_cost, 3),
            "hit_rate_summary": round_report.hit_rate_summary.to_dict(),
            "provenance_audit": round_report.provenance_audit.to_dict(),
            "ranked_candidates": [
                rc.to_dict() for rc in round_report.ranked_candidates[:5]
            ],
        }

    def _run_grid_dispatch_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "grid_dispatch")
        history_days = int(cfg.get("history_days", 5))
        lookahead_steps = int(cfg.get("lookahead_steps", 6))
        battery_raw = _require_dict(cfg.get("battery", {}), "grid_dispatch.battery")
        grid_raw = _require_dict(cfg.get("grid", {}), "grid_dispatch.grid")
        forecast_raw = _require_list(
            cfg.get("forecast_inputs", []), "grid_dispatch.forecast_inputs"
        )
        if not forecast_raw:
            raise ValueError("grid_dispatch.forecast_inputs must be non-empty.")

        history = gfd.build_synthetic_history(days=history_days)
        forecaster = gfd.ProbabilisticLoadForecaster()
        forecaster.fit(history)

        inputs = [
            gfd.ForecastInput(
                step=int(item["step"]),
                hour_of_day=int(item["hour_of_day"]),
                temperature_c=float(item["temperature_c"]),
                price_per_mwh=float(item["price_per_mwh"]),
                is_weekend=bool(item.get("is_weekend", False)),
            )
            for item in forecast_raw
        ]
        forecast_points = forecaster.predict(inputs)

        battery = gfd.BatterySpec(
            capacity_mwh=float(battery_raw.get("capacity_mwh", 20.0)),
            max_charge_mw=float(battery_raw.get("max_charge_mw", 5.0)),
            max_discharge_mw=float(battery_raw.get("max_discharge_mw", 5.0)),
            max_ramp_mw_per_step=float(battery_raw.get("max_ramp_mw_per_step", 4.0)),
            round_trip_efficiency=float(battery_raw.get("round_trip_efficiency", 0.88)),
            initial_soc_fraction=float(battery_raw.get("initial_soc_fraction", 0.5)),
        )
        grid = gfd.GridConstraints(
            max_grid_import_mw=float(grid_raw.get("max_grid_import_mw", 130.0)),
            thermal_ramp_mw_per_step=float(grid_raw.get("thermal_ramp_mw_per_step", 45.0)),
            initial_grid_import_mw=float(grid_raw.get("initial_grid_import_mw", 55.0)),
            spinning_reserve_fraction=float(grid_raw.get("spinning_reserve_fraction", 0.08)),
        )

        dp_plan = gfd.optimize_dispatch(
            forecast_points,
            battery,
            grid,
            soc_grid_points=15,
            power_grid_points=9,
        )
        rh_cfg = gfd.RecedingHorizonConfig(
            lookahead_steps=max(2, min(lookahead_steps, len(forecast_points))),
            commit_steps=1,
            soc_grid_points=11,
            power_grid_points=7,
        )
        rh_plan = gfd.schedule_receding_horizon(
            forecast_points,
            battery,
            grid,
            config=rh_cfg,
        )

        return {
            "horizon_steps": len(forecast_points),
            "peak_p90_load_mw": round(max(pt.p90_mw for pt in forecast_points), 2),
            "dp_dispatch": {
                "total_cost_usd": round(dp_plan.total_cost_usd, 2),
                "baseline_no_battery_cost_usd": round(dp_plan.baseline_no_battery_cost_usd, 2),
                "savings_usd": round(dp_plan.savings_usd, 2),
                "peak_grid_import_mw": round(dp_plan.peak_grid_import_mw, 2),
                "baseline_peak_import_mw": round(dp_plan.baseline_peak_import_mw, 2),
                "total_reserve_shortfall_mwh": round(dp_plan.total_reserve_shortfall_mwh, 3),
                "total_unserved_load_mwh": round(dp_plan.total_unserved_load_mwh, 3),
                "feasible": bool(dp_plan.feasible),
            },
            "receding_horizon": {
                "lookahead_steps": rh_plan.lookahead_steps,
                "windows_solved": rh_plan.windows_solved,
                "total_cost_usd": round(rh_plan.total_cost_usd, 2),
                "degradation_cost_usd": round(rh_plan.degradation_cost_usd, 2),
                "equivalent_full_cycles": round(rh_plan.equivalent_full_cycles, 3),
                "feasible": bool(rh_plan.feasible),
            },
        }

    def _run_ats_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        cfg = _require_dict(cfg, "ats_career")
        role_title = str(cfg.get("role_title", "Applied AI Engineer"))
        job_posting = str(cfg.get("job_posting", "")).strip()
        if not job_posting:
            raise ValueError("ats_career.job_posting must be a non-empty string.")
        hours_per_week = float(cfg.get("hours_per_week", 12.0))
        raw_pkgs = _require_list(
            cfg.get("owned_packages", []), "ats_career.owned_packages"
        )

        owned_packages: list[asm.OwnedPackage | str] = []
        for item in raw_pkgs:
            if isinstance(item, str):
                owned_packages.append(item)
            elif isinstance(item, dict):
                owned_packages.append(asm.OwnedPackage.from_dict(item))
            else:
                raise ValueError("Each entry in ats_career.owned_packages must be a str or dict.")

        mapper = asm.SkillMapper()
        diff_report = asm.diff_owned_packages_against_posting(
            job_posting,
            owned_packages,
            role_title=role_title,
            mapper=mapper,
        )
        study_plan = asm.generate_four_week_plan(
            diff_report,
            hours_per_week=hours_per_week,
        )

        return {
            "role_title": diff_report.role_title,
            "total_capabilities_detected": diff_report.total_capabilities_detected,
            "covered_count": diff_report.covered_count,
            "partial_count": diff_report.partial_count,
            "missing_count": diff_report.missing_count,
            "weighted_coverage_score": round(diff_report.weighted_coverage_score, 4),
            "required_coverage_score": round(diff_report.required_coverage_score, 4),
            "readiness_band": diff_report.readiness_band,
            "four_week_plan": {
                "current_coverage_score": round(study_plan.current_coverage_score, 4),
                "projected_coverage_score": round(study_plan.projected_coverage_score, 4),
                "total_planned_hours": round(study_plan.total_planned_hours, 2),
                "weeks": len(study_plan.weeks),
            },
            "entries": [entry.to_dict() for entry in diff_report.entries],
        }

    def _run_portfolio_proof_stage(
        self,
        cfg: dict[str, Any],
        *,
        voice_stage: dict[str, Any],
        grid_stage: dict[str, Any],
    ) -> dict[str, Any]:
        cfg = _require_dict(cfg, "portfolio_proof")
        candidate_name = str(cfg.get("candidate_name", "Candidate"))
        role_target = str(cfg.get("role_target", "Applied AI Engineer"))
        signing_key = str(cfg.get("signing_key", "loopcraft-default-key"))
        verify_key = str(cfg.get("verify_signing_key", signing_key))
        generated_at_utc = str(cfg.get("generated_at_utc", "2026-06-01T12:00:00Z"))

        arch_raw = _require_dict(cfg.get("architecture", {}), "portfolio_proof.architecture")
        architecture = ppc.ArchitectureSummary(
            project_name=str(arch_raw.get("project_name", "LoopCraft")),
            problem_statement=str(arch_raw.get("problem_statement", "")),
            components=[str(x) for x in _require_list(arch_raw.get("components", []), "architecture.components")],
            constraints=[str(x) for x in _require_list(arch_raw.get("constraints", []), "architecture.constraints")],
            tradeoffs=[str(x) for x in _require_list(arch_raw.get("tradeoffs", []), "architecture.tradeoffs")],
            repo_url=str(arch_raw.get("repo_url", "")),
            entry_command=str(arch_raw.get("entry_command", "python3 -m loopcraft.cli --demo")),
        )

        receipts_raw = _require_list(cfg.get("test_receipts", []), "portfolio_proof.test_receipts")
        test_receipts = [
            ppc.TestReceipt(
                suite_name=str(r["suite_name"]),
                passed=int(r["passed"]),
                failed=int(r["failed"]),
                skipped=int(r.get("skipped", 0)),
                duration_ms=float(r.get("duration_ms", 0.0)),
                command=str(r.get("command", "")),
                commit_sha=str(r.get("commit_sha", "")),
                timestamp_utc=str(r.get("timestamp_utc", generated_at_utc)),
            )
            for r in receipts_raw
        ]

        benchmarks_raw = _require_list(cfg.get("benchmarks", []), "portfolio_proof.benchmarks")
        benchmarks = [
            ppc.BenchmarkMetric(
                name=str(b["name"]),
                value=float(b["value"]),
                unit=str(b["unit"]),
                direction=str(b["direction"]),
                baseline=float(b["baseline"]) if b.get("baseline") is not None else None,
                target=float(b["target"]) if b.get("target") is not None else None,
                sample_size=int(b.get("sample_size", 1)),
                environment=str(b.get("environment", "python3-stdlib")),
            )
            for b in benchmarks_raw
        ]

        claims_raw = _require_list(cfg.get("claims", []), "portfolio_proof.claims")
        claims = [
            ppc.PortfolioClaim(
                claim_id=str(c["claim_id"]),
                statement=str(c["statement"]),
                evidence_refs=[str(ref) for ref in c.get("evidence_refs", [])],
            )
            for c in claims_raw
        ]

        packet = ppc.build_portfolio_packet(
            candidate_name=candidate_name,
            role_target=role_target,
            architecture=architecture,
            test_receipts=test_receipts,
            benchmarks=benchmarks,
            claims=claims,
            generated_at_utc=generated_at_utc,
        )
        packet_dict = packet.to_dict()
        packet_verification = ppc.verify_portfolio_packet(packet_dict)

        stage_artifact_bytes = json.dumps(
            {
                "voice_p95_ms": voice_stage["p95_ms"],
                "grid_savings_usd": grid_stage["dp_dispatch"]["savings_usd"],
            },
            sort_keys=True,
        ).encode("utf-8")
        artifacts = {
            "packet.json": (packet.to_json() + "\n").encode("utf-8"),
            "loopcraft_metrics.json": stage_artifact_bytes,
        }

        manifest = ppc.generate_proof_bundle_manifest(
            packet,
            signing_key=signing_key,
            artifacts=artifacts,
            generated_at_utc=generated_at_utc,
            include_packet_artifact=False,
        )
        manifest_verification = ppc.verify_proof_bundle_manifest(
            manifest,
            signing_key=verify_key,
            artifacts=artifacts,
            expected_packet_digest=packet.packet_digest,
        )

        failed_tests = sum(r.failed for r in test_receipts)

        return {
            "candidate_name": packet.candidate_name,
            "role_target": packet.role_target,
            "packet_digest": packet.packet_digest,
            "merkle_root": packet.merkle_root,
            "failed_tests": failed_tests,
            "scorecard": packet.scorecard.to_dict(),
            "packet_verification": packet_verification.to_dict(),
            "manifest_bundle_id": manifest.bundle_id,
            "manifest_verification": manifest_verification.to_dict(),
        }

    def run_workflow(
        self,
        payload: dict[str, Any] | None = None,
        *,
        scenario_id: str | None = None,
    ) -> dict[str, Any]:
        """Run the full 5-stage LoopCraft workflow and compute release decision."""
        resolved_id, cfg = self._resolve_scenario(payload, scenario_id)

        voice_stage = self._run_voice_stage(cfg.get("voice", {}))
        bio_stage = self._run_bio_assay_stage(cfg.get("bio_assay", {}))
        grid_stage = self._run_grid_dispatch_stage(cfg.get("grid_dispatch", {}))
        ats_stage = self._run_ats_stage(cfg.get("ats_career", {}))
        proof_stage = self._run_portfolio_proof_stage(
            cfg.get("portfolio_proof", {}),
            voice_stage=voice_stage,
            grid_stage=grid_stage,
        )

        block_reasons: list[str] = []
        warn_reasons: list[str] = []

        # Voice SLO gate
        if not voice_stage["meets_p95_target"]:
            if voice_stage["p95_ms"] > voice_stage["target_turn_ms"] * 1.25:
                block_reasons.append(
                    f"Voice p95 latency ({voice_stage['p95_ms']}ms) severely breaches target ({voice_stage['target_turn_ms']}ms)."
                )
            else:
                warn_reasons.append(
                    f"Voice p95 latency ({voice_stage['p95_ms']}ms) exceeds target ({voice_stage['target_turn_ms']}ms)."
                )
        if not voice_stage["barge_in"]["meets_p95_target"]:
            warn_reasons.append(
                f"Barge-in p95 ({voice_stage['barge_in']['p95_ms']}ms) exceeds cutoff ({voice_stage['barge_in']['target_cutoff_ms']}ms)."
            )

        # Bio-assay provenance & hit-rate gate
        low_z_count = len(bio_stage["provenance_audit"]["low_z_prime_assays"])
        observed_hit_rate = float(bio_stage["hit_rate_summary"]["observed_hit_rate"])
        target_hit_rate = float(bio_stage["hit_rate_summary"]["target_hit_rate"])
        if low_z_count > 0:
            warn_reasons.append(
                f"Bio-assay provenance flagged {low_z_count} low-Z-prime assay(s)."
            )
        if observed_hit_rate < target_hit_rate:
            warn_reasons.append(
                f"Bio-assay observed hit rate ({observed_hit_rate:.2f}) below target ({target_hit_rate:.2f})."
            )

        # Grid feasibility & savings gate
        dp = grid_stage["dp_dispatch"]
        if not dp["feasible"] or dp["total_unserved_load_mwh"] > 0.0:
            block_reasons.append(
                f"Grid dispatch infeasible (unserved load {dp['total_unserved_load_mwh']} MWh)."
            )
        elif dp["savings_usd"] <= 0.0:
            warn_reasons.append(
                f"Grid battery dispatch produced non-positive savings (${dp['savings_usd']:.2f})."
            )

        # ATS coverage gate
        ats_cov = float(ats_stage["weighted_coverage_score"])
        if ats_cov < 0.75:
            warn_reasons.append(
                f"ATS weighted capability coverage ({ats_cov * 100:.1f}%) below 75.0% readiness threshold."
            )

        # Portfolio proof gate
        pkt_valid = bool(proof_stage["packet_verification"]["valid"])
        man_valid = bool(proof_stage["manifest_verification"]["valid"])
        if not pkt_valid:
            block_reasons.append("Portfolio proof packet failed integrity verification.")
        if not man_valid:
            block_reasons.append("Portfolio proof bundle manifest failed signature/artifact verification.")
        if proof_stage["failed_tests"] > 0:
            block_reasons.append(
                f"Portfolio test receipts report {proof_stage['failed_tests']} failing test(s)."
            )

        if block_reasons:
            decision = "block"
        elif warn_reasons:
            decision = "warn"
        else:
            decision = "pass"

        reasons = block_reasons + warn_reasons
        if not reasons:
            reasons = ["All 5 closed-loop domain gates passed."]

        summary = {
            "decision": decision,
            "reasons": reasons,
            "voice_p95_ms": voice_stage["p95_ms"],
            "voice_target_ms": voice_stage["target_turn_ms"],
            "voice_slo_pass": voice_stage["meets_p95_target"],
            "barge_in_p95_ms": voice_stage["barge_in"]["p95_ms"],
            "barge_in_slo_pass": voice_stage["barge_in"]["meets_p95_target"],
            "bio_top_candidate": bio_stage["top_candidate"],
            "bio_observed_hit_rate": round(observed_hit_rate, 4),
            "bio_low_z_prime_count": low_z_count,
            "grid_total_cost_usd": dp["total_cost_usd"],
            "grid_savings_usd": dp["savings_usd"],
            "grid_feasible": dp["feasible"],
            "grid_unserved_load_mwh": dp["total_unserved_load_mwh"],
            "ats_weighted_coverage_pct": round(ats_cov * 100.0, 2),
            "ats_required_coverage_pct": round(
                float(ats_stage["required_coverage_score"]) * 100.0, 2
            ),
            "ats_readiness_band": ats_stage["readiness_band"],
            "ats_missing_count": ats_stage["missing_count"],
            "proof_packet_valid": pkt_valid,
            "proof_manifest_valid": man_valid,
            "proof_total_score": round(float(proof_stage["scorecard"]["total_score"]), 2),
            "proof_readiness_tier": proof_stage["scorecard"]["readiness_tier"],
        }

        return {
            "product": self.product_name,
            "status": "ok",
            "decision": decision,
            "scenario_id": resolved_id,
            "wrapped_packages": list(self.wrapped_packages),
            "stages": {
                "voice-turn-latency": voice_stage,
                "bio-assay-loop": bio_stage,
                "grid-forecast-dispatch": grid_stage,
                "ats-skill-mapper": ats_stage,
                "portfolio-proof-cli": proof_stage,
            },
            "summary": summary,
        }

    def run_demo(self, scenario_id: str | None = None) -> dict[str, Any]:
        """Run the default or specified LoopCraft scenario."""
        return self.run_workflow(scenario_id=scenario_id)

    def run_benchmark(self) -> dict[str, Any]:
        """Run deterministic benchmarks across all 5 wrapped packages."""
        t0 = time.perf_counter()
        results = {
            "voice-turn-latency": vtl.extensions.run_benchmark(
                iterations=120, seed=42
            ),
            "bio-assay-loop": bal.extensions.run_benchmark(
                num_candidates=120, num_batches=4, batch_size=8, seed=42
            ),
            "grid-forecast-dispatch": gfd.extensions.run_benchmark(
                horizon_hours=24
            ),
            "ats-skill-mapper": asm.extensions.run_benchmark(
                num_postings=8, num_packages=8, num_companies=4
            ),
            "portfolio-proof-cli": ppc.extensions.run_proof_benchmark(
                num_packets=10
            ),
        }
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return {
            "product": self.product_name,
            "elapsed_ms": elapsed_ms,
            "packages_benchmarked": len(results),
            "results": results,
        }


LoopCraftEngine = ProductEngine


def run_demo(scenario_id: str | None = None) -> dict[str, Any]:
    """Convenience entrypoint running a LoopCraft scenario."""
    return ProductEngine().run_demo(scenario_id=scenario_id)


def run_benchmark() -> dict[str, Any]:
    """Convenience entrypoint running all 5 LoopCraft package benchmarks."""
    return ProductEngine().run_benchmark()
