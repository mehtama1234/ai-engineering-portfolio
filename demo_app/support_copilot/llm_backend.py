"""Deterministic local OpenAI-compatible upstreams wired behind InferLens Proxy.

Starts a primary responder, a fallback responder, and the real InferLens
`make_proxy_server` on ephemeral loopback ports so SupportCopilot exercises
genuine HTTP routing, EWMA latency tracking, circuit-breaker failover on primary
5xx, and live `/metrics` token & $/1M cost accounting with zero external API keys.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.request import Request, urlopen

from .integrations_loader import load_inferlens_proxy


def _build_grounded_reply(payload: dict[str, Any], *, model_label: str) -> dict[str, Any]:
    messages = payload.get("messages") or []
    system_ctx = ""
    user_q = ""
    for msg in messages:
        role = msg.get("role")
        content = str(msg.get("content") or "")
        if role == "system":
            system_ctx = content
        elif role == "user":
            user_q = content

    context_lines = [line.strip() for line in system_ctx.splitlines() if line.strip().startswith("[")]
    if context_lines:
        evidence = " ".join(context_lines[:2])
        answer = (
            f"Grounded answer ({model_label}) for '{user_q}': "
            f"Based on tenant knowledge base evidence: {evidence}"
        )
    else:
        answer = (
            f"Grounded answer ({model_label}) for '{user_q}': "
            "No tenant documents matched this query. Ingest a runbook or open a support ticket via MCP."
        )

    prompt_tokens = max(12, len((system_ctx + " " + user_q).split()) * 2)
    completion_tokens = max(10, len(answer.split()) * 2)
    total_tokens = prompt_tokens + completion_tokens
    return {
        "id": f"chatcmpl-{model_label}",
        "object": "chat.completion",
        "model": model_label,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": answer},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
        },
    }


class SupportLLMBackend:
    """Manages primary/fallback local OpenAI upstreams + real InferLens proxy server."""

    def __init__(self, *, failure_threshold: int = 2, timeout_s: float = 5.0) -> None:
        self._primary_healthy = True
        self._lock = threading.Lock()
        self._closed = False

        backend = self

        class PrimaryHandler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                pass

            def do_POST(self) -> None:
                if self.path != "/v1/chat/completions":
                    self.send_response(404)
                    self.end_headers()
                    return
                n = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(n) if n > 0 else b"{}"
                if not backend.is_primary_healthy():
                    err = json.dumps({"error": "primary_upstream_unavailable"}).encode("utf-8")
                    self.send_response(503)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(err)))
                    self.end_headers()
                    self.wfile.write(err)
                    return
                payload = json.loads(raw.decode("utf-8"))
                reply = _build_grounded_reply(payload, model_label="support-primary-70b")
                out = json.dumps(reply).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

        class FallbackHandler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                pass

            def do_POST(self) -> None:
                if self.path != "/v1/chat/completions":
                    self.send_response(404)
                    self.end_headers()
                    return
                n = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(n) if n > 0 else b"{}"
                payload = json.loads(raw.decode("utf-8"))
                reply = _build_grounded_reply(payload, model_label="support-fallback-8b")
                out = json.dumps(reply).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

        self._primary_srv = ThreadingHTTPServer(("127.0.0.1", 0), PrimaryHandler)
        self._fallback_srv = ThreadingHTTPServer(("127.0.0.1", 0), FallbackHandler)

        inferlens_mod = load_inferlens_proxy()
        cfg = inferlens_mod.ProxyConfig(
            primary_url=f"http://127.0.0.1:{self._primary_srv.server_address[1]}",
            fallback_url=f"http://127.0.0.1:{self._fallback_srv.server_address[1]}",
            primary_cost_per_1m=0.80,
            fallback_cost_per_1m=0.15,
            failure_threshold=failure_threshold,
            timeout_s=timeout_s,
        )
        self._proxy_srv, self.router_state = inferlens_mod.make_proxy_server("127.0.0.1", 0, cfg)
        self.proxy_base_url = f"http://127.0.0.1:{self._proxy_srv.server_address[1]}"

        self._threads = [
            threading.Thread(target=srv.serve_forever, daemon=True)
            for srv in (self._primary_srv, self._fallback_srv, self._proxy_srv)
        ]
        for t in self._threads:
            t.start()

    def is_primary_healthy(self) -> bool:
        with self._lock:
            return self._primary_healthy

    def set_primary_healthy(self, healthy: bool) -> None:
        with self._lock:
            self._primary_healthy = bool(healthy)
            if healthy:
                # Allow operator recovery after testing circuit-breaker failover.
                self.router_state.circuit_open = False
                self.router_state.consecutive_failures = 0

    def complete(self, *, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        body = json.dumps(
            {
                "model": "support-copilot-auto",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
        ).encode("utf-8")
        req = Request(
            f"{self.proxy_base_url}/v1/chat/completions",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req, timeout=5.0) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def metrics(self) -> dict[str, Any]:
        with urlopen(f"{self.proxy_base_url}/metrics", timeout=5.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        data["primary_healthy"] = self.is_primary_healthy()
        return data

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for srv in (self._proxy_srv, self._primary_srv, self._fallback_srv):
            srv.shutdown()
            srv.server_close()

    def __enter__(self) -> "SupportLLMBackend":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()
