"""Wave 2 v6 Integration Tests: live API routes, grouped nav, search index, verify_site & 34-stage ./go."""
from __future__ import annotations

import hashlib
import json
import re
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from ai_jobs.certification_exam import (
    get_reference_answers,
    get_wrong_answers,
    verify_certification_receipt,
)
from ai_jobs.command_center import verify_command_center_snapshot
from ai_jobs.openapi_gen import validate_openapi_spec
from ai_jobs.search_index import EXPECTED_COUNTS, verify_search_index
from ai_jobs.workbench_server import CombinedWorkbenchHandler

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = REPO_ROOT / "site"
BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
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


def _request_json(
    base_url: str,
    path: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    raw_body: bytes | None = None,
) -> tuple[int, dict[str, Any]]:
    data: bytes | None = None
    headers: dict[str, str] = {}
    if raw_body is not None:
        data = raw_body
        headers["Content-Type"] = "application/json"
    elif payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def test_runtime_mode_advertises_v6_endpoints(live_workbench_url: str) -> None:
    status, data = _request_json(live_workbench_url, "/runtime-mode.json")
    assert status == 200
    assert data["mode"] == "live_python_backend"
    endpoints = set(data["endpoints"])
    for expected in (
        "/api/command-center/snapshot",
        "/api/cert/exam",
        "/api/cert/grade",
        "/api/openapi.json",
    ):
        assert expected in endpoints, f"{expected} missing from /runtime-mode.json"


def test_live_get_command_center_snapshot(live_workbench_url: str) -> None:
    status, snap = _request_json(live_workbench_url, "/api/command-center/snapshot")
    assert status == 200
    check = verify_command_center_snapshot(snap)
    assert check["verified"] is True, f"Snapshot verification failed: {check['errors']}"
    assert check["receipts_total"] == 28
    assert check["receipts_verified"] == 28


def test_live_get_cert_exam(live_workbench_url: str) -> None:
    status, exam = _request_json(live_workbench_url, "/api/cert/exam")
    assert status == 200
    assert len(exam["domains"]) == 6
    assert len(exam["challenges"]) == 12
    for ch in exam["challenges"]:
        assert "reference_answer" not in ch


def test_live_post_cert_grade_reference_wrong_and_malformed(live_workbench_url: str) -> None:
    # 1. Reference answers -> 12/12 pass
    status, ref_res = _request_json(
        live_workbench_url,
        "/api/cert/grade",
        method="POST",
        payload={
            "answers": get_reference_answers(),
            "candidate": "Wave2 Integration Tester",
            "elapsed_sec": 420.5,
        },
    )
    assert status == 200
    assert ref_res["total_passed"] == 12
    assert ref_res["total_challenges"] == 12
    assert ref_res["passed"] is True
    assert ref_res["candidate_name"] == "Wave2 Integration Tester"
    assert verify_certification_receipt(ref_res) is True

    # 2. Wrong answers -> 0/12 fail
    status, wrong_res = _request_json(
        live_workbench_url,
        "/api/cert/grade",
        method="POST",
        payload={"answers": get_wrong_answers()},
    )
    assert status == 200
    assert wrong_res["total_passed"] == 0
    assert wrong_res["passed"] is False

    # 3. Malformed JSON -> clean HTTP 400
    status, err_json = _request_json(
        live_workbench_url,
        "/api/cert/grade",
        method="POST",
        raw_body=b"{not valid json",
    )
    assert status == 400
    assert err_json["error"] == "invalid_json"

    # 4. Missing/non-dict answers -> clean HTTP 400
    status, err_answers = _request_json(
        live_workbench_url,
        "/api/cert/grade",
        method="POST",
        payload={"answers": ["not-a-dict"]},
    )
    assert status == 400
    assert err_answers["error"] == "invalid_request"


