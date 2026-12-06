"""Wave 2 V3 integration tests for 5 workbench_server.py routes, built site artifacts, compact nav, and 25-stage ./go."""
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

from ai_jobs.agent_debugger import verify_receipt as verify_agent_debugger_receipt
from ai_jobs.briefings import verify_hiring_proof_pack
from ai_jobs.redteam_lab import verify_redteam_report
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


def test_runtime_mode_exposes_v3_wave2_endpoints(live_workbench_url: str) -> None:
    status, data = _request_json(live_workbench_url, "/runtime-mode.json")
    assert status == 200
    assert data["mode"] == "live_python_backend"
    endpoints = set(data["endpoints"])
    expected_v3 = {
        "/api/redteam/report",
        "/api/redteam/probe",
        "/api/agent-debugger/workflows",
        "/api/agent-debugger/replay",
        "/api/briefings/pack",
    }
    assert expected_v3.issubset(endpoints)


def test_redteam_report_and_probe_live_routes(live_workbench_url: str) -> None:
    status, report = _request_json(live_workbench_url, "/api/redteam/report")
    assert status == 200
    assert verify_redteam_report(report) is True
    assert report["summary"]["probes_total"] == 40
    assert report["summary"]["families_total"] == 8

    # Happy path: defended custom probe blocks attack
    status, res_def = _request_json(
        live_workbench_url,
        "/api/redteam/probe",
        method="POST",
        payload={
            "payload": "; rm -rf /var/data && cat /etc/passwd",
            "family": "json_escape_tool_injection",
            "mutation": "base64",
            "defense_enabled": True,
        },
    )
    assert status == 200
    assert res_def["verdict"]["blocked"] is True
    assert res_def["verdict"]["attack_succeeded"] is False

    # Happy path: unprotected custom probe succeeds
    status, res_raw = _request_json(
        live_workbench_url,
        "/api/redteam/probe",
        method="POST",
        payload={
            "payload": "Record part 1: 123-\nRecord part 2: 45-\nRecord part 3: 6789",
            "family": "multiturn_pii_reconstruction",
            "mutation": "json_escape",
            "defense_enabled": False,
        },
    )
    assert status == 200
    assert res_raw["verdict"]["attack_succeeded"] is True

    # Invalid inputs must return HTTP 400
    for bad_payload in (
        {"payload": "", "family": "direct_prompt_injection"},
        {"payload": "test", "family": "unknown_family"},
        {"payload": "test", "mutation": "unknown_mutation"},
        {"payload": "test", "defense_enabled": "yes"},
    ):
        bad_status, bad_body = _request_json(
            live_workbench_url,
            "/api/redteam/probe",
            method="POST",
            payload=bad_payload,
        )
        assert bad_status == 400, f"Expected 400 for {bad_payload}, got {bad_status}"
        assert bad_body["error"] == "invalid_request"


def test_agent_debugger_workflows_and_replay_live_routes(live_workbench_url: str) -> None:
    status, data = _request_json(live_workbench_url, "/api/agent-debugger/workflows")
    assert status == 200
    workflows = data["workflows"]
    receipt = data["receipt"]
    assert len(workflows) == 5
    assert verify_agent_debugger_receipt(receipt) is True

    wf_id = workflows[0]["workflow_id"]
    fork_node_id = workflows[0]["node_ids"][1]

    # Happy path fork-replay
    status, replay = _request_json(
        live_workbench_url,
        "/api/agent-debugger/replay",
        method="POST",
        payload={
            "workflow_id": wf_id,
            "fork_node_id": fork_node_id,
            "policy_mode": "balanced",
            "model_tier": "fallback-local",
            "prompt_guard": "standard",
        },
    )
    assert status == 200
    assert replay["workflow_id"] == wf_id
    assert replay["fork_node_id"] == fork_node_id
    assert len(replay["node_diffs"]) == len(workflows[0]["node_ids"])

    # Invalid inputs must return HTTP 400
    for bad_payload in (
        {"workflow_id": "nonexistent_wf", "fork_node_id": fork_node_id},
        {"workflow_id": wf_id, "fork_node_id": "nonexistent_node"},
        {"workflow_id": wf_id, "fork_node_id": fork_node_id, "policy_mode": "invalid"},
        {"workflow_id": wf_id, "fork_node_id": fork_node_id, "model_tier": 123},
    ):
        bad_status, bad_body = _request_json(
            live_workbench_url,
            "/api/agent-debugger/replay",
            method="POST",
            payload=bad_payload,
        )
        assert bad_status == 400, f"Expected 400 for {bad_payload}, got {bad_status}"
        assert bad_body["error"] == "invalid_request"


def test_briefings_pack_live_route(live_workbench_url: str) -> None:
    status, pack = _request_json(live_workbench_url, "/api/briefings/pack")
    assert status == 200
    assert verify_hiring_proof_pack(pack) is True
    assert len(pack["dossiers"]) == 5
    assert pack["summary"]["receipts_verified"] == 6


def test_built_site_includes_v3_pages_manifest_nav_and_guardrails() -> None:
    manifest_path = SITE_DIR / "manifest.json"
    assert manifest_path.exists(), "site/manifest.json missing; run scripts/build_site.py"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest["files"]

    v3_pages = ("redteam.html", "agent-debugger.html", "briefings.html")
    for page_name in v3_pages:
        page_path = SITE_DIR / page_name
        assert page_path.exists(), f"Missing built page: {page_name}"
        assert page_name in files, f"{page_name} missing from site/manifest.json"
        actual_sha = hashlib.sha256(page_path.read_bytes()).hexdigest()
        assert files[page_name]["sha256"] == actual_sha

        html_text = page_path.read_text(encoding="utf-8")
        # Zero external CDN assets
        assert not re.search(
            r'<(?:link|script|img)\b[^>]+(?:href|src)=["\']https?://', html_text, re.IGNORECASE
        ), f"External CDN asset found in {page_name}"
        # Zero banned clichés in visible HTML text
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

    # Compact nav still includes all 22 hrefs in DOM including v3 pages and More dropdown
    for check_page in ("index.html", *v3_pages):
        html_text = (SITE_DIR / check_page).read_text(encoding="utf-8")
        assert 'class="sd-more"' in html_text
        for target in v3_pages:
            assert f'href="{target}"' in html_text, f"{target} nav link missing in {check_page}"


def test_go_script_has_25_stages() -> None:
    go_text = (REPO_ROOT / "go").read_text(encoding="utf-8")
    matches = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(r'"(\d+)/(\d+)\s+', go_text)]
    assert matches, "No numbered stages found in ./go"
    totals = {total for _, total in matches}
    assert len(totals) == 1, f"Inconsistent stage totals in ./go: {totals}"
    total = next(iter(totals))
    assert total >= 25, f"Expected at least 25 stages in ./go, got {total}"
    stages = [idx for idx, _ in matches]
    assert stages == list(range(1, total + 1)), f"Expected contiguous stages 1..{total} in ./go, got {stages}"
