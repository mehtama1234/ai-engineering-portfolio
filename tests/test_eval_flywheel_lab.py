"""Unit, invariant, edge-case, CLI, HTML/SVG hygiene, and Node.js Python<->JS parity tests for Track 3 (Continuous Eval Flywheel, LLM-as-Judge Calibration & Shadow-Traffic A/B Lab)."""
from __future__ import annotations

import json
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
from eval_flywheel_page import build_eval_flywheel_html, render_eval_flywheel_page

from ai_jobs.eval_flywheel_lab import (
    BIAS_CATALOG,
    BIAS_ORDER,
    DEFAULT_CONFIG,
    PIPELINE_CATALOG,
    PIPELINE_ORDER,
    RECEIPT_PATH,
    SCHEMA_VERSION,
    SUITE_NAME,
    SURFACE_CATALOG,
    SURFACE_ORDER,
    list_eval_flywheel_catalog,
    load_or_run_receipt,
    run_eval_flywheel_suite,
    sign_receipt,
    simulate_eval_flywheel,
    verify_receipt,
)
from ai_jobs.eval_flywheel_lab import (
    main as eval_flywheel_main,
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


def test_list_eval_flywheel_catalog_returns_deep_copies():
    listed = list_eval_flywheel_catalog()
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "eval-flywheel-judge-ab-lab"
    assert RECEIPT_PATH.name == "eval_flywheel_receipt.json"

    assert set(listed["pipelines"].keys()) == {
        "vibe_check_manual",
        "single_llm_judge",
        "calibrated_pairwise_panel",
        "golden_rubric_plus_verifiers",
        "shadow_ab_sprt_autostop",
    }
    assert set(listed["surfaces"].keys()) == {
        "code_copilot_pr",
        "support_rag_resolution",
        "clinical_triage_summary",
        "sql_bi_analyst",
    }
    assert set(listed["bias_scenarios"].keys()) == {
        "clean_baseline",
        "verbosity_position_bias",
        "model_self_preference",
        "silent_prompt_regression",
    }
    assert listed["pipeline_order"] == list(PIPELINE_ORDER)
    assert listed["surface_order"] == list(SURFACE_ORDER)
    assert listed["bias_order"] == list(BIAS_ORDER)

    # Mutating returned copies must not mutate module constants
    listed["pipelines"]["calibrated_pairwise_panel"]["base_kappa"] = 0.01
    listed["surfaces"]["code_copilot_pr"]["baseline_pass_rate"] = 0.01
    listed["bias_scenarios"]["verbosity_position_bias"]["raw_bias_pp"] = 99.0
    listed["default_config"]["sample_size_n"] = 100
    assert PIPELINE_CATALOG["calibrated_pairwise_panel"]["base_kappa"] == 0.76
    assert SURFACE_CATALOG["code_copilot_pr"]["baseline_pass_rate"] == 0.72
    assert BIAS_CATALOG["verbosity_position_bias"]["raw_bias_pp"] == 9.5
    assert DEFAULT_CONFIG["sample_size_n"] == 1500


def test_all_pipelines_surfaces_and_biases_simulate_cleanly():
    valid_verdicts = {"SHIP_READY", "UNDERPOWERED", "BIASED"}
    for pid in PIPELINE_ORDER:
        for sid in SURFACE_ORDER:
            res = simulate_eval_flywheel({"pipeline_id": pid, "surface_id": sid})
            assert res["pipeline"]["id"] == pid
            assert res["surface"]["id"] == sid
            assert 0.0 <= res["calibration"]["cohens_kappa"] <= 1.0
            assert 0.0 <= res["power_stats"]["statistical_power_pct"] <= 100.0
            assert res["risk"]["regression_escape_rate_pct"] > 0.0
            assert res["operations"]["eval_cost_usd"] > 0.0
            assert res["operations"]["time_to_verdict_hours"] > 0.0
            assert res["verdict"]["code"] in valid_verdicts
            assert len(res["pipeline_comparison"]) == 5
            assert len(res["surface_comparison"]) == 4
            assert len(res["bias_comparison"]) == 4
            assert set(res["power_curves"].keys()) == {"1.0", "2.0", "3.0", "4.0"}
            assert res["mode"] == "live_python_simulator"

    for sid in SURFACE_ORDER:
        for bid in BIAS_ORDER:
            res = simulate_eval_flywheel({"surface_id": sid, "bias_scenario": bid})
            assert res["surface"]["id"] == sid
            assert res["bias"]["id"] == bid
            assert res["calibration"]["judge_bias_distortion_pp"] >= 0.0
            assert res["verdict"]["code"] in valid_verdicts


def test_all_eight_eval_flywheel_invariants():
    receipt = run_eval_flywheel_suite(write_receipt=False)
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])

    # Direct statistical power monotonicity in N and MDE
    pw_n = [
        simulate_eval_flywheel({"sample_size_n": nv, "min_detectable_effect_pct": 2.0})["power_stats"]["statistical_power_pct"]
        for nv in (200, 600, 1500, 3500)
    ]
    assert pw_n[0] < pw_n[1] < pw_n[2] < pw_n[3]

    pw_mde = [
        simulate_eval_flywheel({"sample_size_n": 1000, "min_detectable_effect_pct": mv})["power_stats"]["statistical_power_pct"]
        for mv in (0.8, 1.5, 2.5, 4.0)
    ]
    assert pw_mde[0] < pw_mde[1] < pw_mde[2] < pw_mde[3]

    # Bias mitigation: calibrated pairwise panel + golden rubric beat single LLM judge
    for bias_id in ("verbosity_position_bias", "model_self_preference"):
        single = simulate_eval_flywheel({"pipeline_id": "single_llm_judge", "bias_scenario": bias_id})
        panel = simulate_eval_flywheel({"pipeline_id": "calibrated_pairwise_panel", "bias_scenario": bias_id})
        rubric = simulate_eval_flywheel({"pipeline_id": "golden_rubric_plus_verifiers", "bias_scenario": bias_id})
        assert (
            rubric["calibration"]["judge_bias_distortion_pp"]
            < panel["calibration"]["judge_bias_distortion_pp"]
            < single["calibration"]["judge_bias_distortion_pp"]
        )
        assert single["verdict"]["code"] == "BIASED"

    # Human gold anchor monotonically raises Cohen's kappa and lowers bias distortion
    anchors = [0.0, 5.0, 15.0, 25.0]
    kappas = [
        simulate_eval_flywheel({"human_gold_anchor_pct": a})["calibration"]["cohens_kappa"]
        for a in anchors
    ]
    biases = [
        simulate_eval_flywheel({"human_gold_anchor_pct": a})["calibration"]["judge_bias_distortion_pp"]
        for a in anchors
    ]
    assert kappas[0] < kappas[1] < kappas[2] < kappas[3]
    assert biases[0] > biases[1] > biases[2] > biases[3]

    # SPRT shadow A/B vs manual vibe check
    sprt = simulate_eval_flywheel({"pipeline_id": "shadow_ab_sprt_autostop", "bias_scenario": "silent_prompt_regression"})
    vibe = simulate_eval_flywheel({"pipeline_id": "vibe_check_manual", "bias_scenario": "silent_prompt_regression"})
    assert sprt["operations"]["time_to_verdict_hours"] < vibe["operations"]["time_to_verdict_hours"]
    assert sprt["risk"]["regression_escape_rate_pct"] < vibe["risk"]["regression_escape_rate_pct"]


