"""Unit, invariant, CLI, HTML hygiene, and Node.js Python<->JS parity tests for Track 1 (Data Curation & Collapse Lab)."""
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
from data_curation_page import build_data_curation_html

from ai_jobs.data_curation_lab import (
    CORPUS_CATALOG,
    DEDUP_METHOD_CATALOG,
    DEFAULT_CONFIG,
    DISTILLATION_CATALOG,
    MAX_GENERATIONS,
    RECEIPT_PATH,
    SCHEMA_VERSION,
    SUITE_NAME,
    list_data_curation_catalog,
    load_or_run_receipt,
    sign_receipt,
    simulate_data_curation,
    verify_data_curation_suite,
    verify_receipt,
)
from ai_jobs.data_curation_lab import main as data_curation_main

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


def test_list_data_curation_catalog_and_deep_copy_immutability():
    assert RECEIPT_PATH.name == "data_curation_receipt.json"
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "synthetic-data-dedup-distillation-collapse-lab"
    assert MAX_GENERATIONS == 8

    listed = list_data_curation_catalog()
    assert set(listed["corpora"].keys()) == {
        "web_crawl_common",
        "code_repositories",
        "scientific_papers",
        "enterprise_mixed",
    }
    assert set(listed["dedup_methods"].keys()) == {"exact_hash", "simhash_64", "minhash_lsh"}
    assert set(listed["distillation_pairs"].keys()) == {
        "teacher_70b_to_8b",
        "teacher_70b_to_3b",
        "teacher_405b_to_8b",
    }

    # Mutating returned copies must not alter module constants
    listed["corpora"]["web_crawl_common"]["default_raw_tokens_t"] = -999.0
    listed["dedup_methods"]["minhash_lsh"]["near_dup_capture"] = -1.0
    listed["distillation_pairs"]["teacher_70b_to_8b"]["teacher_score"] = 0.0
    listed["default_config"]["synthetic_ratio_pct"] = -50.0

    assert CORPUS_CATALOG["web_crawl_common"]["default_raw_tokens_t"] == 10.0
    assert DEDUP_METHOD_CATALOG["minhash_lsh"]["near_dup_capture"] == 0.92
    assert DISTILLATION_CATALOG["teacher_70b_to_8b"]["teacher_score"] == 84.5
    assert DEFAULT_CONFIG["synthetic_ratio_pct"] == 30.0


def test_all_presets_simulate_cleanly():
    for cid, corpus in CORPUS_CATALOG.items():
        for did in DEDUP_METHOD_CATALOG:
            for pid in DISTILLATION_CATALOG:
                res = simulate_data_curation(
                    {"corpus": cid, "dedup_method": did, "distillation_pair": pid}
                )
                assert res["corpus"]["id"] == cid
                assert res["dedup_method"]["id"] == did
                assert res["distillation_pair"]["id"] == pid
                assert res["config"]["raw_tokens_t"] == corpus["default_raw_tokens_t"]
                assert res["dedup"]["raw_tokens_t"] >= res["dedup"]["after_dedup_tokens_t"] > 0.0
                assert res["dedup"]["after_dedup_tokens_t"] >= res["filtering"]["clean_real_tokens_t"] > 0.0
                assert 0.0 < res["filtering"]["overall_clean_yield_pct"] <= 100.0
                assert 20.0 <= res["dedup"]["unique_info_density"] <= 99.0
                assert 35.0 <= res["distillation"]["student_score"] <= 100.0
                assert 1.1 <= res["distillation"]["student_loss"] <= 4.5
                assert len(res["collapse_curve"]) == MAX_GENERATIONS
                assert len(res["funnel_stages"]) == 5
                assert res["mode"] == "live_python_simulator"

    # Explicit overrides take precedence over corpus defaults
    custom = simulate_data_curation(
        {
            "corpus": "scientific_papers",
            "raw_tokens_t": 12.5,
            "synthetic_ratio_pct": 55.0,
            "generations": 5,
        }
    )
    assert custom["config"]["raw_tokens_t"] == 12.5
    assert custom["config"]["synthetic_ratio_pct"] == 55.0
    assert len(custom["collapse_curve"]) == 5


