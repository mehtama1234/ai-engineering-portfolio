"""Production extensions for tool-contract-lint: Draft-2020-12 checker, v1->v2 diff, fuzzing, and benchmark."""

from __future__ import annotations

import copy
import json
import math
import time
from dataclasses import dataclass
from typing import Any, Sequence

from .core import (
    HIGH_RISK_SIDE_EFFECTS,
    LintConfig,
    LintFinding,
    _is_int,
    _is_number,
    lint_contracts,
)

DRAFT2020_12_METASCHEMA = "https://json-schema.org/draft/2020-12/schema"

_LEGACY_METASCHEMAS: frozenset[str] = frozenset(
    {
        "http://json-schema.org/draft-04/schema#",
        "http://json-schema.org/draft-04/schema",
        "http://json-schema.org/draft-06/schema#",
        "http://json-schema.org/draft-06/schema",
        "http://json-schema.org/draft-07/schema#",
        "http://json-schema.org/draft-07/schema",
        "https://json-schema.org/draft/2019-09/schema",
    }
)

_INJECTION_PROBES: tuple[str, ...] = (
    "../../etc/passwd",
    "'; DROP TABLE users; --",
    "$(id)",
    "null\x00byte",
)


@dataclass(frozen=True)
class Draft2020CompatibilityReport:
    """Result of checking a tool contract or schema against JSON Schema Draft-2020-12 rules."""

    tool_name: str
    compatible: bool
    detected_meta_schema: str | None
    checked_nodes: int
    error_count: int
    warning_count: int
    findings: tuple[LintFinding, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "compatible": self.compatible,
            "detected_meta_schema": self.detected_meta_schema,
            "checked_nodes": self.checked_nodes,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "findings": [f.to_dict() for f in self.findings],
        }


@dataclass(frozen=True)
class ContractChange:
    """Single detected change between a v1 and v2 tool contract."""

    code: str
    breaking: bool
    severity: str
    path: str
    message: str
    v1_value: Any = None
    v2_value: Any = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "breaking": self.breaking,
            "severity": self.severity,
            "path": self.path,
            "message": self.message,
            "v1_value": self.v1_value,
            "v2_value": self.v2_value,
        }


@dataclass(frozen=True)
class ContractDiffReport:
    """Diff outcome comparing a single tool contract from v1 to v2."""

    tool_name: str
    compatible: bool
    breaking_count: int
    non_breaking_count: int
    changes: tuple[ContractChange, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "compatible": self.compatible,
            "breaking_count": self.breaking_count,
            "non_breaking_count": self.non_breaking_count,
            "changes": [c.to_dict() for c in self.changes],
        }


@dataclass(frozen=True)
class BatchDiffReport:
    """Aggregated diff outcome comparing v1 and v2 collections of tool contracts."""

    removed_tools: tuple[str, ...]
    added_tools: tuple[str, ...]
    breaking_count: int
    non_breaking_count: int
    compatible: bool
    tool_diffs: tuple[ContractDiffReport, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "removed_tools": list(self.removed_tools),
            "added_tools": list(self.added_tools),
            "breaking_count": self.breaking_count,
            "non_breaking_count": self.non_breaking_count,
            "compatible": self.compatible,
            "tool_diffs": [d.to_dict() for d in self.tool_diffs],
        }


@dataclass(frozen=True)
class FuzzCase:
    """Single deterministic fuzz test payload for a tool contract."""

    case_id: str
    tool_name: str
    category: str
    target_path: str
    expected_valid: bool
    payload: Any
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "tool_name": self.tool_name,
            "category": self.category,
            "target_path": self.target_path,
            "expected_valid": self.expected_valid,
            "payload": self.payload,
            "rationale": self.rationale,
        }


@dataclass(frozen=True)
class FuzzSuite:
    """Collection of generated adversarial and boundary payloads for a tool."""

    tool_name: str
    seed: int
    total_cases: int
    cases: tuple[FuzzCase, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "seed": self.seed,
            "total_cases": self.total_cases,
            "cases": [c.to_dict() for c in self.cases],
        }


@dataclass(frozen=True)
class BenchmarkReceipt:
    """Deterministic timing and throughput receipt emitted by --bench."""

    num_tools: int
    lint_ms: float
    draft2020_ms: float
    diff_ms: float
    fuzz_ms: float
    total_ms: float
    tools_per_sec: float
    total_fuzz_cases: int
    lint_passed_tools: int
    draft2020_compatible_tools: int
    breaking_changes_detected: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "num_tools": self.num_tools,
            "lint_ms": self.lint_ms,
            "draft2020_ms": self.draft2020_ms,
            "diff_ms": self.diff_ms,
            "fuzz_ms": self.fuzz_ms,
            "total_ms": self.total_ms,
            "tools_per_sec": self.tools_per_sec,
            "total_fuzz_cases": self.total_fuzz_cases,
            "lint_passed_tools": self.lint_passed_tools,
            "draft2020_compatible_tools": self.draft2020_compatible_tools,
            "breaking_changes_detected": self.breaking_changes_detected,
        }


# ---------------------------------------------------------------------------
# 1. JSON Schema Draft-2020-12 Compatibility Checker
# ---------------------------------------------------------------------------


def _resolve_json_pointer(root: dict[str, Any], pointer: str) -> bool:
    """Check whether an internal JSON Pointer (starting with '#') resolves in root."""
    if pointer == "#":
        return True
    if not pointer.startswith("#/"):
        return False
    parts = pointer[2:].split("/")
    current: Any = root
    for raw_part in parts:
        token = raw_part.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict) and token in current:
            current = current[token]
        elif isinstance(current, list) and token.isdigit():
            idx = int(token)
            if 0 <= idx < len(current):
                current = current[idx]
            else:
                return False
        else:
            return False
    return True


