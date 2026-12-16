"""Unit, invariant, CLI, HTML/SVG hygiene, and Node.js Python<->JS parity tests for Track 2 (Multi-Region AI Routing Lab)."""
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
from multiregion_page import build_multiregion_html, render_multiregion_page

from ai_jobs.multiregion_lab import (
    DEFAULT_CONFIG,
    POLICY_CATALOG,
    POLICY_ORDER,
    RECEIPT_PATH,
    REGION_CATALOG,
    REGION_ORDER,
    RTT_MS,
    SCENARIO_CATALOG,
    SCENARIO_ORDER,
    SCHEMA_VERSION,
    SUITE_NAME,
    list_multiregion_catalog,
    load_or_run_receipt,
    main as multiregion_main,
    run_multiregion_suite,
    sign_receipt,
    simulate_multiregion,
    verify_receipt,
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


def test_list_multiregion_catalog_returns_deep_copies():
    listed = list_multiregion_catalog()
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "multi-region-active-active-ai-routing-lab"
    assert RECEIPT_PATH.name == "multiregion_receipt.json"

    assert set(listed["policies"].keys()) == {
        "nearest_geo",
        "round_robin_active",
        "prefix_cache_affinity",
        "latency_slo_hedged",
        "drf_tenant_fair_affinity",
    }
    assert set(listed["regions"].keys()) == {
        "us_east_va",
        "us_west_or",
        "eu_central_fra",
        "ap_northeast_tyo",
        "ap_south_mum",
    }
    assert set(listed["scenarios"].keys()) == {
        "steady_global",
        "us_east_brownout",
        "eu_sovereignty_lock",
        "whale_tenant_burst",
    }
    assert listed["policy_order"] == list(POLICY_ORDER)
    assert listed["region_order"] == list(REGION_ORDER)
    assert listed["scenario_order"] == list(SCENARIO_ORDER)

    # Mutating returned copies must not mutate module constants
    listed["policies"]["nearest_geo"]["prefix_locality_factor"] = 0.01
    listed["regions"]["us_east_va"]["capacity_rps"] = 1.0
    listed["scenarios"]["us_east_brownout"]["capacity_mults"]["us_east_va"] = 1.0
    listed["default_config"]["total_rps"] = 9999
    assert POLICY_CATALOG["nearest_geo"]["prefix_locality_factor"] == 0.52
    assert REGION_CATALOG["us_east_va"]["capacity_rps"] == 480.0
    assert SCENARIO_CATALOG["us_east_brownout"]["capacity_mults"]["us_east_va"] == 0.40
    assert DEFAULT_CONFIG["total_rps"] == 1200


def test_all_policies_and_scenarios_simulate_cleanly():
    for sid in SCENARIO_ORDER:
        for pid in POLICY_ORDER:
            res = simulate_multiregion({"policy_id": pid, "scenario_id": sid})
            assert res["policy"]["id"] == pid
            assert res["scenario"]["id"] == sid
            assert res["latency"]["p99_ttft_ms"] >= res["latency"]["p95_ttft_ms"] >= res["latency"]["p50_ttft_ms"] > 0.0
            assert 0.0 <= res["cache"]["prefix_cache_hit_rate_pct"] <= 95.0
            assert 0.0 < res["fairness"]["jains_fairness_index"] <= 1.0
            assert 0.0 <= res["sovereignty"]["eu_gdpr_compliance_pct"] <= 100.0
            assert res["capacity_cost"]["cost_per_1m_tokens_usd"] > 0.0
            assert res["verdict"]["code"] in {"PASS", "FAIL_GDPR", "FAIL_SHEDDING", "WARN_FAIRNESS", "WARN_SLO"}
            assert len(res["regions"]) == 5
            assert len(res["policy_comparison"]) == 5
            assert res["mode"] == "live_python_simulator"


def test_all_eight_multiregion_invariants_and_scenarios():
    receipt = run_multiregion_suite(write_receipt=False)
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])

    # Brownout scenario: DRF & hedged shift load away from US-East without EU GDPR violations
    b_drf = simulate_multiregion({"policy_id": "drf_tenant_fair_affinity", "scenario_id": "us_east_brownout"})
    b_geo = simulate_multiregion({"policy_id": "nearest_geo", "scenario_id": "us_east_brownout"})
    assert b_drf["capacity_cost"]["shed_429_rate_pct"] < b_geo["capacity_cost"]["shed_429_rate_pct"]
    assert b_drf["sovereignty"]["eu_gdpr_compliance_pct"] == 100.0
    assert b_drf["sovereignty"]["eu_gdpr_violations"] == 0
    us_east_drf = next(r for r in b_drf["regions"] if r["region_id"] == "us_east_va")
    assert us_east_drf["failover_out_rps"] > 0.0

    # EU sovereignty lock: Round-Robin fails GDPR; sovereign policies stay 100% compliant
    eu_rr = simulate_multiregion({"policy_id": "round_robin_active", "scenario_id": "eu_sovereignty_lock"})
    eu_aff = simulate_multiregion({"policy_id": "prefix_cache_affinity", "scenario_id": "eu_sovereignty_lock"})
    assert eu_rr["verdict"]["code"] == "FAIL_GDPR"
    assert eu_rr["sovereignty"]["eu_gdpr_violations"] > 0
    assert eu_aff["sovereignty"]["eu_gdpr_compliance_pct"] == 100.0
    assert eu_aff["sovereignty"]["eu_gdpr_violations"] == 0

    # Whale tenant burst: DRF preserves Jain's fairness index >= 0.95
    w_drf = simulate_multiregion(
        {"policy_id": "drf_tenant_fair_affinity", "scenario_id": "whale_tenant_burst", "whale_traffic_share": 0.60}
    )
    w_geo = simulate_multiregion(
        {"policy_id": "nearest_geo", "scenario_id": "whale_tenant_burst", "whale_traffic_share": 0.60}
    )
    assert w_drf["fairness"]["jains_fairness_index"] >= 0.95
    assert w_drf["fairness"]["jains_fairness_index"] > w_geo["fairness"]["jains_fairness_index"]


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_multiregion("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_multiregion({"unknown_param": 1})

    with pytest.raises(KeyError):
        simulate_multiregion({"policy_id": "random_policy"})

    with pytest.raises(KeyError):
        simulate_multiregion({"scenario_id": "meteor_strike"})

    for bad_num in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            simulate_multiregion({"total_rps": bad_num})
        with pytest.raises(ValueError):
            simulate_multiregion({"shared_prefix_ratio": bad_num})

    # Overflow protection
    with pytest.raises(ValueError):
        simulate_multiregion({"total_rps": 10**400})

    for bad_range in (
        {"total_rps": 10},
        {"total_rps": 5000},
        {"shared_prefix_ratio": -0.05},
        {"shared_prefix_ratio": 0.99},
        {"whale_traffic_share": 0.01},
        {"whale_traffic_share": 0.95},
        {"ttft_slo_ms": 100},
        {"ttft_slo_ms": 2000},
        {"failover_headroom_pct": 5},
        {"failover_headroom_pct": 60},
    ):
        with pytest.raises(ValueError):
            simulate_multiregion(bad_range)

    for bad_type in (
        {"total_rps": True},
        {"shared_prefix_ratio": False},
        {"whale_traffic_share": "0.5"},
        {"ttft_slo_ms": None},
    ):
        with pytest.raises(TypeError):
            simulate_multiregion(bad_type)


def test_receipt_signing_determinism_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    # Committed receipt on disk passes --verify
    assert RECEIPT_PATH.exists()
    assert multiregion_main(["--verify"]) == 0

    out_file = tmp_path / "multiregion_receipt.json"
    assert multiregion_main(["--write", "--out", str(out_file)]) == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["policies_total"] == 5
    assert receipt["regions_total"] == 5
    assert receipt["scenarios_total"] == 4
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free signing
    out_file_2 = tmp_path / "multiregion_receipt_2.json"
    assert multiregion_main(["--write", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["signature"] == receipt["signature"]

    # --verify with --out and --json
    capsys.readouterr()
    assert multiregion_main(["--verify", "--out", str(out_file), "--json"]) == 0
    verify_out = json.loads(capsys.readouterr().out)
    assert verify_out["verified"] is True
    assert verify_out["signature"] == receipt["signature"]

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["regions_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert multiregion_main(["--verify", "--out", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert multiregion_main(["--verify", "--out", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert multiregion_main(["--verify", "--out", str(bad_json)]) == 1

    # --list and --json default simulation
    capsys.readouterr()
    assert multiregion_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["policies"]) == 5
    assert len(listed["regions"]) == 5
    assert len(listed["scenarios"]) == 4

    capsys.readouterr()
    assert multiregion_main(["--json"]) == 0
    default_out = json.loads(capsys.readouterr().out)
    assert default_out["policy"]["id"] == DEFAULT_CONFIG["policy_id"]
    assert default_out["scenario"]["id"] == DEFAULT_CONFIG["scenario_id"]

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"k": "v", "n": 42})
    assert verify_receipt(signed) is True
    assert verify_receipt({"signature": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["signature"] == receipt["signature"]


def test_multiregion_page_html_svg_zero_cliche_and_zero_external_assets():
    receipt = run_multiregion_suite(write_receipt=False)

    # Test both render_multiregion_page(nav_fn, footer_fn) and build_multiregion_html(page_shell)
    html_two_arg = render_multiregion_page(
        lambda active="": f'<nav data-active="{active}">Nav</nav>',
        lambda: "<footer>Footer</footer>",
        receipt=receipt,
    )
    html_shell = build_multiregion_html(page_shell, receipt=receipt)

    for html_out in (html_two_arg, html_shell):
        assert 'fetch("runtime-mode.json")' in html_out
        assert "assets/runtime-mode.json" not in html_out
        assert "/api/multiregion/simulate" in html_out
        assert "Everyday Mental Model" in html_out
        assert "5-Rung Why-Ladder" in html_out
        assert 'id="mr-svg-regions"' in html_out
        assert 'id="mr-svg-policies"' in html_out
        assert html_out.count('<svg class="sd-svg"') >= 2
        assert "kit/tokens.css" in html_out
        assert "var(--on-rust)" in html_out
        assert receipt["signature"] in html_out

        # Zero hardcoded hex colors inside inline SVGs
        svgs = re.findall(r"<svg\b[\s\S]*?</svg>", html_out)
        assert len(svgs) >= 2
        for svg in svgs:
            assert not re.search(r"#[0-9a-fA-F]{3,8}\b", svg), f"Found hardcoded hex color in SVG: {svg[:120]}"

        for pol in POLICY_CATALOG.values():
            assert pol["name"] in html_out
        for reg in REGION_CATALOG.values():
            assert reg["short_label"] in html_out

        inspector = _HtmlInspector()
        inspector.feed(html_out)
        visible_text = " ".join(inspector.text_chunks).lower()
        for cliche in BANNED_CLICHES:
            assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
                f"Found banned cliche '{cliche}' in multiregion lab HTML"
            )
        for tag, ref in inspector.refs:
            if tag in ("link", "script", "img"):
                assert not ref.startswith(("http://", "https://")), (
                    f"Found external CDN asset <{tag}> {ref}"
                )


def test_python_and_js_multiregion_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = build_multiregion_html(page_shell)
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateMultiregionStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateMultiregionStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        {"policy_id": "drf_tenant_fair_affinity", "scenario_id": "steady_global"},
        {"policy_id": "prefix_cache_affinity", "scenario_id": "steady_global", "shared_prefix_ratio": 0.85},
        {"policy_id": "round_robin_active", "scenario_id": "eu_sovereignty_lock", "total_rps": 1500},
        {"policy_id": "nearest_geo", "scenario_id": "us_east_brownout", "total_rps": 1300},
        {"policy_id": "latency_slo_hedged", "scenario_id": "us_east_brownout", "failover_headroom_pct": 35},
        {"policy_id": "drf_tenant_fair_affinity", "scenario_id": "whale_tenant_burst", "whale_traffic_share": 0.70},
        {"policy_id": "nearest_geo", "scenario_id": "whale_tenant_burst", "whale_traffic_share": 0.70},
        {"policy_id": "prefix_cache_affinity", "scenario_id": "eu_sovereignty_lock", "total_rps": 2200},
        {"policy_id": "latency_slo_hedged", "scenario_id": "steady_global", "total_rps": 300, "shared_prefix_ratio": 0.0},
        {"policy_id": "drf_tenant_fair_affinity", "scenario_id": "steady_global", "total_rps": 3200, "ttft_slo_ms": 900},
    ]

    harness = (
        f"const POLICY_CATALOG = {json.dumps(POLICY_CATALOG)};\n"
        f"const REGION_CATALOG = {json.dumps(REGION_CATALOG)};\n"
        f"const SCENARIO_CATALOG = {json.dumps(SCENARIO_CATALOG)};\n"
        f"const RTT_MS = {json.dumps(RTT_MS)};\n"
        f"const POLICY_ORDER = {json.dumps(list(POLICY_ORDER))};\n"
        f"const REGION_ORDER = {json.dumps(list(REGION_ORDER))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateMultiregionStatic(c));\n"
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
        py_res = simulate_multiregion(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["verdict"]["code"] == py_res["verdict"]["code"]
        assert js_res["verdict"]["pass_all"] == py_res["verdict"]["pass_all"]
        assert js_res["latency"]["slo_met"] == py_res["latency"]["slo_met"]
        assert js_res["sovereignty"]["eu_gdpr_violations"] == py_res["sovereignty"]["eu_gdpr_violations"]

        for section in ("latency", "cache", "fairness", "sovereignty", "capacity_cost"):
            for k, py_val in py_res[section].items():
                js_val = js_res[section][k]
                if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    assert abs(js_val - py_val) <= 0.02, (
                        f"Drift in {section}.{k} for {cfg}: py={py_val} vs js={js_val}"
                    )

        assert len(js_res["regions"]) == len(py_res["regions"]) == 5
        for py_r, js_r in zip(py_res["regions"], js_res["regions"]):
            assert js_r["region_id"] == py_r["region_id"]
            for k in ("saturation_pct", "prefix_hit_rate_pct", "failover_out_rps", "failover_in_rps", "shed_rps"):
                assert abs(js_r[k] - py_r[k]) <= 0.02, (
                    f"Region drift in {k} ({py_r['region_id']}) for {cfg}: py={py_r[k]} vs js={js_r[k]}"
                )
