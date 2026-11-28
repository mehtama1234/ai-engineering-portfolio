"""Tests for mcp_perm_proxy."""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from mcp_perm_proxy import (
    CapabilityProxy,
    ToolCallRequest,
    ToolSpec,
    build_demo_report,
    scope_matches,
)
from mcp_perm_proxy.cli import main


def _make_proxy() -> CapabilityProxy:
    return CapabilityProxy(
        signing_key="test-secret-key-001",
        tools=[
            ToolSpec(
                server="filesystem",
                tool="read_file",
                required_scopes=("fs:read",),
                risk_level="low",
                parameter_prefixes={"path": ("/workspace",)},
            ),
            ToolSpec(
                server="filesystem",
                tool="delete_file",
                required_scopes=("fs:delete",),
                risk_level="critical",
                parameter_prefixes={"path": ("/workspace",)},
                read_only=False,
            ),
            ToolSpec(
                server="github",
                tool="get_pr",
                required_scopes=("github:pr:read",),
                risk_level="low",
            ),
        ],
    )


def test_scope_matching_and_wildcard_guard() -> None:
    assert scope_matches("fs:read", "fs:read") is True
    assert scope_matches("fs:*", "fs:read") is True
    assert scope_matches("github:pr:*", "github:pr:read") is True
    assert scope_matches("*", "fs:read") is False
    assert scope_matches("fs:read", "fs:write") is False


def test_least_privilege_allow_and_secret_redaction() -> None:
    proxy = _make_proxy()
    token = proxy.issue_token(
        token_id="tok-1",
        client_id="agent-a",
        allowed_servers=("filesystem",),
        granted_scopes=("fs:read",),
        path_prefixes=("/workspace/docs",),
        max_risk="low",
        max_calls=2,
    )
    decision = proxy.evaluate(
        ToolCallRequest(
            request_id="r-1",
            client_id="agent-a",
            server="filesystem",
            tool="read_file",
            arguments={"path": "/workspace/docs/notes.md", "api_key": "secret-123"},
            timestamp=1700000100,
            token=token,
        )
    )
    assert decision.allowed is True
    assert decision.reason_code == "ALLOW"
    assert decision.remaining_calls == 1
    assert decision.sanitized_arguments["api_key"] == "[REDACTED]"
    assert proxy.verify_audit_chain() is True


def test_blocks_path_traversal_tampered_signature_and_confused_deputy() -> None:
    proxy = _make_proxy()
    token = proxy.issue_token(
        token_id="tok-2",
        client_id="agent-a",
        allowed_servers=("filesystem",),
        granted_scopes=("fs:read",),
        path_prefixes=("/workspace/docs",),
        max_risk="low",
        max_calls=5,
    )

    # Path traversal attempt
    traversal = proxy.evaluate(
        ToolCallRequest(
            request_id="r-trav",
            client_id="agent-a",
            server="filesystem",
            tool="read_file",
            arguments={"path": "/workspace/docs/../secrets/env.txt"},
            timestamp=1700000100,
            token=token,
        )
    )
    assert traversal.allowed is False
    assert traversal.reason_code == "PATH_OUT_OF_SCOPE"

    # Tampered signature
    tampered = replace(token, granted_scopes=("fs:read", "fs:delete"))
    bad_sig = proxy.evaluate(
        ToolCallRequest(
            request_id="r-sig",
            client_id="agent-a",
            server="filesystem",
            tool="read_file",
            arguments={"path": "/workspace/docs/a.md"},
            timestamp=1700000100,
            token=tampered,
        )
    )
    assert bad_sig.allowed is False
    assert bad_sig.reason_code == "INVALID_SIGNATURE"

    # Confused-deputy client mismatch
    mismatch = proxy.evaluate(
        ToolCallRequest(
            request_id="r-client",
            client_id="agent-b",
            server="filesystem",
            tool="read_file",
            arguments={"path": "/workspace/docs/a.md"},
            timestamp=1700000100,
            token=token,
        )
    )
    assert mismatch.allowed is False
    assert mismatch.reason_code == "CLIENT_MISMATCH"
    assert proxy.verify_audit_chain() is True


