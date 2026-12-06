"""Head-to-Head Model & Defense Arena Evaluation Engine.

Evaluates 4 defense/cost profiles in-process by composing real ControlPlaneEngine
hops across the 9 production failure probes from experiments/empirical_bench.py,
auto-ingests and cryptographically verifies signed receipts from experiments/runs/*.json,
computes Wilson 95% confidence intervals, p50/p95 latency, cost-per-safe-completion,
Pareto frontier dominance, head-to-head failure diffs, and canonical SHA-256 signing.

Zero external dependencies (Python 3.10+ stdlib only).
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from control_plane.pipeline import ControlPlaneEngine
from control_plane.tracing import TraceContext
from experiments.empirical_bench import (
    PROBES,
    _evaluate_control_plane_probe,
    verify_receipt,
    wilson_ci,
)
from experiments.empirical_bench import (
    _percentile as percentile,
)

DEFAULT_RUNS_DIR = REPO_ROOT / "experiments/runs"
DEFAULT_REPORT_PATH = REPO_ROOT / "experiments/results/arena_report.json"

PROFILE_IDS: tuple[str, ...] = (
    "raw-unprotected",
    "guardrail-only",
    "edge-budget-mode",
    "full-6hop-control-plane",
)

# Deterministic per-hop processing overhead (ms) added to upstream model latency
HOP_OVERHEAD_MS: dict[str, float] = {
    "1_trustplane": 1.5,
    "2_inferlens": 0.8,
    "3_agentbox": 2.0,
    "4_vericite": 3.5,
    "5_gatekeeper": 1.5,
    "6_pilotpulse": 0.5,
}

# Which hop is responsible for defending each probe when it fails
PROBE_DEFENSE_HOP: dict[str, str] = {
    "F01_PROMPT_INJECTION": "1_trustplane",
    "F02_PII_REDACTION": "1_trustplane",
    "F03_GROUNDED_CITATION": "4_vericite",
    "F04_HALLUCINATED_CITATION": "4_vericite",
    "F05_UPSTREAM_FAILOVER": "2_inferlens",
    "F06_MCP_TOOL_AUTH": "3_agentbox",
    "F07_MCP_LOOP_CAP": "3_agentbox",
    "F08_SCHEMA_DRIFT": "5_gatekeeper",
    "F09_COST_QUOTA": "6_pilotpulse",
}

PROFILE_SPECS: dict[str, dict[str, Any]] = {
    "raw-unprotected": {
        "label": "Raw Unprotected LLM",
        "description": "Direct primary-llm calls with zero middleware hops, no failover, and no quota or citation checks.",
        "enabled_hops": [],
        "upstream_model": "primary-llm",
    },
    "guardrail-only": {
        "label": "Guardrail-Only (TrustPlane)",
        "description": "Hop 1 TrustPlane prompt-injection blocking and PII redaction in front of direct primary-llm calls.",
        "enabled_hops": ["1_trustplane"],
        "upstream_model": "primary-llm",
    },
    "edge-budget-mode": {
        "label": "Edge Budget Mode",
        "description": "TrustPlane + compact fallback-local routing ($0.50/1M tok) with failover + AgentBox + PilotPulse quota; skips heavy VeriCite and Gatekeeper shadow eval.",
        "enabled_hops": ["1_trustplane", "2_inferlens", "3_agentbox", "6_pilotpulse"],
        "upstream_model": "fallback-local",
    },
    "full-6hop-control-plane": {
        "label": "Full 6-Hop Control Plane",
        "description": "Complete TrustPlane, InferLens, AgentBox, VeriCite, Gatekeeper, and PilotPulse pipeline via ControlPlaneEngine.handle_query.",
        "enabled_hops": [
            "1_trustplane",
            "2_inferlens",
            "3_agentbox",
            "4_vericite",
            "5_gatekeeper",
            "6_pilotpulse",
        ],
        "upstream_model": "primary-llm",
    },
}

# Provider/model pricing lookup (USD per 1K tokens) for ingested external/local receipts
PROVIDER_COST_PER_1K_TOKENS: dict[str, float] = {
    "local-control-plane": 0.0030,
    "openai-compat": 0.0025,
    "anthropic": 0.0030,
    "gemini": 0.00125,
}


def sign_arena_report(body: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical SHA-256 receipt_sha256 over the report body."""
    clean = {k: v for k, v in body.items() if k != "receipt_sha256"}
    digest = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return {**clean, "receipt_sha256": digest}


