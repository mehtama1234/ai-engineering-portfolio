"""Shared opaque-box E2E test infrastructure for the 9 flagship products & hub.

All product and backend imports are performed dynamically inside helpers/fixtures
so ``pytest --collect-only -q tests/e2e_products/`` succeeds with zero collection
errors regardless of build order.
"""

from __future__ import annotations

from contextlib import contextmanager
from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import importlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
from typing import Any, Iterator
import urllib.error
import urllib.request


REPO_ROOT: Path = Path(__file__).resolve().parents[2]

PRODUCTS_SPEC: dict[str, tuple[str, ...]] = {
    "gatekeeper": (
        "eval-gate",
        "llm-judge-calib",
        "trace-replay-diff",
        "drift-sentinel",
        "redteam-harness",
    ),
    "vericite": (
        "hybrid-rag-eval",
        "chunk-provenance",
        "citation-verifier",
        "context-budgeter",
        "lineage-guard",
    ),
    "agentbox": (
        "agent-policy-box",
        "tool-contract-lint",
        "idempotent-runner",
        "mcp-perm-proxy",
        "trajectory-scorer",
    ),
    "inferlens": (
        "kv-cache-planner",
        "batch-slo-sim",
        "quant-tradeoff-lab",
        "routing-fallback-sim",
        "serving-cost-model",
    ),
    "trustplane": (
        "prompt-inject-shield",
        "pii-redaction-gate",
        "model-card-auditor",
        "policy-as-tests",
        "incident-runbook-gen",
        "clinical-hitl-gate",
        "consent-lineage-kit",
        "safety-case-builder",
        "regulated-audit-pack",
        "triage-abstention-lab",
    ),
    "dataforge": (
        "pref-pair-auditor",
        "dpo-rlhf-sim",
        "synth-data-filter",
        "leakage-detector",
        "ablation-ledger",
    ),
    "pilotpulse": (
        "workflow-roi-calc",
        "adoption-rework-sim",
        "ai-prd-scorer",
        "rollout-gatekeeper",
        "tco-build-vs-buy",
    ),
    "edgeguard": (
        "sim2real-envelope",
        "sensor-fault-abort",
        "accel-roofline-calc",
        "edge-thermal-budget",
        "fleet-telemetry-pack",
    ),
    "loopcraft": (
        "voice-turn-latency",
        "bio-assay-loop",
        "grid-forecast-dispatch",
        "ats-skill-mapper",
        "portfolio-proof-cli",
    ),
}

PRODUCT_NAMES: tuple[str, ...] = tuple(PRODUCTS_SPEC.keys())
ALL_50_PACKAGES: tuple[str, ...] = tuple(
    pkg for pkgs in PRODUCTS_SPEC.values() for pkg in pkgs
)

BANNED_CLICHES: tuple[str, ...] = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)

REQUIRED_CSS_TOKENS: tuple[str, ...] = (
    "--page",
    "--paper",
    "--ink",
    "--rust",
)

PLAYWRIGHT_VIEWPORTS: tuple[tuple[str, int, int], ...] = (
    ("desktop", 1280, 800),
    ("mobile", 390, 844),
)

PLAYWRIGHT_THEMES: tuple[str, ...] = ("light", "dark")


class VisibleTextAndAssetsParser(HTMLParser):
    """Extracts visible text (skipping <script> and <style>) and asset URLs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth: int = 0
        self.text_chunks: list[str] = []
        self.link_hrefs: list[str] = []
        self.script_srcs: list[str] = []
        self.img_srcs: list[str] = []
        self.anchor_hrefs: list[str] = []

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        tag_lower = tag.lower()
        if tag_lower in ("script", "style"):
            self._skip_depth += 1
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag_lower == "link" and "href" in attr_map:
            self.link_hrefs.append(attr_map["href"])
        elif tag_lower == "script" and "src" in attr_map:
            self.script_srcs.append(attr_map["src"])
        elif tag_lower == "img" and "src" in attr_map:
            self.img_srcs.append(attr_map["src"])
        elif tag_lower == "a" and "href" in attr_map:
            self.anchor_hrefs.append(attr_map["href"])

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.text_chunks.append(data)

    @property
    def visible_text(self) -> str:
        return " ".join(self.text_chunks)

    @property
    def all_asset_urls(self) -> list[str]:
        return self.link_hrefs + self.script_srcs + self.img_srcs


def find_banned_cliches(text: str) -> list[str]:
    """Return any banned cliché whole-word matches found in *text*."""
    found: list[str] = []
    for phrase in BANNED_CLICHES:
        pattern = re.compile(rf"\b{re.escape(phrase)}\b", re.IGNORECASE)
        if pattern.search(text):
            found.append(phrase)
    return found


def find_external_urls(urls: list[str]) -> list[str]:
    """Return any URLs starting with http:// or https:// (case-insensitive)."""
    return [
        u
        for u in urls
        if u.strip().lower().startswith(("http://", "https://"))
    ]


