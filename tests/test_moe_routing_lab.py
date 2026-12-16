"""Unit, invariant, edge-case, CLI, HTML/SVG hygiene, and Node.js Python<->JS parity tests for Track 1 (MoE Routing, All-to-All Dispatch & Expert Load-Balancing Lab)."""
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
from moe_routing_page import build_moe_routing_html, render_moe_routing_page

from ai_jobs.moe_routing_lab import (
    DEFAULT_CONFIG,
    INTERCONNECT_CATALOG,
    INTERCONNECT_ORDER,
    RECEIPT_PATH,
    SCHEMA_VERSION,
    SKEW_CATALOG,
    SKEW_ORDER,
    STRATEGY_CATALOG,
    STRATEGY_ORDER,
    SUITE_NAME,
    list_moe_routing_catalog,
    load_or_run_receipt,
    run_moe_routing_suite,
    sign_receipt,
    simulate_moe_routing,
    verify_receipt,
)
from ai_jobs.moe_routing_lab import (
    main as moe_routing_main,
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


def test_list_moe_routing_catalog_returns_deep_copies():
    listed = list_moe_routing_catalog()
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "moe-routing-alltoall-load-balance-lab"
    assert RECEIPT_PATH.name == "moe_routing_receipt.json"

    assert set(listed["strategies"].keys()) == {
        "dense_baseline",
        "top2_aux_loss_ep",
        "aux_loss_free_bias_ep",
        "expert_choice_routing",
        "shared_plus_routed_deepseek_ep",
    }
    assert set(listed["interconnects"].keys()) == {
        "nvlink5_b200_72",
        "nvlink4_h100_8",
        "infiniband_ndr_400g",
        "roce_v2_200g",
    }
    assert set(listed["skew_profiles"].keys()) == {
        "balanced_pretrain",
        "domain_skew_code_math",
        "multilingual_tail_burst",
        "hot_expert_collapse",
    }
    assert listed["strategy_order"] == list(STRATEGY_ORDER)
    assert listed["interconnect_order"] == list(INTERCONNECT_ORDER)
    assert listed["skew_order"] == list(SKEW_ORDER)

    # Mutating returned copies must not mutate module constants
    listed["strategies"]["shared_plus_routed_deepseek_ep"]["gemm_eff"] = -1.0
    listed["interconnects"]["nvlink5_b200_72"]["intra_bw_gb_s"] = 1.0
    listed["skew_profiles"]["hot_expert_collapse"]["base_imbalance"] = 0.0
    listed["default_config"]["num_experts"] = 8
    assert STRATEGY_CATALOG["shared_plus_routed_deepseek_ep"]["gemm_eff"] == 0.56
    assert INTERCONNECT_CATALOG["nvlink5_b200_72"]["intra_bw_gb_s"] == 900.0
    assert SKEW_CATALOG["hot_expert_collapse"]["base_imbalance"] == 3.20
    assert DEFAULT_CONFIG["num_experts"] == 64


def test_all_strategies_interconnects_and_skews_simulate_cleanly():
    valid_statuses = {"PASS", "WARN", "FAIL"}
    for sid in STRATEGY_ORDER:
        for iid in INTERCONNECT_ORDER:
            for skid in SKEW_ORDER:
                res = simulate_moe_routing(
                    {"strategy_id": sid, "interconnect_id": iid, "skew_profile": skid}
                )
                assert res["strategy"]["id"] == sid
                assert res["interconnect"]["id"] == iid
                assert res["skew"]["id"] == skid
                rm = res["routing_metrics"]
                pm = res["perf_metrics"]
                assert 0.0 < rm["active_flops_ratio"] <= 1.0
                assert rm["load_imbalance_ratio"] >= 1.0
                assert 0.0 <= rm["dropped_token_pct"] <= 100.0
                assert 0.0 <= rm["comm_overlap_pct"] <= 100.0
                assert pm["all_to_all_ms"] >= 0.0
                assert 0.0 < pm["effective_mfu_pct"] <= 100.0
                assert pm["token_throughput_tps_gpu"] > 0.0
                assert res["verdict"]["status"] in valid_statuses
                assert len(res["strategy_comparison"]) == 5
                assert len(res["interconnect_comparison"]) == 4
                assert len(res["skew_comparison"]) == 4
                assert set(res["ep_curves"].keys()) == set(INTERCONNECT_ORDER)
                assert res["mode"] == "live_python_simulator"


def test_all_eight_moe_routing_invariants():
    receipt = run_moe_routing_suite(write_receipt=False)
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])


