"""Unit, invariant, CLI, HTML hygiene, and Node.js Python<->JS parity tests for Track 3 (Voice Lab)."""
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
from voice_lab_page import build_voice_lab_html

from ai_jobs.voice_lab import (
    BARGE_IN_THRESHOLD_MS,
    CONVERSATIONAL_THRESHOLD_MS,
    DEFAULT_CONFIG,
    PROFILE_CATALOG,
    list_profiles,
    load_or_run_receipt,
    sign_receipt,
    simulate_voice,
    verify_receipt,
    verify_voice_suite,
)
from ai_jobs.voice_lab import (
    main as voice_main,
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


def test_list_profiles_has_five_profiles_and_returns_deep_copies():
    listed = list_profiles()
    expected_ids = {
        "fiber_cascaded",
        "fiveg_cascaded",
        "congested_wifi",
        "edge_local",
        "native_audio",
    }
    assert set(listed["profiles"].keys()) == expected_ids
    assert listed["thresholds"]["conversational_m2e_ms"] == CONVERSATIONAL_THRESHOLD_MS
    assert listed["thresholds"]["barge_in_stop_ms"] == BARGE_IN_THRESHOLD_MS

    # Mutating returned copies must not mutate module constants
    listed["profiles"]["fiber_cascaded"]["network_rtt_ms"] = -999.0
    listed["default_config"]["vad_endpoint_ms"] = -1.0
    assert PROFILE_CATALOG["fiber_cascaded"]["network_rtt_ms"] == 18.0
    assert DEFAULT_CONFIG["vad_endpoint_ms"] == 160.0


def test_all_five_profiles_simulate_cleanly_with_profile_defaults():
    for profile_id, profile in PROFILE_CATALOG.items():
        res = simulate_voice({"profile": profile_id})
        assert res["profile"]["id"] == profile_id
        assert res["config"]["network_rtt_ms"] == profile["network_rtt_ms"]
        assert res["config"]["vad_endpoint_ms"] == profile["vad_endpoint_ms"]
        assert res["latency"]["p50_m2e_ms"] > 0.0
        assert res["latency"]["p95_m2e_ms"] > res["latency"]["p50_m2e_ms"]
        assert res["barge_in"]["stop_ms"] > 0.0
        assert res["economics"]["total_usd_per_hr"] > 0.0
        assert res["mode"] == "live_python_simulator"

    # Explicit override applies on top of profile baseline
    custom = simulate_voice({"profile": "congested_wifi", "packet_loss_pct": 0.5})
    assert custom["config"]["network_rtt_ms"] == PROFILE_CATALOG["congested_wifi"]["network_rtt_ms"]
    assert custom["config"]["packet_loss_pct"] == 0.5


def test_all_eight_physics_and_economics_invariants():
    fiber = simulate_voice({"profile": "fiber_cascaded"})
    fiveg = simulate_voice({"profile": "fiveg_cascaded"})
    wifi = simulate_voice({"profile": "congested_wifi"})
    edge = simulate_voice({"profile": "edge_local"})
    native = simulate_voice({"profile": "native_audio"})

    # INV-02: native_audio and edge_local meet 500ms on both p50 and p95
    assert native["latency"]["p50_within_500ms"] is True
    assert native["latency"]["p95_within_500ms"] is True
    assert edge["latency"]["p50_within_500ms"] is True
    assert edge["latency"]["p95_within_500ms"] is True

    # INV-03: fiber < 5G < congested_wifi on both p50 and p95
    assert fiber["latency"]["p50_m2e_ms"] < fiveg["latency"]["p50_m2e_ms"] < wifi["latency"]["p50_m2e_ms"]
    assert fiber["latency"]["p95_m2e_ms"] < fiveg["latency"]["p95_m2e_ms"] < wifi["latency"]["p95_m2e_ms"]

    # INV-04: congested_wifi breaches 500ms threshold
    assert wifi["latency"]["p50_m2e_ms"] > 500.0
    assert wifi["latency"]["p95_m2e_ms"] > 500.0
    assert wifi["latency"]["p50_within_500ms"] is False
    assert wifi["latency"]["p95_within_500ms"] is False

    # INV-05: streaming ASR & sentence-chunked TTS reduce M2E
    batch_asr = simulate_voice({"profile": "fiber_cascaded", "streaming_asr": False})
    full_tts = simulate_voice({"profile": "fiber_cascaded", "sentence_chunked_tts": False})
    assert batch_asr["latency"]["p50_m2e_ms"] > fiber["latency"]["p50_m2e_ms"]
    assert full_tts["latency"]["p50_m2e_ms"] > fiber["latency"]["p50_m2e_ms"]

    # INV-06: barge-in cancellation meets 200ms on fiber and fails when disabled
    no_barge = simulate_voice({"profile": "fiber_cascaded", "barge_in_enabled": False})
    assert fiber["barge_in"]["within_budget"] is True
    assert fiber["barge_in"]["stop_ms"] <= 200.0
    assert no_barge["barge_in"]["within_budget"] is False
    assert no_barge["barge_in"]["stop_ms"] >= 1400.0

    # INV-07: p95 strictly exceeds p50 and tail spread grows with packet loss
    low_loss = simulate_voice({"profile": "fiber_cascaded", "packet_loss_pct": 0.0})
    high_loss = simulate_voice({"profile": "fiber_cascaded", "packet_loss_pct": 6.0})
    low_spread = low_loss["latency"]["p95_m2e_ms"] - low_loss["latency"]["p50_m2e_ms"]
    high_spread = high_loss["latency"]["p95_m2e_ms"] - high_loss["latency"]["p50_m2e_ms"]
    assert high_spread > low_spread

    # INV-08: economics ordering edge_local < fiber_cascaded < native_audio
    assert (
        edge["economics"]["total_usd_per_hr"]
        < fiber["economics"]["total_usd_per_hr"]
        < native["economics"]["total_usd_per_hr"]
    )


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_voice("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_voice({"unknown_slider": 42})

    with pytest.raises(KeyError):
        simulate_voice({"profile": "satellite_9g"})

    for bad_num in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            simulate_voice({"vad_endpoint_ms": bad_num})
        with pytest.raises(ValueError):
            simulate_voice({"packet_loss_pct": bad_num})

    for bad_range_cfg in (
        {"vad_endpoint_ms": 10.0},
        {"vad_endpoint_ms": 900.0},
        {"asr_finalization_ms": -5.0},
        {"llm_ttft_ms": 5.0},
        {"tts_first_byte_ms": 500.0},
        {"webrtc_jitter_buffer_ms": 0.0},
        {"network_rtt_ms": 0.0},
        {"packet_loss_pct": -0.5},
        {"packet_loss_pct": 25.0},
        {"turns_per_hour": 5},
        {"turns_per_hour": 500},
    ):
        with pytest.raises(ValueError):
            simulate_voice(bad_range_cfg)

    for bad_type_cfg in (
        {"vad_endpoint_ms": True},
        {"turns_per_hour": True},
        {"turns_per_hour": 60.5},
        {"streaming_asr": "yes"},
        {"sentence_chunked_tts": 1},
        {"barge_in_enabled": 0},
    ):
        with pytest.raises(TypeError):
            simulate_voice(bad_type_cfg)


def test_receipt_signing_tamper_detection_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "voice_lab_receipt.json"
    rc = voice_main(["--verify-all", "--out", str(out_file)])
    assert rc == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["profiles_total"] == 5
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free signing: running twice yields identical SHA-256
    out_file_2 = tmp_path / "voice_lab_receipt_2.json"
    assert voice_main(["--verify-all", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["receipt_sha256"] == receipt["receipt_sha256"]

    # CLI --verify-receipt passes on valid file
    assert voice_main(["--verify-receipt", str(out_file)]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["profiles_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert voice_main(["--verify-receipt", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert voice_main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert voice_main(["--verify-receipt", str(bad_json)]) == 1

    # --list prints valid JSON with 5 profiles
    capsys.readouterr()
    assert voice_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["profiles"]) == 5

    # Default CLI prints default simulation JSON
    capsys.readouterr()
    assert voice_main([]) == 0
    default_out = json.loads(capsys.readouterr().out)
    assert default_out["profile"]["id"] == "fiber_cascaded"

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"k": "v", "n": 42})
    assert verify_receipt(signed) is True
    assert verify_receipt({"receipt_sha256": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["receipt_sha256"] == receipt["receipt_sha256"]


def test_voice_lab_html_hygiene_and_dual_mode():
    receipt = verify_voice_suite(write_receipt=False)
    html_out = build_voice_lab_html(page_shell, receipt=receipt)

    assert 'fetch("runtime-mode.json")' in html_out
    assert "assets/runtime-mode.json" not in html_out
    assert "/api/voice-lab/simulate" in html_out
    assert '<svg class="sd-svg"' in html_out
    assert "kit/tokens.css" in html_out
    assert "var(--on-rust)" in html_out
    assert receipt["receipt_sha256"] in html_out

    for profile in PROFILE_CATALOG.values():
        assert profile["name"] in html_out

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
            f"Found banned cliche '{cliche}' in voice lab HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


def test_python_and_js_voice_lab_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = build_voice_lab_html(page_shell)
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateVoiceStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateVoiceStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        {"profile": "fiber_cascaded"},
        {"profile": "fiveg_cascaded"},
        {"profile": "congested_wifi"},
        {"profile": "edge_local"},
        {"profile": "native_audio"},
        {
            "profile": "fiber_cascaded",
            "streaming_asr": False,
            "sentence_chunked_tts": False,
            "barge_in_enabled": False,
            "turns_per_hour": 120,
        },
        {
            "profile": "fiveg_cascaded",
            "vad_endpoint_ms": 220.0,
            "llm_ttft_ms": 210.0,
            "packet_loss_pct": 4.2,
            "turns_per_hour": 30,
        },
        {
            "profile": "native_audio",
            "streaming_asr": False,
            "sentence_chunked_tts": False,
            "barge_in_enabled": True,
            "network_rtt_ms": 60.0,
            "packet_loss_pct": 1.5,
            "turns_per_hour": 90,
        },
    ]

    stage_labels = {
        "uplink_ms": "Uplink + Opus",
        "vad_ms": "VAD Endpointing",
        "asr_ms": "Streaming ASR",
        "llm_ttft_ms": "LLM TTFT",
        "tts_ms": "TTS First Byte",
        "downlink_jitter_ms": "Downlink + Jitter",
    }

    harness = (
        f"const PROFILE_CATALOG = {json.dumps(PROFILE_CATALOG)};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"const CONVERSATIONAL_THRESHOLD_MS = {CONVERSATIONAL_THRESHOLD_MS};\n"
        f"const BARGE_IN_THRESHOLD_MS = {BARGE_IN_THRESHOLD_MS};\n"
        f"const STAGE_LABELS = {json.dumps(stage_labels)};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateVoiceStatic(c));\n"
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
        py_res = simulate_voice(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["latency"]["p50_within_500ms"] == py_res["latency"]["p50_within_500ms"]
        assert js_res["latency"]["p95_within_500ms"] == py_res["latency"]["p95_within_500ms"]
        assert js_res["latency"]["bottleneck_stage"] == py_res["latency"]["bottleneck_stage"]
        assert js_res["barge_in"]["enabled"] == py_res["barge_in"]["enabled"]
        assert js_res["barge_in"]["within_budget"] == py_res["barge_in"]["within_budget"]

        for section in ("stages_ms", "latency", "barge_in", "economics"):
            for k, py_val in py_res[section].items():
                if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    js_val = js_res[section][k]
                    assert abs(js_val - py_val) <= 0.02, (
                        f"Drift in {section}.{k} for {cfg}: py={py_val} vs js={js_val}"
                    )
