"""Unit and integration tests for Track 3: Unified CLI, Compliance Pack, and Compliance Page."""
from __future__ import annotations

import copy
import json
import re
import sys
import types
from pathlib import Path

import pytest

from ai_jobs import cli, compliance_export
from scripts.build_site import page_shell
from scripts.compliance_page import build_compliance_html

REPO_ROOT = Path(__file__).resolve().parent.parent

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


def test_build_and_verify_compliance_pack_all_frameworks_and_defenses(tmp_path: Path) -> None:
    out_file = tmp_path / "COMPLIANCE_PACK.json"
    pack = compliance_export.build_compliance_pack(write_path=out_file)
    assert out_file.exists()

    ok, errors = compliance_export.verify_compliance_pack(pack)
    assert ok is True, f"Expected valid compliance pack, got errors: {errors}"
    assert errors == []

    payload = pack["payload"]
    summary = payload["summary"]
    controls = payload["controls"]
    receipts = payload["receipts"]

    assert summary["controls_total"] >= 15
    assert summary["controls_passed"] == summary["controls_total"]
    assert summary["pass_rate"] == 1.0
    assert summary["receipts_total"] == 5
    assert summary["receipts_verified"] == 5

    frameworks_present = {c["framework"] for c in controls}
    assert frameworks_present == {"NIST AI RMF", "OWASP LLM Top 10", "EU AI Act"}

    components_present = {c["defense_component"] for c in controls}
    required_components = {
        "Control Plane (6-Hop)",
        "TrustPlane",
        "AgentBox MCP",
        "VeriCite",
        "Gatekeeper",
        "Lab Runner Sandbox",
    }
    assert required_components.issubset(components_present)

    for rel, meta in receipts.items():
        assert meta["exists"] is True, f"Receipt missing: {rel}"
        assert meta["verified"] is True, f"Receipt failed verification: {rel}"
        assert len(meta["sha256"]) == 64

    att = pack["attestation"]
    assert att["algorithm"] == "SHA-256"
    assert att["payload_sha256"] == compliance_export.canonical_sha256(payload)
    leaves = [compliance_export.canonical_sha256(c) for c in controls]
    assert att["merkle_root"] == compliance_export.compute_merkle_root(leaves)
    assert att["leaf_count"] == len(controls)


@pytest.mark.parametrize(
    "mutator,expected_err_prefix",
    [
        (lambda p: p.__setitem__("contract", "wrong.v0"), "invalid_contract"),
        (lambda p: p["payload"]["controls"][0].__setitem__("title", "TAMPERED"), "payload_sha256_mismatch"),
        (lambda p: p["payload"]["controls"][0].__setitem__("status", "FAIL"), "payload_sha256_mismatch"),
        (lambda p: p["attestation"].__setitem__("merkle_root", "0" * 64), "merkle_root_mismatch"),
        (lambda p: p["attestation"].__setitem__("payload_sha256", "f" * 64), "payload_sha256_mismatch"),
    ],
)
def test_verify_compliance_pack_detects_tampering(mutator, expected_err_prefix: str) -> None:
    pack = compliance_export.build_compliance_pack(write_path=None)
    tampered = copy.deepcopy(pack)
    mutator(tampered)
    ok, errors = compliance_export.verify_compliance_pack(tampered)
    assert ok is False
    assert any(err.startswith(expected_err_prefix) for err in errors), f"Expected {expected_err_prefix}, got {errors}"