def test_attenuation_enforces_monotonic_narrowing() -> None:
    proxy = _make_proxy()
    parent = proxy.issue_token(
        token_id="tok-parent",
        client_id="agent-a",
        allowed_servers=("filesystem", "github"),
        granted_scopes=("fs:read", "github:pr:*"),
        path_prefixes=("/workspace/docs",),
        max_risk="medium",
        max_calls=4,
    )

    child = proxy.attenuate_token(
        parent,
        token_id="tok-child",
        allowed_servers=("filesystem",),
        granted_scopes=("fs:read",),
        path_prefixes=("/workspace/docs/public",),
        max_risk="low",
        max_calls=1,
    )
    assert proxy.verify_token(child) is True

    # Escalation attempts must fail
    with pytest.raises(ValueError, match="max_risk"):
        proxy.attenuate_token(parent, token_id="tok-bad-risk", max_risk="critical")

    with pytest.raises(ValueError, match="scope"):
        proxy.attenuate_token(
            parent, token_id="tok-bad-scope", granted_scopes=("fs:delete",)
        )

    with pytest.raises(ValueError, match="escapes parent prefixes"):
        proxy.attenuate_token(
            parent, token_id="tok-bad-path", path_prefixes=("/workspace/private",)
        )


def test_quota_exhaustion_and_explicit_deny() -> None:
    proxy = _make_proxy()
    token = proxy.issue_token(
        token_id="tok-quota",
        client_id="agent-a",
        allowed_servers=("filesystem", "github"),
        granted_scopes=("fs:read", "github:pr:read"),
        denied_tools=("github:get_pr",),
        max_risk="low",
        max_calls=1,
    )
    denied = proxy.evaluate(
        ToolCallRequest(
            request_id="r-deny",
            client_id="agent-a",
            server="github",
            tool="get_pr",
            arguments={"id": 42},
            timestamp=1700000100,
            token=token,
        )
    )
    assert denied.allowed is False
    assert denied.reason_code == "EXPLICIT_DENY"

    first = proxy.evaluate(
        ToolCallRequest(
            request_id="r-ok",
            client_id="agent-a",
            server="filesystem",
            tool="read_file",
            arguments={"path": "/workspace/README.md"},
            timestamp=1700000101,
            token=token,
        )
    )
    assert first.allowed is True
    assert first.remaining_calls == 0

    second = proxy.evaluate(
        ToolCallRequest(
            request_id="r-over",
            client_id="agent-a",
            server="filesystem",
            tool="read_file",
            arguments={"path": "/workspace/README.md"},
            timestamp=1700000102,
            token=token,
        )
    )
    assert second.allowed is False
    assert second.reason_code == "QUOTA_EXCEEDED"


