"""Unit, invariant, CLI, HTML hygiene, and Node.js Python<->JS parity tests for Track 3 (FinOps Lab)."""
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
from finops_lab_page import build_finops_lab_html

from ai_jobs.finops_lab import (
    CACHE_LOOKUP_USD_PER_1M_REQ,
    CACHE_LOOKUP_WH_PER_1M_TOK,
    DEFAULT_CONFIG,
    FORECAST_MONTHS,
    GPU_POWER_KW,
    GRID_REGION_CATALOG,
    HOURS_PER_MONTH,
    HYBRID_OPS_FRACTION,
    MIN_HA_GPUS,
    RECEIPT_PATH,
    ROUTER_USD_PER_1M_IN_TOK,
    SCHEMA_VERSION,
    SECONDS_PER_MONTH,
    SUITE_NAME,
    WORKLOAD_CATALOG,
    forecast_finops,
    list_finops_catalog,
    load_or_run_receipt,
    sign_receipt,
    verify_finops_suite,
    verify_receipt,
)
from ai_jobs.finops_lab import main as finops_main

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
            self.refs.append(("link", attr_map["href"] or ""))
        if tag in ("script", "img") and attr_map.get("src"):
            self.refs.append((tag, attr_map["src"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.text_chunks.append(data)


def test_list_finops_catalog_has_four_workloads_four_grids_and_deep_copies():
    assert RECEIPT_PATH.name == "finops_receipt.json"
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "enterprise-ai-finops-carbon-ledger"

    listed = list_finops_catalog()
    assert set(listed["workloads"].keys()) == {
        "support_copilot",
        "code_assistant",
        "document_rag",
        "voice_concierge",
    }
    assert set(listed["grid_regions"].keys()) == {
        "us_virginia",
        "us_oregon",
        "eu_frankfurt",
        "eu_stockholm",
    }

    # Mutating returned copies must not alter module constants
    listed["workloads"]["support_copilot"]["default_qps"] = -999.0
    listed["grid_regions"]["us_virginia"]["gco2e_per_kwh"] = -1.0
    listed["default_config"]["base_qps"] = -50.0
    assert WORKLOAD_CATALOG["support_copilot"]["default_qps"] > 0.0
    assert GRID_REGION_CATALOG["us_virginia"]["gco2e_per_kwh"] == 368.0
    assert DEFAULT_CONFIG["base_qps"] > 0.0


def test_all_workloads_and_us_eu_grids_forecast_cleanly():
    for wl_id, wl in WORKLOAD_CATALOG.items():
        for grid_id in GRID_REGION_CATALOG:
            res = forecast_finops({"workload": wl_id, "grid_region": grid_id})
            assert res["workload"]["id"] == wl_id
            assert res["grid_region"]["id"] == grid_id
            assert res["config"]["base_qps"] == wl["default_qps"]
            assert res["summary"]["api_total_12m_usd"] > 0.0
            assert res["summary"]["gpu_total_12m_usd"] > 0.0
            assert res["summary"]["hybrid_total_12m_usd"] > 0.0
            assert res["carbon"]["hybrid_kwh_per_1m_tokens"] > 0.0
            assert res["carbon"]["hybrid_gco2e_per_1m_tokens"] > 0.0
            assert len(res["monthly_trajectory"]) == FORECAST_MONTHS
            assert len(res["grid_comparison"]) == 4
            assert res["mode"] == "live_python_simulator"

    # Explicit overrides apply on top of workload defaults
    custom = forecast_finops({"workload": "document_rag", "base_qps": 12.5, "grid_region": "eu_stockholm"})
    assert custom["config"]["base_qps"] == 12.5
    assert custom["config"]["semantic_cache_hit_pct"] == WORKLOAD_CATALOG["document_rag"]["default_semantic_cache_hit_pct"]
    assert custom["grid_region"]["id"] == "eu_stockholm"


def test_all_eight_finops_and_carbon_invariants():
    receipt = verify_finops_suite(write_receipt=False)
    assert receipt["invariants_passed"] == 8
    assert receipt["invariants_total"] == 8
    assert receipt["all_verified"] is True
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])

    # Direct behavioral assertions on core FinOps physics
    low_qps = forecast_finops({"workload": "support_copilot", "base_qps": 1.0, "monthly_growth_pct": 0.0})
    high_qps = forecast_finops({"workload": "support_copilot", "base_qps": 100.0, "monthly_growth_pct": 5.0})
    assert low_qps["summary"]["api_total_12m_usd"] < low_qps["summary"]["gpu_total_12m_usd"]
    assert high_qps["summary"]["gpu_total_12m_usd"] < high_qps["summary"]["api_total_12m_usd"]

    no_cache = forecast_finops({"workload": "code_assistant", "semantic_cache_hit_pct": 0.0})
    hi_cache = forecast_finops({"workload": "code_assistant", "semantic_cache_hit_pct": 50.0})
    assert hi_cache["summary"]["api_total_12m_usd"] < no_cache["summary"]["api_total_12m_usd"]
    assert hi_cache["carbon"]["api_kwh_per_1m_tokens"] < no_cache["carbon"]["api_kwh_per_1m_tokens"]

    va = forecast_finops({"workload": "support_copilot", "grid_region": "us_virginia"})
    fr = forecast_finops({"workload": "support_copilot", "grid_region": "eu_frankfurt"})
    oreg = forecast_finops({"workload": "support_copilot", "grid_region": "us_oregon"})
    st = forecast_finops({"workload": "support_copilot", "grid_region": "eu_stockholm"})
    assert (
        st["carbon"]["hybrid_gco2e_per_1m_tokens"]
        < oreg["carbon"]["hybrid_gco2e_per_1m_tokens"]
        < fr["carbon"]["hybrid_gco2e_per_1m_tokens"]
        < va["carbon"]["hybrid_gco2e_per_1m_tokens"]
    )


def test_strict_input_validation():
    for non_dict in ("not-a-dict", 123, [1, 2, 3]):
        with pytest.raises(ValueError):
            forecast_finops(non_dict)  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        forecast_finops({"unknown_lever": 42})

    with pytest.raises(KeyError):
        forecast_finops({"workload": "quantum_oracle"})

    with pytest.raises(KeyError):
        forecast_finops({"grid_region": "mars_colony"})

    # Booleans must be rejected for numeric fields
    for bool_cfg in (
        {"base_qps": True},
        {"monthly_growth_pct": False},
        {"semantic_cache_hit_pct": True},
        {"cascade_small_pct": False},
        {"gpu_hourly_rate_usd": True},
        {"gpu_target_utilization_pct": True},
        {"platform_ops_monthly_usd": True},
        {"revenue_per_1k_requests_usd": False},
    ):
        with pytest.raises(TypeError):
            forecast_finops(bool_cfg)

    for bad_type_cfg in (
        {"base_qps": "25.0"},
        {"platform_ops_monthly_usd": None},
    ):
        with pytest.raises(TypeError):
            forecast_finops(bad_type_cfg)

    # NaN / Inf / -Inf rejected
    for bad_num in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            forecast_finops({"base_qps": bad_num})
        with pytest.raises(ValueError):
            forecast_finops({"gpu_hourly_rate_usd": bad_num})

    # Huge integer (10**400) must raise ValueError cleanly (never unhandled OverflowError)
    with pytest.raises(ValueError):
        forecast_finops({"base_qps": 10**400})
    with pytest.raises(ValueError):
        forecast_finops({"platform_ops_monthly_usd": 10**400})

    # Out-of-range values
    for bad_range_cfg in (
        {"base_qps": 0.0},
        {"base_qps": 1000.0},
        {"monthly_growth_pct": -1.0},
        {"monthly_growth_pct": 50.0},
        {"semantic_cache_hit_pct": -5.0},
        {"semantic_cache_hit_pct": 95.0},
        {"cascade_small_pct": -1.0},
        {"cascade_small_pct": 99.0},
        {"gpu_hourly_rate_usd": 0.2},
        {"gpu_hourly_rate_usd": 20.0},
        {"gpu_target_utilization_pct": 10.0},
        {"gpu_target_utilization_pct": 99.0},
        {"platform_ops_monthly_usd": 500.0},
        {"platform_ops_monthly_usd": 500000.0},
        {"revenue_per_1k_requests_usd": 0.1},
        {"revenue_per_1k_requests_usd": 999.0},
    ):
        with pytest.raises(ValueError):
            forecast_finops(bad_range_cfg)


def test_receipt_signing_determinism_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "finops_receipt.json"
    rc = finops_main(["--verify-all", "--out", str(out_file)])
    assert rc == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["workloads_total"] == 4
    assert receipt["grid_regions_total"] == 4
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free signing: running twice produces identical SHA-256
    out_file_2 = tmp_path / "finops_receipt_2.json"
    assert finops_main(["--verify-all", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["receipt_sha256"] == receipt["receipt_sha256"]

    # --verify-receipt passes on valid receipt
    assert finops_main(["--verify-receipt", str(out_file)]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["workloads_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert finops_main(["--verify-receipt", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert finops_main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert finops_main(["--verify-receipt", str(bad_json)]) == 1

    # --list prints catalog JSON
    capsys.readouterr()
    assert finops_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["workloads"]) == 4
    assert len(listed["grid_regions"]) == 4

    # Default CLI prints default forecast JSON
    capsys.readouterr()
    assert finops_main([]) == 0
    default_out = json.loads(capsys.readouterr().out)
    assert default_out["workload"]["id"] == "support_copilot"

    # sign_receipt & load_or_run_receipt
    signed = sign_receipt({"a": 1, "b": "ok"})
    assert verify_receipt(signed) is True
    assert verify_receipt({"receipt_sha256": "too_short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["receipt_sha256"] == receipt["receipt_sha256"]


def test_finops_lab_html_hygiene_and_dual_mode():
    receipt = verify_finops_suite(write_receipt=False)
    html_out = build_finops_lab_html(page_shell, receipt=receipt)

    assert 'fetch("runtime-mode.json")' in html_out
    assert "assets/runtime-mode.json" not in html_out
    assert "/api/finops/forecast" in html_out
    assert '<svg class="sd-svg" id="fn-svg-crossover"' in html_out
    assert '<svg class="sd-svg" id="fn-svg-carbon"' in html_out
    assert "kit/tokens.css" in html_out
    assert "var(--on-rust)" in html_out
    assert receipt["receipt_sha256"] in html_out

    for wl in WORKLOAD_CATALOG.values():
        assert wl["name"] in html_out
    for g in GRID_REGION_CATALOG.values():
        assert g["name"] in html_out

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
            f"Found banned cliche '{cliche}' in FinOps lab HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


def test_python_and_js_finops_lab_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = build_finops_lab_html(page_shell)
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function forecastFinopsStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate forecastFinopsStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        {"workload": "support_copilot", "grid_region": "us_virginia"},
        {"workload": "code_assistant", "grid_region": "us_oregon"},
        {"workload": "document_rag", "grid_region": "eu_frankfurt"},
        {"workload": "voice_concierge", "grid_region": "eu_stockholm"},
        {
            "workload": "support_copilot",
            "grid_region": "us_virginia",
            "base_qps": 1.2,
            "monthly_growth_pct": 0.0,
            "semantic_cache_hit_pct": 0.0,
            "cascade_small_pct": 0.0,
        },
        {
            "workload": "code_assistant",
            "grid_region": "eu_stockholm",
            "base_qps": 85.0,
            "monthly_growth_pct": 14.5,
            "semantic_cache_hit_pct": 45.0,
            "cascade_small_pct": 75.0,
            "gpu_hourly_rate_usd": 4.5,
            "gpu_target_utilization_pct": 70.0,
            "platform_ops_monthly_usd": 42000.0,
            "revenue_per_1k_requests_usd": 65.0,
        },
        {
            "workload": "document_rag",
            "grid_region": "us_oregon",
            "base_qps": 0.8,
            "monthly_growth_pct": 22.0,
            "semantic_cache_hit_pct": 60.0,
            "cascade_small_pct": 40.0,
            "gpu_hourly_rate_usd": 2.4,
            "platform_ops_monthly_usd": 12000.0,
        },
        {
            "workload": "voice_concierge",
            "grid_region": "eu_frankfurt",
            "base_qps": 140.0,
            "monthly_growth_pct": 5.0,
            "semantic_cache_hit_pct": 20.0,
            "cascade_small_pct": 80.0,
            "gpu_hourly_rate_usd": 5.2,
            "gpu_target_utilization_pct": 55.0,
            "platform_ops_monthly_usd": 36000.0,
            "revenue_per_1k_requests_usd": 22.0,
        },
    ]

    constants_js = {
        "HOURS_PER_MONTH": HOURS_PER_MONTH,
        "SECONDS_PER_MONTH": SECONDS_PER_MONTH,
        "FORECAST_MONTHS": FORECAST_MONTHS,
        "GPU_POWER_KW": GPU_POWER_KW,
        "CACHE_LOOKUP_USD_PER_1M_REQ": CACHE_LOOKUP_USD_PER_1M_REQ,
        "CACHE_LOOKUP_WH_PER_1M_TOK": CACHE_LOOKUP_WH_PER_1M_TOK,
        "ROUTER_USD_PER_1M_IN_TOK": ROUTER_USD_PER_1M_IN_TOK,
        "HYBRID_OPS_FRACTION": HYBRID_OPS_FRACTION,
        "MIN_HA_GPUS": MIN_HA_GPUS,
    }

    harness = (
        f"const WORKLOAD_CATALOG = {json.dumps(WORKLOAD_CATALOG)};\n"
        f"const GRID_REGION_CATALOG = {json.dumps(GRID_REGION_CATALOG)};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"const C = {json.dumps(constants_js)};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => forecastFinopsStatic(c));\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )

    proc = subprocess.run([node_bin, "-e", harness], capture_output=True, text=True, check=True)
    js_results = json.loads(proc.stdout)
    assert len(js_results) == len(test_cases)

    for cfg, js_res in zip(test_cases, js_results, strict=True):
        py_res = forecast_finops(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert py_res["mode"] == "live_python_simulator"

        assert js_res["summary"]["recommended_mode"] == py_res["summary"]["recommended_mode"]
        assert js_res["summary"]["peak_gpus_needed"] == py_res["summary"]["peak_gpus_needed"]
        assert js_res["summary"]["crossover_month_gpu"] == py_res["summary"]["crossover_month_gpu"]
        assert js_res["summary"]["crossover_month_hybrid"] == py_res["summary"]["crossover_month_hybrid"]

        for key in (
            "total_requests_12m_millions",
            "total_tokens_12m_billions",
            "api_total_12m_usd",
            "gpu_total_12m_usd",
            "hybrid_total_12m_usd",
            "api_usd_per_1m_tokens",
            "gpu_usd_per_1m_tokens",
            "hybrid_usd_per_1m_tokens",
        ):
            assert abs(js_res["summary"][key] - py_res["summary"][key]) <= 0.02, f"summary.{key} drift on {cfg}"

        for be_key in ("break_even_qps_api_vs_gpu", "break_even_qps_api_vs_hybrid"):
            py_be = py_res["summary"][be_key]
            js_be = js_res["summary"][be_key]
            if py_be is None:
                assert js_be is None
            else:
                assert js_be is not None and abs(js_be - py_be) <= 0.02

        for key in (
            "api_uncached_12m_usd",
            "semantic_cache_savings_12m_usd",
            "cascade_savings_vs_api_12m_usd",
            "gpu_savings_vs_api_12m_usd",
            "hybrid_cost_reduction_pct",
            "gpu_cost_reduction_pct",
        ):
            assert abs(js_res["savings"][key] - py_res["savings"][key]) <= 0.02, f"savings.{key} drift on {cfg}"

        for key in (
            "total_revenue_12m_usd",
            "api_gross_margin_pct",
            "gpu_gross_margin_pct",
            "hybrid_gross_margin_pct",
            "hybrid_margin_lift_pp",
            "gpu_margin_lift_pp",
        ):
            assert abs(js_res["margins"][key] - py_res["margins"][key]) <= 0.02, f"margins.{key} drift on {cfg}"

        for key in (
            "api_kwh_per_1m_tokens",
            "gpu_kwh_per_1m_tokens",
            "hybrid_kwh_per_1m_tokens",
            "api_gco2e_per_1m_tokens",
            "gpu_gco2e_per_1m_tokens",
            "hybrid_gco2e_per_1m_tokens",
            "api_tco2e_12m",
            "gpu_tco2e_12m",
            "hybrid_tco2e_12m",
            "max_grid_shift_reduction_pct",
        ):
            assert abs(js_res["carbon"][key] - py_res["carbon"][key]) <= 0.02, f"carbon.{key} drift on {cfg}"

        for py_m, js_m in zip(py_res["monthly_trajectory"], js_res["monthly_trajectory"], strict=True):
            assert js_m["month"] == py_m["month"]
            assert js_m["gpus_needed"] == py_m["gpus_needed"]
            for m_key in ("api_cumulative_usd", "gpu_cumulative_usd", "hybrid_cumulative_usd"):
                assert abs(js_m[m_key] - py_m[m_key]) <= 0.02
