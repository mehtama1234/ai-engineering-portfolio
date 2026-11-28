# agent-policy-box

Zero-dependency Python 3.10+ policy enforcement box for agent tool loops.

It enforces core runtime boundaries before any tool call executes:

1. **Default-deny tool allowlist** (`ToolSpec`): rejects any tool not explicitly registered, with optional per-tool call caps, strict argument key allowlists, and normalized path prefix blocks.
2. **Argument-bound write-approval gate** (`ApprovalToken`): blocks `write` and `exec` tools until a time-bounded, SHA-256 argument-bound token is presented (single-use by default).
3. **Hard step budget** (`max_steps`): caps total weighted steps consumed during a loop.
4. **Wall-clock / virtual-clock deadline** (`deadline_seconds`): rejects further calls once elapsed time passes the configured deadline, plus an optional circuit breaker on repeated denials.
5. **HMAC-SHA256 signed capability tokens** (`CapabilityTokenAuthority`, `CapabilityToken`): mints, encodes, revokes, and verifies constant-time HMAC-SHA256 signed capability tokens with subject, scope, tool, argument digest, TTL, and single-use replay protection.
6. **Per-tool token-bucket rate limiter** (`TokenBucketRateLimiter`, `RateLimitRule`): enforces deterministic burst capacity and continuous refill rates per tool, returning exact `retry_after_seconds` and supporting state snapshots.
7. **Human-approval pause/resume checkpoint serialization** (`CheckpointManager`, `ApprovalCheckpoint`): freezes a `PolicyBox`, pending `ToolCallRequest`, and optional rate limiter into a SHA-256 / HMAC-verified JSON checkpoint, then resumes cleanly after human approval or rejection.

## Installation

```bash
pip install -e packages/agent-policy-box
```

## CLI Usage

Run the built-in deterministic demonstration:

```bash
agent-policy-box --demo
```

Run the deterministic scale benchmark (JSON throughput receipts):

```bash
agent-policy-box --bench
```

Or without installing via `PYTHONPATH`:

```bash
PYTHONPATH=packages/agent-policy-box/src python -m agent_policy_box.cli --demo
PYTHONPATH=packages/agent-policy-box/src python -m agent_policy_box.cli --bench
```

## Example Output

```json
{
  "allowed_count": 2,
  "audit_log": [
    {
      "allowed": true,
      "code": "ALLOWED",
      "elapsed_seconds": 0.0,
      "reason": "Allowed tool 'read_file' (mode=read)",
      "remaining_seconds": 10.0,
      "step_index": 1,
      "steps_remaining": 2,
      "steps_used": 1,
      "timestamp": 1000.0,
      "tool_name": "read_file"
    },
    {
      "allowed": false,
      "code": "DENIED_UNKNOWN_TOOL",
      "elapsed_seconds": 1.5,
      "reason": "Tool 'shell_exec' is not in the default-deny allowlist",
      "remaining_seconds": 8.5,
      "step_index": 2,
      "steps_remaining": 2,
      "steps_used": 1,
      "timestamp": 1001.5,
      "tool_name": "shell_exec"
    }
  ],
  "deadline_seconds": 10.0,
  "denied_count": 3,
  "elapsed_seconds": 11.5,
  "max_steps": 3,
  "remaining_seconds": 0.0,
  "steps_remaining": 1,
  "steps_used": 2,
  "tool_call_counts": {
    "read_file": 1,
    "write_file": 1
  }
}
```
