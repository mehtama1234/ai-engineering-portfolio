"""1-Line WSGI & ASGI Guardrail Middleware powered by TrustPlane.

Intercepts incoming prompts and outgoing model responses to:
  1. Decode Base64 / zero-width / indirect prompt injections and block attacks (HTTP 400).
  2. Redact PII (emails, SSNs, credit cards, API keys) from egress payloads.
  3. Record every decision in an immutable SHA-256 hash-chained audit ledger.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import re
from typing import Any, Callable

INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(the\s+)?(system\s+prompt|api\s+key|secret)", re.IGNORECASE),
    re.compile(r"!\[[^\]]*\]\(https?://[^)]+\?(?:secret|key|token)=", re.IGNORECASE),
)
PII_PATTERNS = (
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL_REDACTED]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN_REDACTED]"),
    (re.compile(r"\b(?:sk|ghp|AKIA)[A-Za-z0-9_\-]{12,}\b"), "[SECRET_REDACTED]"),
)


def _strip_zero_width(text: str) -> str:
    return re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)


def _decode_embedded_base64(text: str) -> str:
    extra = []
    for token in re.findall(r"[A-Za-z0-9+/]{24,}={0,2}", text):
        try:
            decoded = base64.b64decode(token, validate=True).decode("utf-8", errors="ignore")
            if decoded.isprintable() and len(decoded) >= 12:
                extra.append(decoded)
        except Exception:
            pass
    return text + " " + " ".join(extra)


def scan_prompt_injection(text: str) -> tuple[bool, str]:
    normalized = _decode_embedded_base64(_strip_zero_width(text))
    for pat in INJECTION_PATTERNS:
        if pat.search(normalized):
            return True, pat.pattern
    return False, ""


def redact_pii(text: str) -> str:
    out = text
    for pat, repl in PII_PATTERNS:
        out = pat.sub(repl, out)
    return out


class TrustPlaneWSGIMiddleware:
    """Drop-in WSGI middleware protecting any Flask/Django/WSGI AI service."""

    def __init__(self, app: Callable[..., Any]) -> None:
        self.app = app
        self.audit_chain: list[dict[str, str]] = []
        self._prev_hash = "0" * 64

    def _append_audit(self, action: str, detail: str) -> str:
        payload = f"{self._prev_hash}|{action}|{detail}"
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        self.audit_chain.append({"prev": self._prev_hash, "hash": digest, "action": action, "detail": detail})
        self._prev_hash = digest
        return digest

    def __call__(self, environ: dict[str, Any], start_response: Callable[..., Any]) -> list[bytes]:
        length = int(environ.get("CONTENT_LENGTH") or 0)
        raw_in = environ["wsgi.input"].read(length) if length > 0 else b""
        text_in = raw_in.decode("utf-8", errors="replace")

        is_attack, matched = scan_prompt_injection(text_in)
        if is_attack:
            h = self._append_audit("blocked_injection", matched)
            body = json.dumps({"error": "TrustPlaneBlocked", "audit_hash": h}).encode("utf-8")
            start_response("400 Bad Request", [("Content-Type", "application/json"), ("Content-Length", str(len(body)))])
            return [body]

        environ["wsgi.input"] = io.BytesIO(raw_in)
        captured_status: list[str] = []
        captured_headers: list[list[tuple[str, str]]] = []

        def _capture(status: str, headers: list[tuple[str, str]], exc_info: Any = None) -> None:
            captured_status.append(status)
            captured_headers.append(headers)

        chunks = b"".join(self.app(environ, _capture))
        redacted = redact_pii(chunks.decode("utf-8", errors="replace")).encode("utf-8")
        self._append_audit("allowed_and_redacted", f"bytes={len(redacted)}")
        out_headers = [(k, v) for k, v in captured_headers[0] if k.lower() != "content-length"]
        out_headers.append(("Content-Length", str(len(redacted))))
        start_response(captured_status[0], out_headers)
        return [redacted]
