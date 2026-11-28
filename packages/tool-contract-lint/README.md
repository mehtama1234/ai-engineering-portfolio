# tool-contract-lint

Static validator for JSON tool schemas that checks required fields, numeric/string/array bounds, default value consistency, side-effect declarations, JSON Schema Draft-2020-12 compatibility, v1-to-v2 breaking-change diffs, and adversarial fuzz payload generation. Zero external runtime dependencies (Python 3.10+ standard library only).

## Installation

```bash
pip install -e packages/tool-contract-lint
```

## CLI Usage

Run on built-in sample contracts:

```bash
tool-contract-lint --demo
```

Lint a JSON file containing a single contract, a list of contracts, or a `{"tools": [...]}` bundle:

```bash
tool-contract-lint path/to/tools.json
tool-contract-lint --strict path/to/tools.json
```

Run the deterministic scale benchmark and print JSON timing receipts:

```bash
tool-contract-lint --bench
tool-contract-lint --bench --bench-tools 100
```

## Python API

- `lint_contract` / `lint_contracts`: validate required fields, bounds, defaults, nesting depth, and side-effect declarations.
- `check_draft2020_12_compatibility`: verify Draft-2020-12 `$schema`, `$defs`, `prefixItems`, `$ref` pointer resolution, and flag deprecated Draft-04/07 keywords (`definitions`, `dependencies`, `additionalItems`, boolean `exclusiveMinimum`/`exclusiveMaximum`, array-form `items`).
- `diff_tool_contracts` / `diff_contract_batches`: classify v1-to-v2 schema evolutions into breaking (`BRK*`) and non-breaking (`NON*`) changes across types, bounds, enums, defaults, required fields, and side effects.
- `generate_fuzz_payloads`: deterministically synthesize valid baselines plus boundary, type-confusion, null-injection, overflow, enum-violation, and injection-probe payloads per tool.
- `run_benchmark`: execute the built-in scale benchmark across all four stages and return a `BenchmarkReceipt`.

## Example Output

```json
{
  "duplicate_names": [],
  "failed_tools": 1,
  "passed": false,
  "passed_tools": 1,
  "reports": [
    {
      "checked_fields": 2,
      "error_count": 0,
      "findings": [],
      "passed": true,
      "tool_name": "search_tickets",
      "warning_count": 0
    }
  ],
  "total_tools": 2
}
```
