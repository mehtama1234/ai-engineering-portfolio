"""Unit and integration tests for LoopCraft."""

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

PRODUCT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PRODUCT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from loopcraft import (  # noqa: E402
    WRAPPED_PACKAGES,
    LoopCraftEngine,
    ProductEngine,
    create_server,
    run_benchmark,
    run_demo,
)
from loopcraft.server import render_ui_html  # noqa: E402

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


def _http_request(
    url: str,
    *,
    method: str = "GET",
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, str]:
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8")


def test_exports_and_scenarios() -> None:
    assert LoopCraftEngine is ProductEngine
    assert WRAPPED_PACKAGES == (
        "voice-turn-latency",
        "bio-assay-loop",
        "grid-forecast-dispatch",
        "ats-skill-mapper",
        "portfolio-proof-cli",
    )
    engine = ProductEngine()
    scenarios = engine.list_scenarios()
    assert len(scenarios) >= 3
    ids = {s["scenario_id"] for s in scenarios}
    assert {
        "production_closed_loop_pass",
        "borderline_voice_skill_warn",
        "degraded_loop_block",
    }.issubset(ids)


def test_all_three_scenarios_produce_expected_decisions() -> None:
    engine = ProductEngine()

    res_pass = engine.run_demo("production_closed_loop_pass")
    assert res_pass["product"] == "loopcraft"
    assert res_pass["status"] == "ok"
    assert res_pass["decision"] == "pass"
    assert set(res_pass["stages"].keys()) == set(WRAPPED_PACKAGES)
    assert res_pass["summary"]["voice_slo_pass"] is True
    assert res_pass["summary"]["grid_feasible"] is True
    assert res_pass["summary"]["grid_savings_usd"] > 0
    assert res_pass["summary"]["proof_packet_valid"] is True
    assert res_pass["summary"]["proof_manifest_valid"] is True

    res_warn = engine.run_demo("borderline_voice_skill_warn")
    assert res_warn["decision"] == "warn"
    assert res_warn["summary"]["bio_low_z_prime_count"] >= 1
    assert res_warn["summary"]["ats_weighted_coverage_pct"] < 75.0

    res_block = engine.run_demo("degraded_loop_block")
    assert res_block["decision"] == "block"
    assert res_block["summary"]["voice_slo_pass"] is False
    assert res_block["summary"]["grid_feasible"] is False
    assert res_block["summary"]["proof_manifest_valid"] is False


def test_input_perturbation_sensitivity_across_all_five_packages() -> None:
    engine = ProductEngine()
    baseline = engine.run_demo("production_closed_loop_pass")

    # 1. voice-turn-latency perturbation
    slower_voice = engine.run_workflow(
        {
            "scenario_id": "production_closed_loop_pass",
            "voice": {"preset": "cascade_batch", "target_turn_ms": 600.0},
        }
    )
    assert slower_voice["summary"]["voice_p95_ms"] > baseline["summary"]["voice_p95_ms"]
    assert slower_voice["summary"]["voice_slo_pass"] is False

    # 2. bio-assay-loop perturbation
    stricter_bio = engine.run_workflow(
        {
            "scenario_id": "production_closed_loop_pass",
            "bio_assay": {"hit_threshold": 9.5, "target_hit_rate": 0.90},
        }
    )
    assert stricter_bio["stages"]["bio-assay-loop"]["hit_threshold"] == 9.5
    assert stricter_bio["decision"] == "warn"

    # 3. grid-forecast-dispatch perturbation
    constrained_grid = engine.run_workflow(
        {
            "scenario_id": "production_closed_loop_pass",
            "grid_dispatch": {
                "grid": {
                    "max_grid_import_mw": 25.0,
                    "initial_grid_import_mw": 20.0,
                }
            },
        }
    )
    assert constrained_grid["summary"]["grid_feasible"] is False
    assert constrained_grid["summary"]["grid_unserved_load_mwh"] > 0.0
    assert constrained_grid["decision"] == "block"

    # 4. ats-skill-mapper perturbation
    empty_skills = engine.run_workflow(
        {
            "scenario_id": "production_closed_loop_pass",
            "ats_career": {"owned_packages": []},
        }
    )
    assert (
        empty_skills["summary"]["ats_weighted_coverage_pct"]
        < baseline["summary"]["ats_weighted_coverage_pct"]
    )
    assert empty_skills["decision"] == "warn"

    # 5. portfolio-proof-cli perturbation
    tampered_proof = engine.run_workflow(
        {
            "scenario_id": "production_closed_loop_pass",
            "portfolio_proof": {"verify_signing_key": "wrong-key"},
        }
    )
    assert tampered_proof["summary"]["proof_manifest_valid"] is False
    assert tampered_proof["decision"] == "block"


