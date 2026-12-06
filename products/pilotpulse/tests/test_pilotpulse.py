"""Unit and integration tests for products/pilotpulse."""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

PRODUCT_ROOT = Path(__file__).resolve().parents[1]
PRODUCT_SRC = PRODUCT_ROOT / "src"
if str(PRODUCT_SRC) not in sys.path:
    sys.path.insert(0, str(PRODUCT_SRC))

from pilotpulse import (  # noqa: E402
    PilotPulseEngine,
    ProductEngine,
    WRAPPED_PACKAGES,
    create_server,
    run_benchmark,
    run_demo,
)

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


def test_exports_and_wrapped_packages() -> None:
    assert PilotPulseEngine is ProductEngine
    assert WRAPPED_PACKAGES == (
        "workflow-roi-calc",
        "adoption-rework-sim",
        "ai-prd-scorer",
        "rollout-gatekeeper",
        "tco-build-vs-buy",
    )


def test_all_scenarios_run_and_match_expected_decisions() -> None:
    engine = ProductEngine()
    scenarios = engine.list_scenarios()
    assert len(scenarios) >= 3

    seen_decisions: set[str] = set()
    for scenario in scenarios:
        res = engine.run_workflow(scenario_id=scenario["id"])
        assert res["product"] == "pilotpulse"
        assert res["status"] == "ok"
        assert res["scenario_id"] == scenario["id"]
        assert res["wrapped_packages"] == list(WRAPPED_PACKAGES)
        assert set(res["stages"].keys()) == set(WRAPPED_PACKAGES)
        assert res["decision"] == scenario["expected_decision"]
        seen_decisions.add(res["decision"])

        summary = res["summary"]
        for key in (
            "decision",
            "npv_usd",
            "roi_percent",
            "payback_month",
            "rework_break_even_error_rate",
            "net_human_hours_saved",
            "prd_score",
            "rollout_action",
            "sprt_verdict",
            "tco_36m_winner",
        ):
            assert key in summary

    assert seen_decisions == {"pass", "warn", "block"}


def test_input_perturbations_change_all_five_package_outputs() -> None:
    engine = ProductEngine()
    base = engine.run_workflow(scenario_id="claims-triage-ready")

    perturbed = engine.run_workflow(
        {
            "scenario_id": "claims-triage-ready",
            "workflow_roi": {
                "monthly_volume": 4000,
                "assisted": {"rework_rate": 0.35},
            },
            "adoption_rework": {
                "ai_error_rate": 0.42,
            },
            "prd": {
                "named_user": "everyone",
                "non_ai_baseline": "none",
                "failure_cost": "unknown",
                "exit_criteria": "looks good",
                "markdown": "# Draft\n\n## Named User\neveryone\n",
            },
            "rollout": {
                "critical_error_count": 15,
                "latency_p95_ms": 1400.0,
                "sprt": {"trials": 600, "events": 35},
            },
            "tco": {
                "monthly_requests": 40000000,
            },
        }
    )

    assert (
        perturbed["stages"]["workflow-roi-calc"]["report"]["net_present_value"]
        != base["stages"]["workflow-roi-calc"]["report"]["net_present_value"]
    )
    assert (
        perturbed["stages"]["adoption-rework-sim"]["comparison"]["net_human_hours_saved"]
        != base["stages"]["adoption-rework-sim"]["comparison"]["net_human_hours_saved"]
    )
    assert (
        perturbed["stages"]["ai-prd-scorer"]["lint_report"]["overall_score"]
        < base["stages"]["ai-prd-scorer"]["lint_report"]["overall_score"]
    )
    assert (
        perturbed["stages"]["rollout-gatekeeper"]["gatekeeper_decision"]["action"]
        != base["stages"]["rollout-gatekeeper"]["gatekeeper_decision"]["action"]
    )
    assert (
        perturbed["stages"]["tco-build-vs-buy"]["tco_36m"]["savings_vs_runner_up"]
        != base["stages"]["tco-build-vs-buy"]["tco_36m"]["savings_vs_runner_up"]
    )
    assert perturbed["decision"] == "block"


def test_invalid_inputs_raise_value_error() -> None:
    engine = ProductEngine()
    with pytest.raises(ValueError):
        engine.run_workflow(scenario_id="nonexistent-scenario")
    with pytest.raises(ValueError):
        engine.run_workflow(payload=["not", "a", "dict"])  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        engine.run_workflow({"scenario_id": "claims-triage-ready", "rollout": {"stage": "invalid"}})


def test_run_demo_and_run_benchmark() -> None:
    demo = run_demo()
    assert demo["product"] == "pilotpulse"
    assert demo["decision"] == "pass"

    bench = run_benchmark()
    assert bench["product"] == "pilotpulse"
    assert bench["packages_benchmarked"] == 5
    assert bench["elapsed_ms"] >= 0.0
    assert set(bench["results"].keys()) == set(WRAPPED_PACKAGES)
    # Confirm JSON serializability
    json.dumps(demo)
    json.dumps(bench)


