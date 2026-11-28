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
