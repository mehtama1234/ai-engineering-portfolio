"""Unit, invariant, monotonicity, edge-case, CLI, HTML/SVG hygiene, and Node.js Python<->JS parity tests for Track 3 (Multimodal Vision-Language Tokenization, Dynamic Resolution & Video-Stream Serving Lab)."""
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
from multimodal_vlm_page import build_multimodal_vlm_html, render_multimodal_vlm_page

from ai_jobs.multimodal_vlm_lab import (
    DEFAULT_CONFIG,
    GPU_CATALOG,
    GPU_ORDER,
    PIPELINE_CATALOG,
    PIPELINE_ORDER,
    RECEIPT_PATH,
    SCHEMA_VERSION,
    SUITE_NAME,
    WORKLOAD_CATALOG,
    WORKLOAD_ORDER,
    list_multimodal_vlm_catalog,
    load_or_run_receipt,
    run_multimodal_vlm_suite,
    sign_receipt,
    simulate_multimodal_vlm,
    verify_receipt,
)
from ai_jobs.multimodal_vlm_lab import (
    main as multimodal_vlm_main,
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


def test_list_multimodal_vlm_catalog_returns_deep_copies():
    listed = list_multimodal_vlm_catalog()
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "multimodal-vlm-tokenization-video-lab"
    assert RECEIPT_PATH.name == "multimodal_vlm_receipt.json"

    assert set(listed["pipelines"].keys()) == {
        "fixed_crop_vit_336",
        "anyres_tiled_llava",
        "native_dynamic_rope_qwen2vl",
        "perceiver_resampler_64tok",
        "temporal_pooling_video_stream",
    }
    assert set(listed["workloads"].keys()) == {
        "dense_ocr_document",
        "ui_screenshot_agent",
        "medical_radiology_4k",
        "live_video_30fps_qa",
    }
    assert set(listed["gpus"].keys()) == {
        "h100_80gb_vllm",
        "l40s_48gb_trt",
        "a100_80gb_sglang",
        "edge_orin_64gb",
    }
    assert listed["pipeline_order"] == list(PIPELINE_ORDER)
    assert listed["workload_order"] == list(WORKLOAD_ORDER)
    assert listed["gpu_order"] == list(GPU_ORDER)

    # Mutating returned copies must not mutate module constants
    listed["pipelines"]["native_dynamic_rope_qwen2vl"]["arch_fidelity"] = -1.0
    listed["workloads"]["dense_ocr_document"]["min_ocr_retention_pct"] = 0.0
    listed["gpus"]["h100_80gb_vllm"]["hbm_gb"] = 1.0
    listed["default_config"]["image_width"] = 336
    assert PIPELINE_CATALOG["native_dynamic_rope_qwen2vl"]["arch_fidelity"] == 0.99
    assert WORKLOAD_CATALOG["dense_ocr_document"]["min_ocr_retention_pct"] == 82.0
    assert GPU_CATALOG["h100_80gb_vllm"]["hbm_gb"] == 80.0
    assert DEFAULT_CONFIG["image_width"] == 1920


def test_all_pipelines_workloads_and_gpus_simulate_cleanly():
    valid_codes = {"PASS", "FAIL_HBM_OOM", "WARN_LOW_DETAIL_RETENTION", "WARN_TTFT_SLO_EXCEEDED"}
    valid_statuses = {"PASS", "WARN", "FAIL"}
    for pid in PIPELINE_ORDER:
        for wid in WORKLOAD_ORDER:
            for gid in GPU_ORDER:
                res = simulate_multimodal_vlm({"pipeline_id": pid, "workload_id": wid, "gpu_profile": gid})
                assert res["pipeline"]["id"] == pid
                assert res["workload"]["id"] == wid
                assert res["gpu"]["id"] == gid
                assert res["tokenization"]["raw_visual_patches"] > 0
                assert res["tokenization"]["compressed_visual_tokens"] > 0
                assert 0.0 < res["tokenization"]["ocr_retention_pct"] <= 100.0
                assert res["serving"]["vit_encoder_latency_ms"] > 0.0
                assert res["serving"]["llm_prefill_ttft_ms"] > 0.0
                assert res["serving"]["total_ttft_ms"] > 0.0
                assert res["serving"]["visual_kv_cache_gb"] > 0.0
                assert res["serving"]["effective_video_fps"] > 0.0
                assert res["serving"]["cost_per_1k_requests_usd"] > 0.0
                assert res["verdict"]["code"] in valid_codes
                assert res["verdict"]["status"] in valid_statuses
                assert len(res["pipeline_comparison"]) == 5
                assert len(res["gpu_comparison"]) == 4
                assert res["mode"] == "live_python_simulator"


def test_all_eight_multimodal_vlm_invariants():
    receipt = run_multimodal_vlm_suite(write_receipt=False)
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])


