"""Unit and integration tests for products/edgeguard."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

PRODUCT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PRODUCT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import edgeguard  # noqa: E402
from edgeguard import (  # noqa: E402
    WRAPPED_PACKAGES,
    EdgeGuardEngine,
    ProductEngine,
    create_server,
    run_benchmark,
    run_demo,
)

BANNED_CLICHE_RE = re.compile(
    r"\b(revolutionary|paradigm\s+shift|state-of-the-art|holistic|unlocks|seamless)\b",
    re.IGNORECASE,
)


def _http_json(url: str, *, method: str = "GET", data: bytes | None = None) -> tuple[int, dict[str, Any]]:
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"} if data is not None else {},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def test_exports_and_wrapped_packages() -> None:
    assert ProductEngine is EdgeGuardEngine
    assert WRAPPED_PACKAGES == (
        "sim2real-envelope",
        "sensor-fault-abort",
        "accel-roofline-calc",
        "edge-thermal-budget",
        "fleet-telemetry-pack",
    )
    assert set(edgeguard.__all__) >= {
        "WRAPPED_PACKAGES",
        "ProductEngine",
        "EdgeGuardEngine",
        "run_demo",
        "run_benchmark",
        "create_server",
    }


def test_all_scenarios_produce_expected_decisions() -> None:
    engine = ProductEngine()
    scenarios = engine.list_scenarios()
    assert len(scenarios) >= 3

    expected = {
        "warehouse_amr_nominal": "pass",
        "dockyard_thermal_warn": "warn",
        "foundry_fault_block": "block",
    }
    for sid, expected_decision in expected.items():
        res = engine.run_workflow(scenario_id=sid)
        assert res["product"] == "edgeguard"
        assert res["status"] == "ok"
        assert res["scenario_id"] == sid
        assert res["decision"] == expected_decision
        assert res["wrapped_packages"] == list(WRAPPED_PACKAGES)
        assert set(res["stages"].keys()) == set(WRAPPED_PACKAGES)
        # Ensure JSON-serializable
        encoded = json.dumps(res)
        assert len(encoded) > 200


def test_input_perturbation_sensitivity_across_all_5_packages() -> None:
    engine = ProductEngine()
    base = engine.run_workflow(scenario_id="warehouse_amr_nominal")

    # 1. Perturb sim2real real_points -> lower success_rate changes computed gap & transfer rate
    degraded_real = [
        {
            "point_id": f"bad_{i}",
            "friction": 0.40,
            "mass": 2.95,
            "latency_ms": 30.0,
            "success_rate": 0.50,
            "tracking_error": 0.35,
            "control_effort": 1.25,
        }
        for i in range(1, 7)
    ]
    p_s2r = engine.run_workflow({"scenario_id": "warehouse_amr_nominal", "sim2real": {"real_points": degraded_real}})
    assert p_s2r["stages"]["sim2real-envelope"]["safe_transfer_rate"] < base["stages"]["sim2real-envelope"]["safe_transfer_rate"]
    assert p_s2r["stages"]["sim2real-envelope"]["mean_success_gap"] > base["stages"]["sim2real-envelope"]["mean_success_gap"]
    assert p_s2r["decision"] == "block"

    # 2. Perturb sensor_watchdog readings -> triggers critical abort & faults
    faulty_readings = [
        {"sensor_id": "imu_main", "timestamp_s": 0.05, "sequence_id": 1, "value": 1.0, "reference_value": 1.0},
        {"sensor_id": "imu_main", "timestamp_s": 0.45, "sequence_id": 8, "value": 3.5, "reference_value": 1.0},
    ]
    p_sfa = engine.run_workflow({"scenario_id": "warehouse_amr_nominal", "sensor_watchdog": {"readings": faulty_readings}})
    assert p_sfa["stages"]["sensor-fault-abort"]["total_faults"] > 0
    assert p_sfa["stages"]["sensor-fault-abort"]["final_state"] != "NOMINAL"
    assert p_sfa["decision"] in {"warn", "block"}

    # 3. Perturb roofline hardware preset -> changes ridge point & ideal time
    p_arc = engine.run_workflow({"scenario_id": "warehouse_amr_nominal", "roofline": {"hardware_preset": "h100_sxm_bf16"}})
    assert p_arc["stages"]["accel-roofline-calc"]["hardware_preset"] == "h100_sxm_bf16"
    assert (
        p_arc["stages"]["accel-roofline-calc"]["ridge_point_flops_per_byte"]
        != base["stages"]["accel-roofline-calc"]["ridge_point_flops_per_byte"]
    )
    assert (
        p_arc["stages"]["accel-roofline-calc"]["total_ideal_time_ms"]
        < base["stages"]["accel-roofline-calc"]["total_ideal_time_ms"]
    )

    # 4. Perturb thermal ambient_c -> raises peak junction temp
    p_etb = engine.run_workflow({"scenario_id": "warehouse_amr_nominal", "thermal": {"profile": {"ambient_c": 58.0}}})
    assert p_etb["stages"]["edge-thermal-budget"]["peak_temp_c"] > base["stages"]["edge-thermal-budget"]["peak_temp_c"]

    # 5. Perturb fleet_telemetry tamper_bundle -> catches BundleIntegrityError gracefully & blocks
    p_ftp = engine.run_workflow({"scenario_id": "warehouse_amr_nominal", "fleet_telemetry": {"tamper_bundle": True}})
    assert p_ftp["stages"]["fleet-telemetry-pack"]["integrity_verified"] is False
    assert p_ftp["stages"]["fleet-telemetry-pack"]["integrity_error"] is not None
    assert p_ftp["decision"] == "block"


def test_validation_errors() -> None:
    engine = ProductEngine()
    with pytest.raises(ValueError, match="Unknown scenario_id"):
        engine.run_workflow(scenario_id="nonexistent_scenario")
    with pytest.raises(ValueError, match="payload must be a JSON object"):
        engine.run_workflow(payload=["invalid"])  # type: ignore[arg-type]


def test_run_demo_and_benchmark() -> None:
    demo = run_demo()
    assert demo["product"] == "edgeguard"
    assert demo["decision"] == "pass"

    bench = run_benchmark()
    assert bench["product"] == "edgeguard"
    assert bench["packages_benchmarked"] == 5
    assert bench["elapsed_ms"] > 0
    assert set(bench["results"].keys()) == set(WRAPPED_PACKAGES)


def test_cli_demo_bench_and_export(tmp_path: Path) -> None:
    env = {"PYTHONPATH": str(SRC_DIR)}

    demo_proc = subprocess.run(
        [sys.executable, "-m", "edgeguard.cli", "--demo", "--scenario", "dockyard_thermal_warn"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    demo_data = json.loads(demo_proc.stdout)
    assert demo_data["product"] == "edgeguard"
    assert demo_data["decision"] == "warn"

    bench_proc = subprocess.run(
        [sys.executable, "-m", "edgeguard.cli", "--bench"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    bench_data = json.loads(bench_proc.stdout)
    assert bench_data["packages_benchmarked"] == 5

    report_path = tmp_path / "edgeguard_report.json"
    export_proc = subprocess.run(
        [sys.executable, "-m", "edgeguard.cli", "--export-report", str(report_path)],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    export_meta = json.loads(export_proc.stdout)
    assert export_meta["status"] == "ok"
    assert report_path.is_file()
    written = json.loads(report_path.read_text(encoding="utf-8"))
    assert written["product"] == "edgeguard"
    assert set(written["stages"].keys()) == set(WRAPPED_PACKAGES)


def test_http_server_endpoints_and_ui_guardrails() -> None:
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    try:
        # GET /
        with urllib.request.urlopen(f"{base_url}/", timeout=10) as resp:
            assert resp.status == 200
            assert "text/html" in resp.headers.get("Content-Type", "")
            html = resp.read().decode("utf-8")
        assert "--page:" in html
        assert "--paper:" in html
        assert "@media (prefers-color-scheme: dark)" in html
        assert '[data-theme="dark"]' in html
        assert not re.search(r"<(?:link|script|img)\b[^>]+(?:href|src)=[\"']https?://", html, re.IGNORECASE)
        assert not BANNED_CLICHE_RE.search(html)

        # GET /api/health
        status, health = _http_json(f"{base_url}/api/health")
        assert status == 200
        assert health["status"] == "ok"
        assert health["product"] == "edgeguard"
        assert health["package_count"] == 5
        assert health["wrapped_packages"] == list(WRAPPED_PACKAGES)

        # GET /api/scenarios
        status, sc_resp = _http_json(f"{base_url}/api/scenarios")
        assert status == 200
        assert len(sc_resp["scenarios"]) >= 3

        # POST /api/run valid
        status, run_resp = _http_json(
            f"{base_url}/api/run",
            method="POST",
            data=json.dumps({"scenario_id": "foundry_fault_block"}).encode("utf-8"),
        )
        assert status == 200
        assert run_resp["decision"] == "block"
        assert set(run_resp["stages"].keys()) == set(WRAPPED_PACKAGES)

        # POST /api/run invalid JSON -> 400
        status, err_resp = _http_json(
            f"{base_url}/api/run",
            method="POST",
            data=b"{bad json",
        )
        assert status == 400
        assert err_resp["status"] == "error"

        # POST /api/run unknown scenario -> 400
        status, err_resp2 = _http_json(
            f"{base_url}/api/run",
            method="POST",
            data=json.dumps({"scenario_id": "does_not_exist"}).encode("utf-8"),
        )
        assert status == 400
        assert err_resp2["status"] == "error"

        # GET /api/bench
        status, bench_resp = _http_json(f"{base_url}/api/bench")
        assert status == 200
        assert bench_resp["packages_benchmarked"] == 5

        # Unknown route -> 404
        status, not_found = _http_json(f"{base_url}/api/missing")
        assert status == 404
        assert not_found["status"] == "error"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_http_post_run_rejects_non_object_and_whitespace_bodies() -> None:
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    try:
        for raw_body, expected_substr in (
            (b"null", "JSON object"),
            (b"[]", "JSON object"),
            (b"   ", "Invalid JSON payload"),
        ):
            status, err_resp = _http_json(
                f"{base_url}/api/run",
                method="POST",
                data=raw_body,
            )
            assert status == 400, f"Expected 400 for body {raw_body!r}, got {status}: {err_resp}"
            assert err_resp["status"] == "error"
            assert expected_substr in err_resp["error"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_readme_has_no_banned_cliches() -> None:
    readme_text = (PRODUCT_ROOT / "README.md").read_text(encoding="utf-8")
    assert not BANNED_CLICHE_RE.search(readme_text)