def test_cli_help_lists_all_nine_subcommands(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--help"])
    assert exc_info.value.code == 0
    out = capsys.readouterr().out
    for subcmd in (
        "serve",
        "doctor",
        "gameday",
        "war-room",
        "bench",
        "arena",
        "design-studio",
        "passport",
        "export-audit",
    ):
        assert subcmd in out, f"Missing subcommand {subcmd} in --help output"


def test_cli_doctor_json_passes(capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli.main(["doctor", "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True
    assert data["summary"]["failed"] == 0
    check_names = {c["name"] for c in data["checks"]}
    assert {"python_version", "receipt_passport", "receipt_gameday", "receipt_war_room", "receipt_live_bench"}.issubset(
        check_names
    )


def test_cli_export_audit_and_verify_roundtrip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out_path = tmp_path / "COMPLIANCE_PACK.json"
    rc_export = cli.main(["export-audit", "--out", str(out_path), "--json"])
    assert rc_export == 0
    exported = json.loads(capsys.readouterr().out)
    assert exported["verified"] is True
    assert out_path.exists()

    rc_verify = cli.main(["export-audit", "--verify", str(out_path), "--json"])
    assert rc_verify == 0
    verified = json.loads(capsys.readouterr().out)
    assert verified["verified"] is True

    # Tamper on disk and confirm --verify returns non-zero
    raw = json.loads(out_path.read_text(encoding="utf-8"))
    raw["payload"]["controls"][0]["title"] = "Tampered Control"
    out_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")

    rc_tampered = cli.main(["export-audit", "--verify", str(out_path), "--json"])
    assert rc_tampered == 1
    tampered_res = json.loads(capsys.readouterr().out)
    assert tampered_res["verified"] is False


def test_cli_passport_verify_and_bench_verify(capsys: pytest.CaptureFixture[str]) -> None:
    rc_pp = cli.main(["passport", "--verify", str(REPO_ROOT / "PROOF_PASSPORT.json")])
    assert rc_pp == 0
    pp_out = json.loads(capsys.readouterr().out)
    assert pp_out["verified"] is True

    rc_bench = cli.main(
        ["bench", "--verify-receipt", str(REPO_ROOT / "experiments/runs/local_control_plane_receipt.json")]
    )
    assert rc_bench == 0
    assert "PASS" in capsys.readouterr().out


def test_cli_gameday_and_war_room_execute(capsys: pytest.CaptureFixture[str]) -> None:
    tracked = [
        REPO_ROOT / "experiments/results/gameday_report.json",
        REPO_ROOT / "reports/GAMEDAY_POSTMORTEM.md",
        REPO_ROOT / "experiments/results/war_room_receipt.json",
    ]
    snapshots = {p: p.read_bytes() for p in tracked if p.exists()}
    try:
        rc_gd = cli.main(["gameday"])
        assert rc_gd == 0
        assert "PASS" in capsys.readouterr().out

        rc_wr = cli.main(["war-room", "--verify-all"])
        assert rc_wr == 0
        assert "PASS" in capsys.readouterr().out
    finally:
        for p, raw in snapshots.items():
            p.write_bytes(raw)


def test_cli_lazy_delegation_for_arena_and_design_studio(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    captured: list[tuple[str, list[str]]] = []

    fake_arena = types.ModuleType("experiments.arena_runner")
    fake_arena.main = lambda argv=None: (captured.append(("arena", list(argv or []))) or 0)  # type: ignore[attr-defined]

    fake_ds = types.ModuleType("ai_jobs.design_studio")
    fake_ds.main = lambda argv=None: (captured.append(("design-studio", list(argv or []))) or 0)  # type: ignore[attr-defined]

    real_import = cli.importlib.import_module

    def _fake_import_present(name: str, package=None):
        if name == "experiments.arena_runner":
            return fake_arena
        if name == "ai_jobs.design_studio":
            return fake_ds
        return real_import(name, package)

    monkeypatch.setattr(cli.importlib, "import_module", _fake_import_present)
    assert cli.main(["arena", "--json"]) == 0
    assert cli.main(["design-studio", "--verify-all"]) == 0
    assert captured == [("arena", ["--json"]), ("design-studio", ["--verify-all"])]

    def _fake_import_missing(name: str, package=None):
        if name in ("experiments.arena_runner", "ai_jobs.arena", "ai_jobs.design_studio"):
            raise ModuleNotFoundError(name)
        return real_import(name, package)

    monkeypatch.setattr(cli.importlib, "import_module", _fake_import_missing)
    assert cli.main(["arena"]) == 2
    assert "unavailable" in capsys.readouterr().err
    assert cli.main(["design-studio"]) == 2
    assert "unavailable" in capsys.readouterr().err


def test_compliance_page_html_hygiene_and_hooks() -> None:
    pack = compliance_export.build_compliance_pack(write_path=None)
    html_out = build_compliance_html(page_shell, pack)

    # All 3 frameworks and control IDs rendered
    for fw in ("NIST AI RMF", "OWASP LLM Top 10", "EU AI Act"):
        assert fw in html_out
    for ctrl in pack["payload"]["controls"]:
        assert ctrl["control_id"] in html_out

    # Interactive verifier & runtime-mode hooks
    for hook in (
        'id="cmp-fw-pills"',
        'id="cmp-search"',
        'id="cmp-comp-filter"',
        'id="cmp-verifier-input"',
        'id="cmp-btn-verify"',
        'id="cmp-btn-tamper"',
        'id="cmp-btn-reset"',
        'fetch("runtime-mode.json")',
        "/api/compliance/pack",
        "var(--on-rust)",
    ):
        assert hook in html_out, f"Missing expected UI hook: {hook}"

    # Zero banned cliches in visible text
    text_only = re.sub(r"<script[\s\S]*?</script>", " ", html_out, flags=re.I)
    text_only = re.sub(r"<style[\s\S]*?</style>", " ", text_only, flags=re.I)
    text_only = re.sub(r"<[^>]+>", " ", text_only).lower()
    for banned in BANNED_CLICHES:
        assert banned not in text_only, f"Found banned cliche in compliance page: {banned}"

    # Zero external CDN assets
    assert not re.search(r'<(?:script|link|img)[^>]+(?:src|href)\s*=\s*["\']https?://', html_out, flags=re.I)

    # Self-XSS escaping in textarea verifier
    assert "function escHtml(" in html_out
    assert "escHtml(err.message || err)" in html_out
    assert 'escHtml(att.payload_sha256 || "")' in html_out
    assert 'escHtml(att.merkle_root || "")' in html_out


def test_cli_forwards_help_to_arena_and_design_studio(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[tuple[str, list[str]]] = []

    fake_arena = types.ModuleType("experiments.arena_runner")
    fake_arena.main = lambda argv=None: (captured.append(("arena", list(argv or []))) or 0)  # type: ignore[attr-defined]

    fake_ds = types.ModuleType("ai_jobs.design_studio")
    fake_ds.main = lambda argv=None: (captured.append(("design-studio", list(argv or []))) or 0)  # type: ignore[attr-defined]

    real_import = cli.importlib.import_module

    def _fake_import(name: str, package=None):
        if name == "experiments.arena_runner":
            return fake_arena
        if name == "ai_jobs.design_studio":
            return fake_ds
        return real_import(name, package)

    monkeypatch.setattr(cli.importlib, "import_module", _fake_import)
    assert cli.main(["arena", "--help"]) == 0
    assert cli.main(["design-studio", "--help"]) == 0
    assert captured == [("arena", ["--help"]), ("design-studio", ["--help"])]


def test_cli_verify_handles_malformed_and_binary_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    bin_json = tmp_path / "binary.json"
    bin_json.write_bytes(b"\xff\xfe\x00\x01")

    for target in (bad_json, bin_json):
        assert cli.main(["export-audit", "--verify", str(target), "--json"]) == 1
        out_ea = json.loads(capsys.readouterr().out)
        assert out_ea["verified"] is False
        assert out_ea["errors"][0].startswith("invalid_json:")

        assert cli.main(["export-audit", "--verify", str(target)]) == 1
        assert "FAIL" in capsys.readouterr().err

        assert cli.main(["passport", "--verify", str(target)]) == 1
        out_pp = json.loads(capsys.readouterr().out)
        assert out_pp["verified"] is False
        assert out_pp["errors"][0].startswith("invalid_json:")
