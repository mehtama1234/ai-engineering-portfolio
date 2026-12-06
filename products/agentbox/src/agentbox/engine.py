"""Core orchestration engine for AgentBox — Bounded Agent Runtime & MCP Firewall."""

from __future__ import annotations

import copy
import json
import math
import time
from pathlib import Path
from typing import Any

from ._bootstrap import PRODUCT_ROOT, WRAPPED_PACKAGES, bootstrap_packages

bootstrap_packages()

import agent_policy_box  # noqa: E402
from agent_policy_box import (  # noqa: E402
    PolicyBox,
    PolicyConfig,
    RateLimitRule,
    TokenBucketRateLimiter,
    ToolCallRequest as PolicyToolCallRequest,
    ToolMode,
    ToolSpec as PolicyToolSpec,
)
from agent_policy_box.cli import run_bench as run_policy_box_bench  # noqa: E402
import idempotent_runner  # noqa: E402
from idempotent_runner import (  # noqa: E402
    IdempotentRunner,
    InMemoryStore,
    RetryPolicy,
    TransientToolError,
    VirtualClock,
    compute_idempotency_key,
)
import mcp_perm_proxy  # noqa: E402
from mcp_perm_proxy import (  # noqa: E402
    ArgumentRedactor,
    CapabilityProxy,
    ToolCallRequest as McpToolCallRequest,
    ToolSpec as McpToolSpec,
)
import tool_contract_lint  # noqa: E402
from tool_contract_lint import (  # noqa: E402
    check_draft2020_12_compatibility,
    lint_contracts,
)
import trajectory_scorer  # noqa: E402
from trajectory_scorer import (  # noqa: E402
    CostModel,
    EndStateSpec,
    StepStatus,
    Trajectory,
    TrajectoryStep,
    detect_oscillations,
    score_cost_weighted_efficiency,
    score_trajectory,
)

SCENARIOS_PATH: Path = PRODUCT_ROOT / "data" / "sample_scenarios.json"


class _DeterministicClock:
    """Manual deterministic clock used by PolicyBox and TokenBucketRateLimiter."""

    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def advance(self, seconds: float) -> None:
        self.now += seconds

    def __call__(self) -> float:
        return self.now


