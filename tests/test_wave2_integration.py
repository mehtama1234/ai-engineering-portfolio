"""Wave 2 integration tests for workbench_server.py routes and built site artifacts."""
from __future__ import annotations

import hashlib
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from ai_jobs.lab_runner import list_labs
from ai_jobs.workbench_server import CombinedWorkbenchHandler, SITE_DIR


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
        with urllib.request.urlopen(req, timeout=15) as resp:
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


def test_runtime_mode_preserves_existing_and_exposes_wave2_endpoints(live_workbench_url: str) -> None:
    status, data = _request_json(live_workbench_url, "/runtime-mode.json")
    assert status == 200
    assert data["mode"] == "live_python_backend"
    endpoints = set(data["endpoints"])
    expected_existing = {
        "/api/health",
        "/api/products",
        "/api/products/<name>/run",
        "/api/match-jd",
        "/api/kv-cache",
        "/api/citation-check",
        "/api/tailor-resume",
        "/api/run-bench",
        "/api/grade-lab",
    }
    expected_wave2 = {
        "/api/career-os/pulse",
        "/api/career-os/analyze",
        "/api/labs",
        "/api/labs/run",
    }
    assert expected_existing.issubset(endpoints)
    assert expected_wave2.issubset(endpoints)


def test_career_os_pulse_and_analyze_live_routes(live_workbench_url: str) -> None:
    status, pulse_payload = _request_json(live_workbench_url, "/api/career-os/pulse")
    assert status == 200
    assert "pulse" in pulse_payload and "bootstrap" in pulse_payload
    assert pulse_payload["bootstrap"]["corpus_stats"]["unique_companies"] > 0
    assert len(pulse_payload["pulse"].get("theme_velocity", [])) > 0

    status, analysis = _request_json(
        live_workbench_url,
        "/api/career-os/analyze",
        method="POST",
        payload={
            "title": "Senior AI Infrastructure Engineer",
            "job_description": "Build vLLM inference serving, RAG citations, MCP guardrails, and LLM eval gates.",
            "candidate_skills": ["vllm_inference_serving"],
        },
    )
    assert status == 200
    assert analysis["target_title"] == "Senior AI Infrastructure Engineer"
    assert len(analysis["skill_gap_matrix"]) > 0
    assert len(analysis["sprint_plan_14d"]) == 14
    assert "tailored_resume" in analysis and len(analysis["tailored_resume"]["bullets"]) > 0
    statuses = {row["skill_id"]: row["status"] for row in analysis["skill_gap_matrix"]}
    assert statuses.get("vllm_inference_serving") == "verified"

    bad_status, bad_body = _request_json(
        live_workbench_url,
        "/api/career-os/analyze",
        method="POST",
        payload={
            "title": "AI Engineer",
            "job_description": "vLLM inference",
            "candidate_skills": "not-a-list",
        },
    )
    assert bad_status == 400
    assert bad_body["error"] == "invalid_request"


def test_labs_catalog_and_sandbox_run_live_routes(live_workbench_url: str) -> None:
    status, catalog = _request_json(live_workbench_url, "/api/labs")
    assert status == 200
    labs = catalog["labs"]
    assert len(labs) == 10
    assert {lab["lab_id"] for lab in labs} == {f"lab{i:02d}" for i in range(1, 11)}

    lab01 = next(lab for lab in list_labs() if lab["lab_id"] == "lab01")

    # Broken starter code must fail grading
    status, broken_res = _request_json(
        live_workbench_url,
        "/api/labs/run",
        method="POST",
        payload={"lab_id": "lab01", "code": lab01["starter_code"], "timeout_sec": 2.5},
    )
    assert status == 200
    assert broken_res["lab_id"] == "lab01"
    assert broken_res["passed"] is False
    assert broken_res["mode"] == "live_python_sandbox"

    # Reference solution code must pass grading
    status, fixed_res = _request_json(
        live_workbench_url,
        "/api/labs/run",
        method="POST",
        payload={"lab_id": "lab01", "code": lab01["solution_code"], "timeout_sec": 2.5},
    )
    assert status == 200
    assert fixed_res["lab_id"] == "lab01"
    assert fixed_res["passed"] is True
    assert fixed_res["mode"] == "live_python_sandbox"

    # Forbidden import must be blocked by sandbox
    status, blocked_res = _request_json(
        live_workbench_url,
        "/api/labs/run",
        method="POST",
        payload={
            "lab_id": "lab01",
            "code": "import os\ndef fix_config(cfg):\n    return cfg\n",
            "timeout_sec": 2.5,
        },
    )
    assert status == 200
    assert blocked_res["passed"] is False
    assert blocked_res["sandbox_blocked"] is True


def test_built_site_includes_career_os_and_lab_studio_in_manifest_and_nav() -> None:
    manifest_path = SITE_DIR / "manifest.json"
    assert manifest_path.exists(), "site/manifest.json missing; run scripts/build_site.py"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest["files"]

    for page_name in ("career-os.html", "lab-studio.html"):
        page_path = SITE_DIR / page_name
        assert page_path.exists(), f"Missing built page: {page_name}"
        assert page_name in files, f"{page_name} missing from site/manifest.json"
        actual_sha = hashlib.sha256(page_path.read_bytes()).hexdigest()
        assert files[page_name]["sha256"] == actual_sha

    for check_page in ("index.html", "career-os.html", "lab-studio.html"):
        html_text = (SITE_DIR / check_page).read_text(encoding="utf-8")
        assert 'href="career-os.html"' in html_text, f"career-os.html nav link missing in {check_page}"
        assert 'href="lab-studio.html"' in html_text, f"lab-studio.html nav link missing in {check_page}"
