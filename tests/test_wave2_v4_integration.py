"""Wave 2 V4 integration tests for workbench_server.py routes, built site artifacts, Cmd+K search, and 28-stage ./go."""
from __future__ import annotations

import hashlib
import json
import re
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from typing import Any

import pytest

from ai_jobs.rollout_lab import verify_receipt as verify_rollout_receipt
from ai_jobs.search_index import verify_search_index
from ai_jobs.workbench_server import REPO_ROOT, SITE_DIR, CombinedWorkbenchHandler

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


def _request_json(
    base_url: str,
    path: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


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


def test_runtime_mode_exposes_v4_wave2_endpoints(live_workbench_url: str) -> None:
    status, data = _request_json(live_workbench_url, "/runtime-mode.json")
    assert status == 200
    assert data["mode"] == "live_python_backend"
    endpoints = set(data["endpoints"])
    expected_v4 = {
        "/api/roofline/simulate",
        "/api/rollout/ledger",
        "/api/rollout/evaluate",
    }
    assert expected_v4.issubset(endpoints)


def test_roofline_simulate_live_route(live_workbench_url: str) -> None:
    status, sim = _request_json(
        live_workbench_url,
        "/api/roofline/simulate",
        method="POST",
        payload={
            "accelerator": "h100_sxm",
            "model": "llama_70b",
            "quantization": "fp8",
            "tp_degree": 2,
            "batch_size": 32,
            "prompt_tokens": 2048,
            "output_tokens": 512,
            "prefix_cache_hit_rate": 0.4,
            "peak_qps": 40.0,
            "target_util": 0.75,
            "continuous_batching": True,
            "speculative_decoding": True,
            "disaggregated_prefill_decode": True,
        },
    )
    assert status == 200
    assert sim["hardware"]["id"] == "h100_sxm"
    assert sim["roofline"]["ridge_point_flops_per_byte"] > 0
    assert sim["latency"]["ttft_ms"] > 0
    assert sim["latency"]["itl_ms"] > 0
    assert len(sim["diurnal_24h"]) == 24

    # Invalid inputs must return HTTP 400
    for bad_payload in (
        {"accelerator": "unknown_gpu"},
        {"model": "nonexistent_model"},
        {"quantization": "int2"},
        {"tp_degree": 0},
        {"unknown_key": 123},
    ):
        bad_status, bad_body = _request_json(
            live_workbench_url,
            "/api/roofline/simulate",
            method="POST",
            payload=bad_payload,
        )
        assert bad_status == 400, f"Expected 400 for {bad_payload}, got {bad_status}"
        assert bad_body["error"] == "invalid_request"


def test_rollout_ledger_and_evaluate_live_routes(live_workbench_url: str) -> None:
    status, ledger = _request_json(live_workbench_url, "/api/rollout/ledger")
    assert status == 200
    assert verify_rollout_receipt(ledger) is True
    assert ledger["releases_total"] == 12
    assert len(ledger["releases"]) == 12

    # Happy path: flat payload (matching rollout_page.py) -> PROMOTE
    status, promote_res = _request_json(
        live_workbench_url,
        "/api/rollout/evaluate",
        method="POST",
        payload={
            "baseline_version": "v2.1",
            "quality": 0.942,
            "safety": 0.995,
            "citation_precision": 0.955,
            "p95_latency_ms": 210.0,
            "error_rate": 0.0025,
            "unit_cost_usd": 0.0020,
        },
    )
    assert status == 200
    assert promote_res["decision"] == "PROMOTE"
    assert len(promote_res["stages"]) == 4

    # Happy path: nested candidate payload -> ROLLBACK on safety & quality regression
    status, rollback_res = _request_json(
        live_workbench_url,
        "/api/rollout/evaluate",
        method="POST",
        payload={
            "baseline_version": "v2.1",
            "candidate": {
                "quality": 0.85,
                "safety": 0.95,
                "citation_precision": 0.88,
                "p95_latency_ms": 420.0,
                "error_rate": 0.03,
                "unit_cost_usd": 0.0040,
            },
        },
    )
    assert status == 200
    assert rollback_res["decision"] == "ROLLBACK"
    assert rollback_res["halted_at_pct"] is not None
    assert len(rollback_res["breached_guardrails"]) >= 1

    # Invalid inputs must return HTTP 400
    for bad_payload in (
        {"baseline_version": "v9.9", "quality": 0.9},
        {"baseline_version": 123, "quality": 0.9},
        {"candidate": "not-a-dict"},
        {"quality": 0.9},  # missing required metrics
    ):
        bad_status, bad_body = _request_json(
            live_workbench_url,
            "/api/rollout/evaluate",
            method="POST",
            payload=bad_payload,
        )
        assert bad_status == 400, f"Expected 400 for {bad_payload}, got {bad_status}"
        assert bad_body["error"] == "invalid_request"


def test_built_site_includes_v4_pages_search_manifest_nav_and_guardrails() -> None:
    manifest_path = SITE_DIR / "manifest.json"
    assert manifest_path.exists(), "site/manifest.json missing; run scripts/build_site.py"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest["files"]

    v4_pages = ("roofline.html", "rollout-lab.html", "quickstart.html")
    required_assets = (*v4_pages, "kit/search.js", "assets/search-index.json")

    for rel_path in required_assets:
        full_path = SITE_DIR / rel_path
        assert full_path.exists(), f"Missing built artifact: {rel_path}"
        assert rel_path in files, f"{rel_path} missing from site/manifest.json"
        actual_sha = hashlib.sha256(full_path.read_bytes()).hexdigest()
        assert files[rel_path]["sha256"] == actual_sha

    search_index_data = json.loads((SITE_DIR / "assets/search-index.json").read_text(encoding="utf-8"))
    ok, errs = verify_search_index(search_index_data)
    assert ok, f"search-index.json failed verification: {errs}"

    for page_name in v4_pages:
        html_text = (SITE_DIR / page_name).read_text(encoding="utf-8")
        assert not re.search(
            r'<(?:link|script|img)\b[^>]+(?:href|src)=["\']https?://', html_text, re.IGNORECASE
        ), f"External CDN asset found in {page_name}"
        no_script = re.sub(
            r"<script\b[^>]*>.*?</script>", " ", html_text, flags=re.DOTALL | re.IGNORECASE
        )
        no_style = re.sub(
            r"<style\b[^>]*>.*?</style>", " ", no_script, flags=re.DOTALL | re.IGNORECASE
        )
        visible = re.sub(r"<[^>]+>", " ", no_style).lower()
        for cliche in BANNED_CLICHES:
            assert not re.search(rf"\b{re.escape(cliche)}\b", visible), (
                f"Banned cliche '{cliche}' found in {page_name}"
            )

    # Check page_shell wiring: #cmdk-trigger (NO .ck-theme), kit/search.js, and nav links
    for check_page in ("index.html", *v4_pages):
        html_text = (SITE_DIR / check_page).read_text(encoding="utf-8")
        assert '<script src="kit/search.js"></script>' in html_text
        trigger_match = re.search(r"<button\b[^>]*id=[\"']cmdk-trigger[\"'][^>]*>", html_text)
        assert trigger_match is not None, f"#cmdk-trigger missing in {check_page}"
        trigger_tag = trigger_match.group(0)
        assert "data-search-trigger" in trigger_tag
        assert "sd-search-btn" in trigger_tag
        assert "ck-theme" not in trigger_tag, f"#cmdk-trigger must NOT have .ck-theme in {check_page}"
        assert 'class="sd-more"' in html_text
        for target in v4_pages:
            assert f'href="{target}"' in html_text, f"{target} nav link missing in {check_page}"


def test_go_script_has_28_stages() -> None:
    go_text = (REPO_ROOT / "go").read_text(encoding="utf-8")
    matches = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(r'"(\d+)/(\d+)\s+', go_text)]
    assert matches, "No numbered stages found in ./go"
    totals = {total for _, total in matches}
    assert len(totals) == 1, f"Inconsistent stage totals in ./go: {totals}"
    total = next(iter(totals))
    assert total >= 28, f"Expected at least 28 stages in ./go, got {total}"
    stages = [idx for idx, _ in matches]
    assert stages == list(range(1, total + 1)), f"Expected contiguous stages 1..{total} in ./go, got {stages}"
    # Ensure search_index stage precedes build_site.py stage
    search_idx_pos = go_text.index("ai_jobs.search_index")
    build_site_pos = go_text.index("scripts/build_site.py")
    assert search_idx_pos < build_site_pos, "search_index stage must precede build_site.py in ./go"
