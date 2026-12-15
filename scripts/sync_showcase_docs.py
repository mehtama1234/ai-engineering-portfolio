#!/usr/bin/env python3
"""Automated proof-sync CLI keeping README.md and HANDOFF.md aligned with live artifacts.

Reads verified counts directly from repository artifacts (Command Center snapshot,
search index, OpenAPI 3.1 spec, factory manifest, ./go stages, studio bundle, and
static test definitions) using Python 3.10+ stdlib only.

Usage:
    python3 scripts/sync_showcase_docs.py --verify-only
    python3 scripts/sync_showcase_docs.py --verify-only --json
    python3 scripts/sync_showcase_docs.py --apply
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

HTTP_METHODS = frozenset({"get", "post", "put", "patch", "delete", "options", "head"})

BANNED_CLICHES: tuple[str, ...] = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
    "synergy",
    "game-changer",
    "cutting-edge",
    "next-gen",
)

REQUIRED_README_ANCHORS: tuple[str, ...] = (
    "<picture>",
    "profile-card-dark.svg",
    "profile-card-light.svg",
    "Start Here by Role",
    "TrustPlane",
    "InferLens",
    "AgentBox",
    "VeriCite",
    "Gatekeeper",
    "PilotPulse",
    "docker compose up",
    "ai-portfolio serve",
    "./go",
)

_TEST_DEF_RE = re.compile(r"^\s*(?:async\s+)?def test_", re.MULTILINE)
_GO_STAGE_RE = re.compile(r'run_if_exists\s+"(\d+)/(\d+)\s+[^"]+"')


class SyncAnchorError(ValueError):
    """Raised when an expected documentation metric or structural anchor is missing."""


def _load_json(path: Path) -> Any:
    if not path.is_file():
        raise FileNotFoundError(f"Required artifact not found: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc


def _require_int(mapping: dict[str, Any], key: str, source: str) -> int:
    value = mapping.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"Expected non-negative int for '{key}' in {source}, got {value!r}")
    return value


def _count_static_test_functions(root: Path) -> int:
    """Count `def test_` / `async def test_` definitions in tests/ and products/*/tests/."""
    test_dirs: list[Path] = []
    root_tests = root / "tests"
    if root_tests.is_dir():
        test_dirs.append(root_tests)
    products_dir = root / "products"
    if products_dir.is_dir():
        for prod_tests in sorted(products_dir.glob("*/tests")):
            if prod_tests.is_dir():
                test_dirs.append(prod_tests)

    seen_files: set[Path] = set()
    for test_dir in test_dirs:
        for pattern in ("test_*.py", "*_test.py"):
            for test_file in test_dir.rglob(pattern):
                if test_file.is_file():
                    seen_files.add(test_file.resolve())

    total = 0
    for test_file in sorted(seen_files):
        text = test_file.read_text(encoding="utf-8")
        total += len(_TEST_DEF_RE.findall(text))
    return total


_PYTEST_COLLECTED_RE = re.compile(r"(\d+)\s+tests?\s+collected")


def _count_pytest_collected_tests(root: Path, *, timeout_sec: int = 60) -> int | None:
    """Run `pytest --collect-only -q` to get the exact collected test count (including parametrize)."""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    match = _PYTEST_COLLECTED_RE.search(proc.stdout)
    if not match:
        return None
    return int(match.group(1))


