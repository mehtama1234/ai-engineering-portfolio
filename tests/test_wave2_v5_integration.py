"""Wave 2 V5 integration tests for workbench_server.py routes, built site artifacts, search index, and 31-stage ./go."""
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

from ai_jobs.posttrain_lab import verify_receipt as verify_posttrain_receipt
from ai_jobs.rag_lab import verify_receipt as verify_rag_receipt
from ai_jobs.search_index import EXPECTED_COUNTS, verify_search_index
from ai_jobs.voice_lab import verify_receipt as verify_voice_receipt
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


def test_runtime_mode_exposes_v5_wave2_endpoints(live_workbench_url: str) -> None:
    status, data = _request_json(live_workbench_url, "/runtime-mode.json")
    assert status == 200
    assert data["mode"] == "live_python_backend"
    endpoints = set(data["endpoints"])
    expected_v5 = {
        "/api/posttrain/simulate",
        "/api/rag-lab/query",
        "/api/voice-lab/simulate",
    }
    assert expected_v5.issubset(endpoints)


def test_posttrain_simulate_live_route(live_workbench_url: str) -> None:
    status, sim = _request_json(
        live_workbench_url,
        "/api/posttrain/simulate",
        method="POST",
        payload={
            "model": "base_32b",
            "method": "qlora",
            "optimizer": "paged_adamw_8bit",
            "gpu": "h100_80gb",
            "num_gpus": 4,
            "lora_rank": 16,
            "activation_checkpointing": True,
        },
    )
    assert status == 200
    assert sim["model_info"]["id"] == "base_32b"
    assert sim["method_info"]["id"] == "qlora"
    assert sim["parameters"]["trainable_params"] > 0
    assert sim["memory"]["vram_per_gpu_gb"] > 0
    assert sim["economics"]["gpu_hours"] > 0
    assert len(sim["training_curve"]) > 0

    for bad_payload in (
        {"model": "unknown_model"},
        {"method": "rlhf_magic"},
        {"lora_rank": 0},
        {"num_gpus": -1},
        {"unknown_field": True},
    ):
        bad_status, bad_body = _request_json(
            live_workbench_url,
            "/api/posttrain/simulate",
            method="POST",
            payload=bad_payload,
        )
        assert bad_status == 400, f"Expected 400 for {bad_payload}, got {bad_status}"
        assert bad_body["error"] == "invalid_request"


def test_rag_lab_query_live_route(live_workbench_url: str) -> None:
    status, res = _request_json(
        live_workbench_url,
        "/api/rag-lab/query",
        method="POST",
        payload={
            "query": "KV-cache OOM H100 paged attention",
            "pipeline": "hybrid_rerank",
            "chunk_size": 120,
            "chunk_overlap": 24,
            "top_k": 5,
            "include_benchmark": True,
        },
    )
    assert status == 200
    assert res["pipeline"] == "hybrid_rerank"
    assert res["num_chunks"] > 0
    assert len(res["results"]) == 5
    assert "benchmark" in res and res["benchmark"] is not None

    for bad_payload in (
        {"query": 123},
        {"query": "valid query", "pipeline": "nonexistent_pipe"},
        {"query": "valid query", "chunk_size": 60, "chunk_overlap": 60},
        {"query": "valid query", "top_k": 0},
        {"query": "valid query", "unexpected_key": 1},
    ):
        bad_status, bad_body = _request_json(
            live_workbench_url,
            "/api/rag-lab/query",
            method="POST",
            payload=bad_payload,
        )
        assert bad_status == 400, f"Expected 400 for {bad_payload}, got {bad_status}"
        assert bad_body["error"] == "invalid_request"


def test_voice_lab_simulate_live_route(live_workbench_url: str) -> None:
    status, sim = _request_json(
        live_workbench_url,
        "/api/voice-lab/simulate",
        method="POST",
        payload={
            "profile": "native_audio",
            "streaming_asr": True,
            "sentence_chunked_tts": True,
            "barge_in_enabled": True,
            "packet_loss_pct": 0.2,
        },
    )
    assert status == 200
    assert sim["profile"]["id"] == "native_audio"
    assert sim["latency"]["p50_m2e_ms"] > 0
    assert sim["latency"]["p95_m2e_ms"] >= sim["latency"]["p50_m2e_ms"]
    assert sim["latency"]["p50_within_500ms"] is True
    assert sim["barge_in"]["stop_ms"] > 0
    assert sim["economics"]["total_usd_per_hr"] > 0

    for bad_payload in (
        {"profile": "satellite_99g"},
        {"packet_loss_pct": -1.0},
        {"turns_per_hour": True},
        {"streaming_asr": "yes"},
        {"unknown_key": 42},
    ):
        bad_status, bad_body = _request_json(
            live_workbench_url,
            "/api/voice-lab/simulate",
            method="POST",
            payload=bad_payload,
        )
        assert bad_status == 400, f"Expected 400 for {bad_payload}, got {bad_status}"
        assert bad_body["error"] == "invalid_request"