def test_ep_scaling_and_capacity_factor_monotonicity():
    # EP scaling: All-to-All latency is 0 at EP=1 and strictly increases across 1..64
    ep_grid = (1, 2, 4, 8, 16, 32, 64)
    for iid in INTERCONNECT_ORDER:
        lats = [
            simulate_moe_routing(
                {
                    "strategy_id": "aux_loss_free_bias_ep",
                    "interconnect_id": iid,
                    "ep_degree": ep_d,
                }
            )["perf_metrics"]["all_to_all_ms"]
            for ep_d in ep_grid
        ]
        assert lats[0] == 0.0
        for i in range(len(lats) - 1):
            assert lats[i] < lats[i + 1]

    # NVLink4 H100 crosses out of 8-GPU NVLink domain at EP=16, jumping latency vs NVLink5 NVL72
    nvl4_ep8 = simulate_moe_routing({"interconnect_id": "nvlink4_h100_8", "ep_degree": 8})
    nvl4_ep64 = simulate_moe_routing({"interconnect_id": "nvlink4_h100_8", "ep_degree": 64})
    nvl5_ep64 = simulate_moe_routing({"interconnect_id": "nvlink5_b200_72", "ep_degree": 64})
    assert nvl4_ep64["perf_metrics"]["eff_bw_gb_s"] < nvl4_ep8["perf_metrics"]["eff_bw_gb_s"]
    assert nvl5_ep64["perf_metrics"]["all_to_all_ms"] < nvl4_ep64["perf_metrics"]["all_to_all_ms"]

    # Capacity factor monotonicity: higher capacity_factor reduces dropped_token_pct
    cfs = (1.0, 1.15, 1.3, 1.5, 1.75, 2.0)
    for sid in ("top2_aux_loss_ep", "aux_loss_free_bias_ep", "expert_choice_routing", "shared_plus_routed_deepseek_ep"):
        drops = [
            simulate_moe_routing(
                {
                    "strategy_id": sid,
                    "skew_profile": "hot_expert_collapse",
                    "capacity_factor": cf,
                }
            )["routing_metrics"]["dropped_token_pct"]
            for cf in cfs
        ]
        for i in range(len(drops) - 1):
            assert drops[i] >= drops[i + 1]
        assert drops[0] > drops[-1]