class _Draft2020Checker:
    """Traverses a JSON Schema tree and flags Draft-2020-12 incompatibilities."""

    def __init__(
        self,
        root_schema: dict[str, Any],
        *,
        require_meta_schema: bool = False,
        max_depth: int = 32,
    ) -> None:
        self.root_schema = root_schema
        self.require_meta_schema = require_meta_schema
        self.max_depth = max_depth
        self.findings: list[LintFinding] = []
        self.checked_nodes = 0

    def add(self, code: str, severity: str, path: str, message: str) -> None:
        self.findings.append(LintFinding(code=code, severity=severity, path=path, message=message))

    def check(self) -> tuple[str | None, int, tuple[LintFinding, ...]]:
        meta = self.root_schema.get("$schema")
        detected_meta: str | None = meta if isinstance(meta, str) else None

        if "$schema" not in self.root_schema:
            if self.require_meta_schema:
                self.add(
                    "DS210",
                    "warning",
                    "$.parameters.$schema",
                    f"Schema does not declare '$schema'; recommend '{DRAFT2020_12_METASCHEMA}'.",
                )
        elif not isinstance(meta, str):
            self.add(
                "DS201",
                "error",
                "$.parameters.$schema",
                "'$schema' must be a URI string.",
            )
        elif meta != DRAFT2020_12_METASCHEMA:
            hint = " (legacy draft URI)" if meta in _LEGACY_METASCHEMAS else ""
            self.add(
                "DS201",
                "error",
                "$.parameters.$schema",
                f"Incompatible '$schema' URI '{meta}'{hint}; expected '{DRAFT2020_12_METASCHEMA}'.",
            )

        self._walk(self.root_schema, "$.parameters", depth=0)
        ordered = tuple(sorted(self.findings, key=lambda f: (f.path, f.code, f.message)))
        return detected_meta, self.checked_nodes, ordered

    def _walk(self, node: Any, path: str, depth: int) -> None:
        if depth > self.max_depth:
            self.add("DS209", "error", path, f"Schema traversal exceeded max depth {self.max_depth}.")
            return
        if isinstance(node, bool):
            self.checked_nodes += 1
            return
        if not isinstance(node, dict):
            self.add("DS209", "error", path, "Schema node must be an object or boolean in Draft-2020-12.")
            return

        self.checked_nodes += 1

        # Deprecated / removed keywords
        if "definitions" in node:
            self.add(
                "DS202",
                "error",
                f"{path}.definitions",
                "'definitions' is deprecated in Draft-2020-12; migrate to '$defs'.",
            )
        if "additionalItems" in node:
            self.add(
                "DS204",
                "error",
                f"{path}.additionalItems",
                "'additionalItems' was removed in Draft-2020-12; use 'prefixItems' with 'items'.",
            )
        if "dependencies" in node:
            self.add(
                "DS205",
                "error",
                f"{path}.dependencies",
                "'dependencies' was split in Draft-2020-12; use 'dependentRequired' or 'dependentSchemas'.",
            )
        if "id" in node:
            self.add(
                "DS207",
                "error",
                f"{path}.id",
                "'id' was replaced by '$id' in Draft-2020-12.",
            )
        for legacy_dyn, replacement in (
            ("$recursiveRef", "$dynamicRef"),
            ("$recursiveAnchor", "$dynamicAnchor"),
        ):
            if legacy_dyn in node:
                self.add(
                    "DS207",
                    "error",
                    f"{path}.{legacy_dyn}",
                    f"'{legacy_dyn}' was replaced by '{replacement}' in Draft-2020-12.",
                )

        # Draft-04 boolean exclusiveMinimum / exclusiveMaximum
        for bound_key in ("exclusiveMinimum", "exclusiveMaximum"):
            if bound_key in node and isinstance(node[bound_key], bool):
                self.add(
                    "DS206",
                    "error",
                    f"{path}.{bound_key}",
                    f"Boolean '{bound_key}' is Draft-04 syntax; Draft-2020-12 requires a finite number.",
                )

        # Tuple validation: array-form items is illegal in Draft-2020-12
        if "items" in node:
            items_val = node["items"]
            if isinstance(items_val, list):
                self.add(
                    "DS203",
                    "error",
                    f"{path}.items",
                    "Array-form 'items' is removed in Draft-2020-12; use 'prefixItems' for tuple validation.",
                )
                for idx, sub in enumerate(items_val):
                    self._walk(sub, f"{path}.items[{idx}]", depth + 1)
            else:
                self._walk(items_val, f"{path}.items", depth + 1)

        if "prefixItems" in node:
            prefix = node["prefixItems"]
            if not isinstance(prefix, list) or len(prefix) == 0:
                self.add(
                    "DS209",
                    "error",
                    f"{path}.prefixItems",
                    "'prefixItems' must be a non-empty array of schemas.",
                )
            else:
                for idx, sub in enumerate(prefix):
                    self._walk(sub, f"{path}.prefixItems[{idx}]", depth + 1)

        # $ref resolution check for local JSON pointers
        if "$ref" in node:
            ref_val = node["$ref"]
            if not isinstance(ref_val, str) or not ref_val.strip():
                self.add("DS208", "error", f"{path}.$ref", "'$ref' must be a non-empty URI/pointer string.")
            elif ref_val.startswith("#"):
                if not _resolve_json_pointer(self.root_schema, ref_val):
                    self.add(
                        "DS208",
                        "error",
                        f"{path}.$ref",
                        f"Unresolved internal '$ref' pointer '{ref_val}'.",
                    )

        # Draft-2020-12 unevaluated* and dependentRequired validation
        for uneval_key in ("unevaluatedProperties", "unevaluatedItems"):
            if uneval_key in node:
                uval = node[uneval_key]
                if not isinstance(uval, (bool, dict)):
                    self.add(
                        "DS209",
                        "error",
                        f"{path}.{uneval_key}",
                        f"'{uneval_key}' must be a boolean or schema object.",
                    )
                elif isinstance(uval, dict):
                    self._walk(uval, f"{path}.{uneval_key}", depth + 1)

        if "dependentRequired" in node:
            dep_req = node["dependentRequired"]
            if not isinstance(dep_req, dict):
                self.add(
                    "DS209",
                    "error",
                    f"{path}.dependentRequired",
                    "'dependentRequired' must be an object mapping property names to string arrays.",
                )
            else:
                for dep_key, dep_list in dep_req.items():
                    if not isinstance(dep_list, list) or not all(isinstance(x, str) for x in dep_list):
                        self.add(
                            "DS209",
                            "error",
                            f"{path}.dependentRequired.{dep_key}",
                            "Values of 'dependentRequired' must be arrays of strings.",
                        )

        if "const" in node and "enum" in node:
            self.add(
                "DS209",
                "warning",
                path,
                "Schema declares both 'const' and 'enum'; prefer a single constraint.",
            )

        # Recurse into child schema containers
        for map_key in ("properties", "patternProperties", "$defs", "definitions", "dependentSchemas"):
            container = node.get(map_key)
            if isinstance(container, dict):
                for child_name, child_schema in container.items():
                    self._walk(child_schema, f"{path}.{map_key}.{child_name}", depth + 1)

        for list_key in ("allOf", "anyOf", "oneOf"):
            sub_list = node.get(list_key)
            if isinstance(sub_list, list):
                for idx, sub_schema in enumerate(sub_list):
                    self._walk(sub_schema, f"{path}.{list_key}[{idx}]", depth + 1)

        for single_key in ("additionalProperties", "not", "if", "then", "else", "contains", "propertyNames"):
            if single_key in node:
                sub_val = node[single_key]
                if isinstance(sub_val, dict):
                    self._walk(sub_val, f"{path}.{single_key}", depth + 1)


