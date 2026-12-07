"""Unit, invariant, CLI, HTML hygiene, and Node.js Python<->JS parity tests for Track 1 (Cluster Lab)."""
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
from cluster_lab_page import build_cluster_lab_html

from ai_jobs.cluster_lab import (
    DEFAULT_CONFIG,
    GPU_CATALOG,
    MODEL_CATALOG,
    SCALE_POINTS,
    SHARDING_MODES,
    list_cluster_catalog,
    load_or_run_receipt,
    sign_receipt,
    simulate_cluster,
    verify_cluster_suite,
    verify_receipt,
)
from ai_jobs.cluster_lab import (
    main as cluster_main,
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


def test_list_cluster_catalog_returns_deep_copies():
    listed = list_cluster_catalog()
    assert set(listed["models"].keys()) == {"dense_70b", "dense_405b", "moe_671b_37b"}
    assert set(listed["gpus"].keys()) == {"h100_sxm", "b200"}
    assert set(listed["sharding_modes"].keys()) == {"fsdp_zero3", "ddp"}
    assert listed["scale_points"] == list(SCALE_POINTS)

    # Mutating returned copies must not mutate module constants
    listed["models"]["dense_70b"]["total_params_b"] = -1.0
    listed["gpus"]["h100_sxm"]["peak_bf16_tflops"] = 0.0
    listed["default_config"]["num_gpus"] = 1
    assert MODEL_CATALOG["dense_70b"]["total_params_b"] == 70.6
    assert GPU_CATALOG["h100_sxm"]["peak_bf16_tflops"] == 989.0
    assert DEFAULT_CONFIG["num_gpus"] == 1024


def test_all_model_and_gpu_presets_simulate_cleanly():
    for model_id, model in MODEL_CATALOG.items():
        for gpu_id, gpu in GPU_CATALOG.items():
            res = simulate_cluster({"model": model_id, "gpu": gpu_id, "num_gpus": 1024})
            assert res["model"]["id"] == model_id
            assert res["gpu"]["id"] == gpu_id
            assert res["config"]["tp"] == model["default_tp"]
            assert res["config"]["pp"] == model["default_pp"]
            assert res["config"]["ep"] == model["default_ep"]
            assert res["config"]["nvlink_bw_gb_s"] == gpu["default_nvlink_bw_gb_s"]
            assert res["config"]["ib_bw_gb_s"] == gpu["default_ib_bw_gb_s"]
            assert 0.0 < res["reliability"]["effective_goodput_pct"] < res["mfu_breakdown"]["mfu_pct"] < 100.0
            assert res["economics"]["training_days"] > 0.0
            assert res["economics"]["total_cost_usd_m"] > 0.0
            assert len(res["scaling_curve"]) == len(SCALE_POINTS)
            assert res["mode"] == "live_python_simulator"


def test_all_eight_physics_and_economics_invariants():
    h100_70b = simulate_cluster({"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 1024})
    b200_70b = simulate_cluster({"model": "dense_70b", "gpu": "b200", "num_gpus": 1024})
    scale_64 = simulate_cluster({"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 64})
    scale_4096 = simulate_cluster({"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 4096})

    # INV-02: Effective goodput strictly below raw MFU
    assert h100_70b["reliability"]["effective_goodput_pct"] < h100_70b["mfu_breakdown"]["mfu_pct"]
    assert b200_70b["reliability"]["effective_goodput_pct"] < b200_70b["mfu_breakdown"]["mfu_pct"]

    # INV-03: B200 beats H100 on throughput and wall-clock training days
    assert b200_70b["economics"]["effective_tokens_per_sec"] > h100_70b["economics"]["effective_tokens_per_sec"]
    assert b200_70b["economics"]["training_days"] < h100_70b["economics"]["training_days"]

    # INV-04: Cluster MTBF & goodput efficiency degrade at 4,096 GPUs vs 64 GPUs
    assert scale_4096["reliability"]["cluster_mtbf_hours"] < scale_64["reliability"]["cluster_mtbf_hours"]
    assert scale_4096["reliability"]["goodput_efficiency_pct"] < scale_64["reliability"]["goodput_efficiency_pct"]

    # INV-05: Pipeline parallelism increases bubble fraction
    pp1 = simulate_cluster({"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 1024, "pp": 1})
    pp8 = simulate_cluster({"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 1024, "pp": 8})
    assert pp1["mfu_breakdown"]["pp_bubble_pct"] == 0.0
    assert pp8["mfu_breakdown"]["pp_bubble_pct"] > h100_70b["mfu_breakdown"]["pp_bubble_pct"] > 0.0

    # INV-06: Throttling NVLink or InfiniBand degrades MFU
    low_nvlink = simulate_cluster({"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 1024, "nvlink_bw_gb_s": 300.0})
    low_ib = simulate_cluster({"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 1024, "ib_bw_gb_s": 12.5})
    assert low_nvlink["mfu_breakdown"]["mfu_pct"] < h100_70b["mfu_breakdown"]["mfu_pct"]
    assert low_ib["mfu_breakdown"]["mfu_pct"] < h100_70b["mfu_breakdown"]["mfu_pct"]

    # INV-07: Lower hardware MTBF reduces goodput and raises run cost
    low_mtbf = simulate_cluster({"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 1024, "gpu_mtbf_hours": 4000.0})
    assert low_mtbf["reliability"]["effective_goodput_pct"] < h100_70b["reliability"]["effective_goodput_pct"]
    assert low_mtbf["economics"]["total_cost_usd_m"] > h100_70b["economics"]["total_cost_usd_m"]

    # INV-08: Scaling curve spans 64..4,096 GPUs with monotonically increasing throughput
    curve = h100_70b["scaling_curve"]
    assert [p["num_gpus"] for p in curve] == list(SCALE_POINTS)
    tps = [p["effective_tokens_per_sec"] for p in curve]
    assert all(tps[i] < tps[i + 1] for i in range(len(tps) - 1))


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_cluster("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_cluster({"unknown_knob": 42})

    with pytest.raises(KeyError):
        simulate_cluster({"model": "gpt_999t"})

    with pytest.raises(KeyError):
        simulate_cluster({"gpu": "tpu_v99"})

    with pytest.raises(KeyError):
        simulate_cluster({"sharding": "zero_99"})

    for bad_num in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            simulate_cluster({"nvlink_bw_gb_s": bad_num})
        with pytest.raises(ValueError):
            simulate_cluster({"gpu_mtbf_hours": bad_num})

    # Huge integers (10**400) must raise ValueError, never unhandled OverflowError
    with pytest.raises(ValueError):
        simulate_cluster({"nvlink_bw_gb_s": 10**400})
    with pytest.raises(ValueError):
        simulate_cluster({"num_gpus": 10**400})

    for bad_range_cfg in (
        {"num_gpus": 32},
        {"num_gpus": 8192},
        {"tp": 0},
        {"tp": 16},
        {"pp": 0},
        {"pp": 32},
        {"ep": 0},
        {"ep": 128},
        {"nvlink_bw_gb_s": 10.0},
        {"ib_bw_gb_s": 1.0},
        {"checkpoint_interval_min": 1.0},
        {"gpu_mtbf_hours": 100.0},
        {"recovery_time_min": 0.0},
        {"training_tokens_t": 0.1},
        {"model": "dense_70b", "ep": 2},
        {"model": "dense_70b", "num_gpus": 64, "tp": 8, "pp": 16},
        {"model": "moe_671b_37b", "num_gpus": 64, "tp": 4, "pp": 4, "ep": 8},
    ):
        with pytest.raises(ValueError):
            simulate_cluster(bad_range_cfg)

    for bad_type_cfg in (
        {"num_gpus": True},
        {"tp": False},
        {"nvlink_bw_gb_s": True},
        {"gpu_mtbf_hours": False},
        {"num_gpus": 1024.5},
        {"ib_bw_gb_s": "50"},
    ):
        with pytest.raises(TypeError):
            simulate_cluster(bad_type_cfg)


def test_receipt_signing_determinism_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "cluster_lab_receipt.json"
    rc = cluster_main(["--verify-all", "--out", str(out_file)])
    assert rc == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["presets_total"] == 6
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free signing
    out_file_2 = tmp_path / "cluster_lab_receipt_2.json"
    assert cluster_main(["--verify-all", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["receipt_sha256"] == receipt["receipt_sha256"]

    # CLI --verify-receipt passes on valid file
    assert cluster_main(["--verify-receipt", str(out_file)]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["presets_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert cluster_main(["--verify-receipt", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert cluster_main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert cluster_main(["--verify-receipt", str(bad_json)]) == 1

    # --list prints valid JSON
    capsys.readouterr()
    assert cluster_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["models"]) == 3
    assert len(listed["gpus"]) == 2

    # Default CLI prints default simulation JSON
    capsys.readouterr()
    assert cluster_main([]) == 0
    default_out = json.loads(capsys.readouterr().out)
    assert default_out["model"]["id"] == "dense_70b"
    assert default_out["gpu"]["id"] == "h100_sxm"

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"k": "v", "n": 42})
    assert verify_receipt(signed) is True
    assert verify_receipt({"receipt_sha256": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["receipt_sha256"] == receipt["receipt_sha256"]


def test_cluster_lab_html_hygiene_and_dual_mode():
    receipt = verify_cluster_suite(write_receipt=False)
    html_out = build_cluster_lab_html(page_shell, receipt=receipt)

    assert 'fetch("runtime-mode.json")' in html_out
    assert "assets/runtime-mode.json" not in html_out
    assert "/api/cluster-lab/simulate" in html_out
    assert 'id="cl-svg-mfu"' in html_out
    assert 'id="cl-svg-scale"' in html_out
    assert '<svg class="sd-svg"' in html_out
    assert "kit/tokens.css" in html_out
    assert "var(--on-rust)" in html_out
    assert receipt["receipt_sha256"] in html_out

    for model in MODEL_CATALOG.values():
        assert model["name"] in html_out
    for gpu in GPU_CATALOG.values():
        assert gpu["name"] in html_out

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
            f"Found banned cliche '{cliche}' in cluster lab HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


def test_python_and_js_cluster_lab_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = build_cluster_lab_html(page_shell)
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateClusterStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateClusterStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        {"model": "dense_70b", "gpu": "h100_sxm", "num_gpus": 1024},
        {"model": "dense_70b", "gpu": "b200", "num_gpus": 1024},
        {"model": "dense_405b", "gpu": "h100_sxm", "num_gpus": 1024},
        {"model": "dense_405b", "gpu": "b200", "num_gpus": 2048, "sharding": "ddp"},
        {"model": "moe_671b_37b", "gpu": "h100_sxm", "num_gpus": 1024},
        {"model": "moe_671b_37b", "gpu": "b200", "num_gpus": 4096, "ep": 16, "checkpoint_interval_min": 30.0},
        {
            "model": "dense_70b",
            "gpu": "h100_sxm",
            "num_gpus": 64,
            "tp": 4,
            "pp": 4,
            "nvlink_bw_gb_s": 450.0,
            "ib_bw_gb_s": 25.0,
            "gpu_mtbf_hours": 8000.0,
            "recovery_time_min": 20.0,
        },
        {
            "model": "dense_405b",
            "gpu": "h100_sxm",
            "num_gpus": 4096,
            "global_batch_tokens_m": 32.0,
            "checkpoint_interval_min": 90.0,
            "gpu_mtbf_hours": 12000.0,
            "training_tokens_t": 20.0,
        },
        {
            "model": "dense_405b",
            "gpu": "h100_sxm",
            "num_gpus": 2048,
            "tp": 1,
            "pp": 16,
            "ep": 1,
            "global_batch_tokens_m": 2.62144,
        },
    ]

    harness = (
        f"const MODEL_CATALOG = {json.dumps(MODEL_CATALOG)};\n"
        f"const GPU_CATALOG = {json.dumps(GPU_CATALOG)};\n"
        f"const SHARDING_MODES = {json.dumps(SHARDING_MODES)};\n"
        f"const SCALE_POINTS = {json.dumps(list(SCALE_POINTS))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateClusterStatic(c));\n"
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
        py_res = simulate_cluster(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["parallelism"] == py_res["parallelism"]
        assert js_res["mfu_breakdown"]["dominant_loss_key"] == py_res["mfu_breakdown"]["dominant_loss_key"]

        for section in ("mfu_breakdown", "reliability", "economics"):
            for k, py_val in py_res[section].items():
                if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    js_val = js_res[section][k]
                    assert abs(js_val - py_val) <= 0.02, (
                        f"Drift in {section}.{k} for {cfg}: py={py_val} vs js={js_val}"
                    )

        assert len(js_res["scaling_curve"]) == len(py_res["scaling_curve"])
        for py_pt, js_pt in zip(py_res["scaling_curve"], js_res["scaling_curve"]):
            assert js_pt["num_gpus"] == py_pt["num_gpus"]
            for k in ("mfu_pct", "goodput_efficiency_pct", "effective_goodput_pct", "total_cost_usd_m"):
                assert abs(js_pt[k] - py_pt[k]) <= 0.02, (
                    f"Scaling curve drift in {k} at {py_pt['num_gpus']} GPUs for {cfg}: py={py_pt[k]} vs js={js_pt[k]}"
                )