def test_edge_cases_dense_boundaries_and_verdicts():
    # Dense baseline always has 0 drops, 0 All-to-All latency, 1.0 imbalance, 1.0 active ratio
    dense = simulate_moe_routing(
        {
            "strategy_id": "dense_baseline",
            "interconnect_id": "roce_v2_200g",
            "skew_profile": "hot_expert_collapse",
            "ep_degree": 64,
            "capacity_factor": 1.0,
        }
    )
    assert dense["routing_metrics"]["active_flops_ratio"] == 1.0
    assert dense["routing_metrics"]["load_imbalance_ratio"] == 1.0
    assert dense["routing_metrics"]["dropped_token_pct"] == 0.0
    assert dense["perf_metrics"]["all_to_all_ms"] == 0.0
    assert dense["verdict"]["status"] == "PASS"

    # Boundary values simulate cleanly
    lo = simulate_moe_routing(
        {
            "num_experts": 8,
            "active_experts_k": 1,
            "capacity_factor": 1.0,
            "ep_degree": 1,
            "tokens_per_batch": 4096,
        }
    )
    hi = simulate_moe_routing(
        {
            "num_experts": 256,
            "active_experts_k": 8,
            "capacity_factor": 2.0,
            "ep_degree": 64,
            "tokens_per_batch": 131072,
        }
    )
    assert lo["perf_metrics"]["all_to_all_ms"] == 0.0
    assert hi["perf_metrics"]["all_to_all_ms"] > 0.0
    assert hi["perf_metrics"]["all_to_all_bytes_mb"] > 0.0

    # WARN case: Top-2 under domain skew on NVLink4 at EP=8
    warn_sim = simulate_moe_routing(
        {
            "strategy_id": "top2_aux_loss_ep",
            "interconnect_id": "nvlink4_h100_8",
            "skew_profile": "domain_skew_code_math",
            "ep_degree": 8,
            "capacity_factor": 1.5,
        }
    )
    assert warn_sim["verdict"]["status"] == "WARN"
    assert warn_sim["verdict"]["pass_all"] is True

    # FAIL case: Top-2 collapse on RoCEv2
    fail_sim = simulate_moe_routing(
        {
            "strategy_id": "top2_aux_loss_ep",
            "interconnect_id": "roce_v2_200g",
            "skew_profile": "hot_expert_collapse",
            "ep_degree": 32,
            "capacity_factor": 1.25,
        }
    )
    assert fail_sim["verdict"]["status"] == "FAIL"
    assert fail_sim["verdict"]["pass_all"] is False


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_moe_routing("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_moe_routing({"unknown_param": 1})

    with pytest.raises(KeyError):
        simulate_moe_routing({"strategy_id": "unknown_router"})

    with pytest.raises(KeyError):
        simulate_moe_routing({"interconnect_id": "pcie_gen3"})

    with pytest.raises(KeyError):
        simulate_moe_routing({"skew_profile": "random_skew"})

    for bad_range_cfg in (
        {"num_experts": 4},
        {"num_experts": 512},
        {"active_experts_k": 0},
        {"active_experts_k": 16},
        {"capacity_factor": 0.9},
        {"capacity_factor": 2.1},
        {"capacity_factor": math.nan},
        {"capacity_factor": math.inf},
        {"ep_degree": 0},
        {"ep_degree": 128},
        {"tokens_per_batch": 1024},
        {"tokens_per_batch": 262144},
    ):
        with pytest.raises(ValueError):
            simulate_moe_routing(bad_range_cfg)

    for bad_type_cfg in (
        {"num_experts": True},
        {"active_experts_k": False},
        {"num_experts": 64.5},
        {"ep_degree": "8"},
        {"tokens_per_batch": 32768.0},
        {"capacity_factor": True},
        {"capacity_factor": "1.25"},
    ):
        with pytest.raises(TypeError):
            simulate_moe_routing(bad_type_cfg)


def test_receipt_signing_determinism_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "moe_routing_receipt.json"
    assert moe_routing_main(["--write", "--out", str(out_file)]) == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["strategies_total"] == 5
    assert receipt["interconnects_total"] == 4
    assert receipt["skew_profiles_total"] == 4
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free SHA-256 signature
    out_file_2 = tmp_path / "moe_routing_receipt_2.json"
    assert moe_routing_main(["--write", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["signature"] == receipt["signature"]

    # CLI --verify passes on valid file and on committed repo receipt
    assert moe_routing_main(["--verify", str(out_file)]) == 0
    assert moe_routing_main(["--verify"]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["strategies_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert moe_routing_main(["--verify", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert moe_routing_main(["--verify", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert moe_routing_main(["--verify", str(bad_json)]) == 1

    # --json and --list output valid JSON
    capsys.readouterr()
    assert moe_routing_main(["--json"]) == 0
    sim_out = json.loads(capsys.readouterr().out)
    assert sim_out["strategy"]["id"] == DEFAULT_CONFIG["strategy_id"]

    assert moe_routing_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["strategies"]) == 5

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"a": 1, "b": "two"})
    assert verify_receipt(signed) is True
    assert verify_receipt({"signature": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["signature"] == receipt["signature"]


def test_render_moe_routing_page_html_svg_zero_cliche_and_zero_external_assets():
    receipt = run_moe_routing_suite(write_receipt=False)

    nav_fn = lambda active="": f'<nav data-active="{active}">Nav</nav>'
    footer_fn = lambda: "<footer>Footer</footer>"
    rendered = render_moe_routing_page(nav_fn, footer_fn, receipt=receipt)
    shelled = build_moe_routing_html(page_shell, receipt=receipt)

    for html_out in (rendered, shelled):
        assert 'fetch("runtime-mode.json")' in html_out
        assert "assets/runtime-mode.json" not in html_out
        assert "/api/moe-routing/simulate" in html_out
        assert "Everyday Mental Model" in html_out
        assert "5-Rung Why-Ladder" in html_out
        for rung_n in range(1, 6):
            assert f"Rung {rung_n}" in html_out
        assert 'id="moe-svg-ep"' in html_out
        assert 'id="moe-svg-balance"' in html_out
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
                f"Found banned cliche '{cliche}' in MoE routing lab HTML"
            )
        for tag, ref in inspector.refs:
            if tag in ("link", "script", "img"):
                assert not ref.startswith(("http://", "https://")), (
                    f"Found external CDN asset <{tag}> {ref}"
                )


def test_python_and_js_moe_routing_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = render_moe_routing_page(lambda: "<nav/>", lambda: "<footer/>")
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateMoeRoutingStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateMoeRoutingStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        DEFAULT_CONFIG,
        {"strategy_id": "dense_baseline", "interconnect_id": "nvlink5_b200_72", "skew_profile": "balanced_pretrain", "num_experts": 64, "active_experts_k": 2, "capacity_factor": 1.25, "ep_degree": 8, "tokens_per_batch": 32768},
        {"strategy_id": "top2_aux_loss_ep", "interconnect_id": "nvlink4_h100_8", "skew_profile": "domain_skew_code_math", "num_experts": 64, "active_experts_k": 2, "capacity_factor": 1.25, "ep_degree": 8, "tokens_per_batch": 32768},
        {"strategy_id": "top2_aux_loss_ep", "interconnect_id": "roce_v2_200g", "skew_profile": "hot_expert_collapse", "num_experts": 64, "active_experts_k": 2, "capacity_factor": 1.25, "ep_degree": 32, "tokens_per_batch": 32768},
        {"strategy_id": "aux_loss_free_bias_ep", "interconnect_id": "infiniband_ndr_400g", "skew_profile": "multilingual_tail_burst", "num_experts": 128, "active_experts_k": 4, "capacity_factor": 1.5, "ep_degree": 16, "tokens_per_batch": 65536},
        {"strategy_id": "expert_choice_routing", "interconnect_id": "nvlink5_b200_72", "skew_profile": "hot_expert_collapse", "num_experts": 256, "active_experts_k": 8, "capacity_factor": 1.1, "ep_degree": 64, "tokens_per_batch": 131072},
        {"strategy_id": "shared_plus_routed_deepseek_ep", "interconnect_id": "nvlink4_h100_8", "skew_profile": "balanced_pretrain", "num_experts": 8, "active_experts_k": 1, "capacity_factor": 1.0, "ep_degree": 1, "tokens_per_batch": 4096},
        {"strategy_id": "shared_plus_routed_deepseek_ep", "interconnect_id": "infiniband_ndr_400g", "skew_profile": "hot_expert_collapse", "num_experts": 128, "active_experts_k": 4, "capacity_factor": 2.0, "ep_degree": 64, "tokens_per_batch": 16384},
    ]

    harness = (
        f"const STRATEGY_CATALOG = {json.dumps(STRATEGY_CATALOG)};\n"
        f"const INTERCONNECT_CATALOG = {json.dumps(INTERCONNECT_CATALOG)};\n"
        f"const SKEW_CATALOG = {json.dumps(SKEW_CATALOG)};\n"
        f"const STRATEGY_ORDER = {json.dumps(list(STRATEGY_ORDER))};\n"
        f"const INTERCONNECT_ORDER = {json.dumps(list(INTERCONNECT_ORDER))};\n"
        f"const SKEW_ORDER = {json.dumps(list(SKEW_ORDER))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        "const HIDDEN_DIM = 4096;\n"
        "const EXPERT_D_FF = 2048;\n"
        "const BYTES_PER_ACTIVATION = 2.0;\n"
        "const SHARED_EXPERTS_COUNT = 2;\n"
        "const REF_MOE_LAYERS = 32;\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateMoeRoutingStatic(c));\n"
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
        py_res = simulate_moe_routing(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["verdict"]["status"] == py_res["verdict"]["status"]
        assert js_res["verdict"]["code"] == py_res["verdict"]["code"]
        assert js_res["verdict"]["pass_all"] == py_res["verdict"]["pass_all"]

        for section in ("routing_metrics", "perf_metrics"):
            for k, py_val in py_res[section].items():
                js_val = js_res[section][k]
                if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    assert abs(js_val - py_val) <= 0.02, (
                        f"Drift in {section}.{k} for {cfg}: py={py_val} vs js={js_val}"
                    )

        assert len(js_res["strategy_comparison"]) == len(py_res["strategy_comparison"]) == 5
        assert len(js_res["interconnect_comparison"]) == len(py_res["interconnect_comparison"]) == 4
        assert len(js_res["skew_comparison"]) == len(py_res["skew_comparison"]) == 4
        assert set(js_res["ep_curves"].keys()) == set(py_res["ep_curves"].keys()) == set(INTERCONNECT_ORDER)