def assert_stages_cover_packages(
    stages: Any, expected_packages: tuple[str, ...]
) -> None:
    """Assert that *stages* is a non-empty dict covering every wrapped package."""
    assert isinstance(stages, dict) and len(stages) >= len(expected_packages), (
        f"Expected stages dict covering {len(expected_packages)} packages, "
        f"got {type(stages).__name__} with keys {list(stages.keys()) if isinstance(stages, dict) else stages!r}"
    )
    normalized_stage_keys = {
        str(k).replace("-", "_").lower() for k in stages.keys()
    }
    missing = [
        pkg
        for pkg in expected_packages
        if pkg.replace("-", "_").lower() not in normalized_stage_keys
    ]
    assert not missing, (
        f"Missing stage outputs for wrapped packages {missing}; "
        f"got stage keys {sorted(stages.keys())}"
    )


def run_product_cli(
    product: str, args: list[str], timeout: int = 60
) -> subprocess.CompletedProcess[str]:
    """Invoke ``python3 -m <product>.cli *args`` with PYTHONPATH set to product src."""
    product_src = REPO_ROOT / "products" / product / "src"
    assert product_src.is_dir(), f"Missing product src directory: {product_src}"

    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{product_src}{os.pathsep}{existing_pp}" if existing_pp else str(product_src)
    )
    return subprocess.run(
        [sys.executable, "-m", f"{product}.cli", *args],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def http_request(
    url: str,
    *,
    method: str = "GET",
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 30.0,
) -> tuple[int, dict[str, str], bytes]:
    """Perform an HTTP request, returning ``(status, headers, body)`` even for 4xx/5xx."""
    req_headers = dict(headers or {})
    if body is not None and "Content-Type" not in req_headers:
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        url, data=body, headers=req_headers, method=method.upper()
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers.items()), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers.items()), exc.read()


def http_get_json(url: str, timeout: float = 30.0) -> tuple[int, Any]:
    """GET *url* and parse response body as JSON."""
    status, _headers, raw = http_request(url, method="GET", timeout=timeout)
    return status, json.loads(raw.decode("utf-8"))


def http_post_json(
    url: str, payload: Any, timeout: float = 30.0
) -> tuple[int, Any]:
    """POST JSON *payload* to *url* and parse response body as JSON."""
    body = json.dumps(payload).encode("utf-8")
    status, _headers, raw = http_request(
        url,
        method="POST",
        body=body,
        headers={"Content-Type": "application/json"},
        timeout=timeout,
    )
    return status, json.loads(raw.decode("utf-8"))


@contextmanager
def product_server_url(product: str) -> Iterator[str]:
    """Boot a product's standalone ThreadingHTTPServer on an ephemeral port."""
    product_src = REPO_ROOT / "products" / product / "src"
    assert product_src.is_dir(), f"Missing product src directory: {product_src}"

    src_str = str(product_src)
    if src_str not in sys.path:
        sys.path.insert(0, src_str)

    try:
        server_mod = importlib.import_module(f"{product}.server")
        create_server = getattr(server_mod, "create_server", None)
    except ModuleNotFoundError:
        create_server = None

    if create_server is None:
        pkg_mod = importlib.import_module(product)
        create_server = getattr(pkg_mod, "create_server")

    server = create_server(host="127.0.0.1", port=0)
    port = server.server_address[1]
    thread = threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.05},
        daemon=True,
    )
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5.0)


@contextmanager
def workbench_server_url() -> Iterator[str]:
    """Boot ``ai_jobs.workbench_server.CombinedWorkbenchHandler`` on an ephemeral port."""
    src_str = str(REPO_ROOT / "src")
    if src_str not in sys.path:
        sys.path.insert(0, src_str)

    wb_mod = importlib.import_module("ai_jobs.workbench_server")
    handler_cls = getattr(wb_mod, "CombinedWorkbenchHandler")

    class _QuietWorkbenchHandler(handler_cls):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), _QuietWorkbenchHandler)
    port = server.server_address[1]
    thread = threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.05},
        daemon=True,
    )
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5.0)


@contextmanager
def static_site_server_url() -> Iterator[str]:
    """Serve ``REPO_ROOT / 'site'`` statically on an ephemeral port."""
    site_dir = REPO_ROOT / "site"
    assert site_dir.is_dir(), f"Missing site directory: {site_dir}"

    class _QuietStaticHandler(SimpleHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    handler = partial(_QuietStaticHandler, directory=str(site_dir))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.05},
        daemon=True,
    )
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5.0)
