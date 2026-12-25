"""Wave 2 Frontier Integration tests (Data Curation, Edge Quant, ANN Index).

Verifies live workbench_server POST routes (+ clean HTTP 400 validation),
21-receipt Command Center snapshot, 50-op OpenAPI 3.1 spec, 49-page / 147-item
search index, grouped nav links, studio bundle (21 receipts, 11 simulators),
and 44-stage ./go pipeline ordering.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
SITE_DIR = REPO_ROOT / "site"
STUDIO_BUNDLE_PATH = REPO_ROOT / "web" / "public" / "data" / "studio-bundle.json"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_jobs.command_center import verify_command_center_snapshot  # noqa: E402
from ai_jobs.openapi_gen import validate_openapi_spec  # noqa: E402
from ai_jobs.search_index import EXPECTED_COUNTS, verify_search_index  # noqa: E402
from ai_jobs.workbench_server import CombinedWorkbenchHandler  # noqa: E402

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

FRONTIER_PAGES = (
    "data-curation-lab.html",
    "edge-quant-lab.html",
    "ann-index-lab.html",
)

FRONTIER_ROUTES = (
    "/api/data-curation/simulate",
    "/api/edge-quant/simulate",
    "/api/ann-index/simulate",
)


@pytest.fixture(scope="module")
def live_workbench_url() -> str:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), CombinedWorkbenchHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=2)


def _request_json(
    base_url: str,
    path: str,
    *,
    method: str = "GET",
    payload: Any | None = None,
    raw_body: bytes | None = None,
) -> tuple[int, Any]:
    headers: dict[str, str] = {}
    data: bytes | None = raw_body
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif raw_body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = {"raw": body}
        return exc.code, parsed


def test_runtime_mode_advertises_frontier_endpoints(live_workbench_url: str) -> None:
    status, data = _request_json(live_workbench_url, "/runtime-mode.json")
    assert status == 200
    assert data["mode"] == "live_python_backend"
    endpoints = data["endpoints"]
    for route in FRONTIER_ROUTES:
        assert route in endpoints, f"{route} missing from /runtime-mode.json"


def test_live_post_data_curation_simulate_and_validation(live_workbench_url: str) -> None:
    status, res = _request_json(
        live_workbench_url,
        "/api/data-curation/simulate",
        method="POST",
        payload={"corpus": "web_crawl_common", "synthetic_ratio_pct": 35.0, "generations": 8},
    )
    assert status == 200
    assert res["mode"] == "live_python_simulator"
    assert len(res["collapse_curve"]) == 8
    assert res["collapse_summary"]["final_pure_synthetic_ppl"] > res["collapse_summary"]["final_real_only_ppl"]

    # Validation edge cases -> clean HTTP 400
    for bad_raw in (
        b"{not valid json",
        b'["not-an-object"]',
        b'{"unknown_param": 1}',
        b'{"synthetic_ratio_pct": true}',
        b'{"synthetic_ratio_pct": NaN}',
        f'{{"raw_tokens_t": {"9" * 400}}}'.encode(),
        f'{{"raw_tokens_t": {"9" * 4400}}}'.encode(),
        b'{"generations": 99}',
    ):
        code, err = _request_json(live_workbench_url, "/api/data-curation/simulate", method="POST", raw_body=bad_raw)
        assert code == 400, f"Expected 400 for {bad_raw!r}, got {code}: {err}"


def test_live_post_edge_quant_simulate_and_validation(live_workbench_url: str) -> None:
    status, res = _request_json(
        live_workbench_url,
        "/api/edge-quant/simulate",
        method="POST",
        payload={"model": "8b", "device": "snapdragon_x_elite", "quant_format": "gguf_q4_k_m"},
    )
    assert status == 200
    assert res["mode"] == "live_python_simulator"
    assert res["memory"]["total_ram_gb"] > 0
    assert res["performance"]["decode_tps"] > 0
    assert "verdict" in res

    for bad_raw in (
        b"{not valid json",
        b'{"unknown_field": 123}',
        b'{"context_length": true}',
        b'{"ambient_temp_c": Infinity}',
        f'{{"ambient_temp_c": {"9" * 400}}}'.encode(),
        f'{{"ambient_temp_c": {"9" * 4400}}}'.encode(),
        b'{"model": "nonexistent_model"}',
    ):
        code, err = _request_json(live_workbench_url, "/api/edge-quant/simulate", method="POST", raw_body=bad_raw)
        assert code == 400, f"Expected 400 for {bad_raw!r}, got {code}: {err}"


def test_live_post_ann_index_simulate_and_validation(live_workbench_url: str) -> None:
    status, res = _request_json(
        live_workbench_url,
        "/api/ann-index/simulate",
        method="POST",
        payload={"index_family": "hnsw", "num_vectors_m": 10.0, "hnsw_m": 32, "ef_search": 128},
    )
    assert status == 200
    assert res["mode"] == "live_python_simulator"
    assert 0 < res["metrics"]["recall_at_10_pct"] <= 100.0
    assert res["metrics"]["qps"] > 0
    assert len(res["selectivity_curve"]) >= 5

    for bad_raw in (
        b"{not valid json",
        b'{"bogus_key": 1}',
        b'{"ef_search": false}',
        b'{"num_vectors_m": NaN}',
        f'{{"num_vectors_m": {"9" * 400}}}'.encode(),
        f'{{"num_vectors_m": {"9" * 4400}}}'.encode(),
        b'{"filter_selectivity_pct": 500}',
    ):
        code, err = _request_json(live_workbench_url, "/api/ann-index/simulate", method="POST", raw_body=bad_raw)
        assert code == 400, f"Expected 400 for {bad_raw!r}, got {code}: {err}"


def test_command_center_21_receipts_and_openapi_50_ops(live_workbench_url: str) -> None:
    status, snap = _request_json(live_workbench_url, "/api/command-center/snapshot")
    assert status == 200
    check = verify_command_center_snapshot(snap)
    assert check["verified"] is True, f"Snapshot errors: {check['errors']}"
    assert check["receipts_total"] == 31
    assert check["receipts_verified"] == 31
    receipt_ids = {r["id"] for r in snap["payload"]["receipts"]}
    for rid in ("data_curation_receipt", "edge_quant_receipt", "ann_index_receipt"):
        assert rid in receipt_ids

    status_oa, spec = _request_json(live_workbench_url, "/api/openapi.json")
    assert status_oa == 200
    assert spec["openapi"] == "3.1.0"
    ok, errs = validate_openapi_spec(spec, root=REPO_ROOT)
    assert ok, f"OpenAPI validation errors: {errs}"
    op_count = sum(len(methods) for methods in spec["paths"].values())
    assert op_count >= 60
    for route in FRONTIER_ROUTES:
        assert route in spec["paths"] and "post" in spec["paths"][route]


def test_site_artifacts_grouped_nav_search_index_and_studio_bundle() -> None:
    manifest = json.loads((SITE_DIR / "manifest.json").read_text(encoding="utf-8"))
    files = manifest["files"]

    for page_name in FRONTIER_PAGES:
        full_path = SITE_DIR / page_name
        assert full_path.is_file(), f"Missing built page: {page_name}"
        assert page_name in files, f"{page_name} missing from site/manifest.json"
        assert files[page_name]["sha256"] == hashlib.sha256(full_path.read_bytes()).hexdigest()

        html_text = full_path.read_text(encoding="utf-8")
        assert 'data-nav-group="labs"' in html_text
        for target in FRONTIER_PAGES:
            assert f'href="{target}"' in html_text
        assert not re.search(
            r'<(?:link|script|img)\b[^>]+(?:href|src)=["\']https?://', html_text, re.IGNORECASE
        ), f"External CDN asset found in {page_name}"
        no_script = re.sub(r"<script\b[^>]*>.*?</script>", " ", html_text, flags=re.DOTALL | re.IGNORECASE)
        no_style = re.sub(r"<style\b[^>]*>.*?</style>", " ", no_script, flags=re.DOTALL | re.IGNORECASE)
        visible = re.sub(r"<[^>]+>", " ", no_style).lower()
        for cliche in BANNED_CLICHES:
            assert not re.search(rf"\b{re.escape(cliche)}\b", visible), (
                f"Banned cliche '{cliche}' found in {page_name}"
            )

    search_data = json.loads((SITE_DIR / "assets/search-index.json").read_text(encoding="utf-8"))
    ok, errs = verify_search_index(search_data)
    assert ok, f"search-index.json invalid: {errs}"
    assert search_data["counts"]["pages"] == EXPECTED_COUNTS["pages"] == 58
    assert search_data["counts"]["total"] == sum(EXPECTED_COUNTS.values()) == 156
    hrefs = {item["href"] for item in search_data["items"]}
    for page_name in FRONTIER_PAGES:
        assert page_name in hrefs

    bundle = json.loads(STUDIO_BUNDLE_PATH.read_text(encoding="utf-8"))
    cc_summary = bundle["command_center"]["payload"]["summary"]
    assert cc_summary["receipts_total"] == 31
    assert cc_summary["receipts_verified"] == 31
    assert len(bundle["simulators"]) == 20
    for key in (
        "data_curation",
        "edge_quant",
        "ann_index",
        "specdecode",
        "multiregion",
        "toolbench",
        "kernel_fusion",
        "privacy_guardrails",
        "eval_flywheel",
        "moe_routing",
        "testtime_scaling",
        "multimodal_vlm",
    ):
        assert key in bundle["simulators"]


def test_go_script_has_44_stages_in_order() -> None:
    go_text = (REPO_ROOT / "go").read_text(encoding="utf-8")
    matches = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(r'"(\d+)/(\d+)\s+', go_text)]
    assert {total for _, total in matches} == {55}
    assert [idx for idx, _ in matches] == list(range(1, 56))

    finops_pos = go_text.index("ai_jobs.finops_lab")
    dc_pos = go_text.index("ai_jobs.data_curation_lab")
    eq_pos = go_text.index("ai_jobs.edge_quant_lab")
    ann_pos = go_text.index("ai_jobs.ann_index_lab")
    sp_pos = go_text.index("ai_jobs.specdecode_lab")
    mr_pos = go_text.index("ai_jobs.multiregion_lab")
    tb_pos = go_text.index("ai_jobs.toolbench_lab")
    kf_pos = go_text.index("ai_jobs.kernel_fusion_lab")
    pg_pos = go_text.index("ai_jobs.privacy_guardrails_lab")
    ef_pos = go_text.index("ai_jobs.eval_flywheel_lab")
    moe_pos = go_text.index("ai_jobs.moe_routing_lab")
    tt_pos = go_text.index("ai_jobs.testtime_scaling_lab")
    mv_pos = go_text.index("ai_jobs.multimodal_vlm_lab")
    cc_pos = go_text.index("ai_jobs.command_center")
    assert finops_pos < dc_pos < eq_pos < ann_pos < sp_pos < mr_pos < tb_pos < kf_pos < pg_pos < ef_pos < moe_pos < tt_pos < mv_pos < cc_pos
