"""Tests for fleet_telemetry_pack."""

from __future__ import annotations

from dataclasses import replace
import gzip
import json
import math
from pathlib import Path
import pytest

from fleet_telemetry_pack import (
    BundleIntegrityError,
    IncidentBundleDeduplicator,
    IncidentEvent,
    ShiftTelemetry,
    build_demo_dataset,
    compress_bundle,
    compress_bundle_gzip,
    firmware_root_cause_pareto,
    fleet_wilson_hours_bounds,
    pack_bundle,
    unpack_bundle,
    unpack_bundle_gzip,
    verify_bundle_dict,
    wilson_hours_per_intervention,
)
from fleet_telemetry_pack.cli import main


def test_pack_bundle_computes_intervention_rates_and_mtbd() -> None:
    fleet_id, shifts, incidents = build_demo_dataset()
    bundle = pack_bundle(fleet_id, shifts, incidents, hotspot_rate_threshold=0.4)

    summary = bundle.summary
    assert summary.robot_count == 3
    assert summary.shift_count == 3
    assert summary.total_autonomy_hours == pytest.approx(22.0)
    assert summary.total_distance_km == pytest.approx(64.0)
    assert summary.total_tasks_completed == 320
    assert summary.total_incidents == 5
    assert summary.total_disengagements == 4
    # 5 incidents / 22 hours = 0.2273
    assert summary.intervention_rate_per_hour == pytest.approx(5 / 22.0, abs=1e-4)
    # 22 hours / 4 disengagements = 5.5 hours
    assert summary.mtbd_hours == pytest.approx(5.5)
    assert summary.mtbd_km == pytest.approx(16.0)
    assert summary.mtbd_censored is False
    # amr-03 has 3 disengagements at 10:00, 11:30 (+1.5h), 14:00 (+2.5h) -> mean 2.0h
    assert summary.inter_arrival_mtbd_hours == pytest.approx(2.0)
    assert summary.mean_recovery_seconds == pytest.approx(100.0)
    assert summary.p95_recovery_seconds == pytest.approx(210.0)
    # amr-03 has 3 / 6.5 = 0.4615 disengagements/hr >= 0.4
    assert bundle.hotspot_robots == ("amr-03",)
    assert bundle.by_cause == {
        "comms_drop": 1,
        "operator_override": 1,
        "perception_occlusion": 1,
        "planner_deadlock": 2,
    }
    assert verify_bundle_dict(bundle.to_dict()) is True


def test_zero_disengagement_fleet_is_right_censored() -> None:
    shifts = [
        ShiftTelemetry("amr-09", "wh-north", autonomy_hours=12.0, distance_km=30.0, tasks_completed=80)
    ]
    incidents = [
        IncidentEvent(
            incident_id="inc-info-1",
            robot_id="amr-09",
            timestamp_utc="2026-05-02T08:00:00Z",
            severity="info",
            cause="operator_override",
            disengagement=False,
            recovery_seconds=10.0,
        )
    ]
    bundle = pack_bundle("clean-fleet", shifts, incidents)
    assert bundle.summary.total_incidents == 1
    assert bundle.summary.total_disengagements == 0
    assert bundle.summary.mtbd_hours is None
    assert bundle.summary.mtbd_km is None
    assert bundle.summary.mtbd_censored is True
    assert bundle.by_robot["amr-09"].mtbd_censored is True
    assert bundle.hotspot_robots == ()


def test_compress_unpack_roundtrip_and_tamper_detection() -> None:
    fleet_id, shifts, incidents = build_demo_dataset()
    bundle = pack_bundle(fleet_id, shifts, incidents)
    blob = compress_bundle(bundle)

    restored = unpack_bundle(blob)
    assert restored == bundle

    # Corrupting compressed bytes triggers BundleIntegrityError
    with pytest.raises(BundleIntegrityError):
        unpack_bundle(b"not-a-valid-zlib-stream")

    # Tampering with JSON content after packing invalidates SHA-256
    tampered = bundle.to_dict()
    tampered["summary"]["total_disengagements"] = 0
    assert verify_bundle_dict(tampered) is False


def test_validation_rejects_invalid_inputs_and_duplicate_ids() -> None:
    with pytest.raises(ValueError, match="autonomy_hours"):
        ShiftTelemetry("amr-01", "wh-east", autonomy_hours=-1.0, distance_km=1.0, tasks_completed=1)

    with pytest.raises(ValueError, match="severity"):
        IncidentEvent(
            incident_id="inc-bad",
            robot_id="amr-01",
            timestamp_utc="2026-05-01T10:00:00Z",
            severity="catastrophic",
            cause="hardware_fault",
        )

    with pytest.raises(ValueError, match="Invalid ISO-8601"):
        IncidentEvent(
            incident_id="inc-bad-ts",
            robot_id="amr-01",
            timestamp_utc="not-a-date",
            severity="minor",
            cause="comms_drop",
        )

    dup = IncidentEvent(
        incident_id="inc-dup",
        robot_id="amr-01",
        timestamp_utc="2026-05-01T10:00:00Z",
        severity="minor",
        cause="comms_drop",
    )
    with pytest.raises(ValueError, match="Duplicate incident_id"):
        pack_bundle("f1", [], [dup, dup])