def test_monotonicity_resolution_fps_duration_patch_and_merge():
    # Resolution monotonicity for Dynamic 2D-RoPE vs flat tokens for Fixed-Crop
    res_pts = [(640, 480), (1280, 720), (1920, 1080), (3840, 2160)]
    dyn = [simulate_multimodal_vlm({"pipeline_id": "native_dynamic_rope_qwen2vl", "image_width": w, "image_height": h}) for w, h in res_pts]
    fix = [simulate_multimodal_vlm({"pipeline_id": "fixed_crop_vit_336", "image_width": w, "image_height": h}) for w, h in res_pts]
    for i in range(len(res_pts) - 1):
        assert dyn[i]["tokenization"]["raw_visual_patches"] < dyn[i + 1]["tokenization"]["raw_visual_patches"]
        assert dyn[i]["tokenization"]["compressed_visual_tokens"] < dyn[i + 1]["tokenization"]["compressed_visual_tokens"]
        assert dyn[i]["serving"]["total_ttft_ms"] < dyn[i + 1]["serving"]["total_ttft_ms"]
        assert dyn[i]["serving"]["visual_kv_cache_gb"] < dyn[i + 1]["serving"]["visual_kv_cache_gb"]
        assert fix[i]["tokenization"]["compressed_visual_tokens"] == fix[i + 1]["tokenization"]["compressed_visual_tokens"]
        assert fix[i]["tokenization"]["ocr_retention_pct"] > fix[i + 1]["tokenization"]["ocr_retention_pct"]

    # Video FPS & clip duration monotonicity
    fps_runs = [
        simulate_multimodal_vlm({"pipeline_id": "temporal_pooling_video_stream", "workload_id": "live_video_30fps_qa", "image_width": 1280, "image_height": 720, "video_fps": f, "clip_duration_sec": 20})
        for f in (2, 10, 20, 30)
    ]
    for i in range(len(fps_runs) - 1):
        assert fps_runs[i]["tokenization"]["frame_count"] < fps_runs[i + 1]["tokenization"]["frame_count"]
        assert fps_runs[i]["tokenization"]["compressed_visual_tokens"] < fps_runs[i + 1]["tokenization"]["compressed_visual_tokens"]
        assert fps_runs[i]["serving"]["visual_kv_cache_gb"] < fps_runs[i + 1]["serving"]["visual_kv_cache_gb"]
        assert fps_runs[i]["serving"]["total_ttft_ms"] < fps_runs[i + 1]["serving"]["total_ttft_ms"]

    # Token merge ratio monotonicity: higher merge -> fewer tokens, lower KV, lower TTFT, lower OCR retention
    merges = [
        simulate_multimodal_vlm({"pipeline_id": "native_dynamic_rope_qwen2vl", "token_merge_ratio": m})
        for m in (1.0, 1.5, 2.5, 4.0)
    ]
    for i in range(len(merges) - 1):
        assert merges[i]["tokenization"]["compressed_visual_tokens"] > merges[i + 1]["tokenization"]["compressed_visual_tokens"]
        assert merges[i]["serving"]["visual_kv_cache_gb"] > merges[i + 1]["serving"]["visual_kv_cache_gb"]
        assert merges[i]["serving"]["llm_prefill_ttft_ms"] > merges[i + 1]["serving"]["llm_prefill_ttft_ms"]
        assert merges[i]["tokenization"]["ocr_retention_pct"] > merges[i + 1]["tokenization"]["ocr_retention_pct"]

    # Patch size coarsening (14 -> 16 -> 28) reduces raw patches, tokens, TTFT, and OCR retention
    patches = [
        simulate_multimodal_vlm({"pipeline_id": "native_dynamic_rope_qwen2vl", "patch_size": ps})
        for ps in (14, 16, 28)
    ]
    for i in range(len(patches) - 1):
        assert patches[i]["tokenization"]["raw_visual_patches"] > patches[i + 1]["tokenization"]["raw_visual_patches"]
        assert patches[i]["tokenization"]["compressed_visual_tokens"] > patches[i + 1]["tokenization"]["compressed_visual_tokens"]
        assert patches[i]["serving"]["total_ttft_ms"] > patches[i + 1]["serving"]["total_ttft_ms"]
        assert patches[i]["tokenization"]["ocr_retention_pct"] > patches[i + 1]["tokenization"]["ocr_retention_pct"]


