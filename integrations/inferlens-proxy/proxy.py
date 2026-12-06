#!/usr/bin/env python3
"""Drop-in OpenAI-Compatible Smart Router Proxy powered by InferLens.

Routes `/v1/chat/completions` to a primary OpenAI-compatible upstream with
EWMA latency tracking, circuit-breaker failover to a fallback upstream on 5xx,
and live `/metrics` $/1M token cost telemetry (zero external dependencies).
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass
class ProxyConfig:
    primary_url: str
    fallback_url: str
    primary_cost_per_1m: float = 0.80
    fallback_cost_per_1m: float = 0.15
    failure_threshold: int = 2
    timeout_s: float = 10.0


class InferLensRouterState:
    def __init__(self, cfg: ProxyConfig) -> None:
        self.cfg = cfg
        self.consecutive_failures = 0
        self.circuit_open = False
        self.requests_total = 0
        self.fallback_total = 0
        self.ewma_latency_ms = 0.0
        self.total_tokens = 0
        self.total_cost_usd = 0.0

    def _forward(self, base_url: str, raw_body: bytes) -> tuple[int, bytes, float]:
        url = base_url.rstrip("/") + "/v1/chat/completions"
        req = Request(url, data=raw_body, headers={"Content-Type": "application/json"}, method="POST")
        t0 = time.perf_counter()
        with urlopen(req, timeout=self.cfg.timeout_s) as resp:
            data = resp.read()
            code = resp.status
        return code, data, round((time.perf_counter() - t0) * 1000.0, 2)

    def route_completion(self, raw_body: bytes) -> tuple[int, bytes]:
        self.requests_total += 1
        use_fallback = self.circuit_open
        if not use_fallback:
            try:
                code, data, lat = self._forward(self.cfg.primary_url, raw_body)
                self.consecutive_failures = 0
                self._record(data, lat, self.cfg.primary_cost_per_1m)
                return code, data
            except (HTTPError, URLError, TimeoutError):
                self.consecutive_failures += 1
                if self.consecutive_failures >= self.cfg.failure_threshold:
                    self.circuit_open = True
                use_fallback = True

        self.fallback_total += 1
        code, data, lat = self._forward(self.cfg.fallback_url, raw_body)
        self._record(data, lat, self.cfg.fallback_cost_per_1m)
        return code, data

    def _record(self, raw_resp: bytes, lat_ms: float, cost_per_1m: float) -> None:
        self.ewma_latency_ms = lat_ms if self.ewma_latency_ms == 0.0 else round(0.3 * lat_ms + 0.7 * self.ewma_latency_ms, 2)
        try:
            obj = json.loads(raw_resp.decode("utf-8"))
            toks = int(obj.get("usage", {}).get("total_tokens", 0))
            self.total_tokens += toks
            self.total_cost_usd = round(self.total_cost_usd + (toks / 1_000_000.0) * cost_per_1m, 6)
        except Exception:
            pass

    def metrics(self) -> dict[str, Any]:
        return {
            "requests_total": self.requests_total,
            "fallback_total": self.fallback_total,
            "circuit_open": self.circuit_open,
            "ewma_latency_ms": self.ewma_latency_ms,
            "total_tokens": self.total_tokens,
            "total_cost_usd": self.total_cost_usd,
        }


def make_proxy_server(host: str, port: int, cfg: ProxyConfig) -> tuple[ThreadingHTTPServer, InferLensRouterState]:
    state = InferLensRouterState(cfg)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            pass

        def do_GET(self) -> None:
            if self.path == "/metrics":
                raw = json.dumps(state.metrics()).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            self.send_response(404)
            self.end_headers()

        def do_POST(self) -> None:
            if self.path == "/v1/chat/completions":
                n = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(n)
                code, resp = state.route_completion(body)
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp)))
                self.end_headers()
                self.wfile.write(resp)
                return
            self.send_response(404)
            self.end_headers()

    return ThreadingHTTPServer((host, port), Handler), state
