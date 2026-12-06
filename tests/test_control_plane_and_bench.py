"""End-to-end tests for the Unified 6-Hop AI Control Plane, Chaos Game-Day, and Empirical Benchmark Runner."""
from __future__ import annotations

import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from control_plane.chaos import run_gameday_suite
from control_plane.pipeline import ControlPlaneEngine
from control_plane.server import create_control_plane_server
from control_plane.tracing import TraceContext
from experiments.empirical_bench import (
    build_provider_request,
    run_empirical_benchmark,
    verify_receipt,
    wilson_ci,
)


def _http_req(url: str, *, method: str = "GET", body: dict | None = None, headers: dict | None = None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = {"Content-Type": "application/json"} if body is not None else {}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            raw = resp.read().decode("utf-8")
            ctype = resp.headers.get("Content-Type", "")
            return resp.status, (json.loads(raw) if "json" in ctype else raw), dict(resp.headers)
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8")
        return err.code, json.loads(raw), dict(err.headers)


def test_w3c_traceparent_and_six_hop_pipeline():
    eng = ControlPlaneEngine()
    incoming = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    res = eng.handle_query("What is our inference SLA?", traceparent=incoming)
    assert res["http_status"] == 200
    assert res["status"] == "ok"
    assert res["trace_id"] == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert len(res["spans"]) == 6
    assert all(sp["trace_id"] == "4bf92f3577b34da6a3ce929d0e0e4736" for sp in res["spans"])
    assert res["grounded"] is True
    assert res["schema_ok"] is True
    assert eng.verify_audit_chain()["valid"] is True


def test_audit_chain_tamper_detection():
    eng = ControlPlaneEngine()
    eng.handle_query("First query")
    eng.handle_query("Second query")
    assert eng.verify_audit_chain()["valid"] is True
    # Tamper with an internal audit entry and verify detection
    eng._audit_chain[0]["event"] = "tampered_event"
    check = eng.verify_audit_chain()
    assert check["valid"] is False
    assert check["broken_at"] == 1


def test_ten_scenario_chaos_gameday_all_pass():
    report = run_gameday_suite(write_artifacts=False)
    assert report["scenarios_total"] == 10
    assert report["scenarios_passed"] == 10
    assert report["all_passed"] is True
    assert len(report["receipt_sha256"]) == 64
    assert all(s["audit_chain_valid"] for s in report["scenarios"])


def test_control_plane_http_server_e2e():
    server, _eng = create_control_plane_server("127.0.0.1", 0)
    port = server.server_address[1]
    base = f"http://127.0.0.1:{port}"
    th = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    th.start()
    try:
        st, health, _ = _http_req(f"{base}/health")
        assert st == 200 and health["status"] == "healthy"

        ctx = TraceContext()
        st, qres, hdrs = _http_req(
            f"{base}/v1/copilot/query",
            method="POST",
            body={"prompt": "Check SLA latency budget."},
            headers={"traceparent": ctx.to_traceparent()},
        )
        assert st == 200
        assert qres["trace_id"] == ctx.trace_id
        assert hdrs.get("traceparent", "").startswith(f"00-{ctx.trace_id}-")

        st, tr, _ = _http_req(f"{base}/v1/traces/{ctx.trace_id}")
        assert st == 200 and tr["trace_id"] == ctx.trace_id

        st, prom, _ = _http_req(f"{base}/v1/metrics")
        assert st == 200 and "control_plane_requests_total 1" in prom

        st, inj, _ = _http_req(f"{base}/v1/chaos/inject", method="POST", body={"primary_503": True})
        assert st == 200 and inj["active_faults"]["primary_503"] is True

        st, rst, _ = _http_req(f"{base}/v1/chaos/reset", method="POST", body={})
        assert st == 200 and rst["active_faults"]["primary_503"] is False

        st, gd, _ = _http_req(f"{base}/v1/gameday/run", method="POST", body={})
        assert st == 200 and gd["scenarios_passed"] == 10
    finally:
        server.shutdown()
        server.server_close()
        th.join(timeout=5.0)


def test_empirical_benchmark_and_receipt_signing(tmp_path: Path):
    lo, hi = wilson_ci(9, 9)
    assert 0.65 < lo < hi <= 1.0

    for prov, model in (
        ("openai-compat", "gpt-4o-mini"),
        ("anthropic", "claude-3-5-sonnet"),
        ("gemini", "gemini-2.5-flash"),
    ):
        url, _hdrs, payload = build_provider_request(prov, model, "Hello")
        assert url.startswith("http") and isinstance(payload, dict)

    out_file = tmp_path / "receipt.json"
    receipt = run_empirical_benchmark(provider="local-control-plane", out_path=out_file)
    assert out_file.exists()
    assert receipt["probes_passed"] == 9
    assert receipt["probes_total"] == 9
    assert verify_receipt(receipt) is True

    tampered = dict(receipt)
    tampered["probes_passed"] = 0
    assert verify_receipt(tampered) is False
