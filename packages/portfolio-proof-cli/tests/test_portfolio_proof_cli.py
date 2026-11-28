"""Tests for portfolio-proof-cli."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from portfolio_proof_cli import (
    ArchitectureSummary,
    BenchmarkMetric,
    PortfolioClaim,
    TestReceipt,
    build_demo_packet,
    build_portfolio_packet,
    compute_merkle_root,
    verify_portfolio_packet,
)
from portfolio_proof_cli.cli import main


def test_demo_packet_is_deterministic_and_verifies() -> None:
    packet_a = build_demo_packet()
    packet_b = build_demo_packet()

    assert packet_a.merkle_root == packet_b.merkle_root
    assert packet_a.packet_digest == packet_b.packet_digest
    assert packet_a.scorecard.readiness_tier == "hiring_ready"
    assert packet_a.scorecard.total_score == 100.0
    assert packet_a.scorecard.warnings == []

    verification = verify_portfolio_packet(packet_a.to_dict())
    assert verification.valid is True
    assert verification.merkle_valid is True
    assert verification.digest_valid is True
    assert verification.scorecard_valid is True
    assert verification.issues == []


def test_tampering_invalidates_verification() -> None:
    packet_dict = build_demo_packet().to_dict()
    packet_dict["benchmarks"][0]["value"] = 10.0

    result = verify_portfolio_packet(packet_dict)
    assert result.valid is False
    assert result.merkle_valid is False
    assert result.digest_valid is False
    assert any("Merkle root mismatch" in issue for issue in result.issues)


def test_failing_tests_and_unlinked_claims_downgrade_scorecard() -> None:
    arch = ArchitectureSummary(
        project_name="Cache Proxy",
        problem_statement="Reduce read amplification for repeated key lookups.",
        components=["HTTP listener", "LRU store"],
    )
    receipts = [TestReceipt(suite_name="core", passed=9, failed=1)]
    benchmarks = [
        BenchmarkMetric(
            name="throughput_rps",
            value=1200.0,
            unit="req/s",
            direction="higher_is_better",
            baseline=1000.0,
            target=1500.0,
            sample_size=2,
        )
    ]
    claims = [
        PortfolioClaim(
            claim_id="C1",
            statement="Exceeds throughput target.",
            evidence_refs=["nonexistent_metric"],
        )
    ]

    packet = build_portfolio_packet(
        candidate_name="Jordan Lee",
        role_target="Backend Engineer",
        architecture=arch,
        test_receipts=receipts,
        benchmarks=benchmarks,
        claims=claims,
        generated_at_utc="2026-01-15T12:00:00Z",
    )

    assert packet.scorecard.readiness_tier == "incomplete"
    assert packet.scorecard.traceability_score == 0.0
    assert any("failing test" in w for w in packet.scorecard.warnings)
    assert any("unknown evidence" in w for w in packet.scorecard.warnings)
    assert any("missed its target" in w for w in packet.scorecard.warnings)


def test_validation_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="must be >= 0"):
        TestReceipt(suite_name="unit", passed=-1, failed=0)

    with pytest.raises(ValueError, match="64-character hex"):
        TestReceipt(suite_name="unit", passed=1, failed=0, artifact_hash="not-a-hash")

    with pytest.raises(ValueError, match="direction must be one of"):
        BenchmarkMetric(name="lat", value=10.0, unit="ms", direction="sideways")

    with pytest.raises(ValueError, match="sample_size must be >= 1"):
        BenchmarkMetric(name="lat", value=10.0, unit="ms", direction="lower_is_better", sample_size=0)

    arch = ArchitectureSummary(
        project_name="Demo",
        problem_statement="A sufficiently clear problem statement.",
        components=["engine"],
    )
    with pytest.raises(ValueError, match="duplicate test receipt"):
        build_portfolio_packet(
            candidate_name="Pat",
            role_target="Engineer",
            architecture=arch,
            test_receipts=[
                TestReceipt(suite_name="dup", passed=1, failed=0),
                TestReceipt(suite_name="dup", passed=2, failed=0),
            ],
            benchmarks=[],
        )


def test_merkle_root_is_order_independent() -> None:
    leaves = ["a" * 64, "b" * 64, "c" * 64]
    assert compute_merkle_root(leaves) == compute_merkle_root(list(reversed(leaves)))
    assert compute_merkle_root([]) != compute_merkle_root(leaves)


def test_cli_demo_build_and_verify(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # 1. --demo outputs valid JSON
    exit_code = main(["--demo"])
    assert exit_code == 0
    demo_out = json.loads(capsys.readouterr().out)
    assert demo_out["scorecard"]["readiness_tier"] == "hiring_ready"

    # 2. build subcommand writes JSON + Markdown
    input_file = tmp_path / "evidence.json"
    output_file = tmp_path / "packet.json"
    md_file = tmp_path / "packet.md"
    input_file.write_text(json.dumps(demo_out), encoding="utf-8")

    exit_code = main(
        [
            "build",
            "--input",
            str(input_file),
            "--output",
            str(output_file),
            "--markdown-out",
            str(md_file),
        ]
    )
    assert exit_code == 0
    capsys.readouterr()
    assert output_file.exists()
    assert "# Portfolio Proof Packet:" in md_file.read_text(encoding="utf-8")

    # 3. verify subcommand passes on untampered packet and fails on tampered packet
    exit_code = main(["verify", "--input", str(output_file)])
    assert exit_code == 0
    verify_out = json.loads(capsys.readouterr().out)
    assert verify_out["valid"] is True

    tampered = json.loads(output_file.read_text(encoding="utf-8"))
    tampered["candidate_name"] = "Someone Else"
    tampered_file = tmp_path / "tampered.json"
    tampered_file.write_text(json.dumps(tampered), encoding="utf-8")

    exit_code = main(["verify", "--input", str(tampered_file)])
    assert exit_code == 1
    tampered_out = json.loads(capsys.readouterr().out)
    assert tampered_out["valid"] is False
