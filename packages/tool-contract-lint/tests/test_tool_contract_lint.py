"""Tests for tool_contract_lint."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tool_contract_lint import (
    LintConfig,
    __version__,
    lint_contract,
    lint_contracts,
    load_contracts_from_json,
)
from tool_contract_lint.cli import main


def _valid_contract(name: str = "fetch_weather") -> dict[str, Any]:
    return {
        "name": name,
        "description": "Fetch current weather conditions for a city.",
        "side_effects": {"categories": ["network"], "idempotent": True},
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "required": ["city"],
            "properties": {
                "city": {
                    "type": "string",
                    "description": "City name to look up.",
                    "minLength": 1,
                    "maxLength": 100,
                },
                "days": {
                    "type": "integer",
                    "description": "Forecast horizon in days.",
                    "minimum": 1,
                    "maximum": 14,
                    "default": 3,
                },
                "units": {
                    "type": "string",
                    "description": "Temperature unit.",
                    "enum": ["metric", "imperial"],
                    "default": "metric",
                },
            },
        },
    }


def test_valid_contract_passes_cleanly() -> None:
    report = lint_contract(_valid_contract())
    assert __version__ == "0.1.0"
    assert report.passed is True
    assert report.error_count == 0
    assert report.warning_count == 0
    assert report.findings == ()
    assert report.checked_fields == 3


def test_required_field_mismatch_and_invalid_bounds() -> None:
    contract = _valid_contract("update_quota")
    contract["parameters"]["required"] = ["city", "nonexistent_param"]
    contract["parameters"]["properties"]["days"]["minimum"] = 20
    contract["parameters"]["properties"]["days"]["maximum"] = 5
    contract["parameters"]["properties"]["city"]["minLength"] = 50
    contract["parameters"]["properties"]["city"]["maxLength"] = 10

    report = lint_contract(contract)
    codes = {f.code for f in report.findings}
    assert report.passed is False
    assert "TCL006" in codes  # required property missing from properties
    assert "TCL023" in codes  # contradictory numeric bounds
    assert "TCL025" in codes  # contradictory string bounds
    assert "TCL030" in codes  # default violates numeric bounds


def test_side_effect_validation_rules() -> None:
    # Missing side_effects
    no_se = _valid_contract("no_side_effects")
    del no_se["side_effects"]
    report_missing = lint_contract(no_se)
    assert any(f.code == "TCL010" for f in report_missing.findings)

    # Contradictory + unknown side_effects
    bad_se = _valid_contract("bad_side_effects")
    bad_se["side_effects"] = ["none", "write", "teleport"]
    report_bad = lint_contract(bad_se)
    codes = {f.code for f in report_bad.findings}
    assert "TCL012" in codes  # unknown category
    assert "TCL013" in codes  # none combined with write
    assert "TCL014" in codes  # high-risk write without requires_confirmation=true

    # High-risk with confirmation passes cleanly
    safe_write = _valid_contract("safe_write")
    safe_write["side_effects"] = {
        "categories": ["write"],
        "idempotent": False,
        "requires_confirmation": True,
    }
    report_safe = lint_contract(safe_write)
    assert report_safe.passed is True
    assert report_safe.warning_count == 0


def test_nested_array_depth_and_unbounded_warnings() -> None:
    contract = _valid_contract("batch_ingest")
    contract["parameters"]["properties"]["tags"] = {
        "type": "array",
        "description": "List of tags.",
        "items": {"type": "string", "description": "Single tag."},
    }
    report = lint_contract(contract, config=LintConfig(strict_warnings=True))
    codes = {f.code for f in report.findings}
    assert report.passed is False
    assert "TCL028" in codes  # array missing maxItems
    assert "TCL026" in codes  # string item missing maxLength

    # Excessive nesting depth triggers TCL020
    deep = _valid_contract("deep_tool")
    deep["parameters"]["properties"]["nested"] = {
        "type": "object",
        "description": "Level 2",
        "additionalProperties": False,
        "properties": {
            "inner": {
                "type": "string",
                "description": "Level 3",
                "maxLength": 10,
            }
        },
    }
    depth_report = lint_contract(deep, config=LintConfig(max_nesting_depth=2))
    assert any(f.code == "TCL020" for f in depth_report.findings)


def test_batch_duplicate_detection_and_loader() -> None:
    bundle = json.dumps({"tools": [_valid_contract("dup_tool"), _valid_contract("dup_tool")]})
    contracts = load_contracts_from_json(bundle)
    batch = lint_contracts(contracts)
    assert batch.total_tools == 2
    assert batch.duplicate_names == ("dup_tool",)
    assert batch.passed is False


def test_cli_demo_and_file_execution(tmp_path: Path, capsys: Any) -> None:
    exit_code = main(["--demo"])
    assert exit_code == 0
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert payload["total_tools"] == 2
    assert payload["passed_tools"] == 1
    assert payload["failed_tools"] == 1

    contract_file = tmp_path / "valid.json"
    contract_file.write_text(json.dumps(_valid_contract()), encoding="utf-8")
    assert main([str(contract_file)]) == 0
    file_payload = json.loads(capsys.readouterr().out)
    assert file_payload["passed"] is True
