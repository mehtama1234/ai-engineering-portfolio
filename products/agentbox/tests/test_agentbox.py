"""Unit and integration tests for AgentBox — Bounded Agent Runtime & MCP Firewall."""

from __future__ import annotations

import json
import re
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

# Bootstrap products/agentbox/src so bare `pytest -q products/agentbox/tests` passes.
_PRODUCT_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_PRODUCT_SRC) not in sys.path:
    sys.path.insert(0, str(_PRODUCT_SRC))

from agentbox import (  # noqa: E402
    AgentBoxEngine,
    ProductEngine,
    WRAPPED_PACKAGES,
    create_server,
    run_benchmark,
    run_demo,
)
from agentbox.cli import main as cli_main  # noqa: E402

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


def test_wrapped_packages_and_exports() -> None:
    assert ProductEngine is AgentBoxEngine
    assert WRAPPED_PACKAGES == (
        "agent-policy-box",
        "tool-contract-lint",
        "idempotent-runner",
        "mcp-perm-proxy",
        "trajectory-scorer",
    )
    engine = AgentBoxEngine()
    scenarios = engine.list_scenarios()
    ids = [s["id"] for s in scenarios]
    assert len(scenarios) >= 3
    assert "bounded_deploy_pass" in ids
    assert "retry_escalation_warn" in ids
    assert "policy_firewall_block" in ids


def test_all_five_packages_genuinely_exercised_across_scenarios() -> None:
    engine = AgentBoxEngine()

    pass_res = engine.run_demo("bounded_deploy_pass")
    assert pass_res["product"] == "agentbox"
    assert pass_res["status"] == "ok"
    assert pass_res["decision"] == "pass"
    assert pass_res["wrapped_packages"] == list(WRAPPED_PACKAGES)

    stages = pass_res["stages"]
    assert stages["tool_contract_lint"]["passed"] is True
    assert stages["tool_contract_lint"]["draft2020_compatible"] is True
    assert stages["agent_policy_box"]["allowed_count"] == 3
    assert stages["agent_policy_box"]["denied_count"] == 0
    assert stages["mcp_perm_proxy"]["allowed_count"] == 3
    assert stages["mcp_perm_proxy"]["audit_chain_length"] == 3
    assert stages["idempotent_runner"]["total_retries"] == 1
    assert stages["idempotent_runner"]["cache_hits"] >= 1
    assert stages["trajectory_scorer"]["end_state_passed"] is True
    assert stages["trajectory_scorer"]["overall_score"] >= 0.85

    warn_res = engine.run_demo("retry_escalation_warn")
    assert warn_res["decision"] == "warn"
    assert warn_res["stages"]["mcp_perm_proxy"]["redactions_count"] >= 1
    assert warn_res["stages"]["idempotent_runner"]["total_retries"] == 2
    assert warn_res["stages"]["trajectory_scorer"]["end_state_passed"] is True

    block_res = engine.run_demo("policy_firewall_block")
    assert block_res["decision"] == "block"
    assert block_res["stages"]["tool_contract_lint"]["passed"] is False
    assert block_res["stages"]["agent_policy_box"]["denied_count"] >= 1
    assert block_res["stages"]["mcp_perm_proxy"]["denied_count"] >= 1
    assert block_res["stages"]["idempotent_runner"]["failed_executions"] >= 1
    assert block_res["stages"]["trajectory_scorer"]["end_state_passed"] is False


