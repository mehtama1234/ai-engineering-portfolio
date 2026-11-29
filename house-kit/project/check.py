#!/usr/bin/env python3
"""Project guard runner. Serves site/ over HTTP (so fetch('runtime-mode.json') behaves as on GitHub Pages) and runs the
house-kit guards against it.

    python3 house-kit/project/check.py            fast checks: h1, token, type, terms, layout (390 + 1440, light + dark)
    python3 house-kit/project/check.py --full     every guard: adds tap (390 and 1440) and length (12 screens)
"""
from __future__ import annotations

import functools
import http.server
import socketserver
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
G = ROOT / "house-kit" / "guards"
TERMS = ROOT / "house-kit" / "project" / "banned-terms.txt"


def run(script: str, *args: str) -> int:
    return subprocess.run([sys.executable, "-I", str(G / script), *args]).returncode


def main() -> int:
    full = "--full" in sys.argv
    rc = [run("h1_guard.py", str(SITE)), run("token_guard.py", str(SITE)), run("type_guard.py", str(SITE)),
          run("terms_guard.py", "--terms", str(TERMS), str(SITE))]
    handler = functools.partial(type("Q", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=str(SITE))
    socketserver.ThreadingTCPServer.request_queue_size = 128   # the default backlog of 5 drops connections under the browser guards
    socketserver.ThreadingTCPServer.daemon_threads = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/"
    pages = [base + p.name for p in sorted(SITE.glob("*.html"))]
    try:
        rc.append(run("layout_guard.py", *pages))
        if full:
            rc += [run("tap_guard.py", *pages), run("tap_guard.py", *pages, "--width", "1440"),
                   run("length_guard.py", *pages, "--budget", "12")]
    finally:
        httpd.shutdown()
    print("ALL GUARDS PASSED" if not any(rc) else "SOME GUARDS FAILED")
    return 1 if any(rc) else 0


if __name__ == "__main__":
    sys.exit(main())
