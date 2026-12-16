"""Unit, invariant, edge-case, CLI, HTML/SVG hygiene, and Node.js Python<->JS parity tests for Track 1 (GPU Kernel Fusion, FlashAttention-3 & PagedAttention Memory-Layout Lab)."""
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
from kernel_fusion_page import build_kernel_fusion_html, render_kernel_fusion_page

from ai_jobs.kernel_fusion_lab import (
    DEFAULT_CONFIG,
    ENGINE_CATALOG,
    ENGINE_ORDER,
    GPU_CATALOG,
    GPU_ORDER,
    PRECISION_CATALOG,
    PRECISION_ORDER,
    RECEIPT_PATH,
    SCHEMA_VERSION,
    SUITE_NAME,
    list_kernel_fusion_catalog,
    load_or_run_receipt,
    run_kernel_fusion_suite,
    sign_receipt,
    simulate_kernel_fusion,
    verify_receipt,
)
from ai_jobs.kernel_fusion_lab import (
    main as kernel_fusion_main,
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


def test_list_kernel_fusion_catalog_returns_deep_copies():
    listed = list_kernel_fusion_catalog()
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "kernel-fusion-flash3-paged-lab"
    assert RECEIPT_PATH.name == "kernel_fusion_receipt.json"

    assert set(listed["engines"].keys()) == {
        "naive_sdpa_hbm",
        "flash_attention_2_tiled",
        "flash_attention_3_fp8_async",
        "paged_attention_vllm",
        "ring_attention_seq_parallel",
    }
    assert set(listed["gpus"].keys()) == {"h100_sxm5", "h200_sxm", "b200_sxm", "l40s_pcie"}
    assert set(listed["precisions"].keys()) == {"bf16", "fp8_e4m3"}
    assert listed["engine_order"] == list(ENGINE_ORDER)
    assert listed["gpu_order"] == list(GPU_ORDER)
    assert listed["precision_order"] == list(PRECISION_ORDER)

    # Mutating returned copies must not mutate module constants
    listed["engines"]["flash_attention_3_fp8_async"]["fp8_compute_eff"] = -99.0
    listed["gpus"]["h100_sxm5"]["hbm_gb"] = 1.0
    listed["precisions"]["fp8_e4m3"]["bytes_per_elem"] = 99.0
    listed["default_config"]["seq_len"] = 1024
    assert ENGINE_CATALOG["flash_attention_3_fp8_async"]["fp8_compute_eff"] == 0.68
    assert GPU_CATALOG["h100_sxm5"]["hbm_gb"] == 80.0
    assert PRECISION_CATALOG["fp8_e4m3"]["bytes_per_elem"] == 1.0
    assert DEFAULT_CONFIG["seq_len"] == 16384


def test_all_engines_gpus_and_precisions_simulate_cleanly():
    valid_verdicts = {"PASS", "FAIL_HBM_OOM", "WARN_QUADRATIC_HBM_WALL", "WARN_NO_TMA_FALLBACK"}
    for eid in ENGINE_ORDER:
        for gid in GPU_ORDER:
            for pid in PRECISION_ORDER:
                res = simulate_kernel_fusion({"engine_id": eid, "gpu_id": gid, "precision": pid})
                assert res["engine"]["id"] == eid
                assert res["gpu"]["id"] == gid
                assert res["precision_spec"]["id"] == pid
                assert res["compute_io"]["hbm_bytes_gb"] > 0.0
                assert res["compute_io"]["achieved_tflops"] > 0.0
                assert 0.0 < res["compute_io"]["mfu_pct"] <= 100.0
                assert res["compute_io"]["latency_ms"] > 0.0
                assert res["compute_io"]["arithmetic_intensity"] > 0.0
                assert res["verdict"]["code"] in valid_verdicts
                assert len(res["engine_comparison"]) == 5
                assert len(res["gpu_comparison"]) == 4
                assert set(res["seq_curves"].keys()) == set(ENGINE_ORDER)
                assert res["mode"] == "live_python_simulator"


def test_all_eight_kernel_fusion_invariants():
    receipt = run_kernel_fusion_suite(write_receipt=False)
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])

    # Direct behavioral verification: FlashAttention HBM IO << Naive SDPA
    naive = simulate_kernel_fusion({"engine_id": "naive_sdpa_hbm", "seq_len": 16384, "precision": "bf16"})
    fa3 = simulate_kernel_fusion({"engine_id": "flash_attention_3_fp8_async", "seq_len": 16384, "precision": "bf16"})
    assert naive["compute_io"]["hbm_bytes_gb"] > fa3["compute_io"]["hbm_bytes_gb"] * 100.0

    # FA3 FP8 > FA2 BF16 on H100 and B200
    for gid in ("h100_sxm5", "b200_sxm"):
        fa3_fp8 = simulate_kernel_fusion({"engine_id": "flash_attention_3_fp8_async", "gpu_id": gid, "precision": "fp8_e4m3", "seq_len": 16384})
        fa2_bf16 = simulate_kernel_fusion({"engine_id": "flash_attention_2_tiled", "gpu_id": gid, "precision": "bf16", "seq_len": 16384})
        assert fa3_fp8["compute_io"]["achieved_tflops"] > fa2_bf16["compute_io"]["achieved_tflops"]
        assert fa3_fp8["compute_io"]["latency_ms"] < fa2_bf16["compute_io"]["latency_ms"]


