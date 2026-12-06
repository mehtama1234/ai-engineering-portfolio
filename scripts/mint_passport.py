#!/usr/bin/env python3
"""Mint or independently verify a SHA-256 Merkle-rooted PROOF_PASSPORT.json."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "src"))

from ai_jobs.proof_passport import PASSPORT_PATH, mint_passport, verify_passport


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Mint or verify an AI Engineering Proof Passport.")
    ap.add_argument("--verify", type=Path, default=None, help="Verify an existing PROOF_PASSPORT.json.")
    ap.add_argument("--owner", default=None)
    args = ap.parse_args(argv)

    if args.verify:
        data = json.loads(args.verify.read_text(encoding="utf-8"))
        ok, errs = verify_passport(data)
        print(json.dumps({"verified": ok, "errors": errs, "merkle_root": data.get("attestation", {}).get("merkle_root")}, indent=2))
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


if __name__ == "__main__":
    raise SystemExit(main())
