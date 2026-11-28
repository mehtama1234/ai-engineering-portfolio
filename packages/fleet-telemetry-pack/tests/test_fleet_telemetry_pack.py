"""Tests for fleet_telemetry_pack."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from fleet_telemetry_pack import (
    BundleIntegrityError,
    IncidentEvent,
    ShiftTelemetry,
    build_demo_dataset,
    compress_bundle,
    pack_bundle,
    unpack_bundle,
    verify_bundle_dict,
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
