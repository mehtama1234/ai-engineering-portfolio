# mcp-perm-proxy

Least-privilege capability proxy separating model clients from authorized MCP tool servers and scopes.

## What It Does

- Issues HMAC-SHA256 signed, time-bounded `CapabilityToken` credentials scoped to specific servers, tool scopes, risk ceilings, path prefixes, and call budgets.
- Supports monotonic capability attenuation (`attenuate_token`) so parent sessions can mint strictly narrower child tokens without privilege escalation.
- Evaluates every `ToolCallRequest` fail-closed against signature integrity, client identity binding, expiration, call quota, explicit deny lists, risk ceilings, scope matching, and normalized path prefix boundaries (blocking `..` traversal).
- Routes single and batched JSON-RPC 2.0 MCP requests (`initialize`, `tools/list`, `tools/call`) through `McpJsonRpcRouter`, enforcing per-tenant `TenantScopeManifest` server/scope/risk/path/quota boundaries and filtering `tools/list` per tenant.
- Applies declarative `RedactionRule` policies (`mask`, `hash`, `drop`) via `ArgumentRedactor` across nested argument keys and secret value patterns.
- Writes tamper-evident SHA-256 hash-chained records to `JsonlAuditLog` with standalone JSONL chain verification (`JsonlAuditLog.verify_jsonl`).

## Install

```bash
pip install -e packages/mcp-perm-proxy
```

Requires Python 3.10+ with zero external runtime dependencies.

## CLI Usage

Run the built-in demonstration scenario:

```bash
mcp-perm-proxy --demo
```

Evaluate a JSON policy and request bundle:

```bash
mcp-perm-proxy --policy-file path/to/policy.json
```

Run the deterministic multi-tenant JSON-RPC 2.0 router benchmark:

```bash
mcp-perm-proxy --bench
```

## Example Output

```json
{
  "summary": {
    "allowed": 2,
    "audit_chain_valid": true,
    "denied": 2,
    "total_requests": 4
  }
}
```
