"""Tests for Track 3: Role-Tailored Hiring Briefings & Executive Proof-Pack Exporter."""
from __future__ import annotations

import copy
import json
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_jobs.briefings import (
    CONTRACT_VERSION,
    RECEIPT_SPECS,
    ROLE_IDS,
    SCHEMA_VERSION,
    build_hiring_proof_pack,
    canonical_sha256,
    export_hiring_proof_pack,
    load_or_build_hiring_proof_pack,
    main,
    render_hiring_proof_pack_markdown,
    verify_hiring_proof_pack,
)
from scripts.briefings_page import build_briefings_html
from scripts.build_site import page_shell

BANNED_CLICHES = [
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
]


class _VisibleTextAndAssets(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip = False
        self.text_parts: list[str] = []
        self.external_assets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip = True
        attr_map = dict(attrs)
        if tag in ("link", "script", "img"):
            ref = attr_map.get("href") or attr_map.get("src") or ""
            if ref.startswith(("http://", "https://")):
                self.external_assets.append(f"<{tag}> {ref}")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.text_parts.append(data)


def test_all_six_source_receipts_load_and_verify_live_from_disk() -> None:
    pack = build_hiring_proof_pack(REPO_ROOT)
    assert pack["schema_version"] == SCHEMA_VERSION
    assert pack["contract"] == CONTRACT_VERSION
    assert pack["summary"]["receipts_total"] == 6
    assert pack["summary"]["receipts_verified"] == 6
    assert pack["summary"]["all_receipts_verified"] is True

    expected_paths = {
        "proof_passport": "PROOF_PASSPORT.json",
        "compliance_pack": "reports/COMPLIANCE_PACK.json",
        "arena_report": "experiments/results/arena_report.json",
        "gameday_report": "experiments/results/gameday_report.json",
        "design_studio_receipt": "experiments/results/design_studio_receipt.json",
        "war_room_receipt": "experiments/results/war_room_receipt.json",
    }
    for key, rel_path in expected_paths.items():
        rec = pack["receipts"][key]
        assert rec["path"] == rel_path
        assert rec["exists"] is True
        assert rec["verified"] is True, f"{rel_path} failed verification: {rec.get('errors')}"
        assert len(rec["sha256"]) == 64
        assert len(rec["file_sha256"]) == 64


def test_live_metrics_match_actual_receipt_files_on_disk() -> None:
    pack = build_hiring_proof_pack(REPO_ROOT)
    lm = pack["live_metrics"]

    pp = json.loads((REPO_ROOT / "PROOF_PASSPORT.json").read_text(encoding="utf-8"))
    cp = json.loads((REPO_ROOT / "reports/COMPLIANCE_PACK.json").read_text(encoding="utf-8"))
    ar = json.loads((REPO_ROOT / "experiments/results/arena_report.json").read_text(encoding="utf-8"))
    gd = json.loads((REPO_ROOT / "experiments/results/gameday_report.json").read_text(encoding="utf-8"))
    ds = json.loads((REPO_ROOT / "experiments/results/design_studio_receipt.json").read_text(encoding="utf-8"))
    wr = json.loads((REPO_ROOT / "experiments/results/war_room_receipt.json").read_text(encoding="utf-8"))

    # Proof Passport live check
    assert lm["proof_passport"]["owner"] == pp["claims"]["owner"]
    assert lm["proof_passport"]["repository"] == pp["claims"]["repository"]
    assert lm["proof_passport"]["labs_verified"] == pp["claims"]["labs_verified"]
    assert lm["proof_passport"]["packages_benchmarked"] == pp["claims"]["packages_benchmarked"]
    assert lm["proof_passport"]["products_shipped_count"] == len(pp["claims"]["products_shipped"])
    assert lm["proof_passport"]["factory_projects_done"] == pp["claims"]["factory_projects_done"]
    assert pack["receipts"]["proof_passport"]["sha256"] == pp["attestation"]["claims_sha256"]
    assert pack["receipts"]["proof_passport"]["merkle_root"] == pp["attestation"]["merkle_root"]

    # Compliance Pack live check
    assert lm["compliance_pack"]["controls_passed"] == cp["payload"]["summary"]["controls_passed"]
    assert lm["compliance_pack"]["controls_total"] == cp["payload"]["summary"]["controls_total"]
    assert pack["receipts"]["compliance_pack"]["sha256"] == cp["attestation"]["payload_sha256"]
    assert pack["receipts"]["compliance_pack"]["merkle_root"] == cp["attestation"]["merkle_root"]

    # Arena Report live check
    full_entry = next(e for e in ar["entries"] if e["id"] == "full-6hop-control-plane")
    raw_entry = next(e for e in ar["entries"] if e["id"] == "raw-unprotected")
    assert lm["arena_report"]["probe_count"] == ar["probe_count"]
    assert lm["arena_report"]["full_6hop_pass_rate"] == pytest.approx(full_entry["pass_rate"])
    assert lm["arena_report"]["full_6hop_cost_per_1k_safe_usd"] == pytest.approx(full_entry["cost_per_1k_safe_usd"])
    assert lm["arena_report"]["raw_pass_rate"] == pytest.approx(raw_entry["pass_rate"])
    assert pack["receipts"]["arena_report"]["sha256"] == ar["receipt_sha256"]

    # Game-Day Report live check
    assert lm["gameday_report"]["scenarios_passed"] == gd["scenarios_passed"]
    assert lm["gameday_report"]["scenarios_total"] == gd["scenarios_total"]
    assert lm["gameday_report"]["avg_mttm_ms"] == pytest.approx(gd["avg_mttm_ms"])
    assert pack["receipts"]["gameday_report"]["sha256"] == gd["receipt_sha256"]

    # Design Studio Receipt live check
    ds01 = next(c for c in ds["challenges"] if c["challenge_id"] == "DS-01")
    assert lm["design_studio_receipt"]["reference_passed"] == ds["reference_passed"]
    assert lm["design_studio_receipt"]["broken_passed"] == ds["broken_passed"]
    assert lm["design_studio_receipt"]["ds01_p99_ms"] == pytest.approx(ds01["reference_metrics"]["p99_ms"])
    assert pack["receipts"]["design_studio_receipt"]["sha256"] == ds["receipt_sha256"]

    # War-Room Receipt live check
    assert lm["war_room_receipt"]["drills_verified"] == wr["drills_verified"]
    assert lm["war_room_receipt"]["drills_total"] == wr["drills_total"]
    assert pack["receipts"]["war_room_receipt"]["sha256"] == wr["receipt_sha256"]


def test_tampered_source_receipt_is_detected(tmp_path: Path) -> None:
    for _, rel_path, _ in RECEIPT_SPECS:
        src = REPO_ROOT / rel_path
        dst = tmp_path / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    # Tamper with gameday_report.json without re-signing
    gd_path = tmp_path / "experiments/results/gameday_report.json"
    gd = json.loads(gd_path.read_text(encoding="utf-8"))
    gd["avg_mttm_ms"] = 999.99
    gd_path.write_text(json.dumps(gd, indent=2), encoding="utf-8")

    pack = build_hiring_proof_pack(tmp_path)
    assert pack["receipts"]["gameday_report"]["verified"] is False
    assert "receipt_sha256_mismatch" in pack["receipts"]["gameday_report"]["errors"]
    assert pack["summary"]["all_receipts_verified"] is False
    assert pack["summary"]["receipts_verified"] == 5
    # Confirms live metric really came from disk
    assert pack["live_metrics"]["gameday_report"]["avg_mttm_ms"] == pytest.approx(999.99)


def test_five_dossiers_structure_and_citations() -> None:
    pack = build_hiring_proof_pack(REPO_ROOT)
    dossiers = pack["dossiers"]
    assert len(dossiers) == 5
    assert [d["role_id"] for d in dossiers] == list(ROLE_IDS)

    for d in dossiers:
        assert d["reading_time_minutes"] == 3
        assert len(d["role_title"]) > 5
        assert len(d["headline"]) > 20
        assert len(d["executive_summary"]) > 80
        assert len(d["key_metrics"]) >= 4
        assert len(d["proof_highlights"]) >= 3
        assert 3 <= len(d["interview_questions"]) <= 4
        assert len(d["receipt_citations"]) >= 5

        for m in d["key_metrics"]:
            rec_key = m["source_receipt"]
            assert rec_key in pack["receipts"]
            assert m["source_sha256"] == pack["receipts"][rec_key]["sha256"]
            assert m["verified"] is True

        for q in d["interview_questions"]:
            assert q["question"].endswith("?")
            assert len(q["what_to_listen_for"]) > 15
            assert len(q["evidence_pointer"]) > 5


def test_canonical_sha256_signing_and_tamper_detection() -> None:
    pack = build_hiring_proof_pack(REPO_ROOT)
    assert verify_hiring_proof_pack(pack) is True

    # Recompute manually to confirm canonical formula
    clean = {k: v for k, v in pack.items() if k != "receipt_sha256"}
    assert pack["receipt_sha256"] == canonical_sha256(clean)

    # Tamper headline
    tampered = copy.deepcopy(pack)
    tampered["dossiers"][0]["headline"] = "Edited headline"
    assert verify_hiring_proof_pack(tampered) is False

    # Tamper receipt_sha256
    tampered_sig = copy.deepcopy(pack)
    tampered_sig["receipt_sha256"] = "0" * 64
    assert verify_hiring_proof_pack(tampered_sig) is False


def test_export_and_cli_roundtrip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    direct_json = tmp_path / "direct_pack.json"
    direct_md = tmp_path / "DIRECT_PACK.md"
    direct_pack = export_hiring_proof_pack(REPO_ROOT, json_path=direct_json, md_path=direct_md)
    assert verify_hiring_proof_pack(direct_pack) is True
    assert direct_md.read_text(encoding="utf-8") == render_hiring_proof_pack_markdown(direct_pack)

    json_out = tmp_path / "hiring_proof_pack.json"
    md_out = tmp_path / "HIRING_PROOF_PACK.md"

    rc = main(["--export", "--json-out", str(json_out), "--md-out", str(md_out)])
    assert rc == 0
    assert json_out.exists()
    assert md_out.exists()

    exported = json.loads(json_out.read_text(encoding="utf-8"))
    assert verify_hiring_proof_pack(exported) is True
    assert load_or_build_hiring_proof_pack(json_out)["receipt_sha256"] == exported["receipt_sha256"]

    md_text = md_out.read_text(encoding="utf-8")
    assert exported["receipt_sha256"] in md_text
    for d in exported["dossiers"]:
        assert d["role_title"] in md_text
    for _, rel_path, _ in RECEIPT_SPECS:
        assert rel_path in md_text
    for word in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(word)}\b", md_text.lower()), f"Banned cliché in Markdown: {word}"

    # Verify CLI --verify-receipt succeeds
    assert main(["--verify-receipt", str(json_out)]) == 0
    out = capsys.readouterr().out
    assert "VERIFIED" in out

    # Tamper exported JSON and confirm CLI --verify-receipt fails with exit 1
    exported["summary"]["dossiers_total"] = 99
    json_out.write_text(json.dumps(exported, indent=2), encoding="utf-8")
    assert main(["--verify-receipt", str(json_out)]) == 1

    # Missing file returns exit 1
    assert main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1


