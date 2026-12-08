"""Unified meta-CLI for discovering, testing, and invoking all 50 portfolio packages."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPO_ROOT / "factory/manifest.json"
PACKAGES_DIR = REPO_ROOT / "packages"


def load_package_specs() -> list[dict[str, Any]]:
    if not MANIFEST_PATH.exists():
        return []
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    specs = []
    for p in manifest.get("projects", []):
        if p.get("track") != "package":
            continue
        pkg_dir = REPO_ROOT / p["owned_path"]
        installed = (pkg_dir / "pyproject.toml").exists() and (pkg_dir / "src" / p["module"] / "cli.py").exists()
        specs.append({**p, "ready": installed})
    return specs


def cmd_list(args: argparse.Namespace) -> int:
    specs = load_package_specs()
    if args.chapter:
        specs = [s for s in specs if s["chapter"] == args.chapter]
    if args.ready_only:
        specs = [s for s in specs if s["ready"]]
    if args.json:
        print(json.dumps(specs, indent=2))
        return 0
    for s in specs:
        status = "READY" if s["ready"] else "PENDING"
        print(f"[{status:7s}] ch{s['chapter']:02d}  {s['slug']:24s}  {s['summary']}")
    ready_count = sum(1 for s in specs if s["ready"])
    print(f"\nTotal: {len(specs)} packages ({ready_count} ready)")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    specs = {s["slug"]: s for s in load_package_specs()}
    if args.slug not in specs:
        print(f"Unknown package: {args.slug}", file=sys.stderr)
        return 2
    spec = specs[args.slug]
    if not spec["ready"]:
        print(f"Package {args.slug} is not built yet.", file=sys.stderr)
        return 1
    env = dict(os.environ)
    src_path = str(REPO_ROOT / spec["owned_path"] / "src")
    env["PYTHONPATH"] = f"{src_path}{os.pathsep}{env['PYTHONPATH']}" if env.get("PYTHONPATH") else src_path
    cmd = [sys.executable, "-m", f"{spec['module']}.cli", *args.pkg_args]
    return subprocess.run(cmd, env=env, cwd=str(REPO_ROOT), check=False).returncode


def cmd_test_all(args: argparse.Namespace) -> int:
    specs = [s for s in load_package_specs() if s["ready"]]
    if not specs:
        print("No ready packages to test.")
        return 0
    failed = []
    for s in specs:
        tokens = shlex.split(s["acceptance_cmd"])
        env = dict(os.environ)
        idx = 0
        while idx < len(tokens) and "=" in tokens[idx] and not tokens[idx].startswith("-"):
            k, v = tokens[idx].split("=", 1)
            if k == "PYTHONPATH" and env.get("PYTHONPATH"):
                env[k] = f"{v}{os.pathsep}{env['PYTHONPATH']}"
            else:
                env[k] = v
            idx += 1
        cmd = tokens[idx:]
        if cmd and cmd[0] == "pytest":
            cmd = [sys.executable, "-m", "pytest", *cmd[1:]]
        elif cmd and cmd[0] in ("python", "python3"):
            cmd = [sys.executable, *cmd[1:]]
        res = subprocess.run(cmd, env=env, cwd=str(REPO_ROOT), capture_output=True, text=True)
        if res.returncode != 0:
            failed.append((s["slug"], (res.stderr or res.stdout)[-300:]))
    print(f"Package Suite Tests: {len(specs) - len(failed)}/{len(specs)} passed")
    for slug, err in failed:
        print(f"  FAIL {slug}: {err.strip()}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ai-jobs-suite", description="Unified meta-CLI for the 50 AI Jobs portfolio packages.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List portfolio packages by chapter/profile.")
    p_list.add_argument("--chapter", type=int, default=None)
    p_list.add_argument("--ready-only", action="store_true")
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=cmd_list)

    p_run = sub.add_parser("run", help="Run a specific package CLI by slug.")
    p_run.add_argument("slug")
    p_run.add_argument("pkg_args", nargs=argparse.REMAINDER)
    p_run.set_defaults(func=cmd_run)

    p_test = sub.add_parser("test-all", help="Run unit tests across all ready packages.")
    p_test.set_defaults(func=cmd_test_all)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
