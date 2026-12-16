"""Tests for the Live Telemetry Command Center engine and interactive page."""
from __future__ import annotations

import copy
import json
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_site import page_shell
from command_center_page import build_command_center_html

from ai_jobs.command_center import (
    CONTRACT_VERSION,
    RECEIPT_REGISTRY,
    STACK_LAYERS,
    build_command_center_snapshot,
    load_or_build_snapshot,
    verify_command_center_snapshot,
    verify_single_receipt,
    write_command_center_snapshot,
)
from ai_jobs.command_center import (
    main as command_center_main,
)

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)

EXPECTED_15_PATHS = {
    "PROOF_PASSPORT.json",
    "reports/COMPLIANCE_PACK.json",
    "experiments/results/gameday_report.json",
    "experiments/results/war_room_receipt.json",
    "experiments/results/redteam_report.json",
    "experiments/results/arena_report.json",
    "experiments/results/design_studio_receipt.json",
    "experiments/results/agent_debugger_receipt.json",
    "experiments/results/roofline_receipt.json",
    "experiments/results/rollout_ledger.json",
    "experiments/results/posttrain_receipt.json",
    "experiments/results/rag_lab_receipt.json",
    "experiments/results/voice_lab_receipt.json",
    "experiments/results/cluster_lab_receipt.json",
    "experiments/results/memory_lab_receipt.json",
    "experiments/results/finops_receipt.json",
    "experiments/results/data_curation_receipt.json",
    "experiments/results/edge_quant_receipt.json",
    "experiments/results/ann_index_receipt.json",
    "experiments/results/specdecode_receipt.json",
    "experiments/results/multiregion_receipt.json",
    "experiments/results/toolbench_receipt.json",
    "experiments/results/kernel_fusion_receipt.json",
    "experiments/results/privacy_guardrails_receipt.json",
    "experiments/results/eval_flywheel_receipt.json",
    "experiments/results/moe_routing_receipt.json",
    "experiments/results/testtime_scaling_receipt.json",
    "experiments/results/multimodal_vlm_receipt.json",
    "experiments/results/interview_sim_receipt.json",
    "reports/hiring_proof_pack.json",
    "experiments/runs/local_control_plane_receipt.json",
}


class _HtmlInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self.visible_chunks: list[str] = []
        self.external_assets: list[str] = []
        self.local_html_links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag in ("script", "style"):
            self._skip_depth += 1
        if tag in ("link", "script", "img"):
            for key in ("href", "src"):
                val = attr_map.get(key) or ""
                if val.startswith(("http://", "https://", "//")):
                    self.external_assets.append(f"{tag}[{key}]={val}")
        if tag == "a":
            href = attr_map.get("href") or ""
            if href and not href.startswith(("http://", "https://", "#", "mailto:")):
                target = href.split("#", 1)[0].split("?", 1)[0]
                if target.endswith(".html"):
                    self.local_html_links.append(target)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.visible_chunks.append(data)