def check_draft2020_12_compatibility(
    contract_or_schema: Any,
    *,
    require_meta_schema: bool = False,
    strict_warnings: bool = False,
) -> Draft2020CompatibilityReport:
    """Validate a tool contract (or raw JSON Schema object) for Draft-2020-12 compatibility."""
    if not isinstance(contract_or_schema, dict):
        finding = LintFinding(
            code="DS200",
            severity="error",
            path="$",
            message="Input must be a JSON object representing a tool contract or JSON Schema.",
        )
        return Draft2020CompatibilityReport(
            tool_name="<invalid>",
            compatible=False,
            detected_meta_schema=None,
            checked_nodes=0,
            error_count=1,
            warning_count=0,
            findings=(finding,),
        )

    if isinstance(contract_or_schema.get("parameters"), dict):
        tool_name = (
            contract_or_schema["name"]
            if isinstance(contract_or_schema.get("name"), str) and contract_or_schema["name"].strip()
            else "<unnamed>"
        )
        schema = contract_or_schema["parameters"]
    else:
        tool_name = (
            contract_or_schema["name"]
            if isinstance(contract_or_schema.get("name"), str) and contract_or_schema["name"].strip()
            else "<schema>"
        )
        schema = contract_or_schema

    checker = _Draft2020Checker(schema, require_meta_schema=require_meta_schema)
    detected_meta, checked_nodes, findings = checker.check()
    error_count = sum(1 for f in findings if f.severity == "error")
    warning_count = sum(1 for f in findings if f.severity == "warning")
    compatible = error_count == 0 and (not strict_warnings or warning_count == 0)

    return Draft2020CompatibilityReport(
        tool_name=tool_name,
        compatible=compatible,
        detected_meta_schema=detected_meta,
        checked_nodes=checked_nodes,
        error_count=error_count,
        warning_count=warning_count,
        findings=findings,
    )


# ---------------------------------------------------------------------------
# 2. v1-to-v2 Breaking-Change Diff Detector
# ---------------------------------------------------------------------------


def _normalize_types(raw_type: Any) -> set[str]:
    if isinstance(raw_type, str):
        return {raw_type}
    if isinstance(raw_type, list):
        return {t for t in raw_type if isinstance(t, str)}
    return set()


def _normalize_side_effects(contract: dict[str, Any]) -> tuple[set[str], bool | None, bool | None]:
    raw = contract.get("side_effects")
    if isinstance(raw, list):
        return {c for c in raw if isinstance(c, str)}, None, None
    if isinstance(raw, dict):
        cats = raw.get("categories")
        cat_set = {c for c in cats if isinstance(c, str)} if isinstance(cats, list) else set()
        idemp = raw.get("idempotent") if isinstance(raw.get("idempotent"), bool) else None
        confirm = raw.get("requires_confirmation") if isinstance(raw.get("requires_confirmation"), bool) else None
        return cat_set, idemp, confirm
    return set(), None, None


