"""Unit, invariant, edge-case, CLI, HTML/SVG hygiene, and Node.js Python<->JS parity tests for Track 1 (Speculative Decoding, KV-Cache Compression & Constrained Grammar Lab)."""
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
from specdecode_page import build_specdecode_html, render_specdecode_page

from ai_jobs.specdecode_lab import (
    DEFAULT_CONFIG,
    GRAMMAR_CATALOG,
    GRAMMAR_ORDER,
    KV_MODE_CATALOG,
    KV_MODE_ORDER,
    MODEL_CATALOG,
    MODEL_ORDER,
    RECEIPT_PATH,
    SCHEMA_VERSION,
    STRATEGY_CATALOG,
    STRATEGY_ORDER,
    SUITE_NAME,
    list_specdecode_catalog,
    load_or_run_receipt,
    run_specdecode_suite,
    sign_receipt,
    simulate_specdecode,
    verify_receipt,
)
from ai_jobs.specdecode_lab import (
    main as specdecode_main,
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


def test_list_specdecode_catalog_returns_deep_copies():
    listed = list_specdecode_catalog()
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "specdecode-kv-grammar-lab"
    assert RECEIPT_PATH.name == "specdecode_receipt.json"

    assert set(listed["strategies"].keys()) == {
        "vanilla_autoregressive",
        "draft_target_spec",
        "medusa_multihead",
        "eagle_feature_draft",
        "kv_eviction_h2o_spec",
    }
    assert set(listed["models"].keys()) == {"8b", "32b", "70b", "405b"}
    assert set(listed["kv_modes"].keys()) == {
        "fp16_full",
        "fp8_kv",
        "int4_kv_quant",
        "h2o_sink_eviction",
    }
    assert set(listed["grammar_modes"].keys()) == {
        "freeform",
        "json_schema_fsm",
        "regex_trie",
        "sql_cfg_mask",
    }
    assert listed["strategy_order"] == list(STRATEGY_ORDER)
    assert listed["model_order"] == list(MODEL_ORDER)
    assert listed["kv_mode_order"] == list(KV_MODE_ORDER)
    assert listed["grammar_order"] == list(GRAMMAR_ORDER)

    # Mutating returned copies must not mutate module constants
    listed["strategies"]["eagle_feature_draft"]["alpha_offset"] = -99.0
    listed["models"]["70b"]["params_b"] = 1.0
    listed["kv_modes"]["fp8_kv"]["effective_bytes_per_elem"] = 99.0
    listed["grammar_modes"]["json_schema_fsm"]["cpu_mask_ms_per_tok"] = 99.0
    listed["default_config"]["draft_k"] = 99
    assert STRATEGY_CATALOG["eagle_feature_draft"]["alpha_offset"] == 0.05
    assert MODEL_CATALOG["70b"]["params_b"] == 70.60
    assert KV_MODE_CATALOG["fp8_kv"]["effective_bytes_per_elem"] == 1.0
    assert GRAMMAR_CATALOG["json_schema_fsm"]["cpu_mask_ms_per_tok"] == 0.12
    assert DEFAULT_CONFIG["draft_k"] == 5


def test_all_strategies_models_kv_and_grammars_simulate_cleanly():
    valid_verdicts = {"PASS", "FAIL_HBM_OOM", "WARN_COMPUTE_CROSSOVER", "WARN_UNCONSTRAINED_SCHEMA"}
    for sid in STRATEGY_ORDER:
        for mid in MODEL_ORDER:
            res = simulate_specdecode({"strategy_id": sid, "target_model_id": mid})
            assert res["strategy"]["id"] == sid
            assert res["model"]["id"] == mid
            assert res["latency_throughput"]["effective_tps"] > 0.0
            assert res["latency_throughput"]["tpot_ms"] > 0.0
            assert res["latency_throughput"]["ttft_ms"] > 0.0
            assert res["speculation"]["expected_accepted_tokens"] >= 1.0
            assert res["verdict"]["code"] in valid_verdicts
            assert len(res["strategy_comparison"]) == 5
            assert len(res["kv_comparison"]) == 4
            assert len(res["grammar_comparison"]) == 4
            assert set(res["alpha_curves"].keys()) == set(STRATEGY_ORDER)
            assert res["mode"] == "live_python_simulator"

    for kid in KV_MODE_ORDER:
        for gid in GRAMMAR_ORDER:
            res = simulate_specdecode({"kv_mode": kid, "grammar_mode": gid})
            assert res["kv_mode"]["id"] == kid
            assert res["grammar_mode"]["id"] == gid
            assert res["kv_memory"]["kv_cache_gb"] > 0.0
            assert res["verdict"]["code"] in valid_verdicts


def test_all_eight_specdecode_invariants():
    receipt = run_specdecode_suite(write_receipt=False)
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])

    # Direct behavioral checks
    exact_res = simulate_specdecode(
        {"strategy_id": "draft_target_spec", "grammar_mode": "freeform", "draft_k": 5, "acceptance_rate": 0.80}
    )
    expected = (1.0 - (0.80**6)) / (1.0 - 0.80)
    assert abs(exact_res["speculation"]["expected_accepted_tokens"] - round(expected, 4)) <= 1e-4

    # Batch-size memory-bound -> compute-bound crossover
    b1 = simulate_specdecode({"strategy_id": "eagle_feature_draft", "target_model_id": "70b", "draft_k": 6, "acceptance_rate": 0.82, "batch_size": 1})
    b64 = simulate_specdecode({"strategy_id": "eagle_feature_draft", "target_model_id": "70b", "draft_k": 6, "acceptance_rate": 0.82, "batch_size": 64})
    assert b1["speculation"]["regime"] == "memory_bound"
    assert b64["speculation"]["regime"] == "compute_bound"
    assert b1["speculation"]["speedup_vs_baseline"] > b64["speculation"]["speedup_vs_baseline"]

    # KV compression strictly shrinks HBM footprint
    kv_fp16 = simulate_specdecode({"kv_mode": "fp16_full", "context_tokens": 16384, "batch_size": 4})
    kv_fp8 = simulate_specdecode({"kv_mode": "fp8_kv", "context_tokens": 16384, "batch_size": 4})
    kv_int4 = simulate_specdecode({"kv_mode": "int4_kv_quant", "context_tokens": 16384, "batch_size": 4})
    kv_h2o = simulate_specdecode({"kv_mode": "h2o_sink_eviction", "context_tokens": 16384, "batch_size": 4})
    assert (
        kv_fp16["kv_memory"]["kv_cache_gb"]
        > kv_fp8["kv_memory"]["kv_cache_gb"]
        > kv_int4["kv_memory"]["kv_cache_gb"]
        > kv_h2o["kv_memory"]["kv_cache_gb"]
    )

    # Grammar FSM zero violation rate
    for gid in ("json_schema_fsm", "regex_trie", "sql_cfg_mask"):
        g_sim = simulate_specdecode({"grammar_mode": gid})
        assert g_sim["grammar"]["schema_violation_rate_pct"] == 0.0
        assert g_sim["grammar"]["schema_validity_pct"] == 100.0
        assert g_sim["grammar"]["grammar_cpu_ms_per_tok"] > 0.0


