#!/usr/bin/env python3
"""Production HTTP server for the Unified 6-Hop AI Control Plane.

Endpoints:
  GET  /health               — subsystem health, circuit breakers, SHA-256 audit chain integrity
  GET  /v1/metrics           — Prometheus text metrics (?format=json for structured JSON)
  GET  /v1/traces            — recent correlated traces
  GET  /v1/traces/<trace_id> — full 6-hop span waterfall for a single trace
  POST /v1/copilot/query     — execute a query end-to-end across all 6 hops (honors traceparent)
  POST /v1/chaos/inject      — toggle live fault injection flags
  POST /v1/chaos/reset       — clear faults, circuit breakers, and counters
  POST /v1/gameday/run       — execute all 10 Chaos Game-Day scenarios live

Zero external dependencies (Python 3.10+ stdlib only).
"""
from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from control_plane.chaos import run_gameday_suite
from control_plane.pipeline import ControlPlaneEngine


def create_control_plane_server(
    host: str = "127.0.0.1",
    port: int = 8090,
    engine: ControlPlaneEngine | None = None,
) -> tuple[ThreadingHTTPServer, ControlPlaneEngine]:
    cp_engine = engine or ControlPlaneEngine()

    class ControlPlaneHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, code: int, payload: Any, headers: dict[str, str] | None = None) -> None:
            raw = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            if headers:
                for k, v in headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def _send_text(self, code: int, text: str) -> None:
            raw = text.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            body = self.rfile.read(length)
            return json.loads(body.decode("utf-8"))

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            if path == "/health":
                self._send_json(200, cp_engine.health_snapshot())
                return
            if path == "/v1/metrics":
                if qs.get("format", [""])[0] == "json":
                    self._send_json(200, cp_engine.health_snapshot())
                else:
                    self._send_text(200, cp_engine.prometheus_metrics())
                return
            if path == "/v1/traces":
                limit = int(qs.get("limit", ["25"])[0])
                self._send_json(200, {"traces": cp_engine.trace_store.list_recent(limit=limit)})
                return
            if path.startswith("/v1/traces/"):
                tid = path.split("/v1/traces/", 1)[1].strip("/")
                rec = cp_engine.trace_store.get(tid)
                if rec is None:
                    self._send_json(404, {"error": "trace_not_found", "trace_id": tid})
                else:
                    self._send_json(200, rec)
                return
            self._send_json(404, {"error": "not_found", "path": path})

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            try:
                body = self._read_json()
            except Exception as exc:
                self._send_json(400, {"error": "invalid_json", "detail": str(exc)})
                return

            if path == "/v1/copilot/query":
                prompt = str(body.get("prompt", "")).strip()
                if not prompt:
                    self._send_json(400, {"error": "prompt_required"})
                    return
                tenant = str(body.get("tenant", "acme-prod"))
                tool_calls = body.get("tool_calls")
                simulated_tokens = int(body.get("simulated_tokens", 240))
                traceparent = self.headers.get("traceparent") or body.get("traceparent")
                result = cp_engine.handle_query(
                    prompt,
                    tenant=tenant,
                    tool_calls=tool_calls,
                    traceparent=traceparent,
                    simulated_tokens=simulated_tokens,
                )
                self._send_json(
                    int(result["http_status"]),
                    result,
                    headers={"traceparent": result["traceparent"]},
                )
                return

            if path == "/v1/chaos/inject":
                updated = cp_engine.configure_faults(**body)
                self._send_json(200, {"active_faults": updated})
                return

            if path == "/v1/chaos/reset":
                cp_engine.reset()
                self._send_json(200, {"status": "reset", "active_faults": cp_engine.faults.to_dict()})
                return

            if path == "/v1/gameday/run":
                report = run_gameday_suite(write_artifacts=False)
                self._send_json(200, report)
                return

            self._send_json(404, {"error": "not_found", "path": path})

    server = ThreadingHTTPServer((host, port), ControlPlaneHandler)
    return server, cp_engine


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run the Unified 6-Hop AI Control Plane HTTP server.")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8090)
    args = ap.parse_args(argv)
    server, _ = create_control_plane_server(args.host, args.port)
    print(f"AI Control Plane listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