class _ContractDiffer:
    """Detects breaking and non-breaking schema evolutions between v1 and v2 contracts."""

    def __init__(self) -> None:
        self.changes: list[ContractChange] = []

    def add(
        self,
        code: str,
        *,
        breaking: bool,
        path: str,
        message: str,
        v1_value: Any = None,
        v2_value: Any = None,
    ) -> None:
        self.changes.append(
            ContractChange(
                code=code,
                breaking=breaking,
                severity="breaking" if breaking else "non_breaking",
                path=path,
                message=message,
                v1_value=v1_value,
                v2_value=v2_value,
            )
        )

    def diff(self, v1: dict[str, Any], v2: dict[str, Any]) -> ContractDiffReport:
        name1 = v1.get("name", "<unnamed>")
        name2 = v2.get("name", "<unnamed>")
        tool_name = str(name1)

        if name1 != name2:
            self.add(
                "BRK001",
                breaking=True,
                path="$.name",
                message=f"Tool renamed from '{name1}' to '{name2}'.",
                v1_value=name1,
                v2_value=name2,
            )

        self._diff_side_effects(v1, v2)

        p1 = v1.get("parameters")
        p2 = v2.get("parameters")
        if isinstance(p1, dict) and isinstance(p2, dict):
            self._diff_schema(p1, p2, "$.parameters")
        elif p1 != p2:
            self.add(
                "BRK005",
                breaking=True,
                path="$.parameters",
                message="Top-level 'parameters' schema structure changed incompatibly.",
                v1_value=type(p1).__name__,
                v2_value=type(p2).__name__,
            )

        ordered = tuple(sorted(self.changes, key=lambda c: (not c.breaking, c.path, c.code, c.message)))
        breaking_count = sum(1 for c in ordered if c.breaking)
        non_breaking_count = len(ordered) - breaking_count
        return ContractDiffReport(
            tool_name=tool_name,
            compatible=breaking_count == 0,
            breaking_count=breaking_count,
            non_breaking_count=non_breaking_count,
            changes=ordered,
        )

    def _diff_side_effects(self, v1: dict[str, Any], v2: dict[str, Any]) -> None:
        cats1, idemp1, confirm1 = _normalize_side_effects(v1)
        cats2, idemp2, confirm2 = _normalize_side_effects(v2)

        added_cats = sorted(cats2 - cats1 - {"none"})
        removed_cats = sorted(cats1 - cats2 - {"none"})
        if added_cats:
            self.add(
                "BRK002",
                breaking=True,
                path="$.side_effects",
                message=f"New side-effect category(ies) added: {', '.join(added_cats)}.",
                v1_value=sorted(cats1),
                v2_value=sorted(cats2),
            )
        if removed_cats:
            self.add(
                "NON002",
                breaking=False,
                path="$.side_effects",
                message=f"Side-effect category(ies) removed: {', '.join(removed_cats)}.",
                v1_value=sorted(cats1),
                v2_value=sorted(cats2),
            )
        if idemp1 is True and idemp2 is False:
            self.add(
                "BRK002",
                breaking=True,
                path="$.side_effects.idempotent",
                message="Tool changed from idempotent=true to idempotent=false.",
                v1_value=True,
                v2_value=False,
            )
        if confirm1 is True and confirm2 is False and (cats2 & HIGH_RISK_SIDE_EFFECTS):
            self.add(
                "BRK002",
                breaking=True,
                path="$.side_effects.requires_confirmation",
                message="High-risk tool dropped requires_confirmation=true.",
                v1_value=True,
                v2_value=False,
            )

    def _diff_schema(self, s1: dict[str, Any], s2: dict[str, Any], path: str) -> None:
        types1 = _normalize_types(s1.get("type"))
        types2 = _normalize_types(s2.get("type"))

        if types1 != types2:
            # integer -> number is a safe widening
            effective_v2 = set(types2)
            if "number" in effective_v2:
                effective_v2.add("integer")
            if types1 and not types1.issubset(effective_v2):
                self.add(
                    "BRK005",
                    breaking=True,
                    path=f"{path}.type",
                    message=f"Type narrowed or changed incompatibly from {sorted(types1)} to {sorted(types2)}.",
                    v1_value=sorted(types1),
                    v2_value=sorted(types2),
                )
            elif types1:
                self.add(
                    "NON005",
                    breaking=False,
                    path=f"{path}.type",
                    message=f"Type widened from {sorted(types1)} to {sorted(types2)}.",
                    v1_value=sorted(types1),
                    v2_value=sorted(types2),
                )

        self._diff_enum(s1, s2, path)
        self._diff_numeric_bounds(s1, s2, path)
        self._diff_string_bounds(s1, s2, path)
        self._diff_array_bounds(s1, s2, path)
        self._diff_default(s1, s2, path)

        if "object" in types1 and "object" in types2:
            self._diff_object(s1, s2, path)
        if "array" in types1 and "array" in types2:
            i1 = s1.get("items")
            i2 = s2.get("items")
            if isinstance(i1, dict) and isinstance(i2, dict):
                self._diff_schema(i1, i2, f"{path}.items")

    def _diff_object(self, s1: dict[str, Any], s2: dict[str, Any], path: str) -> None:
        props1 = s1.get("properties") if isinstance(s1.get("properties"), dict) else {}
        props2 = s2.get("properties") if isinstance(s2.get("properties"), dict) else {}
        req1 = set(s1.get("required", [])) if isinstance(s1.get("required"), list) else set()
        req2 = set(s2.get("required", [])) if isinstance(s2.get("required"), list) else set()

        # additionalProperties tightening
        ap1 = s1.get("additionalProperties", True)
        ap2 = s2.get("additionalProperties", True)
        if ap1 is not False and ap2 is False:
            self.add(
                "BRK010",
                breaking=True,
                path=f"{path}.additionalProperties",
                message="'additionalProperties' tightened to false.",
                v1_value=ap1,
                v2_value=ap2,
            )
        elif ap1 is False and ap2 is not False:
            self.add(
                "NON010",
                breaking=False,
                path=f"{path}.additionalProperties",
                message="'additionalProperties' relaxed from false.",
                v1_value=ap1,
                v2_value=ap2,
            )

        # Removed / added properties
        for prop_name in sorted(set(props1) - set(props2)):
            self.add(
                "BRK003",
                breaking=True,
                path=f"{path}.properties.{prop_name}",
                message=f"Property '{prop_name}' was removed.",
                v1_value=props1[prop_name],
                v2_value=None,
            )
        for prop_name in sorted(set(props2) - set(props1)):
            if prop_name not in req2:
                self.add(
                    "NON003",
                    breaking=False,
                    path=f"{path}.properties.{prop_name}",
                    message=f"Optional property '{prop_name}' was added.",
                    v1_value=None,
                    v2_value=props2[prop_name],
                )

        # Required changes
        for field_name in sorted(req2 - req1):
            self.add(
                "BRK004",
                breaking=True,
                path=f"{path}.required",
                message=f"Property '{field_name}' became required.",
                v1_value=sorted(req1),
                v2_value=sorted(req2),
            )
        for field_name in sorted(req1 - req2):
            if field_name in props2:
                self.add(
                    "NON004",
                    breaking=False,
                    path=f"{path}.required",
                    message=f"Property '{field_name}' is no longer required.",
                    v1_value=sorted(req1),
                    v2_value=sorted(req2),
                )

        # Shared properties
        for prop_name in sorted(set(props1) & set(props2)):
            sub1, sub2 = props1[prop_name], props2[prop_name]
            if isinstance(sub1, dict) and isinstance(sub2, dict):
                self._diff_schema(sub1, sub2, f"{path}.properties.{prop_name}")

    def _diff_enum(self, s1: dict[str, Any], s2: dict[str, Any], path: str) -> None:
        e1 = s1.get("enum")
        e2 = s2.get("enum")
        if e1 is None and isinstance(e2, list):
            self.add(
                "BRK006",
                breaking=True,
                path=f"{path}.enum",
                message="Enum restriction newly added to previously unconstrained parameter.",
                v1_value=None,
                v2_value=e2,
            )
            return
        if isinstance(e1, list) and e2 is None:
            self.add(
                "NON006",
                breaking=False,
                path=f"{path}.enum",
                message="Enum restriction removed.",
                v1_value=e1,
                v2_value=None,
            )
            return
        if isinstance(e1, list) and isinstance(e2, list):
            k1 = {json.dumps(v, sort_keys=True): v for v in e1}
            k2 = {json.dumps(v, sort_keys=True): v for v in e2}
            removed = [k1[k] for k in sorted(set(k1) - set(k2))]
            added = [k2[k] for k in sorted(set(k2) - set(k1))]
            if removed:
                self.add(
                    "BRK006",
                    breaking=True,
                    path=f"{path}.enum",
                    message=f"Enum value(s) removed: {removed}.",
                    v1_value=e1,
                    v2_value=e2,
                )
            if added:
                self.add(
                    "NON006",
                    breaking=False,
                    path=f"{path}.enum",
                    message=f"Enum value(s) added: {added}.",
                    v1_value=e1,
                    v2_value=e2,
                )

    def _diff_numeric_bounds(self, s1: dict[str, Any], s2: dict[str, Any], path: str) -> None:
        for key in ("minimum", "exclusiveMinimum"):
            v1_val, v2_val = s1.get(key), s2.get(key)
            if v1_val is None and _is_number(v2_val):
                self.add("BRK007", breaking=True, path=f"{path}.{key}", message=f"Lower bound '{key}'={v2_val} added.", v1_value=None, v2_value=v2_val)
            elif _is_number(v1_val) and v2_val is None:
                self.add("NON007", breaking=False, path=f"{path}.{key}", message=f"Lower bound '{key}' removed.", v1_value=v1_val, v2_value=None)
            elif _is_number(v1_val) and _is_number(v2_val):
                if v2_val > v1_val:
                    self.add("BRK007", breaking=True, path=f"{path}.{key}", message=f"'{key}' raised from {v1_val} to {v2_val}.", v1_value=v1_val, v2_value=v2_val)
                elif v2_val < v1_val:
                    self.add("NON007", breaking=False, path=f"{path}.{key}", message=f"'{key}' lowered from {v1_val} to {v2_val}.", v1_value=v1_val, v2_value=v2_val)

        for key in ("maximum", "exclusiveMaximum"):
            v1_val, v2_val = s1.get(key), s2.get(key)
            if v1_val is None and _is_number(v2_val):
                self.add("BRK007", breaking=True, path=f"{path}.{key}", message=f"Upper bound '{key}'={v2_val} added.", v1_value=None, v2_value=v2_val)
            elif _is_number(v1_val) and v2_val is None:
                self.add("NON007", breaking=False, path=f"{path}.{key}", message=f"Upper bound '{key}' removed.", v1_value=v1_val, v2_value=None)
            elif _is_number(v1_val) and _is_number(v2_val):
                if v2_val < v1_val:
                    self.add("BRK007", breaking=True, path=f"{path}.{key}", message=f"'{key}' lowered from {v1_val} to {v2_val}.", v1_value=v1_val, v2_value=v2_val)
                elif v2_val > v1_val:
                    self.add("NON007", breaking=False, path=f"{path}.{key}", message=f"'{key}' raised from {v1_val} to {v2_val}.", v1_value=v1_val, v2_value=v2_val)

        m1, m2 = s1.get("multipleOf"), s2.get("multipleOf")
        if m1 != m2:
            if m2 is None:
                self.add("NON007", breaking=False, path=f"{path}.multipleOf", message="'multipleOf' constraint removed.", v1_value=m1, v2_value=None)
            else:
                self.add("BRK007", breaking=True, path=f"{path}.multipleOf", message=f"'multipleOf' changed from {m1} to {m2}.", v1_value=m1, v2_value=m2)

    def _diff_string_bounds(self, s1: dict[str, Any], s2: dict[str, Any], path: str) -> None:
        min1, min2 = s1.get("minLength"), s2.get("minLength")
        if min1 is None and _is_int(min2) and min2 > 0:
            self.add("BRK008", breaking=True, path=f"{path}.minLength", message=f"'minLength'={min2} added.", v1_value=None, v2_value=min2)
        elif _is_int(min1) and _is_int(min2) and min2 > min1:
            self.add("BRK008", breaking=True, path=f"{path}.minLength", message=f"'minLength' raised from {min1} to {min2}.", v1_value=min1, v2_value=min2)
        elif _is_int(min1) and (min2 is None or (_is_int(min2) and min2 < min1)):
            self.add("NON008", breaking=False, path=f"{path}.minLength", message=f"'minLength' relaxed from {min1} to {min2}.", v1_value=min1, v2_value=min2)

        max1, max2 = s1.get("maxLength"), s2.get("maxLength")
        if max1 is None and _is_int(max2):
            self.add("BRK008", breaking=True, path=f"{path}.maxLength", message=f"'maxLength'={max2} added.", v1_value=None, v2_value=max2)
        elif _is_int(max1) and _is_int(max2) and max2 < max1:
            self.add("BRK008", breaking=True, path=f"{path}.maxLength", message=f"'maxLength' lowered from {max1} to {max2}.", v1_value=max1, v2_value=max2)
        elif _is_int(max1) and (max2 is None or (_is_int(max2) and max2 > max1)):
            self.add("NON008", breaking=False, path=f"{path}.maxLength", message=f"'maxLength' relaxed from {max1} to {max2}.", v1_value=max1, v2_value=max2)

        pat1, pat2 = s1.get("pattern"), s2.get("pattern")
        if pat1 != pat2:
            if pat2 is None:
                self.add("NON008", breaking=False, path=f"{path}.pattern", message="'pattern' constraint removed.", v1_value=pat1, v2_value=None)
            else:
                self.add("BRK008", breaking=True, path=f"{path}.pattern", message=f"'pattern' changed from {pat1!r} to {pat2!r}.", v1_value=pat1, v2_value=pat2)

    def _diff_array_bounds(self, s1: dict[str, Any], s2: dict[str, Any], path: str) -> None:
        min1, min2 = s1.get("minItems"), s2.get("minItems")
        if min1 is None and _is_int(min2) and min2 > 0:
            self.add("BRK009", breaking=True, path=f"{path}.minItems", message=f"'minItems'={min2} added.", v1_value=None, v2_value=min2)
        elif _is_int(min1) and _is_int(min2) and min2 > min1:
            self.add("BRK009", breaking=True, path=f"{path}.minItems", message=f"'minItems' raised from {min1} to {min2}.", v1_value=min1, v2_value=min2)
        elif _is_int(min1) and (min2 is None or (_is_int(min2) and min2 < min1)):
            self.add("NON009", breaking=False, path=f"{path}.minItems", message=f"'minItems' relaxed from {min1} to {min2}.", v1_value=min1, v2_value=min2)

        max1, max2 = s1.get("maxItems"), s2.get("maxItems")
        if max1 is None and _is_int(max2):
            self.add("BRK009", breaking=True, path=f"{path}.maxItems", message=f"'maxItems'={max2} added.", v1_value=None, v2_value=max2)
        elif _is_int(max1) and _is_int(max2) and max2 < max1:
            self.add("BRK009", breaking=True, path=f"{path}.maxItems", message=f"'maxItems' lowered from {max1} to {max2}.", v1_value=max1, v2_value=max2)
        elif _is_int(max1) and (max2 is None or (_is_int(max2) and max2 > max1)):
            self.add("NON009", breaking=False, path=f"{path}.maxItems", message=f"'maxItems' relaxed from {max1} to {max2}.", v1_value=max1, v2_value=max2)

    def _diff_default(self, s1: dict[str, Any], s2: dict[str, Any], path: str) -> None:
        has1 = "default" in s1
        has2 = "default" in s2
        if has1 and not has2:
            self.add(
                "BRK011",
                breaking=True,
                path=f"{path}.default",
                message="Default value was removed.",
                v1_value=s1["default"],
                v2_value=None,
            )
        elif not has1 and has2:
            self.add(
                "NON011",
                breaking=False,
                path=f"{path}.default",
                message="Default value was added.",
                v1_value=None,
                v2_value=s2["default"],
            )
        elif has1 and has2 and json.dumps(s1["default"], sort_keys=True) != json.dumps(s2["default"], sort_keys=True):
            self.add(
                "BRK011",
                breaking=True,
                path=f"{path}.default",
                message=f"Default value changed from {s1['default']!r} to {s2['default']!r}.",
                v1_value=s1["default"],
                v2_value=s2["default"],
            )


