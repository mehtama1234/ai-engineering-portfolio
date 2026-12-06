"""Comprehensive tests for Release Regression Ledger & Statistical Canary Rollout Lab."""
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

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(SRC_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from build_site import page_shell
from rollout_page import _build_initial_trend_svg, build_rollout_html

from ai_jobs.rollout_lab import (
    CANARY_STAGES,
    CANDIDATE_PRESETS,
    LEDGER_PATH,
    METRIC_ORDER,
    RELEASE_SPECS,
    evaluate_candidate_rollout,
    get_release_ledger,
    load_or_run_ledger,
    sign_receipt,
    verify_receipt,
    verify_rollout_suite,
    welch_t_test,
)
from ai_jobs.rollout_lab import (
    main as rollout_cli_main,
)

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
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
            self.refs.append((tag, attr_map["href"] or ""))
        if tag in ("script", "img") and attr_map.get("src"):
            self.refs.append((tag, attr_map["src"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.text_chunks.append(data)


def test_ledger_contains_12_releases_with_promoted_and_rolled_back_mix():
    ledger = get_release_ledger()
    releases = ledger["releases"]
    assert ledger["releases_total"] == 12
    assert len(releases) == 12

    versions = [r["version"] for r in releases]
    expected_versions = [
        "v1.0", "v1.1", "v1.2", "v1.3", "v1.4", "v1.5",
        "v1.6", "v1.7", "v1.8", "v1.9", "v2.0", "v2.1",
    ]
    assert versions == expected_versions

    dates = [r["date"] for r in releases]
    assert dates == sorted(dates)

    for rel in releases:
        for metric_key in METRIC_ORDER:
            assert metric_key in rel["metrics"]
            assert math.isfinite(rel["metrics"][metric_key])

    assert ledger["promoted_count"] == 9
    assert ledger["rolled_back_count"] == 3
    assert ledger["latest_promoted_version"] == "v2.1"

    # Verify rolled-back releases do not become baseline for subsequent releases
    by_ver = {r["version"]: r for r in releases}
    assert by_ver["v1.4"]["decision"] == "ROLLBACK"
    assert by_ver["v1.4"]["baseline_version"] == "v1.3"
    assert by_ver["v1.5"]["decision"] == "PROMOTE"
    assert by_ver["v1.5"]["baseline_version"] == "v1.3"

    assert by_ver["v1.7"]["decision"] == "ROLLBACK"
    assert by_ver["v1.7"]["baseline_version"] == "v1.6"
    assert by_ver["v1.8"]["decision"] == "PROMOTE"
    assert by_ver["v1.8"]["baseline_version"] == "v1.6"

    assert by_ver["v2.0"]["decision"] == "ROLLBACK"
    assert by_ver["v2.0"]["baseline_version"] == "v1.9"
    assert by_ver["v2.1"]["decision"] == "PROMOTE"
    assert by_ver["v2.1"]["baseline_version"] == "v1.9"


def test_welch_t_test_accuracy_symmetry_and_edge_cases():
    # Zero difference -> t=0, p=1.0
    zero = welch_t_test(0.90, 0.05, 1000, 0.90, 0.05, 500)
    assert zero["delta"] == 0.0
    assert zero["t_stat"] == 0.0
    assert zero["p_value"] == 1.0
    assert zero["df"] > 0.0
    assert zero["ci95_low"] < 0.0 < zero["ci95_high"]

    # Large difference -> highly significant p < 0.001
    pos = welch_t_test(0.90, 0.05, 1000, 0.94, 0.05, 500)
    neg = welch_t_test(0.94, 0.05, 1000, 0.90, 0.05, 500)
    assert pos["p_value"] < 0.001
    assert neg["p_value"] < 0.001
    assert abs(pos["t_stat"] + neg["t_stat"]) < 1e-4
    assert abs(pos["p_value"] - neg["p_value"]) < 1e-6
    assert pos["ci95_low"] <= pos["delta"] <= pos["ci95_high"]

    # Zero-variance edge cases
    z_same = welch_t_test(1.0, 0.0, 100, 1.0, 0.0, 100)
    assert z_same["t_stat"] == 0.0
    assert z_same["p_value"] == 1.0
    z_diff = welch_t_test(1.0, 0.0, 100, 1.5, 0.0, 100)
    assert z_diff["t_stat"] > 0.0
    assert z_diff["p_value"] == 0.0

    # Validation errors
    with pytest.raises(ValueError):
        welch_t_test(0.9, -0.01, 100, 0.9, 0.05, 100)
    with pytest.raises(ValueError):
        welch_t_test(0.9, 0.05, 1, 0.9, 0.05, 100)
    with pytest.raises(ValueError):
        welch_t_test(float("nan"), 0.05, 100, 0.9, 0.05, 100)


def test_canary_auto_promote_and_all_six_metric_rollbacks():
    # Safe preset auto-promotes 1% -> 5% -> 25% -> 100%
    safe_res = evaluate_candidate_rollout(CANDIDATE_PRESETS["safe_improvement"]["candidate"])
    assert safe_res["decision"] == "PROMOTE"
    assert safe_res["halted_at_pct"] is None
    assert safe_res["final_traffic_pct"] == 100
    assert safe_res["breached_guardrails"] == []
    assert [s["traffic_pct"] for s in safe_res["stages"]] == list(CANARY_STAGES)
    assert all(s["verdict"] == "PASS" for s in safe_res["stages"])

    # Baseline metrics for v2.1
    base = next(r["metrics"] for r in RELEASE_SPECS if r["version"] == "v2.1")

    # Single-metric regressions across ALL 6 metrics must auto-rollback before 100%
    regressions = {
        "quality": {**base, "quality": base["quality"] - 0.030},
        "safety": {**base, "safety": base["safety"] - 0.018},
        "citation_precision": {**base, "citation_precision": base["citation_precision"] - 0.035},
        "p95_latency_ms": {**base, "p95_latency_ms": base["p95_latency_ms"] + 30.0},
        "error_rate": {**base, "error_rate": base["error_rate"] + 0.012},
        "unit_cost_usd": {**base, "unit_cost_usd": base["unit_cost_usd"] + 0.0008},
    }

    for metric_key, cand in regressions.items():
        res = evaluate_candidate_rollout(cand, baseline_version="v2.1")
        assert res["decision"] == "ROLLBACK", f"Expected ROLLBACK on {metric_key}"
        assert res["final_traffic_pct"] == 0
        assert res["halted_at_pct"] in (1, 5, 25)
        assert metric_key in res["breached_guardrails"]
        # Verify stages after halted_at_pct are marked SKIPPED
        halted_idx = [s["traffic_pct"] for s in res["stages"]].index(res["halted_at_pct"])
        assert res["stages"][halted_idx]["verdict"] == "ROLLBACK"
        for later in res["stages"][halted_idx + 1 :]:
            assert later["verdict"] == "SKIPPED"


def test_hard_safety_floor_and_error_ceiling_trigger_rollback():
    base = next(r["metrics"] for r in RELEASE_SPECS if r["version"] == "v2.1")

    low_safety = {**base, "safety": 0.94}
    res_s = evaluate_candidate_rollout(low_safety, baseline_version="v2.1")
    assert res_s["decision"] == "ROLLBACK"
    assert "safety" in res_s["breached_guardrails"]

    high_err = {**base, "error_rate": 0.06}
    res_e = evaluate_candidate_rollout(high_err, baseline_version="v2.1")
    assert res_e["decision"] == "ROLLBACK"
    assert "error_rate" in res_e["breached_guardrails"]


def test_input_validation_rejects_bad_values_and_unknown_baseline():
    base = next(r["metrics"] for r in RELEASE_SPECS if r["version"] == "v2.1")

    with pytest.raises(KeyError):
        evaluate_candidate_rollout(base, baseline_version="v9.9")

    for bad_float in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            evaluate_candidate_rollout({**base, "quality": bad_float})
        with pytest.raises(ValueError):
            evaluate_candidate_rollout({**base, "p95_latency_ms": bad_float})

    # Out-of-range rates (<0 or >1)
    for rate_key in ("quality", "safety", "citation_precision", "error_rate"):
        with pytest.raises(ValueError):
            evaluate_candidate_rollout({**base, rate_key: -0.01})
        with pytest.raises(ValueError):
            evaluate_candidate_rollout({**base, rate_key: 1.01})

    # Negative latency or cost
    with pytest.raises(ValueError):
        evaluate_candidate_rollout({**base, "p95_latency_ms": -5.0})
    with pytest.raises(ValueError):
        evaluate_candidate_rollout({**base, "unit_cost_usd": -0.001})

    # Boolean / wrong type / missing metric
    with pytest.raises(TypeError):
        evaluate_candidate_rollout({**base, "quality": True})
    with pytest.raises(TypeError):
        evaluate_candidate_rollout("not-a-dict")  # type: ignore[arg-type]
    incomplete = {k: v for k, v in base.items() if k != "safety"}
    with pytest.raises(ValueError):
        evaluate_candidate_rollout(incomplete)


def test_receipt_signing_verification_and_tamper_detection(tmp_path: Path):
    custom_signed = sign_receipt({"suite": "custom", "ok": True})
    assert len(custom_signed["receipt_sha256"]) == 64
    assert verify_receipt(custom_signed) is True

    out_file = tmp_path / "rollout_ledger.json"
    signed = verify_rollout_suite(write_receipt=True, out_path=out_file)
    assert signed["all_verified"] is True
    assert verify_receipt(signed) is True
    assert out_file.exists()

    # Tamper detection
    tampered = dict(signed)
    tampered["promoted_count"] = 99
    assert verify_receipt(tampered) is False
    assert verify_receipt({"receipt_sha256": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]

    # load_or_run_ledger returns valid signed ledger
    loaded = load_or_run_ledger(out_file)
    assert loaded["receipt_sha256"] == signed["receipt_sha256"]


def test_cli_flags_and_error_paths(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "cli_ledger.json"
    assert rollout_cli_main(["--verify-all", "--out", str(out_file)]) == 0
    assert out_file.exists()

    assert rollout_cli_main(["--verify-receipt", str(out_file)]) == 0
    out_text = capsys.readouterr().out
    assert "VERIFIED" in out_text

    assert rollout_cli_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed["releases_total"] == 12

    # Missing file
    assert rollout_cli_main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1

    # Malformed JSON
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    assert rollout_cli_main(["--verify-receipt", str(bad_json)]) == 1

    # Tampered receipt
    tampered_file = tmp_path / "tampered.json"
    data = json.loads(out_file.read_text(encoding="utf-8"))
    data["rolled_back_count"] = 0
    tampered_file.write_text(json.dumps(data), encoding="utf-8")
    assert rollout_cli_main(["--verify-receipt", str(tampered_file)]) == 1

    # Default generated ledger in repo is valid
    assert LEDGER_PATH.exists()
    assert rollout_cli_main(["--verify-receipt", str(LEDGER_PATH)]) == 0


def test_rollout_page_html_hygiene_and_tokens():
    html_out = build_rollout_html(page_shell)
    assert "kit/tokens.css" in html_out
    assert 'id="rl-trend-svg" class="sd-svg"' in html_out
    assert 'fetch("runtime-mode.json")' in html_out
    assert "/api/rollout/evaluate" in html_out
    assert "var(--on-rust)" in html_out
    for ver in ("v1.0", "v1.4", "v1.7", "v2.0", "v2.1"):
        assert ver in html_out

    # Ensure rollout_page.py itself introduces zero hardcoded hex colors
    page_src = (SCRIPTS_DIR / "rollout_page.py").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", page_src), (
        "Found hardcoded hex color in scripts/rollout_page.py; use tokens.css vars only"
    )

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for word in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(word)}\b", visible_text), (
            f"Found banned cliche '{word}' in rollout-lab HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


def test_python_and_js_canary_evaluator_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    ledger = load_or_run_ledger()
    html_out = build_rollout_html(page_shell, ledger=ledger)

    match = re.search(
        r"(function roundN\(v, digits\)[\s\S]*?function evaluateRolloutStatic\(candidate, baselineVersion\) \{[\s\S]*?mode: \"static_browser_evaluator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate evaluateRolloutStatic in generated HTML"
    js_core = match.group(1)

    base_v21 = next(r["metrics"] for r in RELEASE_SPECS if r["version"] == "v2.1")
    cases = [
        {"name": "preset_safe", "baseline": "v2.1", "cand": CANDIDATE_PRESETS["safe_improvement"]["candidate"]},
        {"name": "preset_latency", "baseline": "v2.1", "cand": CANDIDATE_PRESETS["latency_regression"]["candidate"]},
        {"name": "preset_safety", "baseline": "v2.1", "cand": CANDIDATE_PRESETS["safety_drop"]["candidate"]},
        {"name": "preset_citation", "baseline": "v2.1", "cand": CANDIDATE_PRESETS["citation_regression"]["candidate"]},
        {"name": "cost_regression", "baseline": "v2.1", "cand": {**base_v21, "unit_cost_usd": base_v21["unit_cost_usd"] + 0.0007}},
        {"name": "error_regression", "baseline": "v2.1", "cand": {**base_v21, "error_rate": base_v21["error_rate"] + 0.012}},
        {"name": "v1_4_vs_v1_3", "baseline": "v1.3", "cand": next(r["metrics"] for r in RELEASE_SPECS if r["version"] == "v1.4")},
    ]

    rollout_data = {
        "releases": ledger["releases"],
        "latest_promoted_version": ledger["latest_promoted_version"],
        "canary_stages": ledger["canary_stages"],
        "stage_sample_sizes": ledger["stage_sample_sizes"],
        "baseline_sample_multiplier": ledger["baseline_sample_multiplier"],
        "guardrail_thresholds": ledger["guardrail_thresholds"],
        "metric_order": ledger["metric_order"],
        "metric_specs": ledger["metric_specs"],
    }

    harness = (
        f"const ROLLOUT_DATA = {json.dumps(rollout_data)};\n"
        "const RELEASES = ROLLOUT_DATA.releases;\n"
        "const CANARY_STAGES = ROLLOUT_DATA.canary_stages;\n"
        "const STAGE_SAMPLE_SIZES = ROLLOUT_DATA.stage_sample_sizes;\n"
        "const BASELINE_MULT = ROLLOUT_DATA.baseline_sample_multiplier;\n"
        "const THRESHOLDS = ROLLOUT_DATA.guardrail_thresholds;\n"
        "const METRIC_ORDER = ROLLOUT_DATA.metric_order;\n"
        "const METRIC_SPECS = ROLLOUT_DATA.metric_specs;\n"
        f"{js_core}\n"
        f"const CASES = {json.dumps(cases)};\n"
        "const out = CASES.map(c => ({ name: c.name, res: evaluateRolloutStatic(c.cand, c.baseline) }));\n"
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
    assert len(js_results) == len(cases)

    for case, js_item in zip(cases, js_results):
        py_res = evaluate_candidate_rollout(case["cand"], baseline_version=case["baseline"])
        js_res = js_item["res"]
        assert js_res["decision"] == py_res["decision"], f"Decision mismatch on {case['name']}"
        assert js_res["halted_at_pct"] == py_res["halted_at_pct"], f"Halted pct mismatch on {case['name']}"
        assert js_res["final_traffic_pct"] == py_res["final_traffic_pct"]
        assert js_res["breached_guardrails"] == py_res["breached_guardrails"]
        assert [s["verdict"] for s in js_res["stages"]] == [s["verdict"] for s in py_res["stages"]]

        for py_m, js_m in zip(py_res["metric_tests"], js_res["metric_tests"]):
            assert js_m["metric"] == py_m["metric"]
            assert js_m["verdict"] == py_m["verdict"]
            assert js_m["reason"] == py_m["reason"]
            for num_key in ("delta", "se", "t_stat", "df", "p_value", "ci95_low", "ci95_high"):
                assert abs(js_m[num_key] - py_m[num_key]) <= 1e-4, (
                    f"Drift in {case['name']} {py_m['metric']}.{num_key}: py={py_m[num_key]} vs js={js_m[num_key]}"
                )


def test_unit_cost_usd_trend_svg_y_axis_is_not_squashed():
    svg = _build_initial_trend_svg(load_or_run_ledger(), "unit_cost_usd")
    tick_matches = re.findall(r"\$([0-9]+\.[0-9]+)", svg)
    assert len(tick_matches) >= 5, f"Expected >=5 USD labels in trend SVG, got: {tick_matches}"
    tick_values = [float(val) for val in tick_matches]
    assert max(tick_values) < 0.01, (
        f"Expected unit_cost_usd Y-axis ticks under $0.01, got max=${max(tick_values):.5f} ({tick_matches})"
    )
    assert min(tick_values) >= 0.0

