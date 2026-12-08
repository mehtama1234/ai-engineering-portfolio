"""Tests for Staff AI System Design Simulator (Track 2)."""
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
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_jobs.design_studio import (  # noqa: E402
    CHALLENGES,
    GPU_CATALOG,
    MODEL_CATALOG,
    PRECISION_CATALOG,
    RECEIPT_PATH,
    grade_design,
    list_challenges,
    main,
    simulate_design,
    verify_design_studio_suite,
    verify_receipt,
)
from scripts.build_site import page_shell  # noqa: E402
from scripts.design_studio_page import build_design_studio_html  # noqa: E402

BANNED_CLICHES = [
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
]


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
        for key in ("href", "src"):
            val = attr_map.get(key)
            if val:
                self.refs.append((tag, val))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.text_chunks.append(data)


def test_catalog_has_all_6_challenges():
    challenges = list_challenges()
    assert len(challenges) == 6
    expected_ids = ["DS-01", "DS-02", "DS-03", "DS-04", "DS-05", "DS-06"]
    assert [c["id"] for c in challenges] == expected_ids

    required_keys = {
        "id",
        "title",
        "domain",
        "scenario_brief",
        "workload",
        "sla_targets",
        "controls",
        "broken_config",
        "reference_config",
        "architecture_notes",
    }
    for ch in challenges:
        assert required_keys.issubset(ch.keys())
        assert len(ch["controls"]) >= 8


def test_all_6_broken_baselines_fail():
    for ch in CHALLENGES:
        res = grade_design(ch["id"], preset="broken")
        assert res["passed"] is False, f"{ch['id']} broken baseline unexpectedly passed"
        failed_checks = [c for c in res["checks"] if not c["passed"]]
        assert len(failed_checks) >= 1, f"{ch['id']} broken baseline had no failed checks"
        assert res["score"] < 100


def test_all_6_reference_architectures_pass():
    for ch in CHALLENGES:
        res = grade_design(ch["id"], preset="reference")
        failed = [c["name"] for c in res["checks"] if not c["passed"]]
        assert res["passed"] is True, f"{ch['id']} reference failed checks: {failed}"
        assert res["score"] == 100
        assert res["checks_passed"] == res["checks_total"]


def test_physics_and_economics_monotonicity():
    # 1. Increasing batch_size strictly increases kv_cache_gb
    base_cfg = dict(CHALLENGES[0]["reference_config"])
    r_b4 = simulate_design("DS-01", {**base_cfg, "batch_size": 4})
    r_b16 = simulate_design("DS-01", {**base_cfg, "batch_size": 16})
    assert r_b16["metrics"]["kv_cache_gb"] > r_b4["metrics"]["kv_cache_gb"]

    # 2. Increasing seq_len or weight precision increases vram_used_gb
    r_short = simulate_design("DS-04", {**CHALLENGES[3]["reference_config"], "seq_len": 4096})
    r_long = simulate_design("DS-04", {**CHALLENGES[3]["reference_config"], "seq_len": 16384})
    assert r_long["metrics"]["vram_used_gb"] > r_short["metrics"]["vram_used_gb"]

    r_int4 = simulate_design("DS-03", {**CHALLENGES[2]["reference_config"], "precision": "int4"})
    r_fp16 = simulate_design("DS-03", {**CHALLENGES[2]["reference_config"], "precision": "fp16"})
    assert r_fp16["metrics"]["vram_used_gb"] > r_int4["metrics"]["vram_used_gb"]

    # 3. Higher utilization raises queueing latency and p99_ms
    r_low_u = simulate_design("DS-01", {**base_cfg, "target_util_pct": 55})
    r_high_u = simulate_design("DS-01", {**base_cfg, "target_util_pct": 94})
    assert r_high_u["metrics"]["gpu_utilization_pct"] > r_low_u["metrics"]["gpu_utilization_pct"]
    assert r_high_u["metrics"]["p99_ms"] > r_low_u["metrics"]["p99_ms"]

    # 4. VRAM OOM triggers hard failure on vram_ceiling check
    r_oom = simulate_design(
        "DS-04",
        {
            **CHALLENGES[3]["reference_config"],
            "gpu": "l40s_48gb",
            "model": "llama_70b",
            "precision": "fp16",
            "tp_degree": 1,
            "batch_size": 32,
            "kv_bytes": 2.0,
        },
    )
    assert r_oom["passed"] is False
    vram_check = next(c for c in r_oom["checks"] if c["name"] == "vram_ceiling")
    assert vram_check["passed"] is False
    assert "OOM" in vram_check["detail"]