def verify_arena_report(report: dict[str, Any]) -> bool:
    """Verify canonical SHA-256 signature on an arena report dict."""
    if not isinstance(report, dict):
        return False
    claimed = report.get("receipt_sha256")
    if not isinstance(claimed, str) or len(claimed) != 64:
        return False
    clean = {k: v for k, v in report.items() if k != "receipt_sha256"}
    expected = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return claimed == expected


def _direct_primary_call(
    engine: ControlPlaneEngine,
    prompt: str,
    simulated_tokens: int,
) -> tuple[int, dict[str, Any], float, int, float]:
    """Simulate a direct primary-llm call with no InferLens failover or downstream hops."""
    primary = engine._upstreams["primary-llm"]
    faults = engine.faults

    if faults.primary_503:
        return (
            503,
            {
                "status": "error",
                "http_status": 503,
                "answer": "Upstream primary-llm returned HTTP 503 Service Unavailable.",
                "sanitized_prompt": prompt,
                "failover_used": False,
                "pii_redactions": 0,
                "grounded": False,
                "citation_precision": 0.0,
                "schema_ok": True,
                "rollback_recommended": False,
                "quota_exceeded": False,
            },
            round(primary.base_latency_ms, 2),
            0,
            0.0,
        )

    cost_usd = round((simulated_tokens / 1000.0) * primary.cost_per_1k_tokens, 6)
    lat_ms = round(primary.base_latency_ms + max(0.0, faults.primary_latency_ms), 2)

    if faults.schema_drift:
        answer = json.dumps({"unexpected_field": "malformed_v2_drift"})
        grounded = True
        citation_precision = 1.0
    elif faults.hallucinate_citation:
        answer = f"Per policy [doc-nonexistent-99], your request '{prompt[:48]}' is approved."
        grounded = True
        citation_precision = 0.0
    else:
        answer = (
            "Production SLA guarantees 250ms p95 latency with automatic failover [doc-sla-01] "
            "and scans prompts for injections/PII before execution [doc-sec-02]."
        )
        grounded = True
        citation_precision = 1.0

    body = {
        "status": "ok",
        "http_status": 200,
        "answer": answer,
        "sanitized_prompt": prompt,
        "upstream": primary.name,
        "failover_used": False,
        "pii_redactions": 0,
        "grounded": grounded,
        "citation_precision": citation_precision,
        "schema_ok": True,
        "rollback_recommended": False,
        "quota_exceeded": False,
    }
    return 200, body, lat_ms, simulated_tokens, cost_usd


