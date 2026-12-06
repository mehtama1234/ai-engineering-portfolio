"""Tier 4 — Real-World End-to-End Application Scenarios."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from tests.e2e_products.conftest import (
    PRODUCT_NAMES,
    PRODUCTS_SPEC,
    assert_stages_cover_packages,
    http_get_json,
    http_post_json,
    http_request,
    product_server_url,
    workbench_server_url,
)


def _scenario_to_run_payload(scenario: Any) -> dict[str, Any]:
    """Convert a scenario entry from GET /api/scenarios into a POST /api/run payload."""
    if not isinstance(scenario, dict):
        return {}
    scenario_id = scenario.get("id") or scenario.get("scenario_id")
    nested = scenario.get("payload")
    if isinstance(nested, dict):
        payload = copy.deepcopy(nested)
        if scenario_id and "scenario_id" not in payload:
            payload["scenario_id"] = scenario_id
        return payload
    payload = copy.deepcopy(scenario)
    if scenario_id and "scenario_id" not in payload:
        payload["scenario_id"] = scenario_id
    return payload


def _perturb_value(value: Any, *, key: str = "") -> Any:
    """Return a genuinely perturbed copy of a payload value for sensitivity testing."""
    if key in ("id", "scenario_id", "name", "title", "description"):
        return value
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return max(1, value * 2 + 3) if value >= 0 else value - 5
    if isinstance(value, float):
        if 0.0 < value < 1.0:
            return round(1.0 - value, 4) if abs(value - 0.5) > 0.05 else round(value * 0.5, 4)
        return round(value * 1.75 + 1.25, 4)
    if isinstance(value, str):
        return f"{value} [perturbed-e2e-input]"
    if isinstance(value, list):
        return [_perturb_value(item) for item in value]
    if isinstance(value, dict):
        return {k: _perturb_value(v, key=str(k)) for k, v in value.items()}
    return value


@pytest.mark.parametrize("product", PRODUCT_NAMES)
def test_product_dynamic_input_sensitivity_journey(product: str) -> None:
    """Verify every product executes real, input-sensitive multi-stage computation across distinct inputs."""
    expected_pkgs = PRODUCTS_SPEC[product]

    with product_server_url(product) as base_url:
        s_status, scenarios_resp = http_get_json(f"{base_url}/api/scenarios")
        assert s_status == 200
        scenarios = scenarios_resp.get("scenarios", [])
        assert isinstance(scenarios, list) and len(scenarios) >= 1

        payload_a = _scenario_to_run_payload(scenarios[0])
        if len(scenarios) >= 2:
            payload_b = _scenario_to_run_payload(scenarios[1])
        else:
            payload_b = _perturb_value(payload_a)
            payload_b.pop("scenario_id", None)

        status_a, resp_a = http_post_json(f"{base_url}/api/run", payload_a)
        assert status_a == 200, f"{product} run A failed ({status_a}): {resp_a!r}"
        assert resp_a.get("product") == product
        assert set(resp_a.get("wrapped_packages", [])) == set(expected_pkgs)
        assert_stages_cover_packages(resp_a.get("stages"), expected_pkgs)
        assert isinstance(resp_a.get("summary"), dict) and len(resp_a["summary"]) > 0

        status_b, resp_b = http_post_json(f"{base_url}/api/run", payload_b)
        assert status_b == 200, f"{product} run B failed ({status_b}): {resp_b!r}"
        assert resp_b.get("product") == product
        assert set(resp_b.get("wrapped_packages", [])) == set(expected_pkgs)
        assert_stages_cover_packages(resp_b.get("stages"), expected_pkgs)
        assert isinstance(resp_b.get("summary"), dict) and len(resp_b["summary"]) > 0

        out_a = (resp_a.get("stages"), resp_a.get("summary"))
        out_b = (resp_b.get("stages"), resp_b.get("summary"))
        assert out_a != out_b, (
            f"{product} returned identical stages/summary for two distinct inputs; "
            "expected genuine input-sensitive computation"
        )


def test_workbench_hub_to_product_end_to_end_journey() -> None:
    """Simulate a user visiting products.html on workbench_server, discovering all 9 products, and running each."""
    with workbench_server_url() as base_url:
        page_status, page_headers, page_raw = http_request(f"{base_url}/products.html")
        assert page_status == 200
        content_type = {k.lower(): v for k, v in page_headers.items()}.get("content-type", "")
        assert "text/html" in content_type.lower()
        assert len(page_raw.decode("utf-8").strip()) > 500

        rm_status, runtime_mode = http_get_json(f"{base_url}/runtime-mode.json")
        assert rm_status == 200
        assert runtime_mode.get("mode") == "live_python_backend"

        list_status, products_listing = http_get_json(f"{base_url}/api/products")
        assert list_status == 200
        listing_blob = json.dumps(products_listing)
        for product in PRODUCT_NAMES:
            assert product in listing_blob, (
                f"Workbench /api/products did not list '{product}'"
            )

        for product in PRODUCT_NAMES:
            expected_pkgs = PRODUCTS_SPEC[product]
            run_status, run_resp = http_post_json(
                f"{base_url}/api/products/{product}/run", {}
            )
            assert run_status == 200, (
                f"Workbench live run for '{product}' failed ({run_status}): {run_resp!r}"
            )
            assert run_resp.get("product") == product
            assert set(run_resp.get("wrapped_packages", [])) == set(expected_pkgs)
            assert_stages_cover_packages(run_resp.get("stages"), expected_pkgs)
            assert isinstance(run_resp.get("summary"), dict) and len(run_resp["summary"]) > 0
