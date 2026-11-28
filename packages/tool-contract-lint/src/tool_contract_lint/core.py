"""Core static validation engine for JSON tool contracts."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from typing import Any, Sequence

TOOL_NAME_RE = re.compile(r"^[a-z][a-z0-9_.-]{1,63}$")

ALLOWED_JSON_TYPES: frozenset[str] = frozenset(
    {"string", "integer", "number", "boolean", "array", "object", "null"}
)

DEFAULT_SIDE_EFFECTS: tuple[str, ...] = (
    "none",
    "read",
    "write",
    "network",
    "filesystem",
    "exec",
    "external_api",
)

HIGH_RISK_SIDE_EFFECTS: frozenset[str] = frozenset(
    {"write", "filesystem", "exec", "external_api"}
)


@dataclass(frozen=True)
class LintFinding:
    """Single lint diagnostic produced during contract validation."""

    code: str
    severity: str
    path: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "severity": self.severity,
            "path": self.path,
            "message": self.message,
        }


@dataclass(frozen=True)
class LintConfig:
    """Configurable rule thresholds for tool contract linting."""

    require_description: bool = True
    require_side_effects: bool = True
    require_numeric_bounds: bool = True
    require_string_max_length: bool = True
    require_array_max_items: bool = True
    require_additional_properties_false: bool = True
    min_description_length: int = 10
    max_nesting_depth: int = 6
    allowed_side_effects: tuple[str, ...] = DEFAULT_SIDE_EFFECTS
    strict_warnings: bool = False


@dataclass(frozen=True)
class LintReport:
    """Validation outcome for a single tool contract."""

    tool_name: str
    passed: bool
    error_count: int
    warning_count: int
    checked_fields: int
    findings: tuple[LintFinding, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "passed": self.passed,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "checked_fields": self.checked_fields,
            "findings": [f.to_dict() for f in self.findings],
        }


@dataclass(frozen=True)
class BatchReport:
    """Aggregated validation outcome across multiple tool contracts."""

    total_tools: int
    passed_tools: int
    failed_tools: int
    duplicate_names: tuple[str, ...]
    passed: bool
    reports: tuple[LintReport, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_tools": self.total_tools,
            "passed_tools": self.passed_tools,
            "failed_tools": self.failed_tools,
            "duplicate_names": list(self.duplicate_names),
            "passed": self.passed,
            "reports": [r.to_dict() for r in self.reports],
        }


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _matches_json_type(value: Any, json_type: str) -> bool:
    if json_type == "string":
        return isinstance(value, str)
    if json_type == "integer":
        return _is_int(value)
    if json_type == "number":
        return _is_number(value)
    if json_type == "boolean":
        return isinstance(value, bool)
    if json_type == "array":
        return isinstance(value, list)
    if json_type == "object":
        return isinstance(value, dict)
    if json_type == "null":
        return value is None
    return False


class _ContractValidator:
    """Stateful single-contract validator collecting findings deterministically."""

    def __init__(self, config: LintConfig) -> None:
        self.config = config
        self.findings: list[LintFinding] = []
        self.checked_fields: int = 0

    def add(self, code: str, severity: str, path: str, message: str) -> None:
        self.findings.append(LintFinding(code=code, severity=severity, path=path, message=message))

    def validate(self, contract: Any) -> LintReport:
        if not isinstance(contract, dict):
            self.add("TCL001", "error", "$", "Tool contract must be a JSON object.")
            return self._build_report("<invalid>")

        raw_name = contract.get("name")
        tool_name = raw_name if isinstance(raw_name, str) and raw_name.strip() else "<unnamed>"

        self._validate_identity(contract)
        self._validate_side_effects(contract)
        self._validate_parameters(contract)

        return self._build_report(tool_name)

    def _build_report(self, tool_name: str) -> LintReport:
        ordered = tuple(sorted(self.findings, key=lambda f: (f.path, f.code, f.message)))
        error_count = sum(1 for f in ordered if f.severity == "error")
        warning_count = sum(1 for f in ordered if f.severity == "warning")
        passed = error_count == 0 and (not self.config.strict_warnings or warning_count == 0)
        return LintReport(
            tool_name=tool_name,
            passed=passed,
            error_count=error_count,
            warning_count=warning_count,
            checked_fields=self.checked_fields,
            findings=ordered,
        )

    def _validate_identity(self, contract: dict[str, Any]) -> None:
        name = contract.get("name")
        if not isinstance(name, str) or not TOOL_NAME_RE.match(name):
            self.add(
                "TCL002",
                "error",
                "$.name",
                "Tool name must be a lowercase identifier matching ^[a-z][a-z0-9_.-]{1,63}$.",
            )

        desc = contract.get("description")
        if not isinstance(desc, str) or len(desc.strip()) < self.config.min_description_length:
            severity = "error" if self.config.require_description else "warning"
            self.add(
                "TCL003",
                severity,
                "$.description",
                f"Tool description must be a string with at least {self.config.min_description_length} non-whitespace characters.",
            )

    def _validate_side_effects(self, contract: dict[str, Any]) -> None:
        if "side_effects" not in contract:
            if self.config.require_side_effects:
                self.add(
                    "TCL010",
                    "error",
                    "$.side_effects",
                    "Tool contract must declare a 'side_effects' field.",
                )
            return

        raw = contract["side_effects"]
        allowed = set(self.config.allowed_side_effects)
        requires_confirmation: bool | None = None

        if isinstance(raw, list):
            categories = raw
        elif isinstance(raw, dict):
            categories = raw.get("categories")
            if "idempotent" in raw and not isinstance(raw["idempotent"], bool):
                self.add(
                    "TCL011",
                    "error",
                    "$.side_effects.idempotent",
                    "'idempotent' must be a boolean.",
                )
            if "requires_confirmation" in raw:
                if not isinstance(raw["requires_confirmation"], bool):
                    self.add(
                        "TCL011",
                        "error",
                        "$.side_effects.requires_confirmation",
                        "'requires_confirmation' must be a boolean.",
                    )
                else:
                    requires_confirmation = raw["requires_confirmation"]
        else:
            self.add(
                "TCL011",
                "error",
                "$.side_effects",
                "'side_effects' must be a non-empty list of category strings or an object with 'categories'.",
            )
            return

        if not isinstance(categories, list) or len(categories) == 0:
            self.add(
                "TCL011",
                "error",
                "$.side_effects",
                "'side_effects' categories must be a non-empty list of strings.",
            )
            return

        seen: set[str] = set()
        valid_categories: list[str] = []
        for idx, item in enumerate(categories):
            if not isinstance(item, str) or not item.strip():
                self.add(
                    "TCL011",
                    "error",
                    f"$.side_effects[{idx}]",
                    "Side-effect category must be a non-empty string.",
                )
                continue
            if item not in allowed:
                self.add(
                    "TCL012",
                    "error",
                    f"$.side_effects[{idx}]",
                    f"Unknown side-effect category '{item}'. Allowed: {', '.join(self.config.allowed_side_effects)}.",
                )
                continue
            if item in seen:
                self.add(
                    "TCL013",
                    "error",
                    f"$.side_effects[{idx}]",
                    f"Duplicate side-effect category '{item}'.",
                )
                continue
            seen.add(item)
            valid_categories.append(item)

        if "none" in seen and len(seen) > 1:
            self.add(
                "TCL013",
                "error",
                "$.side_effects",
                "Contradictory side-effect declaration: 'none' cannot be combined with other categories.",
            )

        high_risk = sorted(seen & HIGH_RISK_SIDE_EFFECTS)
        if high_risk and requires_confirmation is not True:
            self.add(
                "TCL014",
                "warning",
                "$.side_effects",
                f"High-risk side effects ({', '.join(high_risk)}) declared without requires_confirmation=true.",
            )

    def _validate_parameters(self, contract: dict[str, Any]) -> None:
        params = contract.get("parameters")
        if not isinstance(params, dict):
            self.add(
                "TCL004",
                "error",
                "$.parameters",
                "Tool contract must define a 'parameters' JSON Schema object.",
            )
            return

        if params.get("type") != "object":
            self.add(
                "TCL004",
                "error",
                "$.parameters.type",
                "Top-level 'parameters.type' must be 'object'.",
            )
            return

        self._validate_object_schema(params, "$.parameters", depth=1)

    def _validate_schema(self, schema: Any, path: str, depth: int) -> None:
        self.checked_fields += 1

        if depth > self.config.max_nesting_depth:
            self.add(
                "TCL020",
                "error",
                path,
                f"Schema nesting depth exceeds maximum of {self.config.max_nesting_depth}.",
            )
            return

        if not isinstance(schema, dict):
            self.add("TCL021", "error", path, "Schema node must be a JSON object.")
            return

        raw_type = schema.get("type")
        types = self._extract_types(raw_type, path)
        if not types:
            return

        if depth > 1:
            desc = schema.get("description")
            if not isinstance(desc, str) or not desc.strip():
                self.add("TCL022", "warning", f"{path}.description", "Parameter is missing a description.")

        has_enum = "enum" in schema
        if has_enum:
            self._validate_enum(schema["enum"], types, f"{path}.enum")

        if "integer" in types or "number" in types:
            self._validate_numeric_bounds(schema, path, has_enum=has_enum)
        if "string" in types:
            self._validate_string_bounds(schema, path, has_enum=has_enum)
        if "array" in types:
            self._validate_array_schema(schema, path, depth)
        if "object" in types:
            self._validate_object_schema(schema, path, depth)

        if "default" in schema:
            self._validate_default(schema, types, f"{path}.default")

    def _extract_types(self, raw_type: Any, path: str) -> list[str]:
        if isinstance(raw_type, str):
            if raw_type not in ALLOWED_JSON_TYPES:
                self.add("TCL021", "error", f"{path}.type", f"Unsupported JSON Schema type '{raw_type}'.")
                return []
            return [raw_type]
        if isinstance(raw_type, list) and len(raw_type) > 0:
            valid: list[str] = []
            for item in raw_type:
                if not isinstance(item, str) or item not in ALLOWED_JSON_TYPES:
                    self.add(
                        "TCL021",
                        "error",
                        f"{path}.type",
                        f"Unsupported JSON Schema type '{item}' in type union.",
                    )
                    return []
                if item not in valid:
                    valid.append(item)
            return valid

        self.add("TCL021", "error", f"{path}.type", "Schema node must declare a valid 'type'.")
        return []

    def _validate_object_schema(self, schema: dict[str, Any], path: str, depth: int) -> None:
        properties = schema.get("properties")
        if properties is None:
            self.add("TCL005", "error", f"{path}.properties", "Object schema must define 'properties'.")
            return
        if not isinstance(properties, dict):
            self.add("TCL005", "error", f"{path}.properties", "'properties' must be a JSON object.")
            return

        if self.config.require_additional_properties_false and schema.get("additionalProperties") is not False:
            self.add(
                "TCL007",
                "warning",
                f"{path}.additionalProperties",
                "Object schema should set 'additionalProperties': false to reject unexpected inputs.",
            )

        required = schema.get("required")
        if required is not None:
            if not isinstance(required, list):
                self.add("TCL006", "error", f"{path}.required", "'required' must be a list of property names.")
            else:
                seen_req: set[str] = set()
                for idx, field_name in enumerate(required):
                    if not isinstance(field_name, str) or not field_name:
                        self.add(
                            "TCL006",
                            "error",
                            f"{path}.required[{idx}]",
                            "Entries in 'required' must be non-empty strings.",
                        )
                        continue
                    if field_name in seen_req:
                        self.add(
                            "TCL006",
                            "error",
                            f"{path}.required[{idx}]",
                            f"Duplicate required property '{field_name}'.",
                        )
                        continue
                    seen_req.add(field_name)
                    if field_name not in properties:
                        self.add(
                            "TCL006",
                            "error",
                            f"{path}.required[{idx}]",
                            f"Required property '{field_name}' is not defined in 'properties'.",
                        )

        for prop_name, prop_schema in properties.items():
            self._validate_schema(prop_schema, f"{path}.properties.{prop_name}", depth + 1)

    def _validate_numeric_bounds(self, schema: dict[str, Any], path: str, *, has_enum: bool) -> None:
        minimum = schema.get("minimum")
        maximum = schema.get("maximum")
        exc_min = schema.get("exclusiveMinimum")
        exc_max = schema.get("exclusiveMaximum")
        multiple_of = schema.get("multipleOf")

        for key, val in (
            ("minimum", minimum),
            ("maximum", maximum),
            ("exclusiveMinimum", exc_min),
            ("exclusiveMaximum", exc_max),
            ("multipleOf", multiple_of),
        ):
            if val is not None and not _is_number(val):
                self.add("TCL023", "error", f"{path}.{key}", f"'{key}' must be a finite number.")

        if _is_number(multiple_of) and multiple_of <= 0:
            self.add("TCL023", "error", f"{path}.multipleOf", "'multipleOf' must be strictly greater than 0.")

        lower_val = None
        lower_strict = False
        if _is_number(minimum) and _is_number(exc_min):
            if exc_min >= minimum:
                lower_val, lower_strict = exc_min, True
            else:
                lower_val, lower_strict = minimum, False
        elif _is_number(minimum):
            lower_val, lower_strict = minimum, False
        elif _is_number(exc_min):
            lower_val, lower_strict = exc_min, True

        upper_val = None
        upper_strict = False
        if _is_number(maximum) and _is_number(exc_max):
            if exc_max <= maximum:
                upper_val, upper_strict = exc_max, True
            else:
                upper_val, upper_strict = maximum, False
        elif _is_number(maximum):
            upper_val, upper_strict = maximum, False
        elif _is_number(exc_max):
            upper_val, upper_strict = exc_max, True

        if lower_val is not None and upper_val is not None:
            if lower_val > upper_val or (lower_val == upper_val and (lower_strict or upper_strict)):
                self.add(
                    "TCL023",
                    "error",
                    path,
                    f"Contradictory numeric bounds: lower bound ({lower_val}) exceeds upper bound ({upper_val}).",
                )

        if self.config.require_numeric_bounds and not has_enum:
            if lower_val is None or upper_val is None:
                self.add(
                    "TCL024",
                    "warning",
                    path,
                    "Numeric parameter should specify both lower and upper bounds (minimum/maximum).",
                )

    def _validate_string_bounds(self, schema: dict[str, Any], path: str, *, has_enum: bool) -> None:
        min_len = schema.get("minLength")
        max_len = schema.get("maxLength")

        if min_len is not None and (not _is_int(min_len) or min_len < 0):
            self.add("TCL025", "error", f"{path}.minLength", "'minLength' must be a non-negative integer.")
        if max_len is not None and (not _is_int(max_len) or max_len < 0):
            self.add("TCL025", "error", f"{path}.maxLength", "'maxLength' must be a non-negative integer.")

        if _is_int(min_len) and _is_int(max_len) and min_len >= 0 and max_len >= 0 and min_len > max_len:
            self.add(
                "TCL025",
                "error",
                path,
                f"Contradictory string bounds: minLength ({min_len}) > maxLength ({max_len}).",
            )

        pattern = schema.get("pattern")
        if pattern is not None:
            if not isinstance(pattern, str):
                self.add("TCL025", "error", f"{path}.pattern", "'pattern' must be a regex string.")
            else:
                try:
                    re.compile(pattern)
                except re.error as exc:
                    self.add("TCL025", "error", f"{path}.pattern", f"Invalid regex pattern: {exc}.")

        if self.config.require_string_max_length and not has_enum and max_len is None:
            self.add(
                "TCL026",
                "warning",
                path,
                "String parameter should declare 'maxLength' to bound input size.",
            )

    def _validate_array_schema(self, schema: dict[str, Any], path: str, depth: int) -> None:
        min_items = schema.get("minItems")
        max_items = schema.get("maxItems")

        if min_items is not None and (not _is_int(min_items) or min_items < 0):
            self.add("TCL027", "error", f"{path}.minItems", "'minItems' must be a non-negative integer.")
        if max_items is not None and (not _is_int(max_items) or max_items < 0):
            self.add("TCL027", "error", f"{path}.maxItems", "'maxItems' must be a non-negative integer.")

        if _is_int(min_items) and _is_int(max_items) and min_items >= 0 and max_items >= 0 and min_items > max_items:
            self.add(
                "TCL027",
                "error",
                path,
                f"Contradictory array bounds: minItems ({min_items}) > maxItems ({max_items}).",
            )

        if self.config.require_array_max_items and max_items is None:
            self.add(
                "TCL028",
                "warning",
                path,
                "Array parameter should declare 'maxItems' to bound payload size.",
            )

        if "items" not in schema:
            self.add("TCL027", "error", f"{path}.items", "Array schema must define an 'items' schema.")
        else:
            self._validate_schema(schema["items"], f"{path}.items", depth + 1)

    def _validate_enum(self, enum_values: Any, types: list[str], path: str) -> None:
        if not isinstance(enum_values, list) or len(enum_values) == 0:
            self.add("TCL029", "error", path, "'enum' must be a non-empty list.")
            return

        seen_serialized: set[str] = set()
        for idx, value in enumerate(enum_values):
            if not any(_matches_json_type(value, t) for t in types):
                self.add(
                    "TCL029",
                    "error",
                    f"{path}[{idx}]",
                    f"Enum value {value!r} does not match declared type(s) {types}.",
                )
            key = json.dumps(value, sort_keys=True)
            if key in seen_serialized:
                self.add("TCL029", "error", f"{path}[{idx}]", f"Duplicate enum value {value!r}.")
            seen_serialized.add(key)

    def _validate_default(self, schema: dict[str, Any], types: list[str], path: str) -> None:
        default_val = schema["default"]
        if not any(_matches_json_type(default_val, t) for t in types):
            self.add(
                "TCL030",
                "error",
                path,
                f"Default value {default_val!r} does not match declared type(s) {types}.",
            )
            return

        if "enum" in schema and isinstance(schema["enum"], list) and default_val not in schema["enum"]:
            self.add("TCL030", "error", path, f"Default value {default_val!r} is not in 'enum'.")

        if isinstance(default_val, str):
            min_len = schema.get("minLength")
            max_len = schema.get("maxLength")
            if _is_int(min_len) and len(default_val) < min_len:
                self.add("TCL030", "error", path, f"Default string length {len(default_val)} < minLength {min_len}.")
            if _is_int(max_len) and len(default_val) > max_len:
                self.add("TCL030", "error", path, f"Default string length {len(default_val)} > maxLength {max_len}.")

        if _is_number(default_val):
            minimum = schema.get("minimum")
            maximum = schema.get("maximum")
            exc_min = schema.get("exclusiveMinimum")
            exc_max = schema.get("exclusiveMaximum")
            if _is_number(minimum) and default_val < minimum:
                self.add("TCL030", "error", path, f"Default value {default_val} < minimum {minimum}.")
            if _is_number(maximum) and default_val > maximum:
                self.add("TCL030", "error", path, f"Default value {default_val} > maximum {maximum}.")
            if _is_number(exc_min) and default_val <= exc_min:
                self.add("TCL030", "error", path, f"Default value {default_val} <= exclusiveMinimum {exc_min}.")
            if _is_number(exc_max) and default_val >= exc_max:
                self.add("TCL030", "error", path, f"Default value {default_val} >= exclusiveMaximum {exc_max}.")

        if isinstance(default_val, list):
            min_items = schema.get("minItems")
            max_items = schema.get("maxItems")
            if _is_int(min_items) and len(default_val) < min_items:
                self.add("TCL030", "error", path, f"Default array length {len(default_val)} < minItems {min_items}.")
            if _is_int(max_items) and len(default_val) > max_items:
                self.add("TCL030", "error", path, f"Default array length {len(default_val)} > maxItems {max_items}.")


def lint_contract(contract: Any, config: LintConfig | None = None) -> LintReport:
    """Validate a single JSON tool contract and return a structured report."""
    validator = _ContractValidator(config or LintConfig())
    return validator.validate(contract)


def lint_contracts(contracts: Sequence[Any], config: LintConfig | None = None) -> BatchReport:
    """Validate a sequence of tool contracts and flag duplicate tool names."""
    cfg = config or LintConfig()
    reports = tuple(lint_contract(c, cfg) for c in contracts)

    seen_names: set[str] = set()
    duplicates: set[str] = set()
    for report in reports:
        if report.tool_name in ("<invalid>", "<unnamed>"):
            continue
        if report.tool_name in seen_names:
            duplicates.add(report.tool_name)
        seen_names.add(report.tool_name)

    passed_tools = sum(1 for r in reports if r.passed)
    failed_tools = len(reports) - passed_tools
    dup_tuple = tuple(sorted(duplicates))
    overall_passed = failed_tools == 0 and len(dup_tuple) == 0

    return BatchReport(
        total_tools=len(reports),
        passed_tools=passed_tools,
        failed_tools=failed_tools,
        duplicate_names=dup_tuple,
        passed=overall_passed,
        reports=reports,
    )


def load_contracts_from_json(raw: str) -> list[Any]:
    """Parse JSON text containing a single contract, a list, or a {'tools': [...]} bundle."""
    payload = json.loads(raw)
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("tools"), list):
        return payload["tools"]
    return [payload]
