# tool-contract-lint

Static validator for JSON tool schemas that checks required fields, numeric/string/array bounds, default value consistency, and side-effect declarations. Zero external runtime dependencies (Python 3.10+ standard library only).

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