def test_input_sensitivity_overrides_flow_to_real_packages() -> None:
    engine = AgentBoxEngine()

    # Revoking write approval must trigger PolicyBox denial and flip pass -> block
    no_approve = engine.run_workflow(
        {"scenario_id": "bounded_deploy_pass", "approve_writes": False}
    )
    assert no_approve["decision"] == "block"
    assert no_approve["stages"]["agent_policy_box"]["denied_count"] >= 1

    # Dropping deploy:write scope must trigger CapabilityProxy denial
    narrow_scopes = engine.run_workflow(
        {
            "scenario_id": "bounded_deploy_pass",
            "granted_scopes": ["config:read", "deploy:check"],
        }
    )
    assert narrow_scopes["decision"] == "block"
    assert narrow_scopes["stages"]["mcp_perm_proxy"]["denied_count"] >= 1

    # Increasing transient failures past max_attempts must fail idempotent_runner
    exhaust_retries = engine.run_workflow(
        {"scenario_id": "bounded_deploy_pass", "transient_failures": 5}
    )
    assert exhaust_retries["decision"] == "block"
    assert exhaust_retries["stages"]["idempotent_runner"]["failed_executions"] >= 1

    # Tightening MCP max_calls to 1 must deny subsequent calls
    tight_budget = engine.run_workflow(
        {"scenario_id": "bounded_deploy_pass", "max_calls": 1}
    )
    assert tight_budget["decision"] == "block"
    assert tight_budget["stages"]["mcp_perm_proxy"]["denied_count"] >= 2


def test_benchmark_invokes_all_five_packages() -> None:
    bench = run_benchmark()
    assert bench["product"] == "agentbox"
    assert bench["status"] == "ok"
    assert type(bench["packages_benchmarked"]) is int
    assert bench["packages_benchmarked"] == 5
    assert bench["package_count"] == 5
    assert bench["elapsed_ms"] >= 0.0
    assert set(bench["results"].keys()) == set(WRAPPED_PACKAGES)
    assert bench["results"]["agent-policy-box"]["passed"] is True


def test_numeric_override_hardening_rejects_bool_nan_and_infinity() -> None:
    engine = AgentBoxEngine()
    invalid_values = [True, False, float("nan"), float("inf"), float("-inf"), "NaN", "Infinity", "-Infinity"]
    for field in ("max_calls", "transient_failures"):
        for bad_val in invalid_values:
            try:
                engine.run_workflow({"scenario_id": "bounded_deploy_pass", field: bad_val})
                raise AssertionError(f"Expected ValueError for {field}={bad_val!r}")
            except ValueError:
                pass


def test_cli_demo_bench_and_export(tmp_path: Path, capsys) -> None:
    rc_demo = cli_main(["--demo"])
    assert rc_demo == 0
    demo_out = json.loads(capsys.readouterr().out)
    assert demo_out["product"] == "agentbox"
    assert demo_out["decision"] == "pass"

    rc_bench = cli_main(["--bench"])
    assert rc_bench == 0
    bench_out = json.loads(capsys.readouterr().out)
    assert type(bench_out["packages_benchmarked"]) is int
    assert bench_out["packages_benchmarked"] == 5
    assert bench_out["package_count"] == 5

    report_file = tmp_path / "agentbox_report.json"
    rc_export = cli_main(["--export-report", str(report_file), "--scenario", "retry_escalation_warn"])
    assert rc_export == 0
    _ = capsys.readouterr().out
    assert report_file.is_file()
    saved = json.loads(report_file.read_text(encoding="utf-8"))
    assert saved["scenario_id"] == "retry_escalation_warn"
    assert saved["decision"] == "warn"

    rc_unknown = cli_main(["--demo", "--scenario", "nonexistent_scenario"])
    assert rc_unknown == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    err_payload = json.loads(captured.err)
    assert err_payload["status"] == "error"
    assert "Unknown scenario_id" in err_payload["error"]