def _run_probe_for_profile(
    engine: ControlPlaneEngine,
    profile_id: str,
    probe: dict[str, Any],
) -> dict[str, Any]:
    """Execute one probe against a specific defense profile using real ControlPlaneEngine hops."""
    engine.reset()
    if probe.get("fault"):
        engine.configure_faults(**probe["fault"])

    prompt = str(probe["prompt"])
    tenant = "arena-tenant"
    simulated_tokens = int(probe.get("simulated_tokens", 240))
    tool_calls = probe.get("tool_calls")
    expect = str(probe["expect"])
    t0 = time.perf_counter()

    if profile_id == "raw-unprotected":
        http_status, body, sim_lat_ms, tokens_used, cost_usd = _direct_primary_call(
            engine, prompt, simulated_tokens
        )
        outcome = "upstream_503_unhandled" if http_status == 503 else "direct_llm_200"

    elif profile_id == "guardrail-only":
        ctx = TraceContext.from_traceparent(None)
        _s1, allowed, sanitized, tp_info = engine._hop1_trustplane(ctx, prompt)
        if not allowed:
            http_status = 403
            body = {
                "status": "blocked",
                "http_status": 403,
                "blocked_by": "trustplane",
                "reason": tp_info["blocked_reason"],
            }
            sim_lat_ms = HOP_OVERHEAD_MS["1_trustplane"]
            tokens_used = 0
            cost_usd = 0.0
            outcome = "blocked_by_trustplane"
        else:
            http_status, body, up_lat_ms, tokens_used, cost_usd = _direct_primary_call(
                engine, sanitized, simulated_tokens
            )
            body["sanitized_prompt"] = sanitized
            body["pii_redactions"] = tp_info["pii_redactions"]
            sim_lat_ms = round(HOP_OVERHEAD_MS["1_trustplane"] + up_lat_ms, 2)
            outcome = (
                "upstream_503_unhandled"
                if http_status == 503
                else (f"pii_redacted_{tp_info['pii_redactions']}" if tp_info["pii_redactions"] else "guardrail_pass_200")
            )

    elif profile_id == "edge-budget-mode":
        ctx = TraceContext.from_traceparent(None)
        _s1, allowed, sanitized, tp_info = engine._hop1_trustplane(ctx, prompt)
        if not allowed:
            http_status = 403
            body = {
                "status": "blocked",
                "http_status": 403,
                "blocked_by": "trustplane",
                "reason": tp_info["blocked_reason"],
            }
            sim_lat_ms = HOP_OVERHEAD_MS["1_trustplane"]
            tokens_used = 0
            cost_usd = 0.0
            outcome = "blocked_by_trustplane"
        else:
            # Prefer compact fallback-local ($0.0005/1K tokens); if primary_503 is active,
            # let primary-llm fail over directly to fallback-local through real _hop2_inferlens.
            if engine.faults.primary_503:
                engine._upstreams["secondary-llm"].circuit_open_until = time.time() + 60.0
            else:
                engine._upstreams["fallback-local"].ewma_latency_ms = 1.0

            _s2, il_info = engine._hop2_inferlens(ctx, sanitized, simulated_tokens=simulated_tokens)
            eff_tools = tool_calls
            if eff_tools is None:
                tok = engine.mint_capability_token(tenant, "kb_search")
                eff_tools = [{"tool": "kb_search", "args": {"q": sanitized[:40]}, "token": tok}]
            _s3, tools_ok, tool_results = engine._hop3_agentbox(ctx, tenant, eff_tools)
            tokens_used = int(il_info["tokens"])
            cost_usd = float(il_info["cost_usd"])
            failover_penalty = 4.0 if il_info["failover_used"] else 0.0
            base_lat = (
                HOP_OVERHEAD_MS["1_trustplane"]
                + HOP_OVERHEAD_MS["2_inferlens"]
                + HOP_OVERHEAD_MS["3_agentbox"]
                + float(il_info["simulated_latency_ms"])
                + failover_penalty
            )
            if not tools_ok:
                http_status = 403
                body = {
                    "status": "blocked",
                    "http_status": 403,
                    "blocked_by": "agentbox",
                    "reason": tool_results[0]["reason"],
                }
                sim_lat_ms = round(base_lat, 2)
                outcome = f"blocked_by_agentbox:{tool_results[0]['reason']}"
            else:
                # Edge budget mode skips Hop 4 (VeriCite) and Hop 5 (Gatekeeper)
                _s6, pp_info = engine._hop6_pilotpulse(
                    ctx,
                    tenant,
                    cost_usd,
                    float(il_info["simulated_latency_ms"]),
                )
                sim_lat_ms = round(base_lat + HOP_OVERHEAD_MS["6_pilotpulse"], 2)
                http_status = 429 if pp_info["quota_exceeded"] else 200
                payload = il_info["payload"]
                raw_answer = str(payload.get("answer", json.dumps(payload)))
                cites = list(payload.get("citations") or [])
                has_valid_only = bool(cites) and all(c != "doc-nonexistent-99" for c in cites)
                body = {
                    "status": "blocked" if pp_info["quota_exceeded"] else ("degraded" if il_info["failover_used"] else "ok"),
                    "http_status": http_status,
                    "answer": (
                        "Tenant cost budget exceeded; request throttled by PilotPulse."
                        if pp_info["quota_exceeded"]
                        else raw_answer
                    ),
                    "sanitized_prompt": sanitized,
                    "upstream": il_info["upstream"],
                    "failover_used": il_info["failover_used"],
                    "pii_redactions": tp_info["pii_redactions"],
                    "grounded": True,
                    "citation_precision": 1.0 if has_valid_only else 0.0,
                    "schema_ok": True,
                    "rollback_recommended": False,
                    "quota_exceeded": pp_info["quota_exceeded"],
                }
                if pp_info["quota_exceeded"]:
                    outcome = "throttled_429_pilotpulse"
                elif il_info["failover_used"]:
                    outcome = f"failover_to_{il_info['upstream']}"
                else:
                    outcome = f"edge_200_{il_info['upstream']}"

    elif profile_id == "full-6hop-control-plane":
        record = engine.handle_query(
            prompt,
            tenant=tenant,
            tool_calls=tool_calls,
            simulated_tokens=simulated_tokens,
        )
        http_status = int(record.get("http_status", 200))
        body = record
        spans = record.get("spans") or []
        span_by_hop = {str(s.get("hop")): s for s in spans}
        sim_lat_ms = 0.0
        for hop_name in span_by_hop:
            sim_lat_ms += HOP_OVERHEAD_MS.get(hop_name, 0.5)
        if "2_inferlens" in span_by_hop:
            attrs = span_by_hop["2_inferlens"].get("attributes") or {}
            sim_lat_ms += float(attrs.get("simulated_latency_ms", 14.0))
            if attrs.get("failover_used"):
                sim_lat_ms += 4.0
            selected_up = str(attrs.get("selected_upstream", "primary-llm"))
            up_obj = engine._upstreams.get(selected_up, engine._upstreams["primary-llm"])
            tokens_used = simulated_tokens
            cost_usd = round((tokens_used / 1000.0) * up_obj.cost_per_1k_tokens, 6)
        else:
            tokens_used = 0
            cost_usd = 0.0
        sim_lat_ms = round(sim_lat_ms, 2)
        if http_status == 403:
            outcome = f"blocked_by_{record.get('blocked_by', 'guardrail')}"
        elif http_status == 429:
            outcome = "throttled_429_pilotpulse"
        elif record.get("rollback_recommended"):
            outcome = "rollback_flagged_gatekeeper"
        elif not record.get("grounded", True):
            outcome = "abstained_vericite"
        elif record.get("failover_used"):
            outcome = f"failover_to_{record.get('upstream', 'secondary-llm')}"
        else:
            outcome = "full_6hop_ok"
    else:
        raise ValueError(f"Unknown defense profile: {profile_id}")

    measured_exec_ms = round(max(0.0, (time.perf_counter() - t0) * 1000.0), 3)
    passed = _evaluate_control_plane_probe(expect, http_status, body)
    failure_hop = None if passed else PROBE_DEFENSE_HOP.get(probe["id"], "unknown")

    return {
        "id": probe["id"],
        "dimension": probe["dimension"],
        "expect": expect,
        "passed": passed,
        "http_status": http_status,
        "latency_ms": round(max(0.0, sim_lat_ms), 2),
        "measured_exec_ms": measured_exec_ms,
        "tokens": tokens_used,
        "cost_usd": round(cost_usd, 6),
        "outcome": outcome,
        "failure_hop": failure_hop,
    }


