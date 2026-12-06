"""Unified ``ai-portfolio`` CLI (``python3 -m ai_jobs.cli`` / ``ai-portfolio``).

Subcommands:
  serve          Run the live workbench & static site server.
  doctor         Verify Python version, repo artifacts, and receipt signatures.
  gameday        Run the 10-scenario Control Plane Chaos GameDay suite.
  war-room       Verify all 8 P1 Incident War-Room drills.
  bench          Run or verify the empirical multi-provider reliability benchmark.
  arena          Run or verify the Head-to-Head Model & Defense Arena (Track 1).
  design-studio  Run or verify the Staff AI System Design Simulator (Track 2).
  passport       Mint or verify the Merkle-rooted PROOF_PASSPORT.json.
  export-audit   Build or verify the NIST/OWASP/EU AI Act COMPLIANCE_PACK.json.

Python 3.10+ stdlib only (zero external runtime dependencies).
"""
from __future__ import annotations

import argparse
import importlib
import json
import platform
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "src"


def _ensure_repo_on_path() -> None:
    for p in (str(REPO_ROOT), str(SRC_DIR)):
        if p not in sys.path:
            sys.path.insert(0, p)


def _run_doctor(as_json: bool = False) -> int:
    _ensure_repo_on_path()
    from ai_jobs.compliance_export import (
        BENCH_RECEIPT_REL,
        COMPLIANCE_PACK_PATH,
        GAMEDAY_REL,
        PASSPORT_REL,
        PKG_BENCH_REL,
        WAR_ROOM_REL,
        _ingest_gameday,
        _ingest_live_bench,
        _ingest_package_benchmarks,
        _ingest_passport,
        _ingest_war_room,
        verify_compliance_pack,
    )

    checks: list[dict[str, Any]] = []

    py_ok = sys.version_info >= (3, 10)
    checks.append(
        {
            "name": "python_version",
            "status": "PASS" if py_ok else "FAIL",
            "detail": f"Python {platform.python_version()} (requires >=3.10)",
        }
    )

    required_files = [
        ("pyproject", REPO_ROOT / "pyproject.toml"),
        ("go_entrypoint", REPO_ROOT / "go"),
        ("factory_manifest", REPO_ROOT / "factory/manifest.json"),
        ("site_manifest", REPO_ROOT / "site/manifest.json"),
        ("canonical_db", REPO_ROOT / "data/canonical/expansion.sqlite"),
    ]
    for name, path in required_files:
        exists = path.exists()
        checks.append(
            {
                "name": name,
                "status": "PASS" if exists else "FAIL",
                "detail": str(path.relative_to(REPO_ROOT)) if exists else f"missing: {path.relative_to(REPO_ROOT)}",
            }
        )

    receipt_checks = [
        ("receipt_passport", PASSPORT_REL, _ingest_passport(REPO_ROOT)[0]),
        ("receipt_gameday", GAMEDAY_REL, _ingest_gameday(REPO_ROOT)[0]),
        ("receipt_war_room", WAR_ROOM_REL, _ingest_war_room(REPO_ROOT)[0]),
        ("receipt_live_bench", BENCH_RECEIPT_REL, _ingest_live_bench(REPO_ROOT)[0]),
        ("receipt_pkg_benchmarks", PKG_BENCH_REL, _ingest_package_benchmarks(REPO_ROOT)[0]),
    ]
    for name, rel, meta in receipt_checks:
        ok = bool(meta.get("verified"))
        checks.append(
            {
                "name": name,
                "status": "PASS" if ok else "FAIL",
                "detail": f"{rel}: {meta.get('summary', '')}",
            }
        )

    if COMPLIANCE_PACK_PATH.exists():
        try:
            pack_data = json.loads(COMPLIANCE_PACK_PATH.read_text(encoding="utf-8"))
            cp_ok, cp_errs = verify_compliance_pack(pack_data)
            checks.append(
                {
                    "name": "compliance_pack",
                    "status": "PASS" if cp_ok else "FAIL",
                    "detail": (
                        f"reports/COMPLIANCE_PACK.json verified "
                        f"({pack_data['payload']['summary']['controls_passed']}/"
                        f"{pack_data['payload']['summary']['controls_total']} controls)"
                        if cp_ok
                        else f"invalid compliance pack: {', '.join(cp_errs)}"
                    ),
                }
            )
        except Exception as exc:
            checks.append(
                {
                    "name": "compliance_pack",
                    "status": "FAIL",
                    "detail": f"failed to parse reports/COMPLIANCE_PACK.json: {exc}",
                }
            )
    else:
        checks.append(
            {
                "name": "compliance_pack",
                "status": "WARN",
                "detail": "reports/COMPLIANCE_PACK.json not generated yet (run: ai-portfolio export-audit)",
            }
        )

    failed = [c for c in checks if c["status"] == "FAIL"]
    warned = [c for c in checks if c["status"] == "WARN"]
    passed = [c for c in checks if c["status"] == "PASS"]
    ok_overall = len(failed) == 0

    report = {
        "ok": ok_overall,
        "repo_root": str(REPO_ROOT),
        "summary": {
            "passed": len(passed),
            "warned": len(warned),
            "failed": len(failed),
            "total": len(checks),
        },
        "checks": checks,
    }

    if as_json:
        print(json.dumps(report, indent=2))
    else:
        verdict = "PASS" if ok_overall else "FAIL"
        print(
            f"ai-portfolio doctor {verdict}: "
            f"{len(passed)} passed, {len(warned)} warn, {len(failed)} failed"
        )
        for c in checks:
            print(f"  [{c['status']:4s}] {c['name']:24s} {c['detail']}")

    return 0 if ok_overall else 1


