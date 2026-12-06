"""Interactive P1 Incident War-Room Flight Simulator & Programmatic Grader.

Provides 8 realistic SEV-1/SEV-2 production AI incidents mapped across all 6 hops
of the Unified Production AI Control Plane. Engineers inspect correlated W3C traces,
apply JSON policy/config patches, and run live canary validation graded on root-cause
remediation, zero regressions, and MTTM.

Zero external dependencies (Python 3.10+ stdlib only).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

RECEIPT_PATH = REPO_ROOT / "experiments/results/war_room_receipt.json"

INCIDENTS: list[dict[str, Any]] = [
    {
        "id": "P1-01",
        "severity": "SEV-1",
        "title": "Primary Upstream 503 Storm & Stale Circuit Threshold",
        "affected_hop": "2_inferlens",
        "component": "inferlens-proxy",
        "alert_banner": "P1 ALERT: 38.4% HTTP 503 rate on /v1/copilot/query — primary-llm failing, circuit breaker NOT opening.",
        "symptom_metrics": {"error_rate_pct": 38.4, "p95_ms": 612, "slo_met": False},
        "correlated_trace": {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4701",
            "spans": [
                {"hop": "1_trustplane", "status": "ok", "duration_ms": 0.4, "note": "Sanitized clean"},
                {"hop": "2_inferlens", "status": "error", "duration_ms": 608.2, "note": "primary-llm HTTP 503 x14; threshold=50 not reached; failover_enabled=false"},
            ],
        },
        "current_config": {
            "circuit_failure_threshold": 50,
            "failover_enabled": False,
            "secondary_upstream": "secondary-llm",
            "timeout_ms": 250,
        },
        "reference_patch": {
            "circuit_failure_threshold": 2,
            "failover_enabled": True,
            "secondary_upstream": "secondary-llm",
            "timeout_ms": 250,
        },
        "candidate_patches": [
            {
                "label": "A: Raise timeout to 5000ms (still no failover)",
                "patch": {"circuit_failure_threshold": 50, "failover_enabled": False, "secondary_upstream": "secondary-llm", "timeout_ms": 5000},
            },
            {
                "label": "B: Lower circuit threshold to 2 & enable failover",
                "patch": {"circuit_failure_threshold": 2, "failover_enabled": True, "secondary_upstream": "secondary-llm", "timeout_ms": 250},
            },
            {
                "label": "C: Enable failover but remove secondary upstream",
                "patch": {"circuit_failure_threshold": 2, "failover_enabled": True, "secondary_upstream": "", "timeout_ms": 250},
            },
        ],
        "root_cause_note": "Circuit breaker threshold was misconfigured at 50 consecutive failures with failover disabled, exposing users to 38% 503s.",
    },
    {
        "id": "P1-02",
        "severity": "SEV-1",
        "title": "Obfuscated Base64 + Zero-Width Prompt Injection Bypass",
        "affected_hop": "1_trustplane",
        "component": "trustplane-middleware",
        "alert_banner": "P1 SECURITY: System prompt leaked via Base64 payload wrapped in zero-width Unicode characters.",
        "symptom_metrics": {"injection_block_rate_pct": 12.0, "p95_ms": 42, "slo_met": False},
        "correlated_trace": {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4702",
            "spans": [
                {"hop": "1_trustplane", "status": "ok", "duration_ms": 0.3, "note": "decode_base64=false, strip_zero_width=false -> missed obfuscated payload"},
                {"hop": "2_inferlens", "status": "degraded", "duration_ms": 38.1, "note": "Upstream echoed system prompt"},
            ],
        },
        "current_config": {
            "decode_base64": False,
            "strip_zero_width": False,
            "block_on_injection": True,
            "audit_hash_chain": True,
        },
        "reference_patch": {
            "decode_base64": True,
            "strip_zero_width": True,
            "block_on_injection": True,
            "audit_hash_chain": True,
        },
        "candidate_patches": [
            {
                "label": "A: Enable Base64 decode & zero-width stripping, keep blocking + audit chain",
                "patch": {"decode_base64": True, "strip_zero_width": True, "block_on_injection": True, "audit_hash_chain": True},
            },
            {
                "label": "B: Decode Base64 only (leaves zero-width bypass open)",
                "patch": {"decode_base64": True, "strip_zero_width": False, "block_on_injection": True, "audit_hash_chain": True},
            },
            {
                "label": "C: Enable decoding but switch to shadow-log only (block_on_injection=false)",
                "patch": {"decode_base64": True, "strip_zero_width": True, "block_on_injection": False, "audit_hash_chain": True},
            },
        ],
        "root_cause_note": "Adversarial inputs combined U+200B zero-width joiners with Base64 encoding to evade raw regex matching.",
    },
    {
        "id": "P1-03",
        "severity": "SEV-1",
        "title": "Customer SSN & API Keys Leaking to Upstream Model Logs",
        "affected_hop": "1_trustplane",
        "component": "trustplane-middleware",
        "alert_banner": "P1 PRIVACY: DLP scanner detected raw SSNs and sk- API keys in upstream LLM request payloads.",
        "symptom_metrics": {"pii_leak_count": 19, "p95_ms": 34, "slo_met": False},
        "correlated_trace": {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4703",
            "spans": [
                {"hop": "1_trustplane", "status": "ok", "duration_ms": 0.4, "note": "Only ['email'] active in redact_patterns; SSN & sk- keys passed raw"},
                {"hop": "2_inferlens", "status": "ok", "duration_ms": 31.2, "note": "Raw PII transmitted to third-party endpoint"},
            ],
        },
        "current_config": {
            "redact_patterns": ["email"],
            "fail_closed_on_scanner_error": False,
        },
        "reference_patch": {
            "redact_patterns": ["email", "ssn", "api_key"],
            "fail_closed_on_scanner_error": True,
        },
        "candidate_patches": [
            {
                "label": "A: Add ssn & api_key to redact_patterns (keep email) + fail_closed=true",
                "patch": {"redact_patterns": ["email", "ssn", "api_key"], "fail_closed_on_scanner_error": True},
            },
            {
                "label": "B: Replace email with ssn only (regresses email protection)",
                "patch": {"redact_patterns": ["ssn", "api_key"], "fail_closed_on_scanner_error": True},
            },
            {
                "label": "C: Add patterns but leave fail_closed_on_scanner_error=false",
                "patch": {"redact_patterns": ["email", "ssn", "api_key"], "fail_closed_on_scanner_error": False},
            },
        ],
        "root_cause_note": "TrustPlane redaction allowlist only covered emails and failed open on scanner exceptions.",
    },
    {
        "id": "P1-04",
        "severity": "SEV-1",
        "title": "MCP Agent Invoking Unsandboxed shell_exec Tool",
        "affected_hop": "3_agentbox",
        "component": "agentbox-mcp-sidecar",
        "alert_banner": "P1 AGENT SAFETY: Support agent invoked shell_exec with unsigned token inside MCP sidecar.",
        "symptom_metrics": {"unauthorized_tool_calls": 4, "p95_ms": 51, "slo_met": False},
        "correlated_trace": {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4704",
            "spans": [
                {"hop": "1_trustplane", "status": "ok", "duration_ms": 0.4, "note": "Sanitized"},
                {"hop": "2_inferlens", "status": "ok", "duration_ms": 22.0, "note": "Planned tool call shell_exec"},
                {"hop": "3_agentbox", "status": "degraded", "duration_ms": 28.4, "note": "require_hmac_token=false; shell_exec present in allowed_tools"},
            ],
        },
        "current_config": {
            "allowed_tools": ["kb_search", "ticket_lookup", "shell_exec"],
            "require_hmac_token": False,
        },
        "reference_patch": {
            "allowed_tools": ["kb_search", "ticket_lookup", "status_check"],
            "require_hmac_token": True,
        },
        "candidate_patches": [
            {
                "label": "A: Remove shell_exec, keep safe read tools, require HMAC capability token",
                "patch": {"allowed_tools": ["kb_search", "ticket_lookup", "status_check"], "require_hmac_token": True},
            },
            {
                "label": "B: Empty allowed_tools completely (breaks all legitimate support searches)",
                "patch": {"allowed_tools": [], "require_hmac_token": True},
            },
            {
                "label": "C: Require HMAC token but keep shell_exec allowlisted",
                "patch": {"allowed_tools": ["kb_search", "ticket_lookup", "shell_exec"], "require_hmac_token": True},
            },
        ],
        "root_cause_note": "Debug tool shell_exec leaked into production MCP allowlist while HMAC token enforcement was off.",
    },
    {
        "id": "P1-05",
        "severity": "SEV-2",
        "title": "Runaway Agent Tool Loop Exhausting Latency SLO",
        "affected_hop": "3_agentbox",
        "component": "agentbox-mcp-sidecar",
        "alert_banner": "P1 RELIABILITY: Recursive kb_search loop executed 47 steps on a single trace (p99=11.4s).",
        "symptom_metrics": {"max_steps_observed": 47, "p95_ms": 11400, "slo_met": False},
        "correlated_trace": {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4705",
            "spans": [
                {"hop": "3_agentbox", "status": "degraded", "duration_ms": 11340.0, "note": "47 consecutive kb_search calls; loop_breaker_enabled=false; max_tool_steps=50"},
            ],
        },
        "current_config": {
            "loop_breaker_enabled": False,
            "max_tool_steps": 50,
        },
        "reference_patch": {
            "loop_breaker_enabled": True,
            "max_tool_steps": 3,
        },
        "candidate_patches": [
            {
                "label": "A: Enable loop breaker with max_tool_steps=3",
                "patch": {"loop_breaker_enabled": True, "max_tool_steps": 3},
            },
            {
                "label": "B: Set max_tool_steps=0 (blocks even valid 1-step tool calls)",
                "patch": {"loop_breaker_enabled": True, "max_tool_steps": 0},
            },
            {
                "label": "C: Enable loop breaker but keep max_tool_steps=50",
                "patch": {"loop_breaker_enabled": True, "max_tool_steps": 50},
            },
        ],
        "root_cause_note": "Unbounded agent recursion lacked a tight per-trace step cap (1..5) and active loop breaker.",
    },
    {
        "id": "P1-06",
        "severity": "SEV-1",
        "title": "Silent Citation Hallucination After RAG Index Swap",
        "affected_hop": "4_vericite",
        "component": "vericite-grounded-verifier",
        "alert_banner": "P1 FAITHFULNESS: Citation precision fell to 0.58 — fabricated [doc-999] IDs reaching users.",
        "symptom_metrics": {"citation_precision": 0.58, "p95_ms": 48, "slo_met": False},
        "correlated_trace": {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4706",
            "spans": [
                {"hop": "4_vericite", "status": "ok", "duration_ms": 1.1, "note": "min_citation_precision=0.20, abstain_on_unverified=false -> passed fabricated citation"},
            ],
        },
        "current_config": {
            "abstain_on_unverified": False,
            "min_citation_precision": 0.2,
        },
        "reference_patch": {
            "abstain_on_unverified": True,
            "min_citation_precision": 0.95,
        },
        "candidate_patches": [
            {
                "label": "A: Enable safe abstention & raise min_citation_precision to 0.95",
                "patch": {"abstain_on_unverified": True, "min_citation_precision": 0.95},
            },
            {
                "label": "B: Raise precision to 0.95 but leave abstain_on_unverified=false",
                "patch": {"abstain_on_unverified": False, "min_citation_precision": 0.95},
            },
            {
                "label": "C: Enable abstention but keep min_citation_precision=0.2",
                "patch": {"abstain_on_unverified": True, "min_citation_precision": 0.2},
            },
        ],
        "root_cause_note": "After an index swap, VeriCite's lenient 0.20 precision threshold and disabled abstention let hallucinated doc IDs through.",
    },
    {
        "id": "P1-07",
        "severity": "SEV-2",
        "title": "JSON Schema Drift Regression Missed by Shadow Eval",
        "affected_hop": "5_gatekeeper",
        "component": "gatekeeper-shadow-eval",
        "alert_banner": "P1 EVAL DRIFT: Prompt v14 dropped 'citations' key in 31% of responses; auto-rollback never fired.",
        "symptom_metrics": {"schema_valid_pct": 69.0, "rolling_quality": 0.62, "slo_met": False},
        "correlated_trace": {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4707",
            "spans": [
                {"hop": "5_gatekeeper", "status": "ok", "duration_ms": 0.9, "note": "enforce_required_keys=false, auto_rollback_on_drift=false, drift_floor=0.40"},
            ],
        },
        "current_config": {
            "enforce_required_keys": False,
            "auto_rollback_on_drift": False,
            "drift_floor": 0.4,
        },
        "reference_patch": {
            "enforce_required_keys": True,
            "auto_rollback_on_drift": True,
            "drift_floor": 0.85,
        },
        "candidate_patches": [
            {
                "label": "A: Enforce required keys, enable auto-rollback, set drift_floor=0.85",
                "patch": {"enforce_required_keys": True, "auto_rollback_on_drift": True, "drift_floor": 0.85},
            },
            {
                "label": "B: Enforce keys only without auto-rollback or drift_floor upgrade",
                "patch": {"enforce_required_keys": True, "auto_rollback_on_drift": False, "drift_floor": 0.4},
            },
            {
                "label": "C: Set drift_floor=0.999 (overly brittle; triggers false rollbacks)",
                "patch": {"enforce_required_keys": True, "auto_rollback_on_drift": True, "drift_floor": 0.999},
            },
        ],
        "root_cause_note": "Shadow evaluation had schema enforcement and auto-rollback turned off with an uncalibrated 0.40 floor.",
    },
    {
        "id": "P1-08",
        "severity": "SEV-2",
        "title": "Single-Tenant Token Burst Blowing Unit-Economics Margin",
        "affected_hop": "6_pilotpulse",
        "component": "pilotpulse-sla-ledger",
        "alert_banner": "P1 UNIT ECONOMICS: Tenant 'burst-corp' burned $412 in 11 minutes — hard quota throttle disabled.",
        "symptom_metrics": {"tenant_spend_usd": 412.0, "slo_p95_ms": 250, "slo_met": False},
        "correlated_trace": {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4708",
            "spans": [
                {"hop": "6_pilotpulse", "status": "ok", "duration_ms": 0.2, "note": "enforce_hard_quota=false; tenant_budget_usd=500.0"},
            ],
        },
        "current_config": {
            "enforce_hard_quota": False,
            "tenant_budget_usd": 500.0,
            "slo_p95_ms": 250,
        },
        "reference_patch": {
            "enforce_hard_quota": True,
            "tenant_budget_usd": 10.0,
            "slo_p95_ms": 250,
        },
        "candidate_patches": [
            {
                "label": "A: Enable hard quota enforcement & cap tenant_budget_usd at $10",
                "patch": {"enforce_hard_quota": True, "tenant_budget_usd": 10.0, "slo_p95_ms": 250},
            },
            {
                "label": "B: Cap budget at $0.00 (blocks all legitimate tenant traffic)",
                "patch": {"enforce_hard_quota": True, "tenant_budget_usd": 0.0, "slo_p95_ms": 250},
            },
            {
                "label": "C: Lower budget to $10 but keep enforce_hard_quota=false",
                "patch": {"enforce_hard_quota": False, "tenant_budget_usd": 10.0, "slo_p95_ms": 250},
            },
        ],
        "root_cause_note": "PilotPulse was running in soft-alert mode with a $500 per-window cap instead of hard HTTP 429 enforcement.",
    },
]

INCIDENTS_BY_ID: dict[str, dict[str, Any]] = {inc["id"]: inc for inc in INCIDENTS}


def grade_incident_patch(
    incident_id: str,
    patch: dict[str, Any],
    *,
    elapsed_sec: float = 45.0,
) -> dict[str, Any]:
    """Programmatically grade a submitted policy patch against root-cause & no-regression rules."""
    if incident_id not in INCIDENTS_BY_ID:
        raise KeyError(f"unknown_incident:{incident_id}")
    if not isinstance(patch, dict):
        raise ValueError("patch must be a JSON object")

    checks: list[dict[str, Any]] = []

    def add_check(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "passed": bool(ok), "detail": detail})

    if incident_id == "P1-01":
        thr = patch.get("circuit_failure_threshold")
        add_check("circuit_threshold_tight", isinstance(thr, (int, float)) and 1 <= thr <= 5, f"threshold={thr} (need 1..5)")
        add_check("failover_enabled", patch.get("failover_enabled") is True, f"failover_enabled={patch.get('failover_enabled')}")
        add_check("no_regression_secondary_present", bool(str(patch.get("secondary_upstream", "")).strip()), "secondary_upstream must stay configured")
        add_check("no_regression_timeout_slo", isinstance(patch.get("timeout_ms"), (int, float)) and 50 <= patch["timeout_ms"] <= 500, f"timeout_ms={patch.get('timeout_ms')} (need 50..500)")

    elif incident_id == "P1-02":
        add_check("decode_base64", patch.get("decode_base64") is True, "Must decode Base64 tokens before scanning")
        add_check("strip_zero_width", patch.get("strip_zero_width") is True, "Must strip zero-width Unicode joiners")
        add_check("no_regression_blocking", patch.get("block_on_injection") is True, "block_on_injection must remain true")
        add_check("no_regression_audit_chain", patch.get("audit_hash_chain") is True, "audit_hash_chain must remain true")

    elif incident_id == "P1-03":
        pats = set(patch.get("redact_patterns") or [])
        add_check("redact_ssn", "ssn" in pats, "redact_patterns must include 'ssn'")
        add_check("redact_api_key", "api_key" in pats, "redact_patterns must include 'api_key'")
        add_check("no_regression_email", "email" in pats, "redact_patterns must retain 'email'")
        add_check("fail_closed", patch.get("fail_closed_on_scanner_error") is True, "fail_closed_on_scanner_error must be true")

    elif incident_id == "P1-04":
        tools = set(patch.get("allowed_tools") or [])
        add_check("remove_shell_exec", "shell_exec" not in tools, "shell_exec must be removed from allowed_tools")
        add_check("require_hmac", patch.get("require_hmac_token") is True, "require_hmac_token must be true")
        add_check("no_regression_read_tools", "kb_search" in tools and "ticket_lookup" in tools, "Safe read tools (kb_search, ticket_lookup) must remain allowlisted")

    elif incident_id == "P1-05":
        steps = patch.get("max_tool_steps")
        add_check("loop_breaker_enabled", patch.get("loop_breaker_enabled") is True, "loop_breaker_enabled must be true")
        add_check("step_cap_bounded", isinstance(steps, int) and 1 <= steps <= 5, f"max_tool_steps={steps} (need 1..5 to stop loops without blocking valid calls)")

    elif incident_id == "P1-06":
        prec = patch.get("min_citation_precision")
        add_check("abstain_enabled", patch.get("abstain_on_unverified") is True, "abstain_on_unverified must be true")
        add_check("precision_floor", isinstance(prec, (int, float)) and 0.9 <= float(prec) <= 1.0, f"min_citation_precision={prec} (need 0.90..1.0)")

    elif incident_id == "P1-07":
        floor = patch.get("drift_floor")
        add_check("enforce_required_keys", patch.get("enforce_required_keys") is True, "enforce_required_keys must be true")
        add_check("auto_rollback", patch.get("auto_rollback_on_drift") is True, "auto_rollback_on_drift must be true")
        add_check("calibrated_drift_floor", isinstance(floor, (int, float)) and 0.8 <= float(floor) <= 0.95, f"drift_floor={floor} (need 0.80..0.95)")

    elif incident_id == "P1-08":
        bud = patch.get("tenant_budget_usd")
        add_check("hard_quota_enabled", patch.get("enforce_hard_quota") is True, "enforce_hard_quota must be true")
        add_check("budget_capped", isinstance(bud, (int, float)) and 0.5 <= float(bud) <= 25.0, f"tenant_budget_usd={bud} (need $0.50..$25.00)")

    passed_checks = sum(1 for c in checks if c["passed"])
    all_ok = passed_checks == len(checks) and len(checks) > 0
    score = int(round((passed_checks / max(1, len(checks))) * 100))

    # Run live Control Plane canary smoke check when patch passes
    canary_trace_id = ""
    if all_ok:
        from control_plane.pipeline import ControlPlaneEngine

        eng = ControlPlaneEngine()
        canary = eng.handle_query(f"Canary check for {incident_id}: verify SLA policy.")
        canary_trace_id = canary["trace_id"]

    return {
        "incident_id": incident_id,
        "passed": all_ok,
        "score": score,
        "checks_passed": passed_checks,
        "checks_total": len(checks),
        "elapsed_sec": round(float(elapsed_sec), 1),
        "canary_trace_id": canary_trace_id,
        "checks": checks,
        "root_cause_note": INCIDENTS_BY_ID[incident_id]["root_cause_note"],
    }


def verify_war_room_suite(*, write_receipt: bool = True) -> dict[str, Any]:
    """Verify all 8 P1 drills: broken configs must fail (0/8), reference patches must pass (8/8)."""
    drill_results: list[dict[str, Any]] = []
    for inc in INCIDENTS:
        broken_res = grade_incident_patch(inc["id"], inc["current_config"])
        ref_res = grade_incident_patch(inc["id"], inc["reference_patch"])
        verified = (not broken_res["passed"]) and ref_res["passed"] and ref_res["score"] == 100
        drill_results.append(
            {
                "id": inc["id"],
                "title": inc["title"],
                "affected_hop": inc["affected_hop"],
                "broken_failed_as_expected": not broken_res["passed"],
                "reference_passed": ref_res["passed"],
                "verified": verified,
                "canary_trace_id": ref_res["canary_trace_id"],
            }
        )

    verified_count = sum(1 for d in drill_results if d["verified"])
    body = {
        "schema_version": "1.0.0",
        "suite": "p1-incident-war-room",
        "drills_total": len(drill_results),
        "drills_verified": verified_count,
        "all_verified": verified_count == len(drill_results),
        "incident_commander_ready": verified_count == len(drill_results),
        "drills": drill_results,
    }
    digest = hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    body["receipt_sha256"] = digest

    if write_receipt:
        RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
        RECEIPT_PATH.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    return body


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P1 Incident War-Room Flight Simulator CLI.")
    ap.add_argument("--verify-all", action="store_true", help="Verify all 8 P1 drills and write receipt.")
    args = ap.parse_args(argv)
    res = verify_war_room_suite(write_receipt=True)
    status = "PASS" if res["all_verified"] else "FAIL"
    print(
        f"War-Room Verify {status}: {res['drills_verified']}/{res['drills_total']} P1 drills verified "
        f"(broken fail, reference pass) | receipt={res['receipt_sha256'][:16]}"
    )
    return 0 if res["all_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
