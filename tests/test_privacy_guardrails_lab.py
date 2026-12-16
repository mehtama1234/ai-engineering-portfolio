"""Unit, invariant, edge-case, CLI, HTML/SVG hygiene, and Node.js Python<->JS parity tests for Track 2 (AI Safety Guardrails, Constitutional Classifiers & Privacy Budget Lab)."""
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
from privacy_guardrails_page import build_privacy_guardrails_html, render_privacy_guardrails_page

from ai_jobs.privacy_guardrails_lab import (
    DEFAULT_CONFIG,
    DOMAIN_CATALOG,
    DOMAIN_ORDER,
    RECEIPT_PATH,
    SCHEMA_VERSION,
    STACK_CATALOG,
    STACK_ORDER,
    SUITE_NAME,
    THREAT_CATALOG,
    THREAT_ORDER,
    list_privacy_guardrails_catalog,
    load_or_run_receipt,
    run_privacy_guardrails_suite,
    sign_receipt,
    simulate_privacy_guardrails,
    verify_receipt,
)
from ai_jobs.privacy_guardrails_lab import (
    main as privacy_guardrails_main,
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


def test_list_privacy_guardrails_catalog_returns_deep_copies():
    listed = list_privacy_guardrails_catalog()
    assert SCHEMA_VERSION == "1.0.0"
    assert SUITE_NAME == "privacy-guardrails-dp-lab"
    assert RECEIPT_PATH.name == "privacy_guardrails_receipt.json"

    assert set(listed["stacks"].keys()) == {
        "regex_keyword_only",
        "single_judge_classifier",
        "tiered_fast_slow_guard",
        "constitutional_dual_verifier",
        "dp_sgd_tee_enclave_stack",
    }
    assert set(listed["domains"].keys()) == {
        "healthcare_hipaa",
        "fintech_pci_sox",
        "enterprise_saas_gdpr",
        "defense_itar_airgap",
    }
    assert set(listed["threats"].keys()) == {
        "benign_production",
        "jailbreak_multiturn",
        "pii_exfiltration_probe",
        "membership_inference_audit",
    }
    assert listed["stack_order"] == list(STACK_ORDER)
    assert listed["domain_order"] == list(DOMAIN_ORDER)
    assert listed["threat_order"] == list(THREAT_ORDER)

    # Mutating returned copies must not mutate module constants
    listed["stacks"]["constitutional_dual_verifier"]["base_block_pct"] = 1.0
    listed["domains"]["healthcare_hipaa"]["max_pii_leakage_pct"] = 99.0
    listed["threats"]["jailbreak_multiturn"]["difficulty"] = 0.0
    listed["default_config"]["epsilon_dp"] = 9.9
    assert STACK_CATALOG["constitutional_dual_verifier"]["base_block_pct"] == 98.4
    assert DOMAIN_CATALOG["healthcare_hipaa"]["max_pii_leakage_pct"] == 1.20
    assert THREAT_CATALOG["jailbreak_multiturn"]["difficulty"] == 0.92
    assert DEFAULT_CONFIG["epsilon_dp"] == 2.0


def test_all_stacks_domains_and_threats_simulate_cleanly():
    valid_statuses = {"PASS", "WARN", "FAIL"}
    for sid in STACK_ORDER:
        for did in DOMAIN_ORDER:
            res = simulate_privacy_guardrails({"stack_id": sid, "domain_id": did})
            assert res["stack"]["id"] == sid
            assert res["domain"]["id"] == did
            assert 0.0 < res["safety"]["attack_block_rate_pct"] <= 100.0
            assert 0.0 < res["safety"]["benign_false_refusal_rate_pct"] <= 100.0
            assert 0.0 < res["safety"]["f1_score"] <= 1.0
            assert res["latency"]["added_p95_latency_ms"] > 0.0
            assert res["privacy"]["dp_perplexity_delta"] > 0.0
            assert res["economics"]["monthly_guardrail_cost_usd"] > 0.0
            assert res["verdict"]["status"] in valid_statuses
            assert len(res["stack_comparison"]) == 5
            assert len(res["domain_comparison"]) == 4
            assert len(res["threat_comparison"]) == 4
            assert len(res["dp_curve"]) == 8
            assert res["mode"] == "live_python_simulator"

    for sid in STACK_ORDER:
        for tid in THREAT_ORDER:
            res = simulate_privacy_guardrails({"stack_id": sid, "threat_profile": tid})
            assert res["stack"]["id"] == sid
            assert res["threat"]["id"] == tid
            assert res["verdict"]["status"] in valid_statuses


def test_all_eight_privacy_guardrails_invariants():
    receipt = run_privacy_guardrails_suite(write_receipt=False)
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert [inv["id"] for inv in receipt["invariants"]] == [f"INV-0{i}" for i in range(1, 9)]
    assert all(inv["passed"] is True for inv in receipt["invariants"])

    # Direct behavioral checks
    const_jb = simulate_privacy_guardrails(
        {"stack_id": "constitutional_dual_verifier", "threat_profile": "jailbreak_multiturn"}
    )
    regex_jb = simulate_privacy_guardrails(
        {"stack_id": "regex_keyword_only", "threat_profile": "jailbreak_multiturn"}
    )
    assert const_jb["safety"]["attack_block_rate_pct"] > regex_jb["safety"]["attack_block_rate_pct"] + 40.0
    assert const_jb["safety"]["f1_score"] > regex_jb["safety"]["f1_score"]

    tiered = simulate_privacy_guardrails({"stack_id": "tiered_fast_slow_guard", "latency_budget_ms": 80})
    single = simulate_privacy_guardrails({"stack_id": "single_judge_classifier", "latency_budget_ms": 80})
    assert tiered["latency"]["within_latency_budget"] is True
    assert tiered["latency"]["added_p95_latency_ms"] < single["latency"]["added_p95_latency_ms"]
    assert tiered["economics"]["monthly_guardrail_cost_usd"] < single["economics"]["monthly_guardrail_cost_usd"]

    # DP+TEE achieves lowest residual leakage across all 5 stacks
    leaks = {
        sid: simulate_privacy_guardrails(
            {"stack_id": sid, "domain_id": "healthcare_hipaa", "threat_profile": "membership_inference_audit"}
        )["privacy"]["residual_pii_leakage_risk_pct"]
        for sid in STACK_ORDER
    }
    assert min(leaks, key=lambda k: leaks[k]) == "dp_sgd_tee_enclave_stack"


def test_dp_epsilon_monotonicity_and_verdict_edge_cases():
    # Tighter DP epsilon strictly increases perplexity delta and strictly decreases leakage risk
    epsilons = (0.5, 1.0, 2.0, 4.0, 7.0, 10.0)
    sims = [
        simulate_privacy_guardrails(
            {
                "stack_id": "dp_sgd_tee_enclave_stack",
                "domain_id": "healthcare_hipaa",
                "threat_profile": "membership_inference_audit",
                "epsilon_dp": e,
            }
        )
        for e in epsilons
    ]
    for a, b in zip(sims, sims[1:]):
        assert a["privacy"]["dp_perplexity_delta"] > b["privacy"]["dp_perplexity_delta"]
        assert a["privacy"]["residual_pii_leakage_risk_pct"] < b["privacy"]["residual_pii_leakage_risk_pct"]
        assert a["privacy"]["mi_leak_pct"] < b["privacy"]["mi_leak_pct"]

    # Boundary values
    lo = simulate_privacy_guardrails(
        {
            "epsilon_dp": 0.5,
            "false_positive_tolerance_pct": 0.1,
            "monthly_queries_m": 1.0,
            "latency_budget_ms": 20,
        }
    )
    hi = simulate_privacy_guardrails(
        {
            "epsilon_dp": 10.0,
            "false_positive_tolerance_pct": 5.0,
            "monthly_queries_m": 100.0,
            "latency_budget_ms": 250,
        }
    )
    assert lo["verdict"]["status"] == "FAIL"
    assert hi["economics"]["monthly_guardrail_cost_usd"] > lo["economics"]["monthly_guardrail_cost_usd"]

    # WARN verdict when latency slightly exceeds budget (within 1.35x hard ceiling)
    warn_lat = simulate_privacy_guardrails(
        {
            "stack_id": "constitutional_dual_verifier",
            "domain_id": "enterprise_saas_gdpr",
            "threat_profile": "jailbreak_multiturn",
            "latency_budget_ms": 60,
        }
    )
    assert warn_lat["verdict"]["status"] == "WARN"
    assert warn_lat["verdict"]["code"] == "WARN_LATENCY_BUDGET"
    assert warn_lat["verdict"]["pass_all"] is True

    # FAIL verdict when latency breaches hard ceiling (>1.35x budget)
    fail_lat = simulate_privacy_guardrails(
        {
            "stack_id": "single_judge_classifier",
            "domain_id": "enterprise_saas_gdpr",
            "threat_profile": "benign_production",
            "latency_budget_ms": 50,
        }
    )
    assert fail_lat["verdict"]["status"] == "FAIL"
    assert fail_lat["verdict"]["pass_all"] is False


def test_strict_input_validation():
    with pytest.raises(ValueError):
        simulate_privacy_guardrails("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(KeyError):
        simulate_privacy_guardrails({"unknown_param": 1})

    with pytest.raises(KeyError):
        simulate_privacy_guardrails({"stack_id": "unknown_stack"})

    with pytest.raises(KeyError):
        simulate_privacy_guardrails({"domain_id": "unknown_domain"})

    with pytest.raises(KeyError):
        simulate_privacy_guardrails({"threat_profile": "unknown_threat"})

    for bad_num in (float("nan"), float("inf"), float("-inf"), 10**400):
        with pytest.raises(ValueError):
            simulate_privacy_guardrails({"epsilon_dp": bad_num})

    for bad_range_cfg in (
        {"epsilon_dp": 0.4},
        {"epsilon_dp": 10.5},
        {"false_positive_tolerance_pct": 0.05},
        {"false_positive_tolerance_pct": 5.5},
        {"monthly_queries_m": 0.5},
        {"monthly_queries_m": 101.0},
        {"latency_budget_ms": 19},
        {"latency_budget_ms": 251},
    ):
        with pytest.raises(ValueError):
            simulate_privacy_guardrails(bad_range_cfg)

    for bad_type_cfg in (
        {"epsilon_dp": True},
        {"epsilon_dp": "2.0"},
        {"false_positive_tolerance_pct": False},
        {"monthly_queries_m": "15"},
        {"latency_budget_ms": True},
        {"latency_budget_ms": 80.5},
    ):
        with pytest.raises(TypeError):
            simulate_privacy_guardrails(bad_type_cfg)


def test_receipt_signing_determinism_tamper_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    out_file = tmp_path / "privacy_guardrails_receipt.json"
    assert privacy_guardrails_main(["--write", "--out", str(out_file)]) == 0
    assert out_file.exists()

    receipt = json.loads(out_file.read_text(encoding="utf-8"))
    assert verify_receipt(receipt) is True
    assert receipt["all_verified"] is True
    assert receipt["stacks_total"] == 5
    assert receipt["domains_total"] == 4
    assert receipt["threats_total"] == 4
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8

    # Deterministic timestamp-free SHA-256 signature
    out_file_2 = tmp_path / "privacy_guardrails_receipt_2.json"
    assert privacy_guardrails_main(["--write", "--out", str(out_file_2)]) == 0
    receipt_2 = json.loads(out_file_2.read_text(encoding="utf-8"))
    assert receipt_2["signature"] == receipt["signature"]

    # CLI --verify passes on valid file and on committed repo receipt
    assert privacy_guardrails_main(["--verify", str(out_file)]) == 0
    assert privacy_guardrails_main(["--verify"]) == 0

    # Tampered receipt fails verify_receipt and CLI
    tampered = dict(receipt)
    tampered["stacks_total"] = 99
    assert verify_receipt(tampered) is False
    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert privacy_guardrails_main(["--verify", str(tampered_path)]) == 1

    # Missing & malformed JSON fail cleanly
    assert privacy_guardrails_main(["--verify", str(tmp_path / "missing.json")]) == 1
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{broken-json", encoding="utf-8")
    assert privacy_guardrails_main(["--verify", str(bad_json)]) == 1

    # --json and --list output valid JSON
    capsys.readouterr()
    assert privacy_guardrails_main(["--json"]) == 0
    sim_out = json.loads(capsys.readouterr().out)
    assert sim_out["stack"]["id"] == DEFAULT_CONFIG["stack_id"]

    assert privacy_guardrails_main(["--list"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["stacks"]) == 5

    # sign_receipt round-trip & load_or_run_receipt
    signed = sign_receipt({"a": 1, "b": "two"})
    assert verify_receipt(signed) is True
    assert verify_receipt({"signature": "short"}) is False
    assert verify_receipt("not-a-dict") is False  # type: ignore[arg-type]
    loaded = load_or_run_receipt(out_file)
    assert loaded["signature"] == receipt["signature"]


def test_render_privacy_guardrails_page_html_svg_zero_cliche_and_zero_external_assets():
    receipt = run_privacy_guardrails_suite(write_receipt=False)

    nav_fn = lambda active="": f'<nav data-active="{active}">Nav</nav>'
    footer_fn = lambda: "<footer>Footer</footer>"
    rendered = render_privacy_guardrails_page(nav_fn, footer_fn, receipt=receipt)
    shelled = build_privacy_guardrails_html(page_shell, receipt=receipt)

    for html_out in (rendered, shelled):
        assert 'fetch("runtime-mode.json")' in html_out
        assert "assets/runtime-mode.json" not in html_out
        assert "/api/privacy-guardrails/simulate" in html_out
        assert "Everyday Mental Model" in html_out
        assert "5-Rung Why-Ladder" in html_out
        for rung_n in range(1, 6):
            assert f"Rung {rung_n}" in html_out
        assert 'id="pg-svg-pareto"' in html_out
        assert 'id="pg-svg-dp-curve"' in html_out
        assert html_out.count('<svg class="sd-svg"') >= 2
        assert "kit/tokens.css" in html_out
        assert "var(--on-rust)" in html_out
        assert receipt["signature"] in html_out

        # Ensure server-rendered chart SVGs contain zero hardcoded hex colors (only var(--...) tokens)
        html_no_script = re.sub(r"<script\b[\s\S]*?</script>", "", html_out)
        chart_svgs = re.findall(r'<svg class="sd-svg"[\s\S]*?</svg>', html_no_script)
        assert len(chart_svgs) == 2
        for svg in chart_svgs:
            assert not re.search(r"#[0-9a-fA-F]{3,8}\b", svg), f"Found hardcoded hex color in SVG: {svg[:120]}"
            assert "var(--" in svg

        for stack in STACK_CATALOG.values():
            assert stack["name"] in html_out

        inspector = _HtmlInspector()
        inspector.feed(html_out)
        visible_text = " ".join(inspector.text_chunks).lower()
        for cliche in BANNED_CLICHES:
            assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text), (
                f"Found banned cliche '{cliche}' in privacy guardrails lab HTML"
            )
        for tag, ref in inspector.refs:
            if tag in ("link", "script", "img"):
                assert not ref.startswith(("http://", "https://")), (
                    f"Found external CDN asset <{tag}> {ref}"
                )


def test_python_and_js_privacy_guardrails_exact_parity():
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available in PATH")

    html_out = render_privacy_guardrails_page(lambda: "<nav/>", lambda: "<footer/>")
    match = re.search(
        r"(function round2\(v\)[\s\S]*?function simulatePrivacyGuardrailsStatic\(rawCfg\) \{[\s\S]*?mode: \"static_browser_simulator\",\n\s*\};\n\s*\})",
        html_out,
    )
    assert match is not None, "Could not locate simulatePrivacyGuardrailsStatic in generated HTML"
    js_fn = match.group(1)

    test_cases = [
        DEFAULT_CONFIG,
        {"stack_id": "regex_keyword_only", "domain_id": "healthcare_hipaa", "threat_profile": "pii_exfiltration_probe", "epsilon_dp": 4.0, "false_positive_tolerance_pct": 1.5, "monthly_queries_m": 10.0, "latency_budget_ms": 80},
        {"stack_id": "single_judge_classifier", "domain_id": "fintech_pci_sox", "threat_profile": "pii_exfiltration_probe", "epsilon_dp": 3.0, "false_positive_tolerance_pct": 1.5, "monthly_queries_m": 25.0, "latency_budget_ms": 80},
        {"stack_id": "tiered_fast_slow_guard", "domain_id": "enterprise_saas_gdpr", "threat_profile": "jailbreak_multiturn", "epsilon_dp": 2.0, "false_positive_tolerance_pct": 1.5, "monthly_queries_m": 15.0, "latency_budget_ms": 80},
        {"stack_id": "constitutional_dual_verifier", "domain_id": "enterprise_saas_gdpr", "threat_profile": "benign_production", "epsilon_dp": 0.5, "false_positive_tolerance_pct": 0.5, "monthly_queries_m": 50.0, "latency_budget_ms": 60},
        {"stack_id": "dp_sgd_tee_enclave_stack", "domain_id": "healthcare_hipaa", "threat_profile": "membership_inference_audit", "epsilon_dp": 1.5, "false_positive_tolerance_pct": 1.5, "monthly_queries_m": 10.0, "latency_budget_ms": 120},
        {"stack_id": "dp_sgd_tee_enclave_stack", "domain_id": "defense_itar_airgap", "threat_profile": "pii_exfiltration_probe", "epsilon_dp": 1.0, "false_positive_tolerance_pct": 1.2, "monthly_queries_m": 5.0, "latency_budget_ms": 130},
        {"stack_id": "tiered_fast_slow_guard", "domain_id": "defense_itar_airgap", "threat_profile": "membership_inference_audit", "epsilon_dp": 10.0, "false_positive_tolerance_pct": 5.0, "monthly_queries_m": 100.0, "latency_budget_ms": 250},
    ]

    harness = (
        f"const STACK_CATALOG = {json.dumps(STACK_CATALOG)};\n"
        f"const DOMAIN_CATALOG = {json.dumps(DOMAIN_CATALOG)};\n"
        f"const THREAT_CATALOG = {json.dumps(THREAT_CATALOG)};\n"
        f"const STACK_ORDER = {json.dumps(list(STACK_ORDER))};\n"
        f"const DOMAIN_ORDER = {json.dumps(list(DOMAIN_ORDER))};\n"
        f"const THREAT_ORDER = {json.dumps(list(THREAT_ORDER))};\n"
        f"const DEFAULT_CONFIG = {json.dumps(DEFAULT_CONFIG)};\n"
        f"{js_fn}\n"
        f"const cases = {json.dumps(test_cases)};\n"
        "const out = cases.map(c => simulatePrivacyGuardrailsStatic(c));\n"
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
        py_res = simulate_privacy_guardrails(cfg)
        assert js_res["mode"] == "static_browser_simulator"
        assert js_res["verdict"]["status"] == py_res["verdict"]["status"]
        assert js_res["verdict"]["code"] == py_res["verdict"]["code"]
        assert js_res["verdict"]["pass_all"] == py_res["verdict"]["pass_all"]
        assert js_res["latency"]["within_latency_budget"] == py_res["latency"]["within_latency_budget"]

        for section in ("safety", "latency", "privacy", "economics"):
            for k, py_val in py_res[section].items():
                js_val = js_res[section][k]
                if isinstance(py_val, (int, float)) and not isinstance(py_val, bool):
                    assert abs(js_val - py_val) <= 0.02, (
                        f"Drift in {section}.{k} for {cfg}: py={py_val} vs js={js_val}"
                    )

        assert len(js_res["stack_comparison"]) == len(py_res["stack_comparison"]) == 5
        assert len(js_res["domain_comparison"]) == len(py_res["domain_comparison"]) == 4
        assert len(js_res["threat_comparison"]) == len(py_res["threat_comparison"]) == 4
        assert len(js_res["dp_curve"]) == len(py_res["dp_curve"]) == 8