def test_all_eight_data_curation_invariants():
    receipt = verify_data_curation_suite(write_receipt=False)
    assert receipt["invariants_passed"] == 8
    assert receipt["invariants_total"] == 8
    assert receipt["all_verified"] is True
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])

    # Direct behavioral checks on deduplication, distillation, and collapse curves
    zero_synth = simulate_data_curation({"synthetic_ratio_pct": 0.0})
    full_synth = simulate_data_curation({"synthetic_ratio_pct": 100.0})
    assert zero_synth["collapse_summary"]["final_mixed_ppl"] == zero_synth["collapse_summary"]["final_real_only_ppl"]
    assert full_synth["collapse_summary"]["final_mixed_ppl"] == full_synth["collapse_summary"]["final_pure_synthetic_ppl"]
    assert full_synth["collapse_summary"]["verdict"] == "MODEL_COLLAPSE_RISK"

    t405 = simulate_data_curation({"distillation_pair": "teacher_405b_to_8b"})
    t70 = simulate_data_curation({"distillation_pair": "teacher_70b_to_8b"})
    assert t405["distillation"]["student_score"] > t70["distillation"]["student_score"]
    assert t405["distillation"]["teacher_synth_cost_usd"] > t70["distillation"]["teacher_synth_cost_usd"]


def test_strict_input_validation():
    for non_dict in ("not-a-dict", 123, [1, 2, 3]):
        with pytest.raises(ValueError):
            simulate_data_curation(non_dict)  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_data_curation({"unknown_knob": 42})

    with pytest.raises(KeyError):
        simulate_data_curation({"corpus": "nonexistent_corpus"})

    with pytest.raises(KeyError):
        simulate_data_curation({"dedup_method": "magic_dedup"})

    with pytest.raises(KeyError):
        simulate_data_curation({"distillation_pair": "1t_to_1m"})

    # Booleans must be rejected for all numeric fields
    for bool_cfg in (
        {"raw_tokens_t": True},
        {"jaccard_threshold": False},
        {"toxicity_strictness": True},
        {"pii_strictness": False},
        {"synthetic_ratio_pct": True},
        {"distillation_temp": True},
        {"student_token_budget_b": False},
        {"generations": True},
    ):
        with pytest.raises(TypeError):
            simulate_data_curation(bool_cfg)

    for bad_type_cfg in (
        {"raw_tokens_t": "10.0"},
        {"generations": 4.5},
        {"student_token_budget_b": None},
    ):
        with pytest.raises(TypeError):
            simulate_data_curation(bad_type_cfg)

    # NaN / Inf / -Inf rejected
    for bad_num in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            simulate_data_curation({"raw_tokens_t": bad_num})
        with pytest.raises(ValueError):
            simulate_data_curation({"jaccard_threshold": bad_num})

    # Huge integer (10**400) must raise ValueError cleanly (never unhandled OverflowError)
    with pytest.raises(ValueError):
        simulate_data_curation({"raw_tokens_t": 10**400})
    with pytest.raises(ValueError):
        simulate_data_curation({"student_token_budget_b": 10**400})
    with pytest.raises(ValueError):
        simulate_data_curation({"generations": 10**400})

    # Out-of-range values
    for bad_range_cfg in (
        {"raw_tokens_t": 0.1},
        {"raw_tokens_t": 99.0},
        {"jaccard_threshold": 0.20},
        {"jaccard_threshold": 1.0},
        {"toxicity_strictness": -0.1},
        {"toxicity_strictness": 1.2},
        {"pii_strictness": -0.1},
        {"pii_strictness": 1.5},
        {"synthetic_ratio_pct": -1.0},
        {"synthetic_ratio_pct": 105.0},
        {"distillation_temp": 0.1},
        {"distillation_temp": 5.0},
        {"student_token_budget_b": 10.0},
        {"student_token_budget_b": 9000.0},
        {"generations": 1},
        {"generations": 12},
    ):
        with pytest.raises(ValueError):
            simulate_data_curation(bad_range_cfg)


