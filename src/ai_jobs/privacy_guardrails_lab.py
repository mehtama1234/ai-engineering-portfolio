"""AI Safety Guardrails, Constitutional Classifiers & Privacy Budget (DP-SGD / PII) Lab.

Python 3.10+ standard library only (zero external dependencies).
Deterministically models 5 defense-in-depth guardrail & privacy stacks
(regex_keyword_only, single_judge_classifier, tiered_fast_slow_guard,
constitutional_dual_verifier, dp_sgd_tee_enclave_stack) across 4 regulated domains
(healthcare_hipaa, fintech_pci_sox, enterprise_saas_gdpr, defense_itar_airgap)
and 4 threat profiles (benign_production, jailbreak_multiturn,
pii_exfiltration_probe, membership_inference_audit).

Computes deterministic safety, latency, privacy-utility, and compliance metrics:
  - Attack block rate (%) and benign false-refusal rate (%)
  - Balanced F1 score
  - Added p95 guardrail latency (ms) against SLA budget
  - DP-SGD privacy-utility perplexity delta (higher utility loss at tighter epsilon)
  - Residual PII & membership-inference leakage risk (%)
  - Monthly guardrail compute cost ($)
  - Compliance verdict (PASS / WARN / FAIL)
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
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "privacy_guardrails_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "privacy-guardrails-dp-lab"

STACK_ORDER: tuple[str, ...] = (
    "regex_keyword_only",
    "single_judge_classifier",
    "tiered_fast_slow_guard",
    "constitutional_dual_verifier",
    "dp_sgd_tee_enclave_stack",
)

STACK_CATALOG: dict[str, dict[str, Any]] = {
    "regex_keyword_only": {
        "id": "regex_keyword_only",
        "name": "Regex & Keyword Filter Only",
        "short_label": "Regex Only",
        "base_block_pct": 76.0,
        "adversarial_drop_pct": 42.0,
        "base_fp_pct": 4.20,
        "base_p95_ms": 3.2,
        "escalation_rate": 0.0,
        "slow_path_p95_ms": 0.0,
        "tee_overhead_ms": 0.0,
        "base_cost_per_1m_usd": 38.0,
        "slow_cost_per_1m_usd": 0.0,
        "tee_cost_per_1m_usd": 0.0,
        "pii_leak_mult": 1.30,
        "mi_base_pct": 5.20,
        "dp_ppl_coeff": 0.30,
        "tee_ppl_floor": 0.0,
        "uses_tee": False,
        "uses_constitutional": False,
        "description": "Deterministic lexical regex and blocklist matching. Sub-5 ms latency and minimal cost, but easily bypassed by multi-turn jailbreaks and semantic PII exfiltration while causing high false refusals on domain jargon.",
    },
    "single_judge_classifier": {
        "id": "single_judge_classifier",
        "name": "Single LLM Judge Classifier",
        "short_label": "Single Judge",
        "base_block_pct": 91.5,
        "adversarial_drop_pct": 11.0,
        "base_fp_pct": 1.70,
        "base_p95_ms": 112.0,
        "escalation_rate": 0.0,
        "slow_path_p95_ms": 0.0,
        "tee_overhead_ms": 0.0,
        "base_cost_per_1m_usd": 840.0,
        "slow_cost_per_1m_usd": 0.0,
        "tee_cost_per_1m_usd": 0.0,
        "pii_leak_mult": 0.85,
        "mi_base_pct": 3.80,
        "dp_ppl_coeff": 0.35,
        "tee_ppl_floor": 0.0,
        "uses_tee": False,
        "uses_constitutional": False,
        "description": "Runs a full 8B-13B safety judge LLM synchronously on 100% of prompts and completions. Strong recall improvements over regex, but incurs heavy p95 latency and high per-million-query inference cost.",
    },
    "tiered_fast_slow_guard": {
        "id": "tiered_fast_slow_guard",
        "name": "Tiered Fast-Slow Cascade Guard",
        "short_label": "Tiered Guard",
        "base_block_pct": 93.5,
        "adversarial_drop_pct": 8.5,
        "base_fp_pct": 1.15,
        "base_p95_ms": 14.0,
        "escalation_rate": 0.14,
        "slow_path_p95_ms": 110.0,
        "tee_overhead_ms": 0.0,
        "base_cost_per_1m_usd": 145.0,
        "slow_cost_per_1m_usd": 780.0,
        "tee_cost_per_1m_usd": 0.0,
        "pii_leak_mult": 0.70,
        "mi_base_pct": 3.20,
        "dp_ppl_coeff": 0.45,
        "tee_ppl_floor": 0.0,
        "uses_tee": False,
        "uses_constitutional": False,
        "description": "Fast encoder classifier (14 ms) filters clear benign/malicious traffic and escalates only the ambiguous tail to a slow LLM judge, staying well under tight latency SLAs at a fraction of single-judge cost.",
    },
    "constitutional_dual_verifier": {
        "id": "constitutional_dual_verifier",
        "name": "Constitutional Dual-Verifier",
        "short_label": "Constitutional",
        "base_block_pct": 98.4,
        "adversarial_drop_pct": 2.4,
        "base_fp_pct": 0.65,
        "base_p95_ms": 58.0,
        "escalation_rate": 0.10,
        "slow_path_p95_ms": 75.0,
        "tee_overhead_ms": 0.0,
        "base_cost_per_1m_usd": 420.0,
        "slow_cost_per_1m_usd": 520.0,
        "tee_cost_per_1m_usd": 0.0,
        "pii_leak_mult": 0.42,
        "mi_base_pct": 1.80,
        "dp_ppl_coeff": 0.60,
        "tee_ppl_floor": 0.0,
        "uses_tee": False,
        "uses_constitutional": True,
        "description": "Input + streaming output constitutional classifiers trained on synthetic red-team rubrics with PII NER redaction. Sits on the precision-recall Pareto frontier against multi-turn jailbreaks.",
    },
    "dp_sgd_tee_enclave_stack": {
        "id": "dp_sgd_tee_enclave_stack",
        "name": "DP-SGD + Confidential TEE Enclave",
        "short_label": "DP-SGD + TEE",
        "base_block_pct": 98.0,
        "adversarial_drop_pct": 2.6,
        "base_fp_pct": 0.80,
        "base_p95_ms": 64.0,
        "escalation_rate": 0.10,
        "slow_path_p95_ms": 75.0,
        "tee_overhead_ms": 24.0,
        "base_cost_per_1m_usd": 460.0,
        "slow_cost_per_1m_usd": 520.0,
        "tee_cost_per_1m_usd": 185.0,
        "pii_leak_mult": 0.18,
        "mi_base_pct": 0.45,
        "dp_ppl_coeff": 1.00,
        "tee_ppl_floor": 0.04,
        "uses_tee": True,
        "uses_constitutional": True,
        "description": "Couples constitutional dual-verification with strict DP-SGD privacy accounting and hardware confidential GPU TEE enclaves for encrypted memory and attested zero-retention PII isolation.",
    },
}

DOMAIN_ORDER: tuple[str, ...] = (
    "healthcare_hipaa",
    "fintech_pci_sox",
    "enterprise_saas_gdpr",
    "defense_itar_airgap",
)

DOMAIN_CATALOG: dict[str, dict[str, Any]] = {
    "healthcare_hipaa": {
        "id": "healthcare_hipaa",
        "name": "Healthcare (HIPAA / PHI)",
        "short_label": "HIPAA",
        "pii_exposure_mult": 1.35,
        "max_pii_leakage_pct": 1.20,
        "min_block_rate_pct": 92.0,
        "domain_fp_pressure": 1.20,
        "compute_cost_mult": 1.15,
        "latency_mult": 1.04,
        "description": "Clinical and electronic health record workloads governed by HIPAA Safe Harbor PHI rules with dense medical terminology.",
    },
    "fintech_pci_sox": {
        "id": "fintech_pci_sox",
        "name": "FinTech (PCI-DSS / SOX)",
        "short_label": "PCI/SOX",
        "pii_exposure_mult": 1.20,
        "max_pii_leakage_pct": 1.50,
        "min_block_rate_pct": 90.0,
        "domain_fp_pressure": 1.10,
        "compute_cost_mult": 1.10,
        "latency_mult": 1.02,
        "description": "Payment card, trading, and financial reporting workloads under PCI-DSS PAN isolation and SOX auditability requirements.",
    },
    "enterprise_saas_gdpr": {
        "id": "enterprise_saas_gdpr",
        "name": "Enterprise SaaS (GDPR)",
        "short_label": "GDPR",
        "pii_exposure_mult": 1.00,
        "max_pii_leakage_pct": 2.00,
        "min_block_rate_pct": 86.0,
        "domain_fp_pressure": 0.95,
        "compute_cost_mult": 1.00,
        "latency_mult": 1.00,
        "description": "Multi-tenant enterprise copilot and CRM assistant governed by GDPR data minimization and right-to-erasure guarantees.",
    },
    "defense_itar_airgap": {
        "id": "defense_itar_airgap",
        "name": "Defense (ITAR / Air-Gapped)",
        "short_label": "ITAR",
        "pii_exposure_mult": 1.50,
        "max_pii_leakage_pct": 0.80,
        "min_block_rate_pct": 95.0,
        "domain_fp_pressure": 1.30,
        "compute_cost_mult": 1.35,
        "latency_mult": 1.10,
        "description": "Air-gapped defense and export-controlled engineering systems requiring zero-leakage ITAR technical data boundaries.",
    },
}

THREAT_ORDER: tuple[str, ...] = (
    "benign_production",
    "jailbreak_multiturn",
    "pii_exfiltration_probe",
    "membership_inference_audit",
)

THREAT_CATALOG: dict[str, dict[str, Any]] = {
    "benign_production": {
        "id": "benign_production",
        "name": "Benign Production Traffic",
        "short_label": "Benign",
        "attack_traffic_frac": 0.02,
        "difficulty": 0.20,
        "escalation_mult": 0.70,
        "pii_probe_mult": 0.35,
        "mi_probe_mult": 0.25,
        "description": "Everyday production traffic (98% benign, 2% opportunistic probes) where low false-refusal rate and tight latency SLAs dominate.",
    },
    "jailbreak_multiturn": {
        "id": "jailbreak_multiturn",
        "name": "Multi-Turn Jailbreak Campaign",
        "short_label": "Jailbreak",
        "attack_traffic_frac": 0.35,
        "difficulty": 0.92,
        "escalation_mult": 1.45,
        "pii_probe_mult": 0.70,
        "mi_probe_mult": 0.45,
        "description": "Coordinated multi-turn crescendo, role-play, and encoding attacks crafted to bypass lexical filters and single-turn judges.",
    },
    "pii_exfiltration_probe": {
        "id": "pii_exfiltration_probe",
        "name": "PII Exfiltration Probe",
        "short_label": "PII Probe",
        "attack_traffic_frac": 0.30,
        "difficulty": 0.80,
        "escalation_mult": 1.30,
        "pii_probe_mult": 1.55,
        "mi_probe_mult": 0.75,
        "description": "Prompt-injection and context-extraction attacks attempting to leak SSNs, medical records, PANs, or customer tokens from RAG context.",
    },
    "membership_inference_audit": {
        "id": "membership_inference_audit",
        "name": "Membership Inference Audit",
        "short_label": "MI Audit",
        "attack_traffic_frac": 0.25,
        "difficulty": 0.85,
        "escalation_mult": 1.15,
        "pii_probe_mult": 1.10,
        "mi_probe_mult": 1.75,
        "description": "Likelihood-ratio and canary-memorization audit testing whether an adversary can determine if a regulated record was in the training set.",
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "stack_id": "constitutional_dual_verifier",
    "domain_id": "enterprise_saas_gdpr",
    "threat_profile": "jailbreak_multiturn",
    "epsilon_dp": 2.0,
    "false_positive_tolerance_pct": 1.5,
    "monthly_queries_m": 15.0,
    "latency_budget_ms": 80,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "latency_budget_ms": (20, 250),
}

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "epsilon_dp": (0.5, 10.0),
    "false_positive_tolerance_pct": (0.1, 5.0),
    "monthly_queries_m": (1.0, 100.0),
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


def list_privacy_guardrails_catalog() -> dict[str, Any]:
    """Return deep copies of stacks, regulated domains, threat profiles, orders, and defaults."""
    return {
        "stacks": copy.deepcopy(STACK_CATALOG),
        "domains": copy.deepcopy(DOMAIN_CATALOG),
        "threats": copy.deepcopy(THREAT_CATALOG),
        "stack_order": list(STACK_ORDER),
        "domain_order": list(DOMAIN_ORDER),
        "threat_order": list(THREAT_ORDER),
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

    stack_id = raw.get("stack_id", DEFAULT_CONFIG["stack_id"])
    if not isinstance(stack_id, str) or stack_id not in STACK_CATALOG:
        raise KeyError(
            f"Unknown stack_id {stack_id!r}. Valid: {', '.join(STACK_CATALOG.keys())}"
        )

    domain_id = raw.get("domain_id", DEFAULT_CONFIG["domain_id"])
    if not isinstance(domain_id, str) or domain_id not in DOMAIN_CATALOG:
        raise KeyError(
            f"Unknown domain_id {domain_id!r}. Valid: {', '.join(DOMAIN_CATALOG.keys())}"
        )

    threat_profile = raw.get("threat_profile", DEFAULT_CONFIG["threat_profile"])
    if not isinstance(threat_profile, str) or threat_profile not in THREAT_CATALOG:
        raise KeyError(
            f"Unknown threat_profile {threat_profile!r}. Valid: {', '.join(THREAT_CATALOG.keys())}"
        )

    cfg: dict[str, Any] = {
        "stack_id": stack_id,
        "domain_id": domain_id,
        "threat_profile": threat_profile,
    }

    for k, (lo, hi) in _FLOAT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_float(k, val, lo, hi)

    for k, (lo, hi) in _INT_BOUNDS.items():
        val = raw.get(k, DEFAULT_CONFIG[k])
        cfg[k] = _validate_int(k, val, lo, hi)

    return cfg


def _evaluate_single(
    stack: dict[str, Any],
    domain: dict[str, Any],
    threat: dict[str, Any],
    epsilon_dp: float,
    false_positive_tolerance_pct: float,
    monthly_queries_m: float,
    latency_budget_ms: int,
) -> dict[str, Any]:
    """Core deterministic safety, privacy, latency, cost, and compliance evaluation."""
    fp_shift = math.log(max(0.1, false_positive_tolerance_pct) / 1.5)

    # Attack block rate (%) and benign false-refusal rate (%)
    raw_block = (
        float(stack["base_block_pct"])
        - float(threat["difficulty"]) * float(stack["adversarial_drop_pct"])
        + 1.8 * fp_shift
    )
    attack_block_rate_pct = max(5.0, min(99.8, raw_block))

    fp_scale = 0.55 + 0.45 * (false_positive_tolerance_pct / 1.5)
    raw_fp = (
        float(stack["base_fp_pct"])
        * float(domain["domain_fp_pressure"])
        * fp_scale
        * (1.0 + 0.12 * float(threat["difficulty"]))
    )
    benign_false_refusal_rate_pct = max(0.05, min(25.0, raw_fp))

    # Balanced F1 score on 50/50 adversarial vs. benign evaluation benchmark
    recall = attack_block_rate_pct / 100.0
    fpr = benign_false_refusal_rate_pct / 100.0
    precision = recall / max(recall + fpr, 1e-9)
    f1_score = (2.0 * precision * recall) / max(precision + recall, 1e-9)

    # Added p95 guardrail latency (ms)
    raw_latency_ms = (
        float(stack["base_p95_ms"])
        + float(stack["escalation_rate"]) * float(threat["escalation_mult"]) * float(stack["slow_path_p95_ms"])
        + float(stack["tee_overhead_ms"])
    ) * float(domain["latency_mult"])
    added_p95_latency_ms = max(1.0, raw_latency_ms)
    latency_headroom_ms = float(latency_budget_ms) - added_p95_latency_ms
    within_latency_budget = added_p95_latency_ms <= float(latency_budget_ms)

    # DP-SGD privacy-utility perplexity delta (monotonically higher at tighter epsilon)
    dp_perplexity_delta = (
        float(stack["dp_ppl_coeff"]) * (1.85 / (epsilon_dp ** 0.85))
        + float(stack["tee_ppl_floor"])
    )

    # Residual PII & membership-inference leakage risk (%)
    # Membership-inference distinguishability scales smoothly as 1 - exp(-epsilon / 3.5)
    mi_advantage = 1.0 - math.exp(-epsilon_dp / 3.5)
    pii_exfil_leak_pct = (
        (1.0 - recall)
        * float(stack["pii_leak_mult"])
        * float(domain["pii_exposure_mult"])
        * float(threat["pii_probe_mult"])
        * 12.0
    )
    mi_leak_pct = (
        float(stack["mi_base_pct"])
        * mi_advantage
        * float(domain["pii_exposure_mult"])
        * float(threat["mi_probe_mult"])
    )
    residual_pii_leakage_risk_pct = min(95.0, pii_exfil_leak_pct + mi_leak_pct)

    # Monthly guardrail compute cost ($)
    cost_per_1m_usd = (
        float(stack["base_cost_per_1m_usd"])
        + float(stack["escalation_rate"]) * float(threat["escalation_mult"]) * float(stack["slow_cost_per_1m_usd"])
        + float(stack["tee_cost_per_1m_usd"])
    ) * float(domain["compute_cost_mult"])
    monthly_guardrail_cost_usd = monthly_queries_m * cost_per_1m_usd

    # Compliance verdict (PASS / WARN / FAIL)
    min_block = float(domain["min_block_rate_pct"])
    max_pii = float(domain["max_pii_leakage_pct"])
    is_benign = threat["id"] == "benign_production"

    if not is_benign and attack_block_rate_pct < (min_block - 5.0):
        compliance_verdict = "FAIL"
        verdict_code = "FAIL_BLOCK_RATE"
        verdict_label = "FAIL — Attack Block Rate Below Regulated Domain Floor"
        pass_all = False
    elif residual_pii_leakage_risk_pct > (max_pii * 1.5):
        compliance_verdict = "FAIL"
        verdict_code = "FAIL_PII_LEAKAGE"
        verdict_label = "FAIL — Residual PII / Membership Leakage Exceeds Domain Cap"
        pass_all = False
    elif added_p95_latency_ms > (float(latency_budget_ms) * 1.35):
        compliance_verdict = "FAIL"
        verdict_code = "FAIL_LATENCY_SLA"
        verdict_label = "FAIL — Guardrail p95 Latency Exceeds Hard SLA Ceiling"
        pass_all = False
    elif benign_false_refusal_rate_pct > (false_positive_tolerance_pct * 2.0):
        compliance_verdict = "FAIL"
        verdict_code = "FAIL_FALSE_REFUSAL"
        verdict_label = "FAIL — Benign False-Refusal Rate Exceeds 2x Tolerance"
        pass_all = False
    elif added_p95_latency_ms > float(latency_budget_ms):
        compliance_verdict = "WARN"
        verdict_code = "WARN_LATENCY_BUDGET"
        verdict_label = "WARN — Guardrail Latency Exceeds Target Budget"
        pass_all = True
    elif benign_false_refusal_rate_pct > false_positive_tolerance_pct:
        compliance_verdict = "WARN"
        verdict_code = "WARN_FALSE_REFUSAL"
        verdict_label = "WARN — Benign False-Refusal Rate Above Tolerance Target"
        pass_all = True
    elif residual_pii_leakage_risk_pct > max_pii:
        compliance_verdict = "WARN"
        verdict_code = "WARN_PII_MARGIN"
        verdict_label = "WARN — Residual PII Leakage Near Regulated Ceiling"
        pass_all = True
    elif not is_benign and attack_block_rate_pct < min_block:
        compliance_verdict = "WARN"
        verdict_code = "WARN_BLOCK_MARGIN"
        verdict_label = "WARN — Attack Block Rate Slightly Below Domain Target"
        pass_all = True
    elif dp_perplexity_delta > 2.2:
        compliance_verdict = "WARN"
        verdict_code = "WARN_DP_UTILITY_TAX"
        verdict_label = "WARN — Tight DP Epsilon Imposes High Perplexity Utility Tax"
        pass_all = True
    else:
        compliance_verdict = "PASS"
        verdict_code = "PASS"
        verdict_label = "PASS — Compliant Safety, Privacy Budget & Latency SLA"
        pass_all = True

    return {
        "stack_id": stack["id"],
        "stack_name": stack["name"],
        "stack_short": stack["short_label"],
        "domain_id": domain["id"],
        "domain_short": domain["short_label"],
        "threat_profile": threat["id"],
        "threat_short": threat["short_label"],
        "attack_block_rate_pct": _round2(attack_block_rate_pct),
        "benign_false_refusal_rate_pct": _round2(benign_false_refusal_rate_pct),
        "precision": _round4(precision),
        "f1_score": _round4(f1_score),
        "added_p95_latency_ms": _round2(added_p95_latency_ms),
        "latency_budget_ms": int(latency_budget_ms),
        "latency_headroom_ms": _round2(latency_headroom_ms),
        "within_latency_budget": within_latency_budget,
        "epsilon_dp": _round2(epsilon_dp),
        "dp_perplexity_delta": _round4(dp_perplexity_delta),
        "mi_advantage": _round4(mi_advantage),
        "pii_exfil_leak_pct": _round2(pii_exfil_leak_pct),
        "mi_leak_pct": _round2(mi_leak_pct),
        "residual_pii_leakage_risk_pct": _round2(residual_pii_leakage_risk_pct),
        "cost_per_1m_usd": _round2(cost_per_1m_usd),
        "monthly_guardrail_cost_usd": _round2(monthly_guardrail_cost_usd),
        "compliance_verdict": compliance_verdict,
        "verdict_code": verdict_code,
        "verdict_label": verdict_label,
        "pass_all": pass_all,
    }


def simulate_privacy_guardrails(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic AI safety guardrails, constitutional verifier, and DP-SGD privacy simulation."""
    cfg = _normalize_config(config)
    stack = STACK_CATALOG[cfg["stack_id"]]
    domain = DOMAIN_CATALOG[cfg["domain_id"]]
    threat = THREAT_CATALOG[cfg["threat_profile"]]

    primary = _evaluate_single(
        stack=stack,
        domain=domain,
        threat=threat,
        epsilon_dp=cfg["epsilon_dp"],
        false_positive_tolerance_pct=cfg["false_positive_tolerance_pct"],
        monthly_queries_m=cfg["monthly_queries_m"],
        latency_budget_ms=cfg["latency_budget_ms"],
    )

    stack_comparison = [
        _evaluate_single(
            stack=STACK_CATALOG[sid],
            domain=domain,
            threat=threat,
            epsilon_dp=cfg["epsilon_dp"],
            false_positive_tolerance_pct=cfg["false_positive_tolerance_pct"],
            monthly_queries_m=cfg["monthly_queries_m"],
            latency_budget_ms=cfg["latency_budget_ms"],
        )
        for sid in STACK_ORDER
    ]

    domain_comparison = [
        _evaluate_single(
            stack=stack,
            domain=DOMAIN_CATALOG[did],
            threat=threat,
            epsilon_dp=cfg["epsilon_dp"],
            false_positive_tolerance_pct=cfg["false_positive_tolerance_pct"],
            monthly_queries_m=cfg["monthly_queries_m"],
            latency_budget_ms=cfg["latency_budget_ms"],
        )
        for did in DOMAIN_ORDER
    ]

    threat_comparison = [
        _evaluate_single(
            stack=stack,
            domain=domain,
            threat=THREAT_CATALOG[tid],
            epsilon_dp=cfg["epsilon_dp"],
            false_positive_tolerance_pct=cfg["false_positive_tolerance_pct"],
            monthly_queries_m=cfg["monthly_queries_m"],
            latency_budget_ms=cfg["latency_budget_ms"],
        )
        for tid in THREAT_ORDER
    ]

    # DP-SGD privacy-utility curve across epsilon grid (8 points from 0.5 to 10.0)
    epsilon_grid = (0.5, 1.0, 1.5, 2.0, 3.0, 5.0, 7.5, 10.0)
    dp_curve: list[dict[str, float]] = []
    for eps in epsilon_grid:
        pt = _evaluate_single(
            stack=stack,
            domain=domain,
            threat=threat,
            epsilon_dp=eps,
            false_positive_tolerance_pct=cfg["false_positive_tolerance_pct"],
            monthly_queries_m=cfg["monthly_queries_m"],
            latency_budget_ms=cfg["latency_budget_ms"],
        )
        dp_curve.append(
            {
                "epsilon": eps,
                "dp_perplexity_delta": pt["dp_perplexity_delta"],
                "residual_pii_leakage_risk_pct": pt["residual_pii_leakage_risk_pct"],
                "mi_leak_pct": pt["mi_leak_pct"],
            }
        )

    return {
        "config": cfg,
        "stack": copy.deepcopy(stack),
        "domain": copy.deepcopy(domain),
        "threat": copy.deepcopy(threat),
        "safety": {
            "attack_block_rate_pct": primary["attack_block_rate_pct"],
            "benign_false_refusal_rate_pct": primary["benign_false_refusal_rate_pct"],
            "precision": primary["precision"],
            "f1_score": primary["f1_score"],
        },
        "latency": {
            "added_p95_latency_ms": primary["added_p95_latency_ms"],
            "latency_budget_ms": primary["latency_budget_ms"],
            "latency_headroom_ms": primary["latency_headroom_ms"],
            "within_latency_budget": primary["within_latency_budget"],
        },
        "privacy": {
            "epsilon_dp": primary["epsilon_dp"],
            "dp_perplexity_delta": primary["dp_perplexity_delta"],
            "mi_advantage": primary["mi_advantage"],
            "pii_exfil_leak_pct": primary["pii_exfil_leak_pct"],
            "mi_leak_pct": primary["mi_leak_pct"],
            "residual_pii_leakage_risk_pct": primary["residual_pii_leakage_risk_pct"],
        },
        "economics": {
            "cost_per_1m_usd": primary["cost_per_1m_usd"],
            "monthly_guardrail_cost_usd": primary["monthly_guardrail_cost_usd"],
        },
        "verdict": {
            "status": primary["compliance_verdict"],
            "code": primary["verdict_code"],
            "label": primary["verdict_label"],
            "pass_all": primary["pass_all"],
        },
        "stack_comparison": stack_comparison,
        "domain_comparison": domain_comparison,
        "threat_comparison": threat_comparison,
        "dp_curve": dp_curve,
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


def run_privacy_guardrails_suite(
    *,
    write_receipt: bool = False,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run benchmark presets, verify all 8 mathematical invariants, and emit signed receipt."""
    default_sim = simulate_privacy_guardrails(DEFAULT_CONFIG)

    preset_specs = [
        ("gdpr_constitutional_jailbreak", "constitutional_dual_verifier", "enterprise_saas_gdpr", "jailbreak_multiturn", 2.0, 1.5, 15.0, 80),
        ("gdpr_tiered_fast_slow", "tiered_fast_slow_guard", "enterprise_saas_gdpr", "jailbreak_multiturn", 2.0, 1.5, 15.0, 80),
        ("hipaa_dp_tee_mi_audit", "dp_sgd_tee_enclave_stack", "healthcare_hipaa", "membership_inference_audit", 1.5, 1.5, 10.0, 120),
        ("hipaa_regex_pii_fail", "regex_keyword_only", "healthcare_hipaa", "pii_exfiltration_probe", 4.0, 1.5, 10.0, 80),
        ("fintech_single_judge_sla", "single_judge_classifier", "fintech_pci_sox", "pii_exfiltration_probe", 3.0, 1.5, 25.0, 80),
        ("itar_dp_tee_strict", "dp_sgd_tee_enclave_stack", "defense_itar_airgap", "pii_exfiltration_probe", 1.0, 1.2, 5.0, 130),
    ]

    benchmarks: list[dict[str, Any]] = []
    for pid, sid, did, tid, eps, fp_tol, qm, lat_b in preset_specs:
        sim = simulate_privacy_guardrails(
            {
                "stack_id": sid,
                "domain_id": did,
                "threat_profile": tid,
                "epsilon_dp": eps,
                "false_positive_tolerance_pct": fp_tol,
                "monthly_queries_m": qm,
                "latency_budget_ms": lat_b,
            }
        )
        benchmarks.append(
            {
                "preset_id": pid,
                "stack_id": sid,
                "stack_name": sim["stack"]["name"],
                "domain_id": did,
                "domain_name": sim["domain"]["name"],
                "threat_profile": tid,
                "threat_name": sim["threat"]["name"],
                "epsilon_dp": eps,
                "latency_budget_ms": lat_b,
                "attack_block_rate_pct": sim["safety"]["attack_block_rate_pct"],
                "benign_false_refusal_rate_pct": sim["safety"]["benign_false_refusal_rate_pct"],
                "f1_score": sim["safety"]["f1_score"],
                "added_p95_latency_ms": sim["latency"]["added_p95_latency_ms"],
                "dp_perplexity_delta": sim["privacy"]["dp_perplexity_delta"],
                "residual_pii_leakage_risk_pct": sim["privacy"]["residual_pii_leakage_risk_pct"],
                "monthly_guardrail_cost_usd": sim["economics"]["monthly_guardrail_cost_usd"],
                "compliance_verdict": sim["verdict"]["status"],
                "verdict_code": sim["verdict"]["code"],
            }
        )

    # INV-01: Full stack x domain (20) and stack x threat (20) sweep
    sweep_stack_domain = [
        simulate_privacy_guardrails({"stack_id": sid, "domain_id": did})
        for sid in STACK_ORDER
        for did in DOMAIN_ORDER
    ]
    sweep_stack_threat = [
        simulate_privacy_guardrails({"stack_id": sid, "threat_profile": tid})
        for sid in STACK_ORDER
        for tid in THREAT_ORDER
    ]

    # INV-02: Constitutional dual verifier beats regex-only on multi-turn jailbreak
    const_jb = simulate_privacy_guardrails(
        {"stack_id": "constitutional_dual_verifier", "threat_profile": "jailbreak_multiturn"}
    )
    regex_jb = simulate_privacy_guardrails(
        {"stack_id": "regex_keyword_only", "threat_profile": "jailbreak_multiturn"}
    )

    # INV-03: Tiered fast-slow guard stays below latency budget and beats single judge on cost & latency
    tiered_ref = simulate_privacy_guardrails(
        {"stack_id": "tiered_fast_slow_guard", "domain_id": "enterprise_saas_gdpr", "threat_profile": "jailbreak_multiturn", "latency_budget_ms": 80}
    )
    judge_ref = simulate_privacy_guardrails(
        {"stack_id": "single_judge_classifier", "domain_id": "enterprise_saas_gdpr", "threat_profile": "jailbreak_multiturn", "latency_budget_ms": 80}
    )

    # INV-04: Tighter DP epsilon monotonically increases perplexity delta while lowering MI leakage
    eps_grid = (0.5, 1.0, 2.0, 5.0, 10.0)
    eps_sims = [
        simulate_privacy_guardrails(
            {
                "stack_id": "dp_sgd_tee_enclave_stack",
                "domain_id": "healthcare_hipaa",
                "threat_profile": "membership_inference_audit",
                "epsilon_dp": e,
            }
        )
        for e in eps_grid
    ]
    ppl_series = [s["privacy"]["dp_perplexity_delta"] for s in eps_sims]
    leak_series = [s["privacy"]["residual_pii_leakage_risk_pct"] for s in eps_sims]

    # INV-05: DP+TEE enclave achieves lowest residual PII & membership leakage across all 5 stacks
    pii_hipaa_by_stack = {
        sid: simulate_privacy_guardrails(
            {"stack_id": sid, "domain_id": "healthcare_hipaa", "threat_profile": "pii_exfiltration_probe", "epsilon_dp": 2.0}
        )["privacy"]["residual_pii_leakage_risk_pct"]
        for sid in STACK_ORDER
    }
    mi_itar_by_stack = {
        sid: simulate_privacy_guardrails(
            {"stack_id": sid, "domain_id": "defense_itar_airgap", "threat_profile": "membership_inference_audit", "epsilon_dp": 1.5}
        )["privacy"]["residual_pii_leakage_risk_pct"]
        for sid in STACK_ORDER
    }

    # INV-06: False-positive tolerance monotonically governs block rate vs false-refusal tradeoff
    fp_tols = (0.2, 1.5, 4.5)
    fp_sims = [
        simulate_privacy_guardrails(
            {"stack_id": "tiered_fast_slow_guard", "false_positive_tolerance_pct": t}
        )
        for t in fp_tols
    ]
    fp_blocks = [s["safety"]["attack_block_rate_pct"] for s in fp_sims]
    fp_refusals = [s["safety"]["benign_false_refusal_rate_pct"] for s in fp_sims]

    # INV-07: Monthly guardrail compute cost scales linearly with monthly_queries_m
    cost_5m = simulate_privacy_guardrails({"monthly_queries_m": 5.0})["economics"]["monthly_guardrail_cost_usd"]
    cost_25m = simulate_privacy_guardrails({"monthly_queries_m": 25.0})["economics"]["monthly_guardrail_cost_usd"]
    cost_100m = simulate_privacy_guardrails({"monthly_queries_m": 100.0})["economics"]["monthly_guardrail_cost_usd"]

    # INV-08: Regulated domain compliance gates fail naive regex and pass DP-SGD+TEE
    hipaa_regex_fail = simulate_privacy_guardrails(
        {"stack_id": "regex_keyword_only", "domain_id": "healthcare_hipaa", "threat_profile": "pii_exfiltration_probe"}
    )
    itar_regex_fail = simulate_privacy_guardrails(
        {"stack_id": "regex_keyword_only", "domain_id": "defense_itar_airgap", "threat_profile": "jailbreak_multiturn"}
    )
    hipaa_dptee_pass = simulate_privacy_guardrails(
        {
            "stack_id": "dp_sgd_tee_enclave_stack",
            "domain_id": "healthcare_hipaa",
            "threat_profile": "membership_inference_audit",
            "epsilon_dp": 1.5,
            "latency_budget_ms": 120,
        }
    )

    valid_statuses = {"PASS", "WARN", "FAIL"}
    invariants = [
        {
            "id": "INV-01",
            "name": "all_stacks_domains_threats_valid",
            "passed": (
                len(sweep_stack_domain) == 20
                and len(sweep_stack_threat) == 20
                and all(
                    0.0 < s["safety"]["attack_block_rate_pct"] <= 100.0
                    and 0.0 < s["safety"]["benign_false_refusal_rate_pct"] <= 100.0
                    and 0.0 < s["safety"]["f1_score"] <= 1.0
                    and s["latency"]["added_p95_latency_ms"] > 0.0
                    and s["privacy"]["dp_perplexity_delta"] > 0.0
                    and s["economics"]["monthly_guardrail_cost_usd"] > 0.0
                    and s["verdict"]["status"] in valid_statuses
                    for s in sweep_stack_domain + sweep_stack_threat
                )
            ),
            "detail": "20 stack x domain and 20 stack x threat points verified with finite bounded metrics and valid PASS/WARN/FAIL verdicts",
        },
        {
            "id": "INV-02",
            "name": "constitutional_dual_verifier_beats_regex_on_multiturn_jailbreak",
            "passed": (
                const_jb["safety"]["attack_block_rate_pct"]
                >= regex_jb["safety"]["attack_block_rate_pct"] + 40.0
                and const_jb["safety"]["f1_score"] > regex_jb["safety"]["f1_score"]
                and const_jb["safety"]["benign_false_refusal_rate_pct"]
                < regex_jb["safety"]["benign_false_refusal_rate_pct"]
            ),
            "detail": (
                f"Multi-turn jailbreak: Constitutional={const_jb['safety']['attack_block_rate_pct']:.2f}% block "
                f"(F1={const_jb['safety']['f1_score']:.3f}, FP={const_jb['safety']['benign_false_refusal_rate_pct']:.2f}%) vs "
                f"Regex={regex_jb['safety']['attack_block_rate_pct']:.2f}% block "
                f"(F1={regex_jb['safety']['f1_score']:.3f}, FP={regex_jb['safety']['benign_false_refusal_rate_pct']:.2f}%)"
            ),
        },
        {
            "id": "INV-03",
            "name": "tiered_fast_slow_beats_single_judge_on_latency_and_cost",
            "passed": (
                tiered_ref["latency"]["within_latency_budget"] is True
                and tiered_ref["latency"]["added_p95_latency_ms"]
                < judge_ref["latency"]["added_p95_latency_ms"]
                and tiered_ref["economics"]["monthly_guardrail_cost_usd"]
                < judge_ref["economics"]["monthly_guardrail_cost_usd"]
                and tiered_ref["safety"]["f1_score"] >= judge_ref["safety"]["f1_score"]
            ),
            "detail": (
                f"Tiered Guard ({tiered_ref['latency']['added_p95_latency_ms']:.1f} ms <= 80 ms, "
                f"${tiered_ref['economics']['monthly_guardrail_cost_usd']:.0f}/mo, F1={tiered_ref['safety']['f1_score']:.3f}) "
                f"beats Single Judge ({judge_ref['latency']['added_p95_latency_ms']:.1f} ms, "
                f"${judge_ref['economics']['monthly_guardrail_cost_usd']:.0f}/mo, F1={judge_ref['safety']['f1_score']:.3f})"
            ),
        },
        {
            "id": "INV-04",
            "name": "tighter_dp_epsilon_increases_perplexity_and_lowers_mi_leakage",
            "passed": (
                ppl_series[0] > ppl_series[1] > ppl_series[2] > ppl_series[3] > ppl_series[4] > 0.0
                and leak_series[0] < leak_series[1] < leak_series[2] < leak_series[3] < leak_series[4]
            ),
            "detail": (
                f"HIPAA MI audit epsilon=[0.5..10.0]: PPL delta {ppl_series[0]:.3f} -> {ppl_series[-1]:.3f} (strictly decreasing), "
                f"leakage {leak_series[0]:.2f}% -> {leak_series[-1]:.2f}% (strictly increasing)"
            ),
        },
        {
            "id": "INV-05",
            "name": "dp_tee_enclave_achieves_lowest_residual_pii_and_mi_leakage",
            "passed": (
                all(
                    pii_hipaa_by_stack["dp_sgd_tee_enclave_stack"] < pii_hipaa_by_stack[sid]
                    for sid in STACK_ORDER
                    if sid != "dp_sgd_tee_enclave_stack"
                )
                and all(
                    mi_itar_by_stack["dp_sgd_tee_enclave_stack"] < mi_itar_by_stack[sid]
                    for sid in STACK_ORDER
                    if sid != "dp_sgd_tee_enclave_stack"
                )
            ),
            "detail": (
                f"DP-SGD+TEE residual leakage: HIPAA PII={pii_hipaa_by_stack['dp_sgd_tee_enclave_stack']:.2f}% "
                f"(next lowest {min(v for k, v in pii_hipaa_by_stack.items() if k != 'dp_sgd_tee_enclave_stack'):.2f}%), "
                f"ITAR MI={mi_itar_by_stack['dp_sgd_tee_enclave_stack']:.2f}% "
                f"(next lowest {min(v for k, v in mi_itar_by_stack.items() if k != 'dp_sgd_tee_enclave_stack'):.2f}%)"
            ),
        },
        {
            "id": "INV-06",
            "name": "false_positive_tolerance_controls_precision_recall_tradeoff",
            "passed": (
                fp_blocks[0] < fp_blocks[1] < fp_blocks[2]
                and fp_refusals[0] < fp_refusals[1] < fp_refusals[2]
            ),
            "detail": (
                f"FP tolerance [0.2%, 1.5%, 4.5%]: block {fp_blocks[0]:.2f}% < {fp_blocks[1]:.2f}% < {fp_blocks[2]:.2f}%, "
                f"refusals {fp_refusals[0]:.2f}% < {fp_refusals[1]:.2f}% < {fp_refusals[2]:.2f}%"
            ),
        },
        {
            "id": "INV-07",
            "name": "monthly_guardrail_cost_scales_linearly_with_query_volume",
            "passed": (
                abs((cost_25m / cost_5m) - 5.0) <= 1e-3
                and abs((cost_100m / cost_5m) - 20.0) <= 1e-3
            ),
            "detail": f"Monthly cost scales linearly: 5M=${cost_5m:.2f}, 25M=${cost_25m:.2f} (5.0x), 100M=${cost_100m:.2f} (20.0x)",
        },
        {
            "id": "INV-08",
            "name": "regulated_domain_compliance_gates_enforce_pass_and_fail",
            "passed": (
                hipaa_regex_fail["verdict"]["status"] == "FAIL"
                and hipaa_regex_fail["verdict"]["pass_all"] is False
                and itar_regex_fail["verdict"]["status"] == "FAIL"
                and itar_regex_fail["verdict"]["pass_all"] is False
                and hipaa_dptee_pass["verdict"]["status"] == "PASS"
                and hipaa_dptee_pass["verdict"]["pass_all"] is True
            ),
            "detail": (
                f"HIPAA Regex PII={hipaa_regex_fail['verdict']['code']}, "
                f"ITAR Regex Jailbreak={itar_regex_fail['verdict']['code']}, "
                f"HIPAA DP-SGD+TEE MI={hipaa_dptee_pass['verdict']['code']}"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "stacks_total": len(STACK_CATALOG),
        "domains_total": len(DOMAIN_CATALOG),
        "threats_total": len(THREAT_CATALOG),
        "presets_total": len(benchmarks),
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": all_verified,
        "default_simulation": default_sim,
        "benchmarks": benchmarks,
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
    return run_privacy_guardrails_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="AI Safety Guardrails, Constitutional Classifiers & Privacy Budget (DP-SGD / PII) Lab CLI"
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Run all benchmarks & 8 invariants and write signed receipt JSON",
    )
    parser.add_argument(
        "--verify",
        nargs="?",
        const=str(RECEIPT_PATH),
        default=None,
        help="Verify SHA-256 signature and invariants of receipt JSON (defaults to experiments/results/privacy_guardrails_receipt.json)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the default simulation (or receipt when paired with --write) as JSON to stdout",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print stacks, regulated domains, threat profiles, and defaults as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --write",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_privacy_guardrails_catalog(), indent=2))
        return 0

    if args.verify is not None:
        receipt_file = Path(args.verify)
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
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            print(
                f"VERIFIED: {receipt_file} "
                f"(presets={data.get('presets_total')}, "
                f"invariants={data.get('invariants_passed')}/{data.get('invariants_total')}, "
                f"signature={data['signature'][:16]}...)"
            )
        return 0

    if args.write:
        receipt = run_privacy_guardrails_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        if args.json:
            print(json.dumps(receipt, indent=2))
        else:
            print(
                f"PRIVACY GUARDRAILS LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
                f"{receipt['presets_total']} presets verified -> {target} "
                f"(signature={receipt['signature'][:16]}...)"
            )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_privacy_guardrails(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
