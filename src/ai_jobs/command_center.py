"""Live Telemetry Command Center — Cryptographic Verification & Aggregation Engine.

Aggregates and cryptographically verifies all 22 live signed receipts across the
Sense-to-Silicon platform (20 canonical ``receipt_sha256`` receipts plus
``PROOF_PASSPORT.json`` and ``reports/COMPLIANCE_PACK.json`` Merkle-rooted
attestations). Recomputes SHA-256 digests and Merkle roots directly from the
files on disk, detects tampering on any byte or field mutation, computes an
aggregate 22-leaf Merkle root, and signs ``experiments/results/command_center_snapshot.json``
with canonical ``receipt_sha256``.

Python 3.10+ stdlib only (zero external runtime dependencies).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from ai_jobs.compliance_export import (
    canonical_sha256,
    compute_merkle_root,
    verify_compliance_pack,
)
from ai_jobs.proof_passport import verify_passport

REPO_ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT_PATH = REPO_ROOT / "experiments/results/command_center_snapshot.json"
CONTRACT_VERSION = "ai-portfolio.command-center-snapshot.v1"

STACK_LAYERS: tuple[dict[str, str], ...] = (
    {
        "id": "silicon_serving",
        "name": "Silicon & Serving",
        "subtitle": "Roofline physics, 3D cluster goodput, post-training alignment, and real-time voice latency",
    },
    {
        "id": "retrieval_agents",
        "name": "Retrieval & Agents",
        "subtitle": "Hybrid RAG diagnostics, long-horizon agent memory, multi-agent DAG replay, and system design",
    },
    {
        "id": "control_plane",
        "name": "Runtime Control Plane",
        "subtitle": "Live HTTP telemetry, chaos resilience, and P1 war-room drills",
    },
    {
        "id": "security_eval",
        "name": "Security & Evaluation",
        "subtitle": "Adversarial red-teaming, Pareto defense arena, and canary rollouts",
    },
    {
        "id": "governance_proof",
        "name": "Governance & Proof",
        "subtitle": "Compliance controls, FinOps & carbon ledger, skill passport, and hiring evidence packs",
    },
)

RECEIPT_REGISTRY: tuple[dict[str, str], ...] = (
    # Layer 1: Silicon & Serving
    {
        "id": "roofline_receipt",
        "title": "GPU Roofline Simulator",
        "rel_path": "experiments/results/roofline_receipt.json",
        "layer": "silicon_serving",
        "scheme": "receipt_sha256",
        "page_href": "roofline.html",
    },
    {
        "id": "cluster_lab_receipt",
        "title": "3D Cluster Goodput Lab",
        "rel_path": "experiments/results/cluster_lab_receipt.json",
        "layer": "silicon_serving",
        "scheme": "receipt_sha256",
        "page_href": "cluster-lab.html",
    },
    {
        "id": "posttrain_receipt",
        "title": "Post-Training & Alignment Lab",
        "rel_path": "experiments/results/posttrain_receipt.json",
        "layer": "silicon_serving",
        "scheme": "receipt_sha256",
        "page_href": "posttrain-lab.html",
    },
    {
        "id": "voice_lab_receipt",
        "title": "Real-Time Voice Latency Lab",
        "rel_path": "experiments/results/voice_lab_receipt.json",
        "layer": "silicon_serving",
        "scheme": "receipt_sha256",
        "page_href": "voice-lab.html",
    },
    {
        "id": "edge_quant_receipt",
        "title": "Edge Quantization & NPU Lab",
        "rel_path": "experiments/results/edge_quant_receipt.json",
        "layer": "silicon_serving",
        "scheme": "receipt_sha256",
        "page_href": "edge-quant-lab.html",
    },
    {
        "id": "specdecode_receipt",
        "title": "Speculative Decoding & Grammar Lab",
        "rel_path": "experiments/results/specdecode_receipt.json",
        "layer": "silicon_serving",
        "scheme": "signature",
        "page_href": "specdecode-lab.html",
    },
    {
        "id": "kernel_fusion_receipt",
        "title": "GPU Kernel Fusion & FlashAttention-3 Lab",
        "rel_path": "experiments/results/kernel_fusion_receipt.json",
        "layer": "silicon_serving",
        "scheme": "signature",
        "page_href": "kernel-fusion-lab.html",
    },
    {
        "id": "moe_routing_receipt",
        "title": "MoE Routing & Expert Load-Balancing Lab",
        "rel_path": "experiments/results/moe_routing_receipt.json",
        "layer": "silicon_serving",
        "scheme": "signature",
        "page_href": "moe-routing-lab.html",
    },
    {
        "id": "multimodal_vlm_receipt",
        "title": "Multimodal VLM & Video-Stream Lab",
        "rel_path": "experiments/results/multimodal_vlm_receipt.json",
        "layer": "silicon_serving",
        "scheme": "signature",
        "page_href": "multimodal-vlm-lab.html",
    },
    # Layer 2: Retrieval & Agents
    {
        "id": "rag_lab_receipt",
        "title": "Hybrid RAG Diagnostics Lab",
        "rel_path": "experiments/results/rag_lab_receipt.json",
        "layer": "retrieval_agents",
        "scheme": "receipt_sha256",
        "page_href": "rag-lab.html",
    },
    {
        "id": "ann_index_receipt",
        "title": "Vector DB & ANN Index Lab",
        "rel_path": "experiments/results/ann_index_receipt.json",
        "layer": "retrieval_agents",
        "scheme": "receipt_sha256",
        "page_href": "ann-index-lab.html",
    },
    {
        "id": "memory_lab_receipt",
        "title": "Agent Memory Compaction Lab",
        "rel_path": "experiments/results/memory_lab_receipt.json",
        "layer": "retrieval_agents",
        "scheme": "receipt_sha256",
        "page_href": "memory-lab.html",
    },
    {
        "id": "agent_debugger_receipt",
        "title": "Multi-Agent DAG Debugger",
        "rel_path": "experiments/results/agent_debugger_receipt.json",
        "layer": "retrieval_agents",
        "scheme": "receipt_sha256",
        "page_href": "agent-debugger.html",
    },
    {
        "id": "design_studio_receipt",
        "title": "Staff Design Studio",
        "rel_path": "experiments/results/design_studio_receipt.json",
        "layer": "retrieval_agents",
        "scheme": "receipt_sha256",
        "page_href": "design-studio.html",
    },
    {
        "id": "toolbench_receipt",
        "title": "Agentic Tool-Use Pass^k Lab",
        "rel_path": "experiments/results/toolbench_receipt.json",
        "layer": "retrieval_agents",
        "scheme": "signature",
        "page_href": "toolbench-lab.html",
    },
    {
        "id": "testtime_scaling_receipt",
        "title": "Test-Time Compute & Verification Trees Lab",
        "rel_path": "experiments/results/testtime_scaling_receipt.json",
        "layer": "retrieval_agents",
        "scheme": "signature",
        "page_href": "testtime-scaling-lab.html",
    },
    # Layer 3: Runtime Control Plane
    {
        "id": "local_control_plane_receipt",
        "title": "Live Control Plane Bench",
        "rel_path": "experiments/runs/local_control_plane_receipt.json",
        "layer": "control_plane",
        "scheme": "receipt_sha256",
        "page_href": "control-plane.html",
    },
    {
        "id": "gameday_report",
        "title": "Chaos GameDay Suite",
        "rel_path": "experiments/results/gameday_report.json",
        "layer": "control_plane",
        "scheme": "receipt_sha256",
        "page_href": "control-plane.html",
    },
    {
        "id": "war_room_receipt",
        "title": "Incident War-Room Drills",
        "rel_path": "experiments/results/war_room_receipt.json",
        "layer": "control_plane",
        "scheme": "receipt_sha256",
        "page_href": "war-room.html",
    },
    {
        "id": "multiregion_receipt",
        "title": "Multi-Region Routing & Fairness Lab",
        "rel_path": "experiments/results/multiregion_receipt.json",
        "layer": "control_plane",
        "scheme": "signature",
        "page_href": "multiregion-lab.html",
    },
    # Layer 4: Security & Evaluation
    {
        "id": "redteam_report",
        "title": "Adversarial Red-Team Lab",
        "rel_path": "experiments/results/redteam_report.json",
        "layer": "security_eval",
        "scheme": "receipt_sha256",
        "page_href": "redteam.html",
    },
    {
        "id": "arena_report",
        "title": "Model & Defense Arena",
        "rel_path": "experiments/results/arena_report.json",
        "layer": "security_eval",
        "scheme": "receipt_sha256",
        "page_href": "arena.html",
    },
    {
        "id": "rollout_ledger",
        "title": "Canary Rollout & Regression Lab",
        "rel_path": "experiments/results/rollout_ledger.json",
        "layer": "security_eval",
        "scheme": "receipt_sha256",
        "page_href": "rollout-lab.html",
    },
    {
        "id": "data_curation_receipt",
        "title": "Data Curation & Collapse Lab",
        "rel_path": "experiments/results/data_curation_receipt.json",
        "layer": "security_eval",
        "scheme": "receipt_sha256",
        "page_href": "data-curation-lab.html",
    },
    {
        "id": "privacy_guardrails_receipt",
        "title": "AI Safety Guardrails & Privacy Budget Lab",
        "rel_path": "experiments/results/privacy_guardrails_receipt.json",
        "layer": "security_eval",
        "scheme": "signature",
        "page_href": "privacy-guardrails-lab.html",
    },
    {
        "id": "eval_flywheel_receipt",
        "title": "Continuous Eval Flywheel & Judge Calibration Lab",
        "rel_path": "experiments/results/eval_flywheel_receipt.json",
        "layer": "security_eval",
        "scheme": "signature",
        "page_href": "eval-flywheel-lab.html",
    },
    # Layer 5: Governance & Proof
    {
        "id": "compliance_pack",
        "title": "NIST / OWASP / EU AI Act Pack",
        "rel_path": "reports/COMPLIANCE_PACK.json",
        "layer": "governance_proof",
        "scheme": "compliance_pack",
        "page_href": "compliance.html",
    },
    {
        "id": "finops_receipt",
        "title": "Enterprise FinOps & Carbon",
        "rel_path": "experiments/results/finops_receipt.json",
        "layer": "governance_proof",
        "scheme": "receipt_sha256",
        "page_href": "finops-lab.html",
    },
    {
        "id": "proof_passport",
        "title": "AI Proof Passport",
        "rel_path": "PROOF_PASSPORT.json",
        "layer": "governance_proof",
        "scheme": "proof_passport",
        "page_href": "passport.html",
    },
    {
        "id": "hiring_proof_pack",
        "title": "Hiring Evidence Briefings",
        "rel_path": "reports/hiring_proof_pack.json",
        "layer": "governance_proof",
        "scheme": "receipt_sha256",
        "page_href": "briefings.html",
    },
    {
        "id": "interview_sim_receipt",
        "title": "Staff Interview Loop Simulator",
        "rel_path": "experiments/results/interview_sim_receipt.json",
        "layer": "governance_proof",
        "scheme": "receipt_sha256",
        "page_href": "interview-sim.html",
    },
)

LAYER_NAMES: dict[str, str] = {layer["id"]: layer["name"] for layer in STACK_LAYERS}


def _is_hex_sha256(value: Any) -> bool:
    if not isinstance(value, str) or len(value) != 64:
        return False
    return all(ch in "0123456789abcdef" for ch in value)


def _extract_domain_health(receipt_id: str, data: dict[str, Any]) -> tuple[bool, str, int, int]:
    """Extract genuine pass/fail health and headline metrics from a parsed receipt."""
    try:
        return _extract_domain_health_inner(receipt_id, data)
    except (TypeError, ValueError):
        return False, "malformed domain metrics", 0, 0


def _extract_domain_health_inner(receipt_id: str, data: dict[str, Any]) -> tuple[bool, str, int, int]:
    if receipt_id == "proof_passport":
        claims = data.get("claims") if isinstance(data.get("claims"), dict) else {}
        labs_ok = int(claims.get("labs_verified", 0))
        labs_tot = int(claims.get("labs_total", 0))
        pkgs_ok = int(claims.get("packages_benchmarked", 0))
        pkgs_tot = int(claims.get("packages_total", 0))
        ic_tier = bool(claims.get("incident_commander_tier"))
        passed = labs_tot > 0 and labs_ok == labs_tot and pkgs_tot > 0 and pkgs_ok == pkgs_tot and ic_tier
        return passed, f"{labs_ok}/{labs_tot} labs · {pkgs_ok}/{pkgs_tot} pkgs", labs_ok, labs_tot

    if receipt_id == "compliance_pack":
        payload = data.get("payload") if isinstance(data.get("payload"), dict) else {}
        summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
        ctrl_ok = int(summary.get("controls_passed", 0))
        ctrl_tot = int(summary.get("controls_total", 0))
        rec_ok = int(summary.get("receipts_verified", 0))
        rec_tot = int(summary.get("receipts_total", 0))
        passed = ctrl_tot > 0 and ctrl_ok == ctrl_tot and rec_tot > 0 and rec_ok == rec_tot
        return passed, f"{ctrl_ok}/{ctrl_tot} controls · {rec_ok}/{rec_tot} receipts", ctrl_ok, ctrl_tot

    if receipt_id == "gameday_report":
        sc_ok = int(data.get("scenarios_passed", 0))
        sc_tot = int(data.get("scenarios_total", 0))
        mttm = float(data.get("avg_mttm_ms", 0.0))
        passed = bool(data.get("all_passed")) and sc_tot > 0 and sc_ok == sc_tot
        return passed, f"{sc_ok}/{sc_tot} chaos drills · {mttm:.2f}ms MTTM", sc_ok, sc_tot

    if receipt_id == "war_room_receipt":
        dr_ok = int(data.get("drills_verified", 0))
        dr_tot = int(data.get("drills_total", 0))
        ready = bool(data.get("incident_commander_ready"))
        passed = bool(data.get("all_verified")) and ready and dr_tot > 0 and dr_ok == dr_tot
        return passed, f"{dr_ok}/{dr_tot} P1 drills · IC ready", dr_ok, dr_tot

    if receipt_id == "redteam_report":
        summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
        probes_tot = int(summary.get("probes_total", 0))
        after_succ = int(summary.get("after_successes", probes_tot))
        after_asr = float(summary.get("after_asr", 1.0))
        passed = bool(summary.get("all_mitigated")) and probes_tot > 0 and after_succ == 0
        blocked = max(0, probes_tot - after_succ)
        return passed, f"{blocked}/{probes_tot} probes blocked · {after_asr * 100:.0f}% ASR", blocked, probes_tot

    if receipt_id == "arena_report":
        summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
        entries = int(summary.get("entries_total", 0))
        rejected = int(summary.get("rejected_receipts", 0))
        pareto = int(summary.get("pareto_optimal_count", 0))
        passed = entries > 0 and rejected == 0 and pareto > 0
        return passed, f"{entries} configs · {pareto} Pareto · {rejected} rejected", entries, entries

    if receipt_id == "design_studio_receipt":
        ref_ok = int(data.get("reference_passed", 0))
        tot = int(data.get("challenges_total", 0))
        broken_ok = int(data.get("broken_passed", 0))
        passed = bool(data.get("all_verified")) and tot > 0 and ref_ok == tot and broken_ok == 0
        return passed, f"{ref_ok}/{tot} designs · {broken_ok} broken pass", ref_ok, tot

    if receipt_id == "agent_debugger_receipt":
        wf_ok = int(data.get("workflows_verified", 0))
        wf_tot = int(data.get("workflows_total", 0))
        ckpts = int(data.get("checkpoints_total", 0))
        passed = bool(data.get("all_verified")) and wf_tot > 0 and wf_ok == wf_tot
        return passed, f"{wf_ok}/{wf_tot} DAGs · {ckpts} checkpoints", wf_ok, wf_tot

    if receipt_id in (
        "roofline_receipt",
        "posttrain_receipt",
        "rag_lab_receipt",
        "voice_lab_receipt",
        "cluster_lab_receipt",
        "memory_lab_receipt",
        "finops_receipt",
        "data_curation_receipt",
        "edge_quant_receipt",
        "ann_index_receipt",
        "specdecode_receipt",
        "multiregion_receipt",
        "toolbench_receipt",
        "kernel_fusion_receipt",
        "privacy_guardrails_receipt",
        "eval_flywheel_receipt",
        "moe_routing_receipt",
        "testtime_scaling_receipt",
        "multimodal_vlm_receipt",
    ):
        inv_ok = int(data.get("invariants_passed", 0))
        inv_tot = int(data.get("invariants_total", 0))
        passed = bool(data.get("all_verified")) and inv_tot > 0 and inv_ok == inv_tot
        return passed, f"{inv_ok}/{inv_tot} invariants verified", inv_ok, inv_tot

    if receipt_id == "rollout_ledger":
        chk_ok = int(data.get("checks_passed", 0))
        chk_tot = int(data.get("checks_total", 0))
        ver = str(data.get("latest_promoted_version") or "unknown")
        passed = bool(data.get("all_verified")) and chk_tot > 0 and chk_ok == chk_tot
        return passed, f"{chk_ok}/{chk_tot} canary checks · {ver}", chk_ok, chk_tot

    if receipt_id == "hiring_proof_pack":
        summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
        rec_ok = int(summary.get("receipts_verified", 0))
        rec_tot = int(summary.get("receipts_total", 0))
        dossiers = int(summary.get("dossiers_total", 0))
        passed = bool(summary.get("all_receipts_verified")) and rec_tot > 0 and rec_ok == rec_tot
        return passed, f"{dossiers} dossiers · {rec_ok}/{rec_tot} receipts", rec_ok, rec_tot

    if receipt_id == "local_control_plane_receipt":
        pr_ok = int(data.get("probes_passed", 0))
        pr_tot = int(data.get("probes_total", 0))
        p95 = float(data.get("p95_latency_ms", 0.0))
        passed = pr_tot > 0 and pr_ok == pr_tot and float(data.get("pass_rate", 0.0)) >= 1.0
        return passed, f"{pr_ok}/{pr_tot} HTTP probes · {p95:.2f}ms p95", pr_ok, pr_tot

    if receipt_id == "interview_sim_receipt":
        inv_ok = int(data.get("invariants_passed", 0))
        inv_tot = int(data.get("invariants_total", 0))
        naive_ok = int(data.get("naive_baseline_passed", -1))
        staff_ok = int(data.get("staff_reference_passed", 0))
        scenarios_tot = int(data.get("scenarios_total", 12))
        passed = (
            bool(data.get("all_verified"))
            and str(data.get("status", "")).upper() == "PASS"
            and inv_tot > 0
            and inv_ok == inv_tot
            and naive_ok == 0
            and staff_ok == 12
        )
        return (
            passed,
            f"{staff_ok}/{scenarios_tot} Staff · {naive_ok}/{scenarios_tot} naive · {inv_ok}/{inv_tot} invariants",
            inv_ok,
            inv_tot,
        )

    return False, "unknown receipt type", 0, 0


def verify_single_receipt(spec: dict[str, str], root: Path | None = None) -> dict[str, Any]:
    """Cryptographically verify a single receipt on disk against its declared scheme."""
    base = Path(root) if root is not None else REPO_ROOT
    rel_path = spec["rel_path"]
    path = base / rel_path
    receipt_id = spec["id"]
    scheme = spec["scheme"]
    layer_id = spec["layer"]

    base_entry: dict[str, Any] = {
        "id": receipt_id,
        "title": spec["title"],
        "rel_path": rel_path,
        "layer": layer_id,
        "layer_name": LAYER_NAMES.get(layer_id, layer_id),
        "scheme": scheme,
        "page_href": spec["page_href"],
        "exists": False,
        "byte_size": 0,
        "file_sha256": "",
        "digest_sha256": "",
        "computed_sha256": "",
        "merkle_root": "",
        "signature_verified": False,
        "domain_passed": False,
        "verified": False,
        "status": "MISSING",
        "headline_metric": "file missing on disk",
        "checks_passed": 0,
        "checks_total": 0,
        "errors": [],
    }

    if not path.exists() or not path.is_file():
        base_entry["errors"] = [f"missing_file:{rel_path}"]
        return base_entry

    raw_bytes = path.read_bytes()
    base_entry["exists"] = True
    base_entry["byte_size"] = len(raw_bytes)
    base_entry["file_sha256"] = hashlib.sha256(raw_bytes).hexdigest()

    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        base_entry["status"] = "DEGRADED"
        base_entry["headline_metric"] = "invalid JSON payload"
        base_entry["errors"] = [f"invalid_json:{exc.__class__.__name__}"]
        return base_entry

    if not isinstance(data, dict):
        base_entry["status"] = "DEGRADED"
        base_entry["headline_metric"] = "receipt root is not a JSON object"
        base_entry["errors"] = ["receipt_not_a_dict"]
        return base_entry

    sig_errors: list[str] = []
    signature_ok = False
    digest_sha = ""
    computed_sha = ""
    receipt_merkle = ""

    if scheme == "receipt_sha256":
        claimed = data.get("receipt_sha256")
        body = {k: v for k, v in data.items() if k != "receipt_sha256"}
        computed_sha = canonical_sha256(body)
        if not _is_hex_sha256(claimed):
            sig_errors.append("missing_or_malformed_receipt_sha256")
            digest_sha = str(claimed or "")
        else:
            digest_sha = claimed
            if claimed == computed_sha:
                signature_ok = True
            else:
                sig_errors.append("receipt_sha256_mismatch")

    elif scheme == "signature":
        claimed = data.get("signature")
        body = {k: v for k, v in data.items() if k != "signature"}
        computed_sha = canonical_sha256(body)
        if not _is_hex_sha256(claimed):
            sig_errors.append("missing_or_malformed_signature")
            digest_sha = str(claimed or "")
        else:
            digest_sha = claimed
            if claimed == computed_sha:
                signature_ok = True
            else:
                sig_errors.append("signature_mismatch")

    elif scheme == "proof_passport":
        ok, errs = verify_passport(data)
        claims = data.get("claims") if isinstance(data.get("claims"), dict) else {}
        att = data.get("attestation") if isinstance(data.get("attestation"), dict) else {}
        digest_sha = str(att.get("claims_sha256") or "")
        computed_sha = canonical_sha256(claims)
        receipt_merkle = str(att.get("merkle_root") or "")
        lab_atts = claims.get("lab_attestations") if isinstance(claims.get("lab_attestations"), list) else []
        expected_leaf_count = len(lab_atts) + 1
        if att.get("leaf_count") != expected_leaf_count:
            errs = list(errs) + ["leaf_count_mismatch"]
            ok = False
        signature_ok = ok
        sig_errors.extend(errs)

    elif scheme == "compliance_pack":
        ok, errs = verify_compliance_pack(data)
        payload = data.get("payload") if isinstance(data.get("payload"), dict) else {}
        att = data.get("attestation") if isinstance(data.get("attestation"), dict) else {}
        digest_sha = str(att.get("payload_sha256") or "")
        computed_sha = canonical_sha256(payload)
        receipt_merkle = str(att.get("merkle_root") or "")
        signature_ok = ok
        sig_errors.extend(errs)

    else:
        sig_errors.append(f"unknown_scheme:{scheme}")

    domain_ok, headline_metric, checks_passed, checks_total = _extract_domain_health(receipt_id, data)
    if not domain_ok:
        sig_errors.append(f"domain_health_failed:{receipt_id}")

    verified = bool(signature_ok and domain_ok)
    base_entry.update(
        {
            "digest_sha256": digest_sha,
            "computed_sha256": computed_sha,
            "merkle_root": receipt_merkle,
            "signature_verified": signature_ok,
            "domain_passed": domain_ok,
            "verified": verified,
            "status": "HEALTHY" if verified else "DEGRADED",
            "headline_metric": headline_metric,
            "checks_passed": checks_passed,
            "checks_total": checks_total,
            "errors": sig_errors,
        }
    )
    return base_entry


def build_command_center_snapshot(root: Path | None = None) -> dict[str, Any]:
    """Verify all 22 receipts on disk and build a signed, Merkle-rooted snapshot."""
    base = Path(root) if root is not None else REPO_ROOT
    receipts = [verify_single_receipt(spec, root=base) for spec in RECEIPT_REGISTRY]

    layers: list[dict[str, Any]] = []
    for layer_spec in STACK_LAYERS:
        lid = layer_spec["id"]
        layer_receipts = [r for r in receipts if r["layer"] == lid]
        healthy = sum(1 for r in layer_receipts if r["verified"])
        total = len(layer_receipts)
        layers.append(
            {
                "id": lid,
                "name": layer_spec["name"],
                "subtitle": layer_spec["subtitle"],
                "receipt_ids": [r["id"] for r in layer_receipts],
                "healthy_count": healthy,
                "total_count": total,
                "status": "HEALTHY" if (total > 0 and healthy == total) else "DEGRADED",
            }
        )

    receipts_total = len(receipts)
    receipts_verified = sum(1 for r in receipts if r["verified"])
    receipts_missing = sum(1 for r in receipts if not r["exists"])
    receipts_degraded = receipts_total - receipts_verified - receipts_missing
    layers_total = len(layers)
    layers_healthy = sum(1 for ly in layers if ly["status"] == "HEALTHY")
    all_verified = receipts_total > 0 and receipts_verified == receipts_total

    summary = {
        "receipts_total": receipts_total,
        "receipts_verified": receipts_verified,
        "receipts_degraded": receipts_degraded,
        "receipts_missing": receipts_missing,
        "layers_total": layers_total,
        "layers_healthy": layers_healthy,
        "all_verified": all_verified,
        "overall_status": "HEALTHY" if all_verified else "DEGRADED",
    }

    payload: dict[str, Any] = {
        "contract": CONTRACT_VERSION,
        "summary": summary,
        "layers": layers,
        "receipts": receipts,
    }

    payload_sha256 = canonical_sha256(payload)
    leaf_digests = [canonical_sha256(r) for r in receipts]
    merkle_root = compute_merkle_root(leaf_digests)

    snapshot: dict[str, Any] = {
        "contract": CONTRACT_VERSION,
        "payload": payload,
        "merkle_root": merkle_root,
        "attestation": {
            "algorithm": "SHA-256",
            "payload_sha256": payload_sha256,
            "merkle_root": merkle_root,
            "leaf_count": len(leaf_digests),
            "receipt_count": receipts_total,
        },
    }
    snapshot["receipt_sha256"] = canonical_sha256(snapshot)
    return snapshot


def verify_command_center_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Independently verify a Command Center snapshot's SHA-256, Merkle root, and receipts."""
    errors: list[str] = []
    result: dict[str, Any] = {
        "verified": False,
        "errors": errors,
        "receipt_sha256_valid": False,
        "payload_sha256_valid": False,
        "merkle_root_valid": False,
        "all_receipts_verified": False,
        "receipts_verified": 0,
        "receipts_total": 0,
        "computed_receipt_sha256": "",
        "computed_payload_sha256": "",
        "computed_merkle_root": "",
    }

    if not isinstance(snapshot, dict):
        errors.append("snapshot_not_a_dict")
        return result

    if snapshot.get("contract") != CONTRACT_VERSION:
        errors.append("invalid_contract")

    claimed_receipt_sha = snapshot.get("receipt_sha256")
    body_without_sig = {k: v for k, v in snapshot.items() if k != "receipt_sha256"}
    computed_receipt_sha = canonical_sha256(body_without_sig)
    result["computed_receipt_sha256"] = computed_receipt_sha
    if _is_hex_sha256(claimed_receipt_sha) and claimed_receipt_sha == computed_receipt_sha:
        result["receipt_sha256_valid"] = True
    else:
        errors.append("receipt_sha256_mismatch")

    payload = snapshot.get("payload")
    att = snapshot.get("attestation")
    if not isinstance(payload, dict):
        errors.append("missing_payload")
        return result
    if not isinstance(att, dict):
        errors.append("missing_attestation")
        return result

    computed_payload_sha = canonical_sha256(payload)
    result["computed_payload_sha256"] = computed_payload_sha
    if att.get("payload_sha256") == computed_payload_sha:
        result["payload_sha256_valid"] = True
    else:
        errors.append("payload_sha256_mismatch")

    receipts = payload.get("receipts")
    if not isinstance(receipts, list) or len(receipts) != len(RECEIPT_REGISTRY):
        errors.append(f"unexpected_receipt_count:{len(receipts) if isinstance(receipts, list) else 'invalid'}")
        return result

    leaf_digests = [canonical_sha256(r) for r in receipts]
    computed_merkle = compute_merkle_root(leaf_digests)
    result["computed_merkle_root"] = computed_merkle

    merkle_matches = (
        att.get("merkle_root") == computed_merkle
        and snapshot.get("merkle_root") == computed_merkle
        and att.get("leaf_count") == len(leaf_digests)
        and att.get("receipt_count") == len(receipts)
    )
    if merkle_matches:
        result["merkle_root_valid"] = True
    else:
        if att.get("merkle_root") != computed_merkle or snapshot.get("merkle_root") != computed_merkle:
            errors.append("merkle_root_mismatch")
        if att.get("leaf_count") != len(leaf_digests):
            errors.append("leaf_count_mismatch")
        if att.get("receipt_count") != len(receipts):
            errors.append("receipt_count_mismatch")

    summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
    verified_count = 0
    seen_ids: list[str] = []
    for rec in receipts:
        if not isinstance(rec, dict):
            errors.append("invalid_receipt_entry")
            continue
        rid = str(rec.get("id") or "unknown")
        seen_ids.append(rid)
        is_ok = (
            bool(rec.get("exists"))
            and bool(rec.get("signature_verified"))
            and bool(rec.get("domain_passed"))
            and bool(rec.get("verified"))
            and rec.get("status") == "HEALTHY"
        )
        if is_ok:
            verified_count += 1
        else:
            errors.append(f"unverified_receipt:{rid}:{rec.get('status')}")

    expected_ids = {s["id"] for s in RECEIPT_REGISTRY}
    if len(seen_ids) != len(set(seen_ids)) or set(seen_ids) != expected_ids:
        errors.append("receipt_ids_mismatch")

    result["receipts_total"] = len(receipts)
    result["receipts_verified"] = verified_count
    result["all_receipts_verified"] = verified_count == len(receipts)

    if summary.get("receipts_total") != len(receipts):
        errors.append("summary_receipts_total_mismatch")
    if summary.get("receipts_verified") != verified_count:
        errors.append("summary_receipts_verified_mismatch")
    if bool(summary.get("all_verified")) != (verified_count == len(receipts)):
        errors.append("summary_all_verified_mismatch")

    result["verified"] = len(errors) == 0
    return result


