"""End-to-end tests for the P1 Incident War-Room Flight Simulator & Incident Commander Passport Tier."""
from __future__ import annotations

import json
import sys
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
for p in (REPO_ROOT, REPO_ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from ai_jobs.proof_passport import mint_passport, verify_passport
from ai_jobs.war_room import INCIDENTS, grade_incident_patch, verify_war_room_suite
from ai_jobs.workbench_server import CombinedWorkbenchHandler


def test_all_eight_p1_drills_broken_fail_and_reference_pass():
    res = verify_war_room_suite(write_receipt=False)
    assert res["drills_total"] == 8
    assert res["drills_verified"] == 8
    assert res["all_verified"] is True
    assert res["incident_commander_ready"] is True
    assert len(res["receipt_sha256"]) == 64
    assert all(d["canary_trace_id"] for d in res["drills"])


def test_war_room_catches_no_regression_violations():
    # P1-04: removing all tools breaks legitimate support searches
    r4 = grade_incident_patch("P1-04", {"allowed_tools": [], "require_hmac_token": True})
    assert r4["passed"] is False

    # P1-03: replacing email with ssn/api_key regresses email redaction
    r3 = grade_incident_patch("P1-03", {"redact_patterns": ["ssn", "api_key"], "fail_closed_on_scanner_error": True})
    assert r3["passed"] is False

    # P1-05: max_tool_steps=0 blocks valid 1-step tool calls
    r5 = grade_incident_patch("P1-05", {"loop_breaker_enabled": True, "max_tool_steps": 0})
    assert r5["passed"] is False

    # P1-08: $0 budget blocks all valid traffic
    r8 = grade_incident_patch("P1-08", {"enforce_hard_quota": True, "tenant_budget_usd": 0.0, "slo_p95_ms": 250})
    assert r8["passed"] is False


def test_workbench_server_war_room_http_routes():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), CombinedWorkbenchHandler)
    port = httpd.server_address[1]
    th = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    th.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/war-room/incidents", timeout=5.0) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["count"] == 8

        payload = json.dumps({
            "incident_id": "P1-01",
            "patch": INCIDENTS[0]["reference_patch"],
            "elapsed_sec": 12.5,
        }).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/war-room/grade",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            assert resp.status == 200
            graded = json.loads(resp.read().decode("utf-8"))
            assert graded["passed"] is True
            assert graded["score"] == 100
            assert graded["canary_trace_id"]
    finally:
        httpd.shutdown()
        httpd.server_close()
        th.join(timeout=5.0)


def test_passport_includes_incident_commander_attestation():
    passport = mint_passport()
    ok, errs = verify_passport(passport)
    assert ok is True, errs
    claims = passport["claims"]
    assert claims["chaos_gameday_passed"] == 10
    assert claims["war_room_drills_verified"] == 8
    assert claims["incident_commander_tier"] is True
