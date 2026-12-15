"""Hermetic unit and CLI tests for scripts/sync_showcase_docs.py."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import sync_showcase_docs as ssd

REPO_ROOT = Path(__file__).resolve().parent.parent


def _copy_repo_fixture(tmp_path: Path, *, include_studio_bundle: bool = True) -> Path:
    """Create a hermetic repo copy in tmp_path containing only the files sync reads."""
    files_to_copy = [
        "README.md",
        "HANDOFF.md",
        "go",
        "experiments/results/command_center_snapshot.json",
        "site/assets/search-index.json",
        "site/assets/openapi.json",
        "factory/manifest.json",
    ]
    if include_studio_bundle:
        files_to_copy.append("site/studio/data/studio-bundle.json")

    for rel in files_to_copy:
        src = REPO_ROOT / rel
        dst = tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    # Provide a deterministic mini test tree so static test counting is fast & hermetic.
    (tmp_path / "tests").mkdir(parents=True, exist_ok=True)
    (tmp_path / "tests" / "test_alpha.py").write_text(
        "def test_one():\n    assert True\n\nasync def test_two():\n    assert True\n",
        encoding="utf-8",
    )
    (tmp_path / "products" / "demo" / "tests").mkdir(parents=True, exist_ok=True)
    (tmp_path / "products" / "demo" / "tests" / "test_beta.py").write_text(
        "\n".join(f"def test_case_{i}():\n    pass\n" for i in range(12)),
        encoding="utf-8",
    )
    return tmp_path


def _inject_stale_metrics(root: Path) -> None:
    """Force known stale numbers into tmp_path copies of README.md and HANDOFF.md."""
    readme_path = root / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    readme = re.sub(
        r"\*\*\d+ standalone zero-dependency Python packages\*\*",
        "**12 standalone zero-dependency Python packages**",
        readme,
    )
    readme = re.sub(
        r"\*\*\d+ cryptographically verified SHA-256 \+ Merkle receipts\*\*",
        "**7 cryptographically verified SHA-256 + Merkle receipts**",
        readme,
    )
    readme = re.sub(
        r"Live Telemetry Command Center \(\d+/\d+ Receipts\)",
        "Live Telemetry Command Center (7/7 Receipts)",
        readme,
    )
    readme = re.sub(
        r"\d+ package test suites, \d+-receipt Command Center rollup",
        "12 package test suites, 7-receipt Command Center rollup",
        readme,
    )
    readme = re.sub(r"\d+-Receipt Command Center Rollup", "7-Receipt Command Center Rollup", readme)
    readme = re.sub(r"verifies all \d+ signed platform receipts", "verifies all 7 signed platform receipts", readme)
    readme_path.write_text(readme, encoding="utf-8")

    handoff_path = root / "HANDOFF.md"
    handoff = handoff_path.read_text(encoding="utf-8")
    handoff = re.sub(
        r"`command-center\.html`, \*\*\d+/\d+\*\* cryptographic receipts",
        "`command-center.html`, **7/7** cryptographic receipts",
        handoff,
    )
    handoff = re.sub(
        r"`api-docs\.html`, \*\*\d+\*\* operations",
        "`api-docs.html`, **19** operations",
        handoff,
    )
    handoff = re.sub(
        r"`search-index\.json`, \*\*\d+\*\* items across \*\*\d+\*\* pages",
        "`search-index.json`, **99** items across **21** pages",
        handoff,
    )
    handoff = re.sub(
        r"\d+ receipts, 10 chapters, 10 labs, \d+ packages",
        "7 receipts, 10 chapters, 10 labs, 12 packages",
        handoff,
    )
    handoff = re.sub(r"5 Agent DAGs, \d+ simulators", "5 Agent DAGs, 3 simulators", handoff)
    handoff = re.sub(
        r"the full `\d+\+` test `pytest -q` suite",
        "the full `110+` test `pytest -q` suite",
        handoff,
    )
    handoff_path.write_text(handoff, encoding="utf-8")


def test_collect_live_metrics_reads_real_repo_artifacts() -> None:
    metrics = ssd.collect_live_metrics(REPO_ROOT)

    assert metrics["receipts_verified"] > 0
    assert metrics["receipts_total"] >= metrics["receipts_verified"]
    assert metrics["layers_total"] > 0
    assert isinstance(metrics["merkle_root"], str) and len(metrics["merkle_root"]) >= 32
    assert metrics["search_pages"] > 0
    assert metrics["search_items"] >= metrics["search_pages"]
    assert metrics["openapi_operations"] > 0
    assert metrics["packages_count"] > 0
    assert metrics["go_stages"] > 0
    assert metrics["simulators_count"] is not None and metrics["simulators_count"] > 0
    assert metrics["test_count"] >= 570
    assert metrics["pytest_floor"] >= 570
    assert metrics["test_count_source"] == "pytest_collect"
    assert metrics["pytest_floor"] == (metrics["test_count"] // 10) * 10


def test_collect_live_metrics_pytest_count_override_and_optional_bundle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixture = _copy_repo_fixture(tmp_path, include_studio_bundle=False)
    # Add a parametrized test to verify pytest --collect-only expands parametrized cases
    (fixture / "tests" / "test_param.py").write_text(
        "import pytest\n\n@pytest.mark.parametrize('x', [1, 2, 3, 4])\ndef test_param(x):\n    assert x > 0\n",
        encoding="utf-8",
    )

    collected_metrics = ssd.collect_live_metrics(fixture)
    assert collected_metrics["test_count_source"] == "pytest_collect"
    # 2 in test_alpha + 4 parametrized in test_param + 12 in test_beta = 18
    assert collected_metrics["test_count"] == 18
    assert collected_metrics["pytest_floor"] == 10
    assert collected_metrics["simulators_count"] is None

    # Static fallback when pytest collection is unavailable
    monkeypatch.setattr(ssd, "_count_pytest_collected_tests", lambda _root: None)
    static_metrics = ssd.collect_live_metrics(fixture)
    assert static_metrics["test_count_source"] == "static"
    assert static_metrics["test_count"] == 15
    assert static_metrics["pytest_floor"] == 10

    override_metrics = ssd.collect_live_metrics(fixture, pytest_count=587)
    assert override_metrics["test_count"] == 587
    assert override_metrics["test_count_source"] == "override"
    assert override_metrics["pytest_floor"] == 580


def test_cli_verify_only_detects_drift_and_apply_is_idempotent(tmp_path: Path) -> None:
    fixture = _copy_repo_fixture(tmp_path)
    _inject_stale_metrics(fixture)

    # 1. --verify-only must detect drift and exit 1
    verify_stale = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "sync_showcase_docs.py"),
            "--verify-only",
            "--json",
            "--root",
            str(fixture),
            "--pytest-count",
            "574",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert verify_stale.returncode == 1
    stale_payload = json.loads(verify_stale.stdout)
    assert stale_payload["in_sync"] is False
    assert stale_payload["drifted_files"] == ["README.md", "HANDOFF.md"]
    assert stale_payload["diffs"]["README.md"]
    assert stale_payload["diffs"]["HANDOFF.md"]

    # 2. --apply updates drifted copies and exits 0
    apply_first = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "sync_showcase_docs.py"),
            "--apply",
            "--json",
            "--root",
            str(fixture),
            "--pytest-count",
            "574",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert apply_first.returncode == 0
    first_payload = json.loads(apply_first.stdout)
    assert first_payload["in_sync"] is True
    assert first_payload["updated_files"] == ["README.md", "HANDOFF.md"]

    synced_readme = (fixture / "README.md").read_text(encoding="utf-8")
    synced_handoff = (fixture / "HANDOFF.md").read_text(encoding="utf-8")
    metrics = first_payload["metrics"]
    assert f"({metrics['receipts_verified']}/{metrics['receipts_total']} Receipts)" in synced_readme
    assert f"**{metrics['openapi_operations']}** operations" in synced_handoff
    assert f"**{metrics['search_items']}** items across **{metrics['search_pages']}** pages" in synced_handoff
    assert f"5 Agent DAGs, {metrics['simulators_count']} simulators" in synced_handoff
    assert "the full `570+` test `pytest -q` suite" in synced_handoff

    # 3. Subsequent --verify-only must exit 0 with zero drift
    verify_clean = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "sync_showcase_docs.py"),
            "--verify-only",
            "--json",
            "--root",
            str(fixture),
            "--pytest-count",
            "574",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert verify_clean.returncode == 0
    clean_payload = json.loads(verify_clean.stdout)
    assert clean_payload["in_sync"] is True
    assert clean_payload["drifted_files"] == []

    # 4. Second --apply is a no-op (idempotent)
    apply_second = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "sync_showcase_docs.py"),
            "--apply",
            "--json",
            "--root",
            str(fixture),
            "--pytest-count",
            "574",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert apply_second.returncode == 0
    second_payload = json.loads(apply_second.stdout)
    assert second_payload["updated_files"] == []
    assert (fixture / "README.md").read_text(encoding="utf-8") == synced_readme
    assert (fixture / "HANDOFF.md").read_text(encoding="utf-8") == synced_handoff


def test_synced_readme_preserves_required_anchors_and_has_zero_banned_cliches(tmp_path: Path) -> None:
    fixture = _copy_repo_fixture(tmp_path)
    _inject_stale_metrics(fixture)

    report = ssd.sync_docs(fixture, apply=True, pytest_count=580)
    assert report["in_sync"] is True

    readme_text = (fixture / "README.md").read_text(encoding="utf-8")
    handoff_text = (fixture / "HANDOFF.md").read_text(encoding="utf-8")

    for anchor in ssd.REQUIRED_README_ANCHORS:
        assert anchor in readme_text, f"Missing required README anchor after sync: {anchor}"

    # Verify zero banned cliches introduced in README.md or sync script output
    lower_readme = readme_text.lower()
    for cliche in ssd.BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", lower_readme), (
            f"Banned cliche '{cliche}' found in synced README.md"
        )

    # Check HANDOFF.md lines outside the explicit guardrail list line
    handoff_non_guardrail = "\n".join(
        line for line in handoff_text.splitlines() if "Zero banned clichés" not in line
    ).lower()
    for cliche in ssd.BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", handoff_non_guardrail), (
            f"Banned cliche '{cliche}' found in synced HANDOFF.md"
        )


def test_sync_fails_loudly_on_missing_metric_or_structural_anchors(tmp_path: Path) -> None:
    fixture = _copy_repo_fixture(tmp_path)
    metrics = ssd.collect_live_metrics(fixture)

    # Missing structural anchor in README.md
    broken_readme = (fixture / "README.md").read_text(encoding="utf-8").replace("<picture>", "<div>")
    with pytest.raises(ssd.SyncAnchorError, match="<picture>"):
        ssd.sync_readme_text(broken_readme, metrics)

    # Missing metric anchor in README.md
    broken_metric_readme = re.sub(
        r"Live Telemetry Command Center \(\d+/\d+ Receipts\)",
        "Live Telemetry Command Center",
        (fixture / "README.md").read_text(encoding="utf-8"),
    )
    with pytest.raises(ssd.SyncAnchorError, match="Command Center link receipt ratio"):
        ssd.sync_readme_text(broken_metric_readme, metrics)

    # Missing metric anchor in HANDOFF.md
    broken_handoff = re.sub(
        r"`api-docs\.html`, \*\*\d+\*\* operations",
        "`api-docs.html`",
        (fixture / "HANDOFF.md").read_text(encoding="utf-8"),
    )
    with pytest.raises(ssd.SyncAnchorError, match="OpenAPI operations count"):
        ssd.sync_handoff_text(broken_handoff, metrics)


def test_sync_without_studio_bundle_preserves_simulator_count(tmp_path: Path) -> None:
    fixture = _copy_repo_fixture(tmp_path, include_studio_bundle=False)
    handoff_path = fixture / "HANDOFF.md"
    handoff_path.write_text(
        re.sub(
            r"5 Agent DAGs, \d+ simulators",
            "5 Agent DAGs, 8 simulators",
            handoff_path.read_text(encoding="utf-8"),
        ),
        encoding="utf-8",
    )
    report = ssd.sync_docs(fixture, apply=True, pytest_count=575)
    assert report["in_sync"] is True
    assert report["metrics"]["simulators_count"] is None
    assert "5 Agent DAGs, 8 simulators" in handoff_path.read_text(encoding="utf-8")