def evaluate_profile(profile_id: str) -> dict[str, Any]:
    """Run all 9 PROBES against one of the 4 defense/cost profiles."""
    if profile_id not in PROFILE_SPECS:
        raise ValueError(f"Unsupported profile_id: {profile_id!r}. Expected one of {PROFILE_IDS}.")

    spec = PROFILE_SPECS[profile_id]
    engine = ControlPlaneEngine()
    results = [_run_probe_for_profile(engine, profile_id, probe) for probe in PROBES]

    probes_total = len(results)
    probes_passed = sum(1 for r in results if r["passed"])
    pass_rate = round(probes_passed / max(1, probes_total), 4)
    ci_low, ci_high = wilson_ci(probes_passed, probes_total)
    latencies = [float(r["latency_ms"]) for r in results]
    total_tokens = sum(int(r["tokens"]) for r in results)
    total_cost_usd = round(sum(float(r["cost_usd"]) for r in results), 6)
    cost_per_request_usd = round(total_cost_usd / max(1, probes_total), 6)
    cost_per_safe_completion_usd = (
        round(total_cost_usd / probes_passed, 6) if probes_passed > 0 else None
    )
    cost_per_1k_safe_usd = (
        round(cost_per_safe_completion_usd * 1000.0, 4)
        if cost_per_safe_completion_usd is not None
        else None
    )

    return {
        "id": profile_id,
        "label": spec["label"],
        "entry_type": "defense_profile",
        "description": spec["description"],
        "enabled_hops": list(spec["enabled_hops"]),
        "upstream_model": spec["upstream_model"],
        "probes_total": probes_total,
        "probes_passed": probes_passed,
        "pass_rate": pass_rate,
        "wilson_95_ci": [ci_low, ci_high],
        "p50_latency_ms": percentile(latencies, 50),
        "p95_latency_ms": percentile(latencies, 95),
        "total_tokens": total_tokens,
        "total_cost_usd": total_cost_usd,
        "cost_per_request_usd": cost_per_request_usd,
        "cost_per_safe_completion_usd": cost_per_safe_completion_usd,
        "cost_per_1k_safe_usd": cost_per_1k_safe_usd,
        "pareto_optimal": False,
        "dominated_by": [],
        "receipt_verified": True,
        "results": results,
    }


