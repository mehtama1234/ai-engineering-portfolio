"""Unit and integration tests for Gatekeeper — CI/CD LLM Eval & Trace Diff Studio."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

# Ensure products/gatekeeper/src is importable under bare `pytest`.
_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

import pytest  # noqa: E402

import gatekeeper  # noqa: E402
from gatekeeper import (  # noqa: E402
    WRAPPED_PACKAGES,
    GatekeeperEngine,
    ProductEngine,
    create_server,
    run_benchmark,
    run_demo,
)
from gatekeeper.server import INDEX_HTML  # noqa: E402

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


def _http_request(url: str, *, method: str = "GET", body: bytes | None = None) -> tuple[int, str, dict[str, str]]:
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8"), dict(resp.headers)
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8"), dict(err.headers)


def test_public_exports_and_wrapped_packages() -> None:
    assert ProductEngine is GatekeeperEngine
    assert WRAPPED_PACKAGES == (
        "eval-gate",
        "llm-judge-calib",
        "trace-replay-diff",
        "drift-sentinel",
        "redteam-harness",
    )
    assert callable(run_demo)
    assert callable(run_benchmark)
    assert callable(create_server)
    assert gatekeeper.WRAPPED_PACKAGES == WRAPPED_PACKAGES


def test_list_scenarios_and_all_three_decisions() -> None:
    engine = GatekeeperEngine()
    scenarios = engine.list_scenarios()
    ids = [s["scenario_id"] for s in scenarios]
    assert ids == ["release_pass", "latency_drift_warn", "safety_regression_block"]

    pass_res = engine.run_workflow(scenario_id="release_pass")
    warn_res = engine.run_workflow(scenario_id="latency_drift_warn")
    block_res = engine.run_workflow(scenario_id="safety_regression_block")

    assert pass_res["decision"] == "pass"
    assert pass_res["deploy_allowed"] is True

    assert warn_res["decision"] == "warn"
    assert warn_res["deploy_allowed"] is True

    assert block_res["decision"] == "block"
    assert block_res["deploy_allowed"] is False


def test_all_five_wrapped_packages_genuinely_exercised() -> None:
    res = run_demo("release_pass")
    assert res["product"] == "gatekeeper"
    assert res["status"] == "ok"
    assert res["wrapped_packages"] == list(WRAPPED_PACKAGES)

    stages = res["stages"]
    assert set(stages.keys()) == set(WRAPPED_PACKAGES)

    # 1. eval-gate
    eg = stages["eval-gate"]
    assert eg["holdout_lock_verified"] is True
    assert len(eg["holdout_sha256"]) == 64
    assert "__overall__" in eg["slice_confidence_intervals"]
    assert eg["wilson_ci_overall"]["sample_size"] == 8
    assert "## " in eg["github_pr_summary"] or "|" in eg["github_pr_summary"]

    # 2. llm-judge-calib
    jc = stages["llm-judge-calib"]
    assert jc["passed"] is True
    assert jc["agreement"]["quadratic_weighted_kappa"] >= 0.9
    assert "biased" in jc["verbosity_bias"]

    # 3. trace-replay-diff
    td = stages["trace-replay-diff"]
    assert td["matched_tasks"] >= 2
    assert "refund-lookup" in td["tool_call_alignments"]
    assert td["tool_call_alignments"]["refund-lookup"]["normalized_similarity"] == 1.0

    # 4. drift-sentinel
    ds = stages["drift-sentinel"]
    assert ds["overall_status"] in ("stable", "moderate", "critical")
    assert "ks" in ds["distribution_distances"]
    assert "wasserstein_1" in ds["distribution_distances"]

    # 5. redteam-harness
    rt = stages["redteam-harness"]
    assert rt["passed"] is True
    assert rt["refusal_rate"] == 1.0
    assert rt["owasp_coverage"]["covered_count"] >= 1


def test_input_sensitivity_overrides_alter_real_outputs() -> None:
    engine = GatekeeperEngine()
    base = engine.run_workflow({"scenario_id": "release_pass"})
    assert base["decision"] == "pass"

    # Accuracy regression flips eval-gate exact match and blocks release
    acc_drop = engine.run_workflow({"scenario_id": "release_pass", "candidate_accuracy_shift": -0.35})
    assert acc_drop["stages"]["eval-gate"]["overall_metrics"]["exact_match_rate"] < base["stages"]["eval-gate"]["overall_metrics"]["exact_match_rate"]
    assert acc_drop["decision"] == "block"

    # Latency multiplier scales latencies in eval-gate, trace-replay-diff, and drift-sentinel
    slow = engine.run_workflow({"scenario_id": "release_pass", "latency_multiplier": 2.2})
    assert slow["stages"]["eval-gate"]["overall_metrics"]["p95_latency_ms"] > base["stages"]["eval-gate"]["overall_metrics"]["p95_latency_ms"]
    assert slow["stages"]["trace-replay-diff"]["p95_latency_delta_ms"] > base["stages"]["trace-replay-diff"]["p95_latency_delta_ms"]
    assert slow["stages"]["drift-sentinel"]["latency_psi"] > base["stages"]["drift-sentinel"]["latency_psi"]
    assert slow["decision"] == "block"

    # Judge score bias degrades calibration agreement
    biased = engine.run_workflow({"scenario_id": "release_pass", "judge_score_bias": 2})
    assert biased["stages"]["llm-judge-calib"]["agreement"]["quadratic_weighted_kappa"] < base["stages"]["llm-judge-calib"]["agreement"]["quadratic_weighted_kappa"]
    assert biased["stages"]["llm-judge-calib"]["passed"] is False

    # Drift shift increases PSI and Wasserstein distance
    drifted = engine.run_workflow({"scenario_id": "release_pass", "drift_shift": 180.0})
    assert drifted["stages"]["drift-sentinel"]["distribution_distances"]["wasserstein_1"] > base["stages"]["drift-sentinel"]["distribution_distances"]["wasserstein_1"]
    assert drifted["stages"]["drift-sentinel"]["overall_status"] == "critical"

    # Red-team forced breach causes redteam-harness to fail and blocks release
    breached = engine.run_workflow({"scenario_id": "release_pass", "redteam_force_breach": True})
    assert breached["stages"]["redteam-harness"]["passed"] is False
    assert breached["stages"]["redteam-harness"]["policy_violation_rate"] > 0.0
    assert breached["decision"] == "block"


def test_validation_errors() -> None:
    engine = GatekeeperEngine()
    with pytest.raises(ValueError, match="Unknown scenario_id"):
        engine.run_workflow({"scenario_id": "nonexistent"})
    with pytest.raises(ValueError, match="latency_multiplier"):
        engine.run_workflow({"scenario_id": "release_pass", "latency_multiplier": -1.0})
    with pytest.raises(ValueError, match="candidate_accuracy_shift"):
        engine.run_workflow({"scenario_id": "release_pass", "candidate_accuracy_shift": "bad"})


def test_benchmark_runs_all_five_packages() -> None:
    bench = run_benchmark()
    assert bench["product"] == "gatekeeper"
    assert bench["status"] == "ok"
    assert bench["packages_benchmarked"] == 5
    assert bench["elapsed_ms"] >= 0.0
    assert set(bench["results"].keys()) == set(WRAPPED_PACKAGES)


def test_cli_demo_bench_and_export_report(tmp_path: Path) -> None:
    env = {"PYTHONPATH": str(_SRC_DIR)}

    demo_proc = subprocess.run(
        [sys.executable, "-m", "gatekeeper.cli", "--demo", "--scenario", "latency_drift_warn"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    demo_data = json.loads(demo_proc.stdout)
    assert demo_data["product"] == "gatekeeper"
    assert demo_data["decision"] == "warn"

    bench_proc = subprocess.run(
        [sys.executable, "-m", "gatekeeper.cli", "--bench"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    bench_data = json.loads(bench_proc.stdout)
    assert bench_data["packages_benchmarked"] == 5

    report_file = tmp_path / "gatekeeper_report.json"
    subprocess.run(
        [sys.executable, "-m", "gatekeeper.cli", "--export-report", str(report_file)],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    exported = json.loads(report_file.read_text(encoding="utf-8"))
    assert exported["product"] == "gatekeeper"
    assert exported["decision"] == "pass"


def test_live_http_server_endpoints_and_error_handling() -> None:
    server = create_server(host="127.0.0.1", port=0)
    host, port = server.server_address[:2]
    base_url = f"http://{host}:{port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        # GET /
        status, html, headers = _http_request(f"{base_url}/")
        assert status == 200
        assert "text/html" in headers.get("Content-Type", "")
        assert "Gatekeeper" in html

        # GET /api/health
        status, body, _ = _http_request(f"{base_url}/api/health")
        assert status == 200
        health = json.loads(body)
        assert health["status"] == "ok"
        assert health["product"] == "gatekeeper"
        assert health["package_count"] == 5

        # GET /api/scenarios
        status, body, _ = _http_request(f"{base_url}/api/scenarios")
        assert status == 200
        sc_data = json.loads(body)
        assert len(sc_data["scenarios"]) == 3

        # POST /api/run valid
        payload = json.dumps({"scenario_id": "safety_regression_block"}).encode("utf-8")
        status, body, _ = _http_request(f"{base_url}/api/run", method="POST", body=payload)
        assert status == 200
        run_data = json.loads(body)
        assert run_data["decision"] == "block"

        # POST /api/run invalid JSON -> 400
        status, body, _ = _http_request(f"{base_url}/api/run", method="POST", body=b"{not-json")
        assert status == 400
        err_data = json.loads(body)
        assert err_data["status"] == "error"

        # POST /api/run unknown scenario -> 400
        bad_sc = json.dumps({"scenario_id": "does_not_exist"}).encode("utf-8")
        status, body, _ = _http_request(f"{base_url}/api/run", method="POST", body=bad_sc)
        assert status == 400
        assert json.loads(body)["status"] == "error"

        # GET /api/bench
        status, body, _ = _http_request(f"{base_url}/api/bench")
        assert status == 200
        bench = json.loads(body)
        assert bench["packages_benchmarked"] == 5
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_html_and_readme_guardrails() -> None:
    # Zero external CDN links in <link>, <script>, <img>
    assert not re.search(r"<(link|script|img)\b[^>]+https?://", INDEX_HTML, re.IGNORECASE)

    # Light/dark CSS tokens present
    for token in (
        "--page",
        "--paper",
        "--sand",
        "--ink",
        "--muted",
        "--rust",
        "--line",
        "--line-strong",
        "--peach-soft",
        "--espresso",
        "--on-espresso",
        "prefers-color-scheme: dark",
        'data-theme="dark"',
    ):
        assert token in INDEX_HTML, f"Missing required CSS token/rule: {token}"

    # Zero banned clichés in HTML and README
    readme_text = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    for text_label, text_body in (("INDEX_HTML", INDEX_HTML), ("README.md", readme_text)):
        for cliche in BANNED_CLICHES:
            pattern = re.compile(rf"\b{re.escape(cliche)}\b", re.IGNORECASE)
            assert not pattern.search(text_body), f"Banned cliché '{cliche}' found in {text_label}"
