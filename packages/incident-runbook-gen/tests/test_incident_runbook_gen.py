"""Unit and CLI tests for incident_runbook_gen."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from incident_runbook_gen import (
    FailureMode,
    IncidentSignal,
    RollbackStrategy,
    SeverityLevel,
    classify_severity,
    generate_incident_packet,
    incident_from_dict,
)
from incident_runbook_gen.cli import main


def test_production_pii_leak_classifies_sev1_with_isolation_and_compliance() -> None:
    signal = IncidentSignal(
        incident_id="INC-1001",
        title="PII leak in production chat responses",
        model_id="chat-v3",
        environment="production",
        failure_mode=FailureMode.PII_LEAK,
        affected_user_pct=18.0,
        error_rate_pct=2.0,
        p99_latency_ms=900.0,
        data_exposure=True,
        regulatory_scope=("GDPR", "HIPAA"),
        previous_stable_model_id="chat-v2",
    )
    packet = generate_incident_packet(signal)

    assert packet.assessment.severity == SeverityLevel.SEV1
    assert packet.assessment.sla_ack_minutes == 5
    assert packet.rollback_strategy == RollbackStrategy.REVOKE_CREDENTIALS_AND_ISOLATE.value
    roles = [c.role for c in packet.escalation_chain]
    assert "Security & AI Safety Lead" in roles
    assert "Legal & Compliance Officer" in roles
    assert "VP of Engineering / Executive Sponsor" in roles
    assert len(packet.rollback_steps) >= 3


def test_production_guardrail_promotes_low_volume_data_exposure_to_sev1() -> None:
    signal = IncidentSignal(
        incident_id="INC-1002",
        title="Single-tenant cache bleed",
        model_id="rag-v2",
        environment="production",
        failure_mode=FailureMode.LATENCY_SPIKE,
        affected_user_pct=1.0,
        error_rate_pct=0.5,
        p99_latency_ms=400.0,
        data_exposure=True,
    )
    assessment = classify_severity(signal)

    assert assessment.severity == SeverityLevel.SEV1
    assert assessment.risk_score >= 80.0
    assert any("guardrail_override" in f for f in assessment.contributing_factors)


def test_staging_drift_classifies_lower_severity_and_canary_halt() -> None:
    signal = IncidentSignal(
        incident_id="INC-1003",
        title="Moderate embedding drift in staging",
        model_id="ranker-v5-rc1",
        environment="staging",
        failure_mode=FailureMode.DRIFT_DEGRADATION,
        affected_user_pct=10.0,
        error_rate_pct=3.0,
        p99_latency_ms=650.0,
        previous_stable_model_id="ranker-v4",
    )
    packet = generate_incident_packet(signal)

    assert packet.assessment.severity == SeverityLevel.SEV4
    assert packet.rollback_strategy == RollbackStrategy.CANARY_HALT_AND_MONITOR.value
    assert len(packet.escalation_chain) == 1
    assert "No external status page notice required" in packet.comms_template["external_status"]


def test_tool_misuse_selects_sandbox_disable_and_deterministic_packet_id() -> None:
    signal = IncidentSignal(
        incident_id="INC-1004",
        title="Agent issuing unapproved refund API calls",
        model_id="billing-agent-v1",
        environment="production",
        failure_mode=FailureMode.TOOL_MISUSE,
        affected_user_pct=25.0,
        error_rate_pct=12.0,
        p99_latency_ms=2200.0,
        previous_stable_model_id="billing-agent-v0",
    )
    p1 = generate_incident_packet(signal)
    p2 = generate_incident_packet(signal)

    assert p1.packet_id == p2.packet_id
    assert p1.rollback_strategy == RollbackStrategy.DISABLE_TOOL_EXECUTION_SANDBOX.value
    assert p1.to_dict() == p2.to_dict()
    assert "# Incident Response Packet: INC-1004" in p1.to_markdown()


def test_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="affected_user_pct"):
        IncidentSignal(
            incident_id="INC-BAD-1",
            title="Invalid percentage",
            model_id="m1",
            environment="production",
            failure_mode=FailureMode.HALLUCINATION,
            affected_user_pct=150.0,
            error_rate_pct=1.0,
            p99_latency_ms=100.0,
        )

    with pytest.raises(ValueError, match="environment"):
        IncidentSignal(
            incident_id="INC-BAD-2",
            title="Unknown env",
            model_id="m1",
            environment="mars",
            failure_mode=FailureMode.HALLUCINATION,
            affected_user_pct=5.0,
            error_rate_pct=1.0,
            p99_latency_ms=100.0,
        )

    with pytest.raises(ValueError, match="Missing required incident fields"):
        incident_from_dict({"incident_id": "INC-BAD-3"})


def test_cli_demo_and_input_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(["--demo"])
    assert rc == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["incident_id"] == "INC-2026-0419"
    assert data["assessment"]["severity"] == "SEV1"

    payload_file = tmp_path / "incident.json"
    payload_file.write_text(
        json.dumps(
            {
                "incident_id": "INC-FILE-1",
                "title": "Hallucination spike in canary",
                "model_id": "qa-v7",
                "environment": "canary",
                "failure_mode": "hallucination",
                "affected_user_pct": 40.0,
                "error_rate_pct": 20.0,
                "p99_latency_ms": 2500.0,
                "previous_stable_model_id": "qa-v6",
            }
        ),
        encoding="utf-8",
    )
    rc_md = main(["--input", str(payload_file), "--format", "markdown"])
    assert rc_md == 0
    md_out = capsys.readouterr().out
    assert "INC-FILE-1" in md_out
    assert "## Rollback Strategy:" in md_out