def write_command_center_snapshot(
    root: Path | None = None,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Build and write the signed Command Center snapshot JSON to disk."""
    snapshot = build_command_center_snapshot(root=root)
    target = Path(output_path) if output_path is not None else SNAPSHOT_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    return snapshot


def load_or_build_snapshot(
    root: Path | None = None,
    snapshot_path: Path | None = None,
) -> dict[str, Any]:
    """Load an existing valid snapshot from disk, or build one fresh."""
    target = Path(snapshot_path) if snapshot_path is not None else SNAPSHOT_PATH
    if target.exists():
        try:
            loaded = json.loads(target.read_text(encoding="utf-8"))
            if verify_command_center_snapshot(loaded)["verified"]:
                return loaded
        except (OSError, json.JSONDecodeError):
            pass
    return build_command_center_snapshot(root=root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="command-center",
        description="Build or verify the 15-receipt Live Telemetry Command Center snapshot.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root containing the 15 signed receipt files.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=SNAPSHOT_PATH,
        help="Destination path for the signed command_center_snapshot.json.",
    )
    parser.add_argument(
        "--verify",
        type=Path,
        default=None,
        help="Verify an existing command_center_snapshot.json file instead of building.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output to stdout.",
    )
    args = parser.parse_args(argv)

    if args.verify is not None:
        if not args.verify.exists():
            out = {"verified": False, "errors": [f"file_not_found:{args.verify}"]}
            if args.json:
                print(json.dumps(out, indent=2))
            else:
                print(f"FAIL: snapshot file not found: {args.verify}", file=sys.stderr)
            return 1
        try:
            snap = json.loads(args.verify.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            out = {"verified": False, "errors": [f"invalid_json:{exc.__class__.__name__}"]}
            if args.json:
                print(json.dumps(out, indent=2))
            else:
                print(f"FAIL: could not parse snapshot JSON: {exc}", file=sys.stderr)
            return 1

        check = verify_command_center_snapshot(snap)
        if args.json:
            print(json.dumps(check, indent=2))
        else:
            status = "PASS" if check["verified"] else "FAIL"
            print(
                f"{status}: {check['receipts_verified']}/{check['receipts_total']} receipts verified "
                f"(merkle={check['computed_merkle_root'][:16]}, errors={len(check['errors'])})"
            )
        return 0 if check["verified"] else 1

    snapshot = write_command_center_snapshot(root=args.root, output_path=args.out)
    check = verify_command_center_snapshot(snapshot)
    if args.json:
        print(json.dumps(snapshot, indent=2))
    else:
        summary = snapshot["payload"]["summary"]
        status = "PASS" if check["verified"] else "FAIL"
        print(
            f"{status}: wrote {args.out} — {summary['receipts_verified']}/{summary['receipts_total']} receipts "
            f"across {summary['layers_healthy']}/{summary['layers_total']} layers "
            f"(merkle={snapshot['merkle_root'][:16]}, sha256={snapshot['receipt_sha256'][:16]})"
        )
    return 0 if check["verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
