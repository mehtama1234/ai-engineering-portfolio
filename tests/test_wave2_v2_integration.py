"""Wave 2 V2 integration tests for pyproject.toml, workbench_server.py routes, built site artifacts, and ./go."""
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

from ai_jobs.arena import verify_arena_report
from ai_jobs.compliance_export import verify_compliance_pack
from ai_jobs.workbench_server import REPO_ROOT, SITE_DIR, CombinedWorkbenchHandler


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


def test_pyproject_declares_ai_portfolio_console_script() -> None:
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'ai-portfolio = "ai_jobs.cli:main"' in pyproject


def test_runtime_mode_exposes_v2_wave2_endpoints(live_workbench_url: str) -> None:
    status, data = _request_json(live_workbench_url, "/runtime-mode.json")
    assert status == 200
    assert data["mode"] == "live_python_backend"
    endpoints = set(data["endpoints"])
    expected_v2 = {
        "/api/arena/report",
        "/api/design-studio/challenges",
        "/api/design-studio/grade",
        "/api/compliance/pack",
    }
    assert expected_v2.issubset(endpoints)


def test_arena_report_live_route(live_workbench_url: str) -> None:
    status, report = _request_json(live_workbench_url, "/api/arena/report")
    assert status == 200
    assert verify_arena_report(report) is True
    assert len(report.get("entries", [])) >= 4
    assert len(report.get("pareto_frontier_ids", [])) >= 1


def test_design_studio_challenges_and_grade_live_routes(live_workbench_url: str) -> None:
    status, catalog = _request_json(live_workbench_url, "/api/design-studio/challenges")
    assert status == 200
    challenges = catalog["challenges"]
    assert len(challenges) == 6
    assert "gpu_catalog" in catalog and len(catalog["gpu_catalog"]) >= 4

    challenge_id = challenges[0]["id"]

    # Reference preset must pass grading
    status, ref_grade = _request_json(
        live_workbench_url,
        "/api/design-studio/grade",
        method="POST",
        payload={"challenge_id": challenge_id, "preset": "reference"},
    )
    assert status == 200
    assert ref_grade["challenge_id"] == challenge_id
    assert ref_grade["passed"] is True

    # Broken preset must fail grading
    status, broken_grade = _request_json(
        live_workbench_url,
        "/api/design-studio/grade",
        method="POST",
        payload={"challenge_id": challenge_id, "preset": "broken"},
    )
    assert status == 200
    assert broken_grade["challenge_id"] == challenge_id
    assert broken_grade["passed"] is False

    # Invalid challenge_id must return HTTP 400
    bad_status, bad_body = _request_json(
        live_workbench_url,
        "/api/design-studio/grade",
        method="POST",
        payload={"challenge_id": "DS-DOES-NOT-EXIST", "preset": "reference"},
    )
    assert bad_status == 400
    assert bad_body["error"] == "invalid_request"

    # Invalid non-dict config must return HTTP 400
    bad_cfg_status, bad_cfg_body = _request_json(
        live_workbench_url,
        "/api/design-studio/grade",
        method="POST",
        payload={"challenge_id": challenge_id, "config": ["not", "a", "dict"]},
    )
    assert bad_cfg_status == 400
    assert bad_cfg_body["error"] == "invalid_request"


def test_compliance_pack_live_route(live_workbench_url: str) -> None:
    status, pack = _request_json(live_workbench_url, "/api/compliance/pack")
    assert status == 200
    ok, errs = verify_compliance_pack(pack)
    assert ok is True, f"Compliance pack failed verification: {errs}"
    frameworks = set(pack["payload"]["frameworks"])
    assert {"NIST AI RMF", "OWASP LLM Top 10", "EU AI Act"}.issubset(frameworks)


def test_built_site_includes_v2_pages_in_manifest_and_nav() -> None:
    manifest_path = SITE_DIR / "manifest.json"
    assert manifest_path.exists(), "site/manifest.json missing; run scripts/build_site.py"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files = manifest["files"]

    v2_pages = ("arena.html", "design-studio.html", "compliance.html")
    for page_name in v2_pages:
        page_path = SITE_DIR / page_name
        assert page_path.exists(), f"Missing built page: {page_name}"
        assert page_name in files, f"{page_name} missing from site/manifest.json"
        actual_sha = hashlib.sha256(page_path.read_bytes()).hexdigest()
        assert files[page_name]["sha256"] == actual_sha

    for check_page in ("index.html", *v2_pages):
        html_text = (SITE_DIR / check_page).read_text(encoding="utf-8")
        for target in v2_pages:
            assert f'href="{target}"' in html_text, f"{target} nav link missing in {check_page}"


def test_go_script_has_22_stages() -> None:
    go_text = (REPO_ROOT / "go").read_text(encoding="utf-8")
    matches = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(r'"(\d+)/(\d+)\s+', go_text)]
    assert matches, "No numbered stages found in ./go"
    totals = {total for _, total in matches}
    assert len(totals) == 1, f"Inconsistent stage totals in ./go: {totals}"
    total = next(iter(totals))
    assert total >= 22, f"Expected at least 22 stages in ./go, got {total}"
    stages = [idx for idx, _ in matches]
    assert stages == list(range(1, total + 1)), f"Expected contiguous stages 1..{total} in ./go, got {stages}"
