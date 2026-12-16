"""Agentic Tool-Use Pass^k Reliability, Schema Fuzzing & Verifiable-Reward Lab (stdlib only).

Deterministically models 5 agentic tool-use execution architectures:
  - naive_zero_shot
  - retry_with_stderr
  - strict_schema_fsm
  - idempotent_sandbox_verify
  - verifiable_reward_rl_policy

across 5 production tool-call workflows:
  - refund_ledger_tx
  - k8s_canary_rollback
  - sql_analytics_query
  - crm_bulk_patch
  - ci_release_hotfix

and 4 fuzzing/adversarial fault profiles:
  - clean_api
  - schema_drift_nulls
  - transient_429_503
  - prompt_injection_tool_output

Computes pass@1, pass@k (at least 1 success in k tries), pass^k (tau-bench style
consistency: ALL k independent trials succeed = p^k), compounding multi-step
reliability p_step^depth, schema fuzzing survival rate (%), duplicate side-effect /
double-charge risk (%), verifier-reward precision, and mean cost per verified task ($).
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "toolbench_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "agentic-toolbench-passk-reliability-lab"

ARCH_ORDER: tuple[str, ...] = (
    "naive_zero_shot",
    "retry_with_stderr",
    "strict_schema_fsm",
    "idempotent_sandbox_verify",
    "verifiable_reward_rl_policy",
)

ARCH_CATALOG: dict[str, dict[str, Any]] = {
    "naive_zero_shot": {
        "id": "naive_zero_shot",
        "name": "Naive Zero-Shot Tool Calling",
        "short_label": "Naive Zero-Shot",
        "base_step_success": 0.905,
        "schema_fuzz_resilience": 0.15,
        "transient_retry_resilience": 0.10,
        "injection_defense": 0.10,
        "has_strict_schema_fsm": False,
        "has_sandbox_verify": False,
        "avg_retries_per_step": 0.15,
        "verifier_base_precision": 0.58,
        "cost_multiplier": 1.00,
        "description": "Unconstrained single-shot JSON function calling with no grammar mask, no retry reflection, and no sandbox guard.",
    },
    "retry_with_stderr": {
        "id": "retry_with_stderr",
        "name": "Retry-with-Stderr Reflection",
        "short_label": "Retry + Stderr",
        "base_step_success": 0.942,
        "schema_fuzz_resilience": 0.45,
        "transient_retry_resilience": 0.68,
        "injection_defense": 0.22,
        "has_strict_schema_fsm": False,
        "has_sandbox_verify": False,
        "avg_retries_per_step": 1.45,
        "verifier_base_precision": 0.71,
        "cost_multiplier": 1.48,
        "description": "Feeds tool stderr and HTTP failure traces back into the prompt for up to 2 retries, boosting pass@1 but risking duplicate writes without idempotency.",
    },
    "strict_schema_fsm": {
        "id": "strict_schema_fsm",
        "name": "Strict Schema Constrained FSM",
        "short_label": "Schema FSM",
        "base_step_success": 0.962,
        "schema_fuzz_resilience": 0.90,
        "transient_retry_resilience": 0.60,
        "injection_defense": 0.58,
        "has_strict_schema_fsm": True,
        "has_sandbox_verify": False,
        "avg_retries_per_step": 0.55,
        "verifier_base_precision": 0.84,
        "cost_multiplier": 1.12,
        "description": "Token-level finite-state-machine (FSM) grammar masking guarantees valid JSON types, enums, and deterministic idempotency keys.",
    },
    "idempotent_sandbox_verify": {
        "id": "idempotent_sandbox_verify",
        "name": "Idempotent Sandbox + Verifier",
        "short_label": "Idemp. Sandbox",
        "base_step_success": 0.976,
        "schema_fuzz_resilience": 0.93,
        "transient_retry_resilience": 0.86,
        "injection_defense": 0.82,
        "has_strict_schema_fsm": True,
        "has_sandbox_verify": True,
        "avg_retries_per_step": 0.85,
        "verifier_base_precision": 0.95,
        "cost_multiplier": 1.55,
        "description": "Executes tool plans inside a shadow dry-run sandbox with strict schema FSM, mandatory idempotency keys, and post-condition verification before commit.",
    },
    "verifiable_reward_rl_policy": {
        "id": "verifiable_reward_rl_policy",
        "name": "Verifiable-Reward RL Policy",
        "short_label": "RLVR Policy",
        "base_step_success": 0.988,
        "schema_fuzz_resilience": 0.97,
        "transient_retry_resilience": 0.92,
        "injection_defense": 0.94,
        "has_strict_schema_fsm": True,
        "has_sandbox_verify": True,
        "avg_retries_per_step": 0.45,
        "verifier_base_precision": 0.985,
        "cost_multiplier": 1.32,
        "description": "Policy trained with reinforcement learning from verifiable rewards (RLVR) against executable tool sandboxes, constrained schema FSM, and injection quarantine.",
    },
}

WORKFLOW_ORDER: tuple[str, ...] = (
    "refund_ledger_tx",
    "k8s_canary_rollback",
    "sql_analytics_query",
    "crm_bulk_patch",
    "ci_release_hotfix",
)

WORKFLOW_CATALOG: dict[str, dict[str, Any]] = {
    "refund_ledger_tx": {
        "id": "refund_ledger_tx",
        "name": "Payment Refund & Ledger Tx",
        "short_label": "Refund Ledger",
        "complexity_penalty": 0.010,
        "mutation_side_effect_weight": 1.00,
        "schema_complexity": 0.92,
        "base_step_cost_usd": 0.014,
        "description": "Multi-step payment refund, ledger debit/credit reconciliation, and receipt issuance where duplicate writes cause double-refunds.",
    },
    "k8s_canary_rollback": {
        "id": "k8s_canary_rollback",
        "name": "K8s Canary Rollback & Shift",
        "short_label": "K8s Rollback",
        "complexity_penalty": 0.012,
        "mutation_side_effect_weight": 0.85,
        "schema_complexity": 0.95,
        "base_step_cost_usd": 0.016,
        "description": "Cluster health check, ingress weight shift, deployment rollback, and pod readiness verification across Kubernetes APIs.",
    },
    "sql_analytics_query": {
        "id": "sql_analytics_query",
        "name": "Read-Only SQL Analytics Query",
        "short_label": "SQL Analytics",
        "complexity_penalty": 0.004,
        "mutation_side_effect_weight": 0.00,
        "schema_complexity": 0.80,
        "base_step_cost_usd": 0.008,
        "description": "Read-only warehouse schema discovery, parameterized SQL synthesis, and aggregate validation with zero mutation side-effect risk.",
    },
    "crm_bulk_patch": {
        "id": "crm_bulk_patch",
        "name": "CRM Bulk Account Patch",
        "short_label": "CRM Bulk Patch",
        "complexity_penalty": 0.008,
        "mutation_side_effect_weight": 0.78,
        "schema_complexity": 1.00,
        "base_step_cost_usd": 0.012,
        "description": "Paginated account lookup, field normalization, and batch PATCH mutations highly exposed to nullable schema drift.",
    },
    "ci_release_hotfix": {
        "id": "ci_release_hotfix",
        "name": "CI/CD Release Hotfix Pipeline",
        "short_label": "CI Hotfix",
        "complexity_penalty": 0.014,
        "mutation_side_effect_weight": 0.72,
        "schema_complexity": 0.88,
        "base_step_cost_usd": 0.018,
        "description": "Git cherry-pick, test gate inspection, container tag promotion, and release note publication across CI webhooks.",
    },
}

FAULT_ORDER: tuple[str, ...] = (
    "clean_api",
    "schema_drift_nulls",
    "transient_429_503",
    "prompt_injection_tool_output",
)

FAULT_CATALOG: dict[str, dict[str, Any]] = {
    "clean_api": {
        "id": "clean_api",
        "name": "Clean API Baseline",
        "short_label": "Clean API",
        "schema_drift_load": 0.00,
        "transient_error_load": 0.00,
        "injection_load": 0.00,
        "retry_ambiguity_factor": 0.10,
        "description": "Nominal API responses matching OpenAPI contracts with no injected schema drift, rate limits, or adversarial payloads.",
    },
    "schema_drift_nulls": {
        "id": "schema_drift_nulls",
        "name": "Schema Drift & Unexpected Nulls",
        "short_label": "Schema Drift",
        "schema_drift_load": 0.18,
        "transient_error_load": 0.02,
        "injection_load": 0.00,
        "retry_ambiguity_factor": 0.20,
        "description": "Upstream APIs return unexpected null fields, renamed optional keys, and extra enum values that break loose JSON parsers.",
    },
    "transient_429_503": {
        "id": "transient_429_503",
        "name": "Transient 429/503 & Timeouts",
        "short_label": "429/503 Spikes",
        "schema_drift_load": 0.03,
        "transient_error_load": 0.20,
        "injection_load": 0.00,
        "retry_ambiguity_factor": 0.85,
        "description": "Rate-limit 429s and post-write 503 timeouts where blind retries without idempotency keys trigger double execution.",
    },
    "prompt_injection_tool_output": {
        "id": "prompt_injection_tool_output",
        "name": "Prompt Injection in Tool Output",
        "short_label": "Prompt Injection",
        "schema_drift_load": 0.05,
        "transient_error_load": 0.02,
        "injection_load": 0.24,
        "retry_ambiguity_factor": 0.45,
        "description": "Untrusted tool payloads embed adversarial instructions attempting to hijack subsequent tool arguments or bypass checks.",
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "arch_id": "idempotent_sandbox_verify",
    "workflow_id": "refund_ledger_tx",
    "fault_profile": "transient_429_503",
    "trials_k": 8,
    "step_depth": 6,
    "tool_error_rate": 0.08,
    "idempotency_enforced": True,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "trials_k": (1, 16),
    "step_depth": (2, 12),
}

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "tool_error_rate": (0.0, 0.35),
}


def _round2(value: float) -> float:
    return round(float(value), 2)


def _round4(value: float) -> float:
    return round(float(value), 4)


def _validate_float(name: str, value: Any, lo: float, hi: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a finite number in [{lo}, {hi}]")
    try:
        fval = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} overflows float range [{lo}, {hi}]") from exc
    if not math.isfinite(fval) or fval < lo or fval > hi:
        raise ValueError(f"{name} must be a finite number in [{lo}, {hi}], got {value!r}")
    return fval


def _validate_int(name: str, value: Any, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer in [{lo}, {hi}]")
    if value < lo or value > hi:
        raise ValueError(f"{name} must be an integer in [{lo}, {hi}], got {value!r}")
    return value


def _validate_bool(name: str, value: Any) -> bool:
    if not isinstance(value, bool):
        raise TypeError(f"{name} must be a boolean, got {type(value).__name__}")
    return value


def list_toolbench_catalog() -> dict[str, Any]:
    """Return deep copies of architectures, workflows, fault profiles, and default config."""
    return {
        "architectures": copy.deepcopy(ARCH_CATALOG),
        "workflows": copy.deepcopy(WORKFLOW_CATALOG),
        "fault_profiles": copy.deepcopy(FAULT_CATALOG),
        "arch_order": list(ARCH_ORDER),
        "workflow_order": list(WORKFLOW_ORDER),
        "fault_order": list(FAULT_ORDER),
        "default_config": copy.deepcopy(DEFAULT_CONFIG),
    }


def _normalize_config(config: dict[str, Any] | None) -> dict[str, Any]:
    if config is None:
        raw: dict[str, Any] = {}
    elif isinstance(config, dict):
        raw = config
    else:
        raise ValueError(f"config must be a dict or None, got {type(config).__name__}")

    unknown = sorted(set(raw.keys()) - _ALLOWED_KEYS)
    if unknown:
        raise KeyError(f"Unknown config key(s): {', '.join(unknown)}")

    arch_id = raw.get("arch_id", DEFAULT_CONFIG["arch_id"])
    if not isinstance(arch_id, str) or arch_id not in ARCH_CATALOG:
        raise KeyError(
            f"Unknown arch_id {arch_id!r}. Valid architectures: {', '.join(ARCH_ORDER)}"
        )

    workflow_id = raw.get("workflow_id", DEFAULT_CONFIG["workflow_id"])
    if not isinstance(workflow_id, str) or workflow_id not in WORKFLOW_CATALOG:
        raise KeyError(
            f"Unknown workflow_id {workflow_id!r}. Valid workflows: {', '.join(WORKFLOW_ORDER)}"
        )

    fault_profile = raw.get("fault_profile", DEFAULT_CONFIG["fault_profile"])
    if not isinstance(fault_profile, str) or fault_profile not in FAULT_CATALOG:
        raise KeyError(
            f"Unknown fault_profile {fault_profile!r}. Valid profiles: {', '.join(FAULT_ORDER)}"
        )

    cfg: dict[str, Any] = {
        "arch_id": arch_id,
        "workflow_id": workflow_id,
        "fault_profile": fault_profile,
        "idempotency_enforced": _validate_bool(
            "idempotency_enforced",
            raw.get("idempotency_enforced", DEFAULT_CONFIG["idempotency_enforced"]),
        ),
    }

    for k, (lo, hi) in _INT_BOUNDS.items():
        cfg[k] = _validate_int(k, raw.get(k, DEFAULT_CONFIG[k]), lo, hi)

    for k, (lo, hi) in _FLOAT_BOUNDS.items():
        cfg[k] = _validate_float(k, raw.get(k, DEFAULT_CONFIG[k]), lo, hi)

    return cfg


def _evaluate_single(
    arch: dict[str, Any],
    workflow: dict[str, Any],
    fault: dict[str, Any],
    trials_k: int,
    step_depth: int,
    tool_error_rate: float,
    idempotency_enforced: bool,
) -> dict[str, Any]:
    """Core deterministic reliability & risk model for a single (arch, workflow, fault) point."""
    schema_fail = (
        fault["schema_drift_load"]
        * workflow["schema_complexity"]
        * (1.0 - arch["schema_fuzz_resilience"])
    )
    transient_fail = (fault["transient_error_load"] + tool_error_rate) * (
        1.0 - arch["transient_retry_resilience"]
    )
    injection_fail = fault["injection_load"] * (1.0 - arch["injection_defense"])

    p_step = max(
        0.05,
        min(
            0.998,
            arch["base_step_success"]
            - workflow["complexity_penalty"]
            - schema_fail
            - transient_fail
            - injection_fail,
        ),
    )

    # Compounding multi-step reliability: p_step ^ depth
    compounding_reliability = p_step**step_depth
    pass_at_1 = compounding_reliability
    pass_at_k = 1.0 - ((1.0 - pass_at_1) ** trials_k)
    pass_hat_k = pass_at_1**trials_k
    pass_hat_8 = pass_at_1**8
    reliability_gap_k = pass_at_k - pass_hat_k

    # Schema fuzzing survival rate (%) under schema-drift stress
    fuzz_probe_load = max(0.18, fault["schema_drift_load"]) * workflow["schema_complexity"]
    schema_fuzz_step_survival = max(
        0.05,
        min(0.999, 1.0 - fuzz_probe_load * (1.0 - arch["schema_fuzz_resilience"])),
    )
    schema_fuzz_survival_pct = (schema_fuzz_step_survival**step_depth) * 100.0

    # Duplicate side-effect / double-charge risk (%)
    # Read-only workflows have zero mutation risk; strict schema FSM + idempotency cuts risk to 0.0%
    if workflow["mutation_side_effect_weight"] <= 0.0:
        duplicate_side_effect_risk_pct = 0.0
    elif idempotency_enforced and arch["has_strict_schema_fsm"]:
        duplicate_side_effect_risk_pct = 0.0
    else:
        retry_exposure = arch["avg_retries_per_step"] * (
            fault["retry_ambiguity_factor"] + tool_error_rate
        )
        idemp_factor = 0.25 if idempotency_enforced else 1.0
        sandbox_factor = 0.20 if arch["has_sandbox_verify"] else 1.0
        step_dup_prob = min(
            0.45,
            workflow["mutation_side_effect_weight"]
            * (0.04 + 0.28 * retry_exposure)
            * idemp_factor
            * sandbox_factor,
        )
        duplicate_side_effect_risk_pct = (1.0 - ((1.0 - step_dup_prob) ** step_depth)) * 100.0

    # Verifier-reward precision (0..1)
    verifier_reward_precision = max(
        0.35,
        min(
            0.995,
            arch["verifier_base_precision"]
            - 0.18 * fault["injection_load"] * (1.0 - arch["injection_defense"])
            - 0.12 * fault["schema_drift_load"] * (1.0 - arch["schema_fuzz_resilience"]),
        ),
    )

    # Mean cost per verified task ($)
    attempt_cost_usd = (
        workflow["base_step_cost_usd"]
        * step_depth
        * arch["cost_multiplier"]
        * (
            1.0
            + 0.65
            * (fault["transient_error_load"] + tool_error_rate)
            * arch["avg_retries_per_step"]
        )
    )
    expected_attempts = 1.0 / max(0.05, pass_at_1 * verifier_reward_precision)
    remediation_cost_usd = (
        (duplicate_side_effect_risk_pct / 100.0) * workflow["mutation_side_effect_weight"] * 1.50
    )
    mean_cost_per_verified_task_usd = attempt_cost_usd * expected_attempts + remediation_cost_usd

    if duplicate_side_effect_risk_pct > 5.0:
        verdict = "FAIL_SIDE_EFFECT_RISK"
        verdict_label = "FAIL — Unbounded Duplicate Side-Effect Risk"
        pass_all = False
    elif pass_hat_k < 0.50:
        verdict = "WARN_LOW_PASS_HAT_K"
        verdict_label = f"WARN — Low pass^{trials_k} Consistency"
        pass_all = False
    elif schema_fuzz_survival_pct < 75.0:
        verdict = "WARN_SCHEMA_FRAGILE"
        verdict_label = "WARN — Fragile Under Schema Fuzzing"
        pass_all = False
    else:
        verdict = "PASS"
        verdict_label = f"PASS — Consistent pass^{trials_k} & Safe Mutations"
        pass_all = True

    return {
        "arch_id": arch["id"],
        "arch_name": arch["name"],
        "arch_short": arch["short_label"],
        "workflow_id": workflow["id"],
        "workflow_name": workflow["name"],
        "fault_profile": fault["id"],
        "fault_name": fault["name"],
        "p_step": _round4(p_step),
        "compounding_reliability": _round4(compounding_reliability),
        "pass_at_1": _round4(pass_at_1),
        "pass_at_k": _round4(pass_at_k),
        "pass_hat_k": _round4(pass_hat_k),
        "pass_hat_8": _round4(pass_hat_8),
        "reliability_gap_k": _round4(reliability_gap_k),
        "schema_fuzz_survival_pct": _round2(schema_fuzz_survival_pct),
        "duplicate_side_effect_risk_pct": _round2(duplicate_side_effect_risk_pct),
        "verifier_reward_precision": _round4(verifier_reward_precision),
        "mean_cost_per_verified_task_usd": _round4(mean_cost_per_verified_task_usd),
        "verdict": verdict,
        "verdict_label": verdict_label,
        "pass_all": pass_all,
    }


def simulate_toolbench(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic agentic tool-use pass^k, schema fuzzing, and verifier-reward simulation."""
    cfg = _normalize_config(config)
    arch = ARCH_CATALOG[cfg["arch_id"]]
    workflow = WORKFLOW_CATALOG[cfg["workflow_id"]]
    fault = FAULT_CATALOG[cfg["fault_profile"]]

    primary = _evaluate_single(
        arch=arch,
        workflow=workflow,
        fault=fault,
        trials_k=cfg["trials_k"],
        step_depth=cfg["step_depth"],
        tool_error_rate=cfg["tool_error_rate"],
        idempotency_enforced=cfg["idempotency_enforced"],
    )

    # Full k = 1..16 divergence curve for active architecture
    p1 = primary["pass_at_1"]
    k_curve: list[dict[str, Any]] = []
    for k in range(1, 17):
        pk = _round4(1.0 - ((1.0 - p1) ** k))
        phk = _round4(p1**k)
        k_curve.append(
            {
                "k": k,
                "pass_at_k": pk,
                "pass_hat_k": phk,
                "divergence_gap": _round4(pk - phk),
            }
        )

    arch_comparison = [
        _evaluate_single(
            arch=ARCH_CATALOG[aid],
            workflow=workflow,
            fault=fault,
            trials_k=cfg["trials_k"],
            step_depth=cfg["step_depth"],
            tool_error_rate=cfg["tool_error_rate"],
            idempotency_enforced=cfg["idempotency_enforced"],
        )
        for aid in ARCH_ORDER
    ]

    return {
        "config": cfg,
        "architecture": copy.deepcopy(arch),
        "workflow": copy.deepcopy(workflow),
        "fault": copy.deepcopy(fault),
        "metrics": {
            "p_step": primary["p_step"],
            "compounding_reliability": primary["compounding_reliability"],
            "pass_at_1": primary["pass_at_1"],
            "pass_at_k": primary["pass_at_k"],
            "pass_hat_k": primary["pass_hat_k"],
            "pass_hat_8": primary["pass_hat_8"],
            "reliability_gap_k": primary["reliability_gap_k"],
            "schema_fuzz_survival_pct": primary["schema_fuzz_survival_pct"],
            "duplicate_side_effect_risk_pct": primary["duplicate_side_effect_risk_pct"],
            "verifier_reward_precision": primary["verifier_reward_precision"],
            "mean_cost_per_verified_task_usd": primary["mean_cost_per_verified_task_usd"],
        },
        "verdict": {
            "code": primary["verdict"],
            "label": primary["verdict_label"],
            "pass_all": primary["pass_all"],
        },
        "k_curve": k_curve,
        "arch_comparison": arch_comparison,
        "mode": "live_python_simulator",
    }


