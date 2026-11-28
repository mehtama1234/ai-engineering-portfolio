#!/usr/bin/env python3
"""Orchestrator 2: Factory Manifest Verifier, State Syncer & Integrator.

Commands:
  python3 factory/integrate.py --verify-only   Validate manifest, state, schema, disjoint path ownership.
  python3 factory/integrate.py --sync-state    Verify each project's deliverables & acceptance_cmd, updating state.json.
  python3 factory/integrate.py --full-gate     Run verify-only + ./go full repository verification gate.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FACTORY_DIR = Path(__file__).resolve().parent


def verify_factory() -> list[str]:
    errors: list[str] = []
    for req in ("manifest.json", "state.json", "worker_schema.json", "run_factory.py"):
        if not (FACTORY_DIR / req).exists():
            errors.append(f"Missing factory/{req}")
    if errors:
        return errors

    manifest = json.loads((FACTORY_DIR / "manifest.json").read_text(encoding="utf-8"))
    state = json.loads((FACTORY_DIR / "state.json").read_text(encoding="utf-8"))
    schema = json.loads((FACTORY_DIR / "worker_schema.json").read_text(encoding="utf-8"))

    if "properties" not in schema or "required" not in schema:
        errors.append("factory/worker_schema.json missing properties or required fields")

    projects = manifest.get("projects", [])
    if len(projects) != manifest.get("project_count"):
        errors.append(f"project_count mismatch: {len(projects)} != {manifest.get('project_count')}")

    seen_ids: set[str] = set()
    seen_paths: set[str] = set()
    seen_branches: set[str] = set()
    for p in projects:
        pid = p["id"]
        path = p["owned_path"].rstrip("/")
        br = p["branch"]
        if pid in seen_ids:
            errors.append(f"Duplicate project id: {pid}")
        seen_ids.add(pid)
        if path in seen_paths:
            errors.append(f"Colliding owned_path: {path}")
        seen_paths.add(path)
        if br in seen_branches:
            errors.append(f"Duplicate branch: {br}")
        seen_branches.add(br)
        if path.startswith("site/") or path == "site" or path.startswith("factory/") or path == "factory":
            errors.append(f"Worker {pid} must not own shared path: {path}")
        if pid not in state.get("by_id", {}):
            errors.append(f"Project {pid} missing from factory/state.json")

    # Ensure no owned_path is a prefix of another owned_path
    sorted_paths = sorted(seen_paths)
    for i in range(len(sorted_paths) - 1):
        if sorted_paths[i + 1].startswith(sorted_paths[i] + "/"):
            errors.append(f"Nested owned_path collision: {sorted_paths[i]} vs {sorted_paths[i + 1]}")

    if not errors:
        counts = Counter(v["status"] for v in state["by_id"].values())
        print(
            f"Factory Verify PASS: {len(projects)} projects "
            f"(tracks={manifest['tracks']}) | batch_size={manifest['batch_size']} | state={dict(counts)}"
        )
    return errors


def _project_has_deliverables(p: dict) -> bool:
    owned = REPO_ROOT / p["owned_path"]
    if not owned.exists():
        return False
    if p["track"] == "package":
        mod = p["module"]
        return (
            (owned / "pyproject.toml").exists()
            and (owned / "README.md").exists()
            and (owned / "src" / mod / "__init__.py").exists()
            and (owned / "tests").exists()
        )
    if p["track"] == "chapter":
        return (owned / "chapter.json").exists() and (owned / "chapter.md").exists()
    return False


def sync_state() -> int:
    manifest = json.loads((FACTORY_DIR / "manifest.json").read_text(encoding="utf-8"))
    state_path = FACTORY_DIR / "state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    by_id = state.setdefault("by_id", {})

    failures: list[str] = []
    for p in manifest["projects"]:
        pid = p["id"]
        entry = by_id.setdefault(pid, {"status": "pending", "attempts": 0, "owned_path": p["owned_path"]})
        if not _project_has_deliverables(p):
            entry["status"] = "pending"
            continue
        cmd = p["acceptance_cmd"]
        res = subprocess.run(cmd, shell=True, cwd=str(REPO_ROOT), capture_output=True, text=True)
        if res.returncode == 0:
            entry["status"] = "done"
            entry["attempts"] = max(1, int(entry.get("attempts", 0)))
        else:
            entry["status"] = "failed"
            entry["attempts"] = int(entry.get("attempts", 0)) + 1
            entry["last_error"] = (res.stderr or res.stdout)[-400:]
            failures.append(f"{pid}: {entry['last_error'].strip()}")

    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    counts = Counter(v["status"] for v in by_id.values())
    print(f"Sync State: {dict(counts)}")
    if failures:
        print("Failed projects:")
        for f in failures:
            print(f"  - {f}")
        return 1
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Orchestrator 2: Factory verifier & integrator")
    ap.add_argument("--verify-only", action="store_true", help="Verify manifest, state, schema, and disjoint paths")
    ap.add_argument("--sync-state", action="store_true", help="Verify deliverables and acceptance commands, updating state.json")
    ap.add_argument("--full-gate", action="store_true", help="Verify factory and run ./go")
    args = ap.parse_args()

    if args.sync_state:
        rc = sync_state()
        errs = verify_factory()
        return 1 if (rc != 0 or errs) else 0

    errs = verify_factory()
    if errs:
        print("Factory Verify FAILED:")
        for e in errs:
            print(f"  - {e}")
        return 1
    if args.full_gate:
        r = subprocess.run(["./go"], cwd=str(REPO_ROOT), check=False)
        return r.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
