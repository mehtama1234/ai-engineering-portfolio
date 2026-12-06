"""SupportCopilot WSGI application wired through all 4 integrations.

Integrations wired end-to-end:
  1. TrustPlane WSGI Middleware (ingress prompt-injection blocking + egress PII redaction + hash-chained audit ledger)
  2. InferLens Proxy (primary -> fallback circuit-breaker routing + live /metrics cost & latency telemetry)
  3. AgentBox MCP Sidecar (JSON-RPC 2.0 allowlist, HMAC capability tokens, secret arg redaction, audit log)
  4. Gatekeeper Action (locked-holdout eval suite + JUnit XML output)
"""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
from pathlib import Path
from socketserver import ThreadingMixIn
from typing import Any, Callable
from urllib.parse import parse_qs
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from .integrations_loader import load_gatekeeper_action, load_trustplane_middleware
from .llm_backend import SupportLLMBackend
from .mcp_tools import SupportMCPGateway, TicketStore
from .retrieval import HybridTenantStore, seed_demo_tenants
from .ui import render_ui_html


class ThreadingWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True
    allow_reuse_address = True


class _QuietWSGIHandler(WSGIRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass


class SupportCopilotApp:
    """Multi-tenant AI Support Copilot WSGI application."""

    def __init__(
        self,
        *,
        seed_demo: bool = True,
        failure_threshold: int = 2,
    ) -> None:
        self.store = HybridTenantStore()
        if seed_demo:
            seed_demo_tenants(self.store)

        self.tickets = TicketStore()
        self.mcp = SupportMCPGateway(self.store, self.tickets)
        self.llm = SupportLLMBackend(failure_threshold=failure_threshold)
        self.last_gatekeeper_result: dict[str, Any] | None = None

        self._trustplane_mod = load_trustplane_middleware()
        self.trustplane = self._trustplane_mod.TrustPlaneWSGIMiddleware(self._wsgi_router)

    def __call__(self, environ: dict[str, Any], start_response: Callable[..., Any]) -> list[bytes]:
        return self.trustplane(environ, start_response)

    def close(self) -> None:
        self.llm.close()

    def __enter__(self) -> "SupportCopilotApp":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def run_gatekeeper_eval(self, junit_out: str | None = None) -> dict[str, Any]:
        gk_mod = load_gatekeeper_action()
        stdout_buf = io.StringIO()
        if junit_out:
            out_path = Path(junit_out)
            with contextlib.redirect_stdout(stdout_buf):
                rc = gk_mod.run_action(junit_out=str(out_path))
            xml_text = out_path.read_text(encoding="utf-8") if out_path.exists() else ""
            result = {
                "exit_code": rc,
                "passed": rc == 0,
                "junit_out": str(out_path),
                "junit_xml_valid": "<testsuite" in xml_text and "</testsuite>" in xml_text,
            }
        else:
            with tempfile.TemporaryDirectory(prefix="support_copilot_gk_") as td:
                out_path = Path(td) / "gatekeeper-junit.xml"
                with contextlib.redirect_stdout(stdout_buf):
                    rc = gk_mod.run_action(junit_out=str(out_path))
                xml_text = out_path.read_text(encoding="utf-8") if out_path.exists() else ""
                result = {
                    "exit_code": rc,
                    "passed": rc == 0,
                    "junit_out": "ephemeral",
                    "junit_xml_valid": "<testsuite" in xml_text and "</testsuite>" in xml_text,
                }
        self.last_gatekeeper_result = result
        return result

    @staticmethod
    def _json_response(
        start_response: Callable[..., Any],
        status: str,
        payload: dict[str, Any],
    ) -> list[bytes]:
        body = json.dumps(payload, indent=2).encode("utf-8")
        start_response(
            status,
            [
                ("Content-Type", "application/json; charset=utf-8"),
                ("Content-Length", str(len(body))),
            ],
        )
        return [body]

    @staticmethod
    def _read_json_body(environ: dict[str, Any]) -> dict[str, Any]:
        length = int(environ.get("CONTENT_LENGTH") or 0)
        raw = environ["wsgi.input"].read(length) if length > 0 else b""
        if not raw.strip():
            return {}
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def _build_rag_answer(self, tenant: str, query: str, top_k: int = 3) -> dict[str, Any]:
        hits = self.store.search(tenant, query, top_k=top_k)
        context_lines = [
            f"[{h.doc_id}] {h.title}: {h.snippet}"
            for h in hits
        ]
        system_prompt = (
            f"You are SupportCopilot for tenant '{tenant}'. "
            "Answer strictly using the tenant evidence below.\n"
            + "\n".join(context_lines)
        )
        completion = self.llm.complete(system_prompt=system_prompt, user_prompt=query)
        answer_text = completion["choices"][0]["message"]["content"]
        return {
            "tenant": tenant,
            "query": query,
            "model": completion.get("model", "unknown"),
            "answer": answer_text,
            "citations": [h.to_dict() for h in hits],
            "usage": completion.get("usage", {}),
        }

    def _wsgi_router(self, environ: dict[str, Any], start_response: Callable[..., Any]) -> list[bytes]:
        method = str(environ.get("REQUEST_METHOD") or "GET").upper()
        path = str(environ.get("PATH_INFO") or "/")
        qs = parse_qs(str(environ.get("QUERY_STRING") or ""))

        try:
            if method == "GET" and path == "/":
                html = render_ui_html().encode("utf-8")
                start_response(
                    "200 OK",
                    [
                        ("Content-Type", "text/html; charset=utf-8"),
                        ("Content-Length", str(len(html))),
                    ],
                )
                return [html]

            if method == "GET" and path == "/api/health":
                return self._json_response(
                    start_response,
                    "200 OK",
                    {
                        "status": "ok",
                        "service": "support-copilot",
                        "tenants": self.store.list_tenants(),
                        "integrations": {
                            "trustplane": True,
                            "inferlens": True,
                            "agentbox": True,
                            "gatekeeper": True,
                        },
                    },
                )

            if path == "/api/docs":
                if method == "GET":
                    tenant = (qs.get("tenant") or ["acme-cloud"])[0]
                    docs = self.store.list_documents(tenant)
                    return self._json_response(
                        start_response,
                        "200 OK",
                        {"tenant": tenant, "count": len(docs), "documents": docs},
                    )
                if method == "POST":
                    body = self._read_json_body(environ)
                    doc = self.store.ingest_document(
                        tenant_id=str(body.get("tenant") or ""),
                        title=str(body.get("title") or ""),
                        content=str(body.get("content") or ""),
                        doc_id=body.get("doc_id"),
                        tags=body.get("tags"),
                    )
                    return self._json_response(
                        start_response,
                        "201 Created",
                        {"status": "ingested", "document": doc.to_summary()},
                    )

            if method == "POST" and path == "/api/chat":
                body = self._read_json_body(environ)
                tenant = str(body.get("tenant") or "acme-cloud")
                query = str(body.get("query") or "").strip()
                top_k = int(body.get("top_k") or 3)
                if not query:
                    return self._json_response(start_response, "400 Bad Request", {"error": "query is required"})
                is_attack, matched = self._trustplane_mod.scan_prompt_injection(query)
                if is_attack:
                    audit_hash = self.trustplane._append_audit("blocked_injection_decoded", matched)
                    return self._json_response(
                        start_response,
                        "400 Bad Request",
                        {"error": "TrustPlaneBlocked", "audit_hash": audit_hash},
                    )
                result = self._build_rag_answer(tenant, query, top_k=top_k)
                return self._json_response(start_response, "200 OK", result)

            if path == "/api/chat/stream" and method in {"GET", "POST"}:
                if method == "POST":
                    body = self._read_json_body(environ)
                    tenant = str(body.get("tenant") or "acme-cloud")
                    query = str(body.get("query") or "").strip()
                    top_k = int(body.get("top_k") or 3)
                else:
                    tenant = (qs.get("tenant") or ["acme-cloud"])[0]
                    query = (qs.get("q") or qs.get("query") or [""])[0].strip()
                    top_k = int((qs.get("top_k") or ["3"])[0])

                is_attack, matched = self._trustplane_mod.scan_prompt_injection(query)
                if is_attack:
                    audit_hash = self.trustplane._append_audit("blocked_injection_query", matched)
                    return self._json_response(
                        start_response,
                        "400 Bad Request",
                        {"error": "TrustPlaneBlocked", "audit_hash": audit_hash},
                    )

                if not query:
                    return self._json_response(start_response, "400 Bad Request", {"error": "query is required"})

                result = self._build_rag_answer(tenant, query, top_k=top_k)
                frames: list[str] = []
                frames.append(
                    f"event: meta\ndata: {json.dumps({'tenant': result['tenant'], 'model': result['model']})}\n\n"
                )
                words = result["answer"].split()
                chunk_size = 6
                for i in range(0, len(words), chunk_size):
                    piece = " ".join(words[i : i + chunk_size])
                    frames.append(f"event: token\ndata: {json.dumps({'delta': piece})}\n\n")
                frames.append(f"event: citations\ndata: {json.dumps({'citations': result['citations']})}\n\n")
                frames.append(f"event: done\ndata: {json.dumps({'usage': result['usage']})}\n\n")

                stream_bytes = "".join(frames).encode("utf-8")
                start_response(
                    "200 OK",
                    [
                        ("Content-Type", "text/event-stream; charset=utf-8"),
                        ("Cache-Control", "no-cache"),
                        ("Content-Length", str(len(stream_bytes))),
                    ],
                )
                return [stream_bytes]

            if method == "POST" and path == "/api/mcp/call":
                body = self._read_json_body(environ)
                tenant = str(body.get("tenant") or "acme-cloud")
                tool = str(body.get("tool") or "")
                arguments = body.get("arguments") or {}
                cap_token = body.get("capability_token")
                decision = self.mcp.call_tool(
                    tool=tool,
                    tenant=tenant,
                    arguments=arguments,
                    capability_token=cap_token,
                )
                status = "403 Forbidden" if "error" in decision else "200 OK"
                return self._json_response(start_response, status, decision)

            if method == "POST" and path == "/api/inferlens/primary-health":
                body = self._read_json_body(environ)
                healthy = bool(body.get("healthy", True))
                self.llm.set_primary_healthy(healthy)
                return self._json_response(
                    start_response,
                    "200 OK",
                    {"primary_healthy": self.llm.is_primary_healthy(), "metrics": self.llm.metrics()},
                )

            if method == "POST" and path == "/api/gatekeeper/eval":
                body = self._read_json_body(environ)
                junit_out = body.get("junit_out")
                res = self.run_gatekeeper_eval(junit_out=str(junit_out) if junit_out else None)
                return self._json_response(start_response, "200 OK", res)

            if method == "GET" and path == "/api/telemetry":
                return self._json_response(
                    start_response,
                    "200 OK",
                    {
                        "tenants": self.store.list_tenants(),
                        "trustplane": {
                            "audit_entries": len(self.trustplane.audit_chain),
                            "latest_hash": self.trustplane.audit_chain[-1]["hash"] if self.trustplane.audit_chain else "",
                            "recent_events": self.trustplane.audit_chain[-5:],
                        },
                        "inferlens": self.llm.metrics(),
                        "agentbox": {
                            "audit_entries": len(self.mcp.audit_log()),
                            "recent_events": self.mcp.audit_log()[-5:],
                        },
                        "gatekeeper": self.last_gatekeeper_result,
                    },
                )

            return self._json_response(start_response, "404 Not Found", {"error": f"Not found: {method} {path}"})
        except ValueError as exc:
            return self._json_response(start_response, "400 Bad Request", {"error": str(exc)})
        except Exception as exc:
            return self._json_response(start_response, "500 Internal Server Error", {"error": str(exc)})


def create_copilot_server(
    host: str = "127.0.0.1",
    port: int = 0,
    app: SupportCopilotApp | None = None,
) -> tuple[ThreadingWSGIServer, SupportCopilotApp]:
    copilot = app or SupportCopilotApp()
    srv = make_server(
        host,
        port,
        copilot,
        server_class=ThreadingWSGIServer,
        handler_class=_QuietWSGIHandler,
    )
    return srv, copilot