def test_edge_cases_bounds_and_all_three_verdicts():
    # Boundary values
    lo = simulate_eval_flywheel(
        {
            "pipeline_id": "calibrated_pairwise_panel",
            "surface_id": "clinical_triage_summary",
            "bias_scenario": "clean_baseline",
            "sample_size_n": 100,
            "min_detectable_effect_pct": 0.5,
            "human_gold_anchor_pct": 0.0,
            "significance_alpha": 0.01,
        }
    )
    hi = simulate_eval_flywheel(
        {
            "pipeline_id": "golden_rubric_plus_verifiers",
            "surface_id": "sql_bi_analyst",
            "bias_scenario": "clean_baseline",
            "sample_size_n": 5000,
            "min_detectable_effect_pct": 5.0,
            "human_gold_anchor_pct": 25.0,
            "significance_alpha": 0.10,
        }
    )
    assert hi["power_stats"]["statistical_power_pct"] > lo["power_stats"]["statistical_power_pct"]
    assert hi["calibration"]["cohens_kappa"] > lo["calibration"]["cohens_kappa"]
    assert lo["verdict"]["code"] == "UNDERPOWERED"
    assert hi["verdict"]["code"] == "SHIP_READY"

    biased = simulate_eval_flywheel(
        {
            "pipeline_id": "single_llm_judge",
            "surface_id": "support_rag_resolution",
            "bias_scenario": "model_self_preference",
            "sample_size_n": 3000,
            "min_detectable_effect_pct": 4.0,
            "human_gold_anchor_pct": 0.0,
        }
    )
    assert biased["verdict"]["code"] == "BIASED"
    assert biased["verdict"]["pass_all"] is False


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_eval_flywheel("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_eval_flywheel({"unknown_param": 1})

    with pytest.raises(KeyError):
        simulate_eval_flywheel({"pipeline_id": "unknown_pipe"})

    with pytest.raises(KeyError):
        simulate_eval_flywheel({"surface_id": "unknown_surface"})

    with pytest.raises(KeyError):
        simulate_eval_flywheel({"bias_scenario": "unknown_bias"})

    for bad_num in (float("nan"), float("inf"), float("-inf"), 10**400):
        with pytest.raises(ValueError):
            simulate_eval_flywheel({"min_detectable_effect_pct": bad_num})

    for bad_range_cfg in (
        {"sample_size_n": 99},
        {"sample_size_n": 5001},
        {"min_detectable_effect_pct": 0.4},
        {"min_detectable_effect_pct": 5.1},
        {"human_gold_anchor_pct": -0.5},
        {"human_gold_anchor_pct": 25.5},
        {"significance_alpha": 0.005},
        {"significance_alpha": 0.15},
    ):
        with pytest.raises(ValueError):
            simulate_eval_flywheel(bad_range_cfg)

    for bad_type_cfg in (
        {"sample_size_n": True},
        {"sample_size_n": 1500.5},
        {"min_detectable_effect_pct": False},
        {"human_gold_anchor_pct": "10.0"},
        {"significance_alpha": True},
    ):
        with pytest.raises(TypeError):
            simulate_eval_flywheel(bad_type_cfg)


def test_receipt_signing_determinism_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "eval_flywheel_receipt.json"
    assert eval_flywheel_main(["--write", "--out", str(out_file)]) == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["pipelines_total"] == 5
    assert receipt["surfaces_total"] == 4
    assert receipt["bias_scenarios_total"] == 4
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free SHA-256 signature
    out_file_2 = tmp_path / "eval_flywheel_receipt_2.json"
    assert eval_flywheel_main(["--write", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["signature"] == receipt["signature"]

    # CLI --verify passes on valid file and on committed repo receipt
    assert eval_flywheel_main(["--verify", str(out_file)]) == 0
    assert eval_flywheel_main(["--verify"]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["pipelines_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert eval_flywheel_main(["--verify", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert eval_flywheel_main(["--verify", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert eval_flywheel_main(["--verify", str(bad_json)]) == 1

    # --json and --list output valid JSON
    capsys.readouterr()
    assert eval_flywheel_main(["--json"]) == 0
    sim_out = json.loads(capsys.readouterr().out)
    assert sim_out["pipeline"]["id"] == DEFAULT_CONFIG["pipeline_id"]

    assert eval_flywheel_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["pipelines"]) == 5

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"a": 1, "b": "two"})
    assert verify_receipt(signed) is True
    assert verify_receipt({"signature": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["signature"] == receipt["signature"]


def test_render_eval_flywheel_page_html_svg_zero_cliche_and_zero_external_assets():
    receipt = run_eval_flywheel_suite(write_receipt=False)

    nav_fn = lambda active="": f'<nav data-active="{active}">Nav</nav>'
    footer_fn = lambda: "<footer>Footer</footer>"
    rendered = render_eval_flywheel_page(nav_fn, footer_fn, receipt=receipt)
    shelled = build_eval_flywheel_html(page_shell, receipt=receipt)

    for html_out in (rendered, shelled):
        assert 'fetch("runtime-mode.json")' in html_out
        assert "assets/runtime-mode.json" not in html_out
        assert "/api/eval-flywheel/simulate" in html_out
        assert "Everyday Mental Model" in html_out
        assert "5-Rung Why-Ladder" in html_out
        for rung_n in range(1, 6):
            assert f"Rung {rung_n}" in html_out
        assert 'id="ef-svg-power"' in html_out
        assert 'id="ef-svg-kappa-escape"' in html_out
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

        for pipe in PIPELINE_CATALOG.values():
            assert pipe["name"] in html_out

        inspector = _HtmlInspector()
        inspector.feed(html_out)
        visible_text = " ".join(inspector.text_chunks).lower()
        for cliche in BANNED_CLICHES:
            assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
                f"Found banned cliche '{cliche}' in eval flywheel lab HTML"
            )
        for tag, ref in inspector.refs:
            if tag in ("link", "script", "img"):
                assert not ref.startswith(("http://", "https://")), (
                    f"Found external CDN asset <{tag}> {ref}"
                )


def test_python_and_js_eval_flywheel_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = render_eval_flywheel_page(lambda: "<nav/>", lambda: "<footer/>")
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateEvalFlywheelStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateEvalFlywheelStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        DEFAULT_CONFIG,
        {"pipeline_id": "vibe_check_manual", "surface_id": "support_rag_resolution", "bias_scenario": "silent_prompt_regression", "sample_size_n": 1200, "min_detectable_effect_pct": 2.5, "human_gold_anchor_pct": 5.0, "significance_alpha": 0.05},
        {"pipeline_id": "single_llm_judge", "surface_id": "code_copilot_pr", "bias_scenario": "model_self_preference", "sample_size_n": 1500, "min_detectable_effect_pct": 2.5, "human_gold_anchor_pct": 5.0, "significance_alpha": 0.05},
        {"pipeline_id": "calibrated_pairwise_panel", "surface_id": "clinical_triage_summary", "bias_scenario": "clean_baseline", "sample_size_n": 250, "min_detectable_effect_pct": 2.0, "human_gold_anchor_pct": 15.0, "significance_alpha": 0.05},
        {"pipeline_id": "golden_rubric_plus_verifiers", "surface_id": "sql_bi_analyst", "bias_scenario": "verbosity_position_bias", "sample_size_n": 1200, "min_detectable_effect_pct": 2.5, "human_gold_anchor_pct": 10.0, "significance_alpha": 0.05},
        {"pipeline_id": "shadow_ab_sprt_autostop", "surface_id": "support_rag_resolution", "bias_scenario": "silent_prompt_regression", "sample_size_n": 1800, "min_detectable_effect_pct": 2.5, "human_gold_anchor_pct": 12.0, "significance_alpha": 0.05},
        {"pipeline_id": "calibrated_pairwise_panel", "surface_id": "code_copilot_pr", "bias_scenario": "clean_baseline", "sample_size_n": 100, "min_detectable_effect_pct": 0.5, "human_gold_anchor_pct": 0.0, "significance_alpha": 0.01},
        {"pipeline_id": "golden_rubric_plus_verifiers", "surface_id": "clinical_triage_summary", "bias_scenario": "model_self_preference", "sample_size_n": 5000, "min_detectable_effect_pct": 5.0, "human_gold_anchor_pct": 25.0, "significance_alpha": 0.10},
        {"pipeline_id": "shadow_ab_sprt_autostop", "surface_id": "sql_bi_analyst", "bias_scenario": "verbosity_position_bias", "sample_size_n": 2200, "min_detectable_effect_pct": 1.8, "human_gold_anchor_pct": 8.0, "significance_alpha": 0.02},
    ]

    harness = (
        f"const PIPELINE_CATALOG = {json.dumps(PIPELINE_CATALOG)};\n"
        f"const SURFACE_CATALOG = {json.dumps(SURFACE_CATALOG)};\n"
        f"const BIAS_CATALOG = {json.dumps(BIAS_CATALOG)};\n"
        f"const PIPELINE_ORDER = {json.dumps(list(PIPELINE_ORDER))};\n"
        f"const SURFACE_ORDER = {json.dumps(list(SURFACE_ORDER))};\n"
        f"const BIAS_ORDER = {json.dumps(list(BIAS_ORDER))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateEvalFlywheelStatic(c));\n"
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
        py_res = simulate_eval_flywheel(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["verdict"]["code"] == py_res["verdict"]["code"]
        assert js_res["verdict"]["pass_all"] == py_res["verdict"]["pass_all"]
        assert js_res["calibration"]["uses_sprt"] == py_res["calibration"]["uses_sprt"]

        for section in ("calibration", "power_stats", "risk", "operations"):
            for k, py_val in py_res[section].items():
                js_val = js_res[section][k]
                if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    assert abs(js_val - py_val) <= 0.02, (
                        f"Drift in {section}.{k} for {cfg}: py={py_val} vs js={js_val}"
                    )

        assert len(js_res["pipeline_comparison"]) == len(py_res["pipeline_comparison"]) == 5
        assert len(js_res["surface_comparison"]) == len(py_res["surface_comparison"]) == 4
        assert len(js_res["bias_comparison"]) == len(py_res["bias_comparison"]) == 4
        assert set(js_res["power_curves"].keys()) == set(py_res["power_curves"].keys())
