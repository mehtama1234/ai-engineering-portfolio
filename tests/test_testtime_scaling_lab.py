"""Unit, invariant, edge-case, CLI, HTML/SVG hygiene, and Node.js Python<->JS parity tests for Track 2 (Test-Time Compute Scaling, Verification Trees & Reasoning Budget Lab)."""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
SCRIPTS_DIR = REPO_ROOT / "scripts"
for p in (str(SRC_DIR), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from build_site import page_shell
from testtime_scaling_page import build_testtime_scaling_html, render_testtime_scaling_page

from ai_jobs.testtime_scaling_lab import (
    BENCHMARK_CATALOG,
    BENCHMARK_ORDER,
    DEFAULT_CONFIG,
    RECEIPT_PATH,
    SCHEMA_VERSION,
    STRATEGY_CATALOG,
    STRATEGY_ORDER,
    SUITE_NAME,
    VERIFIER_CATALOG,
    VERIFIER_ORDER,
    list_testtime_scaling_catalog,
    load_or_run_receipt,
    run_testtime_scaling_suite,
    sign_receipt,
    simulate_testtime_scaling,
    verify_receipt,
)
from ai_jobs.testtime_scaling_lab import (
    main as cli_main,
)

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
    "synergy",
    "game-changer",
    "cutting-edge",
    "next-gen",
)


