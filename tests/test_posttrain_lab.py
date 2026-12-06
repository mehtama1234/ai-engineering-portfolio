"""Tests for Track 1: Post-Training, LoRA/QLoRA & DPO/GRPO Alignment Lab."""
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
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

from build_site import page_shell
from posttrain_page import build_posttrain_html
from verify_site import BANNED_CLICHES

from ai_jobs.posttrain_lab import (
    DEFAULT_CONFIG,
    GIB,
    GPU_CATALOG,
    METHOD_CATALOG,
    MODEL_CATALOG,
    OPTIMIZER_CATALOG,
    list_profiles,
    load_or_run_receipt,
    sign_receipt,
    simulate_posttrain,
    verify_posttrain_suite,
    verify_receipt,
)
from ai_jobs.posttrain_lab import (
    main as posttrain_main,
)


class _HtmlInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip = False
        self.text_chunks: list[str] = []
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip = True
        for k, v in attrs:
            if k in ("href", "src") and v:
                self.refs.append((tag, v))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.text_chunks.append(data)


def test_list_profiles_returns_copies():
    profiles = list_profiles()
    assert len(profiles["models"]) == 3
    assert len(profiles["methods"]) == 5
    assert len(profiles["optimizers"]) == 2
    assert len(profiles["gpus"]) == 4
    assert profiles["target_modules_options"] == ["attn_only", "all_linear"]

    # Mutating returned copies must not affect module-level catalogs
    profiles["models"]["base_7b"]["params_b"] = 999.0
    profiles["methods"]["qlora"]["base_weight_bytes"] = 99.0
    profiles["optimizers"]["adamw_fp32"]["bytes_per_param"] = 99.0
    profiles["gpus"]["h100_80gb"]["vram_gb"] = 1.0
    profiles["default_config"]["num_gpus"] = 99

    assert MODEL_CATALOG["base_7b"]["params_b"] == 7.0
    assert METHOD_CATALOG["qlora"]["base_weight_bytes"] == 0.5625
    assert OPTIMIZER_CATALOG["adamw_fp32"]["bytes_per_param"] == 12.0
    assert GPU_CATALOG["h100_80gb"]["vram_gb"] == 80.0
    assert DEFAULT_CONFIG["num_gpus"] == 2


def test_all_models_and_methods_simulate_cleanly():
    for model_key in MODEL_CATALOG:
        for method_key in METHOD_CATALOG:
            res = simulate_posttrain({"model": model_key, "method": method_key, "num_gpus": 4})
            assert res["mode"] == "live_python_simulator"
            assert res["model_info"]["id"] == model_key
            assert res["method_info"]["id"] == method_key
            assert res["parameters"]["total_params"] > 0
            assert 0 < res["parameters"]["trainable_params"] <= res["parameters"]["total_params"]
            assert res["memory"]["vram_per_gpu_gb"] > 0.0
            assert res["economics"]["gpu_hours"] > 0.0
            assert res["economics"]["total_cost_usd"] > 0.0
            assert len(res["training_curve"]) == 13
            assert res["training_curve"][0]["progress_pct"] == 0.0
            assert res["training_curve"][-1]["progress_pct"] == 100.0
            assert res["training_curve"][-1]["loss"] < res["training_curve"][0]["loss"]