def _copy_all_receipts_to(dest_root: Path) -> None:
    for spec in RECEIPT_REGISTRY:
        src = REPO_ROOT / spec["rel_path"]
        dst = dest_root / spec["rel_path"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def test_registry_covers_all_15_required_receipts() -> None:
    assert len(RECEIPT_REGISTRY) == 31
    assert len(STACK_LAYERS) == 5
    registered_paths = {spec["rel_path"] for spec in RECEIPT_REGISTRY}
    assert registered_paths == EXPECTED_15_PATHS
    for spec in RECEIPT_REGISTRY:
        assert (REPO_ROOT / spec["rel_path"]).is_file(), f"Missing receipt: {spec['rel_path']}"


def test_build_and_verify_snapshot_passes_all_15_deterministically() -> None:
    snap1 = build_command_center_snapshot(root=REPO_ROOT)
    snap2 = build_command_center_snapshot(root=REPO_ROOT)

    assert snap1["contract"] == CONTRACT_VERSION
    assert snap1["receipt_sha256"] == snap2["receipt_sha256"]
    assert snap1["merkle_root"] == snap2["merkle_root"]
    assert snap1["attestation"]["payload_sha256"] == snap2["attestation"]["payload_sha256"]
    assert snap1["attestation"]["leaf_count"] == 31

    summary = snap1["payload"]["summary"]
    assert summary["receipts_total"] == 31
    assert summary["receipts_verified"] == 31
    assert summary["receipts_degraded"] == 0
    assert summary["receipts_missing"] == 0
    assert summary["layers_total"] == 5
    assert summary["layers_healthy"] == 5
    assert summary["all_verified"] is True
    assert summary["overall_status"] == "HEALTHY"

    check = verify_command_center_snapshot(snap1)
    assert check["verified"] is True
    assert check["errors"] == []
    assert check["receipt_sha256_valid"] is True
    assert check["payload_sha256_valid"] is True
    assert check["merkle_root_valid"] is True
    assert check["all_receipts_verified"] is True
    assert check["receipts_verified"] == 31
    assert check["receipts_total"] == 31


@pytest.mark.parametrize("spec", RECEIPT_REGISTRY, ids=[s["id"] for s in RECEIPT_REGISTRY])
def test_tampering_any_of_15_receipts_on_disk_flips_verification_to_fail(
    tmp_path: Path,
    spec: dict[str, str],
) -> None:
    _copy_all_receipts_to(tmp_path)
    target = tmp_path / spec["rel_path"]
    data = json.loads(target.read_text(encoding="utf-8"))

    # Mutate signed payload content without re-signing
    if spec["scheme"] == "proof_passport":
        data["claims"]["labs_verified"] = 0
    elif spec["scheme"] == "compliance_pack":
        data["payload"]["controls"][0]["status"] = "FAIL"
    else:
        data["tampered_field"] = "injected_by_test"

    target.write_text(json.dumps(data, indent=2), encoding="utf-8")

    single = verify_single_receipt(spec, root=tmp_path)
    assert single["exists"] is True
    assert single["signature_verified"] is False
    assert single["verified"] is False
    assert single["status"] == "DEGRADED"
    assert single["errors"], "Expected non-empty signature errors on tampered receipt"

    snap = build_command_center_snapshot(root=tmp_path)
    assert snap["payload"]["summary"]["receipts_verified"] == 30
    assert snap["payload"]["summary"]["all_verified"] is False
    assert snap["payload"]["summary"]["overall_status"] == "DEGRADED"

    # Snapshot verification must also FAIL because one receipt is unverified
    check = verify_command_center_snapshot(snap)
    assert check["verified"] is False
    assert check["all_receipts_verified"] is False
    assert any(err.startswith(f"unverified_receipt:{spec['id']}") for err in check["errors"])


def test_missing_and_malformed_receipts_handled_cleanly(tmp_path: Path) -> None:
    _copy_all_receipts_to(tmp_path)

    # Delete one receipt and corrupt another
    missing_spec = RECEIPT_REGISTRY[0]
    corrupt_spec = RECEIPT_REGISTRY[1]
    (tmp_path / missing_spec["rel_path"]).unlink()
    (tmp_path / corrupt_spec["rel_path"]).write_text("{not valid json", encoding="utf-8")

    res_missing = verify_single_receipt(missing_spec, root=tmp_path)
    assert res_missing["exists"] is False
    assert res_missing["verified"] is False
    assert res_missing["status"] == "MISSING"

    res_corrupt = verify_single_receipt(corrupt_spec, root=tmp_path)
    assert res_corrupt["exists"] is True
    assert res_corrupt["verified"] is False
    assert res_corrupt["status"] == "DEGRADED"
    assert any(e.startswith("invalid_json:") for e in res_corrupt["errors"])

    snap = build_command_center_snapshot(root=tmp_path)
    assert snap["payload"]["summary"]["receipts_missing"] == 1
    assert snap["payload"]["summary"]["receipts_degraded"] == 1
    assert snap["payload"]["summary"]["receipts_verified"] == 29
    assert verify_command_center_snapshot(snap)["verified"] is False


def test_snapshot_envelope_and_merkle_tamper_detection() -> None:
    valid = build_command_center_snapshot(root=REPO_ROOT)

    # 1. Mutate receipt_sha256
    bad_sig = copy.deepcopy(valid)
    bad_sig["receipt_sha256"] = "0" * 64
    res_sig = verify_command_center_snapshot(bad_sig)
    assert res_sig["verified"] is False
    assert res_sig["receipt_sha256_valid"] is False
    assert "receipt_sha256_mismatch" in res_sig["errors"]

    # 2. Mutate merkle_root
    bad_merkle = copy.deepcopy(valid)
    bad_merkle["merkle_root"] = "f" * 64
    res_merkle = verify_command_center_snapshot(bad_merkle)
    assert res_merkle["verified"] is False
    assert res_merkle["merkle_root_valid"] is False
    assert "merkle_root_mismatch" in res_merkle["errors"]

    # 3. Mutate a nested receipt field inside payload
    bad_payload = copy.deepcopy(valid)
    bad_payload["payload"]["receipts"][0]["headline_metric"] = "tampered metric"
    res_payload = verify_command_center_snapshot(bad_payload)
    assert res_payload["verified"] is False
    assert res_payload["payload_sha256_valid"] is False
    assert res_payload["merkle_root_valid"] is False
    assert res_payload["receipt_sha256_valid"] is False

    # 4. Non-dict input
    assert verify_command_center_snapshot("not-a-dict")["verified"] is False  # type: ignore[arg-type]


def test_write_load_and_cli_roundtrip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out_path = tmp_path / "command_center_snapshot.json"
    written = write_command_center_snapshot(root=REPO_ROOT, output_path=out_path)
    assert out_path.is_file()
    assert verify_command_center_snapshot(written)["verified"] is True

    loaded = load_or_build_snapshot(root=REPO_ROOT, snapshot_path=out_path)
    assert loaded["receipt_sha256"] == written["receipt_sha256"]

    # CLI build & verify PASS
    cli_out = tmp_path / "cli_snapshot.json"
    assert command_center_main(["--root", str(REPO_ROOT), "--out", str(cli_out)]) == 0
    assert cli_out.is_file()
    capsys.readouterr()
    assert command_center_main(["--verify", str(cli_out), "--json"]) == 0
    verify_out = json.loads(capsys.readouterr().out)
    assert verify_out["verified"] is True
    assert verify_out["receipts_verified"] == 31

    # CLI verify FAIL on tampered snapshot
    tampered = json.loads(cli_out.read_text(encoding="utf-8"))
    tampered["payload"]["receipts"][0]["status"] = "DEGRADED"
    tampered_path = tmp_path / "tampered_snapshot.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert command_center_main(["--verify", str(tampered_path), "--json"]) == 1

    # CLI verify FAIL on missing file and malformed JSON
    assert command_center_main(["--verify", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken", encoding="utf-8")
    assert command_center_main(["--verify", str(bad_json)]) == 1


def test_command_center_html_hygiene_svg_and_dual_mode() -> None:
    snap = build_command_center_snapshot(root=REPO_ROOT)
    html_out = build_command_center_html(page_shell, snapshot=snap)

    # Interactive Sense-to-Silicon SVG and all 15 receipt nodes
    assert 'id="cc-system-map"' in html_out
    for spec in RECEIPT_REGISTRY:
        assert f'data-receipt-id="{spec["id"]}"' in html_out
        assert spec["rel_path"] in html_out
    for layer in STACK_LAYERS:
        assert f'data-layer-id="{layer["id"]}"' in html_out

    # Merkle root, envelope hash, and dual-mode runtime-mode.json gating
    assert snap["merkle_root"] in html_out
    assert snap["receipt_sha256"] in html_out
    assert "runtime-mode.json" in html_out
    assert "/api/command-center/snapshot" in html_out
    assert "live_python_backend" in html_out

    # HTML hygiene: zero CDN assets, zero banned cliches, all local links exist
    inspector = _HtmlInspector()
    inspector.feed(html_out)

    assert inspector.external_assets == [], f"External CDN assets found: {inspector.external_assets}"

    visible_text = " ".join(inspector.visible_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert cliche not in visible_text, f"Banned cliche found in visible text: {cliche}"

    site_dir = REPO_ROOT / "site"
    assert inspector.local_html_links, "Expected local subsystem HTML links"
    for target in set(inspector.local_html_links):
        assert (site_dir / target).is_file(), f"Broken local HTML link: {target}"
    assert 'pillRect.setAttribute("fill"' in html_out


def test_type_corrupted_domain_fields_mark_degraded_without_crash(tmp_path: Path) -> None:
    _copy_all_receipts_to(tmp_path)
    corruptions = [
        ("roofline_receipt", ("invariants_passed", "NOT_A_NUMBER")),
        ("gameday_report", ("avg_mttm_ms", "NOT_A_NUMBER")),
        ("proof_passport", ("claims", "labs_verified", "NOT_A_NUMBER")),
        ("compliance_pack", ("payload", "summary", "controls_passed", "NOT_A_NUMBER")),
    ]
    specs_by_id = {s["id"]: s for s in RECEIPT_REGISTRY}
    for rid, mutation in corruptions:
        spec = specs_by_id[rid]
        p = tmp_path / spec["rel_path"]
        data = json.loads(p.read_text(encoding="utf-8"))
        cursor = data
        for key in mutation[:-2]:
            cursor = cursor[key]
        cursor[mutation[-2]] = mutation[-1]
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")

        res = verify_single_receipt(spec, root=tmp_path)
        assert res["verified"] is False
        assert res["domain_passed"] is False
        assert res["status"] == "DEGRADED"
        assert res["headline_metric"] == "malformed domain metrics"

    snap = build_command_center_snapshot(root=tmp_path)
    assert snap["payload"]["summary"]["receipts_verified"] == 27
    assert snap["payload"]["summary"]["overall_status"] == "DEGRADED"


def test_snapshot_duplicate_receipt_ids_rejected() -> None:
    from ai_jobs.command_center import canonical_sha256, compute_merkle_root

    snap = copy.deepcopy(build_command_center_snapshot(root=REPO_ROOT))
    # Replace receipt[1] with a duplicate of receipt[0] and re-sign all hashes
    snap["payload"]["receipts"][1] = copy.deepcopy(snap["payload"]["receipts"][0])
    payload_sha = canonical_sha256(snap["payload"])
    merkle = compute_merkle_root([canonical_sha256(r) for r in snap["payload"]["receipts"]])
    snap["merkle_root"] = merkle
    snap["attestation"]["payload_sha256"] = payload_sha
    snap["attestation"]["merkle_root"] = merkle
    snap.pop("receipt_sha256", None)
    snap["receipt_sha256"] = canonical_sha256(snap)

    check = verify_command_center_snapshot(snap)
    assert check["verified"] is False
    assert "receipt_ids_mismatch" in check["errors"]

