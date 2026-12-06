"""Unit and integration tests for products/dataforge."""

from __future__ import annotations

import json
import os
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

from dataforge import (  # noqa: E402
    WRAPPED_PACKAGES,
    DataForgeEngine,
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


def test_exports_and_scenarios() -> None:
    assert ProductEngine is DataForgeEngine
    assert WRAPPED_PACKAGES == (
        "pref-pair-auditor",
        "dpo-rlhf-sim",
        "synth-data-filter",
        "leakage-detector",
        "ablation-ledger",
    )
    engine = DataForgeEngine()
    scenarios = engine.list_scenarios()
    assert len(scenarios) >= 3
    ids = {s["id"] for s in scenarios}
    assert {
        "clean_release_candidate",
        "contaminated_length_biased_corpus",
        "aggressive_kl_collapse_ablation",
    }.issubset(ids)


def test_clean_release_candidate_passes() -> None:
    result = run_demo("clean_release_candidate")
    assert result["product"] == "dataforge"
    assert result["status"] == "ok"
    assert result["decision"] == "pass"
    assert result["wrapped_packages"] == list(WRAPPED_PACKAGES)
    assert set(result["stages"].keys()) == {
        "pref_pair_auditor",
        "synth_data_filter",
        "leakage_detector",
        "dpo_rlhf_sim",
        "ablation_ledger",
    }
    assert result["stages"]["pref_pair_auditor"]["transitivity_cycle_count"] == 0
    assert result["stages"]["leakage_detector"]["max_contamination_rate"] == 0.0
    assert result["stages"]["dpo_rlhf_sim"]["kl_collapsed_algorithms"] == []
    assert "dpo_debiased_v2" in result["stages"]["ablation_ledger"]["promoted_variants"]
    assert "| Variant |" in result["stages"]["ablation_ledger"]["markdown_table"] or "|" in result["stages"]["ablation_ledger"]["markdown_table"]


def test_contaminated_scenario_blocks_and_flags_all_defects() -> None:
    engine = DataForgeEngine()
    result = engine.run_demo("contaminated_length_biased_corpus")
    assert result["status"] == "ok"
    assert result["decision"] == "block"

    pref = result["stages"]["pref_pair_auditor"]
    assert pref["transitivity_cycle_count"] >= 1
    assert pref["flip_rate"] > 0.0
    assert pref["longer_chosen_rate"] > 0.6

    synth = result["stages"]["synth_data_filter"]
    assert synth["total_rejected"] >= 2
    assert synth["keep_rate"] < 1.0

    leak = result["stages"]["leakage_detector"]
    assert leak["max_contamination_rate"] >= 0.25
    assert leak["passed"] is False
    assert leak["inflation_bounds"] is not None

    ablation = result["stages"]["ablation_ledger"]
    assert "unfiltered_synth_dpo" in ablation["budget_violations"]
    assert ablation["passed"] is False


def test_aggressive_kl_collapse_scenario() -> None:
    engine = DataForgeEngine()
    result = engine.run_demo("aggressive_kl_collapse_ablation")
    assert result["status"] == "ok"
    assert result["decision"] in ("block", "warn")
    dpo_stage = result["stages"]["dpo_rlhf_sim"]
    assert len(dpo_stage["kl_collapsed_algorithms"]) > 0 or len(dpo_stage["hacking_algorithms"]) > 0
    ablation = result["stages"]["ablation_ledger"]
    assert "ipo_kl_guard" in ablation["promoted_variants"]
    assert "dpo_aggressive_beta_005" not in ablation["promoted_variants"]


def test_real_parameter_sensitivity_across_all_five_packages() -> None:
    engine = DataForgeEngine()
    base = engine.run_workflow(scenario_id="clean_release_candidate")

    # 1. leakage-detector sensitivity: inject verbatim copy of benchmark doc into corpus
    sc = engine.get_scenario("clean_release_candidate")
    contaminated_corpus = list(sc["corpus_docs"]) + [
        {"doc_id": "injected_leak", "text": sc["benchmark_docs"][0]["text"]}
    ]
    leaked = engine.run_workflow(
        {"scenario_id": "clean_release_candidate", "corpus_docs": contaminated_corpus}
    )
    assert base["stages"]["leakage_detector"]["max_contamination_rate"] == 0.0
    assert leaked["stages"]["leakage_detector"]["max_contamination_rate"] > 0.0
    assert leaked["decision"] == "block"

    # 2. synth-data-filter sensitivity: raising min_complexity above 0.99 rejects all samples
    strict_synth = engine.run_workflow(
        {"scenario_id": "clean_release_candidate", "min_complexity": 0.99}
    )
    assert strict_synth["stages"]["synth_data_filter"]["total_kept"] < base["stages"]["synth_data_filter"]["total_kept"]

    # 3. pref-pair-auditor sensitivity: injecting a flipped pair raises flip_rate
    flipped_pairs = list(sc["preference_pairs"]) + [
        {
            "pair_id": "injected_flip",
            "prompt": sc["preference_pairs"][0]["prompt"],
            "chosen": sc["preference_pairs"][0]["rejected"],
            "rejected": sc["preference_pairs"][0]["chosen"],
            "source": "human",
            "annotator_id": "ann_flip",
            "prompt_group_id": sc["preference_pairs"][0]["prompt_group_id"],
        }
    ]
    flipped = engine.run_workflow(
        {"scenario_id": "clean_release_candidate", "preference_pairs": flipped_pairs}
    )
    assert flipped["stages"]["pref_pair_auditor"]["flip_rate"] > base["stages"]["pref_pair_auditor"]["flip_rate"]

    # 4. dpo-rlhf-sim sensitivity: altering beta, learning_rate, and landscape changes final metrics
    alt_dpo = engine.run_workflow(
        {
            "scenario_id": "clean_release_candidate",
            "beta": 0.04,
            "learning_rate": 0.95,
            "landscape": "adversarial_overopt",
            "kl_collapse_threshold": 1.2,
        }
    )
    assert (
        alt_dpo["stages"]["dpo_rlhf_sim"]["algorithm_dynamics"]
        != base["stages"]["dpo_rlhf_sim"]["algorithm_dynamics"]
    )

    # 5. ablation-ledger sensitivity: tightening budget_tolerance to 0.001 triggers budget violations
    strict_budget = engine.run_workflow(
        {"scenario_id": "clean_release_candidate", "budget_tolerance": 0.001}
    )
    assert len(strict_budget["stages"]["ablation_ledger"]["budget_violations"]) > 0
    assert strict_budget["decision"] == "block"


def test_benchmark_runs_all_five_packages() -> None:
    bench = run_benchmark()
    assert bench["product"] == "dataforge"
    assert bench["status"] == "ok"
    assert bench["elapsed_ms"] >= 0.0
    assert isinstance(bench["packages_benchmarked"], int)
    assert bench["packages_benchmarked"] == len(WRAPPED_PACKAGES)
    assert set(bench["results"].keys()) == set(WRAPPED_PACKAGES)


def test_cli_demo_bench_and_export(tmp_path: Path) -> None:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC_DIR)

    demo_proc = subprocess.run(
        [sys.executable, "-m", "dataforge.cli", "--demo"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    demo_json = json.loads(demo_proc.stdout)
    assert demo_json["product"] == "dataforge"
    assert demo_json["status"] == "ok"

    bench_proc = subprocess.run(
        [sys.executable, "-m", "dataforge.cli", "--bench"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    bench_json = json.loads(bench_proc.stdout)
    assert bench_json["packages_benchmarked"] == len(WRAPPED_PACKAGES)

    report_file = tmp_path / "dataforge_report.json"
    export_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "dataforge.cli",
            "--scenario",
            "contaminated_length_biased_corpus",
            "--export-report",
            str(report_file),
        ],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    export_stdout = json.loads(export_proc.stdout)
    assert export_stdout["status"] == "ok"
    assert report_file.is_file()
    exported_data = json.loads(report_file.read_text(encoding="utf-8"))
    assert exported_data["decision"] == "block"


def test_http_server_endpoints_and_guardrails() -> None:
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    try:
        # GET /
        with urllib.request.urlopen(f"{base_url}/") as resp:
            assert resp.status == 200
            html = resp.read().decode("utf-8")
            assert "DataForge" in html
            for token in ("--page", "--paper", "--sand", "--ink", "--muted", "--rust", "--line", "--peach-soft", "--espresso", "--on-espresso"):
                assert token in html
            assert "prefers-color-scheme: dark" in html
            assert 'data-theme="dark"' in html
            # Zero external CDN assets
            assert not re.search(r'<(?:link|script|img)\b[^>]*(?:href|src)\s*=\s*["\']https?://', html, re.IGNORECASE)
            # Zero banned cliches
            for cliche in BANNED_CLICHES:
                assert not re.search(rf"\b{re.escape(cliche)}\b", html, re.IGNORECASE)

        # GET /api/health
        with urllib.request.urlopen(f"{base_url}/api/health") as resp:
            assert resp.status == 200
            health = json.loads(resp.read().decode("utf-8"))
            assert health["status"] == "ok"
            assert health["product"] == "dataforge"
            assert health["package_count"] == 5
            assert health["wrapped_packages"] == list(WRAPPED_PACKAGES)

        # GET /api/scenarios
        with urllib.request.urlopen(f"{base_url}/api/scenarios") as resp:
            assert resp.status == 200
            sc_data = json.loads(resp.read().decode("utf-8"))
            assert sc_data["product"] == "dataforge"
            assert len(sc_data["scenarios"]) >= 3

        # POST /api/run valid
        req = urllib.request.Request(
            f"{base_url}/api/run",
            data=json.dumps({"scenario_id": "clean_release_candidate", "beta": 0.30}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            assert resp.status == 200
            run_data = json.loads(resp.read().decode("utf-8"))
            assert run_data["status"] == "ok"
            assert run_data["decision"] == "pass"

        # POST /api/run invalid JSON -> 400
        bad_json_req = urllib.request.Request(
            f"{base_url}/api/run",
            data=b"{not valid json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(bad_json_req)
        assert exc_info.value.code == 400
        err_body = json.loads(exc_info.value.read().decode("utf-8"))
        assert err_body["status"] == "error"

        # POST /api/run unknown scenario -> 400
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
            bench = json.loads(resp.read().decode("utf-8"))
            assert bench["status"] == "ok"
            assert bench["packages_benchmarked"] == 5
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_http_null_and_non_dict_nested_sections_return_400_and_stay_healthy() -> None:
    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"
    try:
        malformed_payloads = [
            ({"pref_audit_config": None}, "pref_audit_config"),
            ({"dpo_sim_config": "bad"}, "dpo_sim_config"),
            ({"leakage_config": None}, "leakage_config"),
            ({"synth_filter_config": 123}, "synth_filter_config"),
            ({"ablation_config": ["not", "a", "dict"]}, "ablation_config"),
            ({"pref_audit_config": None, "length_bias_threshold": 0.1}, "pref_audit_config"),
        ]
        for payload, expected_section in malformed_payloads:
            req = urllib.request.Request(
                f"{base_url}/api/run",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with pytest.raises(urllib.error.HTTPError) as exc_info:
                urllib.request.urlopen(req)
            assert exc_info.value.code == 400
            body = json.loads(exc_info.value.read().decode("utf-8"))
            assert body["status"] == "error"
            assert expected_section in body["error"]

        # Server must remain healthy and able to serve valid requests afterward
        with urllib.request.urlopen(f"{base_url}/api/health") as resp:
            assert resp.status == 200
            health = json.loads(resp.read().decode("utf-8"))
            assert health["status"] == "ok"

        valid_req = urllib.request.Request(
            f"{base_url}/api/run",
            data=json.dumps({"scenario_id": "clean_release_candidate"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(valid_req) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["status"] == "ok"
            assert data["decision"] == "pass"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_cli_invalid_scenario_exits_2_without_traceback() -> None:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC_DIR)
    proc = subprocess.run(
        [sys.executable, "-m", "dataforge.cli", "--demo", "--scenario", "does_not_exist"],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert proc.returncode == 2
    assert "Traceback" not in proc.stderr
    assert "Unknown scenario_id" in proc.stderr