def test_oom_detail_retention_and_slo_tradeoffs():
    # Unpooled 30fps video on H100 triggers FAIL_HBM_OOM while Temporal Pooling survives
    oom_vid = simulate_multimodal_vlm({
        "pipeline_id": "native_dynamic_rope_qwen2vl",
        "workload_id": "live_video_30fps_qa",
        "gpu_profile": "h100_80gb_vllm",
        "image_width": 1280,
        "image_height": 720,
        "video_fps": 30,
        "clip_duration_sec": 20,
    })
    assert oom_vid["serving"]["oom"] is True
    assert oom_vid["verdict"]["status"] == "FAIL"
    assert oom_vid["verdict"]["code"] == "FAIL_HBM_OOM"
    assert oom_vid["verdict"]["pass_all"] is False

    safe_vid = simulate_multimodal_vlm({
        "pipeline_id": "temporal_pooling_video_stream",
        "workload_id": "live_video_30fps_qa",
        "gpu_profile": "h100_80gb_vllm",
        "image_width": 1280,
        "image_height": 720,
        "video_fps": 30,
        "clip_duration_sec": 20,
    })
    assert safe_vid["serving"]["oom"] is False
    assert safe_vid["verdict"]["pass_all"] is True

    # Fixed-Crop on 4K Radiology fits easily in HBM but fails detail retention floor
    fixed_4k = simulate_multimodal_vlm({
        "pipeline_id": "fixed_crop_vit_336",
        "workload_id": "medical_radiology_4k",
        "image_width": 3840,
        "image_height": 2160,
    })
    assert fixed_4k["serving"]["oom"] is False
    assert fixed_4k["verdict"]["status"] == "WARN"
    assert fixed_4k["verdict"]["code"] == "WARN_LOW_DETAIL_RETENTION"

    # Edge Orin on 1080p Dynamic 2D-RoPE OCR retains detail but exceeds TTFT SLO
    orin_slow = simulate_multimodal_vlm({
        "pipeline_id": "native_dynamic_rope_qwen2vl",
        "workload_id": "dense_ocr_document",
        "gpu_profile": "edge_orin_64gb",
        "image_width": 1920,
        "image_height": 1080,
        "token_merge_ratio": 1.0,
    })
    assert orin_slow["serving"]["oom"] is False
    assert orin_slow["verdict"]["status"] == "WARN"
    assert orin_slow["verdict"]["code"] == "WARN_TTFT_SLO_EXCEEDED"


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_multimodal_vlm("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_multimodal_vlm({"unknown_param": 1})

    with pytest.raises(KeyError):
        simulate_multimodal_vlm({"pipeline_id": "unknown_vlm"})

    with pytest.raises(KeyError):
        simulate_multimodal_vlm({"workload_id": "unknown_workload"})

    with pytest.raises(KeyError):
        simulate_multimodal_vlm({"gpu_profile": "rtx_4090"})

    for bad_range_cfg in (
        {"image_width": 100},
        {"image_width": 4096},
        {"image_height": 200},
        {"image_height": 4000},
        {"video_fps": -1},
        {"video_fps": 60},
        {"clip_duration_sec": -5},
        {"clip_duration_sec": 300},
        {"patch_size": 32},
        {"token_merge_ratio": 0.5},
        {"token_merge_ratio": 5.0},
        {"token_merge_ratio": float("nan")},
        {"token_merge_ratio": float("inf")},
    ):
        with pytest.raises(ValueError):
            simulate_multimodal_vlm(bad_range_cfg)

    for bad_type_cfg in (
        {"image_width": True},
        {"image_height": 1080.5},
        {"video_fps": False},
        {"clip_duration_sec": "10"},
        {"patch_size": True},
        {"patch_size": 14.0},
        {"token_merge_ratio": True},
        {"token_merge_ratio": "2.0"},
    ):
        with pytest.raises(TypeError):
            simulate_multimodal_vlm(bad_type_cfg)


def test_receipt_signing_determinism_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "multimodal_vlm_receipt.json"
    assert multimodal_vlm_main(["--write", "--out", str(out_file)]) == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["pipelines_total"] == 5
    assert receipt["workloads_total"] == 4
    assert receipt["gpus_total"] == 4
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free SHA-256 signature
    out_file_2 = tmp_path / "multimodal_vlm_receipt_2.json"
    assert multimodal_vlm_main(["--write", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["signature"] == receipt["signature"]

    # CLI --verify passes on valid file and committed repo receipt
    assert multimodal_vlm_main(["--verify", str(out_file)]) == 0
    assert multimodal_vlm_main(["--verify"]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["pipelines_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert multimodal_vlm_main(["--verify", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert multimodal_vlm_main(["--verify", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert multimodal_vlm_main(["--verify", str(bad_json)]) == 1

    # --json and --list output valid JSON
    capsys.readouterr()
    assert multimodal_vlm_main(["--json"]) == 0
    sim_out = json.loads(capsys.readouterr().out)
    assert sim_out["pipeline"]["id"] == DEFAULT_CONFIG["pipeline_id"]

    assert multimodal_vlm_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["pipelines"]) == 5

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"a": 1, "b": "two"})
    assert verify_receipt(signed) is True
    assert verify_receipt({"signature": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["signature"] == receipt["signature"]


def test_render_multimodal_vlm_page_html_svg_zero_cliche_and_zero_external_assets():
    receipt = run_multimodal_vlm_suite(write_receipt=False)

    nav_fn = lambda active="": f'<nav data-active="{active}">Nav</nav>'
    footer_fn = lambda: "<footer>Footer</footer>"
    rendered = render_multimodal_vlm_page(nav_fn, footer_fn, receipt=receipt)
    shelled = build_multimodal_vlm_html(page_shell, receipt=receipt)

    for html_out in (rendered, shelled):
        assert 'fetch("runtime-mode.json")' in html_out
        assert "assets/runtime-mode.json" not in html_out
        assert "/api/multimodal-vlm/simulate" in html_out
        assert "Everyday Mental Model" in html_out
        assert "5-Rung Why-Ladder" in html_out
        for rung_n in range(1, 6):
            assert f"Rung {rung_n}" in html_out
        assert 'id="mv-svg-tokens-ttft"' in html_out
        assert 'id="mv-svg-pareto"' in html_out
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
                f"Found banned cliche '{cliche}' in multimodal VLM lab HTML"
            )
        for tag, ref in inspector.refs:
            if tag in ("link", "script", "img"):
                assert not ref.startswith(("http://", "https://")), (
                    f"Found external CDN asset <{tag}> {ref}"
                )


def test_python_and_js_multimodal_vlm_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = render_multimodal_vlm_page(lambda: "<nav/>", lambda: "<footer/>")
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateMultimodalVlmStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateMultimodalVlmStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        DEFAULT_CONFIG,
        {"pipeline_id": "fixed_crop_vit_336", "workload_id": "dense_ocr_document", "gpu_profile": "h100_80gb_vllm", "image_width": 1920, "image_height": 1080, "video_fps": 0, "clip_duration_sec": 0, "patch_size": 14, "token_merge_ratio": 2.0},
        {"pipeline_id": "anyres_tiled_llava", "workload_id": "ui_screenshot_agent", "gpu_profile": "l40s_48gb_trt", "image_width": 1920, "image_height": 1080, "video_fps": 0, "clip_duration_sec": 0, "patch_size": 14, "token_merge_ratio": 1.5},
        {"pipeline_id": "native_dynamic_rope_qwen2vl", "workload_id": "medical_radiology_4k", "gpu_profile": "h100_80gb_vllm", "image_width": 3840, "image_height": 2160, "video_fps": 0, "clip_duration_sec": 0, "patch_size": 14, "token_merge_ratio": 1.0},
        {"pipeline_id": "native_dynamic_rope_qwen2vl", "workload_id": "live_video_30fps_qa", "gpu_profile": "h100_80gb_vllm", "image_width": 1280, "image_height": 720, "video_fps": 30, "clip_duration_sec": 20, "patch_size": 14, "token_merge_ratio": 2.0},
        {"pipeline_id": "perceiver_resampler_64tok", "workload_id": "live_video_30fps_qa", "gpu_profile": "edge_orin_64gb", "image_width": 1280, "image_height": 720, "video_fps": 10, "clip_duration_sec": 15, "patch_size": 16, "token_merge_ratio": 2.0},
        {"pipeline_id": "temporal_pooling_video_stream", "workload_id": "live_video_30fps_qa", "gpu_profile": "a100_80gb_sglang", "image_width": 1280, "image_height": 720, "video_fps": 30, "clip_duration_sec": 20, "patch_size": 14, "token_merge_ratio": 2.0},
        {"pipeline_id": "temporal_pooling_video_stream", "workload_id": "dense_ocr_document", "gpu_profile": "l40s_48gb_trt", "image_width": 2560, "image_height": 1440, "video_fps": 0, "clip_duration_sec": 0, "patch_size": 28, "token_merge_ratio": 3.5},
        {"pipeline_id": "anyres_tiled_llava", "workload_id": "medical_radiology_4k", "gpu_profile": "edge_orin_64gb", "image_width": 3840, "image_height": 2160, "video_fps": 0, "clip_duration_sec": 0, "patch_size": 16, "token_merge_ratio": 4.0},
    ]

    harness = (
        f"const PIPELINE_CATALOG = {json.dumps(PIPELINE_CATALOG)};\n"
        f"const WORKLOAD_CATALOG = {json.dumps(WORKLOAD_CATALOG)};\n"
        f"const GPU_CATALOG = {json.dumps(GPU_CATALOG)};\n"
        f"const PIPELINE_ORDER = {json.dumps(list(PIPELINE_ORDER))};\n"
        f"const WORKLOAD_ORDER = {json.dumps(list(WORKLOAD_ORDER))};\n"
        f"const GPU_ORDER = {json.dumps(list(GPU_ORDER))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        "const KV_BYTES_PER_TOKEN_BATCH = 2621440.0;\n"
        "const CUDA_RUNTIME_OVERHEAD_GB = 1.8;\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateMultimodalVlmStatic(c));\n"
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
        py_res = simulate_multimodal_vlm(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["verdict"]["status"] == py_res["verdict"]["status"]
        assert js_res["verdict"]["code"] == py_res["verdict"]["code"]
        assert js_res["verdict"]["pass_all"] == py_res["verdict"]["pass_all"]
        assert js_res["serving"]["oom"] == py_res["serving"]["oom"]

        for section in ("tokenization", "serving"):
            for k, py_val in py_res[section].items():
                js_val = js_res[section][k]
                if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    tol = 1 if k == "compressed_visual_tokens" else 0.02
                    assert abs(js_val - py_val) <= tol, (
                        f"Drift in {section}.{k} for {cfg}: py={py_val} vs js={js_val}"
                    )

        assert len(js_res["pipeline_comparison"]) == len(py_res["pipeline_comparison"]) == 5
        assert len(js_res["gpu_comparison"]) == len(py_res["gpu_comparison"]) == 4
