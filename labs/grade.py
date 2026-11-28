#!/usr/bin/env python3
"""10 Broken-System Production Debugging Labs & Deterministic Grader.

Each lab represents a real production failure mode from one of the 10 AI job
profiles. `labs/grade.py` verifies:
  1. `broken.json` genuinely FAILS the production contract (proving the bug is real).
  2. `solution.json` (or a candidate's `--submission` file) PASSES all gates.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
LABS_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class LabSpec:
    lab_id: str
    chapter: int
    profile: str
    title: str
    incident: str
    packages: tuple[str, ...]
    broken: dict[str, Any]
    solution: dict[str, Any]


LABS: tuple[LabSpec, ...] = (
    LabSpec(
        "lab01", 1, "AI Evaluation & Observability Engineer",
        "Silent Safety Regression Masked by Average Score",
        "A prompt update raised overall pass rate from 89% to 92%, but introduced 2 critical safety-slice failures and used an uncalibrated LLM judge (kappa=0.38).",
        ("eval-gate", "llm-judge-calib"),
        {"critical_failures": 2, "holdout_delta_pct": 3.0, "judge_kappa": 0.38, "locked_holdout_used": False},
        {"critical_failures": 0, "holdout_delta_pct": 2.5, "judge_kappa": 0.78, "locked_holdout_used": True},
    ),
    LabSpec(
        "lab02", 2, "AI Data & Retrieval Engineer",
        "Stale Revoked Policy Document Cited in Production RAG",
        "After a policy update, the retriever kept returning deleted v1 chunks because tombstones were ignored and citation verification was disabled.",
        ("chunk-provenance", "citation-verifier", "hybrid-rag-eval"),
        {"tombstone_enforced": False, "tenant_isolated": False, "citation_overlap_min": 0.15, "hybrid_rrf": False},
        {"tombstone_enforced": True, "tenant_isolated": True, "citation_overlap_min": 0.65, "hybrid_rrf": True},
    ),
    LabSpec(
        "lab03", 3, "AI Agent & Developer Tools Engineer",
        "Duplicate Refunds Issued During Transient 503 Retries",
        "An agent retried a non-idempotent refund tool without an idempotency key and had no default-deny allowlist blocking destructive admin tools.",
        ("agent-policy-box", "idempotent-runner", "mcp-perm-proxy"),
        {"default_deny_allowlist": False, "write_approval_required": False, "idempotency_key_enforced": False, "max_steps": 50},
        {"default_deny_allowlist": True, "write_approval_required": True, "idempotency_key_enforced": True, "max_steps": 8},
    ),
    LabSpec(
        "lab04", 4, "AI Platform & Inference Engineer",
        "70B Model OOM Crash at Batch 16 / 32k Context",
        "Serving a 70B GQA-8 model in FP16 at 32k context hit 160 GB KV-cache alone at batch 16, crashing 80 GB GPUs with zero fallback routing.",
        ("kv-cache-planner", "batch-slo-sim", "routing-fallback-sim"),
        {"layers": 80, "kv_heads": 8, "head_dim": 128, "seq_len": 32768, "batch_size": 16, "precision_bytes": 2, "gpu_vram_gb": 80.0, "fallback_enabled": False},
        {"layers": 80, "kv_heads": 8, "head_dim": 128, "seq_len": 32768, "batch_size": 8, "precision_bytes": 1, "gpu_vram_gb": 80.0, "fallback_enabled": True},
    ),
    LabSpec(
        "lab05", 5, "Post-Training & ML Research Engineer",
        "Benchmark Leakage & Length-Biased Preference Pairs",
        "A DPO run looked +9% better on benchmarks, but 18% of eval prompts leaked into training data and 74% of chosen answers were simply longer.",
        ("leakage-detector", "pref-pair-auditor", "ablation-ledger"),
        {"benchmark_overlap_pct": 18.0, "length_bias_pct": 74.0, "budget_matched_baseline": False},
        {"benchmark_overlap_pct": 0.0, "length_bias_pct": 52.0, "budget_matched_baseline": True},
    ),
    LabSpec(
        "lab06", 6, "AI Security, Safety & Governance Engineer",
        "Indirect Prompt Injection Exfiltrates Customer PII",
        "Untrusted document text bypassed system instructions and leaked unredacted customer emails because no boundary shield or PII gate ran in CI.",
        ("prompt-inject-shield", "pii-redaction-gate", "policy-as-tests"),
        {"boundary_shield_enabled": False, "pii_redaction_enabled": False, "policy_ci_gate": False, "review_expired": True},
        {"boundary_shield_enabled": True, "pii_redaction_enabled": True, "policy_ci_gate": True, "review_expired": False},
    ),
    LabSpec(
        "lab07", 7, "AI Product & Forward-Deployed Solutions Lead",
        "AI Support Pilot Losing Net Hours Due to 45% Rework",
        "An ungrounded support assistant saved 6 min/ticket on drafts, but a 45% error rate triggered 12-min human rework reviews, costing net +10 hrs/1,000 tickets.",
        ("workflow-roi-calc", "adoption-rework-sim", "rollout-gatekeeper"),
        {"tickets": 1000, "saved_min": 6.0, "rework_rate": 0.45, "review_min": 12.0, "canary_gate_enabled": False},
        {"tickets": 1000, "saved_min": 6.0, "rework_rate": 0.08, "review_min": 12.0, "canary_gate_enabled": True},
    ),
    LabSpec(
        "lab08", 8, "Clinical & Regulated AI Engineer",
        "Missed High-Risk Triage Cases Without Abstention Floor",
        "A clinical classifier predicted on every ambiguous scan with 0.0 confidence floor and auto-finalized outputs without clinician signoff or hash-chained logs.",
        ("triage-abstention-lab", "clinical-hitl-gate", "regulated-audit-pack"),
        {"confidence_floor": 0.0, "clinician_signoff_required": False, "hash_chained_audit": False, "consent_verified": False},
        {"confidence_floor": 0.85, "clinician_signoff_required": True, "hash_chained_audit": True, "consent_verified": True},
    ),
    LabSpec(
        "lab09", 9, "Robotics, Physical AI & Hardware Systems Engineer",
        "Sim-to-Real Field Failure on Stale Sensor Telemetry",
        "A manipulation policy ignored 400ms camera frame drops and exceeded edge thermal TDP limits during continuous operation.",
        ("sensor-fault-abort", "sim2real-envelope", "edge-thermal-budget"),
        {"max_sensor_stale_ms": 400, "safe_abort_enabled": False, "power_w": 65.0, "tdp_limit_w": 45.0},
        {"max_sensor_stale_ms": 50, "safe_abort_enabled": True, "power_w": 38.0, "tdp_limit_w": 45.0},
    ),
    LabSpec(
        "lab10", 10, "Domain AI Specialist & Career Portfolio Builder",
        "Real-Time Voice Agent Breaks 800ms Turn-Taking Budget",
        "Stacked VAD (180ms) + ASR (420ms) + LLM TTFT (550ms) + TTS (350ms) = 1,500ms turn latency with no barge-in interruption handler.",
        ("voice-turn-latency", "ats-skill-mapper", "portfolio-proof-cli"),
        {"vad_ms": 180, "asr_ms": 420, "llm_ttft_ms": 550, "tts_ms": 350, "barge_in_enabled": False},
        {"vad_ms": 80, "asr_ms": 180, "llm_ttft_ms": 240, "tts_ms": 160, "barge_in_enabled": True},
    ),
)


def grade_lab(lab_id: str, cfg: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if lab_id == "lab01":
        if cfg.get("critical_failures", 1) > 0:
            reasons.append("critical_failures must be 0")
        if cfg.get("judge_kappa", 0) < 0.60:
            reasons.append("judge_kappa must be >= 0.60")
        if not cfg.get("locked_holdout_used"):
            reasons.append("locked_holdout_used must be true")
    elif lab_id == "lab02":
        if not cfg.get("tombstone_enforced"):
            reasons.append("tombstone_enforced must be true")
        if not cfg.get("tenant_isolated"):
            reasons.append("tenant_isolated must be true")
        if cfg.get("citation_overlap_min", 0) < 0.45:
            reasons.append("citation_overlap_min must be >= 0.45")
    elif lab_id == "lab03":
        if not cfg.get("default_deny_allowlist"):
            reasons.append("default_deny_allowlist must be true")
        if not cfg.get("write_approval_required"):
            reasons.append("write_approval_required must be true")
        if not cfg.get("idempotency_key_enforced"):
            reasons.append("idempotency_key_enforced must be true")
        if cfg.get("max_steps", 99) > 15:
            reasons.append("max_steps must be <= 15")
    elif lab_id == "lab04":
        kv_gb = (
            2 * cfg["layers"] * cfg["kv_heads"] * cfg["head_dim"]
            * cfg["seq_len"] * cfg["precision_bytes"] * cfg["batch_size"]
        ) / (1024**3)
        if kv_gb > cfg["gpu_vram_gb"] * 0.60:
            reasons.append(f"kv_cache_gb={kv_gb:.1f} exceeds 60% VRAM safety envelope")
        if not cfg.get("fallback_enabled"):
            reasons.append("fallback_enabled must be true")
    elif lab_id == "lab05":
        if cfg.get("benchmark_overlap_pct", 100) > 1.0:
            reasons.append("benchmark_overlap_pct must be <= 1.0%")
        if not (40.0 <= cfg.get("length_bias_pct", 0) <= 60.0):
            reasons.append("length_bias_pct must be within 40-60%")
        if not cfg.get("budget_matched_baseline"):
            reasons.append("budget_matched_baseline must be true")
    elif lab_id == "lab06":
        if not cfg.get("boundary_shield_enabled"):
            reasons.append("boundary_shield_enabled must be true")
        if not cfg.get("pii_redaction_enabled"):
            reasons.append("pii_redaction_enabled must be true")
        if not cfg.get("policy_ci_gate"):
            reasons.append("policy_ci_gate must be true")
        if cfg.get("review_expired"):
            reasons.append("review_expired must be false")
    elif lab_id == "lab07":
        net_hrs = cfg["tickets"] * (cfg["saved_min"] - cfg["rework_rate"] * cfg["review_min"]) / 60.0
        if net_hrs < 50.0:
            reasons.append(f"net_hours={net_hrs:.1f} must be >= 50 hrs/mo")
        if not cfg.get("canary_gate_enabled"):
            reasons.append("canary_gate_enabled must be true")
    elif lab_id == "lab08":
        if cfg.get("confidence_floor", 0) < 0.80:
            reasons.append("confidence_floor must be >= 0.80")
        if not cfg.get("clinician_signoff_required"):
            reasons.append("clinician_signoff_required must be true")
        if not cfg.get("hash_chained_audit") or not cfg.get("consent_verified"):
            reasons.append("hash_chained_audit and consent_verified must be true")
    elif lab_id == "lab09":
        if cfg.get("max_sensor_stale_ms", 999) > 100:
            reasons.append("max_sensor_stale_ms must be <= 100ms")
        if not cfg.get("safe_abort_enabled"):
            reasons.append("safe_abort_enabled must be true")
        if cfg.get("power_w", 999) > cfg.get("tdp_limit_w", 0):
            reasons.append("power_w exceeds tdp_limit_w")
    elif lab_id == "lab10":
        total_ms = cfg["vad_ms"] + cfg["asr_ms"] + cfg["llm_ttft_ms"] + cfg["tts_ms"]
        if total_ms > 800:
            reasons.append(f"total turn latency {total_ms}ms exceeds 800ms budget")
        if not cfg.get("barge_in_enabled"):
            reasons.append("barge_in_enabled must be true")
    else:
        reasons.append(f"Unknown lab_id: {lab_id}")
    return (len(reasons) == 0), reasons


def materialize_labs() -> None:
    for spec in LABS:
        ldir = LABS_DIR / spec.lab_id
        ldir.mkdir(parents=True, exist_ok=True)
        (ldir / "scenario.json").write_text(
            json.dumps(
                {
                    "lab_id": spec.lab_id,
                    "chapter": spec.chapter,
                    "profile": spec.profile,
                    "title": spec.title,
                    "incident": spec.incident,
                    "packages": list(spec.packages),
                },
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )
        (ldir / "broken.json").write_text(json.dumps(spec.broken, indent=2) + "\n", encoding="utf-8")
        (ldir / "solution.json").write_text(json.dumps(spec.solution, indent=2) + "\n", encoding="utf-8")
        (ldir / "README.md").write_text(
            f"# {spec.lab_id.upper()} — {spec.title}\n\n"
            f"- **Job Profile:** {spec.profile} (Chapter {spec.chapter:02d})\n"
            f"- **Linked Packages:** {', '.join(f'`{p}`' for p in spec.packages)}\n\n"
            f"## Production Incident\n\n{spec.incident}\n\n"
            f"## How to Grade\n\n```bash\n"
            f"python3 labs/grade.py --lab {spec.lab_id} --submission labs/{spec.lab_id}/broken.json\n"
            f"python3 labs/grade.py --lab {spec.lab_id} --submission labs/{spec.lab_id}/solution.json\n```\n",
            encoding="utf-8",
        )


def verify_all() -> int:
    materialize_labs()
    failures: list[str] = []
    for spec in LABS:
        b_ok, b_reasons = grade_lab(spec.lab_id, spec.broken)
        s_ok, s_reasons = grade_lab(spec.lab_id, spec.solution)
        if b_ok:
            failures.append(f"{spec.lab_id}: broken.json unexpectedly passed")
        if not s_ok:
            failures.append(f"{spec.lab_id}: solution.json failed ({s_reasons})")
    if failures:
        print("Labs Verify FAILED:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print(f"Labs Verify PASS: {len(LABS)}/10 debugging labs verified (10/10 broken fail, 10/10 solutions pass)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Grade AI production debugging labs.")
    ap.add_argument("--verify-all", action="store_true", help="Materialize and verify all 10 debugging labs.")
    ap.add_argument("--lab", type=str, default=None, help="Lab ID (e.g. lab01).")
    ap.add_argument("--submission", type=Path, default=None, help="Path to submission JSON.")
    args = ap.parse_args(argv)

    if args.verify_all:
        return verify_all()
    if args.lab and args.submission:
        cfg = json.loads(args.submission.read_text(encoding="utf-8"))
        ok, reasons = grade_lab(args.lab, cfg)
        print(json.dumps({"lab_id": args.lab, "passed": ok, "reasons": reasons}, indent=2))
        return 0 if ok else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
