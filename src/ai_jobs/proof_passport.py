"""Open Fork-and-Prove Skill Passport Minter & Cryptographic Verifier.

Aggregates verified receipts across the 10 broken-system debugging labs,
50 standalone package benchmarks, 9 flagship products, and canonical store
into a SHA-256 Merkle-rooted `PROOF_PASSPORT.json` + embeddable SVG badge.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
PASSPORT_PATH = REPO_ROOT / "PROOF_PASSPORT.json"
BADGE_PATH = REPO_ROOT / "site/assets/proof-passport-badge.svg"
BENCH_PATH = REPO_ROOT / "experiments/results/package_benchmarks.json"
MANIFEST_PATH = REPO_ROOT / "factory/manifest.json"
STATE_PATH = REPO_ROOT / "factory/state.json"


def _sha256_obj(obj: Any) -> str:
    canonical = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def compute_merkle_root(leaves: list[str]) -> str:
    if not leaves:
        return hashlib.sha256(b"empty").hexdigest()
    level = [hashlib.sha256(x.encode("utf-8")).hexdigest() for x in leaves]
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        level = [
            hashlib.sha256((level[i] + level[i + 1]).encode("utf-8")).hexdigest()
            for i in range(0, len(level), 2)
        ]
    return level[0]


def mint_passport(owner: str | None = None, repo: str | None = None) -> dict[str, Any]:
    from labs.grade import LABS, grade_lab

    owner_name = owner or os.environ.get("GITHUB_REPOSITORY_OWNER") or "mehtama1234"
    repo_name = repo or os.environ.get("GITHUB_REPOSITORY") or f"{owner_name}/ai-engineering-portfolio"

    lab_attestations = []
    for spec in LABS:
        broken_ok, _ = grade_lab(spec.lab_id, spec.broken)
        sol_ok, _ = grade_lab(spec.lab_id, spec.solution)
        lab_attestations.append(
            {
                "lab_id": spec.lab_id,
                "chapter": spec.chapter,
                "profile": spec.profile,
                "broken_failed_as_expected": not broken_ok,
                "solution_passed": sol_ok,
                "verified": (not broken_ok) and sol_ok,
            }
        )

    bench = json.loads(BENCH_PATH.read_text(encoding="utf-8")) if BENCH_PATH.exists() else {"passed_packages": 0, "total_packages": 50}
    state = json.loads(STATE_PATH.read_text(encoding="utf-8")) if STATE_PATH.exists() else {"by_id": {}}
    gameday_path = REPO_ROOT / "experiments/results/gameday_report.json"
    war_room_path = REPO_ROOT / "experiments/results/war_room_receipt.json"
    gameday = json.loads(gameday_path.read_text(encoding="utf-8")) if gameday_path.exists() else {"scenarios_passed": 0, "scenarios_total": 10}
    war_room = json.loads(war_room_path.read_text(encoding="utf-8")) if war_room_path.exists() else {"drills_verified": 0, "drills_total": 8}
    products = sorted(p.name for p in (REPO_ROOT / "products").iterdir() if p.is_dir() and (p / "pyproject.toml").exists()) if (REPO_ROOT / "products").exists() else []

    gd_passed = int(gameday.get("scenarios_passed", 0))
    wr_verified = int(war_room.get("drills_verified", 0))
    incident_commander_tier = gd_passed >= 10 and wr_verified >= 8

    claims = {
        "owner": owner_name,
        "repository": repo_name,
        "labs_verified": sum(1 for x in lab_attestations if x["verified"]),
        "labs_total": len(lab_attestations),
        "packages_benchmarked": int(bench.get("passed_packages", 0)),
        "packages_total": int(bench.get("total_packages", 50)),
        "products_shipped": products,
        "factory_projects_done": sum(1 for v in state.get("by_id", {}).values() if v.get("status") == "done"),
        "chaos_gameday_passed": gd_passed,
        "war_room_drills_verified": wr_verified,
        "incident_commander_tier": incident_commander_tier,
        "lab_attestations": lab_attestations,
    }
    leaves = [_sha256_obj(x) for x in lab_attestations] + [_sha256_obj({"packages": claims["packages_benchmarked"], "products": products})]
    merkle_root = compute_merkle_root(leaves)
    claims_sha256 = _sha256_obj(claims)

    passport = {
        "contract": "ai-portfolio.proof-passport.v1",
        "minted_at": datetime.now(timezone.utc).isoformat(),
        "claims": claims,
        "attestation": {
            "claims_sha256": claims_sha256,
            "merkle_root": merkle_root,
            "leaf_count": len(leaves),
            "ci_run_id": os.environ.get("GITHUB_RUN_ID", "local-verified"),
        },
    }
    PASSPORT_PATH.write_text(json.dumps(passport, indent=2) + "\n", encoding="utf-8")

    # Emit clean embeddable SVG badge
    BADGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    badge_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="320" height="32" role="img" aria-label="AI Proof Passport Verified">
  <rect width="165" height="32" rx="4" fill="#1e1b18"/>
  <rect x="161" width="159" height="32" rx="4" fill="#a84a28"/>
  <text x="12" y="21" fill="#f7f4ee" font-family="ui-monospace,Menlo,monospace" font-size="12" font-weight="600">AI PROOF PASSPORT</text>
  <text x="172" y="21" fill="#ffffff" font-family="ui-monospace,Menlo,monospace" font-size="12" font-weight="600">{claims['labs_verified']}/10 LABS · {claims['packages_benchmarked']}/50 PKGS</text>
</svg>
"""
    BADGE_PATH.write_text(badge_svg, encoding="utf-8")
    return passport


def verify_passport(passport: dict[str, Any]) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if passport.get("contract") != "ai-portfolio.proof-passport.v1":
        errors.append("invalid_contract")
    claims = passport.get("claims") or {}
    att = passport.get("attestation") or {}
    expected_sha = _sha256_obj(claims)
    if att.get("claims_sha256") != expected_sha:
        errors.append("claims_sha256_mismatch")
    lab_atts = claims.get("lab_attestations") or []
    leaves = [_sha256_obj(x) for x in lab_atts] + [
        _sha256_obj({"packages": claims.get("packages_benchmarked", 0), "products": claims.get("products_shipped", [])})
    ]
    if att.get("merkle_root") != compute_merkle_root(leaves):
        errors.append("merkle_root_mismatch")
    return (len(errors) == 0), errors