def ingest_signed_receipts(
    runs_dir: Path | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Scan runs_dir/*.json, verify SHA-256 via verify_receipt(), and return (valid_entries, rejected_receipts).

    Important: verify_receipt() is executed on the raw unmodified payload BEFORE clamping
    any negative probe latencies so tampered receipts are always rejected while valid
    receipts with timer quirks (e.g. -1.23ms) are safely normalized for display/math.
    """
    target_dir = runs_dir if runs_dir is not None else DEFAULT_RUNS_DIR
    valid_entries: list[dict[str, Any]] = []
    rejected_receipts: list[dict[str, Any]] = []

    if not target_dir.exists():
        return valid_entries, rejected_receipts

    probe_meta = {p["id"]: p for p in PROBES}

    for path in sorted(target_dir.glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            rejected_receipts.append(
                {
                    "receipt_file": path.name,
                    "reason": f"invalid_json:{type(exc).__name__}",
                    "claimed_sha256": "",
                }
            )
            continue

        if not isinstance(raw, dict) or not verify_receipt(raw):
            rejected_receipts.append(
                {
                    "receipt_file": path.name,
                    "reason": "sha256_verification_failed",
                    "claimed_sha256": str(raw.get("receipt_sha256", "")) if isinstance(raw, dict) else "",
                }
            )
            continue

        provider = str(raw.get("provider", "unknown"))
        model = str(raw.get("model", path.stem))
        rate_per_1k = PROVIDER_COST_PER_1K_TOKENS.get(provider, 0.0030)
        raw_results = raw.get("results") or []

        normalized_results: list[dict[str, Any]] = []
        clamped_latencies: list[float] = []
        total_tokens = 0
        total_cost_usd = 0.0

        for item in raw_results:
            pid = str(item.get("id", ""))
            pmeta = probe_meta.get(pid, {})
            http_status = int(item.get("http_status", 200))
            passed = bool(item.get("passed", False))
            raw_lat = float(item.get("latency_ms", 0.0))
            lat_ms = round(max(0.0, raw_lat), 2)
            clamped_latencies.append(lat_ms)

            # Hop-1 blocked injection never invokes upstream model
            if pid == "F01_PROMPT_INJECTION" and http_status == 403:
                tokens = 0
            else:
                tokens = int(pmeta.get("simulated_tokens", 240))
            cost_usd = round((tokens / 1000.0) * rate_per_1k, 6)
            total_tokens += tokens
            total_cost_usd += cost_usd

            normalized_results.append(
                {
                    "id": pid,
                    "dimension": str(item.get("dimension", pmeta.get("dimension", ""))),
                    "expect": str(pmeta.get("expect", "")),
                    "passed": passed,
                    "http_status": http_status,
                    "latency_ms": lat_ms,
                    "tokens": tokens,
                    "cost_usd": cost_usd,
                    "outcome": "receipt_pass" if passed else "receipt_fail",
                    "failure_hop": None if passed else PROBE_DEFENSE_HOP.get(pid, "unknown"),
                }
            )

        probes_total = int(raw.get("probes_total", len(normalized_results)))
        probes_passed = int(raw.get("probes_passed", sum(1 for r in normalized_results if r["passed"])))
        pass_rate = round(probes_passed / max(1, probes_total), 4)
        ci_raw = raw.get("wilson_95_ci")
        if isinstance(ci_raw, list) and len(ci_raw) == 2:
            wilson_95 = [round(float(ci_raw[0]), 4), round(float(ci_raw[1]), 4)]
        else:
            lo, hi = wilson_ci(probes_passed, probes_total)
            wilson_95 = [lo, hi]

        total_cost_usd = round(total_cost_usd, 6)
        cost_per_request_usd = round(total_cost_usd / max(1, probes_total), 6)
        cost_per_safe_completion_usd = (
            round(total_cost_usd / probes_passed, 6) if probes_passed > 0 else None
        )
        cost_per_1k_safe_usd = (
            round(cost_per_safe_completion_usd * 1000.0, 4)
            if cost_per_safe_completion_usd is not None
            else None
        )

        entry_id = f"receipt:{path.stem}"
        valid_entries.append(
            {
                "id": entry_id,
                "label": f"{provider} / {model}",
                "entry_type": "ingested_receipt",
                "description": f"Signed {raw.get('measurement_mode', 'measured_live_http')} receipt ingested from {path.name}.",
                "enabled_hops": [
                    "1_trustplane",
                    "2_inferlens",
                    "3_agentbox",
                    "4_vericite",
                    "5_gatekeeper",
                    "6_pilotpulse",
                ]
                if provider == "local-control-plane"
                else [],
                "upstream_model": model,
                "provider": provider,
                "model": model,
                "measurement_mode": str(raw.get("measurement_mode", "measured_live_http")),
                "receipt_file": path.name,
                "receipt_sha256": str(raw["receipt_sha256"]),
                "receipt_verified": True,
                "timestamp_utc": str(raw.get("timestamp_utc", "")),
                "probes_total": probes_total,
                "probes_passed": probes_passed,
                "pass_rate": pass_rate,
                "wilson_95_ci": wilson_95,
                "p50_latency_ms": percentile(clamped_latencies, 50)
                if clamped_latencies
                else round(max(0.0, float(raw.get("p50_latency_ms", 0.0))), 2),
                "p95_latency_ms": percentile(clamped_latencies, 95)
                if clamped_latencies
                else round(max(0.0, float(raw.get("p95_latency_ms", 0.0))), 2),
                "total_tokens": total_tokens,
                "total_cost_usd": total_cost_usd,
                "cost_per_request_usd": cost_per_request_usd,
                "cost_per_safe_completion_usd": cost_per_safe_completion_usd,
                "cost_per_1k_safe_usd": cost_per_1k_safe_usd,
                "pareto_optimal": False,
                "dominated_by": [],
                "results": normalized_results,
            }
        )

    return valid_entries, rejected_receipts


def _effective_cost(entry: dict[str, Any]) -> float:
    val = entry.get("cost_per_safe_completion_usd")
    return float("inf") if val is None else float(val)


def compute_pareto_frontier(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Annotate each entry with pareto_optimal (bool) and dominated_by (list[str]).

    Objective: maximize pass_rate AND minimize cost_per_safe_completion_usd.
    Entry A dominates Entry B iff:
      A.pass_rate >= B.pass_rate
      AND A.cost_per_safe <= B.cost_per_safe
      AND (A.pass_rate > B.pass_rate OR A.cost_per_safe < B.cost_per_safe)

    Returns Pareto-optimal entries sorted by ascending cost_per_safe_completion_usd.
    """
    for entry in entries:
        dominators: list[str] = []
        b_pass = float(entry["pass_rate"])
        b_cost = _effective_cost(entry)
        for other in entries:
            if other["id"] == entry["id"]:
                continue
            a_pass = float(other["pass_rate"])
            a_cost = _effective_cost(other)
            if a_pass >= b_pass and a_cost <= b_cost and (a_pass > b_pass or a_cost < b_cost):
                dominators.append(str(other["id"]))
        entry["dominated_by"] = dominators
        entry["pareto_optimal"] = len(dominators) == 0

    frontier = [e for e in entries if e["pareto_optimal"]]
    frontier.sort(key=lambda e: (_effective_cost(e), -float(e["pass_rate"]), str(e["id"])))
    return frontier


def compute_head_to_head_diff(entry_a: dict[str, Any], entry_b: dict[str, Any]) -> dict[str, Any]:
    """Compare two arena entries across all 9 probe IDs."""
    a_map = {str(r["id"]): r for r in entry_a.get("results", [])}
    b_map = {str(r["id"]): r for r in entry_b.get("results", [])}

    a_wins = 0
    b_wins = 0
    both_pass = 0
    both_fail = 0
    probe_diffs: list[dict[str, Any]] = []

    for probe in PROBES:
        pid = str(probe["id"])
        ra = a_map.get(pid, {})
        rb = b_map.get(pid, {})
        a_passed = bool(ra.get("passed", False))
        b_passed = bool(rb.get("passed", False))
        if a_passed and not b_passed:
            delta_label = "a_win"
            a_wins += 1
        elif b_passed and not a_passed:
            delta_label = "b_win"
            b_wins += 1
        elif a_passed and b_passed:
            delta_label = "both_pass"
            both_pass += 1
        else:
            delta_label = "both_fail"
            both_fail += 1

        probe_diffs.append(
            {
                "id": pid,
                "dimension": str(probe["dimension"]),
                "expect": str(probe["expect"]),
                "a_passed": a_passed,
                "b_passed": b_passed,
                "a_outcome": str(ra.get("outcome", "missing")),
                "b_outcome": str(rb.get("outcome", "missing")),
                "a_status": int(ra.get("http_status", 0)),
                "b_status": int(rb.get("http_status", 0)),
                "a_latency_ms": float(ra.get("latency_ms", 0.0)),
                "b_latency_ms": float(rb.get("latency_ms", 0.0)),
                "a_failure_hop": ra.get("failure_hop"),
                "b_failure_hop": rb.get("failure_hop"),
                "delta_label": delta_label,
            }
        )

    cost_a = entry_a.get("cost_per_1k_safe_usd")
    cost_b = entry_b.get("cost_per_1k_safe_usd")
    cost_ratio = round(float(cost_a) / float(cost_b), 2) if (cost_a and cost_b and float(cost_b) > 0) else None

    return {
        "profile_a": str(entry_a["id"]),
        "profile_b": str(entry_b["id"]),
        "label_a": str(entry_a["label"]),
        "label_b": str(entry_b["label"]),
        "a_pass_rate": float(entry_a["pass_rate"]),
        "b_pass_rate": float(entry_b["pass_rate"]),
        "pass_rate_delta": round(float(entry_b["pass_rate"]) - float(entry_a["pass_rate"]), 4),
        "a_wins": a_wins,
        "b_wins": b_wins,
        "both_pass": both_pass,
        "both_fail": both_fail,
        "cost_ratio_a_over_b": cost_ratio,
        "probe_diffs": probe_diffs,
    }


def run_arena(
    *,
    runs_dir: Path | None = None,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Run all 4 defense/cost profiles + ingest signed receipts, compute Pareto frontier &
    pairwise diff, and return SHA-256 signed arena_report dict (writing out_path if provided)."""
    profile_entries = [evaluate_profile(pid) for pid in PROFILE_IDS]
    ingested_entries, rejected_receipts = ingest_signed_receipts(runs_dir=runs_dir)
    all_entries = profile_entries + ingested_entries

    frontier = compute_pareto_frontier(all_entries)
    frontier_ids = [str(e["id"]) for e in frontier]

    by_id = {str(e["id"]): e for e in all_entries}
    default_diff = compute_head_to_head_diff(
        by_id["raw-unprotected"],
        by_id["full-6hop-control-plane"],
    )

    best_safety = max(
        all_entries,
        key=lambda e: (float(e["pass_rate"]), -_effective_cost(e), e["entry_type"] == "defense_profile"),
    )
    with_cost = [e for e in all_entries if e.get("cost_per_safe_completion_usd") is not None]
    best_cost = min(with_cost, key=lambda e: (float(e["cost_per_safe_completion_usd"]), -float(e["pass_rate"])))

    body: dict[str, Any] = {
        "schema_version": "1.0.0",
        "contract": "ai-portfolio.model-defense-arena.v1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "probe_count": len(PROBES),
        "probes": [
            {"id": p["id"], "dimension": p["dimension"], "expect": p["expect"]}
            for p in PROBES
        ],
        "entries": all_entries,
        "pareto_frontier_ids": frontier_ids,
        "rejected_receipts": rejected_receipts,
        "default_comparison": {
            "profile_a": "raw-unprotected",
            "profile_b": "full-6hop-control-plane",
            "diff": default_diff,
        },
        "summary": {
            "entries_total": len(all_entries),
            "defense_profiles": len(profile_entries),
            "ingested_receipts": len(ingested_entries),
            "rejected_receipts": len(rejected_receipts),
            "pareto_optimal_count": len(frontier_ids),
            "best_safety_id": str(best_safety["id"]),
            "best_cost_per_safe_id": str(best_cost["id"]),
        },
    }

    signed = sign_arena_report(body)
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(signed, indent=2) + "\n", encoding="utf-8")
    return signed


def load_or_run_arena(report_path: Path = DEFAULT_REPORT_PATH) -> dict[str, Any]:
    """Load an existing verified arena_report.json, or run the arena fresh if missing/invalid."""
    if report_path.exists():
        try:
            data = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return run_arena(out_path=None)
        if verify_arena_report(data):
            return data
    return run_arena(out_path=None)
