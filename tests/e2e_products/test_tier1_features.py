"""Tier 1 — Feature Coverage E2E tests for all 9 flagship products & showcase hub."""

from __future__ import annotations

import json
import tomllib

import pytest

from tests.e2e_products.conftest import (
    ALL_50_PACKAGES,
    PRODUCT_NAMES,
    PRODUCTS_SPEC,
    REPO_ROOT,
    assert_stages_cover_packages,
    http_get_json,
    http_post_json,
    http_request,
    product_server_url,
    run_product_cli,
    workbench_server_url,
)


@pytest.mark.parametrize("product", PRODUCT_NAMES)
def test_product_layout_metadata_and_zero_deps(product: str) -> None:
    """Verify canonical layout, zero-dependency pyproject.toml, README, and sample data."""
    pdir = REPO_ROOT / "products" / product
    assert pdir.is_dir(), f"Missing product directory: {pdir}"

    expected_files = [
        pdir / "README.md",
        pdir / "pyproject.toml",
        pdir / "data" / "sample_scenarios.json",
        pdir / "src" / product / "__init__.py",
        pdir / "src" / product / "_bootstrap.py",
        pdir / "src" / product / "engine.py",
        pdir / "src" / product / "server.py",
        pdir / "src" / product / "cli.py",
        pdir / "tests" / f"test_{product}.py",
    ]
    for path in expected_files:
        assert path.is_file(), f"Missing canonical product file: {path}"

    pyproject_data = tomllib.loads((pdir / "pyproject.toml").read_text(encoding="utf-8"))
    project = pyproject_data.get("project", {})
    assert project.get("dependencies") == [], (
        f"{product}/pyproject.toml must declare dependencies = [], got {project.get('dependencies')!r}"
    )
    requires_python = str(project.get("requires-python", ""))
    assert "3.10" in requires_python, (
        f"{product}/pyproject.toml requires-python must specify 3.10+, got {requires_python!r}"
    )
    scripts = project.get("scripts", {})
    assert product in scripts, (
        f"{product}/pyproject.toml [project.scripts] must define '{product}', got {scripts!r}"
    )

    readme_text = (pdir / "README.md").read_text(encoding="utf-8")
    assert len(readme_text.strip()) >= 200, f"{product}/README.md is too short"
    for pkg in PRODUCTS_SPEC[product]:
        assert pkg in readme_text, (
            f"{product}/README.md must mention wrapped package '{pkg}'"
        )

    scenarios_raw = (pdir / "data" / "sample_scenarios.json").read_text(encoding="utf-8")
    scenarios_data = json.loads(scenarios_raw)
    assert scenarios_data, f"{product}/data/sample_scenarios.json must be non-empty JSON"


@pytest.mark.parametrize("product", PRODUCT_NAMES)
def test_product_cli_demo_and_bench(product: str) -> None:
    """Verify CLI --demo and --bench emit valid JSON matching the public contract."""
    expected_pkgs = PRODUCTS_SPEC[product]

    demo_proc = run_product_cli(product, ["--demo"])
    assert demo_proc.returncode == 0, (
        f"{product} --demo failed (rc={demo_proc.returncode}):\n"
        f"STDOUT: {demo_proc.stdout}\nSTDERR: {demo_proc.stderr}"
    )
    demo_data = json.loads(demo_proc.stdout)
    assert demo_data.get("product") == product
    assert set(demo_data.get("wrapped_packages", [])) == set(expected_pkgs)
    assert_stages_cover_packages(demo_data.get("stages"), expected_pkgs)
    summary = demo_data.get("summary")
    assert isinstance(summary, dict) and len(summary) > 0, (
        f"{product} --demo must return non-empty summary dict"
    )

    bench_proc = run_product_cli(product, ["--bench"])
    assert bench_proc.returncode == 0, (
        f"{product} --bench failed (rc={bench_proc.returncode}):\n"
        f"STDOUT: {bench_proc.stdout}\nSTDERR: {bench_proc.stderr}"
    )
    bench_data = json.loads(bench_proc.stdout)
    assert bench_data.get("product") == product
    assert isinstance(bench_data.get("elapsed_ms"), (int, float))
    assert bench_data["elapsed_ms"] >= 0
    assert bench_data.get("packages_benchmarked") == len(expected_pkgs)
    assert bench_data.get("results"), f"{product} --bench must return non-empty results"


