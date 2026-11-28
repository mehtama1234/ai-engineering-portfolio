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


def test_draft2020_12_compatibility_checker_and_edge_cases() -> None:
    from tool_contract_lint import (
        DRAFT2020_12_METASCHEMA,
        check_draft2020_12_compatibility,
    )

    # Compliant Draft-2020-12 contract with $defs, $ref, prefixItems, dependentRequired
    modern = _valid_contract("modern_tool")
    modern["parameters"]["$schema"] = DRAFT2020_12_METASCHEMA
    modern["parameters"]["$defs"] = {
        "coord": {"type": "number", "minimum": -180, "maximum": 180},
    }
    modern["parameters"]["properties"]["bbox"] = {
        "type": "array",
        "prefixItems": [{"$ref": "#/$defs/coord"}, {"$ref": "#/$defs/coord"}],
        "items": False,
    }
    modern["parameters"]["dependentRequired"] = {"units": ["city"]}
    ok_report = check_draft2020_12_compatibility(modern, require_meta_schema=True, strict_warnings=True)
    assert ok_report.compatible is True
    assert ok_report.error_count == 0
    assert ok_report.detected_meta_schema == DRAFT2020_12_METASCHEMA

    # Adversarial legacy Draft-04/07 schema with deprecated keywords and broken $ref
    legacy = {
        "name": "legacy_tool",
        "parameters": {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "id": "legacy-root",
            "type": "object",
            "definitions": {"x": {"type": "string"}},
            "dependencies": {"a": ["b"]},
            "properties": {
                "tuple_field": {
                    "type": "array",
                    "items": [{"type": "string"}, {"type": "integer"}],
                    "additionalItems": False,
                },
                "score": {
                    "type": "number",
                    "minimum": 0,
                    "exclusiveMinimum": True,
                },
                "broken_ref": {
                    "$ref": "#/$defs/does_not_exist",
                },
            },
        },
    }
    bad_report = check_draft2020_12_compatibility(legacy)
    codes = {f.code for f in bad_report.findings}
    assert bad_report.compatible is False
    assert {"DS201", "DS202", "DS203", "DS204", "DS205", "DS206", "DS207", "DS208"}.issubset(codes)


def test_v1_to_v2_breaking_change_diff_detector() -> None:
    import copy

    from tool_contract_lint import diff_contract_batches, diff_tool_contracts

    v1 = _valid_contract("fetch_weather")
    v2_safe = copy.deepcopy(v1)
    # Non-breaking relaxations: wider maxLength, integer -> number, new optional param, new enum value
    v2_safe["parameters"]["properties"]["city"]["maxLength"] = 250
    v2_safe["parameters"]["properties"]["days"]["type"] = "number"
    v2_safe["parameters"]["properties"]["units"]["enum"].append("kelvin")
    v2_safe["parameters"]["properties"]["include_hourly"] = {
        "type": "boolean",
        "description": "Include hourly breakdown.",
        "default": False,
    }
    safe_diff = diff_tool_contracts(v1, v2_safe)
    assert safe_diff.compatible is True
    assert safe_diff.breaking_count == 0
    assert safe_diff.non_breaking_count >= 4

    # Breaking changes: remove property, add required field, tighten max, drop enum value, add side effect
    v2_breaking = copy.deepcopy(v1)
    del v2_breaking["parameters"]["properties"]["units"]
    v2_breaking["parameters"]["required"].append("days")
    v2_breaking["parameters"]["properties"]["days"]["maximum"] = 7
    v2_breaking["parameters"]["properties"]["days"]["default"] = 5
    v2_breaking["side_effects"]["categories"].append("write")
    v2_breaking["side_effects"]["idempotent"] = False
    brk_diff = diff_tool_contracts(v1, v2_breaking)
    brk_codes = {c.code for c in brk_diff.changes if c.breaking}
    assert brk_diff.compatible is False
    assert {"BRK002", "BRK003", "BRK004", "BRK007", "BRK011"}.issubset(brk_codes)

    # Batch diff catches removed tool as breaking and added tool as non-breaking
    batch = diff_contract_batches(
        [_valid_contract("tool_a"), _valid_contract("tool_removed")],
        [_valid_contract("tool_a"), _valid_contract("tool_added")],
    )
    assert batch.removed_tools == ("tool_removed",)
    assert batch.added_tools == ("tool_added",)
    assert batch.compatible is False
    assert batch.breaking_count == 1


def test_adversarial_fuzz_payload_generator_determinism() -> None:
    from tool_contract_lint import generate_fuzz_payloads

    contract = _valid_contract("fetch_weather")
    suite_a = generate_fuzz_payloads(contract, max_cases=32, seed=7)
    suite_b = generate_fuzz_payloads(contract, max_cases=32, seed=7)

    assert suite_a.to_dict() == suite_b.to_dict()
    assert suite_a.total_cases > 8
    categories = {c.category for c in suite_a.cases}
    assert {
        "valid_baseline",
        "missing_required",
        "unexpected_property",
        "type_confusion",
        "null_injection",
        "numeric_boundary",
        "string_overflow",
        "enum_violation",
        "injection_probe",
    }.issubset(categories)

    # Verify baseline satisfies required field
    baseline = next(c for c in suite_a.cases if c.category == "valid_baseline")
    assert baseline.expected_valid is True
    assert "city" in baseline.payload


def test_cli_bench_flag_emits_fast_json_receipt(capsys: Any) -> None:
    exit_code = main(["--bench", "--bench-tools", "60"])
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["num_tools"] == 60
    assert payload["lint_passed_tools"] == 60
    assert payload["draft2020_compatible_tools"] == 60
    assert payload["breaking_changes_detected"] > 0
    assert payload["total_fuzz_cases"] > 0
    assert payload["total_ms"] < 200.0
    assert payload["tools_per_sec"] > 0.0