def test_receipt_signing_and_tamper_detection():
    receipt = verify_design_studio_suite(write_receipt=False)
    assert receipt["challenges_total"] == 6
    assert receipt["broken_passed"] == 0
    assert receipt["reference_passed"] == 6
    assert receipt["all_verified"] is True
    assert isinstance(receipt["receipt_sha256"], str)
    assert len(receipt["receipt_sha256"]) == 64
    assert verify_receipt(receipt) is True

    tampered = json.loads(json.dumps(receipt))
    tampered["reference_passed"] = 5
    assert verify_receipt(tampered) is False

    missing_sig = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    assert verify_receipt(missing_sig) is False


def test_cli_verify_all_writes_valid_receipt(tmp_path: Path):
    out_file = tmp_path / "design_studio_receipt.json"
    rc = main(["--verify-all", "--out", str(out_file)])
    assert rc == 0
    assert out_file.exists()

    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(data) is True
    assert data["all_verified"] is True
    assert main(["--verify-receipt", str(out_file)]) == 0

    # Tamper and confirm --verify-receipt fails
    data["broken_passed"] = 1
    out_file.write_text(json.dumps(data), encoding="utf-8")
    assert main(["--verify-receipt", str(out_file)]) == 1

    # Also verify canonical receipt path works
    assert main(["--verify-all"]) == 0
    assert RECEIPT_PATH.exists()
    assert main(["--verify-receipt", str(RECEIPT_PATH)]) == 0
    assert main(["--list"]) == 0


def test_unknown_challenge_and_invalid_inputs():
    with pytest.raises(KeyError):
        simulate_design("DS-99", {})
    with pytest.raises(KeyError):
        grade_design("DS-99", preset="reference")
    with pytest.raises(ValueError):
        grade_design("DS-01", preset="invalid")
    with pytest.raises(ValueError):
        simulate_design("DS-01", {"gpu": "nonexistent_gpu"})
    with pytest.raises(ValueError):
        simulate_design("DS-01", {"model": "nonexistent_model"})
    with pytest.raises(ValueError):
        simulate_design("DS-01", {"precision": "fp3"})


def test_design_studio_page_html_hygiene_and_dual_mode():
    receipt = verify_design_studio_suite(write_receipt=False)
    html_out = build_design_studio_html(page_shell, receipt=receipt)

    assert "<!doctype html>" in html_out.lower()
    assert 'fetch("runtime-mode.json")' in html_out
    assert "/api/design-studio/grade" in html_out
    assert "kit/tokens.css" in html_out
    assert "var(--paper)" in html_out
    assert "var(--ink)" in html_out
    assert "var(--on-rust)" in html_out
    assert receipt["receipt_sha256"] in html_out

    for ch in CHALLENGES:
        assert ch["id"] in html_out

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for word in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(word)}\b", visible_text), (
            f"Found banned cliche '{word}' in design studio HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


