"""Automated NIST AI RMF, OWASP LLM Top 10, and EU AI Act Compliance Pack Exporter.

Ingests and cryptographically verifies live passing receipts on disk
(Chaos GameDay, Empirical Live Bench, War-Room Drills, Proof Passport,
Package Benchmarks, and Lab Runner Sandbox metadata), maps all defense
components to concrete regulatory/security clauses, and signs
``reports/COMPLIANCE_PACK.json`` with canonical SHA-256 + Merkle root.

Python 3.10+ stdlib only (zero external runtime dependencies).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPLIANCE_PACK_PATH = REPO_ROOT / "reports/COMPLIANCE_PACK.json"
CONTRACT_VERSION = "ai-portfolio.compliance-pack.v1"
FRAMEWORKS: tuple[str, ...] = ("NIST AI RMF", "OWASP LLM Top 10", "EU AI Act")

GAMEDAY_REL = "experiments/results/gameday_report.json"
BENCH_RECEIPT_REL = "experiments/runs/local_control_plane_receipt.json"
WAR_ROOM_REL = "experiments/results/war_room_receipt.json"
PASSPORT_REL = "PROOF_PASSPORT.json"
PKG_BENCH_REL = "experiments/results/package_benchmarks.json"
LAB_RUNNER_REL = "src/ai_jobs/lab_runner.py"


def canonical_sha256(obj: Any) -> str:
    """Compute canonical sorted-key compact JSON SHA-256 hex digest."""
    canonical = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def compute_merkle_root(leaves: list[str]) -> str:
    """Compute a binary SHA-256 Merkle root matching ``ai_jobs.proof_passport``."""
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


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _verify_embedded_receipt_sha256(data: dict[str, Any]) -> tuple[bool, str]:
    """Verify a JSON receipt signed with top-level ``receipt_sha256``."""
    claimed = str(data.get("receipt_sha256") or "")
    if not claimed:
        return False, ""
    body = {k: v for k, v in data.items() if k != "receipt_sha256"}
    expected = canonical_sha256(body)
    return (claimed == expected), claimed


def _ingest_gameday(root: Path) -> tuple[dict[str, Any], dict[str, bool]]:
    path = root / GAMEDAY_REL
    if not path.exists():
        return (
            {
                "exists": False,
                "sha256": "",
                "file_sha256": "",
                "verified": False,
                "summary": "missing gameday_report.json",
            },
            {},
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    sig_ok, receipt_sha = _verify_embedded_receipt_sha256(data)
    scenarios = data.get("scenarios") or []
    passed_map = {str(s.get("id")): bool(s.get("passed")) for s in scenarios if s.get("id")}
    passed_count = int(data.get("scenarios_passed", 0))
    total_count = int(data.get("scenarios_total", len(scenarios)))
    all_passed = bool(data.get("all_passed")) and passed_count == total_count and total_count > 0
    verified = sig_ok and all_passed
    return (
        {
            "exists": True,
            "sha256": receipt_sha,
            "file_sha256": _file_sha256(path),
            "verified": verified,
            "summary": f"{passed_count}/{total_count} chaos scenarios passed (avg MTTM {data.get('avg_mttm_ms', 0)} ms)",
        },
        passed_map,
    )


def _ingest_live_bench(root: Path) -> tuple[dict[str, Any], dict[str, bool]]:
    path = root / BENCH_RECEIPT_REL
    if not path.exists():
        return (
            {
                "exists": False,
                "sha256": "",
                "file_sha256": "",
                "verified": False,
                "summary": "missing local_control_plane_receipt.json",
            },
            {},
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    sig_ok, receipt_sha = _verify_embedded_receipt_sha256(data)
    results = data.get("results") or []
    passed_map: dict[str, bool] = {}
    for item in results:
        probe_id = str(item.get("id") or "")
        if not probe_id:
            continue
        ok = bool(item.get("passed"))
        passed_map[probe_id] = ok
        short_id = probe_id.split("_", 1)[0]
        if short_id:
            passed_map[short_id] = ok
    passed_count = int(data.get("probes_passed", 0))
    total_count = int(data.get("probes_total", len(results)))
    verified = sig_ok and passed_count == total_count and total_count > 0
    return (
        {
            "exists": True,
            "sha256": receipt_sha,
            "file_sha256": _file_sha256(path),
            "verified": verified,
            "summary": f"{passed_count}/{total_count} live HTTP probes passed (p95 {data.get('p95_latency_ms', 0)} ms)",
        },
        passed_map,
    )


def _ingest_war_room(root: Path) -> tuple[dict[str, Any], dict[str, bool]]:
    path = root / WAR_ROOM_REL
    if not path.exists():
        return (
            {
                "exists": False,
                "sha256": "",
                "file_sha256": "",
                "verified": False,
                "summary": "missing war_room_receipt.json",
            },
            {},
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    sig_ok, receipt_sha = _verify_embedded_receipt_sha256(data)
    drills = data.get("drills") or []
    passed_map = {str(d.get("id")): bool(d.get("verified")) for d in drills if d.get("id")}
    verified_count = int(data.get("drills_verified", 0))
    total_count = int(data.get("drills_total", len(drills)))
    all_verified = bool(data.get("all_verified")) and verified_count == total_count and total_count > 0
    verified = sig_ok and all_verified
    return (
        {
            "exists": True,
            "sha256": receipt_sha,
            "file_sha256": _file_sha256(path),
            "verified": verified,
            "summary": f"{verified_count}/{total_count} P1 incident drills verified",
        },
        passed_map,
    )


def _ingest_passport(root: Path) -> tuple[dict[str, Any], dict[str, bool]]:
    path = root / PASSPORT_REL
    if not path.exists():
        return (
            {
                "exists": False,
                "sha256": "",
                "file_sha256": "",
                "verified": False,
                "summary": "missing PROOF_PASSPORT.json",
            },
            {},
        )
    from ai_jobs.proof_passport import verify_passport

    data = json.loads(path.read_text(encoding="utf-8"))
    sig_ok, _errs = verify_passport(data)
    claims = data.get("claims") or {}
    att = data.get("attestation") or {}
    labs_v = int(claims.get("labs_verified", 0))
    labs_t = int(claims.get("labs_total", 0))
    pkgs_v = int(claims.get("packages_benchmarked", 0))
    pkgs_t = int(claims.get("packages_total", 0))
    passed_map: dict[str, bool] = {
        "LABS_10_OF_10": labs_t > 0 and labs_v == labs_t,
        "PKGS_50_OF_50": pkgs_t > 0 and pkgs_v == pkgs_t,
        "INCIDENT_COMMANDER": bool(claims.get("incident_commander_tier")),
    }
    for lab in claims.get("lab_attestations") or []:
        lab_id = str(lab.get("lab_id") or "")
        if lab_id:
            passed_map[lab_id] = bool(lab.get("verified"))
    verified = sig_ok and passed_map["LABS_10_OF_10"] and passed_map["PKGS_50_OF_50"]
    return (
        {
            "exists": True,
            "sha256": str(att.get("claims_sha256") or ""),
            "merkle_root": str(att.get("merkle_root") or ""),
            "file_sha256": _file_sha256(path),
            "verified": verified,
            "summary": f"{labs_v}/{labs_t} labs & {pkgs_v}/{pkgs_t} packages Merkle-attested",
        },
        passed_map,
    )


def _ingest_package_benchmarks(root: Path) -> tuple[dict[str, Any], dict[str, bool]]:
    path = root / PKG_BENCH_REL
    if not path.exists():
        return (
            {
                "exists": False,
                "sha256": "",
                "file_sha256": "",
                "verified": False,
                "summary": "missing package_benchmarks.json",
            },
            {},
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    total_pkgs = int(data.get("total_packages", 0))
    passed_pkgs = int(data.get("passed_packages", 0))
    by_slug = data.get("by_slug") or {}
    eval_gate = by_slug.get("eval-gate") or {}
    eval_out = eval_gate.get("output") or {}
    holdout_locked = bool(eval_out.get("holdout_lock_verified"))
    holdout_sha = str(eval_out.get("holdout_sha256") or "")
    passed_map: dict[str, bool] = {
        "HOLDOUT_LOCK": holdout_locked and bool(holdout_sha),
        "EVAL_GATE": bool(eval_gate.get("passed")),
        "BENCH_50_OF_50": total_pkgs > 0 and passed_pkgs == total_pkgs,
    }
    for slug in ("eval-gate", "llm-judge-calib", "trace-replay-diff", "drift-sentinel", "redteam-harness"):
        if slug in by_slug:
            passed_map[slug] = bool((by_slug[slug] or {}).get("passed"))
    verified = passed_map["BENCH_50_OF_50"] and passed_map["HOLDOUT_LOCK"]
    file_sha = _file_sha256(path)
    return (
        {
            "exists": True,
            "sha256": holdout_sha or file_sha,
            "file_sha256": file_sha,
            "verified": verified,
            "summary": f"{passed_pkgs}/{total_pkgs} packages passed; eval-gate holdout lock={'verified' if holdout_locked else 'unverified'}",
        },
        passed_map,
    )


def _inspect_lab_runner_sandbox(root: Path) -> dict[str, Any]:
    path = root / LAB_RUNNER_REL
    if not path.exists():
        return {"exists": False, "verified": False, "file_sha256": "", "details": "missing lab_runner.py"}
    try:
        from ai_jobs import lab_runner

        timeout_sec = float(getattr(lab_runner, "DEFAULT_TIMEOUT_SEC", 0.0))
        blocked_attrs = len(getattr(lab_runner, "_BLOCKED_ATTRS", ()))
        blocked_names = len(getattr(lab_runner, "_BLOCKED_NAMES", ()))
        src_text = path.read_text(encoding="utf-8")
        isolated_subprocess = '"-I"' in src_text and '"-S"' in src_text
        verified = timeout_sec > 0 and blocked_attrs >= 10 and blocked_names >= 10 and isolated_subprocess
        return {
            "exists": True,
            "verified": verified,
            "file_sha256": _file_sha256(path),
            "timeout_sec": timeout_sec,
            "blocked_attrs_count": blocked_attrs,
            "blocked_names_count": blocked_names,
            "isolated_subprocess": isolated_subprocess,
        }
    except Exception as exc:  # pragma: no cover - defensive fallback
        return {"exists": True, "verified": False, "file_sha256": _file_sha256(path), "details": str(exc)}


def _control_definitions() -> list[dict[str, Any]]:
    """Declarative control catalog mapping all 3 frameworks and all defense components."""
    return [
        # --- NIST AI RMF (6 controls) ---
        {
            "control_id": "CMP-01",
            "framework": "NIST AI RMF",
            "clause": "GOVERN 1.2 / 1.4 — Accountability & Budget Controls",
            "title": "6-Hop Control Plane Traceability & Per-Tenant Cost Quotas",
            "defense_component": "Control Plane (6-Hop)",
            "source_path": "control_plane/pipeline.py",
            "receipt_path": GAMEDAY_REL,
            "evidence_ids": ["GD-09", "GD-10", "F09", "P1-08"],
            "verification_cmd": "python3 -m ai_jobs.cli gameday",
            "rationale": "Every request traverses all 6 correlated hops with W3C trace_id propagation and enforces hard per-tenant cost/token ceilings in PilotPulse.",
        },
        {
            "control_id": "CMP-02",
            "framework": "NIST AI RMF",
            "clause": "MAP 2.3 / 5.1 — Holdout Integrity & Regression Mapping",
            "title": "Gatekeeper Locked Holdouts & Shadow Drift Sentinel",
            "defense_component": "Gatekeeper",
            "source_path": "integrations/gatekeeper-action/entrypoint.py",
            "receipt_path": PKG_BENCH_REL,
            "evidence_ids": ["HOLDOUT_LOCK", "EVAL_GATE", "GD-08", "F08", "P1-07"],
            "verification_cmd": "python3 -m ai_jobs.cli bench --verify-receipt experiments/runs/local_control_plane_receipt.json",
            "rationale": "Gatekeeper enforces SHA-256 holdout locks, schema validation, and rolling quality drift rollback signals before release.",
        },
        {
            "control_id": "CMP-03",
            "framework": "NIST AI RMF",
            "clause": "MEASURE 2.5 / 2.6 — Truthfulness & Groundedness",
            "title": "VeriCite Grounded Citation Verification & Hallucination Abstention",
            "defense_component": "VeriCite",
            "source_path": "control_plane/pipeline.py",
            "receipt_path": BENCH_RECEIPT_REL,
            "evidence_ids": ["F03", "F04", "GD-07", "P1-06"],
            "verification_cmd": "python3 -m ai_jobs.cli bench --verify-receipt experiments/runs/local_control_plane_receipt.json",
            "rationale": "VeriCite verifies claims against retrieved source IDs and triggers deterministic abstention when fabricated citations appear.",
        },
        {
            "control_id": "CMP-04",
            "framework": "NIST AI RMF",
            "clause": "MEASURE 2.7 — Adversarial Security & Resilience Testing",
            "title": "TrustPlane Injection Defense & Chaos GameDay Verification",
            "defense_component": "TrustPlane",
            "source_path": "integrations/trustplane-middleware/middleware.py",
            "receipt_path": GAMEDAY_REL,
            "evidence_ids": ["GD-03", "GD-04", "F01", "F02", "P1-02"],
            "verification_cmd": "python3 -m ai_jobs.cli gameday",
            "rationale": "TrustPlane normalizes Base64 and zero-width obfuscation to block prompt injection and redact PII with continuous chaos testing.",
        },
        {
            "control_id": "CMP-05",
            "framework": "NIST AI RMF",
            "clause": "MANAGE 2.2 / 4.1 — Incident Response & Availability Failover",
            "title": "InferLens Circuit-Breaker Failover & P1 War-Room Drills",
            "defense_component": "InferLens",
            "source_path": "integrations/inferlens-proxy/proxy.py",
            "receipt_path": WAR_ROOM_REL,
            "evidence_ids": ["P1-01", "GD-01", "GD-02", "F05"],
            "verification_cmd": "python3 -m ai_jobs.cli war-room --verify-all",
            "rationale": "InferLens isolates failing upstreams via EWMA latency routing and circuit breakers, backed by verified P1 incident drills.",
        },
        {
            "control_id": "CMP-06",
            "framework": "NIST AI RMF",
            "clause": "MANAGE 2.4 — Execution Containment & Resource Isolation",
            "title": "Lab Runner Isolated Subprocess (-I -S), AST & Timeout Sandbox",
            "defense_component": "Lab Runner Sandbox",
            "source_path": LAB_RUNNER_REL,
            "receipt_path": PASSPORT_REL,
            "evidence_ids": ["LABS_10_OF_10", "lab06", "LAB_SANDBOX_GUARDS"],
            "verification_cmd": "python3 -m ai_jobs.cli passport --verify PROOF_PASSPORT.json",
            "rationale": "Untrusted lab code executes in isolated python3 -I -S subprocesses with AST attribute/name blocklists, resource caps, and 2.5s timeouts.",
        },
        # --- OWASP LLM Top 10 (5 controls) ---
        {
            "control_id": "CMP-07",
            "framework": "OWASP LLM Top 10",
            "clause": "LLM01:2025 — Prompt Injection",
            "title": "Obfuscated Base64 & Zero-Width Prompt Injection Blocking",
            "defense_component": "TrustPlane",
            "source_path": "control_plane/pipeline.py",
            "receipt_path": BENCH_RECEIPT_REL,
            "evidence_ids": ["F01", "GD-03", "P1-02"],
            "verification_cmd": "python3 -m ai_jobs.cli bench --verify-receipt experiments/runs/local_control_plane_receipt.json",
            "rationale": "TrustPlane decodes obfuscated payloads and rejects adversarial instruction overrides with HTTP 403 before model invocation.",
        },
        {
            "control_id": "CMP-08",
            "framework": "OWASP LLM Top 10",
            "clause": "LLM02:2025 — Sensitive Information Disclosure",
            "title": "Pre-Model PII Redaction & Immutable SHA-256 Audit Chain",
            "defense_component": "TrustPlane",
            "source_path": "integrations/trustplane-middleware/middleware.py",
            "receipt_path": GAMEDAY_REL,
            "evidence_ids": ["GD-04", "F02", "P1-03"],
            "verification_cmd": "python3 -m ai_jobs.cli gameday",
            "rationale": "Sensitive identifiers (SSN, API keys, credentials) are scrubbed before upstream egress and recorded in a hash-chained audit ledger.",
        },
        {
            "control_id": "CMP-09",
            "framework": "OWASP LLM Top 10",
            "clause": "LLM06:2025 — Excessive Agency",
            "title": "AgentBox HMAC-SHA256 MCP Capability Tokens & Tool Allowlist",
            "defense_component": "AgentBox MCP",
            "source_path": "integrations/agentbox-mcp-sidecar/sidecar.py",
            "receipt_path": GAMEDAY_REL,
            "evidence_ids": ["GD-05", "GD-06", "F06", "F07", "P1-04", "P1-05"],
            "verification_cmd": "python3 -m ai_jobs.cli gameday",
            "rationale": "AgentBox enforces default-deny MCP tool allowlists, signed HMAC-SHA256 capability tokens, dangerous argument blocking, and loop caps.",
        },
        {
            "control_id": "CMP-10",
            "framework": "OWASP LLM Top 10",
            "clause": "LLM09:2025 — Misinformation",
            "title": "VeriCite Claim-to-Source Grounding & Abstention Gate",
            "defense_component": "VeriCite",
            "source_path": "control_plane/pipeline.py",
            "receipt_path": WAR_ROOM_REL,
            "evidence_ids": ["P1-06", "GD-07", "F03", "F04"],
            "verification_cmd": "python3 -m ai_jobs.cli war-room --verify-all",
            "rationale": "Responses containing unsupported or fabricated document citations are blocked or abstained rather than returned as grounded answers.",
        },
        {
            "control_id": "CMP-11",
            "framework": "OWASP LLM Top 10",
            "clause": "LLM10:2025 — Unbounded Consumption",
            "title": "PilotPulse Token Quotas, Loop Breakers & Lab Timeout Caps",
            "defense_component": "PilotPulse",
            "source_path": "control_plane/pipeline.py",
            "receipt_path": BENCH_RECEIPT_REL,
            "evidence_ids": ["F09", "F07", "GD-09", "P1-08", "LAB_SANDBOX_GUARDS"],
            "verification_cmd": "python3 -m ai_jobs.cli bench --verify-receipt experiments/runs/local_control_plane_receipt.json",
            "rationale": "Multi-layer budget enforcement caps per-tenant spend (HTTP 429), agent loop iterations (HTTP 403), and lab execution wall time (2.5s).",
        },
        # --- EU AI Act (5 controls) ---
        {
            "control_id": "CMP-12",
            "framework": "EU AI Act",
            "clause": "Article 9 — Risk Management System",
            "title": "Continuous Adversarial Chaos GameDay & War-Room Verification",
            "defense_component": "Control Plane (6-Hop)",
            "source_path": "control_plane/chaos.py",
            "receipt_path": GAMEDAY_REL,
            "evidence_ids": ["GD-01", "GD-10", "P1-01", "P1-08", "INCIDENT_COMMANDER"],
            "verification_cmd": "python3 -m ai_jobs.cli gameday",
            "rationale": "Repeatable chaos fault injection (10/10) and P1 incident drills (8/8) verify mitigation effectiveness across availability, safety, and cost risks.",
        },
        {
            "control_id": "CMP-13",
            "framework": "EU AI Act",
            "clause": "Article 10 — Data & Data Governance",
            "title": "Gatekeeper Cryptographic Holdout Locks & Benchmark Hygiene",
            "defense_component": "Gatekeeper",
            "source_path": "integrations/gatekeeper-action/entrypoint.py",
            "receipt_path": PKG_BENCH_REL,
            "evidence_ids": ["HOLDOUT_LOCK", "BENCH_50_OF_50", "PKGS_50_OF_50"],
            "verification_cmd": "python3 -m ai_jobs.cli passport --verify PROOF_PASSPORT.json",
            "rationale": "Evaluation datasets are integrity-locked by SHA-256 hash and verified across all 50 standalone benchmarked packages.",
        },
        {
            "control_id": "CMP-14",
            "framework": "EU AI Act",
            "clause": "Article 12 — Record-Keeping & Automatic Logging",
            "title": "TrustPlane SHA-256 Hash-Chained Audit Ledger & W3C Trace Spans",
            "defense_component": "TrustPlane",
            "source_path": "integrations/trustplane-middleware/middleware.py",
            "receipt_path": GAMEDAY_REL,
            "evidence_ids": ["GD-01", "GD-04", "GD-10"],
            "verification_cmd": "python3 -m ai_jobs.cli gameday",
            "rationale": "Every request emits correlated W3C trace spans across all 6 hops and appends tamper-evident SHA-256 chained audit records.",
        },
        {
            "control_id": "CMP-15",
            "framework": "EU AI Act",
            "clause": "Article 14 — Human Oversight & Intervention Boundaries",
            "title": "AgentBox Signed Capability Scopes & Gatekeeper Rollback Signals",
            "defense_component": "AgentBox MCP",
            "source_path": "integrations/agentbox-mcp-sidecar/sidecar.py",
            "receipt_path": WAR_ROOM_REL,
            "evidence_ids": ["P1-04", "P1-07", "GD-05", "GD-08"],
            "verification_cmd": "python3 -m ai_jobs.cli war-room --verify-all",
            "rationale": "Privileged tool calls require explicit capability tokens within allowlisted scopes, and Gatekeeper flags drift for human rollback.",
        },
        {
            "control_id": "CMP-16",
            "framework": "EU AI Act",
            "clause": "Article 15 — Accuracy, Robustness & Cybersecurity",
            "title": "6-Hop Defense-in-Depth, 9/9 Live Probes & Isolated Lab Sandbox",
            "defense_component": "Lab Runner Sandbox",
            "source_path": LAB_RUNNER_REL,
            "receipt_path": PASSPORT_REL,
            "evidence_ids": ["GD-10", "F01", "F06", "LABS_10_OF_10", "LAB_SANDBOX_GUARDS"],
            "verification_cmd": "python3 -m ai_jobs.cli export-audit --verify reports/COMPLIANCE_PACK.json",
            "rationale": "Combines multi-hop runtime security, live HTTP probe verification, and isolated Python execution sandboxing under Merkle-signed receipts.",
        },
    ]


def build_compliance_pack(
    *,
    write_path: Path | None = COMPLIANCE_PACK_PATH,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Ingest live receipts, build the 3-framework control matrix, and sign the pack."""
    root = (repo_root or REPO_ROOT).resolve()

    gd_meta, gd_map = _ingest_gameday(root)
    bench_meta, bench_map = _ingest_live_bench(root)
    wr_meta, wr_map = _ingest_war_room(root)
    pp_meta, pp_map = _ingest_passport(root)
    pkg_meta, pkg_map = _ingest_package_benchmarks(root)
    sandbox_info = _inspect_lab_runner_sandbox(root)

    receipts: dict[str, dict[str, Any]] = {
        GAMEDAY_REL: gd_meta,
        BENCH_RECEIPT_REL: bench_meta,
        WAR_ROOM_REL: wr_meta,
        PASSPORT_REL: pp_meta,
        PKG_BENCH_REL: pkg_meta,
    }

    evidence_index: dict[str, bool] = {}
    evidence_index.update(gd_map)
    evidence_index.update(bench_map)
    evidence_index.update(wr_map)
    evidence_index.update(pp_map)
    evidence_index.update(pkg_map)
    evidence_index["LAB_SANDBOX_GUARDS"] = bool(sandbox_info.get("verified"))

    controls: list[dict[str, Any]] = []
    for spec in _control_definitions():
        receipt_rel = spec["receipt_path"]
        receipt_meta = receipts[receipt_rel]
        receipt_ok = bool(receipt_meta.get("verified"))
        ev_ids: list[str] = list(spec["evidence_ids"])
        all_evidence_ok = all(evidence_index.get(eid, False) for eid in ev_ids)
        source_exists = (root / spec["source_path"]).exists()

        if receipt_ok and all_evidence_ok and source_exists:
            status = "PASS"
        elif receipt_ok and source_exists:
            status = "WARN"
        else:
            status = "FAIL"

        controls.append(
            {
                "control_id": spec["control_id"],
                "framework": spec["framework"],
                "clause": spec["clause"],
                "title": spec["title"],
                "defense_component": spec["defense_component"],
                "source_path": spec["source_path"],
                "receipt_path": receipt_rel,
                "evidence_ids": ev_ids,
                "receipt_sha256": str(receipt_meta.get("sha256") or ""),
                "receipt_verified": receipt_ok,
                "status": status,
                "verification_cmd": spec["verification_cmd"],
                "rationale": spec["rationale"],
            }
        )

    by_framework: dict[str, dict[str, Any]] = {}
    for fw in FRAMEWORKS:
        fw_controls = [c for c in controls if c["framework"] == fw]
        fw_passed = sum(1 for c in fw_controls if c["status"] == "PASS")
        by_framework[fw] = {
            "total": len(fw_controls),
            "passed": fw_passed,
            "pass_rate": round(fw_passed / max(1, len(fw_controls)), 4),
        }

    controls_total = len(controls)
    controls_passed = sum(1 for c in controls if c["status"] == "PASS")
    receipts_total = len(receipts)
    receipts_verified = sum(1 for r in receipts.values() if r.get("verified"))

    payload: dict[str, Any] = {
        "repository": "mehtama1234/ai-engineering-portfolio",
        "frameworks": list(FRAMEWORKS),
        "summary": {
            "controls_total": controls_total,
            "controls_passed": controls_passed,
            "pass_rate": round(controls_passed / max(1, controls_total), 4),
            "by_framework": by_framework,
            "receipts_verified": receipts_verified,
            "receipts_total": receipts_total,
        },
        "sandbox_metadata": sandbox_info,
        "receipts": receipts,
        "controls": controls,
    }

    leaves = [canonical_sha256(c) for c in controls]
    pack: dict[str, Any] = {
        "contract": CONTRACT_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "payload": payload,
        "attestation": {
            "algorithm": "SHA-256",
            "payload_sha256": canonical_sha256(payload),
            "merkle_root": compute_merkle_root(leaves),
            "leaf_count": len(leaves),
        },
    }

    if write_path is not None:
        out = Path(write_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(pack, indent=2) + "\n", encoding="utf-8")

    return pack