def collect_live_metrics(
    root: Path = REPO_ROOT,
    *,
    pytest_count: int | None = None,
) -> dict[str, Any]:
    """Collect live verified repository metrics from generated artifacts and source files."""
    root = Path(root)

    # 1. Command Center snapshot -> payload.summary + merkle_root
    cc_path = root / "experiments" / "results" / "command_center_snapshot.json"
    cc_data = _load_json(cc_path)
    if not isinstance(cc_data, dict):
        raise ValueError(f"Expected JSON object in {cc_path}")
    payload = cc_data.get("payload")
    if not isinstance(payload, dict) or not isinstance(payload.get("summary"), dict):
        raise ValueError(f"Missing payload.summary in {cc_path}")
    summary = payload["summary"]
    receipts_verified = _require_int(summary, "receipts_verified", str(cc_path))
    receipts_total = _require_int(summary, "receipts_total", str(cc_path))
    layers_total = _require_int(summary, "layers_total", str(cc_path))
    merkle_root = summary.get("merkle_root") or payload.get("merkle_root") or cc_data.get("merkle_root")
    if not isinstance(merkle_root, str) or not merkle_root.strip():
        raise ValueError(f"Missing non-empty merkle_root in {cc_path}")

    # 2. Search index -> counts.pages, counts.total
    search_path = root / "site" / "assets" / "search-index.json"
    search_data = _load_json(search_path)
    if not isinstance(search_data, dict) or not isinstance(search_data.get("counts"), dict):
        raise ValueError(f"Missing counts object in {search_path}")
    search_counts = search_data["counts"]
    search_pages = _require_int(search_counts, "pages", str(search_path))
    search_items = _require_int(search_counts, "total", str(search_path))

    # 3. OpenAPI 3.1 spec -> HTTP operations across paths
    openapi_path = root / "site" / "assets" / "openapi.json"
    openapi_data = _load_json(openapi_path)
    if not isinstance(openapi_data, dict) or not isinstance(openapi_data.get("paths"), dict):
        raise ValueError(f"Missing paths object in {openapi_path}")
    openapi_operations = sum(
        1
        for path_item in openapi_data["paths"].values()
        if isinstance(path_item, dict)
        for method in path_item
        if isinstance(method, str) and method.lower() in HTTP_METHODS
    )

    # 4. Factory manifest -> projects where track == "package"
    manifest_path = root / "factory" / "manifest.json"
    manifest_data = _load_json(manifest_path)
    if not isinstance(manifest_data, dict) or not isinstance(manifest_data.get("projects"), list):
        raise ValueError(f"Missing projects list in {manifest_path}")
    packages_count = sum(
        1
        for project in manifest_data["projects"]
        if isinstance(project, dict) and project.get("track") == "package"
    )

    # 5. ./go stages -> run_if_exists "<N>/<M> ..."
    go_path = root / "go"
    if not go_path.is_file():
        raise FileNotFoundError(f"Required verification gate script not found: {go_path}")
    go_stages = len(_GO_STAGE_RE.findall(go_path.read_text(encoding="utf-8")))

    # 6. Studio bundle (optional) -> simulators_count
    simulators_count: int | None = None
    studio_bundle_path = root / "site" / "studio" / "data" / "studio-bundle.json"
    if studio_bundle_path.is_file():
        bundle_data = _load_json(studio_bundle_path)
        simulators = bundle_data.get("simulators") if isinstance(bundle_data, dict) else None
        if not isinstance(simulators, (dict, list)):
            raise ValueError(f"Missing simulators mapping/list in {studio_bundle_path}")
        simulators_count = len(simulators)

    # 7. Test count (explicit CLI override -> live pytest --collect-only -> static fallback)
    if pytest_count is not None:
        if isinstance(pytest_count, bool) or not isinstance(pytest_count, int) or pytest_count < 0:
            raise ValueError(f"pytest_count must be a non-negative integer, got {pytest_count!r}")
        test_count = pytest_count
        test_count_source = "override"
    else:
        collected = _count_pytest_collected_tests(root)
        if collected is not None:
            test_count = collected
            test_count_source = "pytest_collect"
        else:
            test_count = _count_static_test_functions(root)
            test_count_source = "static"
    pytest_floor = (test_count // 10) * 10

    return {
        "receipts_verified": receipts_verified,
        "receipts_total": receipts_total,
        "layers_total": layers_total,
        "merkle_root": merkle_root,
        "search_pages": search_pages,
        "search_items": search_items,
        "openapi_operations": openapi_operations,
        "packages_count": packages_count,
        "go_stages": go_stages,
        "simulators_count": simulators_count,
        "test_count": test_count,
        "test_count_source": test_count_source,
        "pytest_floor": pytest_floor,
    }


def _replace_required(text: str, pattern: str, replacement: str, label: str) -> str:
    updated, count = re.subn(pattern, replacement, text)
    if count < 1:
        raise SyncAnchorError(f"Missing required metric anchor: {label}")
    return updated


def validate_readme_anchors(text: str) -> None:
    """Verify all required structural showcase anchors remain present in README.md."""
    missing = [anchor for anchor in REQUIRED_README_ANCHORS if anchor not in text]
    if missing:
        raise SyncAnchorError(f"README.md is missing required showcase anchors: {', '.join(missing)}")


def sync_readme_text(text: str, metrics: dict[str, Any]) -> str:
    """Return README.md text with all tracked live metric callouts synchronized."""
    validate_readme_anchors(text)

    packages_count = _require_int(metrics, "packages_count", "metrics")
    receipts_verified = _require_int(metrics, "receipts_verified", "metrics")
    receipts_total = _require_int(metrics, "receipts_total", "metrics")

    updated = text
    updated = _replace_required(
        updated,
        r"\*\*(\d+) standalone zero-dependency Python packages\*\*",
        f"**{packages_count} standalone zero-dependency Python packages**",
        "README.md package count callout",
    )
    updated = _replace_required(
        updated,
        r"\*\*(\d+) cryptographically verified SHA-256 \+ Merkle receipts\*\*",
        f"**{receipts_total} cryptographically verified SHA-256 + Merkle receipts**",
        "README.md verified receipts intro callout",
    )
    updated = _replace_required(
        updated,
        r"Live Telemetry Command Center \((\d+)/(\d+) Receipts\)",
        f"Live Telemetry Command Center ({receipts_verified}/{receipts_total} Receipts)",
        "README.md Command Center link receipt ratio",
    )
    updated = _replace_required(
        updated,
        r"(\d+) package test suites, (\d+)-receipt Command Center rollup",
        f"{packages_count} package test suites, {receipts_total}-receipt Command Center rollup",
        "README.md quickstart ./go comment",
    )
    updated = _replace_required(
        updated,
        r"(\d+)-Receipt Command Center Rollup",
        f"{receipts_total}-Receipt Command Center Rollup",
        "README.md pipeline rollup heading",
    )
    updated = _replace_required(
        updated,
        r"verifies all (\d+) signed platform receipts",
        f"verifies all {receipts_total} signed platform receipts",
        "README.md pipeline rollup description",
    )

    validate_readme_anchors(updated)
    return updated


def sync_handoff_text(text: str, metrics: dict[str, Any]) -> str:
    """Return HANDOFF.md text with all tracked live metric callouts synchronized."""
    packages_count = _require_int(metrics, "packages_count", "metrics")
    receipts_verified = _require_int(metrics, "receipts_verified", "metrics")
    receipts_total = _require_int(metrics, "receipts_total", "metrics")
    openapi_operations = _require_int(metrics, "openapi_operations", "metrics")
    search_items = _require_int(metrics, "search_items", "metrics")
    search_pages = _require_int(metrics, "search_pages", "metrics")
    pytest_floor = _require_int(metrics, "pytest_floor", "metrics")
    simulators_count = metrics.get("simulators_count")

    updated = text
    updated = _replace_required(
        updated,
        r"`command-center\.html`, \*\*(\d+)/(\d+)\*\* cryptographic receipts",
        f"`command-center.html`, **{receipts_verified}/{receipts_total}** cryptographic receipts",
        "HANDOFF.md Command Center receipt ratio",
    )
    updated = _replace_required(
        updated,
        r"`api-docs\.html`, \*\*(\d+)\*\* operations",
        f"`api-docs.html`, **{openapi_operations}** operations",
        "HANDOFF.md OpenAPI operations count",
    )
    updated = _replace_required(
        updated,
        r"`search-index\.json`, \*\*(\d+)\*\* items across \*\*(\d+)\*\* pages",
        f"`search-index.json`, **{search_items}** items across **{search_pages}** pages",
        "HANDOFF.md search-index items and pages count",
    )
    updated = _replace_required(
        updated,
        r"(\d+) receipts, 10 chapters, 10 labs, (\d+) packages",
        f"{receipts_total} receipts, 10 chapters, 10 labs, {packages_count} packages",
        "HANDOFF.md studio-bundle receipts and packages summary",
    )
    if simulators_count is not None:
        sim_int = _require_int(metrics, "simulators_count", "metrics")
        updated = _replace_required(
            updated,
            r"5 Agent DAGs, (\d+) simulators",
            f"5 Agent DAGs, {sim_int} simulators",
            "HANDOFF.md studio-bundle simulators count",
        )
    elif not re.search(r"5 Agent DAGs, (\d+) simulators", updated):
        raise SyncAnchorError("Missing required metric anchor: HANDOFF.md studio-bundle simulators count")

    updated = _replace_required(
        updated,
        r"the full `(\d+)\+` test `pytest -q` suite",
        f"the full `{pytest_floor}+` test `pytest -q` suite",
        "HANDOFF.md pytest suite count",
    )
    return updated


def _unified_diff(filename: str, before: str, after: str) -> str:
    if before == after:
        return ""
    lines = difflib.unified_diff(
        before.splitlines(keepends=True),
        after.splitlines(keepends=True),
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}",
        n=1,
    )
    return "".join(lines)


