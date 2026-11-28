"""Combined zero-dependency HTTP server serving site/ static files and /api/* workbench routes."""
from __future__ import annotations

import argparse
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from ai_jobs.resume_tailor import tailor_resume
from ai_jobs.workbench_api import (
    CitationCheckRequest,
    JobMatchRequest,
    KvCacheRequest,
    citation_check,
    health,
    kv_cache,
    match_jd,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SITE_DIR = REPO_ROOT / "site"


class CombinedWorkbenchHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(SITE_DIR), **kwargs)

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if self.path == "/api/health":
            self._send_json(200, health())
            return
        super().do_GET()

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        if self.path == "/api/match-jd":
            self._send_json(200, match_jd(JobMatchRequest(**body)))
        elif self.path == "/api/kv-cache":
            self._send_json(200, kv_cache(KvCacheRequest(**body)))
        elif self.path == "/api/citation-check":
            self._send_json(200, citation_check(CitationCheckRequest(**body)))
        elif self.path == "/api/tailor-resume":
            self._send_json(200, tailor_resume(body.get("title", ""), body.get("job_description", "")))
        else:
            self._send_json(404, {"error": "not_found"})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Serve Sense-to-Silicon site/ and /api/* workbench routes.")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args(argv)
    httpd = ThreadingHTTPServer((args.host, args.port), CombinedWorkbenchHandler)
    print(f"AI Jobs Workbench Server listening on http://{args.host}:{args.port}")
    httpd.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