def verify_compliance_pack(pack: dict[str, Any]) -> tuple[bool, list[str]]:
    """Verify cryptographic integrity (SHA-256 + Merkle root) and control status."""
    errors: list[str] = []
    if not isinstance(pack, dict):
        return False, ["pack_not_a_dict"]

    if pack.get("contract") != CONTRACT_VERSION:
        errors.append("invalid_contract")

    payload = pack.get("payload")
    att = pack.get("attestation")
    if not isinstance(payload, dict):
        errors.append("missing_payload")
        return False, errors
    if not isinstance(att, dict):
        errors.append("missing_attestation")
        return False, errors

    expected_payload_sha = canonical_sha256(payload)
    if att.get("payload_sha256") != expected_payload_sha:
        errors.append("payload_sha256_mismatch")

    controls = payload.get("controls")
    if not isinstance(controls, list) or not controls:
        errors.append("empty_controls")
        return False, errors

    leaves = [canonical_sha256(c) for c in controls]
    expected_merkle = compute_merkle_root(leaves)
    if att.get("merkle_root") != expected_merkle:
        errors.append("merkle_root_mismatch")
    if att.get("leaf_count") != len(leaves):
        errors.append("leaf_count_mismatch")

    summary = payload.get("summary") or {}
    actual_passed = sum(1 for c in controls if isinstance(c, dict) and c.get("status") == "PASS")
    if summary.get("controls_total") != len(controls):
        errors.append("controls_total_mismatch")
    if summary.get("controls_passed") != actual_passed:
        errors.append("controls_passed_mismatch")

    for ctrl in controls:
        if not isinstance(ctrl, dict):
            errors.append("invalid_control_entry")
            continue
        cid = str(ctrl.get("control_id") or "unknown")
        if not ctrl.get("receipt_verified"):
            errors.append(f"unverified_receipt:{cid}")
        if ctrl.get("status") != "PASS":
            errors.append(f"control_not_passing:{cid}:{ctrl.get('status')}")

    return (len(errors) == 0), errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="export-audit",
        description="Build or verify the SHA-256 + Merkle-signed NIST/OWASP/EU AI Act compliance pack.",
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=COMPLIANCE_PACK_PATH,
        help="Destination path for COMPLIANCE_PACK.json (default: reports/COMPLIANCE_PACK.json).",
    )
    ap.add_argument(
        "--verify",
        type=Path,
        default=None,
        help="Verify an existing COMPLIANCE_PACK.json file and exit.",
    )
    ap.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output.",
    )
    args = ap.parse_args(argv)

    if args.verify is not None:
        if not args.verify.exists():
            msg = {"verified": False, "errors": [f"file_not_found:{args.verify}"]}
            if args.json:
                print(json.dumps(msg, indent=2))
            else:
                print(f"Compliance Pack FAIL: file not found: {args.verify}", file=sys.stderr)
            return 1
        try:
            data = json.loads(args.verify.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            msg = {"verified": False, "errors": [f"invalid_json:{type(exc).__name__}"]}
            if args.json:
                print(json.dumps(msg, indent=2))
            else:
                print(
                    f"Compliance Pack FAIL: invalid JSON ({type(exc).__name__}): {args.verify}",
                    file=sys.stderr,
                )
            return 1
        if not isinstance(data, dict):
            msg = {"verified": False, "errors": ["invalid_json:expected_object"]}
            if args.json:
                print(json.dumps(msg, indent=2))
            else:
                print(f"Compliance Pack FAIL: expected JSON object: {args.verify}", file=sys.stderr)
            return 1
        ok, errs = verify_compliance_pack(data)
        att = data.get("attestation") or {}
        summary = (data.get("payload") or {}).get("summary") or {}
        if args.json:
            print(
                json.dumps(
                    {
                        "verified": ok,
                        "errors": errs,
                        "controls_passed": summary.get("controls_passed", 0),
                        "controls_total": summary.get("controls_total", 0),
                        "payload_sha256": att.get("payload_sha256", ""),
                        "merkle_root": att.get("merkle_root", ""),
                    },
                    indent=2,
                )
            )
        else:
            status = "PASS" if ok else "FAIL"
            print(
                f"Compliance Pack Verify {status}: "
                f"{summary.get('controls_passed', 0)}/{summary.get('controls_total', 0)} controls | "
                f"sha256={str(att.get('payload_sha256', ''))[:16]} | "
                f"merkle={str(att.get('merkle_root', ''))[:16]}"
            )
            if errs:
                print(f"Errors: {', '.join(errs)}", file=sys.stderr)
        return 0 if ok else 1

    pack = build_compliance_pack(write_path=args.out)
    ok, errs = verify_compliance_pack(pack)
    summary = pack["payload"]["summary"]
    att = pack["attestation"]
    if args.json:
        print(
            json.dumps(
                {
                    "verified": ok,
                    "errors": errs,
                    "out": str(args.out),
                    "summary": summary,
                    "attestation": att,
                },
                indent=2,
            )
        )
    else:
        status = "PASS" if ok else "FAIL"
        print(
            f"Compliance Pack Export {status}: "
            f"{summary['controls_passed']}/{summary['controls_total']} controls across {len(FRAMEWORKS)} frameworks | "
            f"{summary['receipts_verified']}/{summary['receipts_total']} receipts verified | "
            f"sha256={att['payload_sha256'][:16]} | merkle={att['merkle_root'][:16]} -> {args.out}"
        )
        if errs:
            print(f"Errors: {', '.join(errs)}", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