class _HtmlInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self.text_chunks: list[str] = []
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip_depth += 1
        attr_map = dict(attrs)
        if tag == "link" and attr_map.get("href"):
            self.refs.append(("link", attr_map["href"] or ""))
        if tag in ("script", "img") and attr_map.get("src"):
            self.refs.append((tag, attr_map["src"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.text_chunks.append(data)


def test_list_testtime_scaling_catalog_returns_deep_copies():
    listed = list_testtime_scaling_catalog()
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "testtime-compute-verification-lab"
    assert RECEIPT_PATH.name == "testtime_scaling_receipt.json"

    assert set(listed["strategies"].keys()) == {
        "greedy_single_pass",
        "best_of_n_orm",
        "majority_vote_sc",
        "prm_beam_tree_search",
        "adaptive_budget_forcing_r1",
    }
    assert set(listed["benchmarks"].keys()) == {
        "math_olympiad_aime",
        "swe_repo_patch",
        "formal_proof_lean",
        "arc_grid_synthesis",
    }
    assert set(listed["verifiers"].keys()) == {
        "no_verifier",
        "weak_orm_7b",
        "calibrated_prm_32b",
        "executable_unit_test_oracle",
    }
    assert listed["strategy_order"] == list(STRATEGY_ORDER)
    assert listed["benchmark_order"] == list(BENCHMARK_ORDER)
    assert listed["verifier_order"] == list(VERIFIER_ORDER)

    # Mutating returned copies must not mutate module constants
    listed["strategies"]["prm_beam_tree_search"]["budget_sensitivity"] = -99.0
    listed["benchmarks"]["math_olympiad_aime"]["prompt_tokens"] = 1
    listed["verifiers"]["executable_unit_test_oracle"]["selection_precision"] = 0.0
    listed["default_config"]["samples_n"] = 1
    assert STRATEGY_CATALOG["prm_beam_tree_search"]["budget_sensitivity"] == 0.22
    assert BENCHMARK_CATALOG["math_olympiad_aime"]["prompt_tokens"] == 450
    assert VERIFIER_CATALOG["executable_unit_test_oracle"]["selection_precision"] == 0.99
    assert DEFAULT_CONFIG["samples_n"] == 16


def test_all_strategies_benchmarks_and_verifiers_simulate_cleanly():
    valid_statuses = {"PASS", "WARN", "FAIL"}
    for sid in STRATEGY_ORDER:
        for bid in BENCHMARK_ORDER:
            for vid in VERIFIER_ORDER:
                res = simulate_testtime_scaling(
                    {"strategy_id": sid, "benchmark_id": bid, "verifier_tier": vid}
                )
                assert res["strategy"]["id"] == sid
                assert res["benchmark"]["id"] == bid
                assert res["verifier"]["id"] == vid
                assert 0.0 < res["accuracy_metrics"]["scaled_accuracy_pct"] <= 100.0
                assert res["accuracy_metrics"]["saturation_gap_pp"] >= 0.0
                assert res["compute_economics"]["total_reasoning_tokens"] > 0
                assert res["compute_economics"]["wall_clock_latency_sec"] > 0.0
                assert res["compute_economics"]["cost_per_solved_problem_usd"] > 0.0
                assert res["verdict"]["status"] in valid_statuses
                assert len(res["strategy_comparison"]) == 5
                assert len(res["verifier_comparison"]) == 4
                assert set(res["sample_curves"].keys()) == set(STRATEGY_ORDER)
                assert set(res["reference_curves"].keys()) == {"weak_orm_7b_bon", "executable_oracle_bon"}
                assert res["mode"] == "live_python_simulator"


def test_all_eight_testtime_scaling_invariants():
    receipt = run_testtime_scaling_suite(write_receipt=False)
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])


def test_verifier_tier_ordering_sample_scaling_and_budget_forcing():
    # Verifier tier strict ordering on Best-of-N at N=16
    accs = [
        simulate_testtime_scaling(
            {"strategy_id": "best_of_n_orm", "verifier_tier": vid, "samples_n": 16, "base_pass1_pct": 30.0}
        )["accuracy_metrics"]["scaled_accuracy_pct"]
        for vid in VERIFIER_ORDER
    ]
    assert accs[0] < accs[1] < accs[2] < accs[3]

    # Sample scaling monotonicity on executable oracle and calibrated PRM
    for sid, vid in (
        ("best_of_n_orm", "executable_unit_test_oracle"),
        ("prm_beam_tree_search", "calibrated_prm_32b"),
        ("majority_vote_sc", "no_verifier"),
    ):
        pts = [
            simulate_testtime_scaling(
                {"strategy_id": sid, "verifier_tier": vid, "samples_n": n, "base_pass1_pct": 22.0}
            )
            for n in (1, 2, 4, 8, 16, 32, 64)
        ]
        for i in range(len(pts) - 1):
            assert pts[i]["accuracy_metrics"]["scaled_accuracy_pct"] <= pts[i + 1]["accuracy_metrics"]["scaled_accuracy_pct"]
            assert pts[i]["compute_economics"]["total_reasoning_tokens"] < pts[i + 1]["compute_economics"]["total_reasoning_tokens"]
            assert pts[i]["compute_economics"]["wall_clock_latency_sec"] < pts[i + 1]["compute_economics"]["wall_clock_latency_sec"]
        assert pts[-1]["accuracy_metrics"]["scaled_accuracy_pct"] > pts[0]["accuracy_metrics"]["scaled_accuracy_pct"] + 25.0

    # Budget forcing monotonicity across thinking_budget_tokens for adaptive_budget_forcing_r1
    budget_pts = [
        simulate_testtime_scaling(
            {
                "strategy_id": "adaptive_budget_forcing_r1",
                "verifier_tier": "calibrated_prm_32b",
                "thinking_budget_tokens": b,
                "samples_n": 4,
                "base_pass1_pct": 25.0,
            }
        )
        for b in (512, 1024, 4096, 16384, 32768)
    ]
    for i in range(len(budget_pts) - 1):
        assert budget_pts[i]["accuracy_metrics"]["scaled_accuracy_pct"] < budget_pts[i + 1]["accuracy_metrics"]["scaled_accuracy_pct"]
        assert budget_pts[i]["compute_economics"]["total_reasoning_tokens"] < budget_pts[i + 1]["compute_economics"]["total_reasoning_tokens"]

    # Verdict edge cases: PASS, WARN_REWARD_HACKING_SATURATION, WARN_GREEDY_BASELINE_ONLY, FAIL_UNVERIFIED_SEARCH_WASTE, FAIL_COST_OR_ACCURACY_FLOOR
    default_res = simulate_testtime_scaling(DEFAULT_CONFIG)
    assert default_res["verdict"]["status"] == "PASS"
    assert default_res["verdict"]["pass_all"] is True

    weak_hack = simulate_testtime_scaling(
        {"strategy_id": "best_of_n_orm", "verifier_tier": "weak_orm_7b", "samples_n": 64}
    )
    assert weak_hack["verdict"]["status"] == "WARN"
    assert weak_hack["verdict"]["code"] == "WARN_REWARD_HACKING_SATURATION"

    greedy_res = simulate_testtime_scaling({"strategy_id": "greedy_single_pass"})
    assert greedy_res["verdict"]["status"] == "WARN"
    assert greedy_res["verdict"]["code"] == "WARN_GREEDY_BASELINE_ONLY"
    assert greedy_res["accuracy_metrics"]["accuracy_gain_over_greedy_pp"] == 0.0

    unverified_bon = simulate_testtime_scaling(
        {"strategy_id": "best_of_n_orm", "verifier_tier": "no_verifier", "samples_n": 16}
    )
    assert unverified_bon["verdict"]["status"] == "FAIL"
    assert unverified_bon["verdict"]["code"] == "FAIL_UNVERIFIED_SEARCH_WASTE"
    assert unverified_bon["verdict"]["pass_all"] is False

    cost_blowup = simulate_testtime_scaling(
        {
            "strategy_id": "best_of_n_orm",
            "benchmark_id": "swe_repo_patch",
            "verifier_tier": "calibrated_prm_32b",
            "thinking_budget_tokens": 32768,
            "samples_n": 64,
            "base_pass1_pct": 10.0,
            "cost_per_1m_tokens_usd": 15.0,
        }
    )
    assert cost_blowup["verdict"]["status"] == "FAIL"
    assert cost_blowup["verdict"]["code"] == "FAIL_COST_OR_ACCURACY_FLOOR"
    assert cost_blowup["verdict"]["pass_all"] is False


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_testtime_scaling("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_testtime_scaling({"unknown_param": 1})

    with pytest.raises(KeyError):
        simulate_testtime_scaling({"strategy_id": "beam_magic_99"})

    with pytest.raises(KeyError):
        simulate_testtime_scaling({"benchmark_id": "mmlu_easy"})

    with pytest.raises(KeyError):
        simulate_testtime_scaling({"verifier_tier": "magic_oracle"})

    for bad_range_cfg in (
        {"thinking_budget_tokens": 256},
        {"thinking_budget_tokens": 65536},
        {"samples_n": 0},
        {"samples_n": 65},
        {"base_pass1_pct": 4.9},
        {"base_pass1_pct": 75.1},
        {"base_pass1_pct": math.nan},
        {"cost_per_1m_tokens_usd": 0.4},
        {"cost_per_1m_tokens_usd": 15.1},
        {"cost_per_1m_tokens_usd": math.inf},
    ):
        with pytest.raises(ValueError):
            simulate_testtime_scaling(bad_range_cfg)

    for bad_type_cfg in (
        {"thinking_budget_tokens": True},
        {"thinking_budget_tokens": 4096.5},
        {"samples_n": False},
        {"samples_n": "16"},
        {"base_pass1_pct": True},
        {"base_pass1_pct": "32.0"},
        {"cost_per_1m_tokens_usd": False},
        {"cost_per_1m_tokens_usd": "3.0"},
    ):
        with pytest.raises(TypeError):
            simulate_testtime_scaling(bad_type_cfg)


def test_receipt_signing_determinism_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "testtime_scaling_receipt.json"
    assert cli_main(["--write", "--out", str(out_file)]) == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["strategies_total"] == 5
    assert receipt["benchmarks_total"] == 4
    assert receipt["verifiers_total"] == 4
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free SHA-256 signature
    out_file_2 = tmp_path / "testtime_scaling_receipt_2.json"
    assert cli_main(["--write", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["signature"] == receipt["signature"]

    # CLI --verify passes on valid file and on committed repo receipt
    assert cli_main(["--verify", str(out_file)]) == 0
    assert cli_main(["--verify"]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["strategies_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert cli_main(["--verify", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert cli_main(["--verify", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert cli_main(["--verify", str(bad_json)]) == 1

    # --json and --list output valid JSON
    capsys.readouterr()
    assert cli_main(["--json"]) == 0
    sim_out = json.loads(capsys.readouterr().out)
    assert sim_out["strategy"]["id"] == DEFAULT_CONFIG["strategy_id"]

    assert cli_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["strategies"]) == 5
    assert len(listed["benchmarks"]) == 4
    assert len(listed["verifiers"]) == 4

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"a": 1, "b": "two"})
    assert verify_receipt(signed) is True
    assert verify_receipt({"signature": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["signature"] == receipt["signature"]


def test_render_testtime_scaling_page_html_svg_zero_cliche_and_zero_external_assets():
    receipt = run_testtime_scaling_suite(write_receipt=False)

    nav_fn = lambda active="": f'<nav data-active="{active}">Nav</nav>'
    footer_fn = lambda: "<footer>Footer</footer>"
    rendered = render_testtime_scaling_page(nav_fn, footer_fn, receipt=receipt)
    shelled = build_testtime_scaling_html(page_shell, receipt=receipt)

    for html_out in (rendered, shelled):
        assert 'fetch("runtime-mode.json")' in html_out
        assert "assets/runtime-mode.json" not in html_out
        assert "/api/testtime-scaling/simulate" in html_out
        assert "Everyday Mental Model" in html_out
        assert "5-Rung Why-Ladder" in html_out
        for rung_n in range(1, 6):
            assert f"Rung {rung_n}" in html_out
        assert 'id="tt-svg-scaling"' in html_out
        assert 'id="tt-svg-pareto"' in html_out
        assert html_out.count('<svg class="sd-svg"') >= 2
        assert "kit/tokens.css" in html_out
        assert "var(--on-rust)" in html_out
        assert receipt["signature"] in html_out

        # Ensure server-rendered chart SVGs contain zero hardcoded hex colors (only var(--...) tokens)
        html_no_script = re.sub(r"<script\b[\s\S]*?</script>", "", html_out)
        chart_svgs = re.findall(r'<svg class="sd-svg"[\s\S]*?</svg>', html_no_script)
        assert len(chart_svgs) == 2
        for svg in chart_svgs:
            assert not re.search(r"#[0-9a-fA-F]{3,8}\b", svg), f"Found hardcoded hex color in SVG: {svg[:120]}"
            assert "var(--" in svg

        for strat in STRATEGY_CATALOG.values():
            assert strat["name"] in html_out

        inspector = _HtmlInspector()
        inspector.feed(html_out)
        visible_text = " ".join(inspector.text_chunks).lower()
        for cliche in BANNED_CLICHES:
            assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
                f"Found banned cliche '{cliche}' in testtime scaling lab HTML"
            )
        for tag, ref in inspector.refs:
            if tag in ("link", "script", "img"):
                assert not ref.startswith(("http://", "https://")), (
                    f"Found external CDN asset <{tag}> {ref}"
                )


def test_python_and_js_testtime_scaling_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = render_testtime_scaling_page(lambda: "<nav/>", lambda: "<footer/>")
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateTestTimeScalingStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateTestTimeScalingStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        DEFAULT_CONFIG,
        {"strategy_id": "greedy_single_pass", "benchmark_id": "math_olympiad_aime", "verifier_tier": "no_verifier", "thinking_budget_tokens": 2048, "samples_n": 1, "base_pass1_pct": 30.0, "cost_per_1m_tokens_usd": 3.0},
        {"strategy_id": "best_of_n_orm", "benchmark_id": "math_olympiad_aime", "verifier_tier": "weak_orm_7b", "thinking_budget_tokens": 4096, "samples_n": 64, "base_pass1_pct": 32.0, "cost_per_1m_tokens_usd": 3.0},
        {"strategy_id": "best_of_n_orm", "benchmark_id": "swe_repo_patch", "verifier_tier": "executable_unit_test_oracle", "thinking_budget_tokens": 4096, "samples_n": 16, "base_pass1_pct": 28.0, "cost_per_1m_tokens_usd": 5.0},
        {"strategy_id": "best_of_n_orm", "benchmark_id": "arc_grid_synthesis", "verifier_tier": "no_verifier", "thinking_budget_tokens": 1024, "samples_n": 8, "base_pass1_pct": 25.0, "cost_per_1m_tokens_usd": 2.0},
        {"strategy_id": "majority_vote_sc", "benchmark_id": "math_olympiad_aime", "verifier_tier": "no_verifier", "thinking_budget_tokens": 4096, "samples_n": 32, "base_pass1_pct": 35.0, "cost_per_1m_tokens_usd": 1.5},
        {"strategy_id": "majority_vote_sc", "benchmark_id": "swe_repo_patch", "verifier_tier": "calibrated_prm_32b", "thinking_budget_tokens": 8192, "samples_n": 16, "base_pass1_pct": 40.0, "cost_per_1m_tokens_usd": 4.0},
        {"strategy_id": "prm_beam_tree_search", "benchmark_id": "formal_proof_lean", "verifier_tier": "executable_unit_test_oracle", "thinking_budget_tokens": 8192, "samples_n": 32, "base_pass1_pct": 22.0, "cost_per_1m_tokens_usd": 3.0},
        {"strategy_id": "adaptive_budget_forcing_r1", "benchmark_id": "math_olympiad_aime", "verifier_tier": "calibrated_prm_32b", "thinking_budget_tokens": 16384, "samples_n": 8, "base_pass1_pct": 32.0, "cost_per_1m_tokens_usd": 3.0},
        {"strategy_id": "adaptive_budget_forcing_r1", "benchmark_id": "arc_grid_synthesis", "verifier_tier": "no_verifier", "thinking_budget_tokens": 32768, "samples_n": 16, "base_pass1_pct": 18.0, "cost_per_1m_tokens_usd": 10.0},
    ]

    harness = (
        f"const STRATEGY_CATALOG = {json.dumps(STRATEGY_CATALOG)};\n"
        f"const BENCHMARK_CATALOG = {json.dumps(BENCHMARK_CATALOG)};\n"
        f"const VERIFIER_CATALOG = {json.dumps(VERIFIER_CATALOG)};\n"
        f"const STRATEGY_ORDER = {json.dumps(list(STRATEGY_ORDER))};\n"
        f"const BENCHMARK_ORDER = {json.dumps(list(BENCHMARK_ORDER))};\n"
        f"const VERIFIER_ORDER = {json.dumps(list(VERIFIER_ORDER))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        "const DECODE_TOK_PER_SEC = 85.0;\n"
        "const PREFILL_TOK_PER_SEC = 4000.0;\n"
        "const BATCH_PARALLELISM = 8.0;\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateTestTimeScalingStatic(c));\n"
        "console.log(JSON.stringify(out));\n"
    )

    proc = subprocess.run(
        [node_bin, "-e", harness],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    js_results = json.loads(proc.stdout)
    assert len(js_results) == len(test_cases)

    for cfg, js_res in zip(test_cases, js_results):
        py_res = simulate_testtime_scaling(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["verdict"]["status"] == py_res["verdict"]["status"]
        assert js_res["verdict"]["code"] == py_res["verdict"]["code"]
        assert js_res["verdict"]["pass_all"] == py_res["verdict"]["pass_all"]
        assert (
            js_res["compute_economics"]["iso_flop_small_beats_10x"]
            == py_res["compute_economics"]["iso_flop_small_beats_10x"]
        )

        for section in ("accuracy_metrics", "compute_economics"):
            for k, py_val in py_res[section].items():
                js_val = js_res[section][k]
                if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    tol = 1.0 if k == "total_reasoning_tokens" else 0.02
                    assert abs(js_val - py_val) <= tol, (
                        f"Drift in {section}.{k} for {cfg}: py={py_val} vs js={js_val}"
                    )

        assert len(js_res["strategy_comparison"]) == len(py_res["strategy_comparison"]) == 5
        assert len(js_res["verifier_comparison"]) == len(py_res["verifier_comparison"]) == 4
        assert set(js_res["sample_curves"].keys()) == set(py_res["sample_curves"].keys()) == set(STRATEGY_ORDER)
        assert set(js_res["reference_curves"].keys()) == {"weak_orm_7b_bon", "executable_oracle_bon"}