def test_python_and_js_simulator_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = build_design_studio_html(page_shell)
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateStatic\(ch, rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateStatic in generated HTML"
    js_fn = match.group(1)

    harness = (
        f"const GPU_CATALOG = {json.dumps(GPU_CATALOG)};\n"
        f"const MODEL_CATALOG = {json.dumps(MODEL_CATALOG)};\n"
        f"const PRECISION_CATALOG = {json.dumps(PRECISION_CATALOG)};\n"
        f"const CHALLENGES = {json.dumps(CHALLENGES)};\n"
        f"{js_fn}\n"
        "const out = [];\n"
        "for (const ch of CHALLENGES) {\n"
        "  out.push({ id: ch.id, preset: 'broken', res: simulateStatic(ch, ch.broken_config) });\n"
        "  out.push({ id: ch.id, preset: 'reference', res: simulateStatic(ch, ch.reference_config) });\n"
        "}\n"
        "console.log(JSON.stringify(out));\n"
    )
    proc = subprocess.run(
        [node_bin],
        input=harness,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    js_results = json.loads(proc.stdout)
    assert len(js_results) == 12

    for item in js_results:
        py_res = grade_design(item["id"], preset=item["preset"])
        js_res = item["res"]
        assert js_res["passed"] == py_res["passed"], f"Pass mismatch on {item['id']} {item['preset']}"
        assert js_res["score"] == py_res["score"], f"Score mismatch on {item['id']} {item['preset']}"
        assert js_res["checks_passed"] == py_res["checks_passed"]
        assert js_res["checks_total"] == py_res["checks_total"]
        for metric_key, py_val in py_res["metrics"].items():
            js_val = js_res["metrics"][metric_key]
            assert abs(js_val - py_val) <= 0.02, (
                f"Metric {metric_key} drift on {item['id']} {item['preset']}: py={py_val} vs js={js_val}"
            )


def test_ds06_half_integer_score_python_js_parity():
    # 1/8 = 12.5 -> 13 and 5/8 = 62.5 -> 63 (round-half-up matching JS Math.round)
    cfg_1_of_8 = {
        **CHALLENGES[5]["broken_config"],
        "gpu": "l4_24gb",
        "model": "llama_70b",
        "precision": "fp16",
        "watchdog_safe_abort": True,
    }
    cfg_5_of_8 = {
        **CHALLENGES[5]["reference_config"],
        "gpu": "h100_80gb",
    }

    py_1 = simulate_design("DS-06", cfg_1_of_8)
    py_5 = simulate_design("DS-06", cfg_5_of_8)
    assert (py_1["checks_passed"], py_1["checks_total"], py_1["score"]) == (1, 8, 13)
    assert (py_5["checks_passed"], py_5["checks_total"], py_5["score"]) == (5, 8, 63)

    node_bin = shutil.which("node")
    if not node_bin:
        return

    html_out = build_design_studio_html(page_shell)
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateStatic\(ch, rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None
    js_fn = match.group(1)

    cfg_neg_stale = {**CHALLENGES[5]["reference_config"], "max_sensor_stale_ms": -10}
    harness = (
        f"const GPU_CATALOG = {json.dumps(GPU_CATALOG)};\n"
        f"const MODEL_CATALOG = {json.dumps(MODEL_CATALOG)};\n"
        f"const PRECISION_CATALOG = {json.dumps(PRECISION_CATALOG)};\n"
        f"const DS06 = {json.dumps(CHALLENGES[5])};\n"
        f"{js_fn}\n"
        f"const r1 = simulateStatic(DS06, {json.dumps(cfg_1_of_8)});\n"
        f"const r5 = simulateStatic(DS06, {json.dumps(cfg_5_of_8)});\n"
        f"const rNeg = simulateStatic(DS06, {json.dumps(cfg_neg_stale)});\n"
        "console.log(JSON.stringify({r1, r5, rNeg}));\n"
    )
    proc = subprocess.run([node_bin], input=harness, capture_output=True, text=True, encoding="utf-8", check=True, timeout=10)
    js_out = json.loads(proc.stdout)

    assert (js_out["r1"]["checks_passed"], js_out["r1"]["checks_total"], js_out["r1"]["score"]) == (1, 8, 13)
    assert (js_out["r5"]["checks_passed"], js_out["r5"]["checks_total"], js_out["r5"]["score"]) == (5, 8, 63)
    neg_check = next(c for c in js_out["rNeg"]["checks"] if c["name"] == "sensor_freshness")
    assert neg_check["passed"] is False


def test_negative_tokens_non_finite_floats_and_negative_sensor_staleness_rejected():
    # T2-BUG-2: negative/zero prompt_tokens or output_tokens
    with pytest.raises(ValueError, match="prompt_tokens"):
        simulate_design("DS-01", {"prompt_tokens": -500, "output_tokens": 1000})
    with pytest.raises(ValueError, match="output_tokens"):
        simulate_design("DS-01", {"prompt_tokens": 2000, "output_tokens": -500})
    with pytest.raises(ValueError, match="prompt_tokens"):
        simulate_design("DS-01", {"prompt_tokens": 0, "output_tokens": 100})

    # T2-BUG-3: non-finite floats (nan / inf)
    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            simulate_design("DS-01", {"kv_bytes": bad})
        with pytest.raises(ValueError):
            simulate_design("DS-01", {"cache_hit_pct": bad})
        with pytest.raises(ValueError):
            simulate_design("DS-01", {"target_util_pct": bad})
        with pytest.raises(ValueError):
            grade_design("DS-06", {"max_sensor_stale_ms": bad}, preset="reference")

    # T2-BUG-4: negative or zero max_sensor_stale_ms
    with pytest.raises(ValueError, match="max_sensor_stale_ms"):
        grade_design("DS-06", {"max_sensor_stale_ms": -10}, preset="reference")
    with pytest.raises(ValueError, match="max_sensor_stale_ms"):
        grade_design("DS-06", {"max_sensor_stale_ms": 0}, preset="reference")


def test_cli_verify_receipt_rejects_malformed_and_binary_json(tmp_path: Path):
    bad = tmp_path / "bad.json"
    bad.write_text("{broken json", encoding="utf-8")
    assert main(["--verify-receipt", str(bad)]) == 1

    binary = tmp_path / "binary.json"
    binary.write_bytes(b"\xff\xfe\x00\x01")
    assert main(["--verify-receipt", str(binary)]) == 1