def diff_tool_contracts(v1: dict[str, Any], v2: dict[str, Any]) -> ContractDiffReport:
    """Compare two versions of a tool contract and classify breaking vs non-breaking changes."""
    return _ContractDiffer().diff(v1, v2)


def diff_contract_batches(
    v1_contracts: Sequence[dict[str, Any]],
    v2_contracts: Sequence[dict[str, Any]],
) -> BatchDiffReport:
    """Compare two tool registries (v1 vs v2) by tool name and aggregate breaking changes."""
    map1 = {str(c.get("name")): c for c in v1_contracts if isinstance(c, dict) and isinstance(c.get("name"), str)}
    map2 = {str(c.get("name")): c for c in v2_contracts if isinstance(c, dict) and isinstance(c.get("name"), str)}

    removed = tuple(sorted(set(map1) - set(map2)))
    added = tuple(sorted(set(map2) - set(map1)))
    diffs = tuple(diff_tool_contracts(map1[name], map2[name]) for name in sorted(set(map1) & set(map2)))

    breaking_count = len(removed) + sum(d.breaking_count for d in diffs)
    non_breaking_count = len(added) + sum(d.non_breaking_count for d in diffs)

    return BatchDiffReport(
        removed_tools=removed,
        added_tools=added,
        breaking_count=breaking_count,
        non_breaking_count=non_breaking_count,
        compatible=breaking_count == 0,
        tool_diffs=diffs,
    )


