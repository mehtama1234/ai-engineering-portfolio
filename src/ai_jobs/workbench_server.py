"""Combined zero-dependency HTTP server serving site/ static files and live /api/* routes.

Intercepts GET /runtime-mode.json to advertise `live_python_backend` mode so
site/workbench.html, site/interview.html, and site/packages.html automatically
upgrade from static browser mode to live Python execution with zero 404 errors
when hosted statically on GitHub Pages.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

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
from labs.grade import LABS, grade_lab

SITE_DIR = REPO_ROOT / "site"
MANIFEST_PATH = REPO_ROOT / "factory/manifest.json"


def _package_map() -> dict[str, dict[str, Any]]:
    if not MANIFEST_PATH.exists():
        return {}
    m = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {p["slug"]: p for p in m.get("projects", []) if p.get("track") == "package"}


def run_package_bench_live(slug: str) -> dict[str, Any]:
    pkgs = _package_map()
    if slug not in pkgs:
        return {"error": f"unknown_package:{slug}", "passed": False}
    spec = pkgs[slug]
    src_dir = REPO_ROOT / spec["owned_path"] / "src"
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{src_dir}:{env['PYTHONPATH']}" if env.get("PYTHONPATH") else str(src_dir)
    t0 = time.perf_counter()
    res = subprocess.run(
        [sys.executable, "-m", f"{spec['module']}.cli", "--bench"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=15.0,
        check=False,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    parsed: Any = {}
    if res.stdout.strip():
        try:
            parsed = json.loads(res.stdout)
        except json.JSONDecodeError:
            parsed = {"raw_stdout": res.stdout.strip()[:400]}
    return {
        "slug": slug,
        "passed": res.returncode == 0,
        "elapsed_ms": elapsed_ms,
        "output": parsed,
    }


def grade_lab_live(lab_id: str, submission: dict[str, Any] | None = None, preset: str | None = None) -> dict[str, Any]:
    labs_by_id = {spec.lab_id: spec for spec in LABS}
    if lab_id not in labs_by_id:
        return {"error": f"unknown_lab:{lab_id}", "passed": False}
    spec = labs_by_id[lab_id]
    if submission is not None:
        cfg = submission
    elif preset == "broken":
        cfg = spec.broken
    else:
        cfg = spec.solution
    passed, reasons = grade_lab(lab_id, cfg)
    return {"lab_id": lab_id, "passed": passed, "reasons": reasons, "config": cfg}


class CombinedWorkbenchHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(SITE_DIR), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/runtime-mode.json":
            self._send_json(
                200,
                {
                    "mode": "live_python_backend",
                    "endpoints": [
                        "/api/health",
                        "/api/match-jd",
                        "/api/kv-cache",
                        "/api/citation-check",
                        "/api/tailor-resume",
                        "/api/run-bench",
                        "/api/grade-lab",
                    ],
                },
            )
            return
        if path == "/api/health":
            info = health()
            info.update({"mode": "live_python_backend", "packages": len(_package_map()), "labs": len(LABS)})
            self._send_json(200, info)
            return
        super().do_GET()

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        if path == "/api/match-jd":
            self._send_json(200, match_jd(JobMatchRequest(**body)))
        elif path == "/api/kv-cache":
            self._send_json(200, kv_cache(KvCacheRequest(**body)))
        elif path == "/api/citation-check":
            self._send_json(200, citation_check(CitationCheckRequest(**body)))
        elif path == "/api/tailor-resume":
            self._send_json(200, tailor_resume(body.get("title", ""), body.get("job_description", "")))
        elif path == "/api/run-bench":
            self._send_json(200, run_package_bench_live(str(body.get("slug", ""))))
        elif path == "/api/grade-lab":
            self._send_json(
                200,
                grade_lab_live(
                    str(body.get("lab_id", "")),
                    submission=body.get("submission"),
                    preset=body.get("preset"),
                ),
            )
        else:
            self._send_json(404, {"error": "not_found"})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Serve Sense-to-Silicon site/ and live /api/* workbench routes.")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args(argv)
    httpd = ThreadingHTTPServer((args.host, args.port), CombinedWorkbenchHandler)
    print(f"AI Jobs Workbench Server (live_python_backend) listening on http://{args.host}:{args.port}")
    httpd.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
