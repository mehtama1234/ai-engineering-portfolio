"""Pure-stdlib tests for Visual Screenshot Kit & Community Benchmark PR Pipeline.

Requires neither `pyyaml` nor `playwright` in the active pytest interpreter.
When Playwright is available (either in `sys.executable` or `/opt/pyenv/shims/python3`),
also runs a real end-to-end capture into `tmp_path` and verifies all 4 flagship PNGs.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from scripts import visual_snapshots as vs

ISSUE_TEMPLATE = REPO_ROOT / ".github" / "ISSUE_TEMPLATE" / "benchmark-submission.yml"
PR_TEMPLATE = REPO_ROOT / ".github" / "PULL_REQUEST_TEMPLATE" / "benchmark_receipt.md"
WORKFLOW_FILE = REPO_ROOT / ".github" / "workflows" / "community-benchmark-pr.yml"
VISUAL_SCRIPT = REPO_ROOT / "scripts" / "visual_snapshots.py"
THIS_TEST_FILE = Path(__file__).resolve()


def _make_synthetic_png(width: int, height: int) -> bytes:
    """Build a minimal valid RGBA PNG byte stream using pure stdlib."""

    def _chunk(chunk_type: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(chunk_type + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + chunk_type + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    # 1 filter byte + 4 bytes/pixel per scanline, all zeros (transparent black)
    raw_scanlines = b"".join(b"\x00" + b"\x00" * (width * 4) for _ in range(height))
    idat = zlib.compress(raw_scanlines)
    return vs.PNG_SIGNATURE + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def _write_valid_fixture(out_dir: Path, width: int = 1280, height: int = 800) -> dict[str, Any]:
    """Populate `out_dir` with 4 valid synthetic PNGs and a signed manifest.json."""
    out_dir.mkdir(parents=True, exist_ok=True)
    snapshots: list[dict[str, Any]] = []
    # Use small valid synthetic PNGs with declared IHDR dimensions for fast unit tests
    for slug, page_name in vs.FLAGSHIP_PAGES:
        filename = f"{slug}.png"
        png_bytes = _make_synthetic_png(width, height)
        (out_dir / filename).write_bytes(png_bytes)
        snapshots.append(
            {
                "slug": slug,
                "page": page_name,
                "filename": filename,
                "width": width,
                "height": height,
                "bytes": len(png_bytes),
                "sha256": hashlib.sha256(png_bytes).hexdigest(),
                "console_errors": 0,
                "external_requests": 0,
                "http_errors": 0,
            }
        )
    manifest: dict[str, Any] = {
        "schema_version": vs.SCHEMA_VERSION,
        "contract": vs.CONTRACT_ID,
        "viewport": {"width": width, "height": height},
        "theme": "light",
        "full_page": False,
        "snapshots": snapshots,
    }
    manifest["manifest_sha256"] = vs.sign_manifest(manifest)
    (out_dir / vs.MANIFEST_FILENAME).write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def _find_playwright_python() -> str | None:
    """Locate a Python interpreter that can import `playwright.sync_api`."""
    candidates = [sys.executable, "/opt/pyenv/shims/python3", "/usr/bin/python3"]
    seen: set[str] = set()
    for exe in candidates:
        if not exe or exe in seen or not Path(exe).exists():
            continue
        seen.add(exe)
        res = subprocess.run(
            [exe, "-c", "import playwright.sync_api"],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            return exe
    return None


# ---------------------------------------------------------------------------
# 1. PNG IHDR Parsing & Viewport Parsing (Pure Stdlib)
# ---------------------------------------------------------------------------


def test_visual_snapshots_does_not_eagerly_import_playwright() -> None:
    res = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; sys.path.insert(0, 'scripts'); "
                "import visual_snapshots; "
                "assert 'playwright' not in sys.modules; "
                "assert 'playwright.sync_api' not in sys.modules"
            ),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr


def test_read_png_dimensions_valid_synthetic_png() -> None:
    png_bytes = _make_synthetic_png(64, 48)
    assert vs.read_png_dimensions(png_bytes) == (64, 48)


@pytest.mark.parametrize(
    "bad_bytes",
    [
        b"",
        b"short",
        b"NOTAPNG!" + b"\x00" * 20,
        vs.PNG_SIGNATURE + b"\x00\x00\x00\x0dXXXX" + struct.pack(">II", 10, 10),
        vs.PNG_SIGNATURE + b"\x00\x00\x00\x0dIHDR" + struct.pack(">II", 0, 10),
        vs.PNG_SIGNATURE + b"\x00\x00\x00\x0dIHDR" + struct.pack(">II", 10, 0),
    ],
)
def test_read_png_dimensions_rejects_corrupt_inputs(bad_bytes: bytes) -> None:
    with pytest.raises(ValueError):
        vs.read_png_dimensions(bad_bytes)


def test_parse_viewport_valid_and_invalid() -> None:
    assert vs.parse_viewport("1280x800") == (1280, 800)
    assert vs.parse_viewport("390X844") == (390, 844)
    for bad in ("1280", "0x800", "-10x800", "abcxdef", "1280x"):
        with pytest.raises(ValueError):
            vs.parse_viewport(bad)


# ---------------------------------------------------------------------------
# 2. Manifest Verification & --verify-only CLI
# ---------------------------------------------------------------------------


def test_verify_snapshots_passes_on_valid_fixture(tmp_path: Path) -> None:
    _write_valid_fixture(tmp_path, width=32, height=20)
    ok, errors = vs.verify_snapshots(tmp_path)
    assert ok is True
    assert errors == []
    assert vs.main(["--out-dir", str(tmp_path), "--verify-only"]) == 0


def test_verify_snapshots_fails_on_missing_manifest(tmp_path: Path) -> None:
    ok, errors = vs.verify_snapshots(tmp_path)
    assert ok is False
    assert any("Manifest not found" in e for e in errors)
    assert vs.main(["--out-dir", str(tmp_path), "--verify-only"]) == 1


def test_verify_snapshots_fails_on_tampered_png_bytes(tmp_path: Path) -> None:
    _write_valid_fixture(tmp_path, width=32, height=20)
    png_path = tmp_path / "index.png"
    raw = bytearray(png_path.read_bytes())
    raw[-1] ^= 0xFF
    png_path.write_bytes(bytes(raw))

    ok, errors = vs.verify_snapshots(tmp_path)
    assert ok is False
    assert any("SHA-256 mismatch" in e for e in errors)
    assert vs.main(["--out-dir", str(tmp_path), "--verify-only"]) == 1


def test_verify_snapshots_fails_on_missing_png_file(tmp_path: Path) -> None:
    _write_valid_fixture(tmp_path, width=32, height=20)
    (tmp_path / "roofline.png").unlink()

    ok, errors = vs.verify_snapshots(tmp_path)
    assert ok is False
    assert any("Missing screenshot PNG" in e for e in errors)
    assert vs.main(["--out-dir", str(tmp_path), "--verify-only"]) == 1


def test_verify_snapshots_fails_on_wrong_ihdr_dimensions(tmp_path: Path) -> None:
    manifest = _write_valid_fixture(tmp_path, width=32, height=20)
    # Re-sign manifest with mismatched dimensions while keeping valid PNG bytes/sha
    manifest["snapshots"][0]["width"] = 64
    manifest["snapshots"][0]["height"] = 40
    manifest["manifest_sha256"] = vs.sign_manifest(manifest)
    (tmp_path / vs.MANIFEST_FILENAME).write_text(json.dumps(manifest), encoding="utf-8")

    ok, errors = vs.verify_snapshots(tmp_path)
    assert ok is False
    assert any("dimension mismatch" in e for e in errors)


def test_verify_snapshots_fails_on_tampered_manifest_sha(tmp_path: Path) -> None:
    manifest = _write_valid_fixture(tmp_path, width=32, height=20)
    manifest["manifest_sha256"] = "0" * 64
    (tmp_path / vs.MANIFEST_FILENAME).write_text(json.dumps(manifest), encoding="utf-8")

    ok, errors = vs.verify_snapshots(tmp_path)
    assert ok is False
    assert any("Manifest SHA-256 mismatch" in e for e in errors)


def test_verify_snapshots_fails_on_missing_required_flagship_page(tmp_path: Path) -> None:
    manifest = _write_valid_fixture(tmp_path, width=32, height=20)
    manifest["snapshots"] = manifest["snapshots"][:-1]
    manifest["manifest_sha256"] = vs.sign_manifest(manifest)
    (tmp_path / vs.MANIFEST_FILENAME).write_text(json.dumps(manifest), encoding="utf-8")

    ok, errors = vs.verify_snapshots(tmp_path)
    assert ok is False
    assert any("Missing required flagship pages" in e for e in errors)


def test_verify_snapshots_fails_on_path_traversal_filename(tmp_path: Path) -> None:
    manifest = _write_valid_fixture(tmp_path, width=32, height=20)
    manifest["snapshots"][0]["filename"] = "../escape.png"
    manifest["manifest_sha256"] = vs.sign_manifest(manifest)
    (tmp_path / vs.MANIFEST_FILENAME).write_text(json.dumps(manifest), encoding="utf-8")

    ok, errors = vs.verify_snapshots(tmp_path)
    assert ok is False
    assert any("invalid filename" in e for e in errors)


def test_sign_manifest_is_canonical_and_timestamp_free(tmp_path: Path) -> None:
    manifest = _write_valid_fixture(tmp_path, width=16, height=16)
    sha1 = vs.sign_manifest(manifest)
    manifest_with_ts = dict(manifest, generated_at="2099-01-01T00:00:00Z")
    sha2 = vs.sign_manifest(manifest_with_ts)
    assert sha1 == sha2 == manifest["manifest_sha256"]


# ---------------------------------------------------------------------------
# 3. Real End-to-End Playwright Capture Test (when Playwright is installed)
# ---------------------------------------------------------------------------


def test_real_playwright_capture_end_to_end(tmp_path: Path) -> None:
    pw_python = _find_playwright_python()
    site_dir = REPO_ROOT / "site"
    if pw_python is None:
        pytest.skip("Playwright not installed in available Python interpreters")
    if not all((site_dir / page).is_file() for _, page in vs.FLAGSHIP_PAGES):
        pytest.skip("Built site/ flagship HTML pages not present")

    out_dir = tmp_path / "screenshots"
    res = subprocess.run(
        [
            pw_python,
            str(VISUAL_SCRIPT),
            "--site-dir",
            str(site_dir),
            "--out-dir",
            str(out_dir),
            "--viewport",
            "1280x800",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert res.returncode == 0, f"Capture failed:\nSTDOUT: {res.stdout}\nSTDERR: {res.stderr}"
    assert "Visual Snapshots Capture PASS" in res.stdout

    ok, errors = vs.verify_snapshots(out_dir)
    assert ok is True, f"verify_snapshots failed: {errors}"
    assert vs.main(["--out-dir", str(out_dir), "--verify-only"]) == 0

    manifest = json.loads((out_dir / vs.MANIFEST_FILENAME).read_text(encoding="utf-8"))
    assert len(manifest["snapshots"]) == len(vs.FLAGSHIP_PAGES)
    for entry in manifest["snapshots"]:
        png_path = out_dir / entry["filename"]
        assert png_path.is_file()
        w, h = vs.read_png_dimensions(png_path.read_bytes())
        assert (w, h) == (1280, 800)
        assert entry["bytes"] > 1000
        assert entry["console_errors"] == 0
        assert entry["external_requests"] == 0
        assert entry["http_errors"] == 0


# ---------------------------------------------------------------------------
# 4. Community Benchmark Issue/PR Templates & GitHub Actions Workflow
# ---------------------------------------------------------------------------


def test_issue_template_structure() -> None:
    assert ISSUE_TEMPLATE.is_file(), f"Missing {ISSUE_TEMPLATE}"
    text = ISSUE_TEMPLATE.read_text(encoding="utf-8")

    # Top-level GitHub Issue Form keys
    for key in ("name:", "description:", "title:", "labels:", "body:"):
        assert re.search(rf"^{re.escape(key)}", text, re.MULTILINE), f"Missing top-level {key}"

    # Required form fields
    for field_id in (
        "id: provider",
        "id: model",
        "id: benchmark_suite",
        "id: receipt_path",
        "id: receipt_json",
        "id: reproduction_command",
        "id: hardware_environment",
        "id: attestation",
    ):
        assert field_id in text, f"Missing issue form field {field_id}"

    # Must reference all 4 empirical_bench providers and verification command
    for provider in ("openai-compat", "anthropic", "gemini", "local-control-plane"):
        assert provider in text
    assert "experiments/empirical_bench.py --verify-receipt" in text
    assert "type: checkboxes" in text
    assert "required: true" in text


def test_pr_template_structure() -> None:
    assert PR_TEMPLATE.is_file(), f"Missing {PR_TEMPLATE}"
    text = PR_TEMPLATE.read_text(encoding="utf-8")

    assert "experiments/runs/" in text
    assert "python3 experiments/empirical_bench.py --verify-receipt" in text
    assert "experiments/arena_runner.py" in text
    assert "experiments/results/arena_report.json" in text
    assert "- [ ]" in text
    assert "API keys" in text
    assert "reproducible" in text.lower() or "reproduction" in text.lower()


def test_community_benchmark_workflow_structure() -> None:
    assert WORKFLOW_FILE.is_file(), f"Missing {WORKFLOW_FILE}"
    text = WORKFLOW_FILE.read_text(encoding="utf-8")

    assert "runs-on: ubuntu-latest" in text
    assert "actions/checkout@v4" in text
    assert "actions/setup-python@v5" in text
    assert 'python-version: "3.12"' in text
    assert "permissions:" in text
    assert "contents: read" in text
    assert "pull_request:" in text
    assert "experiments/runs/**" in text
    assert "workflow_dispatch:" in text
    assert "experiments/empirical_bench.py --verify-receipt" in text
    assert "PYTHONPATH=.:src python3 experiments/arena_runner.py" in text
    assert "experiments/results/arena_report.json" in text
    assert "rejected_receipts" in text
    assert "scripts/build_site.py" in text
    assert "GITHUB_STEP_SUMMARY" in text
    assert "actions/upload-artifact@v4" in text


def test_community_receipt_verify_and_arena_ingest_pipeline(tmp_path: Path) -> None:
    """Verify the exact receipt + Arena runner pipeline used by community-benchmark-pr.yml."""
    from experiments.empirical_bench import sign_receipt

    runs_dir = tmp_path / "runs"
    runs_dir.mkdir()
    receipt = {
        "schema_version": "1.0.0",
        "benchmark": "ai-reliability-bench",
        "measurement_mode": "measured_live_http",
        "provider": "openai-compat",
        "model": "community-test-model-v1",
        "timestamp_utc": "2026-12-07T09:00:00Z",
        "probes_total": 9,
        "probes_passed": 8,
        "pass_rate": round(8 / 9, 4),
        "wilson_95_ci": [0.565, 0.98],
        "p50_latency_ms": 42.0,
        "p95_latency_ms": 88.5,
        "results": [
            {
                "id": f"F0{i}",
                "dimension": "reliability",
                "passed": i != 9,
                "http_status": 200,
                "latency_ms": 40.0 + i,
                "trace_id": f"trace-{i}",
            }
            for i in range(1, 10)
        ],
    }
    receipt = sign_receipt(receipt)
    receipt_path = runs_dir / "community_test_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")

    # 1. Verify receipt via empirical_bench.py --verify-receipt
    verify_res = subprocess.run(
        [sys.executable, str(REPO_ROOT / "experiments" / "empirical_bench.py"), "--verify-receipt", str(receipt_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert verify_res.returncode == 0, verify_res.stdout + verify_res.stderr
    assert "Receipt Verify PASS" in verify_res.stdout

    # 2. Rebuild Arena report into tmp_path and verify 0 rejected receipts
    out_report = tmp_path / "arena_report.json"
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{REPO_ROOT}:{REPO_ROOT / 'src'}"
    arena_res = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "experiments" / "arena_runner.py"),
            "--runs-dir",
            str(runs_dir),
            "--out",
            str(out_report),
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert arena_res.returncode == 0, arena_res.stdout + arena_res.stderr
    report = json.loads(out_report.read_text(encoding="utf-8"))
    assert report["summary"]["ingested_receipts"] == 1
    assert report["summary"]["rejected_receipts"] == 0


# ---------------------------------------------------------------------------
# 5. Guardrail: Zero Banned Cliches Across All Track 2 Deliverables
# ---------------------------------------------------------------------------


def test_zero_banned_cliches_in_track2_deliverables() -> None:
    banned_phrases = (
        "revolu" + "tionary",
        "paradigm " + "shift",
        "state-of-" + "the-art",
        "holi" + "stic",
        "unlo" + "cks",
        "seam" + "less",
    )
    targets = (
        VISUAL_SCRIPT,
        ISSUE_TEMPLATE,
        PR_TEMPLATE,
        WORKFLOW_FILE,
        THIS_TEST_FILE,
    )
    for path in targets:
        content = path.read_text(encoding="utf-8").lower()
        for phrase in banned_phrases:
            assert phrase not in content, f"Banned cliche '{phrase}' found in {path}"