# ---------------------------------------------------------------------------
# 3. Adversarial Fuzz Payload Generator per Tool
# ---------------------------------------------------------------------------


def _synthesize_valid_value(schema: dict[str, Any], depth: int = 0) -> Any:
    """Construct a minimal deterministic value satisfying a JSON Schema node."""
    if depth > 8 or not isinstance(schema, dict):
        return None
    if "default" in schema:
        return copy.deepcopy(schema["default"])
    if isinstance(schema.get("enum"), list) and schema["enum"]:
        return copy.deepcopy(schema["enum"][0])

    raw_type = schema.get("type")
    if isinstance(raw_type, list) and raw_type:
        primary = next((t for t in raw_type if t != "null"), raw_type[0])
    elif isinstance(raw_type, str):
        primary = raw_type
    else:
        primary = "string"

    if primary == "string":
        min_len = schema.get("minLength", 1) if _is_int(schema.get("minLength")) else 1
        max_len = schema.get("maxLength", 16) if _is_int(schema.get("maxLength")) else 16
        target_len = max(1, min(max_len, max(min_len, 1))) if max_len > 0 else 0
        return "a" * target_len
    if primary == "integer":
        low = schema.get("minimum")
        exc_low = schema.get("exclusiveMinimum")
        high = schema.get("maximum")
        val = 1
        if _is_number(low):
            val = math.ceil(low)
        if _is_number(exc_low):
            val = max(val, math.floor(exc_low) + 1)
        if _is_number(high):
            val = min(val, math.floor(high))
        return int(val)
    if primary == "number":
        low = schema.get("minimum")
        exc_low = schema.get("exclusiveMinimum")
        high = schema.get("maximum")
        val_f = 1.0
        if _is_number(low):
            val_f = float(low)
        if _is_number(exc_low):
            val_f = max(val_f, float(exc_low) + 0.5)
        if _is_number(high) and val_f > float(high):
            val_f = float(high)
        return val_f
    if primary == "boolean":
        return True
    if primary == "null":
        return None
    if primary == "array":
        min_items = schema.get("minItems", 1) if _is_int(schema.get("minItems")) else 1
        max_items = schema.get("maxItems", 4) if _is_int(schema.get("maxItems")) else 4
        count = max(0, min(max_items, max(min_items, 1))) if max_items > 0 else 0
        item_schema = schema.get("items") if isinstance(schema.get("items"), dict) else {"type": "string"}
        return [_synthesize_valid_value(item_schema, depth + 1) for _ in range(count)]
    if primary == "object":
        props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        req = schema.get("required") if isinstance(schema.get("required"), list) else []
        out: dict[str, Any] = {}
        for k in req:
            if isinstance(k, str) and k in props and isinstance(props[k], dict):
                out[k] = _synthesize_valid_value(props[k], depth + 1)
        return out
    return None