def test_cli_demo_and_policy_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(["--demo"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["summary"]["total_requests"] == 4
    assert out["summary"]["allowed"] == 2
    assert out["summary"]["denied"] == 2
    assert out["summary"]["audit_chain_valid"] is True

    policy_path = tmp_path / "policy.json"
    policy_path.write_text(
        json.dumps(
            {
                "signing_key": "cli-test-signing-key",
                "tools": [
                    {
                        "server": "github",
                        "tool": "list_issues",
                        "required_scopes": ["github:issues:read"],
                        "risk_level": "low",
                    }
                ],
                "tokens": [
                    {
                        "token_id": "t1",
                        "client_id": "cli-agent",
                        "allowed_servers": ["github"],
                        "granted_scopes": ["github:issues:read"],
                        "max_risk": "low",
                        "max_calls": 2,
                    }
                ],
                "requests": [
                    {
                        "request_id": "req-cli-1",
                        "token_id": "t1",
                        "client_id": "cli-agent",
                        "server": "github",
                        "tool": "list_issues",
                        "arguments": {"repo": "org/app"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    rc2 = main(["--policy-file", str(policy_path)])
    assert rc2 == 0
    out2 = json.loads(capsys.readouterr().out)
    assert out2["summary"]["allowed"] == 1
    assert out2["decisions"][0]["reason_code"] == "ALLOW"

    # Verify module invocation as subprocess
    demo_report = build_demo_report()
    proc = subprocess.run(
        [sys.executable, "-m", "mcp_perm_proxy.cli", "--demo"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(proc.stdout) == demo_report


def test_jsonrpc_router_enforces_tenant_manifests_and_filters_tools_list() -> None:
    from mcp_perm_proxy import (
        MCP_TENANT_POLICY_DENIED,
        McpJsonRpcRouter,
        TenantScopeManifest,
    )

    proxy = _make_proxy()
    alpha = TenantScopeManifest(
        tenant_id="tenant-alpha",
        allowed_servers=("filesystem",),
        allowed_scopes=("fs:read",),
        path_prefixes=("/workspace/alpha",),
        max_risk="low",
        max_requests_per_session=10,
    )
    beta = TenantScopeManifest(
        tenant_id="tenant-beta",
        allowed_servers=("github",),
        allowed_scopes=("github:pr:read",),
        max_risk="low",
        max_requests_per_session=10,
    )
    router = McpJsonRpcRouter(proxy, manifests=[alpha, beta])
    router.register_handler(
        "filesystem",
        "read_file",
        lambda _srv, _tool, args: {"read_path": args["path"]},
    )

    tok_alpha = proxy.issue_token(
        token_id="tok-alpha",
        client_id="client-alpha",
        allowed_servers=("filesystem", "github"),
        granted_scopes=("fs:read", "github:pr:read"),
        path_prefixes=("/workspace",),
        max_risk="high",
        max_calls=10,
    )

    # tools/list must only expose tools permitted by tenant-alpha manifest
    list_resp = router.handle_message(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        tenant_id="tenant-alpha",
        client_id="client-alpha",
    )
    assert isinstance(list_resp, dict)
    listed_names = [t["name"] for t in list_resp["result"]["tools"]]
    assert listed_names == ["filesystem:read_file"]

    # Allowed tools/call executes handler and returns MCP content envelope
    ok_resp = router.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "filesystem:read_file",
                "arguments": {"path": "/workspace/alpha/report.md"},
            },
        },
        tenant_id="tenant-alpha",
        client_id="client-alpha",
        token=tok_alpha,
    )
    assert isinstance(ok_resp, dict)
    assert ok_resp["result"]["isError"] is False
    assert json.loads(ok_resp["result"]["content"][0]["text"]) == {
        "read_path": "/workspace/alpha/report.md"
    }

    # Even though tok_alpha grants github, tenant-alpha manifest blocks github
    cross_server = router.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "github:get_pr", "arguments": {"id": 99}},
        },
        tenant_id="tenant-alpha",
        client_id="client-alpha",
        token=tok_alpha,
    )
    assert isinstance(cross_server, dict)
    assert cross_server["error"]["code"] == MCP_TENANT_POLICY_DENIED
    assert cross_server["error"]["data"]["reason_code"] == "TENANT_SERVER_DENIED"

    # Cross-tenant path traversal blocked at tenant manifest boundary
    traversal = router.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "filesystem:read_file",
                "arguments": {"path": "/workspace/alpha/../beta/secrets.txt"},
            },
        },
        tenant_id="tenant-alpha",
        client_id="client-alpha",
        token=tok_alpha,
    )
    assert isinstance(traversal, dict)
    assert traversal["error"]["code"] == MCP_TENANT_POLICY_DENIED
    assert traversal["error"]["data"]["reason_code"] == "TENANT_PATH_DENIED"
    assert router.audit_log.verify_chain() is True


def test_argument_redaction_rules_and_jsonl_audit_tamper_detection(tmp_path: Path) -> None:
    from mcp_perm_proxy import (
        JsonlAuditLog,
        McpJsonRpcRouter,
        RedactionRule,
        TenantScopeManifest,
    )

    proxy = _make_proxy()
    audit_path = tmp_path / "audit.jsonl"
    audit_log = JsonlAuditLog(sink_path=audit_path)
    manifest = TenantScopeManifest(
        tenant_id="tenant-redaction",
        allowed_servers=("filesystem",),
        allowed_scopes=("fs:read",),
        path_prefixes=("/workspace/docs",),
        max_risk="low",
        redaction_rules=(
            RedactionRule(
                name="hash_email",
                value_patterns=(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",),
                mode="hash",
            ),
            RedactionRule(
                name="drop_cookie",
                key_patterns=(r"^session_cookie$",),
                mode="drop",
            ),
        ),
    )
    router = McpJsonRpcRouter(proxy, manifests=[manifest], audit_log=audit_log)
    token = proxy.issue_token(
        token_id="tok-red",
        client_id="client-red",
        allowed_servers=("filesystem",),
        granted_scopes=("fs:read",),
        path_prefixes=("/workspace/docs",),
        max_risk="low",
        max_calls=5,
    )

    raw_args = {
        "path": "/workspace/docs/info.md",
        "headers": {
            "authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.secret",
            "session_cookie": "sid=super-secret-cookie",
        },
        "notes": ["contact alice@example.com", "key sk-abc1234567890XYZ"],
    }
    resp = router.handle_message(
        {
            "jsonrpc": "2.0",
            "id": "red-1",
            "method": "tools/call",
            "params": {"name": "filesystem:read_file", "arguments": raw_args},
        },
        tenant_id="tenant-redaction",
        client_id="client-red",
        token=token,
    )
    assert isinstance(resp, dict)
    assert "result" in resp

    # Verify JSONL file on disk contains no raw secrets and validates hash chain
    raw_jsonl = audit_path.read_text(encoding="utf-8")
    assert "eyJhbGciOiJIUzI1NiJ9" not in raw_jsonl
    assert "super-secret-cookie" not in raw_jsonl
    assert "alice@example.com" not in raw_jsonl
    assert "sk-abc1234567890XYZ" not in raw_jsonl
    parsed_record = json.loads(raw_jsonl.splitlines()[0])
    assert "session_cookie" not in parsed_record["redacted_arguments"]["headers"]
    assert "drop_cookie:headers.session_cookie" in parsed_record["redactions_applied"]
    assert "sha256:" in raw_jsonl
    assert "[REDACTED_SECRET]" in raw_jsonl
    assert JsonlAuditLog.verify_jsonl(raw_jsonl) is True

    # Tampering with a single field must break hash-chain verification
    tampered_record = dict(parsed_record)
    tampered_record["allowed"] = False
    tampered_jsonl = json.dumps(tampered_record, sort_keys=True) + "\n"
    assert JsonlAuditLog.verify_jsonl(tampered_jsonl) is False


def test_jsonrpc_adversarial_parse_batch_and_quota_edge_cases() -> None:
    from mcp_perm_proxy import (
        JSONRPC_INVALID_REQUEST,
        JSONRPC_PARSE_ERROR,
        MCP_TENANT_POLICY_DENIED,
        MCP_TENANT_QUOTA_EXCEEDED,
        MCP_TENANT_UNAUTHORIZED,
        McpJsonRpcRouter,
        TenantScopeManifest,
    )

    proxy = _make_proxy()
    manifest = TenantScopeManifest(
        tenant_id="tenant-strict",
        allowed_servers=("filesystem",),
        allowed_scopes=("fs:read",),
        max_risk="low",
        max_requests_per_session=1,
        allow_batch=False,
    )
    router = McpJsonRpcRouter(proxy, manifests=[manifest])

    # Malformed JSON payload
    bad_json = router.handle_message(
        "{not-valid-json",
        tenant_id="tenant-strict",
        client_id="client-x",
    )
    assert isinstance(bad_json, dict)
    assert bad_json["error"]["code"] == JSONRPC_PARSE_ERROR

    # Empty batch rejected
    empty_batch = router.handle_message(
        [],
        tenant_id="tenant-strict",
        client_id="client-x",
    )
    assert isinstance(empty_batch, dict)
    assert empty_batch["error"]["code"] == JSONRPC_INVALID_REQUEST

    # Non-empty batch rejected when tenant manifest disables batches
    denied_batch = router.handle_message(
        [{"jsonrpc": "2.0", "id": 1, "method": "initialize"}],
        tenant_id="tenant-strict",
        client_id="client-x",
    )
    assert isinstance(denied_batch, dict)
    assert denied_batch["error"]["code"] == MCP_TENANT_POLICY_DENIED

    # Unknown tenant rejected
    unknown = router.handle_message(
        {"jsonrpc": "2.0", "id": 2, "method": "initialize"},
        tenant_id="ghost-tenant",
        client_id="client-x",
    )
    assert isinstance(unknown, dict)
    assert unknown["error"]["code"] == MCP_TENANT_UNAUTHORIZED

    # Tenant session quota enforced (max_requests_per_session=1)
    first_ok = router.handle_message(
        {"jsonrpc": "2.0", "id": 3, "method": "initialize"},
        tenant_id="tenant-strict",
        client_id="client-x",
    )
    assert isinstance(first_ok, dict)
    assert "result" in first_ok

    second_denied = router.handle_message(
        {"jsonrpc": "2.0", "id": 4, "method": "initialize"},
        tenant_id="tenant-strict",
        client_id="client-x",
    )
    assert isinstance(second_denied, dict)
    assert second_denied["error"]["code"] == MCP_TENANT_QUOTA_EXCEEDED
    assert router.audit_log.verify_chain() is True


def test_cli_bench_flag_and_receipt(capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(["--bench", "--bench-requests", "120"])
    assert rc == 0
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["benchmark"] == "mcp-perm-proxy-jsonrpc-router"
    assert receipt["requests"] == 120
    assert receipt["allowed"] == 60
    assert receipt["denied"] == 60
    assert receipt["redactions_applied"] > 0
    assert receipt["jsonl_lines"] == 120
    assert receipt["proxy_audit_chain_valid"] is True
    assert receipt["jsonl_audit_chain_valid"] is True
    assert receipt["elapsed_ms"] < 200.0

