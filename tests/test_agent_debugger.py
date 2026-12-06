"""Tests for Track 2: Multi-Agent DAG Time-Machine & Fork-Replay Studio."""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
for p in (str(REPO_ROOT), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ai_jobs import agent_debugger
from scripts.agent_debugger_page import build_agent_debugger_html
from scripts.build_site import page_shell

BANNED_CLICHES = [
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
]

EXPECTED_WORKFLOW_NODES = {
    "planner_researcher_coder_verifier": ["planner", "researcher", "coder", "verifier"],
    "triage_sql_policy": ["triage", "sql_analyst", "policy_guard"],
    "incident_log_patcher": ["incident_commander", "log_miner", "patcher"],
    "support_rag_citation": ["support_router", "rag_retriever", "citation_auditor"],
    "release_redteam_canary": ["release_gate", "redteam", "canary_promoter"],
}


def test_list_workflows_returns_all_five_dags_with_checkpoints() -> None:
    workflows = agent_debugger.list_workflows()
    assert len(workflows) == 5
    by_id = {w["workflow_id"]: w for w in workflows}
    assert set(by_id.keys()) == set(EXPECTED_WORKFLOW_NODES.keys())

    required_cp_fields = {
        "node_id",
        "role",
        "order",
        "parents",
        "input_state",
        "output_state",
        "state_hash",
        "tokens",
        "cost_usd",
        "latency_ms",
        "status",
        "policy_decision",
        "model_tier",
        "prompt_guard",
        "trace_id",
        "forked",
    }

    for wf_id, expected_nodes in EXPECTED_WORKFLOW_NODES.items():
        wf = by_id[wf_id]
        assert wf["node_ids"] == expected_nodes
        nodes = wf["baseline"]["nodes"]
        assert [n["node_id"] for n in nodes] == expected_nodes
        for idx, cp in enumerate(nodes):
            assert required_cp_fields.issubset(cp.keys())
            assert cp["order"] == idx
            assert cp["forked"] is False
            assert re.fullmatch(r"[0-9a-f]{64}", cp["state_hash"])
            assert re.fullmatch(r"[0-9a-f]{32}", cp["trace_id"])


@pytest.mark.parametrize("workflow_id", list(EXPECTED_WORKFLOW_NODES.keys()))
def test_fork_replay_preserves_pre_fork_and_mutates_post_fork(workflow_id: str) -> None:
    spec = agent_debugger.WORKFLOW_BY_ID[workflow_id]
    df = spec["default_fork"]

    res1 = agent_debugger.replay_from_checkpoint(
        workflow_id,
        df["fork_node_id"],
        policy_mode=df["policy_mode"],
        model_tier=df["model_tier"],
        prompt_guard=df["prompt_guard"],
    )
    res2 = agent_debugger.replay_from_checkpoint(
        workflow_id,
        df["fork_node_id"],
        policy_mode=df["policy_mode"],
        model_tier=df["model_tier"],
        prompt_guard=df["prompt_guard"],
    )

    # Strict determinism
    assert json.dumps(res1, sort_keys=True) == json.dumps(res2, sort_keys=True)

    fork_idx = res1["fork_node_index"]
    assert fork_idx >= 1

    base_nodes = res1["baseline"]["nodes"]
    fork_nodes = res1["forked"]["nodes"]
    assert len(base_nodes) == len(fork_nodes) == len(res1["node_diffs"])

    # Pre-fork nodes MUST be preserved verbatim
    for idx in range(fork_idx):
        assert fork_nodes[idx]["forked"] is False
        assert fork_nodes[idx]["state_hash"] == base_nodes[idx]["state_hash"]
        assert fork_nodes[idx]["tokens"] == base_nodes[idx]["tokens"]
        assert fork_nodes[idx]["cost_usd"] == base_nodes[idx]["cost_usd"]
        assert fork_nodes[idx]["latency_ms"] == base_nodes[idx]["latency_ms"]
        assert fork_nodes[idx]["output_state"] == base_nodes[idx]["output_state"]
        diff = res1["node_diffs"][idx]
        assert diff["preserved"] is True
        assert diff["forked"] is False
        assert diff["changed"] is False
        assert diff["tokens_delta"] == 0
        assert diff["cost_delta_usd"] == 0.0
        assert diff["latency_delta_ms"] == 0.0

    # Post-fork nodes MUST be marked forked and at least one must change
    for idx in range(fork_idx, len(fork_nodes)):
        assert fork_nodes[idx]["forked"] is True
        assert res1["node_diffs"][idx]["forked"] is True
        assert res1["node_diffs"][idx]["preserved"] is False

    assert res1["summary_diff"]["pre_fork_hashes_identical"] is True
    assert res1["summary_diff"]["nodes_changed"] >= 1


def test_genuine_control_plane_policy_tier_and_guard_effects() -> None:
    # 1. Incident workflow: strict guard blocks indirect injection at log_miner -> skips patcher;
    #    forking with prompt_guard="off" lets log_miner and patcher execute with unguarded warning.
    inc = agent_debugger.replay_from_checkpoint(
        "incident_log_patcher",
        "log_miner",
        policy_mode="permissive",
        model_tier="primary-llm",
        prompt_guard="off",
    )
    assert inc["baseline"]["nodes"][1]["status"] == "blocked"
    assert inc["baseline"]["nodes"][2]["status"] == "skipped"
    assert inc["forked"]["nodes"][1]["status"] == "degraded"
    assert inc["forked"]["nodes"][1]["policy_decision"] == "unguarded_injection_exposure"
    assert inc["forked"]["nodes"][2]["status"] == "degraded"
    assert inc["forked"]["nodes"][2]["tokens"] > 0

    # 2. Triage SQL workflow: strict guard redacts PII; prompt_guard="off" leaks PII
    tri = agent_debugger.replay_from_checkpoint(
        "triage_sql_policy",
        "sql_analyst",
        policy_mode="strict",
        model_tier="primary-llm",
        prompt_guard="off",
    )
    assert tri["baseline"]["nodes"][1]["output_state"]["pii_redactions"] >= 1
    assert tri["forked"]["nodes"][1]["output_state"]["pii_redactions"] == 0
    assert tri["forked"]["nodes"][1]["policy_decision"] == "unguarded_pii_passthrough"

    # 3. Planner workflow: fallback-local under strict policy triggers VeriCite citation block
    pln = agent_debugger.replay_from_checkpoint(
        "planner_researcher_coder_verifier",
        "coder",
        policy_mode="strict",
        model_tier="fallback-local",
        prompt_guard="strict",
    )
    assert pln["forked"]["nodes"][2]["status"] == "blocked"
    assert pln["forked"]["nodes"][2]["policy_decision"] == "vericite_blocked_ungrounded_citation"
    assert pln["forked"]["nodes"][3]["status"] == "skipped"


def test_replay_from_checkpoint_validates_inputs() -> None:
    with pytest.raises(KeyError):
        agent_debugger.replay_from_checkpoint("unknown_workflow", "planner")

    with pytest.raises(ValueError):
        agent_debugger.replay_from_checkpoint("triage_sql_policy", "nonexistent_node")

    with pytest.raises(ValueError):
        agent_debugger.replay_from_checkpoint(
            "triage_sql_policy", "triage", policy_mode="invalid_mode"
        )

    with pytest.raises(ValueError):
        agent_debugger.replay_from_checkpoint(
            "triage_sql_policy", "triage", model_tier="gpt-99"
        )

    with pytest.raises(ValueError):
        agent_debugger.replay_from_checkpoint(
            "triage_sql_policy", "triage", prompt_guard="yolo"
        )


def test_receipt_signing_verification_and_tamper_detection(tmp_path: Path) -> None:
    out_file = tmp_path / "agent_debugger_receipt.json"
    receipt = agent_debugger.verify_agent_debugger_suite(out_path=out_file)
    assert out_file.exists()
    assert receipt["schema_version"] == "1.0.0"
    assert receipt["workflows_total"] == 5
    assert receipt["workflows_verified"] == 5
    assert receipt["all_verified"] is True
    assert re.fullmatch(r"[0-9a-f]{64}", receipt["receipt_sha256"])
    assert agent_debugger.verify_receipt(receipt) is True

    # Tamper detection
    tampered = json.loads(json.dumps(receipt))
    tampered["workflows_verified"] = 4
    assert agent_debugger.verify_receipt(tampered) is False
    assert agent_debugger.verify_receipt({"receipt_sha256": "short"}) is False

    # load_or_run_receipt loads valid receipt from disk
    loaded = agent_debugger.load_or_run_receipt(path=out_file)
    assert loaded["receipt_sha256"] == receipt["receipt_sha256"]


def test_cli_entrypoints(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    receipt_path = tmp_path / "cli_receipt.json"
    rc = agent_debugger.main(["--verify-all", "--out", str(receipt_path), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["all_verified"] is True
    assert receipt_path.exists()

    rc_verify = agent_debugger.main(["--verify-receipt", str(receipt_path), "--json"])
    assert rc_verify == 0
    verify_out = json.loads(capsys.readouterr().out)
    assert verify_out["valid"] is True

    # Tamper receipt and verify CLI returns exit code 1
    tampered = json.loads(receipt_path.read_text(encoding="utf-8"))
    tampered["all_verified"] = False
    receipt_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert agent_debugger.main(["--verify-receipt", str(receipt_path)]) == 1
    capsys.readouterr()

    # Missing file returns exit code 1
    assert agent_debugger.main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1
    capsys.readouterr()

    # --list returns 5 workflows
    rc_list = agent_debugger.main(["--list", "--json"])
    assert rc_list == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed) == 5


def test_agent_debugger_page_html_rendering_and_guardrails() -> None:
    receipt = agent_debugger.load_or_run_receipt()
    html_out = build_agent_debugger_html(page_shell, receipt=receipt)

    # Structural & interactive checks
    assert "Multi-Agent DAG Debugger" in html_out
    assert '<svg class="sd-svg"' in html_out
    assert 'fetch("runtime-mode.json")' in html_out
    assert "/api/agent-debugger/replay" in html_out
    assert "Fork &amp; Replay" in html_out
    assert receipt["receipt_sha256"] in html_out
    for wf_id in EXPECTED_WORKFLOW_NODES:
        assert wf_id in html_out

    # WCAG primary button contrast rule present
    assert "background:var(--rust); border-color:var(--rust); color:var(--on-rust);" in html_out

    # Zero external CDN assets
    assert not re.search(r'<link[^>]+href=["\']https?://', html_out, re.IGNORECASE)
    assert not re.search(r'<script[^>]+src=["\']https?://', html_out, re.IGNORECASE)
    assert not re.search(r'<img[^>]+src=["\']https?://', html_out, re.IGNORECASE)

    # Zero banned cliches in visible HTML text (excluding <script> and <style>)
    visible = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", html_out, flags=re.DOTALL | re.IGNORECASE)
    visible = re.sub(r"<[^>]+>", " ", visible).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible), f"Banned cliche found: {cliche}"


def test_agent_debugger_module_is_stdlib_only() -> None:
    src_path = REPO_ROOT / "src/ai_jobs/agent_debugger.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    allowed_local = {"control_plane", "ai_jobs"}
    stdlib_names = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top in stdlib_names or top in allowed_local, f"Non-stdlib import: {top}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top in stdlib_names or top in allowed_local, f"Non-stdlib import: {top}"