def test_receipt_signing_determinism_tamper_and_cli(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    out_file = tmp_path / "data_curation_receipt.json"
    rc = data_curation_main(["--verify-all", "--out", str(out_file)])
    assert rc == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["corpora_total"] == 4
    assert receipt["dedup_methods_total"] == 3
    assert receipt["distillation_pairs_total"] == 3
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free signing: running twice produces identical SHA-256
    out_file_2 = tmp_path / "data_curation_receipt_2.json"
    assert data_curation_main(["--verify-all", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["receipt_sha256"] == receipt["receipt_sha256"]

    # --verify-receipt passes on valid receipt
    assert data_curation_main(["--verify-receipt", str(out_file)]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["corpora_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert data_curation_main(["--verify-receipt", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert data_curation_main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert data_curation_main(["--verify-receipt", str(bad_json)]) == 1

    # --list prints catalog JSON
    capsys.readouterr()
    assert data_curation_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["corpora"]) == 4
    assert len(listed["dedup_methods"]) == 3
    assert len(listed["distillation_pairs"]) == 3

    # Default CLI prints default simulation JSON
    capsys.readouterr()
    assert data_curation_main([]) == 0
    default_out = json.loads(capsys.readouterr().out)
    assert default_out["corpus"]["id"] == "web_crawl_common"
    assert default_out["mode"] == "live_python_simulator"

    # sign_receipt & load_or_run_receipt
    signed = sign_receipt({"a": 1, "b": "ok"})
    assert verify_receipt(signed) is True
    assert verify_receipt({"receipt_sha256": "too_short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["receipt_sha256"] == receipt["receipt_sha256"]


def test_data_curation_html_hygiene_and_dual_mode():
    receipt = verify_data_curation_suite(write_receipt=False)
    html_out = build_data_curation_html(page_shell, receipt=receipt)

    assert 'fetch("runtime-mode.json")' in html_out
    assert "assets/runtime-mode.json" not in html_out
    assert "/api/data-curation/simulate" in html_out
    assert '<svg class="sd-svg" id="dc-svg-collapse"' in html_out
    assert '<svg class="sd-svg" id="dc-svg-funnel"' in html_out
    assert html_out.count("<svg ") >= 2
    assert "Everyday Mental Model" in html_out
    assert "kit/tokens.css" in html_out
    assert "var(--on-rust)" in html_out
    assert receipt["receipt_sha256"] in html_out

    for c in CORPUS_CATALOG.values():
        assert c["name"] in html_out
    for d in DEDUP_METHOD_CATALOG.values():
        assert d["name"] in html_out

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
            f"Found banned cliche '{cliche}' in Data Curation lab HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


def test_python_and_js_data_curation_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = build_data_curation_html(page_shell)
    match = re.search(
        r"(function clamp\(v, lo, hi\)[\s\S]*?function simulateDataCurationStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateDataCurationStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        {"corpus": "web_crawl_common", "dedup_method": "minhash_lsh", "distillation_pair": "teacher_70b_to_8b"},
        {"corpus": "code_repositories", "dedup_method": "simhash_64", "distillation_pair": "teacher_70b_to_3b"},
        {"corpus": "scientific_papers", "dedup_method": "exact_hash", "distillation_pair": "teacher_405b_to_8b"},
        {"corpus": "enterprise_mixed", "dedup_method": "minhash_lsh", "distillation_pair": "teacher_70b_to_8b"},
        {
            "corpus": "web_crawl_common",
            "dedup_method": "minhash_lsh",
            "raw_tokens_t": 25.0,
            "jaccard_threshold": 0.56,
            "toxicity_strictness": 0.95,
            "pii_strictness": 0.90,
            "synthetic_ratio_pct": 0.0,
            "distillation_temp": 1.2,
            "student_token_budget_b": 1200.0,
            "generations": 8,
        },
        {
            "corpus": "web_crawl_common",
            "dedup_method": "exact_hash",
            "raw_tokens_t": 5.0,
            "jaccard_threshold": 0.94,
            "toxicity_strictness": 0.15,
            "pii_strictness": 0.20,
            "synthetic_ratio_pct": 100.0,
            "distillation_temp": 2.6,
            "student_token_budget_b": 150.0,
            "generations": 8,
        },
        {
            "corpus": "code_repositories",
            "dedup_method": "minhash_lsh",
            "distillation_pair": "teacher_405b_to_8b",
            "raw_tokens_t": 8.0,
            "jaccard_threshold": 0.72,
            "toxicity_strictness": 0.50,
            "pii_strictness": 0.85,
            "synthetic_ratio_pct": 65.0,
            "distillation_temp": 1.8,
            "student_token_budget_b": 2500.0,
            "generations": 6,
        },
        {
            "corpus": "enterprise_mixed",
            "dedup_method": "simhash_64",
            "distillation_pair": "teacher_70b_to_3b",
            "raw_tokens_t": 18.0,
            "jaccard_threshold": 0.84,
            "toxicity_strictness": 0.75,
            "pii_strictness": 0.95,
            "synthetic_ratio_pct": 40.0,
            "distillation_temp": 0.7,
            "student_token_budget_b": 800.0,
            "generations": 4,
        },
        {
            "corpus": "scientific_papers",
            "dedup_method": "minhash_lsh",
            "distillation_pair": "teacher_70b_to_8b",
            "raw_tokens_t": 2.5,
            "jaccard_threshold": 0.66,
            "toxicity_strictness": 0.30,
            "pii_strictness": 0.40,
            "synthetic_ratio_pct": 20.0,
            "distillation_temp": 1.6,
            "student_token_budget_b": 3500.0,
            "generations": 8,
        },
    ]

    harness = (
        f"const CORPORA = {json.dumps(CORPUS_CATALOG)};\n"
        f"const DEDUP_METHODS = {json.dumps(DEDUP_METHOD_CATALOG)};\n"
        f"const DISTILLATION_PAIRS = {json.dumps(DISTILLATION_CATALOG)};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        f"console.log(JSON.stringify(cases.map(c => simulateDataCurationStatic(c))));\n"
    )
    proc = subprocess.run(
        [node_bin, "-e", harness],
        capture_output=True,
        text=True,
        check=True,
    )
    js_results = json.loads(proc.stdout)
    assert len(js_results) == len(test_cases)

    for cfg, js_res in zip(test_cases, js_results):
        py_res = simulate_data_curation(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["collapse_summary"]["verdict"] == py_res["collapse_summary"]["verdict"]

        for section in ("dedup", "filtering", "distillation", "collapse_summary"):
            for key, py_val in py_res[section].items():
                if isinstance(py_val, (int, float)):
                    assert abs(float(js_res[section][key]) - float(py_val)) <= 0.02, (
                        f"Parity mismatch on {section}.{key} for {cfg}: "
                        f"js={js_res[section][key]} vs py={py_val}"
                    )

        assert len(js_res["collapse_curve"]) == len(py_res["collapse_curve"])
        for js_pt, py_pt in zip(js_res["collapse_curve"], py_res["collapse_curve"]):
            assert js_pt["generation"] == py_pt["generation"]
            for field in (
                "real_only_ppl",
                "mixed_ppl",
                "pure_synthetic_ppl",
                "real_only_tail_var_pct",
                "mixed_tail_var_pct",
                "pure_synthetic_tail_var_pct",
            ):
                assert abs(float(js_pt[field]) - float(py_pt[field])) <= 0.02

        assert len(js_res["funnel_stages"]) == len(py_res["funnel_stages"])
        for js_st, py_st in zip(js_res["funnel_stages"], py_res["funnel_stages"]):
            assert js_st["id"] == py_st["id"]
            assert abs(float(js_st["tokens_t"]) - float(py_st["tokens_t"])) <= 0.02
            assert abs(float(js_st["pct_of_raw"]) - float(py_st["pct_of_raw"])) <= 0.02
