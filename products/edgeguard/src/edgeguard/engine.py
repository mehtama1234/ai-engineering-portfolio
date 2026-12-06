"""Core orchestration engine for EdgeGuard (Sim-to-Real, Roofline & Thermal Safety Suite)."""

from __future__ import annotations

import copy
import json
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ._bootstrap import WRAPPED_PACKAGES, ensure_packages_on_path

ensure_packages_on_path()

import accel_roofline_calc as arc  # noqa: E402
import accel_roofline_calc.extensions as arc_ext  # noqa: E402
import edge_thermal_budget as etb  # noqa: E402
import edge_thermal_budget.extensions as etb_ext  # noqa: E402
import fleet_telemetry_pack as ftp  # noqa: E402
import fleet_telemetry_pack.extensions as ftp_ext  # noqa: E402
import sensor_fault_abort as sfa  # noqa: E402
import sensor_fault_abort.extensions as sfa_ext  # noqa: E402
import sim2real_envelope as s2r  # noqa: E402
import sim2real_envelope.extensions as s2r_ext  # noqa: E402

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "sample_scenarios.json"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge override mapping onto a copy of base."""
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


class ProductEngine:
    """Unified multi-stage safety engine composing all 5 EdgeGuard packages."""

    product: str = "edgeguard"
    wrapped_packages: tuple[str, ...] = WRAPPED_PACKAGES

    def __init__(self, scenarios_path: Path | None = None) -> None:
        self._scenarios_path = scenarios_path or DATA_PATH
        self._scenarios = self._load_scenarios()

    def _load_scenarios(self) -> list[dict[str, Any]]:
        raw = json.loads(self._scenarios_path.read_text(encoding="utf-8"))
        scenarios = raw.get("scenarios", [])
        if not isinstance(scenarios, list) or not scenarios:
            raise ValueError("sample_scenarios.json must contain a non-empty 'scenarios' list")
        return scenarios

    def list_scenarios(self) -> list[dict[str, Any]]:
        """Return deep copies of all configured robotics/edge scenarios."""
        return copy.deepcopy(self._scenarios)

    def _get_scenario(self, scenario_id: str | None) -> dict[str, Any]:
        if scenario_id is None:
            return copy.deepcopy(self._scenarios[0])
        if not isinstance(scenario_id, str) or not scenario_id.strip():
            raise ValueError("scenario_id must be a non-empty string")
        for item in self._scenarios:
            if item["id"] == scenario_id:
                return copy.deepcopy(item)
        valid = ", ".join(item["id"] for item in self._scenarios)
        raise ValueError(f"Unknown scenario_id '{scenario_id}'. Valid scenarios: {valid}")

    def _run_sim2real_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(cfg, dict):
            raise ValueError("sim2real configuration must be a JSON object")
        sim_pts, real_pts, nominal, thresholds = s2r.load_envelope_from_dict(cfg)
        report = s2r.compare_envelopes(
            sim_pts,
            real_pts,
            nominal=nominal,
            thresholds=thresholds,
        )
        rep_dict = report.to_dict()

        detector = s2r_ext.fit_mahalanobis_detector(sim_pts, nominal=nominal)
        maha_report = detector.detect(real_pts).to_dict()
        boundary_report = s2r_ext.build_failure_boundary_grid(
            [*sim_pts, *real_pts],
            thresholds=thresholds,
            bins_per_axis=3,
        ).to_dict()

        return {
            "package": "sim2real-envelope",
            "verdict": rep_dict["verdict"],
            "sim_point_count": rep_dict["sim_point_count"],
            "real_point_count": rep_dict["real_point_count"],
            "sim_coverage": round(float(rep_dict["sim_coverage"]), 4),
            "real_coverage": round(float(rep_dict["real_coverage"]), 4),
            "safe_transfer_rate": round(float(rep_dict["safe_transfer_rate"]), 4),
            "coverage_shrinkage": round(float(rep_dict["coverage_shrinkage"]), 4),
            "mean_success_gap": round(float(rep_dict["mean_success_gap"]), 4),
            "max_success_gap": round(float(rep_dict["max_success_gap"]), 4),
            "dominant_shift_axis": rep_dict["dominant_shift_axis"],
            "mahalanobis_out_of_envelope_count": maha_report["out_of_envelope_count"],
            "mahalanobis_max_distance": round(float(maha_report["max_distance"]), 4),
            "boundary_cells": boundary_report["boundary_cells"],
            "fail_cells": boundary_report["fail_cells"],
        }

    def _run_sensor_watchdog_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(cfg, dict):
            raise ValueError("sensor_watchdog configuration must be a JSON object")
        raw_specs = cfg.get("specs", [])
        raw_readings = cfg.get("readings", [])
        if not raw_specs or not raw_readings:
            raise ValueError("sensor_watchdog requires non-empty 'specs' and 'readings'")

        specs = [
            sfa.SensorSpec(
                sensor_id=str(s["sensor_id"]),
                expected_period_s=float(s["expected_period_s"]),
                max_stale_s=float(s["max_stale_s"]),
                max_dropped_frames=int(s["max_dropped_frames"]),
                max_drift_magnitude=float(s["max_drift_magnitude"]),
                max_drift_rate=float(s["max_drift_rate"]),
                critical=bool(s.get("critical", True)),
            )
            for s in raw_specs
        ]
        readings = [
            sfa.SensorReading(
                sensor_id=str(r["sensor_id"]),
                timestamp_s=float(r["timestamp_s"]),
                sequence_id=int(r["sequence_id"]),
                value=float(r["value"]),
                reference_value=(
                    None if r.get("reference_value") is None else float(r["reference_value"])
                ),
            )
            for r in raw_readings
        ]
        wd_raw = cfg.get("config", {})
        wd_cfg = sfa.WatchdogConfig(
            degraded_fault_limit=int(wd_raw.get("degraded_fault_limit", 3)),
            recovery_clean_frames=int(wd_raw.get("recovery_clean_frames", 5)),
            drift_ema_alpha=float(wd_raw.get("drift_ema_alpha", 0.25)),
            abort_multiplier=float(wd_raw.get("abort_multiplier", 2.0)),
        )
        sim_out = sfa.run_simulation(specs, readings, config=wd_cfg)
        snap = sim_out["final_snapshot"]

        # Run RedundantSafetySupervisor over multi-channel redundant votes
        voter = sfa_ext.MultiSensorVoter(
            tolerance=float(cfg.get("voter_tolerance", 0.15)),
            min_quorum=2,
            strategy="median",
        )
        monitor = sfa_ext.InnovationResidualMonitor(
            innovation_variance=0.20,
            nis_threshold=9.0,
            cusum_threshold=3.0,
        )
        controller = sfa_ext.DegradedModeController(
            sfa_ext.ModePolicy(
                nominal_speed_scale=1.0,
                slow_speed_scale=0.4,
                safe_stop_speed_scale=0.0,
                slow_entry_faults=1,
                safe_stop_faults=2,
            )
        )
        black_box = sfa_ext.BlackBoxRingBuffer(capacity=64)
        supervisor = sfa_ext.RedundantSafetySupervisor(
            voter=voter,
            innovation_monitor=monitor,
            mode_controller=controller,
            black_box=black_box,
            freeze_on_safe_stop=True,
        )

        vote_steps = []
        for vote in cfg.get("redundant_votes", []):
            ts = float(vote["timestamp_s"])
            samples = [
                sfa_ext.ChannelSample(
                    sensor_id=str(ch["sensor_id"]),
                    timestamp_s=ts,
                    value=float(ch["value"]),
                )
                for ch in vote.get("samples", [])
            ]
            step = supervisor.step(
                samples,
                predicted_value=(
                    None
                    if vote.get("predicted_value") is None
                    else float(vote["predicted_value"])
                ),
                now_s=ts,
            )
            vote_steps.append(step.to_dict())

        quorum_met_count = sum(1 for st in vote_steps if st["voting"]["quorum_met"])
        final_mode = controller.mode.value if hasattr(controller.mode, "value") else str(controller.mode)

        return {
            "package": "sensor-fault-abort",
            "final_state": snap["state"],
            "final_action": snap["action"],
            "latched": bool(snap["latched"]),
            "total_faults": int(snap["total_faults"]),
            "fault_count_by_sensor": {
                sid: int(info["fault_count"]) for sid, info in snap["sensors"].items()
            },
            "supervisor_mode": final_mode,
            "supervisor_speed_scale": round(float(controller.speed_scale), 4),
            "quorum_met_steps": quorum_met_count,
            "total_vote_steps": len(vote_steps),
            "black_box_frozen": bool(black_box.is_frozen),
            "black_box_recorded": int(black_box.total_recorded),
        }

    def _run_roofline_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(cfg, dict):
            raise ValueError("roofline configuration must be a JSON object")
        preset_id = str(cfg.get("hardware_preset", "l4_fp16"))
        if preset_id not in arc.HARDWARE_PRESETS:
            valid = ", ".join(sorted(arc.HARDWARE_PRESETS.keys()))
            raise ValueError(f"Unknown hardware_preset '{preset_id}'. Valid presets: {valid}")

        hw = arc.get_hardware_preset(preset_id)
        g = cfg.get("gemm", {})
        a = cfg.get("attention", {})

        gemm_k = arc.gemm_kernel(
            int(g.get("m", 512)),
            int(g.get("n", 512)),
            int(g.get("k", 512)),
            dtype_bytes=int(g.get("dtype_bytes", 2)),
            name=str(g.get("name", "backbone_gemm")),
            measured_time_ms=(
                None if g.get("measured_time_ms") is None else float(g["measured_time_ms"])
            ),
        )
        attn_k = arc.attention_kernel(
            int(a.get("batch", 1)),
            int(a.get("heads", 8)),
            int(a.get("seq_len", 512)),
            int(a.get("head_dim", 64)),
            dtype_bytes=int(a.get("dtype_bytes", 2)),
            flash=bool(a.get("flash", True)),
            name=str(a.get("name", "planner_attn")),
            measured_time_ms=(
                None if a.get("measured_time_ms") is None else float(a["measured_time_ms"])
            ),
        )
        workload = arc.analyze_workload(hw, [gemm_k, attn_k]).to_dict()

        hierarchy = arc_ext.get_hierarchy_preset(preset_id)
        gemm_op = arc_ext.gemm_operator(
            int(g.get("m", 512)),
            int(g.get("n", 512)),
            int(g.get("k", 512)),
            dtype_bytes=int(g.get("dtype_bytes", 2)),
            name=str(g.get("name", "backbone_gemm")),
            measured_time_ms=(
                None if g.get("measured_time_ms") is None else float(g["measured_time_ms"])
            ),
        )
        attn_op = arc_ext.flash_attention_operator(
            int(a.get("batch", 1)),
            int(a.get("heads", 8)),
            int(a.get("seq_len", 512)),
            int(a.get("head_dim", 64)),
            dtype_bytes=int(a.get("dtype_bytes", 2)),
            name=str(a.get("name", "planner_attn")),
            measured_time_ms=(
                None if a.get("measured_time_ms") is None else float(a["measured_time_ms"])
            ),
        )
        gemm_hier = arc_ext.analyze_memory_hierarchy(hierarchy, gemm_op)
        attn_hier = arc_ext.analyze_memory_hierarchy(hierarchy, attn_op)

        summary = workload["summary"]
        dominant_bound = (
            "memory_bound"
            if summary["memory_bound_count"] >= summary["compute_bound_count"]
            else "compute_bound"
        )
        return {
            "package": "accel-roofline-calc",
            "hardware_preset": preset_id,
            "hardware_name": hw.name,
            "ridge_point_flops_per_byte": round(float(hw.ridge_point), 2),
            "aggregate_arithmetic_intensity": round(
                float(summary["aggregate_arithmetic_intensity"]), 4
            ),
            "total_ideal_time_ms": round(float(summary["total_ideal_time_ms"]), 6),
            "total_measured_time_ms": (
                None
                if summary["total_measured_time_ms"] is None
                else round(float(summary["total_measured_time_ms"]), 6)
            ),
            "aggregate_roofline_utilization": (
                None
                if summary["aggregate_roofline_utilization"] is None
                else round(float(summary["aggregate_roofline_utilization"]), 4)
            ),
            "dominant_bound": dominant_bound,
            "hierarchy_bottlenecks": {
                gemm_hier.kernel_name: {
                    "bottleneck": gemm_hier.bottleneck,
                    "attainable_tflops": round(float(gemm_hier.attainable_tflops), 3),
                },
                attn_hier.kernel_name: {
                    "bottleneck": attn_hier.bottleneck,
                    "attainable_tflops": round(float(attn_hier.attainable_tflops), 3),
                },
            },
        }

    def _run_thermal_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(cfg, dict):
            raise ValueError("thermal configuration must be a JSON object")
        acc_raw = cfg.get("accelerator", {})
        prof_raw = cfg.get("profile", {})
        stages_raw = cfg.get("stages", [])
        if not stages_raw:
            raise ValueError("thermal configuration requires at least one workload stage")

        acc = etb.AcceleratorSpec(
            name=str(acc_raw.get("name", "edge-orin-30w")),
            peak_tops=float(acc_raw.get("peak_tops", 200.0)),
            idle_power_w=float(acc_raw.get("idle_power_w", 5.5)),
            peak_compute_power_w=float(acc_raw.get("peak_compute_power_w", 22.0)),
            memory_bandwidth_gbps=float(acc_raw.get("memory_bandwidth_gbps", 204.8)),
            tdp_w=float(acc_raw.get("tdp_w", 30.0)),
            voltage_freq_exponent=float(acc_raw.get("voltage_freq_exponent", 1.6)),
        )
        profile = etb.ThermalProfile(
            ambient_c=float(prof_raw.get("ambient_c", 25.0)),
            throttle_start_c=float(prof_raw.get("throttle_start_c", 80.0)),
            junction_max_c=float(prof_raw.get("junction_max_c", 95.0)),
            thermal_resistance_c_per_w=float(prof_raw.get("thermal_resistance_c_per_w", 2.1)),
            thermal_capacitance_j_per_c=float(prof_raw.get("thermal_capacitance_j_per_c", 48.0)),
            min_throttle_scale=float(prof_raw.get("min_throttle_scale", 0.35)),
        )
        stages = [
            etb.WorkloadStage(
                name=str(st["name"]),
                ops_gops=float(st["ops_gops"]),
                memory_mb=float(st["memory_mb"]),
                target_hz=float(st["target_hz"]),
                latency_budget_ms=float(st["latency_budget_ms"]),
                efficiency=float(st.get("efficiency", 0.72)),
            )
            for st in stages_raw
        ]
        duration_s = float(cfg.get("duration_s", 120.0))
        dt_s = float(cfg.get("dt_s", 1.0))

        budget = etb.simulate_thermal_budget(
            acc,
            profile,
            stages,
            duration_s=duration_s,
            dt_s=dt_s,
            sample_every=10,
        ).to_dict()
        rec = etb.recommend_max_hz_scale(
            acc,
            profile,
            stages,
            duration_s=duration_s,
            dt_s=dt_s,
            iterations=12,
        )

        # RC 2-node transient thermal network with ambient heat spike
        network = etb_ext.RCThermalNetwork(
            r_jc_c_per_w=max(0.4, profile.thermal_resistance_c_per_w * 0.35),
            c_j_j_per_c=max(10.0, profile.thermal_capacitance_j_per_c * 0.4),
            r_ca_c_per_w=max(0.5, profile.thermal_resistance_c_per_w * 0.65),
            c_c_j_per_c=max(20.0, profile.thermal_capacitance_j_per_c * 1.1),
            base_ambient_c=profile.ambient_c,
            junction_max_c=profile.junction_max_c,
            case_max_c=profile.junction_max_c - 8.0,
        )
        dvfs_steps = [
            etb_ext.DVFSStep(
                name="nominal",
                clock_scale=1.0,
                trip_temp_c=profile.ambient_c,
                hysteresis_c=2.0,
            ),
            etb_ext.DVFSStep(
                name="moderate_throttle",
                clock_scale=0.75,
                trip_temp_c=profile.throttle_start_c,
                hysteresis_c=3.0,
            ),
            etb_ext.DVFSStep(
                name="heavy_throttle",
                clock_scale=max(profile.min_throttle_scale, 0.5),
                trip_temp_c=min(profile.junction_max_c - 4.0, profile.throttle_start_c + 8.0),
                hysteresis_c=3.0,
            ),
        ]
        spike_delta = float(cfg.get("ambient_spike_delta_c", 0.0))
        spikes = (
            [etb_ext.AmbientSpike(start_s=duration_s * 0.3, duration_s=duration_s * 0.3, delta_c=spike_delta)]
            if spike_delta > 0
            else []
        )
        rc_res = etb_ext.simulate_rc_network_transient(
            acc,
            network,
            stages,
            dvfs_steps,
            ambient_spikes=spikes,
            duration_s=duration_s,
            dt_s=dt_s,
            sample_every=10,
        ).to_dict()

        return {
            "package": "edge-thermal-budget",
            "accelerator": budget["accelerator"],
            "ambient_c": profile.ambient_c,
            "throttle_start_c": profile.throttle_start_c,
            "junction_max_c": profile.junction_max_c,
            "peak_temp_c": round(float(budget["peak_temp_c"]), 3),
            "steady_state_temp_c": round(float(budget["steady_state_temp_c"]), 3),
            "throttled_fraction": round(float(budget["throttled_fraction"]), 4),
            "deadline_miss_fraction": round(float(budget["deadline_miss_fraction"]), 4),
            "min_clock_scale": round(float(budget["min_clock_scale"]), 4),
            "average_power_w": round(float(budget["average_power_w"]), 3),
            "feasible": bool(budget["feasible"]),
            "recommended_hz_scale": round(float(rec["recommended_hz_scale"]), 4),
            "rc_peak_junction_c": round(float(rc_res["peak_junction_c"]), 3),
            "rc_peak_case_c": round(float(rc_res["peak_case_c"]), 3),
        }

    def _run_fleet_telemetry_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(cfg, dict):
            raise ValueError("fleet_telemetry configuration must be a JSON object")
        fleet_id = str(cfg.get("fleet_id", "edge-fleet-01"))
        shifts_raw = cfg.get("shifts", [])
        incidents_raw = cfg.get("incidents", [])
        if not shifts_raw:
            raise ValueError("fleet_telemetry requires at least one shift record")

        shifts = [
            ftp.ShiftTelemetry(
                robot_id=str(s["robot_id"]),
                site_id=str(s["site_id"]),
                autonomy_hours=float(s["autonomy_hours"]),
                distance_km=float(s["distance_km"]),
                tasks_completed=int(s["tasks_completed"]),
                software_version=str(s.get("software_version", "unknown")),
            )
            for s in shifts_raw
        ]
        incidents = [
            ftp.IncidentEvent(
                incident_id=str(ev["incident_id"]),
                robot_id=str(ev["robot_id"]),
                timestamp_utc=str(ev["timestamp_utc"]),
                severity=str(ev["severity"]),
                cause=str(ev["cause"]),
                disengagement=bool(ev.get("disengagement", True)),
                recovery_seconds=float(ev.get("recovery_seconds", 0.0)),
                sensor_digest=str(ev.get("sensor_digest", "")),
            )
            for ev in incidents_raw
        ]
        hotspot_threshold = float(cfg.get("hotspot_rate_threshold", 0.4))
        bundle = ftp.pack_bundle(
            fleet_id,
            shifts,
            incidents,
            hotspot_rate_threshold=hotspot_threshold,
        )
        compressed = ftp.compress_bundle(bundle)

        integrity_verified = False
        integrity_error: str | None = None
        tamper = bool(cfg.get("tamper_bundle", False))
        try:
            if tamper:
                tampered_dict = bundle.to_dict()
                tampered_dict["fleet_id"] = f"{fleet_id}-tampered"
                if not ftp.verify_bundle_dict(tampered_dict):
                    raise ftp.BundleIntegrityError(
                        "Bundle SHA-256 integrity verification failed after payload mutation"
                    )
            unpacked = ftp.unpack_bundle(compressed)
            integrity_verified = bool(ftp.verify_bundle_dict(unpacked.to_dict()))
            if not integrity_verified:
                raise ftp.BundleIntegrityError("Unpacked bundle failed SHA-256 verification")
        except ftp.BundleIntegrityError as exc:
            integrity_verified = False
            integrity_error = str(exc)

        wilson = ftp_ext.fleet_wilson_hours_bounds(bundle, confidence=0.95)
        fleet_bound = wilson.get("fleet")
        pareto = ftp_ext.firmware_root_cause_pareto(shifts, incidents)

        bundle_dict = bundle.to_dict()
        summary = bundle_dict["summary"]
        by_severity = bundle_dict["by_severity"]
        return {
            "package": "fleet-telemetry-pack",
            "fleet_id": fleet_id,
            "content_sha256": bundle_dict["content_sha256"],
            "compressed_bytes": len(compressed),
            "integrity_verified": integrity_verified,
            "integrity_error": integrity_error,
            "robot_count": int(summary["robot_count"]),
            "total_autonomy_hours": round(float(summary["total_autonomy_hours"]), 2),
            "total_incidents": int(summary["total_incidents"]),
            "total_disengagements": int(summary["total_disengagements"]),
            "critical_incidents": int(by_severity.get("critical", 0)),
            "intervention_rate_per_hour": (
                0.0
                if summary["intervention_rate_per_hour"] is None
                else round(float(summary["intervention_rate_per_hour"]), 4)
            ),
            "hotspot_robots": list(bundle_dict["hotspot_robots"]),
            "wilson_hours_per_intervention": (
                None if fleet_bound is None else asdict(fleet_bound)
            ),
            "firmware_pareto_vital_few": {
                fw: list(rep.vital_few_causes) for fw, rep in pareto.items()
            },
        }

    def run_workflow(
        self,
        payload: dict[str, Any] | None = None,
        *,
        scenario_id: str | None = None,
    ) -> dict[str, Any]:
        """Run the full 5-package EdgeGuard safety evaluation pipeline."""
        if payload is not None and not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object (dict) or None")

        effective_scenario_id = scenario_id
        if effective_scenario_id is None and isinstance(payload, dict):
            raw_sid = payload.get("scenario_id")
            if raw_sid is not None:
                effective_scenario_id = raw_sid

        base = self._get_scenario(effective_scenario_id)
        merged = _deep_merge(base, payload or {})

        sim2real_res = self._run_sim2real_stage(merged["sim2real"])
        sensor_res = self._run_sensor_watchdog_stage(merged["sensor_watchdog"])
        roofline_res = self._run_roofline_stage(merged["roofline"])
        thermal_res = self._run_thermal_stage(merged["thermal"])
        fleet_res = self._run_fleet_telemetry_stage(merged["fleet_telemetry"])

        block_reasons: list[str] = []
        warn_reasons: list[str] = []

        # 1. Sim2Real checks
        if sim2real_res["verdict"] == "FAIL" or sim2real_res["safe_transfer_rate"] < 0.65:
            block_reasons.append(
                f"sim2real envelope failed (safe_transfer_rate={sim2real_res['safe_transfer_rate']})"
            )
        elif (
            sim2real_res["verdict"] != "PASS"
            or sim2real_res["safe_transfer_rate"] < 0.85
            or sim2real_res["mahalanobis_out_of_envelope_count"] > 0
        ):
            warn_reasons.append(
                f"sim2real envelope degraded (verdict={sim2real_res['verdict']}, ood={sim2real_res['mahalanobis_out_of_envelope_count']})"
            )

        # 2. Sensor Watchdog checks
        if (
            sensor_res["final_state"] in {"ABORTED", "SAFE_STOP"}
            or sensor_res["latched"]
            or sensor_res["supervisor_mode"] == "SAFE_STOP"
        ):
            block_reasons.append(
                f"sensor watchdog triggered {sensor_res['final_state']} ({sensor_res['final_action']})"
            )
        elif (
            sensor_res["final_state"] == "DEGRADED"
            or sensor_res["total_faults"] > 0
            or sensor_res["supervisor_mode"] == "SLOW"
        ):
            warn_reasons.append(
                f"sensor watchdog degraded (state={sensor_res['final_state']}, faults={sensor_res['total_faults']})"
            )

        # 3. Thermal Budget checks
        if (
            not thermal_res["feasible"]
            or thermal_res["deadline_miss_fraction"] > 0.05
            or thermal_res["peak_temp_c"] >= thermal_res["junction_max_c"]
        ):
            block_reasons.append(
                f"thermal budget infeasible (peak={thermal_res['peak_temp_c']}C, deadline_miss={thermal_res['deadline_miss_fraction']})"
            )
        elif (
            thermal_res["throttled_fraction"] > 0.0
            or thermal_res["recommended_hz_scale"] < 0.98
        ):
            warn_reasons.append(
                f"thermal throttling active (throttled_fraction={thermal_res['throttled_fraction']}, rec_hz_scale={thermal_res['recommended_hz_scale']})"
            )

        # 4. Fleet Telemetry checks
        if not fleet_res["integrity_verified"]:
            block_reasons.append(
                f"fleet bundle integrity check failed ({fleet_res['integrity_error']})"
            )
        elif (
            fleet_res["critical_incidents"] >= 2
            or fleet_res["intervention_rate_per_hour"] >= 0.4
        ):
            block_reasons.append(
                f"fleet safety threshold exceeded (critical={fleet_res['critical_incidents']}, rate={fleet_res['intervention_rate_per_hour']}/hr)"
            )
        elif (
            fleet_res["hotspot_robots"]
            or fleet_res["intervention_rate_per_hour"] >= 0.1
        ):
            warn_reasons.append(
                f"fleet intervention rate elevated ({fleet_res['intervention_rate_per_hour']}/hr)"
            )

        if block_reasons:
            decision = "block"
        elif warn_reasons:
            decision = "warn"
        else:
            decision = "pass"

        return {
            "product": self.product,
            "status": "ok",
            "decision": decision,
            "scenario_id": merged["id"],
            "scenario_name": merged.get("name", merged["id"]),
            "wrapped_packages": list(self.wrapped_packages),
            "stages": {
                "sim2real-envelope": sim2real_res,
                "sensor-fault-abort": sensor_res,
                "accel-roofline-calc": roofline_res,
                "edge-thermal-budget": thermal_res,
                "fleet-telemetry-pack": fleet_res,
            },
            "summary": {
                "decision": decision,
                "sim2real_verdict": sim2real_res["verdict"],
                "sim2real_safe_transfer_rate": sim2real_res["safe_transfer_rate"],
                "sim2real_mean_success_gap": sim2real_res["mean_success_gap"],
                "sensor_state": sensor_res["final_state"],
                "sensor_action": sensor_res["final_action"],
                "sensor_total_faults": sensor_res["total_faults"],
                "roofline_dominant_bound": roofline_res["dominant_bound"],
                "roofline_utilization": roofline_res["aggregate_roofline_utilization"],
                "thermal_peak_temp_c": thermal_res["peak_temp_c"],
                "thermal_throttled_fraction": thermal_res["throttled_fraction"],
                "thermal_feasible": thermal_res["feasible"],
                "fleet_integrity_verified": fleet_res["integrity_verified"],
                "fleet_intervention_rate_per_hour": fleet_res["intervention_rate_per_hour"],
                "block_reasons": block_reasons,
                "warn_reasons": warn_reasons,
            },
        }

    def run_demo(self, scenario_id: str | None = None) -> dict[str, Any]:
        """Execute the default or specified scenario."""
        return self.run_workflow(scenario_id=scenario_id)

    def run_benchmark(self) -> dict[str, Any]:
        """Run deterministic benchmarks across all 5 wrapped packages."""
        t0 = time.perf_counter()
        results = {
            "sim2real-envelope": s2r_ext.run_scale_benchmark(
                point_count=120,
                bins_per_axis=4,
            ),
            "sensor-fault-abort": sfa_ext.run_benchmark(
                ticks=300,
                channels=5,
                ring_capacity=128,
            ),
            "accel-roofline-calc": arc_ext.run_benchmark(
                preset="l4_fp16",
                iterations=15,
            ),
            "edge-thermal-budget": etb_ext.run_benchmark(
                num_scenarios=4,
                duration_s=60.0,
                dt_s=1.0,
            ),
            "fleet-telemetry-pack": ftp_ext.run_benchmark(
                robot_count=12,
                shifts_per_robot=3,
                incidents_per_robot=4,
                duplicate_bundles=2,
            ),
        }
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return {
            "product": self.product,
            "status": "ok",
            "elapsed_ms": elapsed_ms,
            "packages_benchmarked": len(results),
            "wrapped_packages": list(self.wrapped_packages),
            "results": results,
        }


EdgeGuardEngine = ProductEngine


def run_demo(scenario_id: str | None = None) -> dict[str, Any]:
    """Convenience function running EdgeGuard's demo workflow."""
    return ProductEngine().run_demo(scenario_id=scenario_id)


def run_benchmark() -> dict[str, Any]:
    """Convenience function running all 5 wrapped package benchmarks."""
    return ProductEngine().run_benchmark()