def test_built_site_includes_v5_pages_receipts_search_manifest_nav_and_guardrails() -> None:
    # Verify all 3 signed v5 receipts
    pt_receipt = json.loads((REPO_ROOT / "experiments/results/posttrain_receipt.json").read_text(encoding="utf-8"))
    rag_receipt = json.loads((REPO_ROOT / "experiments/results/rag_lab_receipt.json").read_text(encoding="utf-8"))
    voice_receipt = json.loads((REPO_ROOT / "experiments/results/voice_lab_receipt.json").read_text(encoding="utf-8"))
    assert verify_posttrain_receipt(pt_receipt) is True
    assert verify_rag_receipt(rag_receipt) is True
    assert verify_voice_receipt(voice_receipt) is True

    manifest_path = SITE_DIR / "manifest.json"
    assert manifest_path.exists(), "site/manifest.json missing; run scripts/build_site.py"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest["files"]

    v5_pages = ("posttrain-lab.html", "rag-lab.html", "voice-lab.html")
    required_assets = (*v5_pages, "assets/search-index.json")

    for rel_path in required_assets:
        full_path = SITE_DIR / rel_path
        assert full_path.exists(), f"Missing built artifact: {rel_path}"
        assert rel_path in files, f"{rel_path} missing from site/manifest.json"
        actual_sha = hashlib.sha256(full_path.read_bytes()).hexdigest()
        assert files[rel_path]["sha256"] == actual_sha

    search_index_data = json.loads((SITE_DIR / "assets/search-index.json").read_text(encoding="utf-8"))
    ok, errs = verify_search_index(search_index_data)
    assert ok, f"search-index.json failed verification: {errs}"
    assert search_index_data["counts"]["pages"] == EXPECTED_COUNTS["pages"] == 43
    assert search_index_data["counts"]["total"] == sum(EXPECTED_COUNTS.values()) == 141
    indexed_hrefs = {item["href"] for item in search_index_data["items"]}
    for page_name in v5_pages:
        assert page_name in indexed_hrefs, f"{page_name} missing from search-index.json"

    for page_name in v5_pages:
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

    for check_page in ("index.html", *v5_pages):
        html_text = (SITE_DIR / check_page).read_text(encoding="utf-8")
        assert '<script src="kit/search.js"></script>' in html_text
        trigger_match = re.search(r"<button\b[^>]*id=[\"']cmdk-trigger[\"'][^>]*>", html_text)
        assert trigger_match is not None, f"#cmdk-trigger missing in {check_page}"
        assert "ck-theme" not in trigger_match.group(0)
        assert 'class="sd-more"' in html_text
        for target in v5_pages:
            assert f'href="{target}"' in html_text, f"{target} nav link missing in {check_page}"


def test_go_script_has_31_stages() -> None:
    go_text = (REPO_ROOT / "go").read_text(encoding="utf-8")
    matches = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(r'"(\d+)/(\d+)\s+', go_text)]
    assert matches, "No numbered stages found in ./go"
    totals = {total for _, total in matches}
    assert len(totals) == 1, f"Inconsistent stage totals in ./go: {totals}"
    total = next(iter(totals))
    assert total >= 31, f"Expected at least 31 stages in ./go, got {total}"
    stages = [idx for idx, _ in matches]
    assert stages == list(range(1, total + 1)), f"Expected contiguous stages 1..{total} in ./go, got {stages}"

    pt_pos = go_text.index("ai_jobs.posttrain_lab")
    rag_pos = go_text.index("ai_jobs.rag_lab")
    voice_pos = go_text.index("ai_jobs.voice_lab")
    search_idx_pos = go_text.index("ai_jobs.search_index")
    build_site_pos = go_text.index("scripts/build_site.py")
    assert pt_pos < rag_pos < voice_pos < search_idx_pos < build_site_pos