def test_live_post_cert_grade_huge_integers(live_workbench_url: str) -> None:
    huge_400 = "9" * 400
    huge_4400 = "9" * 4400

    # 1. 400-digit elapsed_sec -> clean HTTP 400 (no OverflowError 500)
    status, err_elapsed = _request_json(
        live_workbench_url,
        "/api/cert/grade",
        method="POST",
        raw_body=f'{{"answers": {{}}, "elapsed_sec": {huge_400}}}'.encode(),
    )
    assert status == 400
    assert err_elapsed["error"] == "invalid_request"

    # 2. 4400-digit JSON integer -> clean HTTP 400 (no ValueError connection drop)
    status, err_4400 = _request_json(
        live_workbench_url,
        "/api/cert/grade",
        method="POST",
        raw_body=f'{{"answers": {{}}, "elapsed_sec": {huge_4400}}}'.encode(),
    )
    assert status == 400
    assert err_4400["error"] == "invalid_json"

    # 3. 400-digit integers inside CERT-02, CERT-06, CERT-09 float fields -> HTTP 200 signed receipt
    cases = [
        (
            "CERT-02",
            f'{{"answers": {{"CERT-02": {{"continuous_batching": true, "disaggregated_prefill_decode": true, "prefix_cache_hit_rate": {huge_400}}}}}}}',
        ),
        (
            "CERT-06",
            f'{{"answers": {{"CERT-06": {{"kl_beta": {huge_400}, "learning_rate_1e5": 5, "epochs": 2}}}}}}',
        ),
        (
            "CERT-09",
            f'{{"answers": {{"CERT-09": {{"secondary_upstream": "fallback-v2", "failover_enabled": true, "circuit_failure_threshold": 3, "timeout_ms": {huge_400}}}}}}}',
        ),
    ]
    for cid, raw_json in cases:
        status, res = _request_json(
            live_workbench_url,
            "/api/cert/grade",
            method="POST",
            raw_body=raw_json.encode("utf-8"),
        )
        assert status == 200, f"{cid} huge int returned {status}: {res}"
        assert verify_certification_receipt(res) is True
        ch_res = next(c for c in res["challenge_results"] if c["challenge_id"] == cid)
        assert ch_res["passed"] is False


def test_live_get_openapi_json(live_workbench_url: str) -> None:
    status, spec = _request_json(live_workbench_url, "/api/openapi.json")
    assert status == 200
    assert spec["openapi"] == "3.1.0"
    ok, errors = validate_openapi_spec(spec, root=REPO_ROOT)
    assert ok, f"OpenAPI spec invalid: {errors}"
    op_count = sum(len(methods) for methods in spec["paths"].values())
    assert op_count >= 44