def test_edge_cases_crossover_alpha_bounds_and_oom():
    # High batch + low alpha triggers WARN_COMPUTE_CROSSOVER (speedup < 1.0x)
    slow_spec = simulate_specdecode(
        {
            "strategy_id": "draft_target_spec",
            "target_model_id": "8b",
            "kv_mode": "fp8_kv",
            "grammar_mode": "json_schema_fsm",
            "draft_k": 10,
            "acceptance_rate": 0.30,
            "batch_size": 64,
            "context_tokens": 2048,
        }
    )
    assert slow_spec["speculation"]["regime"] == "compute_bound"
    assert slow_spec["speculation"]["speedup_vs_baseline"] < 1.0
    assert slow_spec["verdict"]["code"] == "WARN_COMPUTE_CROSSOVER"

    # Alpha boundary values 0.30 and 0.96, draft_k boundary values 1 and 12
    lo = simulate_specdecode({"draft_k": 1, "acceptance_rate": 0.30, "batch_size": 1, "context_tokens": 1024})
    hi = simulate_specdecode({"draft_k": 12, "acceptance_rate": 0.96, "batch_size": 1, "context_tokens": 65536})
    assert hi["speculation"]["expected_accepted_tokens"] > lo["speculation"]["expected_accepted_tokens"]
    assert hi["speculation"]["speedup_vs_baseline"] > lo["speculation"]["speedup_vs_baseline"]

    # HBM OOM guard when FP16 KV-cache + weights exceed GPU HBM
    oom_sim = simulate_specdecode(
        {
            "strategy_id": "eagle_feature_draft",
            "target_model_id": "32b",
            "kv_mode": "fp16_full",
            "batch_size": 64,
            "context_tokens": 32768,
        }
    )
    assert oom_sim["kv_memory"]["hbm_oom"] is True
    assert oom_sim["verdict"]["code"] == "FAIL_HBM_OOM"
    assert oom_sim["verdict"]["pass_all"] is False


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_specdecode("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_specdecode({"unknown_param": 1})

    with pytest.raises(KeyError):
        simulate_specdecode({"strategy_id": "unknown_strat"})

    with pytest.raises(KeyError):
        simulate_specdecode({"target_model_id": "1000b"})

    with pytest.raises(KeyError):
        simulate_specdecode({"kv_mode": "fp2_kv"})

    with pytest.raises(KeyError):
        simulate_specdecode({"grammar_mode": "xml_pda"})

    for bad_num in (float("nan"), float("inf"), float("-inf"), 10**400):
        with pytest.raises(ValueError):
            simulate_specdecode({"acceptance_rate": bad_num})

    for bad_range_cfg in (
        {"draft_k": 0},
        {"draft_k": 13},
        {"batch_size": 0},
        {"batch_size": 65},
        {"context_tokens": 512},
        {"context_tokens": 131072},
        {"acceptance_rate": 0.20},
        {"acceptance_rate": 0.99},
    ):
        with pytest.raises(ValueError):
            simulate_specdecode(bad_range_cfg)

    for bad_type_cfg in (
        {"draft_k": True},
        {"batch_size": False},
        {"context_tokens": 4096.5},
        {"acceptance_rate": True},
        {"acceptance_rate": "0.8"},
    ):
        with pytest.raises(TypeError):
            simulate_specdecode(bad_type_cfg)


def test_receipt_signing_determinism_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "specdecode_receipt.json"
    assert specdecode_main(["--write", "--out", str(out_file)]) == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["strategies_total"] == 5
    assert receipt["models_total"] == 4
    assert receipt["kv_modes_total"] == 4
    assert receipt["grammar_modes_total"] == 4
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free SHA-256 signature
    out_file_2 = tmp_path / "specdecode_receipt_2.json"
    assert specdecode_main(["--write", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["signature"] == receipt["signature"]

    # CLI --verify passes on valid file and on committed repo receipt
    assert specdecode_main(["--verify", str(out_file)]) == 0
    assert specdecode_main(["--verify"]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["strategies_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert specdecode_main(["--verify", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert specdecode_main(["--verify", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert specdecode_main(["--verify", str(bad_json)]) == 1

    # --json and --list output valid JSON
    capsys.readouterr()
    assert specdecode_main(["--json"]) == 0
    sim_out = json.loads(capsys.readouterr().out)
    assert sim_out["strategy"]["id"] == DEFAULT_CONFIG["strategy_id"]

    assert specdecode_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["strategies"]) == 5

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"a": 1, "b": "two"})
    assert verify_receipt(signed) is True
    assert verify_receipt({"signature": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["signature"] == receipt["signature"]


def test_render_specdecode_page_html_svg_zero_cliche_and_zero_external_assets():
    receipt = run_specdecode_suite(write_receipt=False)

    nav_fn = lambda active="": f'<nav data-active="{active}">Nav</nav>'
    footer_fn = lambda: "<footer>Footer</footer>"
    rendered = render_specdecode_page(nav_fn, footer_fn, receipt=receipt)
    shelled = build_specdecode_html(page_shell, receipt=receipt)

    for html_out in (rendered, shelled):
        assert 'fetch("runtime-mode.json")' in html_out
        assert "assets/runtime-mode.json" not in html_out
        assert "/api/specdecode/simulate" in html_out
        assert "Everyday Mental Model" in html_out
        assert "5-Rung Why-Ladder" in html_out
        for rung_n in range(1, 6):
            assert f"Rung {rung_n}" in html_out
        assert 'id="sp-svg-speedup"' in html_out
        assert 'id="sp-svg-kv-grammar"' in html_out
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
                f"Found banned cliche '{cliche}' in specdecode lab HTML"
            )
        for tag, ref in inspector.refs:
            if tag in ("link", "script", "img"):
                assert not ref.startswith(("http://", "https://")), (
                    f"Found external CDN asset <{tag}> {ref}"
                )


def test_python_and_js_specdecode_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = render_specdecode_page(lambda: "<nav/>", lambda: "<footer/>")
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateSpecdecodeStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateSpecdecodeStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        DEFAULT_CONFIG,
        {"strategy_id": "vanilla_autoregressive", "target_model_id": "70b", "kv_mode": "fp16_full", "grammar_mode": "freeform"},
        {"strategy_id": "draft_target_spec", "target_model_id": "8b", "kv_mode": "fp16_full", "grammar_mode": "regex_trie", "draft_k": 6, "acceptance_rate": 0.85, "batch_size": 1, "context_tokens": 4096},
        {"strategy_id": "medusa_multihead", "target_model_id": "32b", "kv_mode": "int4_kv_quant", "grammar_mode": "sql_cfg_mask", "draft_k": 4, "acceptance_rate": 0.72, "batch_size": 8, "context_tokens": 16384},
        {"strategy_id": "eagle_feature_draft", "target_model_id": "70b", "kv_mode": "fp8_kv", "grammar_mode": "json_schema_fsm", "draft_k": 6, "acceptance_rate": 0.82, "batch_size": 64, "context_tokens": 8192},
        {"strategy_id": "kv_eviction_h2o_spec", "target_model_id": "405b", "kv_mode": "h2o_sink_eviction", "grammar_mode": "json_schema_fsm", "draft_k": 5, "acceptance_rate": 0.80, "batch_size": 4, "context_tokens": 32768},
        {"strategy_id": "kv_eviction_h2o_spec", "target_model_id": "70b", "kv_mode": "fp8_kv", "grammar_mode": "freeform", "draft_k": 8, "acceptance_rate": 0.90, "batch_size": 2, "context_tokens": 65536},
        {"strategy_id": "draft_target_spec", "target_model_id": "8b", "kv_mode": "fp8_kv", "grammar_mode": "json_schema_fsm", "draft_k": 10, "acceptance_rate": 0.30, "batch_size": 64, "context_tokens": 2048},
        {"strategy_id": "eagle_feature_draft", "target_model_id": "32b", "kv_mode": "fp16_full", "grammar_mode": "sql_cfg_mask", "draft_k": 12, "acceptance_rate": 0.96, "batch_size": 1, "context_tokens": 1024},
    ]

    harness = (
        f"const STRATEGY_CATALOG = {json.dumps(STRATEGY_CATALOG)};\n"
        f"const MODEL_CATALOG = {json.dumps(MODEL_CATALOG)};\n"
        f"const KV_MODE_CATALOG = {json.dumps(KV_MODE_CATALOG)};\n"
        f"const GRAMMAR_CATALOG = {json.dumps(GRAMMAR_CATALOG)};\n"
        f"const STRATEGY_ORDER = {json.dumps(list(STRATEGY_ORDER))};\n"
        f"const KV_MODE_ORDER = {json.dumps(list(KV_MODE_ORDER))};\n"
        f"const GRAMMAR_ORDER = {json.dumps(list(GRAMMAR_ORDER))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateSpecdecodeStatic(c));\n"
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
        py_res = simulate_specdecode(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["verdict"]["code"] == py_res["verdict"]["code"]
        assert js_res["verdict"]["pass_all"] == py_res["verdict"]["pass_all"]
        assert js_res["speculation"]["regime"] == py_res["speculation"]["regime"]
        assert js_res["speculation"]["rejection_sampling_lossless"] == py_res["speculation"]["rejection_sampling_lossless"]
        assert js_res["speculation"]["exact_distribution_preserved"] == py_res["speculation"]["exact_distribution_preserved"]
        assert js_res["kv_memory"]["hbm_oom"] == py_res["kv_memory"]["hbm_oom"]

        for section in ("speculation", "latency_throughput", "kv_memory", "grammar", "economics"):
            for k, py_val in py_res[section].items():
                js_val = js_res[section][k]
                if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    assert abs(js_val - py_val) <= 0.02, (
                        f"Drift in {section}.{k} for {cfg}: py={py_val} vs js={js_val}"
                    )

        assert len(js_res["strategy_comparison"]) == len(py_res["strategy_comparison"]) == 5
        assert len(js_res["kv_comparison"]) == len(py_res["kv_comparison"]) == 4
        assert len(js_res["grammar_comparison"]) == len(py_res["grammar_comparison"]) == 4