def test_cli_demo_write_and_verify_bundle(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bundle_file = tmp_path / "fleet.ftp.zlib"

    exit_code = main(["--demo", "--write-bundle", str(bundle_file)])
    assert exit_code == 0
    assert bundle_file.exists()

    out = json.loads(capsys.readouterr().out)
    assert out["fleet_id"] == "warehouse-alpha"
    assert out["summary"]["mtbd_hours"] == pytest.approx(5.5)
    assert out["compression_stats"]["compressed_bytes"] < out["compression_stats"]["raw_json_bytes"]

    verify_code = main(["--verify-bundle", str(bundle_file)])
    assert verify_code == 0
    verified = json.loads(capsys.readouterr().out)
    assert verified["content_sha256"] == out["content_sha256"]


def test_gzip_sha256_deduplicator_and_adversarial_tampering() -> None:
    fleet_id, shifts, incidents = build_demo_dataset()
    bundle_a = pack_bundle(fleet_id, shifts, incidents)
    bundle_b = pack_bundle("warehouse-beta", shifts[:1], incidents[:1])

    # Deterministic gzip output (mtime=0)
    gz_a1 = compress_bundle_gzip(bundle_a)
    gz_a2 = compress_bundle_gzip(bundle_a)
    assert gz_a1 == gz_a2
    assert unpack_bundle_gzip(gz_a1) == bundle_a

    deduper = IncidentBundleDeduplicator()
    r1 = deduper.ingest(bundle_a)
    r2 = deduper.ingest_gzip(gz_a1)
    r3 = deduper.ingest(bundle_b)

    assert r1.is_duplicate is False
    assert r2.is_duplicate is True
    assert r2.saved_raw_bytes == r1.raw_bytes
    assert r2.saved_gzip_bytes == r1.gzip_bytes
    assert r3.is_duplicate is False

    assert len(deduper) == 2
    assert bundle_a.content_sha256 in deduper
    assert deduper.get_bundle(bundle_a.content_sha256) == bundle_a

    stats = deduper.stats()
    assert stats.total_ingested == 3
    assert stats.unique_bundles == 2
    assert stats.duplicate_bundles == 1
    assert stats.dedup_ratio > 1.0
    assert stats.compression_ratio > stats.dedup_ratio
    assert stats.bytes_saved_total > 0

    # Corrupted gzip bytes rejected
    with pytest.raises(BundleIntegrityError):
        deduper.ingest_gzip(b"not-valid-gzip")

    # Tampered JSON inside a valid gzip stream rejected
    tampered_dict = bundle_a.to_dict()
    tampered_dict["fleet_id"] = "evil-fleet"
    tampered_gz = gzip.compress(json.dumps(tampered_dict).encode("utf-8"), mtime=0)
    with pytest.raises(BundleIntegrityError):
        deduper.ingest_gzip(tampered_gz)

    # Forged IncidentBundle with mismatched content_sha256 rejected
    forged = replace(bundle_a, fleet_id="tampered-fleet")
    with pytest.raises(BundleIntegrityError):
        deduper.ingest(forged)


def test_wilson_hours_per_intervention_bounds_and_edge_cases() -> None:
    # Standard uncensored case
    b95 = wilson_hours_per_intervention(100.0, 10, confidence=0.95)
    b99 = wilson_hours_per_intervention(100.0, 10, confidence=0.99)
    assert b95.censored is False
    assert b95.point_hours == pytest.approx(10.0)
    assert b95.lower_hours is not None and b95.upper_hours is not None
    assert b95.lower_hours < b95.point_hours < b95.upper_hours
    # Exact Wilson-Poisson geometric mean property: sqrt(low * high) == point
    assert math.sqrt(b95.lower_hours * b95.upper_hours) == pytest.approx(b95.point_hours, rel=1e-3)
    # 99% interval strictly wider than 95% interval
    assert b99.lower_hours is not None and b99.upper_hours is not None
    assert b99.lower_hours < b95.lower_hours
    assert b99.upper_hours > b95.upper_hours

    # Right-censored zero-intervention case: lower bound = T / z^2, upper bound = None
    zero = wilson_hours_per_intervention(50.0, 0, confidence=0.95)
    assert zero.censored is True
    assert zero.point_hours is None
    assert zero.upper_hours is None
    assert zero.lower_hours == pytest.approx(50.0 / (zero.z_score**2), abs=1e-3)

    # Zero-exposure edge case
    empty = wilson_hours_per_intervention(0.0, 0)
    assert empty.censored is True
    assert empty.lower_hours is None and empty.upper_hours is None

    # High-rate case (more than 1 intervention per hour) still yields valid ordered bounds
    high_rate = wilson_hours_per_intervention(2.0, 10, confidence=0.95)
    assert high_rate.point_hours == pytest.approx(0.2)
    assert high_rate.lower_hours is not None and high_rate.upper_hours is not None
    assert 0.0 < high_rate.lower_hours < high_rate.point_hours < high_rate.upper_hours

    # Fleet wrapper check
    fleet_id, shifts, incidents = build_demo_dataset()
    bundle = pack_bundle(fleet_id, shifts, incidents)
    fleet_bounds = fleet_wilson_hours_bounds(bundle, disengagements_only=True)
    assert fleet_bounds["fleet"].point_hours == pytest.approx(5.5)
    assert fleet_bounds["amr-02"].censored is True

    # Invalid inputs rejected
    with pytest.raises(ValueError, match="autonomy_hours"):
        wilson_hours_per_intervention(-5.0, 1)
    with pytest.raises(ValueError, match="interventions"):
        wilson_hours_per_intervention(10.0, -1)
    with pytest.raises(ValueError, match="confidence"):
        wilson_hours_per_intervention(10.0, 1, confidence=1.0)


def test_firmware_root_cause_pareto_breakdown() -> None:
    shifts = [
        ShiftTelemetry("amr-01", "wh-a", 10.0, 20.0, 100, software_version="v3.0.0"),
        ShiftTelemetry("amr-02", "wh-a", 12.0, 24.0, 110, software_version="v3.1.0"),
        ShiftTelemetry("amr-03", "wh-b", 8.0, 15.0, 80, software_version="v3.2.0"),
    ]
    incidents = [
        IncidentEvent("i-1", "amr-01", "2026-06-01T01:00:00Z", "major", "planner_deadlock", True, 120.0),
        IncidentEvent("i-2", "amr-01", "2026-06-01T02:00:00Z", "major", "planner_deadlock", True, 90.0),
        IncidentEvent("i-3", "amr-01", "2026-06-01T03:00:00Z", "minor", "planner_deadlock", True, 60.0),
        IncidentEvent("i-4", "amr-01", "2026-06-01T04:00:00Z", "minor", "perception_occlusion", True, 50.0),
        IncidentEvent("i-5", "amr-01", "2026-06-01T05:00:00Z", "info", "operator_override", False, 15.0),
        IncidentEvent("i-6", "amr-02", "2026-06-01T06:00:00Z", "critical", "comms_drop", True, 200.0),
        # Orphan robot incident with no shift -> falls back to "unknown"
        IncidentEvent("i-7", "amr-99", "2026-06-01T07:00:00Z", "minor", "battery_fault", True, 45.0),
    ]

    reports = firmware_root_cause_pareto(shifts, incidents, pareto_threshold=0.8)
    assert set(reports.keys()) == {"unknown", "v3.0.0", "v3.1.0", "v3.2.0"}

    r30 = reports["v3.0.0"]
    assert r30.total_incidents == 5
    assert r30.total_disengagements == 4
    assert r30.causes[0].cause == "planner_deadlock"
    assert r30.causes[0].share == pytest.approx(0.6)
    assert r30.causes[1].cause == "perception_occlusion"
    assert r30.causes[1].cumulative_share == pytest.approx(0.8)
    # 60% + 20% = 80% crosses threshold -> vital_few has first two causes only
    assert r30.vital_few_causes == ("planner_deadlock", "perception_occlusion")
    assert r30.causes[2].in_vital_few is False
    assert r30.hours_per_intervention.point_hours == pytest.approx(2.0)

    # Clean firmware v3.2.0 has zero incidents and right-censored Wilson bound
    r32 = reports["v3.2.0"]
    assert r32.total_incidents == 0
    assert r32.causes == ()
    assert r32.vital_few_causes == ()
    assert r32.hours_per_intervention.censored is True

    # Unknown cohort captures orphan robot
    assert reports["unknown"].vital_few_causes == ("battery_fault",)

    # Invalid threshold rejected
    with pytest.raises(ValueError, match="pareto_threshold"):
        firmware_root_cause_pareto(shifts, incidents, pareto_threshold=0.0)


def test_cli_bench_emits_fast_deterministic_receipts(capsys: pytest.CaptureFixture[str]) -> None:
    rc1 = main(["--bench"])
    assert rc1 == 0
    out1 = json.loads(capsys.readouterr().out)

    rc2 = main(["--bench"])
    assert rc2 == 0
    out2 = json.loads(capsys.readouterr().out)

    assert out1["benchmark"] == "fleet-telemetry-pack"
    assert out1["robots"] == 40
    assert out1["incidents"] == 320
    assert out1["elapsed_ms"] < 200.0
    assert out1["bundle_sha256"] == out2["bundle_sha256"]
    assert out1["dedup"]["unique_bundles"] == 1
    assert out1["dedup"]["duplicate_bundles"] == 4
    assert out1["fleet_wilson_hpi"]["lower_hours"] < out1["fleet_wilson_hpi"]["point_hours"]
    assert len(out1["firmware_pareto_vital_few"]) == 4