def _wrong_type_sample(types: set[str]) -> Any:
    if "integer" in types or "number" in types:
        return True  # bool is an int subclass in Python; classic type-confusion bug
    if "string" in types:
        return 12345
    if "boolean" in types:
        return "true"
    if "array" in types:
        return {"not": "an_array"}
    if "object" in types:
        return ["not", "an", "object"]
    return "unexpected_type"


def generate_fuzz_payloads(
    contract: dict[str, Any],
    *,
    max_cases: int = 64,
    seed: int = 0,
) -> FuzzSuite:
    """Deterministically generate adversarial and boundary test payloads for a tool contract."""
    tool_name = (
        contract["name"]
        if isinstance(contract, dict) and isinstance(contract.get("name"), str) and contract["name"].strip()
        else "<unnamed>"
    )
    params = contract.get("parameters") if isinstance(contract, dict) else None
    if not isinstance(params, dict):
        return FuzzSuite(tool_name=tool_name, seed=seed, total_cases=0, cases=())

    baseline = _synthesize_valid_value(params)
    if not isinstance(baseline, dict):
        baseline = {}

    cases: list[FuzzCase] = []
    counter = 0

    def add_case(
        category: str,
        target_path: str,
        expected_valid: bool,
        payload: Any,
        rationale: str,
    ) -> None:
        nonlocal counter
        if len(cases) >= max_cases:
            return
        counter += 1
        cases.append(
            FuzzCase(
                case_id=f"{tool_name}:s{seed}:{counter:03d}",
                tool_name=tool_name,
                category=category,
                target_path=target_path,
                expected_valid=expected_valid,
                payload=payload,
                rationale=rationale,
            )
        )

    # 1. Valid baseline
    add_case("valid_baseline", "$.parameters", True, copy.deepcopy(baseline), "Minimal payload satisfying all required fields and bounds.")

    # 2. Root type confusion
    add_case("type_confusion", "$.parameters", False, ["root_array_instead_of_object"], "Root payload is an array instead of a JSON object.")

    # 3. Unexpected property (tests additionalProperties: false)
    if params.get("additionalProperties") is False:
        extra = copy.deepcopy(baseline)
        extra["__unexpected_fuzz_key__"] = "probe"
        add_case(
            "unexpected_property",
            "$.parameters.__unexpected_fuzz_key__",
            False,
            extra,
            "Injects undeclared property when additionalProperties is false.",
        )

    props = params.get("properties") if isinstance(params.get("properties"), dict) else {}
    required = params.get("required") if isinstance(params.get("required"), list) else []

    # 4. Missing each required field
    for req_field in required:
        if isinstance(req_field, str) and req_field in baseline:
            mutated = copy.deepcopy(baseline)
            del mutated[req_field]
            add_case(
                "missing_required",
                f"$.parameters.properties.{req_field}",
                False,
                mutated,
                f"Omits required parameter '{req_field}'.",
            )

    # 5. Per-property adversarial & boundary cases
    probe_idx = seed % len(_INJECTION_PROBES)
    for prop_name in sorted(props):
        prop_schema = props[prop_name]
        if not isinstance(prop_schema, dict):
            continue
        p_path = f"$.parameters.properties.{prop_name}"
        types = _normalize_types(prop_schema.get("type"))

        # Type confusion
        mut = copy.deepcopy(baseline)
        mut[prop_name] = _wrong_type_sample(types)
        add_case(
            "type_confusion",
            p_path,
            False,
            mut,
            f"Supplies incompatible type for '{prop_name}' (declared {sorted(types)}).",
        )

        # Null injection when null not permitted
        if "null" not in types:
            mut_null = copy.deepcopy(baseline)
            mut_null[prop_name] = None
            add_case(
                "null_injection",
                p_path,
                False,
                mut_null,
                f"Supplies null for non-nullable parameter '{prop_name}'.",
            )

        # Enum violation
        if isinstance(prop_schema.get("enum"), list) and prop_schema["enum"]:
            mut_enum = copy.deepcopy(baseline)
            mut_enum[prop_name] = "__INVALID_ENUM_VALUE__"
            add_case(
                "enum_violation",
                f"{p_path}.enum",
                False,
                mut_enum,
                f"Supplies value outside declared enum for '{prop_name}'.",
            )

        # Numeric boundaries
        if "integer" in types or "number" in types:
            minimum = prop_schema.get("minimum")
            maximum = prop_schema.get("maximum")
            if _is_number(minimum):
                mut_low = copy.deepcopy(baseline)
                mut_low[prop_name] = minimum - 1
                add_case(
                    "numeric_boundary",
                    f"{p_path}.minimum",
                    False,
                    mut_low,
                    f"Value {minimum - 1} violates minimum={minimum}.",
                )
            if _is_number(maximum):
                mut_high = copy.deepcopy(baseline)
                mut_high[prop_name] = maximum + 1
                add_case(
                    "numeric_boundary",
                    f"{p_path}.maximum",
                    False,
                    mut_high,
                    f"Value {maximum + 1} violates maximum={maximum}.",
                )
            if "integer" in types:
                mut_float = copy.deepcopy(baseline)
                mut_float[prop_name] = 1.5
                add_case(
                    "type_confusion",
                    p_path,
                    False,
                    mut_float,
                    f"Supplies fractional float 1.5 for integer parameter '{prop_name}'.",
                )

        # String overflow & injection probes
        if "string" in types:
            max_len = prop_schema.get("maxLength")
            min_len = prop_schema.get("minLength")
            if _is_int(max_len) and max_len >= 0:
                overflow_len = min(max_len + 1, 2048)
                if overflow_len > max_len:
                    mut_over = copy.deepcopy(baseline)
                    mut_over[prop_name] = "X" * overflow_len
                    add_case(
                        "string_overflow",
                        f"{p_path}.maxLength",
                        False,
                        mut_over,
                        f"String length {overflow_len} exceeds maxLength={max_len}.",
                    )
            if _is_int(min_len) and min_len > 0:
                mut_short = copy.deepcopy(baseline)
                mut_short[prop_name] = ""
                add_case(
                    "string_underflow",
                    f"{p_path}.minLength",
                    False,
                    mut_short,
                    f"Empty string violates minLength={min_len}.",
                )
            if "enum" not in prop_schema:
                probe = _INJECTION_PROBES[probe_idx % len(_INJECTION_PROBES)]
                probe_idx += 1
                mut_inj = copy.deepcopy(baseline)
                mut_inj[prop_name] = probe
                add_case(
                    "injection_probe",
                    p_path,
                    True,
                    mut_inj,
                    f"Adversarial string probe ({probe!r}) to test downstream sanitization.",
                )

        # Array overflow
        if "array" in types:
            max_items = prop_schema.get("maxItems")
            if _is_int(max_items) and 0 <= max_items <= 256:
                item_schema = prop_schema.get("items") if isinstance(prop_schema.get("items"), dict) else {"type": "string"}
                sample_item = _synthesize_valid_value(item_schema, depth=1)
                mut_arr = copy.deepcopy(baseline)
                mut_arr[prop_name] = [sample_item] * (max_items + 1)
                add_case(
                    "array_overflow",
                    f"{p_path}.maxItems",
                    False,
                    mut_arr,
                    f"Array length {max_items + 1} exceeds maxItems={max_items}.",
                )

    return FuzzSuite(
        tool_name=tool_name,
        seed=seed,
        total_cases=len(cases),
        cases=tuple(cases),
    )