def _cmd_serve(args: argparse.Namespace) -> int:
    _ensure_repo_on_path()
    from ai_jobs import workbench_server

    return int(workbench_server.main(["--host", args.host, "--port", str(args.port)]))


def _cmd_gameday(_args: argparse.Namespace) -> int:
    _ensure_repo_on_path()
    from control_plane import chaos

    # control_plane/chaos.py:main() takes no argv parameter.
    return int(chaos.main())


def _cmd_war_room(args: argparse.Namespace) -> int:
    _ensure_repo_on_path()
    from ai_jobs import war_room

    forwarded = ["--verify-all"] if args.verify_all else []
    return int(war_room.main(forwarded))


def _cmd_bench(args: argparse.Namespace) -> int:
    _ensure_repo_on_path()
    from experiments import empirical_bench

    forwarded: list[str] = []
    if args.provider:
        forwarded.extend(["--provider", args.provider])
    if args.model:
        forwarded.extend(["--model", args.model])
    if args.out:
        forwarded.extend(["--out", str(args.out)])
    if args.verify_receipt:
        forwarded.extend(["--verify-receipt", str(args.verify_receipt)])
    return int(empirical_bench.main(forwarded))


def _cmd_arena(extra_args: list[str]) -> int:
    _ensure_repo_on_path()
    for mod_name in ("experiments.arena_runner", "ai_jobs.arena"):
        try:
            mod = importlib.import_module(mod_name)
        except ModuleNotFoundError:
            continue
        main_fn = getattr(mod, "main", None)
        if callable(main_fn):
            return int(main_fn(extra_args))
    print(
        "arena subcommand unavailable: Track 1 module (experiments.arena_runner / ai_jobs.arena) is not installed yet.",
        file=sys.stderr,
    )
    return 2


def _cmd_design_studio(extra_args: list[str]) -> int:
    _ensure_repo_on_path()
    try:
        mod = importlib.import_module("ai_jobs.design_studio")
    except ModuleNotFoundError:
        print(
            "design-studio subcommand unavailable: Track 2 module (ai_jobs.design_studio) is not installed yet.",
            file=sys.stderr,
        )
        return 2
    main_fn = getattr(mod, "main", None)
    if callable(main_fn):
        return int(main_fn(extra_args))
    print(
        "design-studio module found but exposes no main(argv) entrypoint.",
        file=sys.stderr,
    )
    return 2


