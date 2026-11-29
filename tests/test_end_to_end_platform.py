from __future__ import annotations

import json
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

from ai_jobs.workbench_server import CombinedWorkbenchHandler

REPO_ROOT = Path(__file__).resolve().parent.parent


def _post_json(url: str, payload: dict) -> dict:
    req = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(req, timeout=15.0) as resp:
        assert resp.status == 200
        return json.loads(resp.read().decode("utf-8"))


def test_live_workbench_server_end_to_end():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), CombinedWorkbenchHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with urlopen(f"{base}/runtime-mode.json", timeout=5.0) as resp:
            mode = json.loads(resp.read().decode("utf-8"))
        assert mode["mode"] == "live_python_backend"
        assert "/api/run-bench" in mode["endpoints"]
        assert "/api/grade-lab" in mode["endpoints"]

        with urlopen(f"{base}/api/health", timeout=5.0) as resp:
            h = json.loads(resp.read().decode("utf-8"))
        assert h["status"] == "ok"
        assert h["packages"] == 50
        assert h["labs"] == 10

        bench = _post_json(f"{base}/api/run-bench", {"slug": "eval-gate"})
        assert bench["passed"] is True
        assert bench["elapsed_ms"] > 0

        broken = _post_json(f"{base}/api/grade-lab", {"lab_id": "lab04", "preset": "broken"})
        assert broken["passed"] is False
        solved = _post_json(f"{base}/api/grade-lab", {"lab_id": "lab04", "preset": "solution"})
        assert solved["passed"] is True

        tailored = _post_json(
            f"{base}/api/tailor-resume",
            {"title": "Inference Engineer", "job_description": "Optimize 70B KV cache and FP8 quantization."},
        )
        assert tailored["primary_theme"]["id"] == "T04"
        assert len(tailored["verified_resume_bullets"]) == 3
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_vision_architecture_and_benchmarks_exist():
    for rel in (
        "VISION.md",
        "ARCHITECTURE.md",
        "site/architecture.html",
        "site/runtime-mode.json",
        "experiments/results/package_benchmarks.json",
    ):
        assert (REPO_ROOT / rel).exists(), f"Missing {rel}"
    bm = json.loads((REPO_ROOT / "experiments/results/package_benchmarks.json").read_text(encoding="utf-8"))
    assert bm["total_packages"] == 50
    assert bm["passed_packages"] == 50
