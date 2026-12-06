"""Unit and integration tests for products/inferlens."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

PRODUCT_SRC = Path(__file__).resolve().parents[1] / "src"
if str(PRODUCT_SRC) not in sys.path:
    sys.path.insert(0, str(PRODUCT_SRC))

from inferlens import (  # noqa: E402
    WRAPPED_PACKAGES,
    InferLensEngine,
    ProductEngine,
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


def test_list_scenarios_and_all_three_run_cleanly() -> None:
    engine = ProductEngine()
    assert InferLensEngine is ProductEngine
    scenarios = engine.list_scenarios()
    assert len(scenarios) >= 3
    for sc in scenarios:
        res = engine.run_workflow(scenario_id=sc["id"])
        assert res["product"] == "inferlens"
        assert res["status"] == "ok"
        assert res["decision"] in ("pass", "warn", "block")
        assert tuple(res["wrapped_packages"]) == WRAPPED_PACKAGES
        assert set(res["stages"].keys()) == set(WRAPPED_PACKAGES)
        assert isinstance(res["summary"]["kv_per_rank_gib"], float)
        assert res["summary"]["kv_per_rank_gib"] > 0.0


def test_real_sensitivity_across_all_five_wrapped_packages() -> None:
    engine = ProductEngine()
    base = engine.run_workflow(scenario_id="high_throughput_latency")

    # 1. kv-cache-planner sensitivity: doubling batch_size & switching precision to bf16 increases KV footprint
    kv_heavy = engine.run_workflow(
        {
            "scenario_id": "high_throughput_latency",
            "kv_cache": {"batch_size": 48, "precision": "bf16"},
        }
    )
    assert (
        kv_heavy["stages"]["kv-cache-planner"]["footprint"]["per_rank_gib"]
        > base["stages"]["kv-cache-planner"]["footprint"]["per_rank_gib"] * 2.5
    )

    # 2. batch-slo-sim sensitivity: higher arrival_rate_rps increases throughput/latency metrics
    high_load = engine.run_workflow(
        {
            "scenario_id": "high_throughput_latency",
            "batch_slo": {"arrival_rate_rps": 18.0},
        }
    )
    assert (
        high_load["stages"]["batch-slo-sim"]["colocated"]["ttft"]["p95_ms"]
        != base["stages"]["batch-slo-sim"]["colocated"]["ttft"]["p95_ms"]
    )

    # 3. quant-tradeoff-lab sensitivity: switching hardware & context alters total memory / selection
    quant_alt = engine.run_workflow(
        {
            "scenario_id": "high_throughput_latency",
            "quantization": {
                "model_preset": "llama-8b",
                "hardware_preset": "rtx-4090-24gb",
                "context_length": 4096,
            },
        }
    )
    assert (
        quant_alt["stages"]["quant-tradeoff-lab"]["mixed_precision"]["total_memory_gb"]
        != base["stages"]["quant-tradeoff-lab"]["mixed_precision"]["total_memory_gb"]
    )

    # 4. routing-fallback-sim sensitivity: switching to quality_first increases both cost and quality
    routing_alt = engine.run_workflow(
        {
            "scenario_id": "high_throughput_latency",
            "routing": {"strategy": "quality_first"},
        }
    )
    assert routing_alt["stages"]["routing-fallback-sim"]["strategy"] == "quality_first"
    assert (
        routing_alt["stages"]["routing-fallback-sim"]["resilient_router"]["total_cost_usd"]
        > base["stages"]["routing-fallback-sim"]["resilient_router"]["total_cost_usd"]
    )
    assert (
        routing_alt["stages"]["routing-fallback-sim"]["resilient_router"]["avg_quality_score"]
        > base["stages"]["routing-fallback-sim"]["resilient_router"]["avg_quality_score"]
    )

    # 5. serving-cost-model sensitivity: higher hourly GPU cost increases monthly self-hosted cost
    cost_alt = engine.run_workflow(
        {
            "scenario_id": "high_throughput_latency",
            "cost_model": {"hourly_gpu_cost_usd": 6.5},
        }
    )
    assert (
        cost_alt["stages"]["serving-cost-model"]["unit_economics"]["monthly_self_hosted_cost_usd"]
        > base["stages"]["serving-cost-model"]["unit_economics"]["monthly_self_hosted_cost_usd"]
    )


def test_validation_errors_on_invalid_input() -> None:
    engine = ProductEngine()
    with pytest.raises(ValueError, match="Unknown scenario_id"):
        engine.run_workflow({"scenario_id": "nonexistent_scenario"})
    with pytest.raises(ValueError, match="kv_cache.precision"):
        engine.run_workflow({"kv_cache": {"precision": "invalid_prec"}})
    with pytest.raises(ValueError, match="routing.strategy"):
        engine.run_workflow({"routing": {"strategy": "invalid_strat"}})


def test_benchmark_and_convenience_helpers() -> None:
    demo = run_demo()
    assert demo["product"] == "inferlens"
    assert demo["status"] == "ok"

    bench = run_benchmark()
    assert bench["product"] == "inferlens"
    assert bench["status"] == "ok"
    assert bench["packages_benchmarked"] == 5
    assert bench["elapsed_ms"] > 0
    for slug in WRAPPED_PACKAGES:
        assert slug in bench["results"]


def test_cli_demo_bench_and_export_report(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[3]
    env = {"PYTHONPATH": str(PRODUCT_SRC)}

    demo_proc = subprocess.run(
        [sys.executable, "-m", "inferlens.cli", "--demo"],
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    demo_data = json.loads(demo_proc.stdout)
    assert demo_data["product"] == "inferlens"
    assert len(demo_data["stages"]) == 5

    bench_proc = subprocess.run(
        [sys.executable, "-m", "inferlens.cli", "--bench"],
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    bench_data = json.loads(bench_proc.stdout)
    assert bench_data["packages_benchmarked"] == 5

    report_path = tmp_path / "inferlens_report.json"
    subprocess.run(
        [sys.executable, "-m", "inferlens.cli", "--export-report", str(report_path)],
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    exported = json.loads(report_path.read_text(encoding="utf-8"))
    assert exported["product"] == "inferlens"
    assert exported["status"] == "ok"


def test_http_server_endpoints_and_ui_guardrails() -> None:
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    try:
        # GET /
        with urllib.request.urlopen(f"{base_url}/") as resp:
            assert resp.status == 200
            assert "text/html" in resp.headers.get("Content-Type", "")
            html = resp.read().decode("utf-8")
            assert "--page" in html and "--paper" in html and "--rust" in html
            assert "prefers-color-scheme: dark" in html
            assert 'data-theme="dark"' in html
            assert not re.search(r"<(link|script|img)\b[^>]+https?://", html, re.IGNORECASE)
            for cliche in BANNED_CLICHES:
                assert not re.search(rf"\b{re.escape(cliche)}\b", html, re.IGNORECASE)

        # GET /api/health
        with urllib.request.urlopen(f"{base_url}/api/health") as resp:
            assert resp.status == 200
            health = json.loads(resp.read().decode("utf-8"))
            assert health["status"] == "ok"
            assert health["product"] == "inferlens"
            assert health["package_count"] == 5

        # GET /api/scenarios
        with urllib.request.urlopen(f"{base_url}/api/scenarios") as resp:
            assert resp.status == 200
            sc_payload = json.loads(resp.read().decode("utf-8"))
            assert len(sc_payload["scenarios"]) >= 3

        # POST /api/run valid
        req = urllib.request.Request(
            f"{base_url}/api/run",
            data=json.dumps({"scenario_id": "cost_optimized_resilient", "batch_size": 32}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            assert resp.status == 200
            run_data = json.loads(resp.read().decode("utf-8"))
            assert run_data["product"] == "inferlens"
            assert run_data["scenario_id"] == "cost_optimized_resilient"
            assert len(run_data["stages"]) == 5

        # POST /api/run invalid JSON -> 400
        bad_json_req = urllib.request.Request(
            f"{base_url}/api/run",
            data=b"{bad json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(bad_json_req)
        assert exc_info.value.code == 400
        err_body = json.loads(exc_info.value.read().decode("utf-8"))
        assert err_body["status"] == "error"

        # POST /api/run invalid scenario -> 400
        bad_sc_req = urllib.request.Request(
            f"{base_url}/api/run",
            data=json.dumps({"scenario_id": "does_not_exist"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info2:
            urllib.request.urlopen(bad_sc_req)
        assert exc_info2.value.code == 400

        # GET /api/bench
        with urllib.request.urlopen(f"{base_url}/api/bench") as resp:
            assert resp.status == 200
            bench_data = json.loads(resp.read().decode("utf-8"))
            assert bench_data["packages_benchmarked"] == 5
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)


@pytest.mark.parametrize(
    "bad_payload,expected_section",
    [
        ({"routing": None}, "routing"),
        ({"routing": "not_a_dict"}, "routing"),
        ({"kv_cache": None}, "kv_cache"),
        ({"kv_cache": ["bad"]}, "kv_cache"),
        ({"batch_slo": None}, "batch_slo"),
        ({"batch_slo": 123}, "batch_slo"),
        ({"quantization": None}, "quantization"),
        ({"quantization": "bad"}, "quantization"),
        ({"cost_model": None}, "cost_model"),
        ({"cost_model": ["bad"]}, "cost_model"),
        ({"routing": {"fault_window": None}}, "routing.fault_window"),
        ({"routing": {"fault_window": "not_a_dict"}}, "routing.fault_window"),
    ],
)
def test_engine_rejects_null_and_non_dict_nested_sections(
    bad_payload: dict[str, object], expected_section: str
) -> None:
    engine = ProductEngine()
    with pytest.raises(ValueError, match=f"Section '{expected_section}' must be a JSON object"):
        engine.run_workflow(bad_payload)


def test_http_server_rejects_null_and_non_dict_nested_sections_and_stays_healthy() -> None:
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    malformed_payloads = [
        {"routing": None},
        {"routing": "not_a_dict"},
        {"kv_cache": None},
        {"batch_slo": ["not", "a", "dict"]},
        {"quantization": 42},
        {"cost_model": "invalid"},
        {"routing": {"fault_window": None}},
        {"routing": {"fault_window": "invalid"}},
    ]
    try:
        for payload in malformed_payloads:
            req = urllib.request.Request(
                f"{base_url}/api/run",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with pytest.raises(urllib.error.HTTPError) as exc_info:
                urllib.request.urlopen(req)
            assert exc_info.value.code == 400
            err_body = json.loads(exc_info.value.read().decode("utf-8"))
            assert err_body["status"] == "error"
            assert "must be a JSON object" in err_body["error"]

        # Verify server remains healthy and responsive after malformed nested payloads
        with urllib.request.urlopen(f"{base_url}/api/health") as resp:
            assert resp.status == 200
            health = json.loads(resp.read().decode("utf-8"))
            assert health["status"] == "ok"

        ok_req = urllib.request.Request(
            f"{base_url}/api/run",
            data=json.dumps({"scenario_id": "high_throughput_latency"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(ok_req) as resp:
            assert resp.status == 200
            ok_body = json.loads(resp.read().decode("utf-8"))
            assert ok_body["status"] == "ok"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)


def test_cli_invalid_scenario_returns_exit_code_2_without_traceback() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    env = {"PYTHONPATH": str(PRODUCT_SRC)}
    proc = subprocess.run(
        [sys.executable, "-m", "inferlens.cli", "--demo", "--scenario", "does_not_exist"],
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    assert "Unknown scenario_id" in proc.stderr
    assert "Traceback" not in proc.stderr