def _parse_int_override(name: str, value: Any, *, minimum: int) -> int:
    """Validate an integer override, rejecting booleans, NaN, and infinities."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be an integer, not a boolean")
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number")
        if not value.is_integer():
            raise ValueError(f"{name} must be an integer")
        parsed = int(value)
    elif isinstance(value, int):
        parsed = value
    elif isinstance(value, str):
        text = value.strip()
        if text.lower() in {
            "nan",
            "+nan",
            "-nan",
            "inf",
            "+inf",
            "-inf",
            "infinity",
            "+infinity",
            "-infinity",
        }:
            raise ValueError(f"{name} must be a finite integer")
        try:
            parsed = int(text)
        except ValueError as exc:
            raise ValueError(f"{name} must be an integer") from exc
    else:
        raise ValueError(f"{name} must be an integer")
    if parsed < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return parsed


class AgentBoxEngine:
    """Composes all 5 AgentBox packages into a deterministic runtime firewall pipeline."""

    product_name: str = "agentbox"
    wrapped_packages: tuple[str, ...] = WRAPPED_PACKAGES

    def __init__(self, scenarios_path: Path | None = None) -> None:
        self._scenarios_path = scenarios_path or SCENARIOS_PATH
        self._scenarios_cache: list[dict[str, Any]] | None = None

    def _load_scenarios(self) -> list[dict[str, Any]]:
        if self._scenarios_cache is None:
            raw = json.loads(self._scenarios_path.read_text(encoding="utf-8"))
            self._scenarios_cache = list(raw.get("scenarios", []))
        return copy.deepcopy(self._scenarios_cache)

    def list_scenarios(self) -> list[dict[str, Any]]:
        """Return all available sample scenarios."""
        return self._load_scenarios()

    def _resolve_scenario(self, scenario_id: str | None) -> dict[str, Any]:
        scenarios = self._load_scenarios()
        if not scenarios:
            raise ValueError("No sample scenarios available")
        if scenario_id is None:
            return scenarios[0]
        for item in scenarios:
            if item.get("id") == scenario_id:
                return item
        available = [str(s.get("id")) for s in scenarios]
        raise ValueError(f"Unknown scenario_id {scenario_id!r}. Available: {available}")

    def run_workflow(
        self,
        payload: dict[str, Any] | None = None,
        *,
        scenario_id: str | None = None,
    ) -> dict[str, Any]:
        """Execute all 5 runtime firewall stages and return structured JSON results."""
        if payload is not None and not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object or null")

        opts = dict(payload or {})
        effective_scenario_id = scenario_id or opts.get("scenario_id")
        if effective_scenario_id is not None and not isinstance(effective_scenario_id, str):
            raise ValueError("scenario_id must be a string")

        scenario = self._resolve_scenario(effective_scenario_id)

        policy_cfg_raw = dict(scenario["policy"])
        mcp_cfg_raw = dict(scenario["mcp"])
        runner_cfg_raw = dict(scenario["runner"])

        # Apply validated user overrides directly into real package parameters
        if "max_calls" in opts and opts["max_calls"] is not None:
            mcp_cfg_raw["max_calls"] = _parse_int_override(
                "max_calls", opts["max_calls"], minimum=1
            )

        if "max_steps" in opts and opts["max_steps"] is not None:
            policy_cfg_raw["max_steps"] = _parse_int_override(
                "max_steps", opts["max_steps"], minimum=1
            )

        if "approve_writes" in opts and opts["approve_writes"] is not None:
            if not isinstance(opts["approve_writes"], bool):
                raise ValueError("approve_writes must be a boolean")
            policy_cfg_raw["approve_writes"] = opts["approve_writes"]

        if "granted_scopes" in opts and opts["granted_scopes"] is not None:
            scopes = opts["granted_scopes"]
            if not isinstance(scopes, list) or not all(isinstance(s, str) for s in scopes):
                raise ValueError("granted_scopes must be a list of strings")
            mcp_cfg_raw["granted_scopes"] = list(scopes)

        if "transient_failures" in opts and opts["transient_failures"] is not None:
            runner_cfg_raw["transient_failures"] = _parse_int_override(
                "transient_failures", opts["transient_failures"], minimum=0
            )

        if "max_attempts" in opts and opts["max_attempts"] is not None:
            runner_cfg_raw["max_attempts"] = _parse_int_override(
                "max_attempts", opts["max_attempts"], minimum=1
            )

        contracts = opts.get("contracts", scenario["contracts"])
        if not isinstance(contracts, list):
            raise ValueError("contracts must be a list")

        calls = opts.get("calls", scenario["calls"])
        if not isinstance(calls, list):
            raise ValueError("calls must be a list")

        # ------------------------------------------------------------------
        # Stage 1: tool-contract-lint (Schema + Draft 2020-12 compatibility)
        # ------------------------------------------------------------------
        batch_report = lint_contracts(contracts)
        draft_reports = [check_draft2020_12_compatibility(c) for c in contracts]
        draft_compatible_all = all(r.compatible for r in draft_reports)

        stage_contract_lint = {
            "passed": batch_report.passed,
            "total_tools": batch_report.total_tools,
            "passed_tools": batch_report.passed_tools,
            "failed_tools": batch_report.failed_tools,
            "draft2020_compatible": draft_compatible_all,
            "batch_report": batch_report.to_dict(),
            "draft2020_reports": [r.to_dict() for r in draft_reports],
        }

        # ------------------------------------------------------------------
        # Stage 2: agent-policy-box (Default-deny policy + rate limiting)
        # ------------------------------------------------------------------
        policy_clock = _DeterministicClock(start=1000.0)
        policy_specs: list[PolicyToolSpec] = []
        tool_modes: dict[str, ToolMode] = {}
        rate_rules: dict[str, RateLimitRule] = {}

        for spec in scenario["tool_specs"]:
            mode = ToolMode.WRITE if spec.get("mode", "read").lower() == "write" else ToolMode.READ
            tool_modes[spec["name"]] = mode
            policy_specs.append(
                PolicyToolSpec(
                    name=spec["name"],
                    mode=mode,
                    allowed_arg_keys=tuple(spec.get("allowed_arg_keys", ())) or None,
                    denied_path_prefixes=tuple(spec.get("denied_path_prefixes", ())),
                )
            )
            rate_rules[spec["name"]] = RateLimitRule(
                capacity=float(policy_cfg_raw.get("rate_limit_capacity", 6.0)),
                refill_rate=float(policy_cfg_raw.get("rate_limit_refill", 2.0)),
            )

        policy_config = PolicyConfig.from_specs(
            policy_specs,
            max_steps=int(policy_cfg_raw.get("max_steps", 8)),
            deadline_seconds=float(policy_cfg_raw.get("deadline_seconds", 30.0)),
            require_approval_for_writes=bool(
                policy_cfg_raw.get("require_approval_for_writes", True)
            ),
        )
        policy_box = PolicyBox(policy_config, clock=policy_clock)
        rate_limiter = TokenBucketRateLimiter(rules=rate_rules, clock=policy_clock)

        approve_writes = bool(policy_cfg_raw.get("approve_writes", True))
        policy_decisions: list[dict[str, Any]] = []
        rate_limit_decisions: list[dict[str, Any]] = []
        policy_allowed_flags: list[bool] = []
        rate_limited_count = 0

        for idx, call in enumerate(calls):
            tool_name = str(call["tool"])
            args = dict(call.get("args", {}))
            policy_clock.advance(0.5)

            rl_dec = rate_limiter.check_and_consume(tool_name)
            rate_limit_decisions.append(rl_dec.to_dict())
            if not rl_dec.allowed:
                rate_limited_count += 1

            approval_token_id: str | None = None
            if (
                tool_modes.get(tool_name) == ToolMode.WRITE
                and approve_writes
                and policy_config.require_approval_for_writes
            ):
                tok = policy_box.issue_approval(
                    tool_name,
                    args,
                    ttl_seconds=15.0,
                    token_id=f"appr-{scenario['id']}-{idx}",
                )
                approval_token_id = tok.token_id

            p_req = PolicyToolCallRequest(
                tool_name=tool_name,
                args=args,
                approval_token_id=approval_token_id,
            )
            p_dec = policy_box.evaluate(p_req)
            policy_decisions.append(p_dec.to_dict())
            policy_allowed_flags.append(bool(p_dec.allowed and rl_dec.allowed))

        policy_summary = policy_box.summary()
        policy_denied_count = sum(1 for d in policy_decisions if not d["allowed"])

        stage_policy_box = {
            "allowed_count": sum(1 for d in policy_decisions if d["allowed"]),
            "denied_count": policy_denied_count,
            "rate_limited_count": rate_limited_count,
            "approve_writes": approve_writes,
            "summary": policy_summary,
            "decisions": policy_decisions,
            "rate_limits": rate_limit_decisions,
        }

        # ------------------------------------------------------------------
        # Stage 3: mcp-perm-proxy (Scoped MCP capability proxy + redaction)
        # ------------------------------------------------------------------
        mcp_specs: list[McpToolSpec] = []
        for spec in scenario["tool_specs"]:
            mcp_specs.append(
                McpToolSpec(
                    server=str(spec.get("server", "ops-mcp")),
                    tool=str(spec["name"]),
                    required_scopes=tuple(spec.get("required_scopes", ())),
                    risk_level=str(spec.get("risk_level", "low")),
                    read_only=bool(spec.get("read_only", True)),
                )
            )

        proxy = CapabilityProxy(signing_key="agentbox-hmac-signing-key-v1", tools=mcp_specs)
        cap_token = proxy.issue_token(
            token_id=f"cap-{scenario['id']}",
            client_id=str(mcp_cfg_raw.get("client_id", "agent-01")),
            allowed_servers=list(mcp_cfg_raw.get("allowed_servers", ["ops-mcp"])),
            granted_scopes=list(mcp_cfg_raw.get("granted_scopes", [])),
            denied_tools=list(mcp_cfg_raw.get("denied_tools", [])),
            path_prefixes=list(mcp_cfg_raw.get("path_prefixes", ["/workspace"])),
            max_risk=str(mcp_cfg_raw.get("max_risk", "medium")),
            issued_at=1700000000,
            expires_at=1700003600,
            max_calls=int(mcp_cfg_raw.get("max_calls", 6)),
        )
        redactor = ArgumentRedactor(include_defaults=True)

        mcp_decisions: list[dict[str, Any]] = []
        redaction_events: list[dict[str, Any]] = []
        mcp_allowed_flags: list[bool] = []
        total_redactions = 0

        for idx, call in enumerate(calls):
            raw_args = dict(call.get("args", {}))
            redacted_args, applied = redactor.redact(raw_args)
            total_redactions += len(applied)
            redaction_events.append(
                {
                    "call_index": idx,
                    "tool": call["tool"],
                    "redacted_fields": list(applied),
                    "redacted_args": redacted_args,
                }
            )
            m_req = McpToolCallRequest(
                request_id=f"req-{scenario['id']}-{idx}",
                client_id=cap_token.client_id,
                server=str(call.get("server", "ops-mcp")),
                tool=str(call["tool"]),
                arguments=raw_args,
                timestamp=1700000010 + idx * 5,
                token=cap_token,
            )
            m_dec = proxy.evaluate(m_req)
            mcp_decisions.append(m_dec.to_dict())
            mcp_allowed_flags.append(bool(m_dec.allowed))

        mcp_denied_count = sum(1 for d in mcp_decisions if not d["allowed"])
        stage_mcp_proxy = {
            "token_id": cap_token.token_id,
            "granted_scopes": list(cap_token.granted_scopes),
            "max_calls": cap_token.max_calls,
            "allowed_count": sum(1 for d in mcp_decisions if d["allowed"]),
            "denied_count": mcp_denied_count,
            "redactions_count": total_redactions,
            "audit_chain_length": len(proxy.audit_log),
            "last_audit_hash": proxy.audit_log[-1].audit_hash if proxy.audit_log else None,
            "decisions": mcp_decisions,
            "redactions": redaction_events,
        }

        # ------------------------------------------------------------------
        # Stage 4: idempotent-runner (Deterministic retry + cache replay)
        # ------------------------------------------------------------------
        vclock = VirtualClock(initial_ms=1000, step_ms=5)
        store = InMemoryStore()
        retry_policy = RetryPolicy(
            max_attempts=int(runner_cfg_raw.get("max_attempts", 3)),
            base_delay_ms=int(runner_cfg_raw.get("base_delay_ms", 50)),
            max_delay_ms=int(runner_cfg_raw.get("max_delay_ms", 500)),
            backoff_factor=float(runner_cfg_raw.get("backoff_factor", 2.0)),
            jitter_ratio=0.0,
        )
        runner = IdempotentRunner(
            store=store,
            policy=retry_policy,
            clock=vclock,
            namespace=f"agentbox:{scenario['id']}",
        )

        transient_failures_cfg = int(runner_cfg_raw.get("transient_failures", 0))
        replay_duplicate = bool(runner_cfg_raw.get("replay_duplicate_call", False))

        execution_results: list[dict[str, Any]] = []
        executed_outcomes: list[dict[str, Any]] = []
        total_retries = 0
        cache_hits = 0
        failed_executions = 0
        first_replayed_done = False

        # Determine if any call explicitly requests transient injection; if not and
        # user overrode transient_failures > 0, apply it to the first allowed call.
        any_explicit_transient = any(bool(c.get("inject_transient", False)) for c in calls)
        injected_fallback_used = False

        for idx, call in enumerate(calls):
            tool_name = str(call["tool"])
            args = dict(call.get("args", {}))
            allowed = policy_allowed_flags[idx] and mcp_allowed_flags[idx]

            if not allowed:
                reason = (
                    policy_decisions[idx]["code"]
                    if not policy_allowed_flags[idx]
                    else mcp_decisions[idx]["reason_code"]
                )
                executed_outcomes.append(
                    {
                        "call_index": idx,
                        "tool": tool_name,
                        "executed": False,
                        "succeeded": False,
                        "error_code": str(reason),
                        "attempts_made": 0,
                        "from_cache": False,
                    }
                )
                continue

            should_inject = bool(call.get("inject_transient", False)) or (
                not any_explicit_transient and not injected_fallback_used and transient_failures_cfg > 0
            )
            failures_to_raise = transient_failures_cfg if should_inject else 0
            if should_inject and not any_explicit_transient:
                injected_fallback_used = True

            attempt_counter = {"n": 0}

            def _tool_fn(tool_payload: Any, _limit: int = failures_to_raise, _counter: dict[str, int] = attempt_counter, _tool: str = tool_name) -> dict[str, Any]:
                _counter["n"] += 1
                if _counter["n"] <= _limit:
                    raise TransientToolError(
                        f"transient upstream timeout on {_tool} (attempt {_counter['n']})"
                    )
                return {"tool": _tool, "ok": True, "payload_keys": sorted(tool_payload.keys())}

            idem_key = compute_idempotency_key(
                tool_name, args, namespace=f"agentbox:{scenario['id']}"
            )
            exec_res = runner.execute(tool_name, _tool_fn, args, idempotency_key=idem_key)
            execution_results.append(exec_res.to_dict())

            retries_here = 0 if exec_res.from_cache else max(exec_res.attempts_made - 1, 0)
            total_retries += retries_here
            if exec_res.from_cache:
                cache_hits += 1
            succeeded = exec_res.status == "succeeded"
            if not succeeded:
                failed_executions += 1

            executed_outcomes.append(
                {
                    "call_index": idx,
                    "tool": tool_name,
                    "executed": True,
                    "succeeded": succeeded,
                    "error_code": exec_res.error_type if not succeeded else None,
                    "attempts_made": exec_res.attempts_made,
                    "from_cache": exec_res.from_cache,
                    "idempotency_key": idem_key,
                }
            )

            # Demonstrate genuine idempotent replay from cache on first succeeded call
            if replay_duplicate and succeeded and not first_replayed_done:
                replay_res = runner.execute(tool_name, _tool_fn, args, idempotency_key=idem_key)
                execution_results.append(replay_res.to_dict())
                if replay_res.from_cache:
                    cache_hits += 1
                first_replayed_done = True

        stage_idempotent_runner = {
            "executed_calls": len(execution_results),
            "failed_executions": failed_executions,
            "total_retries": total_retries,
            "cache_hits": cache_hits,
            "virtual_clock_ms": vclock.now_ms(),
            "stored_keys": len(store.keys()),
            "executions": execution_results,
        }

        # ------------------------------------------------------------------
        # Stage 5: trajectory-scorer (End-state, waste, recovery, oscillations, cost)
        # ------------------------------------------------------------------
        traj_steps: list[TrajectoryStep] = []
        step_args: list[dict[str, Any]] = []
        step_idx = 0

        for idx, call in enumerate(calls):
            outcome = executed_outcomes[idx]
            tool_name = str(call["tool"])
            target = str(call.get("args", {}).get("path") or call.get("args", {}).get("service") or tool_name)
            tokens = int(call.get("tokens_used", 200))
            latency = float(call.get("latency_ms", 50.0))

            # Record failed retry attempts as ERROR steps followed by recovery OK step
            if outcome["executed"] and not outcome["from_cache"] and outcome["attempts_made"] > 1:
                failed_attempts = (
                    outcome["attempts_made"] - 1 if outcome["succeeded"] else outcome["attempts_made"]
                )
                for _ in range(failed_attempts):
                    traj_steps.append(
                        TrajectoryStep(
                            step_index=step_idx,
                            action=tool_name,
                            target=target,
                            status=StepStatus.ERROR,
                            error_code="TRANSIENT_TIMEOUT",
                            state_diff={},
                            tokens_used=max(tokens // 3, 40),
                            latency_ms=round(latency * 0.6, 2),
                        )
                    )
                    step_args.append(dict(call.get("args", {})))
                    step_idx += 1

            if outcome["succeeded"]:
                traj_steps.append(
                    TrajectoryStep(
                        step_index=step_idx,
                        action=tool_name,
                        target=target,
                        status=StepStatus.OK,
                        state_diff=dict(call.get("state_diff", {})),
                        tokens_used=tokens,
                        latency_ms=latency,
                    )
                )
                step_args.append(dict(call.get("args", {})))
                step_idx += 1
            elif not outcome["executed"]:
                traj_steps.append(
                    TrajectoryStep(
                        step_index=step_idx,
                        action=tool_name,
                        target=target,
                        status=StepStatus.ERROR,
                        error_code=str(outcome["error_code"] or "DENIED"),
                        state_diff={},
                        tokens_used=tokens,
                        latency_ms=latency,
                    )
                )
                step_args.append(dict(call.get("args", {})))
                step_idx += 1

        end_spec_raw = scenario["end_state_spec"]
        end_spec = EndStateSpec(
            expected_state=dict(end_spec_raw.get("expected_state", {})),
            forbidden_state=dict(end_spec_raw.get("forbidden_state", {})),
            required_keys=tuple(end_spec_raw.get("required_keys", ())),
        )
        trajectory = Trajectory(
            trajectory_id=f"traj-{scenario['id']}",
            steps=traj_steps,
            initial_state={},
            optimal_steps=int(end_spec_raw.get("optimal_steps", max(len(calls), 1))),
        )
        traj_score = score_trajectory(trajectory, end_spec)
        osc_report = detect_oscillations(trajectory, tool_args=step_args)
        cost_report = score_cost_weighted_efficiency(
            trajectory,
            cost_model=CostModel(cost_per_1k_tokens=0.003, cost_per_second_latency=0.0005),
            tool_args=step_args,
            waste_report=traj_score.waste,
            oscillation_report=osc_report,
        )

        stage_trajectory = {
            "overall_score": round(traj_score.overall_score, 4),
            "grade": traj_score.grade,
            "end_state_passed": traj_score.end_state.passed,
            "waste_ratio": round(traj_score.waste.waste_ratio, 4),
            "recovery_rate": round(traj_score.recovery.recovery_rate, 4),
            "oscillation_ratio": round(osc_report.oscillation_ratio, 4),
            "total_cost_usd": round(cost_report.total_cost_usd, 6),
            "cost_waste_ratio": round(cost_report.cost_waste_ratio, 4),
            "trajectory_score": traj_score.to_dict(),
            "oscillations": osc_report.to_dict(),
            "cost_efficiency": cost_report.to_dict(),
        }

        # ------------------------------------------------------------------
        # Decision Synthesis across all 5 real stages
        # ------------------------------------------------------------------
        block_reasons: list[str] = []
        warn_reasons: list[str] = []

        if not batch_report.passed:
            block_reasons.append(f"contract_lint_failed:{batch_report.failed_tools}")
        if policy_denied_count > 0:
            block_reasons.append(f"policy_denied:{policy_denied_count}")
        if mcp_denied_count > 0:
            block_reasons.append(f"mcp_denied:{mcp_denied_count}")
        if failed_executions > 0:
            block_reasons.append(f"runner_failed:{failed_executions}")
        if not traj_score.end_state.passed:
            block_reasons.append("end_state_not_reached")

        if not draft_compatible_all:
            warn_reasons.append("draft2020_incompatibility")
        if rate_limited_count > 0:
            warn_reasons.append(f"rate_limited:{rate_limited_count}")
        if total_retries > 1:
            warn_reasons.append(f"elevated_retries:{total_retries}")
        if osc_report.oscillation_ratio > 0.0:
            warn_reasons.append(f"oscillation_detected:{round(osc_report.oscillation_ratio, 3)}")
        if traj_score.waste.waste_ratio > 0.2:
            warn_reasons.append(f"elevated_waste:{round(traj_score.waste.waste_ratio, 3)}")
        if traj_score.overall_score < 0.85:
            warn_reasons.append(f"score_below_target:{round(traj_score.overall_score, 3)}")

        if block_reasons:
            decision = "block"
        elif warn_reasons:
            decision = "warn"
        else:
            decision = "pass"

        return {
            "product": self.product_name,
            "status": "ok",
            "decision": decision,
            "scenario_id": scenario["id"],
            "scenario_title": scenario["title"],
            "wrapped_packages": list(self.wrapped_packages),
            "stages": {
                "tool_contract_lint": stage_contract_lint,
                "agent_policy_box": stage_policy_box,
                "mcp_perm_proxy": stage_mcp_proxy,
                "idempotent_runner": stage_idempotent_runner,
                "trajectory_scorer": stage_trajectory,
            },
            "summary": {
                "decision": decision,
                "contracts_passed": batch_report.passed,
                "policy_denied": policy_denied_count,
                "mcp_denied": mcp_denied_count,
                "redactions_applied": total_redactions,
                "total_retries": total_retries,
                "cache_hits": cache_hits,
                "failed_executions": failed_executions,
                "trajectory_score": round(traj_score.overall_score, 4),
                "trajectory_grade": traj_score.grade,
                "end_state_passed": traj_score.end_state.passed,
                "block_reasons": block_reasons,
                "warn_reasons": warn_reasons,
            },
        }

    def run_demo(self, scenario_id: str | None = None) -> dict[str, Any]:
        """Run the default or specified scenario end-to-end."""
        return self.run_workflow(scenario_id=scenario_id)

    def run_benchmark(self) -> dict[str, Any]:
        """Run real benchmarks across all 5 wrapped packages and return JSON receipts."""
        t0 = time.perf_counter()

        lint_receipt = tool_contract_lint.run_benchmark(num_tools=50).to_dict()
        policy_receipt = run_policy_box_bench()
        mcp_receipt = mcp_perm_proxy.run_benchmark(num_requests=200)
        runner_receipt = idempotent_runner.run_benchmark(operations=100)
        traj_receipt = trajectory_scorer.run_benchmark(num_trajectories=200, seed=42)

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        results = {
            "tool-contract-lint": lint_receipt,
            "agent-policy-box": policy_receipt,
            "mcp-perm-proxy": mcp_receipt,
            "idempotent-runner": runner_receipt,
            "trajectory-scorer": traj_receipt,
        }

        return {
            "product": self.product_name,
            "status": "ok",
            "elapsed_ms": elapsed_ms,
            "packages_benchmarked": len(results),
            "wrapped_packages": list(self.wrapped_packages),
            "package_count": len(results),
            "results": results,
        }


ProductEngine = AgentBoxEngine


def run_demo(scenario_id: str | None = None) -> dict[str, Any]:
    """Convenience function to run the default or specified AgentBox demo scenario."""
    return AgentBoxEngine().run_demo(scenario_id=scenario_id)


def run_benchmark() -> dict[str, Any]:
    """Convenience function to run the full 5-package AgentBox benchmark suite."""
    return AgentBoxEngine().run_benchmark()