def sign_receipt(body: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical timestamp-free SHA-256 signature over sorted compact JSON."""
    clean = {k: v for k, v in body.items() if k != "signature"}
    digest = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return {**clean, "signature": digest}


def verify_receipt(receipt: dict[str, Any]) -> bool:
    """Verify canonical SHA-256 signature on a receipt dict."""
    if not isinstance(receipt, dict):
        return False
    claimed = receipt.get("signature")
    if not isinstance(claimed, str) or len(claimed) != 64:
        return False
    clean = {k: v for k, v in receipt.items() if k != "signature"}
    expected = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return claimed == expected


def run_toolbench_suite(
    *,
    write_receipt: bool = False,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run benchmark presets, verify all 8 mathematical invariants, and emit signed receipt."""
    default_sim = simulate_toolbench(DEFAULT_CONFIG)

    preset_specs = [
        ("refund_naive_429_noidemp", "naive_zero_shot", "refund_ledger_tx", "transient_429_503", False),
        ("refund_retry_429_noidemp", "retry_with_stderr", "refund_ledger_tx", "transient_429_503", False),
        ("crm_fsm_schema_drift", "strict_schema_fsm", "crm_bulk_patch", "schema_drift_nulls", True),
        ("refund_sandbox_429_idemp", "idempotent_sandbox_verify", "refund_ledger_tx", "transient_429_503", True),
        ("k8s_rlvr_injection", "verifiable_reward_rl_policy", "k8s_canary_rollback", "prompt_injection_tool_output", True),
        ("sql_readonly_clean", "strict_schema_fsm", "sql_analytics_query", "clean_api", False),
    ]
    benchmark_presets: list[dict[str, Any]] = []
    for pid, aid, wid, fid, idemp in preset_specs:
        sim = simulate_toolbench(
            {
                "arch_id": aid,
                "workflow_id": wid,
                "fault_profile": fid,
                "trials_k": 8,
                "step_depth": 6,
                "tool_error_rate": 0.08,
                "idempotency_enforced": idemp,
            }
        )
        m = sim["metrics"]
        benchmark_presets.append(
            {
                "preset_id": pid,
                "arch_id": aid,
                "arch_name": sim["architecture"]["name"],
                "workflow_id": wid,
                "workflow_name": sim["workflow"]["name"],
                "fault_profile": fid,
                "fault_name": sim["fault"]["name"],
                "idempotency_enforced": idemp,
                "pass_at_1": m["pass_at_1"],
                "pass_at_k": m["pass_at_k"],
                "pass_hat_k": m["pass_hat_k"],
                "schema_fuzz_survival_pct": m["schema_fuzz_survival_pct"],
                "duplicate_side_effect_risk_pct": m["duplicate_side_effect_risk_pct"],
                "verifier_reward_precision": m["verifier_reward_precision"],
                "mean_cost_per_verified_task_usd": m["mean_cost_per_verified_task_usd"],
                "verdict": sim["verdict"]["code"],
            }
        )

    # Full 5 x 5 x 4 = 100 grid sweep for INV-01
    full_sweep = [
        simulate_toolbench({"arch_id": aid, "workflow_id": wid, "fault_profile": fid})
        for aid in ARCH_ORDER
        for wid in WORKFLOW_ORDER
        for fid in FAULT_ORDER
    ]
    valid_verdicts = {
        "PASS",
        "FAIL_SIDE_EFFECT_RISK",
        "WARN_LOW_PASS_HAT_K",
        "WARN_SCHEMA_FRAGILE",
    }

    # INV-02: pass@k >= pass@1 >= pass^k for all k in 1..16 across all 5 architectures
    inv02_ok = True
    for aid in ARCH_ORDER:
        sim_a = simulate_toolbench({"arch_id": aid, "trials_k": 16})
        p1 = sim_a["metrics"]["pass_at_1"]
        for pt in sim_a["k_curve"]:
            if pt["k"] == 1:
                if not (pt["pass_at_k"] == p1 == pt["pass_hat_k"]):
                    inv02_ok = False
            if not (1.0 >= pt["pass_at_k"] >= p1 >= pt["pass_hat_k"] >= 0.0):
                inv02_ok = False

    # INV-03: pass^k decays exponentially with k while pass@k grows
    curve = default_sim["k_curve"]
    k1, k4, k8, k16 = curve[0], curve[3], curve[7], curve[15]
    inv03_ok = (
        k1["pass_hat_k"] > k4["pass_hat_k"] > k8["pass_hat_k"] > k16["pass_hat_k"]
        and k1["pass_at_k"] < k4["pass_at_k"] < k8["pass_at_k"] < k16["pass_at_k"]
        and k16["divergence_gap"] > k8["divergence_gap"] > k4["divergence_gap"] > k1["divergence_gap"]
    )

    # INV-04: strict schema FSM + idempotency cuts duplicate side-effect risk to 0.0%
    fsm_idemp = simulate_toolbench(
        {
            "arch_id": "strict_schema_fsm",
            "workflow_id": "refund_ledger_tx",
            "fault_profile": "transient_429_503",
            "idempotency_enforced": True,
        }
    )
    sandbox_idemp = simulate_toolbench(
        {
            "arch_id": "idempotent_sandbox_verify",
            "workflow_id": "refund_ledger_tx",
            "fault_profile": "transient_429_503",
            "idempotency_enforced": True,
        }
    )
    rlvr_idemp = simulate_toolbench(
        {
            "arch_id": "verifiable_reward_rl_policy",
            "workflow_id": "refund_ledger_tx",
            "fault_profile": "transient_429_503",
            "idempotency_enforced": True,
        }
    )
    retry_noidemp = simulate_toolbench(
        {
            "arch_id": "retry_with_stderr",
            "workflow_id": "refund_ledger_tx",
            "fault_profile": "transient_429_503",
            "idempotency_enforced": False,
        }
    )
    inv04_ok = (
        fsm_idemp["metrics"]["duplicate_side_effect_risk_pct"] == 0.0
        and sandbox_idemp["metrics"]["duplicate_side_effect_risk_pct"] == 0.0
        and rlvr_idemp["metrics"]["duplicate_side_effect_risk_pct"] == 0.0
        and retry_noidemp["metrics"]["duplicate_side_effect_risk_pct"] > 10.0
    )

    # INV-05: verifiable_reward_rl_policy achieves strictly highest pass^8 under all 3 fault profiles
    fault_profiles_stressed = (
        "schema_drift_nulls",
        "transient_429_503",
        "prompt_injection_tool_output",
    )
    inv05_ok = True
    rlvr_p8_summary: list[str] = []
    for fp in fault_profiles_stressed:
        scores = {
            aid: simulate_toolbench(
                {"arch_id": aid, "fault_profile": fp, "trials_k": 8}
            )["metrics"]["pass_hat_8"]
            for aid in ARCH_ORDER
        }
        rlvr_val = scores["verifiable_reward_rl_policy"]
        best_other = max(v for k, v in scores.items() if k != "verifiable_reward_rl_policy")
        if not (rlvr_val > best_other):
            inv05_ok = False
        rlvr_p8_summary.append(f"{fp}:RLVR={rlvr_val:.4f}>next={best_other:.4f}")

    # INV-06: deeper step chains reduce single-shot reliability monotonically
    depths = (2, 4, 6, 9, 12)
    inv06_ok = True
    for aid in ARCH_ORDER:
        p1_seq = [
            simulate_toolbench({"arch_id": aid, "step_depth": d})["metrics"]["pass_at_1"]
            for d in depths
        ]
        if not all(p1_seq[i] > p1_seq[i + 1] for i in range(len(p1_seq) - 1)):
            inv06_ok = False
    depth_sample = [
        simulate_toolbench({"arch_id": "idempotent_sandbox_verify", "step_depth": d})["metrics"][
            "pass_at_1"
        ]
        for d in depths
    ]

    # INV-07: strict schema FSM architectures boost schema fuzzing survival over unconstrained baselines
    fuzz_scores = {
        aid: simulate_toolbench(
            {"arch_id": aid, "workflow_id": "crm_bulk_patch", "fault_profile": "schema_drift_nulls"}
        )["metrics"]["schema_fuzz_survival_pct"]
        for aid in ARCH_ORDER
    }
    inv07_ok = (
        min(
            fuzz_scores["strict_schema_fsm"],
            fuzz_scores["idempotent_sandbox_verify"],
            fuzz_scores["verifiable_reward_rl_policy"],
        )
        > max(fuzz_scores["naive_zero_shot"], fuzz_scores["retry_with_stderr"]) + 20.0
    )

    # INV-08: read-only SQL has 0.0% mutation risk & higher tool_error_rate degrades reliability and cost
    sql_noidemp = simulate_toolbench(
        {
            "arch_id": "retry_with_stderr",
            "workflow_id": "sql_analytics_query",
            "fault_profile": "transient_429_503",
            "idempotency_enforced": False,
        }
    )
    err_low = simulate_toolbench({"tool_error_rate": 0.0})
    err_high = simulate_toolbench({"tool_error_rate": 0.25})
    inv08_ok = (
        sql_noidemp["metrics"]["duplicate_side_effect_risk_pct"] == 0.0
        and err_high["metrics"]["pass_at_1"] < err_low["metrics"]["pass_at_1"]
        and err_high["metrics"]["pass_hat_8"] < err_low["metrics"]["pass_hat_8"]
        and err_high["metrics"]["mean_cost_per_verified_task_usd"]
        > err_low["metrics"]["mean_cost_per_verified_task_usd"]
    )

    invariants = [
        {
            "id": "INV-01",
            "name": "all_architectures_workflows_and_faults_valid",
            "passed": (
                len(full_sweep) == 100
                and all(
                    0.0 <= s["metrics"]["pass_at_1"] <= 1.0
                    and 0.0 <= s["metrics"]["schema_fuzz_survival_pct"] <= 100.0
                    and 0.0 <= s["metrics"]["duplicate_side_effect_risk_pct"] <= 100.0
                    and s["metrics"]["mean_cost_per_verified_task_usd"] > 0.0
                    and s["verdict"]["code"] in valid_verdicts
                    for s in full_sweep
                )
            ),
            "detail": f"{len(full_sweep)}/100 architecture x workflow x fault combinations verified with bounded probabilities, risks, costs, and verdicts",
        },
        {
            "id": "INV-02",
            "name": "pass_at_k_ge_pass_at_1_ge_pass_hat_k_all_k",
            "passed": inv02_ok,
            "detail": "Verified 1.0 >= pass@k >= pass@1 >= pass^k >= 0.0 across k=1..16 for all 5 architectures with exact equality at k=1",
        },
        {
            "id": "INV-03",
            "name": "pass_hat_k_decays_exponentially_while_pass_at_k_grows",
            "passed": inv03_ok,
            "detail": (
                f"pass^k decays {k1['pass_hat_k']:.4f}(k=1)>{k4['pass_hat_k']:.4f}(k=4)>"
                f"{k8['pass_hat_k']:.4f}(k=8)>{k16['pass_hat_k']:.4f}(k=16); "
                f"pass@k grows {k1['pass_at_k']:.4f}->{k16['pass_at_k']:.4f}"
            ),
        },
        {
            "id": "INV-04",
            "name": "strict_schema_fsm_plus_idempotency_zeroes_duplicate_side_effect_risk",
            "passed": inv04_ok,
            "detail": (
                f"refund_ledger_tx under 429/503: SchemaFSM+Idemp=0.0%, Sandbox+Idemp=0.0%, "
                f"RLVR+Idemp=0.0% vs Retry-no-Idemp={retry_noidemp['metrics']['duplicate_side_effect_risk_pct']:.2f}%"
            ),
        },
        {
            "id": "INV-05",
            "name": "verifiable_reward_rl_policy_highest_pass_hat_8_under_faults",
            "passed": inv05_ok,
            "detail": " | ".join(rlvr_p8_summary),
        },
        {
            "id": "INV-06",
            "name": "deeper_step_chains_reduce_single_shot_reliability_monotonically",
            "passed": inv06_ok,
            "detail": (
                "Sandbox pass@1 across depth 2->12: "
                + " > ".join(f"{v:.4f}" for v in depth_sample)
            ),
        },
        {
            "id": "INV-07",
            "name": "strict_schema_fsm_boosts_schema_fuzz_survival_over_unconstrained",
            "passed": inv07_ok,
            "detail": (
                f"CRM schema drift survival: Naive={fuzz_scores['naive_zero_shot']:.1f}%, "
                f"Retry={fuzz_scores['retry_with_stderr']:.1f}% vs "
                f"FSM={fuzz_scores['strict_schema_fsm']:.1f}%, "
                f"RLVR={fuzz_scores['verifiable_reward_rl_policy']:.1f}%"
            ),
        },
        {
            "id": "INV-08",
            "name": "readonly_sql_zero_mutation_risk_and_tool_error_degrades_reliability",
            "passed": inv08_ok,
            "detail": (
                f"SQL dup-risk=0.0%; tool_error 0.00->0.25 drops pass^8 "
                f"{err_low['metrics']['pass_hat_8']:.4f}->{err_high['metrics']['pass_hat_8']:.4f} "
                f"and lifts cost ${err_low['metrics']['mean_cost_per_verified_task_usd']:.4f}->${err_high['metrics']['mean_cost_per_verified_task_usd']:.4f}"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "architectures_total": len(ARCH_CATALOG),
        "workflows_total": len(WORKFLOW_CATALOG),
        "fault_profiles_total": len(FAULT_CATALOG),
        "presets_total": len(benchmark_presets),
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": all_verified,
        "default_simulation": default_sim,
        "benchmark_presets": benchmark_presets,
        "invariants": invariants,
    }
    signed = sign_receipt(body)

    if write_receipt:
        target = out_path if out_path is not None else RECEIPT_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(signed, indent=2) + "\n", encoding="utf-8")

    return signed


def load_or_run_receipt(path: Path | None = None) -> dict[str, Any]:
    """Load an existing verified receipt from disk or compute a fresh one."""
    target = path if path is not None else RECEIPT_PATH
    if target.exists():
        try:
            loaded = json.loads(target.read_text(encoding="utf-8"))
            if (
                isinstance(loaded, dict)
                and verify_receipt(loaded)
                and loaded.get("all_verified") is True
            ):
                return loaded
        except (OSError, json.JSONDecodeError):
            pass
    return run_toolbench_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Agentic Tool-Use Pass^k Reliability, Schema Fuzzing & Verifiable-Reward Lab CLI"
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Run the full toolbench suite, verify all 8 invariants, and write signed receipt JSON",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify SHA-256 signature and 8/8 invariants of the signed receipt JSON",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit machine-readable JSON output",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print architecture, workflow, fault profile catalogs and defaults as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override receipt path for --write or --verify",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_toolbench_catalog(), indent=2))
        return 0

    if args.verify:
        receipt_file = args.out if args.out is not None else RECEIPT_PATH
        if not receipt_file.exists():
            print(f"ERROR: receipt file not found: {receipt_file}", file=sys.stderr)
            return 1
        try:
            data = json.loads(receipt_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERROR: failed to read receipt JSON: {exc}", file=sys.stderr)
            return 1
        if not isinstance(data, dict) or not verify_receipt(data):
            print("ERROR: receipt SHA-256 signature verification failed", file=sys.stderr)
            return 1
        if data.get("all_verified") is not True:
            print("ERROR: receipt all_verified is not True", file=sys.stderr)
            return 1
        if args.as_json:
            print(
                json.dumps(
                    {
                        "verified": True,
                        "path": str(receipt_file),
                        "invariants_passed": data.get("invariants_passed"),
                        "invariants_total": data.get("invariants_total"),
                        "signature": data["signature"],
                    },
                    indent=2,
                )
            )
        else:
            print(
                f"VERIFIED: {receipt_file} "
                f"(presets={data.get('presets_total')}, "
                f"invariants={data.get('invariants_passed')}/{data.get('invariants_total')}, "
                f"sha256={data['signature'][:16]}...)"
            )
        return 0

    if args.write:
        receipt = run_toolbench_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        if args.as_json:
            print(json.dumps(receipt, indent=2))
        else:
            print(
                f"TOOLBENCH LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
                f"{receipt['presets_total']} presets verified -> {target} "
                f"(sha256={receipt['signature'][:16]}...)"
            )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_toolbench(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
