"""Unit, invariant, CLI, HTML hygiene, and Node.js Python<->JS parity tests for Track 3 (ANN Index Lab)."""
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

from ann_index_page import build_ann_index_html
from build_site import page_shell

from ai_jobs.ann_index_lab import (
    DEFAULT_CONFIG,
    FILTER_MODE_CATALOG,
    INDEX_FAMILY_CATALOG,
    RAW_BYTES_PER_VECTOR,
    RECEIPT_PATH,
    SCALE_POINTS_M,
    SCHEMA_VERSION,
    SELECTIVITY_SWEEP_PCT,
    SUITE_NAME,
    VALID_SUBQUANTIZERS,
    VECTOR_DIM,
    list_ann_index_catalog,
    load_or_run_receipt,
    sign_receipt,
    simulate_ann_index,
    verify_ann_index_suite,
    verify_receipt,
)
from ai_jobs.ann_index_lab import (
    main as ann_main,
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


def test_list_ann_index_catalog_returns_deep_copies():
    listed = list_ann_index_catalog()
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "vector-db-ann-index-internals-lab"
    assert RECEIPT_PATH.name == "ann_index_receipt.json"
    assert set(listed["index_families"].keys()) == {"flat", "hnsw", "ivf_pq", "diskann"}
    assert set(listed["filter_modes"].keys()) == {"pre_filter", "post_filter"}
    assert listed["vector_dim"] == VECTOR_DIM == 1536
    assert listed["scale_points_m"] == list(SCALE_POINTS_M)
    assert listed["selectivity_sweep_pct"] == list(SELECTIVITY_SWEEP_PCT)
    assert listed["valid_subquantizers"] == list(VALID_SUBQUANTIZERS)

    # Mutating returned copies must not mutate module constants
    listed["index_families"]["hnsw"]["name"] = "MUTATED"
    listed["filter_modes"]["pre_filter"]["name"] = "MUTATED"
    listed["default_config"]["num_vectors_m"] = 999.0
    assert INDEX_FAMILY_CATALOG["hnsw"]["name"] == "HNSW (Hierarchical Graph)"
    assert FILTER_MODE_CATALOG["pre_filter"]["name"] == "Pre-Filtering (Bitmap-Guided Traversal)"
    assert DEFAULT_CONFIG["num_vectors_m"] == 10.0


def test_all_index_families_and_filter_modes_simulate_cleanly():
    for fam_id in INDEX_FAMILY_CATALOG:
        for mode_id in FILTER_MODE_CATALOG:
            res = simulate_ann_index(
                {
                    "index_family": fam_id,
                    "filter_mode": mode_id,
                    "num_vectors_m": 10.0,
                    "filter_selectivity_pct": 10.0,
                }
            )
            assert res["index_family"]["id"] == fam_id
            assert res["filter_mode"]["id"] == mode_id
            assert res["vector_dim"] == 1536
            m = res["metrics"]
            assert 0.0 < m["recall_at_10_pct"] <= 100.0
            assert m["qps"] > 0.0
            assert m["p95_latency_ms"] > m["p50_latency_ms"] > 0.0
            assert m["ram_footprint_gb"] > 0.0
            assert m["ssd_footprint_gb"] > 0.0
            assert m["build_time_minutes"] > 0.0
            assert len(res["pareto_frontier"]) == 17
            assert len(res["selectivity_curve"]) == len(SELECTIVITY_SWEEP_PCT)
            assert res["mode"] == "live_python_simulator"


def test_all_eight_ann_physics_invariants():
    receipt = verify_ann_index_suite(write_receipt=False)
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])

    # Direct behavioral checks
    flat_10m = simulate_ann_index({"index_family": "flat", "filter_selectivity_pct": 100.0})
    hnsw_10m = simulate_ann_index({"index_family": "hnsw", "filter_selectivity_pct": 100.0})
    ivf_10m = simulate_ann_index({"index_family": "ivf_pq", "filter_selectivity_pct": 100.0})
    disk_10m = simulate_ann_index({"index_family": "diskann", "filter_selectivity_pct": 100.0})

    # INV-02: Flat exact recall and slowest QPS
    assert flat_10m["metrics"]["recall_at_10_pct"] == 100.0
    assert flat_10m["metrics"]["qps"] < disk_10m["metrics"]["qps"] < hnsw_10m["metrics"]["qps"] < ivf_10m["metrics"]["qps"]

    # INV-03: HNSW ef_search trades QPS for Recall
    ef32 = simulate_ann_index({"index_family": "hnsw", "ef_search": 32, "filter_selectivity_pct": 100.0})
    ef512 = simulate_ann_index({"index_family": "hnsw", "ef_search": 512, "filter_selectivity_pct": 100.0})
    assert ef32["metrics"]["recall_at_10_pct"] < hnsw_10m["metrics"]["recall_at_10_pct"] < ef512["metrics"]["recall_at_10_pct"]
    assert ef32["metrics"]["qps"] > hnsw_10m["metrics"]["qps"] > ef512["metrics"]["qps"]

    # INV-04 & INV-05: IVF-PQ & DiskANN cut RAM >10x vs HNSW
    assert ivf_10m["metrics"]["ram_footprint_gb"] * 10.0 < hnsw_10m["metrics"]["ram_footprint_gb"]
    hnsw_100m = simulate_ann_index({"index_family": "hnsw", "num_vectors_m": 100.0, "filter_selectivity_pct": 100.0})
    disk_100m = simulate_ann_index({"index_family": "diskann", "num_vectors_m": 100.0, "filter_selectivity_pct": 100.0})
    assert disk_100m["metrics"]["ram_footprint_gb"] * 10.0 < hnsw_100m["metrics"]["ram_footprint_gb"]
    assert disk_100m["metrics"]["recall_at_10_pct"] > 90.0

    # INV-06: Selectivity collapse at 1% selectivity for post-filter vs pre-filter
    pre_1 = simulate_ann_index({"index_family": "hnsw", "filter_mode": "pre_filter", "filter_selectivity_pct": 1.0})
    post_1 = simulate_ann_index({"index_family": "hnsw", "filter_mode": "post_filter", "filter_selectivity_pct": 1.0})
    assert post_1["metrics"]["recall_at_10_pct"] < 15.0
    assert pre_1["metrics"]["recall_at_10_pct"] > 85.0
    assert post_1["verdict"]["bottleneck"] == "selectivity_collapse"


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_ann_index("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_ann_index({"unknown_param": 123})

    with pytest.raises(KeyError):
        simulate_ann_index({"index_family": "scann_v99"})

    with pytest.raises(KeyError):
        simulate_ann_index({"filter_mode": "magic_filter"})

    for bad_num in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            simulate_ann_index({"num_vectors_m": bad_num})
        with pytest.raises(ValueError):
            simulate_ann_index({"filter_selectivity_pct": bad_num})

    # Huge integers (10**400) must raise ValueError, never unhandled OverflowError
    with pytest.raises(ValueError):
        simulate_ann_index({"num_vectors_m": 10**400})
    with pytest.raises(ValueError):
        simulate_ann_index({"ef_search": 10**400})

    for bad_range_cfg in (
        {"num_vectors_m": 0.5},
        {"num_vectors_m": 101.0},
        {"filter_selectivity_pct": 0.5},
        {"filter_selectivity_pct": 105.0},
        {"hnsw_m": 4},
        {"hnsw_m": 128},
        {"ef_search": 8},
        {"ef_search": 1024},
        {"ivf_nlist": 128},
        {"ivf_nlist": 100000},
        {"ivf_nprobe": 0},
        {"ivf_nprobe": 2048},
        {"ivf_nlist": 256, "ivf_nprobe": 512},  # cross-field: nprobe > nlist
        {"pq_subquantizers": 100},              # cross-field: 1536 % 100 != 0
        {"pq_subquantizers": 4},
        {"vamana_r": 16},
        {"diskann_beam_width": 8},
        {"top_k": 0},
    ):
        with pytest.raises(ValueError):
            simulate_ann_index(bad_range_cfg)

    for bad_type_cfg in (
        {"hnsw_m": True},
        {"ef_search": False},
        {"num_vectors_m": True},
        {"filter_selectivity_pct": False},
        {"hnsw_m": 32.5},
        {"ivf_nlist": "4096"},
        {"num_vectors_m": "10"},
    ):
        with pytest.raises(TypeError):
            simulate_ann_index(bad_type_cfg)


def test_receipt_signing_determinism_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "ann_index_receipt.json"
    rc = ann_main(["--verify-all", "--out", str(out_file)])
    assert rc == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["index_families_total"] == 4
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free signing
    out_file_2 = tmp_path / "ann_index_receipt_2.json"
    assert ann_main(["--verify-all", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["receipt_sha256"] == receipt["receipt_sha256"]

    # CLI --verify-receipt passes on valid file
    assert ann_main(["--verify-receipt", str(out_file)]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["index_families_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert ann_main(["--verify-receipt", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert ann_main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert ann_main(["--verify-receipt", str(bad_json)]) == 1

    # --list prints valid JSON
    capsys.readouterr()
    assert ann_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["index_families"]) == 4
    assert len(listed["filter_modes"]) == 2

    # Default CLI prints default simulation JSON
    capsys.readouterr()
    assert ann_main([]) == 0
    default_out = json.loads(capsys.readouterr().out)
    assert default_out["index_family"]["id"] == "hnsw"
    assert default_out["mode"] == "live_python_simulator"

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"k": "v", "n": 42})
    assert verify_receipt(signed) is True
    assert verify_receipt({"receipt_sha256": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["receipt_sha256"] == receipt["receipt_sha256"]


def test_ann_index_html_hygiene_and_dual_mode():
    receipt = verify_ann_index_suite(write_receipt=False)
    html_out = build_ann_index_html(page_shell, receipt=receipt)

    assert 'fetch("runtime-mode.json")' in html_out
    assert "assets/runtime-mode.json" not in html_out
    assert "/api/ann-index/simulate" in html_out
    assert "Everyday Mental Model" in html_out
    assert 'id="ann-svg-pareto"' in html_out
    assert 'id="ann-svg-selectivity"' in html_out
    assert html_out.count('<svg class="sd-svg"') >= 2
    assert "kit/tokens.css" in html_out
    assert "var(--on-rust)" in html_out
    assert receipt["receipt_sha256"] in html_out

    for fam in INDEX_FAMILY_CATALOG.values():
        assert fam["name"] in html_out

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
            f"Found banned cliche '{cliche}' in ANN index lab HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


def test_python_and_js_ann_index_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = build_ann_index_html(page_shell)
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateAnnIndexStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateAnnIndexStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        {"index_family": "flat", "num_vectors_m": 1.0, "filter_mode": "pre_filter", "filter_selectivity_pct": 100.0},
        {"index_family": "flat", "num_vectors_m": 25.0, "filter_mode": "post_filter", "filter_selectivity_pct": 5.0},
        {"index_family": "hnsw", "num_vectors_m": 10.0, "hnsw_m": 32, "ef_search": 128, "filter_mode": "pre_filter", "filter_selectivity_pct": 10.0},
        {"index_family": "hnsw", "num_vectors_m": 100.0, "hnsw_m": 64, "ef_search": 512, "filter_mode": "post_filter", "filter_selectivity_pct": 1.0},
        {"index_family": "hnsw", "num_vectors_m": 5.0, "hnsw_m": 16, "ef_search": 32, "filter_mode": "pre_filter", "filter_selectivity_pct": 50.0},
        {"index_family": "ivf_pq", "num_vectors_m": 10.0, "ivf_nlist": 4096, "ivf_nprobe": 64, "pq_subquantizers": 96, "filter_mode": "pre_filter", "filter_selectivity_pct": 100.0},
        {"index_family": "ivf_pq", "num_vectors_m": 50.0, "ivf_nlist": 16384, "ivf_nprobe": 256, "pq_subquantizers": 192, "filter_mode": "post_filter", "filter_selectivity_pct": 2.0},
        {"index_family": "diskann", "num_vectors_m": 10.0, "vamana_r": 64, "diskann_beam_width": 64, "pq_subquantizers": 96, "filter_mode": "pre_filter", "filter_selectivity_pct": 10.0},
        {"index_family": "diskann", "num_vectors_m": 100.0, "vamana_r": 128, "diskann_beam_width": 256, "pq_subquantizers": 64, "filter_mode": "pre_filter", "filter_selectivity_pct": 1.0},
        {"index_family": "diskann", "num_vectors_m": 25.0, "vamana_r": 32, "diskann_beam_width": 16, "pq_subquantizers": 48, "filter_mode": "post_filter", "filter_selectivity_pct": 20.0},
    ]

    harness = (
        f"const INDEX_FAMILY_CATALOG = {json.dumps(INDEX_FAMILY_CATALOG)};\n"
        f"const FILTER_MODE_CATALOG = {json.dumps(FILTER_MODE_CATALOG)};\n"
        f"const VECTOR_DIM = {VECTOR_DIM};\n"
        f"const RAW_BYTES_PER_VECTOR = {RAW_BYTES_PER_VECTOR};\n"
        f"const SELECTIVITY_SWEEP_PCT = {json.dumps(list(SELECTIVITY_SWEEP_PCT))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateAnnIndexStatic(c));\n"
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
        py_res = simulate_ann_index(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["verdict"]["status"] == py_res["verdict"]["status"]
        assert js_res["verdict"]["bottleneck"] == py_res["verdict"]["bottleneck"]

        for k, py_val in py_res["metrics"].items():
            if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                js_val = js_res["metrics"][k]
                assert abs(js_val - py_val) <= 0.02, (
                    f"Drift in metrics.{k} for {cfg}: py={py_val} vs js={js_val}"
                )

        assert len(js_res["pareto_frontier"]) == len(py_res["pareto_frontier"])
        for py_pt, js_pt in zip(py_res["pareto_frontier"], js_res["pareto_frontier"]):
            assert js_pt["index_family"] == py_pt["index_family"]
            assert js_pt["knob_label"] == py_pt["knob_label"]
            for k in ("recall_at_10_pct", "qps", "p95_latency_ms", "ram_footprint_gb"):
                assert abs(js_pt[k] - py_pt[k]) <= 0.02, (
                    f"Pareto drift in {k} ({py_pt['knob_label']}) for {cfg}: py={py_pt[k]} vs js={js_pt[k]}"
                )

        assert len(js_res["selectivity_curve"]) == len(py_res["selectivity_curve"])
        for py_pt, js_pt in zip(py_res["selectivity_curve"], js_res["selectivity_curve"]):
            assert js_pt["selectivity_pct"] == py_pt["selectivity_pct"]
            for k in ("pre_filter_recall_pct", "post_filter_recall_pct", "recall_gap_pct", "pre_filter_p95_ms", "post_filter_p95_ms"):
                assert abs(js_pt[k] - py_pt[k]) <= 0.02, (
                    f"Selectivity curve drift in {k} at {py_pt['selectivity_pct']}% for {cfg}: py={py_pt[k]} vs js={js_pt[k]}"
                )
