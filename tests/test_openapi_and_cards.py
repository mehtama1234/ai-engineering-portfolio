"""Tests for OpenAPI 3.1.0 spec generation, SVG profile cards, and site/api-docs.html."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

import pytest

from ai_jobs.openapi_gen import (
    CARD_PALETTES,
    WAVE2_ROUTES,
    build_embed_snippets,
    build_openapi_spec,
    discover_all_routes,
    discover_routes_from_source,
    load_passport_metrics,
    render_profile_card_svg,
    validate_openapi_spec,
    write_openapi_and_cards,
    write_openapi_spec,
    write_profile_cards,
)
from scripts.api_docs_page import build_api_docs_html
from scripts.build_site import page_shell

REPO_ROOT = Path(__file__).resolve().parent.parent
BANNED_CLICHES = [
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
]


class _HtmlInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[tuple[str, str]] = []
        self.text_chunks: list[str] = []
        self._skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip = True
        amap = dict(attrs)
        if tag in ("a", "link") and amap.get("href"):
            self.refs.append((tag, amap["href"] or ""))
        if tag in ("script", "img", "source") and amap.get("src"):
            self.refs.append((tag, amap["src"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.text_chunks.append(data)


def test_ast_route_discovery_covers_both_servers_and_wave2() -> None:
    wb_routes = discover_routes_from_source(REPO_ROOT / "src/ai_jobs/workbench_server.py", "workbench")
    cp_routes = discover_routes_from_source(REPO_ROOT / "control_plane/server.py", "control_plane")
    all_routes = discover_all_routes(REPO_ROOT)

    assert len(wb_routes) >= 32
    assert len(cp_routes) == 8
    assert len(all_routes) >= 44

    discovered_pairs = {(r["method"], r["path"]) for r in all_routes}
    for method, path, _ in WAVE2_ROUTES:
        assert (method, path) in discovered_pairs

    # Verify key parameterized routes are normalized properly
    assert ("POST", "/api/products/{name}/run") in discovered_pairs
    assert ("GET", "/v1/traces/{trace_id}") in discovered_pairs
    assert ("GET", "/runtime-mode.json") in discovered_pairs
    assert ("POST", "/v1/copilot/query") in discovered_pairs


def test_openapi_spec_is_valid_31_and_complete() -> None:
    spec = build_openapi_spec(REPO_ROOT)
    assert spec["openapi"] == "3.1.0"
    assert "jsonSchemaDialect" in spec
    assert len(spec["servers"]) == 2
    assert len(spec["tags"]) >= 6

    ok, errors = validate_openapi_spec(spec, root=REPO_ROOT)
    assert ok, f"OpenAPI validation failed: {errors}"

    op_count = sum(len(methods) for methods in spec["paths"].values())
    assert op_count >= 44

    # Check every route from both servers + Wave 2 is present in spec["paths"]
    for route in discover_all_routes(REPO_ROOT):
        method = route["method"].lower()
        path = route["path"]
        assert path in spec["paths"], f"Missing path {path}"
        assert method in spec["paths"][path], f"Missing method {method} on {path}"
        op = spec["paths"][path][method]
        assert op.get("summary")
        assert op.get("operationId")
        assert "200" in op["responses"]
        if method == "post":
            assert "application/json" in op["requestBody"]["content"]
            assert "example" in op["requestBody"]["content"]["application/json"]


def test_profile_cards_valid_svg_tokens_and_live_metrics() -> None:
    metrics = load_passport_metrics(REPO_ROOT)
    merkle_prefix = metrics["merkle_root"][:16]

    for theme in ("light", "dark"):
        svg = render_profile_card_svg(theme=theme, root=REPO_ROOT)
        root_el = ET.fromstring(svg)
        assert root_el.tag.endswith("svg")
        assert root_el.attrib.get("role") == "img"

        pal = CARD_PALETTES[theme]
        assert pal["paper"] in svg
        assert pal["sand"] in svg
        assert pal["rust"] in svg
        assert pal["ink"] in svg

        assert metrics["repository"] in svg
        assert f"{metrics['labs_verified']}/{metrics['labs_total']}" in svg
        assert f"{metrics['packages_benchmarked']}/{metrics['packages_total']}" in svg
        assert merkle_prefix in svg
        assert str(metrics["api_routes_total"]) in svg

        svg_no_ns = svg.replace('xmlns="http://www.w3.org/2000/svg"', "")
        assert "http://" not in svg_no_ns.lower()
        assert "https://" not in svg_no_ns.lower()
        for cliche in BANNED_CLICHES:
            assert not re.search(rf"\b{re.escape(cliche)}\b", svg.lower()), f"Banned cliche {cliche} in {theme} SVG"

    with pytest.raises(ValueError, match="Unsupported theme"):
        render_profile_card_svg(theme="neon", root=REPO_ROOT)


def test_embed_snippets_include_light_dark_and_picture() -> None:
    snippets = build_embed_snippets()
    assert "<picture>" in snippets["github_readme_auto"]
    assert "profile-card-dark.svg" in snippets["github_readme_auto"]
    assert "profile-card-light.svg" in snippets["github_readme_auto"]
    assert "profile-card-light.svg" in snippets["markdown_light"]
    assert "profile-card-dark.svg" in snippets["markdown_dark"]


def test_write_openapi_and_cards_to_tmp_path(tmp_path: Path) -> None:
    # Copy PROOF_PASSPORT.json and server sources into isolated tmp workspace
    (tmp_path / "src/ai_jobs").mkdir(parents=True)
    (tmp_path / "control_plane").mkdir(parents=True)
    (tmp_path / "PROOF_PASSPORT.json").write_text(
        (REPO_ROOT / "PROOF_PASSPORT.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (tmp_path / "src/ai_jobs/workbench_server.py").write_text(
        (REPO_ROOT / "src/ai_jobs/workbench_server.py").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (tmp_path / "control_plane/server.py").write_text(
        (REPO_ROOT / "control_plane/server.py").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    spec_out = tmp_path / "custom/openapi.json"
    spec = write_openapi_spec(output_path=spec_out, root=tmp_path)
    assert spec_out.exists()
    assert json.loads(spec_out.read_text(encoding="utf-8"))["openapi"] == "3.1.0"
    assert spec["openapi"] == "3.1.0"

    cards = write_profile_cards(root=tmp_path)
    assert Path(cards["light_path"]).exists()
    assert Path(cards["dark_path"]).exists()

    summary = write_openapi_and_cards(root=tmp_path)
    assert summary["valid"] is True
    assert summary["operation_count"] >= 44


def test_openapi_gen_cli_verify(tmp_path: Path) -> None:
    (tmp_path / "src/ai_jobs").mkdir(parents=True)
    (tmp_path / "control_plane").mkdir(parents=True)
    for rel in (
        "PROOF_PASSPORT.json",
        "src/ai_jobs/workbench_server.py",
        "control_plane/server.py",
    ):
        (tmp_path / rel).write_text((REPO_ROOT / rel).read_text(encoding="utf-8"), encoding="utf-8")

    env = {**os.environ, "PYTHONPATH": str(REPO_ROOT / "src")}
    proc = subprocess.run(
        [sys.executable, "-m", "ai_jobs.openapi_gen", "--root", str(tmp_path), "--verify"],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    assert "OpenAPI 3.1.0" in proc.stdout
    assert (tmp_path / "site/assets/openapi.json").exists()
    assert (tmp_path / "site/assets/profile-card-light.svg").exists()
    assert (tmp_path / "site/assets/profile-card-dark.svg").exists()


def test_api_docs_html_zero_cdn_zero_cliches_and_interactive_controls() -> None:
    spec = build_openapi_spec(REPO_ROOT)
    html_text = build_api_docs_html(page_shell, spec=spec, root=REPO_ROOT)

    inspector = _HtmlInspector()
    inspector.feed(html_text)
    visible = " ".join(inspector.text_chunks).lower()

    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible), f"Banned cliche '{cliche}' found in api-docs.html"

    for tag, ref in inspector.refs:
        if ref.startswith(("http://", "https://")):
            assert tag not in ("link", "script", "img"), f"External CDN asset forbidden: <{tag}> {ref}"

    # Verify interactive explorer & static fallback markers
    assert "runtime-mode.json" in html_text
    assert "STATIC PREVIEW" in html_text
    assert "LIVE PYTHON BACKEND" in html_text
    assert "data-try-idx=" in html_text
    assert "data-curl-idx=" in html_text
    assert "assets/openapi.json" in html_text
    assert "assets/profile-card-light.svg" in html_text
    assert "assets/profile-card-dark.svg" in html_text

    # Verify every OpenAPI route path appears in the rendered explorer
    for path in spec["paths"]:
        assert path in html_text, f"Route {path} missing from rendered api-docs.html"


def test_generated_site_artifacts_exist_and_are_valid() -> None:
    openapi_file = REPO_ROOT / "site/assets/openapi.json"
    light_svg_file = REPO_ROOT / "site/assets/profile-card-light.svg"
    dark_svg_file = REPO_ROOT / "site/assets/profile-card-dark.svg"
    api_docs_file = REPO_ROOT / "site/api-docs.html"

    for fpath in (openapi_file, light_svg_file, dark_svg_file, api_docs_file):
        assert fpath.exists(), f"Missing generated artifact: {fpath}"

    loaded_spec = json.loads(openapi_file.read_text(encoding="utf-8"))
    ok, errors = validate_openapi_spec(loaded_spec, root=REPO_ROOT)
    assert ok, f"Generated site/assets/openapi.json invalid: {errors}"

    ET.fromstring(light_svg_file.read_text(encoding="utf-8"))
    ET.fromstring(dark_svg_file.read_text(encoding="utf-8"))
    api_docs_text = api_docs_file.read_text(encoding="utf-8")
    assert "API Explorer" in api_docs_text
    assert "safeHv" in api_docs_text
    assert "function shQuote(s)" in api_docs_text
    assert "\"'\\\\''\"" in api_docs_text


def test_wave2_openapi_schemas_and_examples_match_track1_and_track2_contracts() -> None:
    from ai_jobs import certification_exam as ce
    from ai_jobs import command_center as cc

    spec = build_openapi_spec(REPO_ROOT)

    # 1. GET /api/command-center/snapshot schema required fields exist on real snapshot
    snap = cc.build_command_center_snapshot(root=REPO_ROOT)
    cc_schema = spec["components"]["schemas"]["CommandCenterSnapshot"]
    for req_field in cc_schema["required"]:
        assert req_field in snap, f"CommandCenterSnapshot missing required field {req_field}"
    assert snap["contract"] == cc_schema["properties"]["contract"]["const"]

    # 2. GET /api/cert/exam schema required fields exist on real get_exam_public_payload()
    exam_payload = ce.get_exam_public_payload()
    exam_schema = spec["paths"]["/api/cert/exam"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
    for req_field in exam_schema["required"]:
        assert req_field in exam_payload, f"GET /api/cert/exam missing required field {req_field}"
    assert all(isinstance(d, dict) for d in exam_payload["domains"])

    # 3. POST /api/cert/grade Try-It request example succeeds against real grade_exam()
    grade_op = spec["paths"]["/api/cert/grade"]["post"]
    req_example = grade_op["requestBody"]["content"]["application/json"]["example"]
    graded = ce.grade_exam(
        req_example["answers"],
        candidate_name=req_example.get("candidate_name", "Staff AI Candidate"),
        elapsed_sec=req_example.get("elapsed_sec", 0.0),
    )
    assert graded["total_passed"] >= 2
    assert ce.verify_certification_receipt(graded) is True

    resp_schema = grade_op["responses"]["200"]["content"]["application/json"]["schema"]
    for req_field in resp_schema["required"]:
        assert req_field in graded, f"POST /api/cert/grade response missing required field {req_field}"