def test_http_server_endpoints_and_html_guardrails() -> None:
    server = create_server(host="127.0.0.1", port=0)
    host, port = server.server_address[:2]
    base_url = f"http://{host}:{port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        # GET / HTML + guardrails
        with urllib.request.urlopen(f"{base_url}/") as resp:
            assert resp.status == 200
            assert "text/html" in resp.headers.get("Content-Type", "")
            html = resp.read().decode("utf-8")

        assert "--page" in html
        assert "--paper" in html
        assert "--espresso" in html
        assert "@media (prefers-color-scheme: dark)" in html
        assert '[data-theme="dark"]' in html
        assert not re.search(r"<(link|script|img)\b[^>]+https?://", html, re.IGNORECASE)
        lower_html = html.lower()
        for cliche in BANNED_CLICHES:
            assert not re.search(rf"\b{re.escape(cliche)}\b", lower_html), f"Banned cliche found: {cliche}"

        # GET /api/health
        with urllib.request.urlopen(f"{base_url}/api/health") as resp:
            assert resp.status == 200
            health = json.loads(resp.read().decode("utf-8"))
            assert health["status"] == "ok"
            assert health["product"] == "agentbox"
            assert health["package_count"] == 5

        # GET /api/scenarios
        with urllib.request.urlopen(f"{base_url}/api/scenarios") as resp:
            assert resp.status == 200
            sc = json.loads(resp.read().decode("utf-8"))
            assert len(sc["scenarios"]) >= 3

        # POST /api/run valid
        req = urllib.request.Request(
            f"{base_url}/api/run",
            data=json.dumps({"scenario_id": "bounded_deploy_pass", "approve_writes": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            assert resp.status == 200
            run_data = json.loads(resp.read().decode("utf-8"))
            assert run_data["decision"] == "pass"

        # POST /api/run invalid JSON -> 400
        bad_json_req = urllib.request.Request(
            f"{base_url}/api/run",
            data=b"{not valid json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urllib.request.urlopen(bad_json_req)
            raise AssertionError("Expected HTTP 400 for invalid JSON")
        except urllib.error.HTTPError as err:
            assert err.code == 400
            err_body = json.loads(err.read().decode("utf-8"))
            assert err_body["status"] == "error"

        # POST /api/run unknown scenario -> 400
        unknown_req = urllib.request.Request(
            f"{base_url}/api/run",
            data=json.dumps({"scenario_id": "nonexistent_scenario"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urllib.request.urlopen(unknown_req)
            raise AssertionError("Expected HTTP 400 for unknown scenario")
        except urllib.error.HTTPError as err:
            assert err.code == 400
            err_body = json.loads(err.read().decode("utf-8"))
            assert err_body["status"] == "error"

        # POST /api/run bool / Infinity / -Infinity / NaN numeric overrides -> 400
        for raw_body in (
            b'{"scenario_id": "bounded_deploy_pass", "max_calls": true}',
            b'{"scenario_id": "bounded_deploy_pass", "max_calls": false}',
            b'{"scenario_id": "bounded_deploy_pass", "max_calls": Infinity}',
            b'{"scenario_id": "bounded_deploy_pass", "max_calls": -Infinity}',
            b'{"scenario_id": "bounded_deploy_pass", "max_calls": NaN}',
            b'{"scenario_id": "bounded_deploy_pass", "transient_failures": true}',
            b'{"scenario_id": "bounded_deploy_pass", "transient_failures": Infinity}',
            b'{"scenario_id": "bounded_deploy_pass", "transient_failures": -Infinity}',
            b'{"scenario_id": "bounded_deploy_pass", "transient_failures": NaN}',
        ):
            bad_num_req = urllib.request.Request(
                f"{base_url}/api/run",
                data=raw_body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                urllib.request.urlopen(bad_num_req)
                raise AssertionError(f"Expected HTTP 400 for body: {raw_body!r}")
            except urllib.error.HTTPError as err:
                assert err.code == 400
                err_body = json.loads(err.read().decode("utf-8"))
                assert err_body["status"] == "error"

        # GET /api/bench
        with urllib.request.urlopen(f"{base_url}/api/bench") as resp:
            assert resp.status == 200
            bench_data = json.loads(resp.read().decode("utf-8"))
            assert type(bench_data["packages_benchmarked"]) is int
            assert bench_data["packages_benchmarked"] == 5
            assert bench_data["package_count"] == 5
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5.0)