def test_validation_errors_on_malformed_inputs() -> None:
    engine = ProductEngine()
    with pytest.raises(ValueError):
        engine.run_workflow("not-a-dict")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        engine.run_workflow(scenario_id="unknown_scenario_xyz")
    with pytest.raises(ValueError):
        engine.run_workflow({"voice": {"preset": "nonexistent_preset"}})


def test_run_benchmark_exercises_all_five_packages() -> None:
    bench = run_benchmark()
    assert bench["product"] == "loopcraft"
    assert bench["packages_benchmarked"] == 5
    assert bench["elapsed_ms"] > 0
    assert set(bench["results"].keys()) == set(WRAPPED_PACKAGES)
    assert bench["results"]["portfolio-proof-cli"]["all_packets_valid"] is True


def test_cli_demo_bench_and_export_report(tmp_path: Path) -> None:
    env_python = sys.executable
    env = {"PYTHONPATH": str(SRC_DIR)}

    demo_proc = subprocess.run(
        [env_python, "-m", "loopcraft.cli", "--demo"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    demo_data = json.loads(demo_proc.stdout)
    assert demo_data["product"] == "loopcraft"
    assert demo_data["decision"] == "pass"

    bench_proc = subprocess.run(
        [env_python, "-m", "loopcraft.cli", "--bench"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    bench_data = json.loads(bench_proc.stdout)
    assert bench_data["packages_benchmarked"] == 5

    report_path = tmp_path / "loopcraft_report.json"
    export_proc = subprocess.run(
        [
            env_python,
            "-m",
            "loopcraft.cli",
            "--scenario",
            "borderline_voice_skill_warn",
            "--export-report",
            str(report_path),
        ],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    assert export_proc.returncode == 0
    exported = json.loads(report_path.read_text(encoding="utf-8"))
    assert exported["scenario_id"] == "borderline_voice_skill_warn"
    assert exported["decision"] == "warn"


def test_live_http_server_endpoints() -> None:
    server = create_server("127.0.0.1", 0)
    host, port = server.server_address[:2]
    base_url = f"http://{host}:{port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        # GET /
        status, html = _http_request(f"{base_url}/")
        assert status == 200
        assert "LoopCraft" in html
        assert "prefers-color-scheme: dark" in html
        assert '[data-theme="dark"]' in html
        assert "--page:" in html and "--paper:" in html and "--rust:" in html

        # GET /api/health
        status, body = _http_request(f"{base_url}/api/health")
        assert status == 200
        health = json.loads(body)
        assert health["status"] == "ok"
        assert health["product"] == "loopcraft"
        assert health["package_count"] == 5

        # GET /api/scenarios
        status, body = _http_request(f"{base_url}/api/scenarios")
        assert status == 200
        sc = json.loads(body)
        assert len(sc["scenarios"]) >= 3

        # POST /api/run valid
        status, body = _http_request(
            f"{base_url}/api/run",
            method="POST",
            body=json.dumps({"scenario_id": "degraded_loop_block"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        assert status == 200
        run_out = json.loads(body)
        assert run_out["decision"] == "block"
        assert set(run_out["stages"].keys()) == set(WRAPPED_PACKAGES)

        # POST /api/run invalid JSON -> 400
        status, body = _http_request(
            f"{base_url}/api/run",
            method="POST",
            body=b"{not-valid-json",
            headers={"Content-Type": "application/json"},
        )
        assert status == 400
        assert "error" in json.loads(body)

        # POST /api/run unknown scenario -> 400
        status, body = _http_request(
            f"{base_url}/api/run",
            method="POST",
            body=json.dumps({"scenario_id": "does_not_exist"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        assert status == 400
        assert "error" in json.loads(body)

        # GET /api/bench
        status, body = _http_request(f"{base_url}/api/bench")
        assert status == 200
        bench = json.loads(body)
        assert bench["packages_benchmarked"] == 5

        # 404 route
        status, body = _http_request(f"{base_url}/api/does-not-exist")
        assert status == 404
        assert json.loads(body)["error"] == "not_found"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_zero_cdn_and_zero_banned_cliches() -> None:
    html = render_ui_html()
    assert not re.search(r"<(link|script|img)\b[^>]+https?://", html, re.IGNORECASE)

    readme_text = (PRODUCT_ROOT / "README.md").read_text(encoding="utf-8")
    for label, text in (("UI HTML", html), ("README.md", readme_text)):
        for cliche in BANNED_CLICHES:
            assert not re.search(
                rf"\b{re.escape(cliche)}\b", text, re.IGNORECASE
            ), f"Found banned cliché '{cliche}' in {label}"