@pytest.mark.parametrize("product", PRODUCT_NAMES)
def test_product_http_server_endpoints(product: str) -> None:
    """Verify standalone product HTTP server endpoints: /, /api/health, /api/scenarios, /api/run, /api/bench."""
    expected_pkgs = PRODUCTS_SPEC[product]

    with product_server_url(product) as base_url:
        status, headers, raw = http_request(f"{base_url}/")
        assert status == 200
        content_type = {k.lower(): v for k, v in headers.items()}.get("content-type", "")
        assert "text/html" in content_type.lower(), f"Expected text/html, got {content_type!r}"
        html_text = raw.decode("utf-8")
        assert len(html_text.strip()) > 200
        assert product.lower() in html_text.lower(), (
            f"{product} GET / HTML should mention '{product}'"
        )

        h_status, health = http_get_json(f"{base_url}/api/health")
        assert h_status == 200
        assert health.get("status") == "ok"
        assert health.get("product") == product
        assert health.get("package_count") == len(expected_pkgs)
        assert set(health.get("wrapped_packages", [])) == set(expected_pkgs)

        s_status, scenarios_resp = http_get_json(f"{base_url}/api/scenarios")
        assert s_status == 200
        assert scenarios_resp.get("product") == product
        scenarios = scenarios_resp.get("scenarios")
        assert isinstance(scenarios, list) and len(scenarios) >= 1

        r_status, run_resp = http_post_json(f"{base_url}/api/run", {})
        assert r_status == 200
        assert run_resp.get("product") == product
        assert set(run_resp.get("wrapped_packages", [])) == set(expected_pkgs)
        assert_stages_cover_packages(run_resp.get("stages"), expected_pkgs)
        assert isinstance(run_resp.get("summary"), dict) and len(run_resp["summary"]) > 0

        b_status, bench_resp = http_get_json(f"{base_url}/api/bench")
        assert b_status == 200
        assert bench_resp.get("product") == product
        assert bench_resp.get("packages_benchmarked") == len(expected_pkgs)


def test_site_products_html_present_and_complete() -> None:
    """Verify site/products.html exists, is linked from index.html, and covers all 9 products & 50 packages."""
    products_html = REPO_ROOT / "site" / "products.html"
    index_html = REPO_ROOT / "site" / "index.html"
    assert products_html.is_file(), f"Missing unified showcase hub: {products_html}"
    assert index_html.is_file(), f"Missing site index: {index_html}"

    index_text = index_html.read_text(encoding="utf-8")
    assert "products.html" in index_text, (
        "site/index.html navigation must link to products.html"
    )

    products_text = products_html.read_text(encoding="utf-8")
    products_lower = products_text.lower()
    for product in PRODUCT_NAMES:
        assert product in products_lower, (
            f"site/products.html must mention flagship product '{product}'"
        )
    for pkg in ALL_50_PACKAGES:
        assert pkg in products_text, (
            f"site/products.html must represent wrapped package '{pkg}'"
        )


def test_workbench_server_products_api() -> None:
    """Verify workbench_server.py exposes /api/health, /runtime-mode.json, /api/products, and /api/products/<name>/run."""
    with workbench_server_url() as base_url:
        h_status, health = http_get_json(f"{base_url}/api/health")
        assert h_status == 200
        assert health.get("products") == 9, (
            f"Expected /api/health products == 9, got {health!r}"
        )

        rm_status, runtime_mode = http_get_json(f"{base_url}/runtime-mode.json")
        assert rm_status == 200
        assert runtime_mode.get("mode") == "live_python_backend"
        endpoints = runtime_mode.get("endpoints", [])
        assert isinstance(endpoints, list) and any(
            "/api/products" in str(ep) for ep in endpoints
        ), f"/runtime-mode.json must advertise product endpoints, got {runtime_mode!r}"

        p_status, products_payload = http_get_json(f"{base_url}/api/products")
        assert p_status == 200
        serialized = json.dumps(products_payload)
        for product in PRODUCT_NAMES:
            assert product in serialized, (
                f"GET /api/products must include product '{product}'"
            )
        for pkg in ALL_50_PACKAGES:
            assert pkg in serialized, (
                f"GET /api/products must include wrapped package '{pkg}'"
            )

        for product in PRODUCT_NAMES:
            expected_pkgs = PRODUCTS_SPEC[product]
            r_status, run_resp = http_post_json(
                f"{base_url}/api/products/{product}/run", {}
            )
            assert r_status == 200, (
                f"POST /api/products/{product}/run returned {r_status}: {run_resp!r}"
            )
            assert run_resp.get("product") == product
            assert set(run_resp.get("wrapped_packages", [])) == set(expected_pkgs)
            assert_stages_cover_packages(run_resp.get("stages"), expected_pkgs)
            assert isinstance(run_resp.get("summary"), dict) and len(run_resp["summary"]) > 0
