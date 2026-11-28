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
    export_recruiter_dossier_html,
    generate_proof_bundle_manifest,
    run_proof_benchmark,
    verify_portfolio_packet,
    verify_proof_bundle_manifest,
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


def test_signed_proof_bundle_manifest_and_independent_verification() -> None:
    packet = build_demo_packet()
    packet_bytes = (packet.to_json() + "\n").encode("utf-8")
    report_bytes = b"pytest: 58 passed in 0.42s\n"

    manifest_a = generate_proof_bundle_manifest(
        packet,
        signing_key="secret-signing-key-2026",
        artifacts={"reports/pytest.txt": report_bytes},
        signer_id="ci-release-bot",
    )
    manifest_b = generate_proof_bundle_manifest(
        packet,
        signing_key="secret-signing-key-2026",
        artifacts={"reports/pytest.txt": report_bytes},
        signer_id="ci-release-bot",
    )

    assert manifest_a.signature == manifest_b.signature
    assert manifest_a.payload_sha256 == manifest_b.payload_sha256
    assert manifest_a.artifact_merkle_root == manifest_b.artifact_merkle_root
    assert [a.path for a in manifest_a.artifacts] == ["packet.json", "reports/pytest.txt"]

    ok = verify_proof_bundle_manifest(
        manifest_a.to_dict(),
        signing_key="secret-signing-key-2026",
        artifacts={"packet.json": packet_bytes, "reports/pytest.txt": report_bytes},
        expected_packet_digest=packet.packet_digest,
    )
    assert ok.valid is True
    assert ok.payload_hash_valid is True
    assert ok.signature_valid is True
    assert ok.merkle_valid is True
    assert ok.artifacts_valid is True
    assert ok.checked_artifacts == 2
    assert ok.issues == []


def test_proof_bundle_manifest_adversarial_tampering_and_validation() -> None:
    packet = build_demo_packet()
    packet_bytes = (packet.to_json() + "\n").encode("utf-8")
    manifest = generate_proof_bundle_manifest(
        packet,
        signing_key="correct-key",
        artifacts={"notes.txt": "verified run"},
    )

    # 1. Wrong signing key fails signature check
    wrong_key = verify_proof_bundle_manifest(manifest, signing_key="wrong-key")
    assert wrong_key.valid is False
    assert wrong_key.signature_valid is False
    assert any("HMAC-SHA256" in issue for issue in wrong_key.issues)

    # 2. Tampering with manifest metadata invalidates payload hash & signature
    tampered_meta = manifest.to_dict()
    tampered_meta["signer_id"] = "attacker"
    meta_res = verify_proof_bundle_manifest(tampered_meta, signing_key="correct-key")
    assert meta_res.valid is False
    assert meta_res.payload_hash_valid is False
    assert meta_res.signature_valid is False

    # 3. Corrupted artifact bytes & unexpected extra artifact fail artifact check
    corrupted_res = verify_proof_bundle_manifest(
        manifest,
        signing_key="correct-key",
        artifacts={
            "packet.json": packet_bytes,
            "notes.txt": b"tampered run!",
            "unmanifested.bin": b"\x00\x01",
        },
    )
    assert corrupted_res.valid is False
    assert corrupted_res.artifacts_valid is False
    assert any("SHA-256 mismatch" in issue for issue in corrupted_res.issues)
    assert any("Unexpected unmanifested" in issue for issue in corrupted_res.issues)

    # 4. Path traversal and empty signing key are rejected at generation time
    with pytest.raises(ValueError, match="unsafe artifact path"):
        generate_proof_bundle_manifest(
            packet, signing_key="correct-key", artifacts={"../escape.txt": b"bad"}
        )

    with pytest.raises(ValueError, match="signing_key must be non-empty"):
        generate_proof_bundle_manifest(packet, signing_key="")


def test_static_html_recruiter_dossier_escapes_untrusted_content() -> None:
    arch = ArchitectureSummary(
        project_name="Edge <Router> & Proxy",
        problem_statement="Handle <b>untrusted</b> headers safely without XSS.",
        components=["Ingress <script>alert(1)</script>"],
        constraints=["Strict CSP"],
        tradeoffs=["Static HTML output over client-side JS frameworks"],
        repo_url="javascript:alert('xss')",
        entry_command="pytest -q && echo '<ok>'",
    )
    packet = build_portfolio_packet(
        candidate_name='Alex "XSS" <script>alert(1)</script>',
        role_target="Security & Systems Engineer",
        architecture=arch,
        test_receipts=[TestReceipt(suite_name="sec_suite", passed=12, failed=0, command="pytest")],
        benchmarks=[
            BenchmarkMetric(
                name="p99_ms", value=4.2, unit="ms", direction="lower_is_better", baseline=9.0, target=5.0, sample_size=5
            )
        ],
        claims=[PortfolioClaim(claim_id="C1", statement="Blocks <script> injection.", evidence_refs=["sec_suite"])],
        generated_at_utc="2026-01-15T12:00:00Z",
    )
    manifest = generate_proof_bundle_manifest(packet, signing_key="dossier-key")
    rendered = export_recruiter_dossier_html(packet, manifest=manifest)

    assert rendered.startswith("<!DOCTYPE html>")
    assert "<script>alert(1)</script>" not in rendered
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered
    assert 'href="javascript:' not in rendered
    assert manifest.bundle_id in rendered
    assert manifest.signature in rendered
    assert packet.merkle_root in rendered


def test_cli_bench_and_bundle_workflow(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # 1. --bench exits 0, runs fast, and produces deterministic digest
    exit_a = main(["--bench"])
    assert exit_a == 0
    receipt_a = json.loads(capsys.readouterr().out)
    assert receipt_a["all_packets_valid"] is True
    assert receipt_a["all_manifests_valid"] is True
    assert receipt_a["packets_built"] == 25
    assert receipt_a["elapsed_ms"] <= 200.0

    receipt_b = run_proof_benchmark(num_packets=25)
    assert receipt_a["deterministic_digest"] == receipt_b["deterministic_digest"]

    # 2. CLI bundle -> verify-bundle -> dossier end-to-end
    packet_file = tmp_path / "packet.json"
    manifest_file = tmp_path / "manifest.json"
    html_file = tmp_path / "dossier.html"
    packet = build_demo_packet()
    packet_file.write_text(packet.to_json(), encoding="utf-8")

    assert (
        main(
            [
                "bundle",
                "--input",
                str(packet_file),
                "--signing-key",
                "cli-test-key",
                "--include-html",
                "--output",
                str(manifest_file),
                "--html-out",
                str(html_file),
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert manifest_file.exists()
    assert "<!DOCTYPE html>" in html_file.read_text(encoding="utf-8")

    assert (
        main(
            [
                "verify-bundle",
                "--input",
                str(manifest_file),
                "--signing-key",
                "cli-test-key",
                "--expected-packet-digest",
                packet.packet_digest,
            ]
        )
        == 0
    )
    verify_res = json.loads(capsys.readouterr().out)
    assert verify_res["valid"] is True

    assert (
        main(
            [
                "verify-bundle",
                "--input",
                str(manifest_file),
                "--signing-key",
                "wrong-key",
            ]
        )
        == 1
    )
    bad_res = json.loads(capsys.readouterr().out)
    assert bad_res["valid"] is False

