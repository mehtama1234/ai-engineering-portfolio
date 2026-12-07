"""Tests for Track 3: pure-stdlib PEP 427 wheel builder, release workflow, and 3-minute guided tour."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
import zipfile
from html.parser import HTMLParser
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_release_wheels as brw
import build_site
import tour_page

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


class _TourHTMLInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[tuple[str, str]] = []
        self.text_chunks: list[str] = []
        self._skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip = True
        amap = dict(attrs)
        if tag in ("a", "link") and amap.get("href"):
            self.refs.append((tag, amap["href"] or ""))
        if tag in ("script", "img", "source") and amap.get("src"):
            self.refs.append((tag, amap["src"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.text_chunks.append(data)


# ---------------------------------------------------------------------------
# 1. Pure-stdlib PEP 427 wheel builder & verifier
# ---------------------------------------------------------------------------


def test_toml_fallback_matches_stdlib_parser_for_all_packages() -> None:
    """Python 3.10 fallback TOML parser must match tomllib on all 5 pyproject.toml files."""
    for spec in brw.PACKAGE_SPECS:
        path = REPO_ROOT / spec.pyproject_rel
        raw = path.read_text(encoding="utf-8")
        parsed_primary = brw.load_pyproject(path)
        parsed_fallback = brw.parse_toml_fallback(raw)

        assert parsed_fallback["project"]["name"] == parsed_primary["project"]["name"]
        assert parsed_fallback["project"]["version"] == parsed_primary["project"]["version"]
        assert (
            parsed_fallback["project"].get("requires-python")
            == parsed_primary["project"].get("requires-python")
        )
        assert (
            parsed_fallback["project"].get("scripts", {})
            == parsed_primary["project"].get("scripts", {})
        )
        assert (
            parsed_fallback.get("tool", {}).get("setuptools", {}).get("py-modules", [])
            == parsed_primary.get("tool", {}).get("setuptools", {}).get("py-modules", [])
        )


def test_build_all_five_wheels_pep427_and_isolated_imports(tmp_path: Path) -> None:
    """Build all 5 wheels into tmp_path and verify PEP 427 structure, CHECKSUMS, isolated imports, and receipt."""
    out_dir = tmp_path / "dist"
    receipt_path = tmp_path / "release_kit_receipt.json"

    receipt = brw.build_release_kit(out_dir=out_dir, receipt_path=receipt_path)

    assert receipt["schema_version"] == "1.0.0"
    assert receipt["packages_total"] == 5
    assert receipt["wheels_built"] == 5
    assert receipt["isolated_imports_passed"] == 5
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"]
    assert receipt["invariants_total"] >= 8
    assert re.fullmatch(r"[0-9a-f]{64}", receipt["receipt_sha256"])

    # Verify all 5 wheels on disk
    built_wheels = sorted(out_dir.glob("*.whl"))
    assert len(built_wheels) == 5

    by_id = {w["package_id"]: w for w in receipt["wheels"]}
    assert set(by_id.keys()) == {
        "root",
        "gatekeeper-action",
        "agentbox-mcp-sidecar",
        "inferlens-proxy",
        "trustplane-middleware",
    }

    for wrec in receipt["wheels"]:
        wpath = out_dir / wrec["wheel_filename"]
        assert wpath.is_file()
        assert wrec["record_verified"] is True
        assert wrec["isolated_import_ok"] is True

        # Independently inspect wheel zip structure
        with zipfile.ZipFile(wpath, "r") as zf:
            names = set(zf.namelist())
            dist_info = f"{wrec['dist_name']}-{wrec['version']}.dist-info"
            assert f"{dist_info}/METADATA" in names
            assert f"{dist_info}/WHEEL" in names
            assert f"{dist_info}/RECORD" in names

            wheel_meta = zf.read(f"{dist_info}/WHEEL").decode("utf-8")
            assert "Wheel-Version: 1.0" in wheel_meta
            assert "Root-Is-Purelib: true" in wheel_meta
            assert "Tag: py3-none-any" in wheel_meta

            metadata_txt = zf.read(f"{dist_info}/METADATA").decode("utf-8")
            assert f"Name: {wrec['name']}" in metadata_txt
            assert f"Version: {wrec['version']}" in metadata_txt

            # Validate RECORD CSV rows
            rows = list(csv.reader(io.StringIO(zf.read(f"{dist_info}/RECORD").decode("utf-8"))))
            assert rows[-1] == [f"{dist_info}/RECORD", "", ""]

            if wrec["package_id"] == "root":
                assert f"{dist_info}/entry_points.txt" in names
                ep = zf.read(f"{dist_info}/entry_points.txt").decode("utf-8")
                assert "[console_scripts]" in ep
                assert "ai-portfolio = ai_jobs.cli:main" in ep
                assert "ai_jobs/__init__.py" in names
                assert "ai_jobs/cli.py" in names

        ok, errs = brw.verify_wheel_record(wpath)
        assert ok, f"RECORD verification failed for {wpath.name}: {errs}"

    # Verify CHECKSUMS.txt
    checksums_file = out_dir / "CHECKSUMS.txt"
    assert checksums_file.is_file()
    lines = checksums_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 5
    for line in lines:
        digest, fname = line.split("  ")
        assert re.fullmatch(r"[0-9a-f]{64}", digest)
        assert hashlib.sha256((out_dir / fname).read_bytes()).hexdigest() == digest

    # Verify --verify-only passes
    ok, errs = brw.verify_release_kit(receipt_path=receipt_path, out_dir=out_dir)
    assert ok, f"verify_release_kit failed: {errs}"
    assert brw.main(["--out-dir", str(out_dir), "--receipt", str(receipt_path), "--verify-only"]) == 0


def test_deterministic_rebuilds_and_tamper_detection(tmp_path: Path) -> None:
    """Consecutive wheel builds are byte-identical and tampering is caught by verify_release_kit."""
    out1 = tmp_path / "dist1"
    rec1_path = tmp_path / "rec1.json"
    out2 = tmp_path / "dist2"
    rec2_path = tmp_path / "rec2.json"

    r1 = brw.build_release_kit(out_dir=out1, receipt_path=rec1_path)
    r2 = brw.build_release_kit(out_dir=out2, receipt_path=rec2_path)

    assert r1["receipt_sha256"] == r2["receipt_sha256"]
    assert r1["checksums_sha256"] == r2["checksums_sha256"]
    assert [w["sha256"] for w in r1["wheels"]] == [w["sha256"] for w in r2["wheels"]]

    # Tamper 1: mutate receipt payload
    tampered_rec_path = tmp_path / "rec_tampered.json"
    tampered = json.loads(rec1_path.read_text(encoding="utf-8"))
    tampered["wheels_built"] = 4
    tampered_rec_path.write_text(json.dumps(tampered, indent=2), encoding="utf-8")
    ok, errs = brw.verify_release_kit(receipt_path=tampered_rec_path, out_dir=out1)
    assert not ok
    assert any("SHA-256 mismatch" in e for e in errs)

    # Tamper 2: mutate a wheel byte on disk
    first_wheel = out1 / r1["wheels"][0]["wheel_filename"]
    first_wheel.write_bytes(first_wheel.read_bytes() + b"\x00")
    ok2, errs2 = brw.verify_release_kit(receipt_path=rec1_path, out_dir=out1)
    assert not ok2
    assert any("Wheel SHA-256 mismatch" in e for e in errs2)

    # Tamper 3: mutate CHECKSUMS.txt on out2
    checksums_path = out2 / "CHECKSUMS.txt"
    checksums_path.write_text(
        checksums_path.read_text(encoding="utf-8") + "0" * 64 + "  fake.whl\n",
        encoding="utf-8",
    )
    ok3, errs3 = brw.verify_release_kit(receipt_path=rec2_path, out_dir=out2)
    assert not ok3
    assert any("CHECKSUMS.txt" in e for e in errs3)


def test_committed_release_kit_receipt_verifies() -> None:
    """The checked-in experiments/results/release_kit_receipt.json must verify cleanly."""
    receipt_path = REPO_ROOT / "experiments" / "results" / "release_kit_receipt.json"
    assert receipt_path.is_file(), "Missing experiments/results/release_kit_receipt.json"
    ok, errs = brw.verify_release_kit(receipt_path=receipt_path, out_dir=None)
    assert ok, f"Committed release_kit_receipt.json failed verification: {errs}"


# ---------------------------------------------------------------------------
# 2. GitHub Release workflow (.github/workflows/release-all.yml)
# ---------------------------------------------------------------------------


def test_release_all_workflow_structure() -> None:
    """Validate .github/workflows/release-all.yml using pure-stdlib assertions."""
    wf_path = REPO_ROOT / ".github" / "workflows" / "release-all.yml"
    assert wf_path.is_file()
    text = wf_path.read_text(encoding="utf-8")

    # Triggers & permissions
    assert "on:" in text
    assert "tags:" in text
    assert '"v*"' in text or "'v*'" in text
    assert "workflow_dispatch:" in text
    assert "permissions:" in text
    assert "contents: write" in text

    # Runner & actions
    assert "runs-on: ubuntu-latest" in text
    assert "actions/checkout@v4" in text
    assert "actions/setup-python@v5" in text
    assert 'python-version: "3.12"' in text or "python-version: '3.12'" in text

    # Build, verify, and attach artifacts
    assert "python3 scripts/build_release_wheels.py" in text
    assert "sha256sum -c CHECKSUMS.txt" in text
    assert "--verify-only" in text
    assert "dist/*.whl" in text
    assert "dist/CHECKSUMS.txt" in text
    assert "experiments/results/release_kit_receipt.json" in text
    assert "gh release create" in text or "softprops/action-gh-release" in text


# ---------------------------------------------------------------------------
# 3. Interactive 3-Minute Guided Tour (scripts/tour_page.py)
# ---------------------------------------------------------------------------


def test_build_tour_html_steps_controls_tokens_and_guardrails() -> None:
    """Validate tour_page.build_tour_html output against all functional and design guardrails."""
    html_out = tour_page.build_tour_html(build_site.page_shell)

    assert "<!doctype html>" in html_out.lower()
    assert "3-Minute Guided Tour" in html_out

    # All 5 guided tour steps & required subsystem links
    assert len(tour_page.TOUR_STEPS) == 5
    required_titles = [
        "Live Telemetry Command Center",
        "6-Hop Control Plane &amp; Chaos Game-Day",
        "P1 Incident War-Room",
        "GPU Roofline &amp; Cluster Physics",
        "Cryptographic Skill Passport &amp; Compliance Pack",
    ]
    for title in required_titles:
        assert title in html_out, f"Missing step title: {title}"

    required_links = [
        "command-center.html",
        "control-plane.html",
        "control-plane.html#gameday-console",
        "war-room.html",
        "roofline.html",
        "cluster-lab.html",
        "passport.html",
        "compliance.html",
    ]
    for href in required_links:
        assert f'href="{href}"' in html_out, f"Missing required tour link: {href}"
        base_href = href.split("#", 1)[0]
        assert (REPO_ROOT / "site" / base_href).is_file(), f"Linked target missing in site/: {base_href}"

    # Interactive progress tracker controls & safe localStorage persistence
    for marker in (
        'role="progressbar"',
        'aria-valuemax="5"',
        "0 / 5 completed",
        "Previous Step",
        "Next Step",
        "Reset Tour",
        "data-toggle-step",
        "data-step-jump",
        "tour-complete-banner",
        "window.localStorage",
        "catch (_err)",
    ):
        assert marker in html_out, f"Missing interactive tracker marker: {marker}"

    # Theme tokens from site/kit/tokens.css
    for token in ("var(--paper)", "var(--sand)", "var(--ink)", "var(--rust)", "var(--espresso)"):
        assert token in html_out, f"Missing CSS token: {token}"

    # Zero external CDN assets & zero banned cliches
    inspector = _TourHTMLInspector()
    inspector.feed(html_out)
    for tag, ref in inspector.refs:
        if ref.startswith(("http://", "https://")):
            assert tag not in ("link", "script", "img"), f"External CDN asset found: <{tag}> {ref}"

    visible_text = " ".join(inspector.text_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
            f"Banned cliche '{cliche}' found in visible tour page text"
        )


def test_corrupted_deflate_stream_reports_clean_json_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Flipping a byte mid-wheel (corrupt deflate stream) must return structured error, not zlib.error crash."""
    out_dir = tmp_path / "dist"
    receipt_path = tmp_path / "release_kit_receipt.json"
    receipt = brw.build_release_kit(out_dir=out_dir, receipt_path=receipt_path)

    target_wheel = out_dir / next(
        w["wheel_filename"] for w in receipt["wheels"] if w["package_id"] == "agentbox-mcp-sidecar"
    )
    raw = bytearray(target_wheel.read_bytes())
    raw[len(raw) // 2] ^= 0xFF
    target_wheel.write_bytes(bytes(raw))

    ok, errs = brw.verify_wheel_record(target_wheel)
    assert not ok
    assert errs

    rc = brw.main(["--out-dir", str(out_dir), "--receipt", str(receipt_path), "--verify-only", "--json"])
    assert rc == 1
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["verified"] is False
    assert payload["errors"]


def test_build_tour_html_empty_snapshot_fails_closed() -> None:
    """Empty {} snapshot must render fail-closed 0/18 and unverified instead of 18/18 / verified."""
    html_out = tour_page.build_tour_html(build_site.page_shell, snapshot={})
    assert "0/18" in html_out
    assert "unverified" in html_out
    assert "<strong>18/18</strong>" not in html_out
    assert "<strong>verified</strong>" not in html_out