def test_cli_demo_bench_and_export(tmp_path: Path) -> None:
    env = {"PYTHONPATH": str(PRODUCT_SRC)}
    demo_proc = subprocess.run(
        [sys.executable, "-m", "pilotpulse.cli", "--demo"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    demo_json = json.loads(demo_proc.stdout)
    assert demo_json["product"] == "pilotpulse"
    assert set(demo_json["stages"].keys()) == set(WRAPPED_PACKAGES)

    bench_proc = subprocess.run(
        [sys.executable, "-m", "pilotpulse.cli", "--bench"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    bench_json = json.loads(bench_proc.stdout)
    assert bench_json["packages_benchmarked"] == 5

    report_path = tmp_path / "pilotpulse_report.json"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pilotpulse.cli",
            "--scenario",
            "support-drafting-hold",
            "--export-report",
            str(report_path),
        ],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    exported = json.loads(report_path.read_text(encoding="utf-8"))
    assert exported["scenario_id"] == "support-drafting-hold"
    assert exported["decision"] == "warn"


def test_live_http_server_endpoints_and_guardrails() -> None:
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        # GET /
        with urlopen(f"{base}/") as resp:
            assert resp.status == 200
            html = resp.read().decode("utf-8")
            assert "PilotPulse" in html
            assert "prefers-color-scheme: dark" in html
            assert 'data-theme="dark"' in html
            assert "--page:" in html and "--paper:" in html and "--rust:" in html
            # Zero external CDN links/scripts/images
            assert not re.search(
                r"<(?:link|script|img)\b[^>]+(?:href|src)=[\"']https?://",
                html,
                re.IGNORECASE,
            )
            for cliche in BANNED_CLICHES:
                assert not re.search(rf"\b{re.escape(cliche)}\b", html, re.IGNORECASE)

        # GET /api/health
        with urlopen(f"{base}/api/health") as resp:
            assert resp.status == 200
            health = json.loads(resp.read().decode("utf-8"))
            assert health["status"] == "ok"
            assert health["product"] == "pilotpulse"
            assert health["package_count"] == 5

        # GET /api/scenarios
        with urlopen(f"{base}/api/scenarios") as resp:
            assert resp.status == 200
            sc = json.loads(resp.read().decode("utf-8"))
            assert len(sc["scenarios"]) >= 3

        # POST /api/run
        req = Request(
            f"{base}/api/run",
            data=json.dumps({"scenario_id": "contract-review-block"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req) as resp:
            assert resp.status == 200
            run_data = json.loads(resp.read().decode("utf-8"))
            assert run_data["decision"] == "block"
            assert set(run_data["stages"].keys()) == set(WRAPPED_PACKAGES)

        # POST /api/run with invalid JSON -> 400
        bad_req = Request(
            f"{base}/api/run",
            data=b"{not-valid-json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(HTTPError) as exc_info:
            urlopen(bad_req)
        assert exc_info.value.code == 400

        # GET /api/bench
        with urlopen(f"{base}/api/bench") as resp:
            assert resp.status == 200
            bench_data = json.loads(resp.read().decode("utf-8"))
            assert bench_data["packages_benchmarked"] == 5

        # GET unknown -> 404
        with pytest.raises(HTTPError) as not_found:
            urlopen(f"{base}/api/does-not-exist")
        assert not_found.value.code == 404
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_sprt_only_accept_h1_blocks_decision() -> None:
    engine = ProductEngine()
    res = engine.run_workflow(
        {
            "scenario_id": "claims-triage-ready",
            "rollout": {"sprt": {"trials": 600, "events": 45}},
        }
    )
    assert res["summary"]["sprt_verdict"] == "accept_h1"
    assert res["stages"]["rollout-gatekeeper"]["sprt"]["verdict"] == "accept_h1"
    assert res["decision"] == "block"
    assert res["summary"]["decision"] == "block"


def test_http_post_run_rejects_whitespace_and_null_bodies() -> None:
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        # Zero-length empty body still runs default scenario -> 200
        empty_req = Request(
            f"{base}/api/run",
            data=b"",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(empty_req) as resp:
            assert resp.status == 200
            empty_data = json.loads(resp.read().decode("utf-8"))
            assert empty_data["product"] == "pilotpulse"

        # Whitespace-only non-empty body and JSON null must both return HTTP 400 JSON
        for bad_body in (b"   ", b"null"):
            req = Request(
                f"{base}/api/run",
                data=bad_body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with pytest.raises(HTTPError) as exc_info:
                urlopen(req)
            assert exc_info.value.code == 400
            err_payload = json.loads(exc_info.value.read().decode("utf-8"))
            assert err_payload["status"] == "error"
            assert "error" in err_payload
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_readme_has_zero_banned_cliches() -> None:
    readme_text = (PRODUCT_ROOT / "README.md").read_text(encoding="utf-8")
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", readme_text, re.IGNORECASE)
