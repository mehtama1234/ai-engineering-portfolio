"""Unit, CLI, HTML hygiene, and Node.js Python<->JS parity tests for Track 1."""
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
from roofline_page import build_roofline_html

from ai_jobs.roofline_sim import (
    ACCELERATOR_CATALOG,
    DEFAULT_CONFIG,
    DIURNAL_CURVE_24H,
    MODEL_CATALOG,
    QUANT_CATALOG,
    list_profiles,
    load_or_run_receipt,
    sign_receipt,
    simulate_roofline,
    verify_receipt,
    verify_roofline_suite,
)
from ai_jobs.roofline_sim import (
    main as roofline_main,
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
            self.refs.append(("link", attr_map["href"] or ""))
        if tag in ("script", "img") and attr_map.get("src"):
            self.refs.append((tag, attr_map["src"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.text_chunks.append(data)


def test_list_profiles_has_six_accelerators_and_returns_copies():
    profiles = list_profiles()
    expected_ids = {"h100_sxm", "h200_sxm", "b200_sxm", "a100_80gb", "l40s_48gb", "m3_ultra"}
    assert set(profiles["accelerators"].keys()) == expected_ids
    assert set(profiles["quantizations"].keys()) == {"fp16", "fp8", "int4"}
    assert len(profiles["diurnal_curve_24h"]) == 24
    # Mutating returned copy must not affect module catalog
    profiles["accelerators"]["h100_sxm"]["vram_gb"] = -1.0
    assert ACCELERATOR_CATALOG["h100_sxm"]["vram_gb"] == 80.0


def test_all_six_accelerators_simulate_cleanly():
    for accel_id in ("h100_sxm", "h200_sxm", "b200_sxm", "a100_80gb", "l40s_48gb", "m3_ultra"):
        res = simulate_roofline({**DEFAULT_CONFIG, "accelerator": accel_id, "model": "llama_8b", "tp_degree": 1})
        assert res["hardware"]["id"] == accel_id
        assert res["roofline"]["ridge_point_flops_per_byte"] > 0
        assert res["latency"]["ttft_ms"] > 0
        assert res["latency"]["itl_ms"] > 0
        assert res["memory"]["oom"] is False
        assert len(res["diurnal_24h"]) == 24
        assert res["mode"] == "live_python_simulator"


def test_physics_monotonicity_and_feature_toggles():
    # Batch size increases decode arithmetic intensity and KV cache
    b1 = simulate_roofline({**DEFAULT_CONFIG, "batch_size": 1})
    b32 = simulate_roofline({**DEFAULT_CONFIG, "batch_size": 32})
    assert b32["roofline"]["decode_ai_flops_per_byte"] > b1["roofline"]["decode_ai_flops_per_byte"]
    assert b32["memory"]["kv_cache_gb_per_gpu"] > b1["memory"]["kv_cache_gb_per_gpu"]

    # Quantization reduces VRAM: INT4 < FP8 < FP16
    fp16 = simulate_roofline({**DEFAULT_CONFIG, "quantization": "fp16", "tp_degree": 4})
    fp8 = simulate_roofline({**DEFAULT_CONFIG, "quantization": "fp8", "tp_degree": 4})
    int4 = simulate_roofline({**DEFAULT_CONFIG, "quantization": "int4", "tp_degree": 4})
    assert int4["memory"]["vram_used_gb"] < fp8["memory"]["vram_used_gb"] < fp16["memory"]["vram_used_gb"]

    # Speculative decoding lowers ITL
    no_spec = simulate_roofline({**DEFAULT_CONFIG, "speculative_decoding": False})
    with_spec = simulate_roofline({**DEFAULT_CONFIG, "speculative_decoding": True})
    assert with_spec["latency"]["itl_ms"] < no_spec["latency"]["itl_ms"]

    # Prefix cache hit rate lowers TTFT
    no_cache = simulate_roofline({**DEFAULT_CONFIG, "prefix_cache_hit_rate": 0.0})
    hi_cache = simulate_roofline({**DEFAULT_CONFIG, "prefix_cache_hit_rate": 0.80})
    assert hi_cache["latency"]["ttft_ms"] < no_cache["latency"]["ttft_ms"]

    # Disaggregated pools lower ITL and allocate both prefill & decode replicas
    coloc = simulate_roofline({**DEFAULT_CONFIG, "disaggregated_prefill_decode": False})
    disagg = simulate_roofline({**DEFAULT_CONFIG, "disaggregated_prefill_decode": True})
    assert disagg["latency"]["itl_ms"] < coloc["latency"]["itl_ms"]
    assert all(h["prefill_replicas"] >= 1 and h["decode_replicas"] >= 1 for h in disagg["diurnal_24h"])
    assert all(h["prefill_replicas"] == 0 for h in coloc["diurnal_24h"])

    # Continuous batching increases throughput per replica
    static_b = simulate_roofline({**DEFAULT_CONFIG, "continuous_batching": False})
    cont_b = simulate_roofline({**DEFAULT_CONFIG, "continuous_batching": True})
    assert cont_b["latency"]["tokens_per_sec_per_replica"] > static_b["latency"]["tokens_per_sec_per_replica"]


def test_oom_detection_and_diurnal_savings():
    oom_res = simulate_roofline({
        **DEFAULT_CONFIG,
        "accelerator": "l40s_48gb",
        "model": "llama_70b",
        "quantization": "fp16",
        "tp_degree": 1,
    })
    assert oom_res["memory"]["oom"] is True
    assert oom_res["memory"]["vram_headroom_gb"] < 0.0
    assert oom_res["memory"]["vram_used_gb"] > oom_res["memory"]["vram_gb"]

    ok_res = simulate_roofline(DEFAULT_CONFIG)
    assert ok_res["memory"]["oom"] is False
    assert ok_res["economics"]["daily_autoscale_usd"] < ok_res["economics"]["daily_static_usd"]
    assert ok_res["economics"]["daily_savings_usd"] > 0.0
    assert ok_res["economics"]["daily_savings_pct"] > 0.0
    assert ok_res["economics"]["min_gpus"] < ok_res["economics"]["peak_gpus"]


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_roofline("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_roofline({"unknown_param": 123})
    with pytest.raises(KeyError):
        simulate_roofline({"accelerator": "tpu_v99"})
    with pytest.raises(KeyError):
        simulate_roofline({"model": "gpt_999b"})
    with pytest.raises(KeyError):
        simulate_roofline({"quantization": "fp3"})

    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            simulate_roofline({"peak_qps": bad})
        with pytest.raises(ValueError):
            simulate_roofline({"prefix_cache_hit_rate": bad})
        with pytest.raises(ValueError):
            simulate_roofline({"target_util": bad})

    for bad_cfg in (
        {"tp_degree": 0},
        {"tp_degree": 16},
        {"tp_degree": True},
        {"batch_size": 0},
        {"prompt_tokens": -10},
        {"output_tokens": 0},
        {"peak_qps": 0.0},
        {"peak_qps": -5.0},
        {"prefix_cache_hit_rate": -0.1},
        {"prefix_cache_hit_rate": 0.99},
        {"target_util": 0.05},
        {"target_util": 1.05},
        {"continuous_batching": "yes"},
    ):
        with pytest.raises(ValueError):
            simulate_roofline(bad_cfg)


def test_receipt_signing_tamper_detection_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "roofline_receipt.json"
    rc = roofline_main(["--verify-all", "--out", str(out_file)])
    assert rc == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Valid CLI --verify-receipt
    assert roofline_main(["--verify-receipt", str(out_file)]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["accelerators_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert roofline_main(["--verify-receipt", str(tampered_path)]) == 1

    # Missing & malformed receipt files fail cleanly
    assert roofline_main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not-json", encoding="utf-8")
    assert roofline_main(["--verify-receipt", str(bad_json)]) == 1

    # --list prints valid JSON with 6 accelerators
    capsys.readouterr()
    assert roofline_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["accelerators"]) == 6

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"a": 1, "b": [2, 3]})
    assert verify_receipt(signed) is True
    assert verify_receipt({"receipt_sha256": "short"}) is False
    loaded = load_or_run_receipt(out_file)
    assert loaded["receipt_sha256"] == receipt["receipt_sha256"]


def test_roofline_html_hygiene_and_dual_mode():
    receipt = verify_roofline_suite(write_receipt=False)
    html_out = build_roofline_html(page_shell, receipt=receipt)

    assert 'fetch("runtime-mode.json")' in html_out
    assert "assets/runtime-mode.json" not in html_out
    assert "/api/roofline/simulate" in html_out
    assert '<svg class="sd-svg"' in html_out
    assert "kit/tokens.css" in html_out
    assert "var(--on-rust)" in html_out
    assert receipt["receipt_sha256"] in html_out

    for accel in ACCELERATOR_CATALOG.values():
        assert accel["name"] in html_out

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
            f"Found banned cliche '{cliche}' in roofline HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


def test_python_and_js_roofline_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = build_roofline_html(page_shell)
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateRooflineStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateRooflineStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        {"accelerator": "h100_sxm", "model": "llama_70b", "quantization": "fp8", "tp_degree": 2, "batch_size": 16, "disaggregated_prefill_decode": True, "speculative_decoding": False, "continuous_batching": True},
        {"accelerator": "h200_sxm", "model": "llama_70b", "quantization": "fp16", "tp_degree": 2, "batch_size": 8, "disaggregated_prefill_decode": False, "speculative_decoding": True, "continuous_batching": True},
        {"accelerator": "b200_sxm", "model": "llama_70b", "quantization": "int4", "tp_degree": 1, "batch_size": 32, "prefix_cache_hit_rate": 0.60, "peak_qps": 120.0, "disaggregated_prefill_decode": True, "speculative_decoding": True},
        {"accelerator": "a100_80gb", "model": "coder_32b", "quantization": "fp8", "tp_degree": 2, "batch_size": 12, "continuous_batching": False, "disaggregated_prefill_decode": False},
        {"accelerator": "l40s_48gb", "model": "llama_70b", "quantization": "fp16", "tp_degree": 1, "batch_size": 16},
        {"accelerator": "m3_ultra", "model": "qwen_14b", "quantization": "int4", "tp_degree": 1, "batch_size": 4, "peak_qps": 5.0, "disaggregated_prefill_decode": False},
    ]

    harness = (
        f"const ACCELERATOR_CATALOG = {json.dumps(ACCELERATOR_CATALOG)};\n"
        f"const MODEL_CATALOG = {json.dumps(MODEL_CATALOG)};\n"
        f"const QUANT_CATALOG = {json.dumps(QUANT_CATALOG)};\n"
        f"const DIURNAL_CURVE_24H = {json.dumps(list(DIURNAL_CURVE_24H))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        "const ROOFLINE_SAMPLE_AIS = [0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 64.0, 128.0, 256.0, 512.0, 1024.0, 2048.0, 4096.0];\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateRooflineStatic(c));\n"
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
        py_res = simulate_roofline(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["roofline"]["decode_regime"] == py_res["roofline"]["decode_regime"]
        assert js_res["roofline"]["prefill_regime"] == py_res["roofline"]["prefill_regime"]
        assert js_res["memory"]["oom"] == py_res["memory"]["oom"]
        assert js_res["economics"]["peak_gpus"] == py_res["economics"]["peak_gpus"]
        assert js_res["economics"]["min_gpus"] == py_res["economics"]["min_gpus"]

        for section in ("roofline", "memory", "latency", "economics"):
            for k, py_val in py_res[section].items():
                if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    js_val = js_res[section][k]
                    assert abs(js_val - py_val) <= 0.02, (
                        f"Drift in {section}.{k} for {cfg['accelerator']}: py={py_val} vs js={js_val}"
                    )

        assert len(js_res["diurnal_24h"]) == 24
        for h_py, h_js in zip(py_res["diurnal_24h"], js_res["diurnal_24h"]):
            assert h_js["autoscale_gpus"] == h_py["autoscale_gpus"]
            assert h_js["prefill_replicas"] == h_py["prefill_replicas"]
            assert h_js["decode_replicas"] == h_py["decode_replicas"]
            assert abs(h_js["autoscale_hourly_usd"] - h_py["autoscale_hourly_usd"]) <= 0.02