def test_grouped_navigation_and_v6_site_artifacts() -> None:
    manifest_path = SITE_DIR / "manifest.json"
    assert manifest_path.exists(), "site/manifest.json missing; run scripts/build_site.py"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest["files"]

    v6_pages = ("command-center.html", "certification.html", "api-docs.html")
    required_assets = (
        *v6_pages,
        "assets/openapi.json",
        "assets/profile-card-light.svg",
        "assets/profile-card-dark.svg",
        "assets/search-index.json",
    )
    for rel_path in required_assets:
        full_path = SITE_DIR / rel_path
        assert full_path.exists(), f"Missing built artifact: {rel_path}"
        assert rel_path in files, f"{rel_path} missing from site/manifest.json"
        actual_sha = hashlib.sha256(full_path.read_bytes()).hexdigest()
        assert files[rel_path]["sha256"] == actual_sha

    search_index_data = json.loads((SITE_DIR / "assets/search-index.json").read_text(encoding="utf-8"))
    ok, errs = verify_search_index(search_index_data)
    assert ok, f"search-index.json failed verification: {errs}"
    assert search_index_data["counts"]["pages"] == EXPECTED_COUNTS["pages"] == 56
    assert search_index_data["counts"]["total"] == sum(EXPECTED_COUNTS.values()) == 154
    indexed_hrefs = {item["href"] for item in search_index_data["items"]}
    for page_name in v6_pages:
        assert page_name in indexed_hrefs, f"{page_name} missing from search-index.json"

    expected_groups = ("start", "systems", "labs", "security", "career")
    expected_nav_links = (
        "index.html",
        "command-center.html",
        "quickstart.html",
        "showcase.html",
        "chapter-01.html",
        "deep-reads.html",
        "bridge.html",
        "control-plane.html",
        "architecture.html",
        "products.html",
        "packages.html",
        "workbench.html",
        "api-docs.html",
        "themes.html",
        "roofline.html",
        "posttrain-lab.html",
        "rag-lab.html",
        "voice-lab.html",
        "rollout-lab.html",
        "agent-debugger.html",
        "lab-studio.html",
        "sandbox.html",
        "design-studio.html",
        "redteam.html",
        "war-room.html",
        "arena.html",
        "compliance.html",
        "leaderboard.html",
        "ledger.html",
        "certification.html",
        "interview-sim.html",
        "briefings.html",
        "career-os.html",
        "passport.html",
        "interview.html",
        "pulse.html",
    )

    for check_page in ("index.html", *v6_pages):
        html_text = (SITE_DIR / check_page).read_text(encoding="utf-8")
        assert 'class="sd-more"' in html_text
        for group_id in expected_groups:
            assert f'data-nav-group="{group_id}"' in html_text, (
                f"Nav group {group_id} missing in {check_page}"
            )
        trigger_match = re.search(r"<button\b[^>]*id=[\"']cmdk-trigger[\"'][^>]*>", html_text)
        assert trigger_match is not None, f"#cmdk-trigger missing in {check_page}"
        assert "data-search-trigger" in trigger_match.group(0)
        assert "ck-theme" not in trigger_match.group(0)
        for target in expected_nav_links:
            assert f'href="{target}"' in html_text, f"{target} missing from grouped nav in {check_page}"
        assert not re.search(
            r'<(?:link|script|img)\b[^>]+(?:href|src)=["\']https?://', html_text, re.IGNORECASE
        ), f"External CDN asset found in {check_page}"
        no_script = re.sub(
            r"<script\b[^>]*>.*?</script>", " ", html_text, flags=re.DOTALL | re.IGNORECASE
        )
        no_style = re.sub(
            r"<style\b[^>]*>.*?</style>", " ", no_script, flags=re.DOTALL | re.IGNORECASE
        )
        visible = re.sub(r"<[^>]+>", " ", no_style).lower()
        for cliche in BANNED_CLICHES:
            assert not re.search(rf"\b{re.escape(cliche)}\b", visible), (
                f"Banned cliche '{cliche}' found in {check_page}"
            )


def test_verify_site_includes_v6_priority_pages() -> None:
    verify_text = (REPO_ROOT / "scripts/verify_site.py").read_text(encoding="utf-8")
    for page_name in ("command-center.html", "certification.html", "api-docs.html"):
        assert f'"{page_name}"' in verify_text, f"{page_name} missing from scripts/verify_site.py"


def test_go_script_has_34_stages() -> None:
    go_text = (REPO_ROOT / "go").read_text(encoding="utf-8")
    matches = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(r'"(\d+)/(\d+)\s+', go_text)]
    assert matches, "No numbered stages found in ./go"
    totals = {total for _, total in matches}
    assert len(totals) == 1, f"Inconsistent stage totals in ./go: {totals}"
    total = next(iter(totals))
    assert total == 52, f"Expected exactly 52 stages in ./go, got {total}"
    stages = [idx for idx, _ in matches]
    assert stages == list(range(1, 53)), f"Expected contiguous stages 1..52 in ./go, got {stages}"

    voice_pos = go_text.index("ai_jobs.voice_lab")
    cc_pos = go_text.index("ai_jobs.command_center")
    cert_pos = go_text.index("ai_jobs.certification_exam")
    openapi_pos = go_text.index("ai_jobs.openapi_gen")
    search_idx_pos = go_text.index("ai_jobs.search_index")
    build_site_pos = go_text.index("scripts/build_site.py")
    verify_site_pos = go_text.index("scripts/verify_site.py")
    pytest_pos = go_text.index("pytest -q")
    assert voice_pos < cc_pos < cert_pos < openapi_pos < search_idx_pos < build_site_pos < verify_site_pos < pytest_pos