# ---------------------------------------------------------------------------
# 4. Deterministic Scale/Stress Benchmark
# ---------------------------------------------------------------------------


def _build_benchmark_suites(num_tools: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    v1_list: list[dict[str, Any]] = []
    v2_list: list[dict[str, Any]] = []
    for idx in range(num_tools):
        v1: dict[str, Any] = {
            "name": f"bench_tool_{idx:04d}",
            "description": f"Deterministic benchmark tool #{idx} for schema validation stress testing.",
            "side_effects": {"categories": ["read"], "idempotent": True},
            "parameters": {
                "$schema": DRAFT2020_12_METASCHEMA,
                "type": "object",
                "additionalProperties": False,
                "required": ["query", "limit"],
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Bounded query text.",
                        "minLength": 1,
                        "maxLength": 128,
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Page size.",
                        "minimum": 1,
                        "maximum": 100,
                        "default": 20,
                    },
                    "mode": {
                        "type": "string",
                        "description": "Execution mode.",
                        "enum": ["fast", "accurate"],
                        "default": "fast",
                    },
                    "tags": {
                        "type": "array",
                        "description": "Filter tags.",
                        "maxItems": 10,
                        "items": {
                            "type": "string",
                            "description": "Tag label.",
                            "maxLength": 32,
                        },
                    },
                },
            },
        }
        v2 = copy.deepcopy(v1)
        if idx % 5 == 0:
            # Introduce a deterministic breaking change every 5th tool
            v2["parameters"]["properties"]["limit"]["maximum"] = 50
            v2["parameters"]["required"].append("mode")
        else:
            # Non-breaking relaxation
            v2["parameters"]["properties"]["query"]["maxLength"] = 256
        v1_list.append(v1)
        v2_list.append(v2)
    return v1_list, v2_list


def run_benchmark(*, num_tools: int = 100) -> BenchmarkReceipt:
    """Run a fast deterministic benchmark across linting, Draft-2020-12 checks, diffing, and fuzzing."""
    n = max(1, num_tools)
    v1_contracts, v2_contracts = _build_benchmark_suites(n)

    t0 = time.perf_counter()
    batch_report = lint_contracts(v1_contracts, config=LintConfig())
    t1 = time.perf_counter()

    draft_reports = [check_draft2020_12_compatibility(c, require_meta_schema=True) for c in v1_contracts]
    t2 = time.perf_counter()

    diff_report = diff_contract_batches(v1_contracts, v2_contracts)
    t3 = time.perf_counter()

    fuzz_suites = [generate_fuzz_payloads(c, max_cases=16, seed=i) for i, c in enumerate(v1_contracts)]
    t4 = time.perf_counter()

    lint_ms = round((t1 - t0) * 1000.0, 3)
    draft_ms = round((t2 - t1) * 1000.0, 3)
    diff_ms = round((t3 - t2) * 1000.0, 3)
    fuzz_ms = round((t4 - t3) * 1000.0, 3)
    total_ms = round((t4 - t0) * 1000.0, 3)
    tools_per_sec = round(n / max((t4 - t0), 1e-9), 2)

    return BenchmarkReceipt(
        num_tools=n,
        lint_ms=lint_ms,
        draft2020_ms=draft_ms,
        diff_ms=diff_ms,
        fuzz_ms=fuzz_ms,
        total_ms=total_ms,
        tools_per_sec=tools_per_sec,
        total_fuzz_cases=sum(s.total_cases for s in fuzz_suites),
        lint_passed_tools=batch_report.passed_tools,
        draft2020_compatible_tools=sum(1 for r in draft_reports if r.compatible),
        breaking_changes_detected=diff_report.breaking_count,
    )