def test_physics_and_alignment_invariants():
    # 1. QLoRA < LoRA < SFT VRAM
    qlora = simulate_posttrain({"model": "base_32b", "method": "qlora", "num_gpus": 4})
    lora = simulate_posttrain({"model": "base_32b", "method": "lora", "num_gpus": 4})
    sft = simulate_posttrain({"model": "base_32b", "method": "sft", "num_gpus": 4})
    assert qlora["memory"]["vram_per_gpu_gb"] < lora["memory"]["vram_per_gpu_gb"] < sft["memory"]["vram_per_gpu_gb"]

    # 2. 8-bit paged AdamW < FP32 AdamW optimizer VRAM by >5x
    sft_fp32 = simulate_posttrain({"model": "base_7b", "method": "sft", "optimizer": "adamw_fp32", "num_gpus": 4})
    sft_8bit = simulate_posttrain({"model": "base_7b", "method": "sft", "optimizer": "paged_adamw_8bit", "num_gpus": 4})
    assert sft_fp32["memory"]["optimizer_gb"] / sft_8bit["memory"]["optimizer_gb"] > 5.0

    # 3. Activation checkpointing saves >8x activation VRAM and adds ~1.28x compute
    ckpt_on = simulate_posttrain({"model": "base_32b", "method": "qlora", "activation_checkpointing": True})
    ckpt_off = simulate_posttrain({"model": "base_32b", "method": "qlora", "activation_checkpointing": False})
    assert ckpt_off["memory"]["activations_gb"] / ckpt_on["memory"]["activations_gb"] > 8.0
    assert ckpt_on["economics"]["wall_hours"] > ckpt_off["economics"]["wall_hours"]

    # 4. LoRA rank 64 has strictly 4x trainable params of rank 16
    r16 = simulate_posttrain({"model": "base_32b", "method": "lora", "lora_rank": 16})
    r64 = simulate_posttrain({"model": "base_32b", "method": "lora", "lora_rank": 64})
    assert r64["parameters"]["trainable_params"] == 4 * r16["parameters"]["trainable_params"]

    # 5. Low kl_beta + high epochs triggers reward hacking on GRPO & DPO
    for align_method in ("grpo", "dpo"):
        reg = simulate_posttrain({"model": "base_7b", "method": align_method, "kl_beta": 0.05, "epochs": 2.0})
        hack = simulate_posttrain({"model": "base_7b", "method": align_method, "kl_beta": 0.005, "epochs": 5.0})
        assert reg["alignment"]["reward_hacking_detected"] is False
        assert hack["alignment"]["reward_hacking_detected"] is True
        assert hack["alignment"]["final_kl_nats"] > reg["alignment"]["final_kl_nats"]
        assert hack["alignment"]["final_win_rate"] < reg["alignment"]["final_win_rate"]

    # 6. 70B Full SFT FP32 on 1x H100 triggers OOM
    oom_sim = simulate_posttrain({
        "model": "base_70b",
        "method": "sft",
        "optimizer": "adamw_fp32",
        "gpu": "h100_80gb",
        "num_gpus": 1,
        "activation_checkpointing": True,
    })
    assert oom_sim["memory"]["oom"] is True
    assert oom_sim["memory"]["vram_headroom_gb"] < 0.0
    assert oom_sim["memory"]["min_gpus_required"] is not None
    assert oom_sim["memory"]["min_gpus_required"] > 1


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_posttrain("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_posttrain({"unknown_param": 123})
    with pytest.raises(KeyError):
        simulate_posttrain({"model": "gpt_999b"})
    with pytest.raises(KeyError):
        simulate_posttrain({"method": "ppo_invalid"})
    with pytest.raises(KeyError):
        simulate_posttrain({"optimizer": "sgd_invalid"})
    with pytest.raises(KeyError):
        simulate_posttrain({"gpu": "tpu_v9"})
    with pytest.raises(KeyError):
        simulate_posttrain({"target_modules": "mlp_only"})

    # Reject booleans passed as int/float, non-finite floats, and out-of-range values
    for bad_cfg in [
        {"num_gpus": True},
        {"num_gpus": 0},
        {"num_gpus": 65},
        {"lora_rank": 2},
        {"lora_rank": 512},
        {"seq_len": 128},
        {"micro_batch_size": 0},
        {"activation_checkpointing": "yes"},
        {"dataset_tokens_m": 0.0},
        {"dataset_tokens_m": math.nan},
        {"dataset_tokens_m": math.inf},
        {"epochs": 0.1},
        {"epochs": 10.0},
        {"learning_rate_1e5": True},
        {"learning_rate_1e5": 0.1},
        {"kl_beta": 0.001},
        {"kl_beta": 0.9},
        {"grpo_group_size": 1},
        {"grpo_group_size": 64},
    ]:
        with pytest.raises(ValueError):
            simulate_posttrain(bad_cfg)


def test_receipt_signing_tamper_detection_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "posttrain_receipt.json"
    assert posttrain_main(["--verify-all", "--out", str(out_file)]) == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert receipt["methods_total"] == 5

    # Valid CLI --verify-receipt
    assert posttrain_main(["--verify-receipt", str(out_file)]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["methods_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert posttrain_main(["--verify-receipt", str(tampered_path)]) == 1

    # Missing & malformed receipt files fail cleanly
    assert posttrain_main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not-json", encoding="utf-8")
    assert posttrain_main(["--verify-receipt", str(bad_json)]) == 1

    # --list prints valid JSON with 5 methods and 3 models
    capsys.readouterr()
    assert posttrain_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["methods"]) == 5
    assert len(listed["models"]) == 3

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"a": 1, "b": [2, 3]})
    assert verify_receipt(signed) is True
    assert verify_receipt({"receipt_sha256": "short"}) is False
    loaded = load_or_run_receipt(out_file)
    assert loaded["receipt_sha256"] == receipt["receipt_sha256"]


