"""Unit, invariant, CLI, HTML/SVG hygiene, and Node.js Python<->JS parity tests for Track 3 (ToolBench Pass^k Lab)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
SCRIPTS_DIR = REPO_ROOT / "scripts"
for p in (str(SRC_DIR), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from build_site import page_shell
from toolbench_page import build_toolbench_html, render_toolbench_page

from ai_jobs.toolbench_lab import (
    ARCH_CATALOG,
    ARCH_ORDER,
    DEFAULT_CONFIG,
    FAULT_CATALOG,
    FAULT_ORDER,
    RECEIPT_PATH,
    SCHEMA_VERSION,
    SUITE_NAME,
    WORKFLOW_CATALOG,
    WORKFLOW_ORDER,
    list_toolbench_catalog,
    load_or_run_receipt,
    run_toolbench_suite,
    sign_receipt,
    simulate_toolbench,
    verify_receipt,
)
from ai_jobs.toolbench_lab import (
    main as toolbench_main,
)

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
    "synergy",
    "game-changer",
    "cutting-edge",
    "next-gen",
)


class _HtmlInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self.text_chunks: list[str] = []
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip_depth += 1
        attr_map = dict(attrs)
        if tag == "link" and attr_map.get("href"):
            self.refs.append(("link", attr_map["href"] or ""))
        if tag in ("script", "img") and attr_map.get("src"):
            self.refs.append((tag, attr_map["src"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.text_chunks.append(data)


def test_catalog_and_deep_copy_immutability():
    listed = list_toolbench_catalog()
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "agentic-toolbench-passk-reliability-lab"
    assert RECEIPT_PATH.name == "toolbench_receipt.json"

    assert tuple(listed["arch_order"]) == ARCH_ORDER
    assert set(listed["architectures"].keys()) == {
        "naive_zero_shot",
        "retry_with_stderr",
        "strict_schema_fsm",
        "idempotent_sandbox_verify",
        "verifiable_reward_rl_policy",
    }
    assert set(listed["workflows"].keys()) == {
        "refund_ledger_tx",
        "k8s_canary_rollback",
        "sql_analytics_query",
        "crm_bulk_patch",
        "ci_release_hotfix",
    }
    assert set(listed["fault_profiles"].keys()) == {
        "clean_api",
        "schema_drift_nulls",
        "transient_429_503",
        "prompt_injection_tool_output",
    }

    # Mutating returned copies must not mutate module constants
    listed["architectures"]["naive_zero_shot"]["base_step_success"] = 0.01
    listed["workflows"]["refund_ledger_tx"]["mutation_side_effect_weight"] = 0.0
    listed["fault_profiles"]["clean_api"]["schema_drift_load"] = 0.99
    listed["default_config"]["trials_k"] = 99
    assert ARCH_CATALOG["naive_zero_shot"]["base_step_success"] == 0.905
    assert WORKFLOW_CATALOG["refund_ledger_tx"]["mutation_side_effect_weight"] == 1.00
    assert FAULT_CATALOG["clean_api"]["schema_drift_load"] == 0.00
    assert DEFAULT_CONFIG["trials_k"] == 8


def test_full_grid_100_combinations_simulate_cleanly():
    count = 0
    for aid in ARCH_ORDER:
        for wid in WORKFLOW_ORDER:
            for fid in FAULT_ORDER:
                res = simulate_toolbench(
                    {"arch_id": aid, "workflow_id": wid, "fault_profile": fid}
                )
                count += 1
                m = res["metrics"]
                assert res["architecture"]["id"] == aid
                assert res["workflow"]["id"] == wid
                assert res["fault"]["id"] == fid
                assert 0.0 <= m["pass_hat_k"] <= m["pass_at_1"] <= m["pass_at_k"] <= 1.0
                assert 0.0 <= m["schema_fuzz_survival_pct"] <= 100.0
                assert 0.0 <= m["duplicate_side_effect_risk_pct"] <= 100.0
                assert 0.0 < m["verifier_reward_precision"] <= 1.0
                assert m["mean_cost_per_verified_task_usd"] > 0.0
                assert len(res["k_curve"]) == 16
                assert len(res["arch_comparison"]) == 5
                assert res["mode"] == "live_python_simulator"
    assert count == 100


def test_all_eight_toolbench_invariants_and_math_properties():
    receipt = run_toolbench_suite(write_receipt=False)
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])

    # Direct pass@k >= pass@1 >= pass^k and k=1 equality check
    sim_k1 = simulate_toolbench({"trials_k": 1})
    assert (
        sim_k1["metrics"]["pass_at_k"]
        == sim_k1["metrics"]["pass_at_1"]
        == sim_k1["metrics"]["pass_hat_k"]
    )
    sim_k16 = simulate_toolbench({"trials_k": 16})
    assert sim_k16["metrics"]["pass_at_k"] > sim_k16["metrics"]["pass_at_1"] > sim_k16["metrics"]["pass_hat_k"]

    # Strict schema FSM + idempotency cuts duplicate side-effect risk to 0.0%
    fsm_safe = simulate_toolbench(
        {
            "arch_id": "strict_schema_fsm",
            "workflow_id": "refund_ledger_tx",
            "fault_profile": "transient_429_503",
            "idempotency_enforced": True,
        }
    )
    retry_unsafe = simulate_toolbench(
        {
            "arch_id": "retry_with_stderr",
            "workflow_id": "refund_ledger_tx",
            "fault_profile": "transient_429_503",
            "idempotency_enforced": False,
        }
    )
    assert fsm_safe["metrics"]["duplicate_side_effect_risk_pct"] == 0.0
    assert retry_unsafe["metrics"]["duplicate_side_effect_risk_pct"] > 20.0
    assert retry_unsafe["verdict"]["code"] == "FAIL_SIDE_EFFECT_RISK"

    # Deeper step chains strictly reduce single-shot reliability
    d2 = simulate_toolbench({"step_depth": 2})["metrics"]["pass_at_1"]
    d6 = simulate_toolbench({"step_depth": 6})["metrics"]["pass_at_1"]
    d12 = simulate_toolbench({"step_depth": 12})["metrics"]["pass_at_1"]
    assert d2 > d6 > d12 > 0.0

    # RLVR achieves highest pass^8 under prompt injection
    inj_scores = {
        aid: simulate_toolbench(
            {"arch_id": aid, "fault_profile": "prompt_injection_tool_output", "trials_k": 8}
        )["metrics"]["pass_hat_8"]
        for aid in ARCH_ORDER
    }
    assert inj_scores["verifiable_reward_rl_policy"] == max(inj_scores.values())


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_toolbench("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_toolbench({"unknown_key": 1})
    with pytest.raises(KeyError):
        simulate_toolbench({"arch_id": "unknown_arch"})
    with pytest.raises(KeyError):
        simulate_toolbench({"workflow_id": "unknown_workflow"})
    with pytest.raises(KeyError):
        simulate_toolbench({"fault_profile": "unknown_fault"})

    for bad_num in (float("nan"), float("inf"), float("-inf"), 10**400):
        with pytest.raises(ValueError):
            simulate_toolbench({"tool_error_rate": bad_num})

    for bad_range in (
        {"trials_k": 0},
        {"trials_k": 17},
        {"step_depth": 1},
        {"step_depth": 13},
        {"tool_error_rate": -0.01},
        {"tool_error_rate": 0.36},
    ):
        with pytest.raises(ValueError):
            simulate_toolbench(bad_range)

    for bad_type in (
        {"trials_k": True},
        {"trials_k": 4.5},
        {"step_depth": False},
        {"tool_error_rate": True},
        {"tool_error_rate": "0.1"},
        {"idempotency_enforced": "yes"},
        {"idempotency_enforced": 1},
    ):
        with pytest.raises(TypeError):
            simulate_toolbench(bad_type)


def test_receipt_sha256_signing_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    # Verify committed receipt exists and passes CLI --verify
    assert RECEIPT_PATH.exists()
    assert toolbench_main(["--verify"]) == 0

    out_file = tmp_path / "toolbench_receipt.json"
    assert toolbench_main(["--write", "--out", str(out_file)]) == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["architectures_total"] == 5
    assert receipt["workflows_total"] == 5
    assert receipt["fault_profiles_total"] == 4
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert len(receipt["signature"]) == 64

    # Deterministic SHA-256 signature
    out_file_2 = tmp_path / "toolbench_receipt_2.json"
    assert toolbench_main(["--write", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["signature"] == receipt["signature"]

    # CLI --verify --json passes on valid file
    capsys.readouterr()
    assert toolbench_main(["--verify", "--json", "--out", str(out_file)]) == 0
    ver_json = json.loads(capsys.readouterr().out)
    assert ver_json["verified"] is True
    assert ver_json["signature"] == receipt["signature"]

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["architectures_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert toolbench_main(["--verify", "--out", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert toolbench_main(["--verify", "--out", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken", encoding="utf-8")
    assert toolbench_main(["--verify", "--out", str(bad_json)]) == 1

    # --json default simulation output
    capsys.readouterr()
    assert toolbench_main(["--json"]) == 0
    sim_out = json.loads(capsys.readouterr().out)
    assert sim_out["architecture"]["id"] == DEFAULT_CONFIG["arch_id"]
    assert sim_out["workflow"]["id"] == DEFAULT_CONFIG["workflow_id"]

    # --list output
    capsys.readouterr()
    assert toolbench_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["architectures"]) == 5
    assert len(listed["workflows"]) == 5
    assert len(listed["fault_profiles"]) == 4

    # sign_receipt & load_or_run_receipt round-trip
    signed = sign_receipt({"a": 1, "b": "x"})
    assert verify_receipt(signed) is True
    assert verify_receipt({"signature": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["signature"] == receipt["signature"]


def test_render_toolbench_page_html_svg_zero_cliche_and_zero_external_assets():
    receipt = run_toolbench_suite(write_receipt=False)

    # Test render_toolbench_page(nav_fn, footer_fn)
    html_out = render_toolbench_page(
        lambda active="": f'<header class="sd-bar" data-active="{active}"><nav>Nav</nav></header>',
        lambda: '<footer class="sd-foot">Footer</footer>',
        receipt=receipt,
    )
    # Also test build_toolbench_html(page_shell)
    shell_out = build_toolbench_html(page_shell, receipt=receipt)

    for doc in (html_out, shell_out):
        assert 'fetch("runtime-mode.json")' in doc
        assert "assets/runtime-mode.json" not in doc
        assert "/api/toolbench/simulate" in doc
        assert "Everyday Mental Model" in doc
        assert "5-Rung Why-Ladder" in doc
        assert 'id="tb-svg-passk"' in doc
        assert 'id="tb-svg-arch"' in doc
        assert doc.count('<svg class="sd-svg"') >= 2
        assert "kit/tokens.css" in doc
        assert "var(--on-rust)" in doc
        assert receipt["signature"] in doc

        # Zero hardcoded hex colors inside inline SVGs
        svgs = re.findall(r"<svg\b[\s\S]*?</svg>", doc)
        assert len(svgs) >= 2
        for svg in svgs:
            assert not re.search(r"#[0-9a-fA-F]{3,8}\b", svg), (
                f"Found hardcoded hex color in inline SVG: {svg[:200]}"
            )

        for arch in ARCH_CATALOG.values():
            assert arch["name"] in doc
        for wf in WORKFLOW_CATALOG.values():
            assert wf["name"] in doc
        for flt in FAULT_CATALOG.values():
            assert flt["name"] in doc

        inspector = _HtmlInspector()
        inspector.feed(doc)
        visible_text = " ".join(inspector.text_chunks).lower()
        for cliche in BANNED_CLICHES:
            assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
                f"Found banned cliche '{cliche}' in toolbench page HTML"
            )
        for tag, ref in inspector.refs:
            if tag in ("link", "script", "img"):
                assert not ref.startswith(("http://", "https://")), (
                    f"Found external CDN asset <{tag}> {ref}"
                )


def test_python_and_js_toolbench_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = render_toolbench_page(
        lambda active="": "<header></header>",
        lambda: "<footer></footer>",
    )
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulateToolbenchStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulateToolbenchStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        dict(DEFAULT_CONFIG),
        {
            "arch_id": "naive_zero_shot",
            "workflow_id": "refund_ledger_tx",
            "fault_profile": "transient_429_503",
            "trials_k": 8,
            "step_depth": 6,
            "tool_error_rate": 0.12,
            "idempotency_enforced": False,
        },
        {
            "arch_id": "retry_with_stderr",
            "workflow_id": "crm_bulk_patch",
            "fault_profile": "schema_drift_nulls",
            "trials_k": 12,
            "step_depth": 9,
            "tool_error_rate": 0.05,
            "idempotency_enforced": False,
        },
        {
            "arch_id": "strict_schema_fsm",
            "workflow_id": "refund_ledger_tx",
            "fault_profile": "transient_429_503",
            "trials_k": 4,
            "step_depth": 5,
            "tool_error_rate": 0.15,
            "idempotency_enforced": True,
        },
        {
            "arch_id": "verifiable_reward_rl_policy",
            "workflow_id": "k8s_canary_rollback",
            "fault_profile": "prompt_injection_tool_output",
            "trials_k": 16,
            "step_depth": 10,
            "tool_error_rate": 0.20,
            "idempotency_enforced": True,
        },
        {
            "arch_id": "retry_with_stderr",
            "workflow_id": "sql_analytics_query",
            "fault_profile": "clean_api",
            "trials_k": 1,
            "step_depth": 2,
            "tool_error_rate": 0.0,
            "idempotency_enforced": False,
        },
        {
            "arch_id": "idempotent_sandbox_verify",
            "workflow_id": "ci_release_hotfix",
            "fault_profile": "schema_drift_nulls",
            "trials_k": 8,
            "step_depth": 12,
            "tool_error_rate": 0.35,
            "idempotency_enforced": False,
        },
    ]

    harness = (
        f"const ARCH_CATALOG = {json.dumps(ARCH_CATALOG)};\n"
        f"const WORKFLOW_CATALOG = {json.dumps(WORKFLOW_CATALOG)};\n"
        f"const FAULT_CATALOG = {json.dumps(FAULT_CATALOG)};\n"
        f"const ARCH_ORDER = {json.dumps(list(ARCH_ORDER))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulateToolbenchStatic(c));\n"
        "console.log(JSON.stringify(out));\n"
    )

    proc = subprocess.run(
        [node_bin, "-e", harness],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    js_results = json.loads(proc.stdout)
    assert len(js_results) == len(test_cases)

    for cfg, js_res in zip(test_cases, js_results):
        py_res = simulate_toolbench(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["verdict"]["code"] == py_res["verdict"]["code"]
        assert js_res["verdict"]["pass_all"] == py_res["verdict"]["pass_all"]

        for k, py_val in py_res["metrics"].items():
            js_val = js_res["metrics"][k]
            assert abs(js_val - py_val) <= 0.002, (
                f"Metric drift in {k} for {cfg}: py={py_val} vs js={js_val}"
            )

        assert len(js_res["k_curve"]) == len(py_res["k_curve"]) == 16
        for py_pt, js_pt in zip(py_res["k_curve"], js_res["k_curve"]):
            assert js_pt["k"] == py_pt["k"]
            for k in ("pass_at_k", "pass_hat_k", "divergence_gap"):
                assert abs(js_pt[k] - py_pt[k]) <= 0.002

        assert len(js_res["arch_comparison"]) == len(py_res["arch_comparison"]) == 5
        for py_a, js_a in zip(py_res["arch_comparison"], js_res["arch_comparison"]):
            assert js_a["arch_id"] == py_a["arch_id"]
            assert js_a["verdict"] == py_a["verdict"]
            for k in ("pass_at_1", "pass_hat_k", "schema_fuzz_survival_pct", "duplicate_side_effect_risk_pct"):
                assert abs(js_a[k] - py_a[k]) <= 0.02