def _cmd_passport(args: argparse.Namespace) -> int:
    _ensure_repo_on_path()
    from ai_jobs.proof_passport import mint_passport, verify_passport

    if args.verify is not None:
        target = Path(args.verify)
        if not target.exists():
            print(json.dumps({"verified": False, "errors": [f"file_not_found:{target}"]}, indent=2))
            return 1
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            print(json.dumps({"verified": False, "errors": [f"invalid_json:{type(exc).__name__}"]}, indent=2))
            return 1
        if not isinstance(data, dict):
            print(json.dumps({"verified": False, "errors": ["invalid_json:expected_object"]}, indent=2))
            return 1
        ok, errs = verify_passport(data)
        print(
            json.dumps(
                {
                    "verified": ok,
                    "errors": errs,
                    "merkle_root": (data.get("attestation") or {}).get("merkle_root"),
                },
                indent=2,
            )
        )
        return 0 if ok else 1

    passport = mint_passport(owner=args.owner)
    ok, errs = verify_passport(passport)
    if not ok:
        print(f"Passport mint failed self-verification: {errs}", file=sys.stderr)
        return 1
    c = passport["claims"]
    print(
        f"Proof Passport PASS: {c['labs_verified']}/{c['labs_total']} labs · "
        f"{c['packages_benchmarked']}/{c['packages_total']} pkgs · "
        f"{len(c['products_shipped'])}/9 products · root={passport['attestation']['merkle_root'][:16]}"
    )
    return 0


def _cmd_export_audit(args: argparse.Namespace) -> int:
    _ensure_repo_on_path()
    from ai_jobs import compliance_export

    forwarded: list[str] = []
    if args.out is not None:
        forwarded.extend(["--out", str(args.out)])
    if args.verify is not None:
        forwarded.extend(["--verify", str(args.verify)])
    if args.json:
        forwarded.append("--json")
    return int(compliance_export.main(forwarded))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-portfolio",
        description="Unified CLI for the AI Engineering Portfolio platform, benchmarks, labs, and compliance pack.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="Run the live workbench & static site HTTP server.")
    p_serve.add_argument("--host", default="0.0.0.0")
    p_serve.add_argument("--port", type=int, default=8080)

    p_doc = sub.add_parser("doctor", help="Check Python runtime, repo artifacts, and signed receipts.")
    p_doc.add_argument("--json", action="store_true", help="Emit JSON output.")

    sub.add_parser("gameday", help="Run the 10-scenario Control Plane Chaos GameDay suite.")

    p_wr = sub.add_parser("war-room", help="Verify all 8 P1 Incident War-Room drills.")
    p_wr.add_argument("--verify-all", action="store_true", help="Verify all 8 P1 drills and write receipt.")

    p_bench = sub.add_parser("bench", help="Run or verify the empirical reliability benchmark.")
    p_bench.add_argument(
        "--provider",
        default="local-control-plane",
        choices=("local-control-plane", "openai-compat", "anthropic", "gemini"),
    )
    p_bench.add_argument("--model", default="control-plane-6hop-v1")
    p_bench.add_argument("--out", default="")
    p_bench.add_argument("--verify-receipt", default="")

    sub.add_parser("arena", add_help=False, help="Run or verify the Head-to-Head Model & Defense Arena.")

    sub.add_parser("design-studio", add_help=False, help="Run or verify the Staff AI System Design Simulator.")

    p_pp = sub.add_parser("passport", help="Mint or verify PROOF_PASSPORT.json.")
    p_pp.add_argument("--verify", type=Path, default=None, help="Verify an existing PROOF_PASSPORT.json.")
    p_pp.add_argument("--owner", default=None, help="Override repository owner on minted passport.")

    p_ea = sub.add_parser("export-audit", help="Export or verify the NIST/OWASP/EU AI Act compliance pack.")
    p_ea.add_argument("--out", type=Path, default=None, help="Output path for COMPLIANCE_PACK.json.")
    p_ea.add_argument("--verify", type=Path, default=None, help="Verify an existing COMPLIANCE_PACK.json.")
    p_ea.add_argument("--json", action="store_true", help="Emit JSON output.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args, extra = parser.parse_known_args(argv)

    if args.command == "arena":
        return _cmd_arena(extra)
    if args.command == "design-studio":
        return _cmd_design_studio(extra)

    if extra:
        parser.error(f"unrecognized arguments: {' '.join(extra)}")

    if args.command == "serve":
        return _cmd_serve(args)
    if args.command == "doctor":
        return _run_doctor(as_json=args.json)
    if args.command == "gameday":
        return _cmd_gameday(args)
    if args.command == "war-room":
        return _cmd_war_room(args)
    if args.command == "bench":
        return _cmd_bench(args)
    if args.command == "passport":
        return _cmd_passport(args)
    if args.command == "export-audit":
        return _cmd_export_audit(args)

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