def test_edge_cases_oom_gqa_paged_fp8_and_tma_fallback():
    # Naive SDPA OOMs at 32k on H100 80GB while FA3 and Ring survive
    naive_oom = simulate_kernel_fusion({"engine_id": "naive_sdpa_hbm", "gpu_id": "h100_sxm5", "precision": "bf16", "seq_len": 32768})
    assert naive_oom["memory_layout"]["oom"] is True
    assert naive_oom["verdict"]["code"] == "FAIL_HBM_OOM"
    assert naive_oom["verdict"]["pass_all"] is False

    # Naive SDPA at 8192 on H200 141GB fits in HBM but triggers quadratic bottleneck warning
    naive_warn = simulate_kernel_fusion({"engine_id": "naive_sdpa_hbm", "gpu_id": "h200_sxm", "precision": "bf16", "seq_len": 8192})
    assert naive_warn["memory_layout"]["oom"] is False
    assert naive_warn["verdict"]["code"] == "WARN_QUADRATIC_HBM_WALL"

    # FA3 on L40S triggers WARN_NO_TMA_FALLBACK (fits in 48GB at 8k)
    l40s_fa3 = simulate_kernel_fusion({"engine_id": "flash_attention_3_fp8_async", "gpu_id": "l40s_pcie", "precision": "fp8_e4m3", "seq_len": 8192})
    assert l40s_fa3["memory_layout"]["oom"] is False
    assert l40s_fa3["verdict"]["code"] == "WARN_NO_TMA_FALLBACK"

    # GQA ratio 8 cuts KV memory by exact 8x vs MHA ratio 1
    mha = simulate_kernel_fusion({"num_heads": 64, "gqa_ratio": 1, "seq_len": 16384, "precision": "bf16"})
    gqa8 = simulate_kernel_fusion({"num_heads": 64, "gqa_ratio": 8, "seq_len": 16384, "precision": "bf16"})
    assert abs((mha["memory_layout"]["kv_active_model_gb"] / gqa8["memory_layout"]["kv_active_model_gb"]) - 8.0) <= 0.01

    # PagedAttention block_size_tokens: smaller block -> lower waste, larger block -> slightly higher TFLOPS
    p16 = simulate_kernel_fusion({"engine_id": "paged_attention_vllm", "seq_len": 2048, "block_size_tokens": 16})
    p64 = simulate_kernel_fusion({"engine_id": "paged_attention_vllm", "seq_len": 2048, "block_size_tokens": 64})
    assert p16["memory_layout"]["active_kv_waste_pct"] < p64["memory_layout"]["active_kv_waste_pct"] < 4.0
    assert p64["compute_io"]["achieved_tflops"] >= p16["compute_io"]["achieved_tflops"]

    # Boundary sequence lengths and head_dims
    lo = simulate_kernel_fusion({"seq_len": 1024, "head_dim": 64, "num_heads": 16, "gqa_ratio": 1, "block_size_tokens": 16})
    hi = simulate_kernel_fusion({"engine_id": "ring_attention_seq_parallel", "seq_len": 262144, "head_dim": 256, "num_heads": 128, "gqa_ratio": 8, "block_size_tokens": 64})
    assert hi["compute_io"]["hbm_bytes_gb"] > lo["compute_io"]["hbm_bytes_gb"]
    assert hi["compute_io"]["latency_ms"] > lo["compute_io"]["latency_ms"]


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_kernel_fusion("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_kernel_fusion({"unknown_param": 1})

    with pytest.raises(KeyError):
        simulate_kernel_fusion({"engine_id": "flash_attention_99"})

    with pytest.raises(KeyError):
        simulate_kernel_fusion({"gpu_id": "a100_pcie"})

    with pytest.raises(KeyError):
        simulate_kernel_fusion({"precision": "fp4_nv"})

    for bad_range_cfg in (
        {"seq_len": 512},
        {"seq_len": 524288},
        {"num_heads": 8},
        {"num_heads": 256},
        {"head_dim": 96},
        {"gqa_ratio": 2},
        {"block_size_tokens": 128},
    ):
        with pytest.raises(ValueError):
            simulate_kernel_fusion(bad_range_cfg)

    for bad_type_cfg in (
        {"seq_len": True},
        {"num_heads": False},
        {"seq_len": 4096.5},
        {"head_dim": "128"},
        {"gqa_ratio": True},
        {"block_size_tokens": 32.0},
    ):
        with pytest.raises(TypeError):
            simulate_kernel_fusion(bad_type_cfg)


def test_receipt_signing_determinism_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "kernel_fusion_receipt.json"
    assert kernel_fusion_main(["--write", "--out", str(out_file)]) == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["engines_total"] == 5
    assert receipt["gpus_total"] == 4
    assert receipt["precisions_total"] == 2
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free SHA-256 signature
    out_file_2 = tmp_path / "kernel_fusion_receipt_2.json"
    assert kernel_fusion_main(["--write", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["signature"] == receipt["signature"]

    # CLI --verify passes on valid file and on committed repo receipt
    assert kernel_fusion_main(["--verify", str(out_file)]) == 0
    assert kernel_fusion_main(["--verify"]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["engines_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert kernel_fusion_main(["--verify", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert kernel_fusion_main(["--verify", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert kernel_fusion_main(["--verify", str(bad_json)]) == 1

    # --json and --list output valid JSON
    capsys.readouterr()
    assert kernel_fusion_main(["--json"]) == 0
    sim_out = json.loads(capsys.readouterr().out)
    assert sim_out["engine"]["id"] == DEFAULT_CONFIG["engine_id"]

    assert kernel_fusion_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["engines"]) == 5

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"a": 1, "b": "two"})
    assert verify_receipt(signed) is True
    assert verify_receipt({"signature": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["signature"] == receipt["signature"]


def test_render_kernel_fusion_page_html_svg_zero_cliche_and_zero_external_assets():
    receipt = run_kernel_fusion_suite(write_receipt=False)

    nav_fn = lambda active="": f'<nav data-active="{active}">Nav</nav>'
    footer_fn = lambda: "<footer>Footer</footer>"
    rendered = render_kernel_fusion_page(nav_fn, footer_fn, receipt=receipt)
    shelled = build_kernel_fusion_html(page_shell, receipt=receipt)

    for html_out in (rendered, shelled):
        assert 'fetch("runtime-mode.json")' in html_out
        assert "assets/runtime-mode.json" not in html_out
        assert "/api/kernel-fusion/simulate" in html_out
        assert "Everyday Mental Model" in html_out
        assert "5-Rung Why-Ladder" in html_out
        for rung_n in range(1, 6):
            assert f"Rung {rung_n}" in html_out
        assert 'id="kf-svg-hbm"' in html_out
        assert 'id="kf-svg-tflops"' in html_out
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

        for eng in ENGINE_CATALOG.values():
            assert eng["name"] in html_out

        inspector = _HtmlInspector()
        inspector.feed(html_out)
        visible_text = " ".join(inspector.text_chunks).lower()
        for cliche in BANNED_CLICHES:
            assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
                f"Found banned cliche '{cliche}' in kernel fusion lab HTML"
            )
        for tag, ref in inspector.refs:
            if tag in ("link", "script", "img"):
                assert not ref.startswith(("http://", "https://")), (
                    f"Found external CDN asset <{tag}> {ref}"
                )


def test_python_and_js_kernel_fusion_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = render_kernel_fusion_page(lambda: "<nav/>", lambda: "<footer/>")
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateKernelFusionStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateKernelFusionStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        DEFAULT_CONFIG,
        {"engine_id": "naive_sdpa_hbm", "gpu_id": "h100_sxm5", "precision": "bf16", "seq_len": 16384, "head_dim": 128, "num_heads": 64, "gqa_ratio": 8, "block_size_tokens": 32},
        {"engine_id": "naive_sdpa_hbm", "gpu_id": "h100_sxm5", "precision": "bf16", "seq_len": 32768, "head_dim": 128, "num_heads": 64, "gqa_ratio": 1, "block_size_tokens": 16},
        {"engine_id": "flash_attention_2_tiled", "gpu_id": "h200_sxm", "precision": "bf16", "seq_len": 65536, "head_dim": 64, "num_heads": 32, "gqa_ratio": 4, "block_size_tokens": 32},
        {"engine_id": "flash_attention_3_fp8_async", "gpu_id": "b200_sxm", "precision": "fp8_e4m3", "seq_len": 131072, "head_dim": 128, "num_heads": 128, "gqa_ratio": 8, "block_size_tokens": 64},
        {"engine_id": "flash_attention_3_fp8_async", "gpu_id": "l40s_pcie", "precision": "fp8_e4m3", "seq_len": 8192, "head_dim": 128, "num_heads": 32, "gqa_ratio": 4, "block_size_tokens": 32},
        {"engine_id": "paged_attention_vllm", "gpu_id": "h200_sxm", "precision": "bf16", "seq_len": 4096, "head_dim": 128, "num_heads": 64, "gqa_ratio": 8, "block_size_tokens": 16},
        {"engine_id": "paged_attention_vllm", "gpu_id": "h100_sxm5", "precision": "fp8_e4m3", "seq_len": 32768, "head_dim": 256, "num_heads": 48, "gqa_ratio": 4, "block_size_tokens": 64},
        {"engine_id": "ring_attention_seq_parallel", "gpu_id": "h100_sxm5", "precision": "fp8_e4m3", "seq_len": 262144, "head_dim": 128, "num_heads": 64, "gqa_ratio": 8, "block_size_tokens": 32},
    ]

    harness = (
        f"const ENGINE_CATALOG = {json.dumps(ENGINE_CATALOG)};\n"
        f"const GPU_CATALOG = {json.dumps(GPU_CATALOG)};\n"
        f"const PRECISION_CATALOG = {json.dumps(PRECISION_CATALOG)};\n"
        f"const ENGINE_ORDER = {json.dumps(list(ENGINE_ORDER))};\n"
        f"const GPU_ORDER = {json.dumps(list(GPU_ORDER))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        "const REF_MODEL_LAYERS = 64;\n"
        "const CONTIGUOUS_KV_WASTE_PCT = 64.5;\n"
        "const CUDA_RUNTIME_OVERHEAD_GB = 2.0;\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateKernelFusionStatic(c));\n"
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
        py_res = simulate_kernel_fusion(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["verdict"]["code"] == py_res["verdict"]["code"]
        assert js_res["verdict"]["pass_all"] == py_res["verdict"]["pass_all"]
        assert js_res["compute_io"]["regime"] == py_res["compute_io"]["regime"]
        assert js_res["memory_layout"]["oom"] == py_res["memory_layout"]["oom"]

        for section in ("compute_io", "memory_layout"):
            for k, py_val in py_res[section].items():
                js_val = js_res[section][k]
                if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    assert abs(js_val - py_val) <= 0.02, (
                        f"Drift in {section}.{k} for {cfg}: py={py_val} vs js={js_val}"
                    )

        assert len(js_res["engine_comparison"]) == len(py_res["engine_comparison"]) == 5
        assert len(js_res["gpu_comparison"]) == len(py_res["gpu_comparison"]) == 4
        assert set(js_res["seq_curves"].keys()) == set(py_res["seq_curves"].keys()) == set(ENGINE_ORDER)
