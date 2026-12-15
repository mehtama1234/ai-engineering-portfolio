"""Unit, invariant, CLI, HTML hygiene, and Node.js Python<->JS parity tests for Track 2 (Edge Quantization Lab)."""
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
from edge_quant_page import build_edge_quant_html

from ai_jobs.edge_quant_lab import (
    DEFAULT_CONFIG,
    DEVICE_CATALOG,
    DEVICE_ORDER,
    KV_PRECISION_CATALOG,
    MODEL_CATALOG,
    QUANT_CATALOG,
    QUANT_ORDER,
    RECEIPT_PATH,
    SCHEMA_VERSION,
    SUITE_NAME,
    list_edge_quant_catalog,
    load_or_run_receipt,
    sign_receipt,
    simulate_edge_quant,
    verify_edge_quant_suite,
    verify_receipt,
)
from ai_jobs.edge_quant_lab import (
    main as edge_quant_main,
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


def test_list_edge_quant_catalog_returns_deep_copies():
    listed = list_edge_quant_catalog()
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "on-device-quantization-edge-npu-lab"
    assert RECEIPT_PATH.name == "edge_quant_receipt.json"

    assert set(listed["quant_formats"].keys()) == {
        "fp16",
        "int8_q8_0",
        "awq_int4",
        "gptq_int4",
        "gguf_q4_k_m",
        "q2_k",
    }
    assert set(listed["devices"].keys()) == {
        "apple_m4_max",
        "iphone_16_pro",
        "jetson_orin_nano",
        "snapdragon_x_elite",
        "rpi5_ai_hat",
    }
    assert set(listed["models"].keys()) == {"1b", "3b", "8b", "14b"}
    assert set(listed["kv_precisions"].keys()) == {"fp16", "int8", "int4"}
    assert listed["quant_order"] == list(QUANT_ORDER)
    assert listed["device_order"] == list(DEVICE_ORDER)

    # Mutating returned copies must not mutate module constants
    listed["quant_formats"]["fp16"]["bits_per_weight"] = 1.0
    listed["devices"]["apple_m4_max"]["mem_bw_gb_s"] = 1.0
    listed["models"]["8b"]["params_b"] = 0.1
    listed["default_config"]["context_length"] = 999
    assert QUANT_CATALOG["fp16"]["bits_per_weight"] == 16.0
    assert DEVICE_CATALOG["apple_m4_max"]["mem_bw_gb_s"] == 546.0
    assert MODEL_CATALOG["8b"]["params_b"] == 8.03
    assert DEFAULT_CONFIG["context_length"] == 4096


def test_all_devices_formats_and_models_simulate_cleanly():
    for model_id in MODEL_CATALOG:
        for device_id in DEVICE_ORDER:
            for quant_id in QUANT_ORDER:
                res = simulate_edge_quant(
                    {"model": model_id, "device": device_id, "quant_format": quant_id}
                )
                assert res["model"]["id"] == model_id
                assert res["device"]["id"] == device_id
                assert res["quant_format"]["id"] == quant_id
                assert res["memory"]["total_ram_gb"] > 0.0
                assert res["quality"]["ppl_delta"] >= 0.0
                assert res["thermals_power"]["thermal_watts"] > 0.0
                assert res["verdict"]["code"] in {"PASS", "FAIL_OOM", "WARN_THERMAL", "WARN_QUALITY"}
                assert len(res["format_comparison"]) == 6
                assert len(res["device_comparison"]) == 5
                assert res["mode"] == "live_python_simulator"


def test_all_eight_edge_quant_invariants():
    receipt = verify_edge_quant_suite(write_receipt=False)
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])

    # Direct behavioral checks
    m4_fp16 = simulate_edge_quant({"model": "8b", "device": "apple_m4_max", "quant_format": "fp16"})
    m4_q4 = simulate_edge_quant({"model": "8b", "device": "apple_m4_max", "quant_format": "gguf_q4_k_m"})
    m4_q2 = simulate_edge_quant({"model": "8b", "device": "apple_m4_max", "quant_format": "q2_k"})
    assert m4_fp16["memory"]["total_ram_gb"] > m4_q4["memory"]["total_ram_gb"] > m4_q2["memory"]["total_ram_gb"]
    assert m4_fp16["quality"]["ppl_delta"] < m4_q4["quality"]["ppl_delta"] < m4_q2["quality"]["ppl_delta"]
    assert m4_q4["performance"]["decode_tps"] > m4_fp16["performance"]["decode_tps"] > 0.0

    iphone_oom = simulate_edge_quant({"model": "14b", "device": "iphone_16_pro", "quant_format": "fp16"})
    assert iphone_oom["memory"]["oom"] is True
    assert iphone_oom["verdict"]["code"] == "FAIL_OOM"
    assert iphone_oom["performance"]["decode_tps"] == 0.0

    ctx2k = simulate_edge_quant({"context_length": 2048, "kv_precision": "fp16"})
    ctx16k = simulate_edge_quant({"context_length": 16384, "kv_precision": "fp16"})
    ctx16k_int4 = simulate_edge_quant({"context_length": 16384, "kv_precision": "int4"})
    assert ctx16k["memory"]["kv_cache_gb"] > ctx2k["memory"]["kv_cache_gb"] * 7.5
    assert ctx16k_int4["memory"]["kv_cache_gb"] < ctx16k["memory"]["kv_cache_gb"] * 0.30

    hot_phone = simulate_edge_quant(
        {"model": "3b", "device": "iphone_16_pro", "quant_format": "gguf_q4_k_m", "ambient_temp_c": 45.0}
    )
    assert hot_phone["thermals_power"]["thermal_throttled"] is True
    assert hot_phone["verdict"]["code"] == "WARN_THERMAL"


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_edge_quant("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_edge_quant({"unknown_knob": 42})

    with pytest.raises(KeyError):
        simulate_edge_quant({"model": "70b_unknown"})

    with pytest.raises(KeyError):
        simulate_edge_quant({"device": "quantum_npu_9000"})

    with pytest.raises(KeyError):
        simulate_edge_quant({"quant_format": "int1_ternary"})

    with pytest.raises(KeyError):
        simulate_edge_quant({"kv_precision": "fp4"})

    for bad_num in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            simulate_edge_quant({"calibration_quality": bad_num})
        with pytest.raises(ValueError):
            simulate_edge_quant({"ambient_temp_c": bad_num})

    # Huge integers (10**400) must raise ValueError, never unhandled OverflowError
    with pytest.raises(ValueError):
        simulate_edge_quant({"calibration_quality": 10**400})
    with pytest.raises(ValueError):
        simulate_edge_quant({"ambient_temp_c": 10**400})
    with pytest.raises(ValueError):
        simulate_edge_quant({"context_length": 10**400})

    for bad_range_cfg in (
        {"context_length": 128},
        {"context_length": 65536},
        {"batch_size": 0},
        {"batch_size": 16},
        {"calibration_quality": 0.10},
        {"calibration_quality": 1.10},
        {"ambient_temp_c": 5.0},
        {"ambient_temp_c": 70.0},
    ):
        with pytest.raises(ValueError):
            simulate_edge_quant(bad_range_cfg)

    for bad_type_cfg in (
        {"context_length": True},
        {"batch_size": False},
        {"calibration_quality": True},
        {"ambient_temp_c": False},
        {"context_length": 4096.5},
        {"ambient_temp_c": "25"},
    ):
        with pytest.raises(TypeError):
            simulate_edge_quant(bad_type_cfg)


def test_receipt_signing_determinism_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "edge_quant_receipt.json"
    rc = edge_quant_main(["--verify-all", "--out", str(out_file)])
    assert rc == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["quant_formats_total"] == 6
    assert receipt["devices_total"] == 5
    assert receipt["models_total"] == 4
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free signing
    out_file_2 = tmp_path / "edge_quant_receipt_2.json"
    assert edge_quant_main(["--verify-all", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["receipt_sha256"] == receipt["receipt_sha256"]

    # CLI --verify-receipt passes on valid file
    assert edge_quant_main(["--verify-receipt", str(out_file)]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["devices_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert edge_quant_main(["--verify-receipt", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert edge_quant_main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert edge_quant_main(["--verify-receipt", str(bad_json)]) == 1

    # --list prints valid JSON
    capsys.readouterr()
    assert edge_quant_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["quant_formats"]) == 6
    assert len(listed["devices"]) == 5
    assert len(listed["models"]) == 4

    # Default CLI prints default simulation JSON
    capsys.readouterr()
    assert edge_quant_main([]) == 0
    default_out = json.loads(capsys.readouterr().out)
    assert default_out["model"]["id"] == "8b"
    assert default_out["device"]["id"] == "snapdragon_x_elite"
    assert default_out["quant_format"]["id"] == "gguf_q4_k_m"

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"k": "v", "n": 42})
    assert verify_receipt(signed) is True
    assert verify_receipt({"receipt_sha256": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["receipt_sha256"] == receipt["receipt_sha256"]


def test_edge_quant_html_hygiene_and_dual_mode():
    receipt = verify_edge_quant_suite(write_receipt=False)
    html_out = build_edge_quant_html(page_shell, receipt=receipt)

    assert 'fetch("runtime-mode.json")' in html_out
    assert "assets/runtime-mode.json" not in html_out
    assert "/api/edge-quant/simulate" in html_out
    assert "Everyday Mental Model" in html_out
    assert 'id="eq-svg-pareto"' in html_out
    assert 'id="eq-svg-tps"' in html_out
    assert html_out.count('<svg class="sd-svg"') >= 2
    assert "kit/tokens.css" in html_out
    assert "var(--on-rust)" in html_out
    assert receipt["receipt_sha256"] in html_out

    for dev in DEVICE_CATALOG.values():
        assert dev["name"] in html_out
    for q in QUANT_CATALOG.values():
        assert q["name"] in html_out

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
            f"Found banned cliche '{cliche}' in edge quant lab HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


def test_python_and_js_edge_quant_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = build_edge_quant_html(page_shell)
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateEdgeQuantStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateEdgeQuantStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        {"model": "8b", "device": "snapdragon_x_elite", "quant_format": "gguf_q4_k_m"},
        {"model": "14b", "device": "apple_m4_max", "quant_format": "fp16", "context_length": 8192},
        {"model": "14b", "device": "iphone_16_pro", "quant_format": "fp16"},
        {"model": "3b", "device": "iphone_16_pro", "quant_format": "gguf_q4_k_m", "ambient_temp_c": 45.0},
        {"model": "3b", "device": "jetson_orin_nano", "quant_format": "awq_int4", "batch_size": 4},
        {"model": "1b", "device": "rpi5_ai_hat", "quant_format": "int8_q8_0", "kv_precision": "int8"},
        {
            "model": "8b",
            "device": "apple_m4_max",
            "quant_format": "gptq_int4",
            "context_length": 16384,
            "kv_precision": "int4",
            "calibration_quality": 0.55,
        },
        {
            "model": "14b",
            "device": "snapdragon_x_elite",
            "quant_format": "q2_k",
            "context_length": 2048,
            "batch_size": 2,
            "calibration_quality": 0.35,
            "ambient_temp_c": 38.0,
        },
        {
            "model": "1b",
            "device": "iphone_16_pro",
            "quant_format": "awq_int4",
            "context_length": 512,
            "kv_precision": "int4",
            "ambient_temp_c": 15.0,
        },
    ]

    harness = (
        f"const QUANT_CATALOG = {json.dumps(QUANT_CATALOG)};\n"
        f"const DEVICE_CATALOG = {json.dumps(DEVICE_CATALOG)};\n"
        f"const MODEL_CATALOG = {json.dumps(MODEL_CATALOG)};\n"
        f"const KV_PRECISION_CATALOG = {json.dumps(KV_PRECISION_CATALOG)};\n"
        f"const QUANT_ORDER = {json.dumps(list(QUANT_ORDER))};\n"
        f"const DEVICE_ORDER = {json.dumps(list(DEVICE_ORDER))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateEdgeQuantStatic(c));\n"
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
        py_res = simulate_edge_quant(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["verdict"]["code"] == py_res["verdict"]["code"]
        assert js_res["verdict"]["pass_all"] == py_res["verdict"]["pass_all"]
        assert js_res["memory"]["oom"] == py_res["memory"]["oom"]
        assert js_res["performance"]["bottleneck"] == py_res["performance"]["bottleneck"]
        assert js_res["thermals_power"]["thermal_throttled"] == py_res["thermals_power"]["thermal_throttled"]
        assert js_res["thermals_power"]["power_profile"] == py_res["thermals_power"]["power_profile"]

        for section in ("memory", "quality", "performance", "thermals_power"):
            for k, py_val in py_res[section].items():
                js_val = js_res[section][k]
                if py_val is None:
                    assert js_val is None, f"Expected null for {section}.{k}, got {js_val}"
                elif isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    assert abs(js_val - py_val) <= 0.02, (
                        f"Drift in {section}.{k} for {cfg}: py={py_val} vs js={js_val}"
                    )

        assert len(js_res["format_comparison"]) == len(py_res["format_comparison"]) == 6
        for py_pt, js_pt in zip(py_res["format_comparison"], js_res["format_comparison"]):
            assert js_pt["quant_id"] == py_pt["quant_id"]
            assert js_pt["oom"] == py_pt["oom"]
            assert js_pt["verdict"] == py_pt["verdict"]
            for k in ("total_ram_gb", "ppl_delta", "decode_tps", "thermal_watts"):
                assert abs(js_pt[k] - py_pt[k]) <= 0.02, (
                    f"Format comparison drift in {k} ({py_pt['quant_id']}) for {cfg}: py={py_pt[k]} vs js={js_pt[k]}"
                )