def test_briefings_html_rendering_controls_print_and_guardrails() -> None:
    pack = build_hiring_proof_pack(REPO_ROOT)
    html_out = build_briefings_html(page_shell, pack=pack)

    # All 5 persona tabs rendered
    for d in pack["dossiers"]:
        assert f'data-role="{d["role_id"]}"' in html_out
        assert d["role_title"] in html_out

    # All 6 receipt paths + overall pack sha present
    for _, rel_path, _ in RECEIPT_SPECS:
        assert rel_path in html_out
    assert pack["receipt_sha256"] in html_out

    # Required interactive & print controls
    for marker in (
        "@media print",
        ".sd-bar, .sd-close, .brf-no-print",
        'id="brf-copy-md"',
        'id="brf-dl-md"',
        'id="brf-copy-json"',
        'id="brf-dl-json"',
        'id="brf-print"',
        "window.print()",
        "HIRING_PROOF_PACK.md",
        "hiring_proof_pack.json",
        'fetch("runtime-mode.json")',
        'fetch("/api/briefings/pack")',
        "background:var(--rust); border-color:var(--rust); color:var(--on-rust);",
    ):
        assert marker in html_out, f"Missing expected HTML marker: {marker}"

    # Zero external CDN assets & zero banned clichés in visible HTML text
    parser = _VisibleTextAndAssets()
    parser.feed(html_out)
    assert parser.external_assets == [], f"External assets found: {parser.external_assets}"
    visible_lower = " ".join(parser.text_parts).lower()
    for word in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(word)}\b", visible_lower), f"Banned cliché in HTML: {word}"