def test_posttrain_html_hygiene_and_dual_mode():
    receipt = verify_posttrain_suite(write_receipt=False)
    html_out = build_posttrain_html(page_shell, receipt=receipt)

    assert 'fetch("runtime-mode.json")' in html_out
    assert "assets/runtime-mode.json" not in html_out
    assert "/api/posttrain/simulate" in html_out
    assert '<svg class="sd-svg"' in html_out
    assert "kit/tokens.css" in html_out
    assert "var(--on-rust)" in html_out
    assert receipt["receipt_sha256"] in html_out

    for method in METHOD_CATALOG.values():
        assert method["label"] in html_out
    for model in MODEL_CATALOG.values():
        assert model["name"] in html_out

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
            f"Found banned cliche '{cliche}' in posttrain HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


def test_python_and_js_posttrain_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = build_posttrain_html(page_shell)
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulatePosttrainStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulatePosttrainStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        {
            "model": "base_32b",
            "method": "qlora",
            "optimizer": "paged_adamw_8bit",
            "gpu": "h100_80gb",
            "num_gpus": 2,
            "lora_rank": 16,
            "activation_checkpointing": True,
        },
        {
            "model": "base_7b",
            "method": "sft",
            "optimizer": "adamw_fp32",
            "gpu": "h100_80gb",
            "num_gpus": 2,
            "activation_checkpointing": False,
        },
        {
            "model": "base_70b",
            "method": "lora",
            "optimizer": "paged_adamw_8bit",
            "gpu": "h200_141gb",
            "num_gpus": 2,
            "lora_rank": 64,
            "target_modules": "attn_only",
        },
        {
            "model": "base_32b",
            "method": "dpo",
            "optimizer": "adamw_fp32",
            "gpu": "a100_80gb",
            "num_gpus": 4,
            "kl_beta": 0.02,
            "epochs": 3.0,
        },
        {
            "model": "base_7b",
            "method": "grpo",
            "optimizer": "paged_adamw_8bit",
            "gpu": "l40s_48gb",
            "num_gpus": 2,
            "kl_beta": 0.005,
            "epochs": 5.0,
            "grpo_group_size": 12,
        },
        {
            "model": "base_70b",
            "method": "sft",
            "optimizer": "adamw_fp32",
            "gpu": "h100_80gb",
            "num_gpus": 1,
            "activation_checkpointing": True,
        },
    ]

    harness = (
        f"const MODEL_CATALOG = {json.dumps(MODEL_CATALOG)};\n"
        f"const METHOD_CATALOG = {json.dumps(METHOD_CATALOG)};\n"
        f"const OPTIMIZER_CATALOG = {json.dumps(OPTIMIZER_CATALOG)};\n"
        f"const GPU_CATALOG = {json.dumps(GPU_CATALOG)};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"const GIB = {GIB!r};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulatePosttrainStatic(c));\n"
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
        py_res = simulate_posttrain(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["memory"]["oom"] == py_res["memory"]["oom"]
        assert js_res["memory"]["min_gpus_required"] == py_res["memory"]["min_gpus_required"]
        assert js_res["alignment"]["reward_hacking_detected"] == py_res["alignment"]["reward_hacking_detected"]
        assert js_res["parameters"]["trainable_params"] == py_res["parameters"]["trainable_params"]
        assert js_res["parameters"]["total_params"] == py_res["parameters"]["total_params"]

        for section in ("parameters", "memory", "alignment", "economics"):
            for k, py_val in py_res[section].items():
                if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    js_val = js_res[section][k]
                    assert abs(js_val - py_val) <= 0.02, (
                        f"Drift in {section}.{k} for {cfg['model']}/{cfg['method']}: py={py_val} vs js={js_val}"
                    )

        assert len(js_res["training_curve"]) == 13
        for pt_py, pt_js in zip(py_res["training_curve"], js_res["training_curve"]):
            assert pt_js["step_idx"] == pt_py["step_idx"]
            for k in ("progress_pct", "loss", "kl_nats", "proxy_reward", "true_win_rate"):
                assert abs(pt_js[k] - pt_py[k]) <= 0.02, (
                    f"Curve drift in step {pt_py['step_idx']}.{k}: py={pt_py[k]} vs js={pt_js[k]}"
                )