def sync_docs(
    root: Path = REPO_ROOT,
    *,
    apply: bool = False,
    pytest_count: int | None = None,
) -> dict[str, Any]:
    """Compare or synchronize README.md and HANDOFF.md against live repo metrics."""
    root = Path(root)
    metrics = collect_live_metrics(root, pytest_count=pytest_count)

    targets = (
        ("README.md", sync_readme_text),
        ("HANDOFF.md", sync_handoff_text),
    )

    drifted_files: list[str] = []
    updated_files: list[str] = []
    diffs: dict[str, str] = {}

    for filename, sync_fn in targets:
        doc_path = root / filename
        if not doc_path.is_file():
            raise FileNotFoundError(f"Target documentation file not found: {doc_path}")
        original = doc_path.read_text(encoding="utf-8")
        synced = sync_fn(original, metrics)
        diff_text = _unified_diff(filename, original, synced)
        diffs[filename] = diff_text
        if synced != original:
            drifted_files.append(filename)
            if apply:
                doc_path.write_text(synced, encoding="utf-8")
                updated_files.append(filename)

    in_sync = True if apply else (len(drifted_files) == 0)
    return {
        "root": str(root),
        "mode": "apply" if apply else "verify-only",
        "metrics": metrics,
        "drifted_files": drifted_files,
        "updated_files": updated_files,
        "in_sync": in_sync,
        "diffs": diffs,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Synchronize or verify README.md and HANDOFF.md metric callouts against live repo artifacts.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Update README.md and HANDOFF.md in place (idempotent).",
    )
    mode.add_argument(
        "--verify-only",
        action="store_true",
        help="Check for drift without modifying files (default mode).",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="Target repository root directory (default: repo root).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit machine-readable JSON report to stdout.",
    )
    parser.add_argument(
        "--pytest-count",
        type=int,
        default=None,
        help="Optional override for test count used to compute pytest_floor.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    apply_mode = bool(args.apply)

    try:
        report = sync_docs(args.root, apply=apply_mode, pytest_count=args.pytest_count)
    except (FileNotFoundError, ValueError) as exc:
        if args.as_json:
            print(json.dumps({"error": str(exc), "in_sync": False}, indent=2))
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.as_json:
        print(json.dumps(report, indent=2))
    else:
        metrics = report["metrics"]
        print(
            "Metrics: "
            f"receipts={metrics['receipts_verified']}/{metrics['receipts_total']} "
            f"layers={metrics['layers_total']} "
            f"packages={metrics['packages_count']} "
            f"openapi_ops={metrics['openapi_operations']} "
            f"search={metrics['search_items']}/{metrics['search_pages']} "
            f"go_stages={metrics['go_stages']} "
            f"simulators={metrics['simulators_count']} "
            f"tests={metrics['test_count']} (floor={metrics['pytest_floor']}+)"
        )
        if apply_mode:
            if report["updated_files"]:
                print(f"UPDATED: {', '.join(report['updated_files'])}")
            else:
                print("OK: README.md and HANDOFF.md already in sync (no changes).")
        else:
            if report["drifted_files"]:
                print(f"DRIFT DETECTED in: {', '.join(report['drifted_files'])}")
                for filename in report["drifted_files"]:
                    print(report["diffs"][filename], end="")
            else:
                print("OK: Zero drift between live artifacts and README.md / HANDOFF.md.")

    return 0 if report["in_sync"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
