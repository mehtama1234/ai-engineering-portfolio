"""Zero-dependency local workbench API exposing the canonical store and standalone packages.

Uses Python standard library (`dataclasses` + `http.server`) by default so it runs
anywhere with zero external dependencies, and optionally exposes a FastAPI `app`
when `fastapi` is installed.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from ai_jobs.canonical_store import CONTROLLED_TAXONOMY, classify_theme

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPO_ROOT / "factory/manifest.json"


@dataclass(frozen=True)
class JobMatchRequest:
    job_description: str
    title: str = ""


@dataclass(frozen=True)
class KvCacheRequest:
    layers: int = 80
    kv_heads: int = 8
    head_dim: int = 128
    seq_len: int = 32768
    batch_size: int = 8
    precision_bytes: int = 2
    gpu_vram_gb: float = 80.0


@dataclass(frozen=True)
class CitationCheckRequest:
    sources: list[str]
    answer: str


def health() -> dict[str, Any]:
    return {"status": "ok", "taxonomy_themes": len(CONTROLLED_TAXONOMY)}


def match_jd(req: JobMatchRequest) -> dict[str, Any]:
    primary_tid, secondary_tids = classify_theme(req.title, req.job_description, req.title, req.job_description)
    matched_ids = [primary_tid, *secondary_tids]
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8")) if MANIFEST_PATH.exists() else {"projects": []}
    matched_packages = [
        {"slug": p["slug"], "chapter": p["chapter"], "summary": p["summary"], "owned_path": p["owned_path"]}
        for p in manifest.get("projects", [])
        if p.get("track") == "package" and p.get("theme_id") in matched_ids
    ]
    return {
        "primary_theme_id": primary_tid,
        "secondary_theme_ids": secondary_tids,
        "matched_packages": matched_packages[:10],
    }


def kv_cache(req: KvCacheRequest) -> dict[str, Any]:
    kv_bytes = 2 * req.layers * req.kv_heads * req.head_dim * req.seq_len * req.precision_bytes * req.batch_size
    kv_gb = round(kv_bytes / (1024**3), 2)
    return {
        "kv_cache_gb": kv_gb,
        "gpu_vram_gb": req.gpu_vram_gb,
        "oom_risk": kv_gb > req.gpu_vram_gb * 0.85,
        "headroom_gb": round(req.gpu_vram_gb - kv_gb, 2),
    }


def citation_check(req: CitationCheckRequest) -> dict[str, Any]:
    def tokens(s: str) -> set[str]:
        return {w.lower() for w in re.findall(r"[A-Za-z0-9_]{4,}", s)}

    src_tokens = [tokens(s) for s in req.sources]
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", req.answer.strip()) if s.strip()]
    rows = []
    supported = 0
    for sent in sentences:
        st = tokens(sent)
        best_idx, best_score = -1, 0.0
        for idx, tok in enumerate(src_tokens):
            if not st:
                continue
            score = len(st & tok) / len(st)
            if score > best_score:
                best_idx, best_score = idx, score
        ok = best_score >= 0.45
        if ok:
            supported += 1
        rows.append({"sentence": sent, "supported": ok, "best_source_index": best_idx, "overlap": round(best_score, 2)})
    return {
        "sentence_count": len(rows),
        "supported_count": supported,
        "groundedness_pct": round(supported / len(rows) * 100.0, 1) if rows else 0.0,
        "sentences": rows,
    }


class WorkbenchHTTPHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if self.path == "/api/health":
            self._send(200, health())
        else:
            self._send(404, {"error": "not_found"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        if self.path == "/api/match-jd":
            self._send(200, match_jd(JobMatchRequest(**body)))
        elif self.path == "/api/kv-cache":
            self._send(200, kv_cache(KvCacheRequest(**body)))
        elif self.path == "/api/citation-check":
            self._send(200, citation_check(CitationCheckRequest(**body)))
        else:
            self._send(404, {"error": "not_found"})


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    httpd = ThreadingHTTPServer((host, port), WorkbenchHTTPHandler)
    print(f"Workbench API listening on http://{host}:{port}")
    httpd.serve_forever()


if __name__ == "__main__":
    serve()
