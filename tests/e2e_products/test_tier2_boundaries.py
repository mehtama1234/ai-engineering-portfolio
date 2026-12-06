"""Tier 2 — Boundary, Error-Handling & Global Guardrail E2E tests."""

from __future__ import annotations

import ast
import json
import sys

import pytest

from tests.e2e_products.conftest import (
    PRODUCT_NAMES,
    PRODUCTS_SPEC,
    REPO_ROOT,
    REQUIRED_CSS_TOKENS,
    VisibleTextAndAssetsParser,
    find_banned_cliches,
    find_external_urls,
    http_get_json,
    http_request,
    product_server_url,
    workbench_server_url,
)


@pytest.mark.parametrize("product", PRODUCT_NAMES)
def test_product_server_invalid_payloads_return_4xx(product: str) -> None:
    """Malformed JSON and non-object JSON must return 4xx JSON without crashing the server."""
    with product_server_url(product) as base_url:
        for bad_body in (b"{broken json", b"[1, 2, 3]"):
            status, _headers, raw = http_request(
                f"{base_url}/api/run",
                method="POST",
                body=bad_body,
                headers={"Content-Type": "application/json"},
            )
            assert 400 <= status < 500, (
                f"{product} POST /api/run with {bad_body!r} returned HTTP {status} "
                f"(expected 4xx): {raw!r}"
            )
            err_json = json.loads(raw.decode("utf-8"))
            assert isinstance(err_json, dict) and len(err_json) > 0, (
                f"{product} 4xx response must be a non-empty JSON object, got {err_json!r}"
            )

        h_status, health = http_get_json(f"{base_url}/api/health")
        assert h_status == 200
        assert health.get("status") == "ok"


@pytest.mark.parametrize("product", PRODUCT_NAMES)
def test_product_zero_external_runtime_imports(product: str) -> None:
    """AST-scan products/<product>/src/ to enforce Python stdlib + wrapped packages only."""
    src_dir = REPO_ROOT / "products" / product / "src"
    assert src_dir.is_dir(), f"Missing product src directory: {src_dir}"

    allowed_roots: set[str] = (
        set(sys.stdlib_module_names)
        | {"__future__", product}
        | {slug.replace("-", "_") for slug in PRODUCTS_SPEC[product]}
    )

    py_files = sorted(src_dir.rglob("*.py"))
    assert py_files, f"No Python source files found under {src_dir}"

    violations: list[str] = []
    for py_file in py_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root not in allowed_roots:
                        violations.append(
                            f"{py_file.relative_to(REPO_ROOT)}:{node.lineno} imports '{alias.name}'"
                        )
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    root = node.module.split(".")[0]
                    if root not in allowed_roots:
                        violations.append(
                            f"{py_file.relative_to(REPO_ROOT)}:{node.lineno} imports from '{node.module}'"
                        )

    assert not violations, (
        f"External runtime imports detected in {product}:\n" + "\n".join(violations)
    )


@pytest.mark.parametrize("product", PRODUCT_NAMES)
def test_product_ui_zero_cdn_zero_cliches_and_theme_tokens(product: str) -> None:
    """Verify standalone product UI has zero CDN URLs, zero banned clichés, and light/dark CSS tokens."""
    with product_server_url(product) as base_url:
        status, _headers, raw = http_request(f"{base_url}/")
        assert status == 200
        html_text = raw.decode("utf-8")

    parser = VisibleTextAndAssetsParser()
    parser.feed(html_text)

    external_assets = find_external_urls(parser.all_asset_urls)
    assert not external_assets, (
        f"{product} UI contains forbidden external CDN asset URLs: {external_assets}"
    )

    ui_cliches = find_banned_cliches(parser.visible_text)
    assert not ui_cliches, (
        f"{product} UI visible text contains banned clichés: {ui_cliches}"
    )

    readme_path = REPO_ROOT / "products" / product / "README.md"
    assert readme_path.is_file(), f"Missing README: {readme_path}"
    readme_cliches = find_banned_cliches(readme_path.read_text(encoding="utf-8"))
    assert not readme_cliches, (
        f"{product}/README.md contains banned clichés: {readme_cliches}"
    )

    for token in REQUIRED_CSS_TOKENS:
        assert token in html_text, (
            f"{product} UI must define/use CSS token '{token}'"
        )
    assert "prefers-color-scheme" in html_text, (
        f"{product} UI must support automatic prefers-color-scheme dark mode"
    )
    assert "data-theme" in html_text, (
        f"{product} UI must support explicit data-theme light/dark attribute"
    )


def test_workbench_server_invalid_product_and_malformed_json() -> None:
    """Verify workbench_server returns 404 JSON for unknown products and 4xx JSON for malformed JSON."""
    with workbench_server_url() as base_url:
        status_404, _headers, raw_404 = http_request(
            f"{base_url}/api/products/nonexistent-product/run",
            method="POST",
            body=b"{}",
            headers={"Content-Type": "application/json"},
        )
        assert status_404 == 404, (
            f"Expected 404 for unknown product, got {status_404}: {raw_404!r}"
        )
        err_404 = json.loads(raw_404.decode("utf-8"))
        assert isinstance(err_404, dict) and len(err_404) > 0

        status_4xx, _headers, raw_4xx = http_request(
            f"{base_url}/api/products/gatekeeper/run",
            method="POST",
            body=b"{not-json",
            headers={"Content-Type": "application/json"},
        )
        assert 400 <= status_4xx < 500, (
            f"Expected 4xx for malformed JSON, got {status_4xx}: {raw_4xx!r}"
        )
        err_4xx = json.loads(raw_4xx.decode("utf-8"))
        assert isinstance(err_4xx, dict) and len(err_4xx) > 0


def test_site_products_html_guardrails() -> None:
    """Verify site/products.html obeys zero-CDN, zero-cliché, and kit/tokens.css theming guardrails."""
    products_html = REPO_ROOT / "site" / "products.html"
    tokens_css = REPO_ROOT / "site" / "kit" / "tokens.css"
    assert products_html.is_file(), f"Missing {products_html}"
    assert tokens_css.is_file(), f"Missing {tokens_css}"

    html_text = products_html.read_text(encoding="utf-8")
    parser = VisibleTextAndAssetsParser()
    parser.feed(html_text)

    external_assets = find_external_urls(parser.all_asset_urls)
    assert not external_assets, (
        f"site/products.html contains external CDN asset URLs: {external_assets}"
    )

    cliches = find_banned_cliches(parser.visible_text)
    assert not cliches, (
        f"site/products.html visible text contains banned clichés: {cliches}"
    )

    assert any("kit/tokens.css" in href for href in parser.link_hrefs), (
        f"site/products.html must link kit/tokens.css; found links: {parser.link_hrefs}"
    )

    tokens_text = tokens_css.read_text(encoding="utf-8")
    for token in REQUIRED_CSS_TOKENS:
        assert token in tokens_text, f"site/kit/tokens.css missing token '{token}'"
    assert "prefers-color-scheme" in tokens_text
    assert 'data-theme="dark"' in tokens_text
