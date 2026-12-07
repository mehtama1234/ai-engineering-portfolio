"""Unit, invariant, CLI, HTML hygiene, and Node.js Python<->JS parity tests for Track 2 (Memory Lab)."""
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
from memory_lab_page import build_memory_lab_html

from ai_jobs.memory_lab import (
    ARCHITECTURE_CATALOG,
    DEFAULT_CONFIG,
    MAX_DRIFT_TARGET,
    MIN_CACHE_HIT_TARGET,
    MIN_MID_RECALL_TARGET,
    RECEIPT_PATH,
    SCHEMA_VERSION,
    SEMANTIC_TOKENS_PER_FACT,
    SUITE_NAME,
    SYSTEM_PROMPT_TOKENS,
    list_memory_catalog,
    load_or_run_receipt,
    sign_receipt,
    simulate_memory,
    verify_memory_suite,
    verify_receipt,
)
from ai_jobs.memory_lab import (
    main as memory_main,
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


def test_list_memory_catalog_has_four_architectures_and_returns_deep_copies():
    listed = list_memory_catalog()
    expected_ids = {
        "raw_append",
        "sliding_window",
        "rolling_summary",
        "hierarchical_compaction",
    }
    assert set(listed["architectures"].keys()) == expected_ids
    assert listed["targets"]["min_mid_recall"] == MIN_MID_RECALL_TARGET
    assert listed["targets"]["max_context_drift"] == MAX_DRIFT_TARGET
    assert listed["targets"]["min_cache_hit_rate"] == MIN_CACHE_HIT_TARGET
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "long-horizon-agent-memory-compaction-lab"
    assert RECEIPT_PATH.name == "memory_lab_receipt.json"

    # Mutating returned copies must not mutate module constants
    listed["architectures"]["raw_append"]["name"] = "TAMPERED"
    listed["default_config"]["total_turns"] = -999
    assert ARCHITECTURE_CATALOG["raw_append"]["name"] == "Raw Append"
    assert DEFAULT_CONFIG["total_turns"] == 50


def test_all_four_architectures_simulate_cleanly():
    for arch_id in ARCHITECTURE_CATALOG:
        res = simulate_memory({"architecture": arch_id})
        assert res["architecture"]["id"] == arch_id
        assert res["mode"] == "live_python_simulator"
        assert len(res["turn_series"]) == DEFAULT_CONFIG["total_turns"]
        assert len(res["comparison"]) == 4
        assert len(res["recall"]["curve_points"]) == 5
        assert 0.0 <= res["recall"]["early"] <= 1.0
        assert 0.0 <= res["recall"]["mid"] <= 1.0
        assert 0.0 <= res["recall"]["late"] <= 1.0
        assert 0.0 <= res["recall"]["overall"] <= 1.0
        assert 0.0 <= res["memory_health"]["context_drift"] <= 1.0
        assert 0.0 <= res["memory_health"]["prefix_cache_hit_rate"] <= 1.0
        assert res["cost"]["total_cost_usd"] > 0.0
        assert res["turn_series"][-1]["cumulative_cost_usd"] == res["cost"]["total_cost_usd"]

    # Explicit overrides apply cleanly
    custom = simulate_memory({"architecture": "rolling_summary", "total_turns": 30, "compaction_interval": 6})
    assert len(custom["turn_series"]) == 30
    assert custom["config"]["compaction_interval"] == 6


def test_all_eight_memory_invariants():
    raw = simulate_memory({"architecture": "raw_append"})
    slide = simulate_memory({"architecture": "sliding_window"})
    rolling = simulate_memory({"architecture": "rolling_summary"})
    hier = simulate_memory({"architecture": "hierarchical_compaction"})

    # INV-02: hierarchical beats all 3 baselines on mid-session recall
    assert hier["recall"]["mid"] >= MIN_MID_RECALL_TARGET
    assert hier["recall"]["mid"] > raw["recall"]["mid"]
    assert hier["recall"]["mid"] > slide["recall"]["mid"]
    assert hier["recall"]["mid"] > rolling["recall"]["mid"]

    # INV-03: hierarchical beats raw_append (<55% cost), sliding_window, and rolling_summary on cost efficiency
    assert hier["cost"]["total_cost_usd"] < raw["cost"]["total_cost_usd"] * 0.55
    assert hier["cost"]["total_cost_usd"] < slide["cost"]["total_cost_usd"]
    assert hier["cost"]["total_cost_usd"] < rolling["cost"]["total_cost_usd"]
    assert hier["cost"]["recall_per_dollar"] > raw["cost"]["recall_per_dollar"]
    assert hier["cost"]["recall_per_dollar"] > rolling["cost"]["recall_per_dollar"]

    # INV-04: sliding window keeps late facts but forgets early and mid facts
    assert slide["recall"]["late"] >= 0.85
    assert slide["recall"]["early"] < 0.15
    assert slide["recall"]["mid"] < 0.15

    # INV-05: raw_append in wide 32k context exhibits Lost-in-the-Middle U-shaped valley
    raw_wide = simulate_memory({"architecture": "raw_append", "max_context_tokens": 32000})
    assert raw_wide["recall"]["mid"] < raw_wide["recall"]["early"]
    assert raw_wide["recall"]["mid"] < raw_wide["recall"]["late"]

    # INV-06: hierarchical minimizes context drift
    assert hier["memory_health"]["context_drift"] <= MAX_DRIFT_TARGET
    assert hier["memory_health"]["context_drift"] < rolling["memory_health"]["context_drift"]
    assert hier["memory_health"]["context_drift"] < raw["memory_health"]["context_drift"]
    assert hier["memory_health"]["context_drift"] < slide["memory_health"]["context_drift"]

    # INV-07: prefix cache reduces cost and hierarchical maximizes hit rate
    hier_no_cache = simulate_memory({"architecture": "hierarchical_compaction", "prefix_cache_enabled": False})
    assert hier["memory_health"]["prefix_cache_hit_rate"] >= MIN_CACHE_HIT_TARGET
    assert hier["memory_health"]["prefix_cache_hit_rate"] > slide["memory_health"]["prefix_cache_hit_rate"]
    assert hier_no_cache["cost"]["total_cost_usd"] > hier["cost"]["total_cost_usd"]

    # INV-08: semantic pinning improves recall and reduces drift
    hier_no_pin = simulate_memory({"architecture": "hierarchical_compaction", "semantic_pinning": False})
    assert hier["recall"]["overall"] > hier_no_pin["recall"]["overall"]
    assert hier["memory_health"]["context_drift"] < hier_no_pin["memory_health"]["context_drift"]


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_memory("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_memory({"unknown_param": 123})

    with pytest.raises(KeyError):
        simulate_memory({"architecture": "quantum_tape"})

    for bad_num in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            simulate_memory({"input_price_per_1m_usd": bad_num})
        with pytest.raises(ValueError):
            simulate_memory({"cached_input_discount": bad_num})

    # Huge integers (10**400) must raise ValueError cleanly, never unhandled OverflowError
    with pytest.raises(ValueError):
        simulate_memory({"total_turns": 10**400})
    with pytest.raises(ValueError):
        simulate_memory({"input_price_per_1m_usd": 10**400})

    for bad_range_cfg in (
        {"total_turns": 5},
        {"total_turns": 200},
        {"sessions": 0},
        {"sessions": 20},
        {"tokens_per_turn": 10},
        {"max_context_tokens": 500},
        {"window_turns": 1},
        {"compaction_interval": 1},
        {"planted_facts": 1},
        {"output_tokens_per_turn": 10},
        {"input_price_per_1m_usd": 0.0},
        {"cached_input_discount": 0.99},
        {"output_price_per_1m_usd": 200.0},
    ):
        with pytest.raises(ValueError):
            simulate_memory(bad_range_cfg)

    for bad_type_cfg in (
        {"total_turns": True},
        {"total_turns": 50.5},
        {"input_price_per_1m_usd": True},
        {"cached_input_discount": False},
        {"semantic_pinning": "yes"},
        {"prefix_cache_enabled": 1},
    ):
        with pytest.raises(TypeError):
            simulate_memory(bad_type_cfg)


def test_receipt_signing_tamper_detection_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "memory_lab_receipt.json"
    rc = memory_main(["--verify-all", "--out", str(out_file)])
    assert rc == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["architectures_total"] == 4
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free signing: running twice yields identical SHA-256
    out_file_2 = tmp_path / "memory_lab_receipt_2.json"
    assert memory_main(["--verify-all", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["receipt_sha256"] == receipt["receipt_sha256"]

    # CLI --verify-receipt passes on valid file
    assert memory_main(["--verify-receipt", str(out_file)]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["architectures_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert memory_main(["--verify-receipt", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert memory_main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert memory_main(["--verify-receipt", str(bad_json)]) == 1

    # --list prints valid JSON with 4 architectures
    capsys.readouterr()
    assert memory_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["architectures"]) == 4

    # Default CLI prints default simulation JSON
    capsys.readouterr()
    assert memory_main([]) == 0
    default_out = json.loads(capsys.readouterr().out)
    assert default_out["architecture"]["id"] == "hierarchical_compaction"

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"k": "v", "n": 42})
    assert verify_receipt(signed) is True
    assert verify_receipt({"receipt_sha256": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["receipt_sha256"] == receipt["receipt_sha256"]


def test_memory_lab_html_hygiene_and_dual_mode():
    receipt = verify_memory_suite(write_receipt=False)
    html_out = build_memory_lab_html(page_shell, receipt=receipt)

    assert 'fetch("runtime-mode.json")' in html_out
    assert "assets/runtime-mode.json" not in html_out
    assert "/api/memory-lab/simulate" in html_out
    assert '<svg class="sd-svg" id="ml-svg-recall"' in html_out
    assert '<svg class="sd-svg" id="ml-svg-cost"' in html_out
    assert "kit/tokens.css" in html_out
    assert "var(--on-rust)" in html_out
    assert receipt["receipt_sha256"] in html_out

    for arch in ARCHITECTURE_CATALOG.values():
        assert arch["name"] in html_out

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
            f"Found banned cliche '{cliche}' in memory lab HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


def test_python_and_js_memory_lab_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = build_memory_lab_html(page_shell)
    match = re.search(
        r"(function clamp\(v, lo, hi\)[\s\S]*?function simulateMemoryStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateMemoryStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        {"architecture": "hierarchical_compaction"},
        {"architecture": "raw_append"},
        {"architecture": "sliding_window"},
        {"architecture": "rolling_summary"},
        {
            "architecture": "raw_append",
            "max_context_tokens": 32000,
            "total_turns": 60,
            "tokens_per_turn": 500,
        },
        {
            "architecture": "hierarchical_compaction",
            "semantic_pinning": False,
            "prefix_cache_enabled": False,
            "compaction_interval": 8,
            "sessions": 6,
        },
        {
            "architecture": "rolling_summary",
            "total_turns": 40,
            "compaction_interval": 5,
            "planted_facts": 18,
            "cached_input_discount": 0.5,
        },
        {
            "architecture": "sliding_window",
            "total_turns": 80,
            "window_turns": 12,
            "tokens_per_turn": 600,
            "prefix_cache_enabled": True,
        },
        {
            "architecture": "sliding_window",
            "total_turns": 25,
            "window_turns": 23,
        },
        {
            "architecture": "rolling_summary",
            "total_turns": 33,
            "compaction_interval": 17,
        },
    ]

    targets = {
        "min_mid_recall": MIN_MID_RECALL_TARGET,
        "max_context_drift": MAX_DRIFT_TARGET,
        "min_cache_hit_rate": MIN_CACHE_HIT_TARGET,
    }

    harness = (
        f"const ARCHITECTURE_CATALOG = {json.dumps(ARCHITECTURE_CATALOG)};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"const TARGETS = {json.dumps(targets)};\n"
        f"const SYSTEM_PROMPT_TOKENS = {SYSTEM_PROMPT_TOKENS};\n"
        f"const SEMANTIC_TOKENS_PER_FACT = {SEMANTIC_TOKENS_PER_FACT};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        f"console.log(JSON.stringify(cases.map(c => simulateMemoryStatic(c))));\n"
    )

    proc = subprocess.run(
        [node_bin, "-e", harness],
        capture_output=True,
        text=True,
        check=True,
    )
    js_results = json.loads(proc.stdout)
    assert len(js_results) == len(test_cases)

    for cfg, js_res in zip(test_cases, js_results, strict=True):
        py_res = simulate_memory(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert py_res["mode"] == "live_python_simulator"
        assert js_res["architecture"]["id"] == py_res["architecture"]["id"]

        for key in ("early", "mid", "late", "overall"):
            assert abs(js_res["recall"][key] - py_res["recall"][key]) <= 0.02
        assert js_res["recall"]["meets_mid_target"] == py_res["recall"]["meets_mid_target"]
        assert len(js_res["recall"]["curve_points"]) == len(py_res["recall"]["curve_points"])
        for py_pt, js_pt in zip(py_res["recall"]["curve_points"], js_res["recall"]["curve_points"], strict=True):
            assert js_pt["position_pct"] == py_pt["position_pct"]
            assert js_pt["bucket"] == py_pt["bucket"]
            assert abs(js_pt["recall"] - py_pt["recall"]) <= 0.02, (
                f"Curve point drift at {py_pt['position_pct']}% for {cfg}: py={py_pt['recall']} vs js={js_pt['recall']}"
            )

        for key in ("context_drift", "prefix_cache_hit_rate"):
            assert abs(js_res["memory_health"][key] - py_res["memory_health"][key]) <= 0.02
        assert js_res["memory_health"]["drift_within_target"] == py_res["memory_health"]["drift_within_target"]
        assert js_res["memory_health"]["cache_within_target"] == py_res["memory_health"]["cache_within_target"]
        assert js_res["memory_health"]["peak_prompt_tokens"] == py_res["memory_health"]["peak_prompt_tokens"]

        for key in ("total_cost_usd", "cost_per_turn_usd", "cache_savings_usd", "recall_per_dollar"):
            assert abs(js_res["cost"][key] - py_res["cost"][key]) <= 0.02
        assert len(js_res["turn_series"]) == len(py_res["turn_series"])
        assert abs(
            js_res["turn_series"][-1]["cumulative_cost_usd"]
            - py_res["turn_series"][-1]["cumulative_cost_usd"]
        ) <= 0.02
