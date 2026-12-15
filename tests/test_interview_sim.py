"""Unit tests for the Adaptive 4-Round Staff AI Engineer Interview Loop Simulator."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
SCRIPTS_DIR = REPO_ROOT / "scripts"
SITE_DIR = REPO_ROOT / "site"
for _p in (str(SRC_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ai_jobs.interview_sim import (
    ROUNDS,
    SCENARIOS,
    canonical_sha256,
    get_naive_answers,
    get_public_interview_payload,
    get_staff_answers,
    grade_interview_loop,
    grade_request_payload,
    grade_scenario,
    main,
    sign_receipt,
    verify_interview_sim_suite,
    verify_receipt,
)
from build_site import page_shell
from interview_sim_page import build_interview_sim_html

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


def test_four_rounds_twelve_scenarios_structure() -> None:
    assert len(ROUNDS) == 4
    assert len(SCENARIOS) == 12
    round_ids = [r["id"] for r in ROUNDS]
    assert round_ids == [
        "round_1_arch",
        "round_2_incident",
        "round_3_security",
        "round_4_finops",
    ]
    for rid in round_ids:
        count = sum(1 for s in SCENARIOS if s["round_id"] == rid)
        assert count == 3, f"Expected 3 scenarios in {rid}, got {count}"
    ids = [s["id"] for s in SCENARIOS]
    assert ids == [f"INT-{i:02d}" for i in range(1, 13)]


def test_naive_baseline_zero_pass_and_staff_reference_all_pass() -> None:
    naive_res = grade_interview_loop(get_naive_answers(), candidate_name="Naive")
    assert naive_res["total_passed"] == 0
    assert naive_res["total_scenarios"] == 12
    assert naive_res["passed"] is False
    assert naive_res["verdict"] == "No Hire (Needs Remediation)"
    assert len(naive_res["remediation_plan"]) == 12
    assert "transcript_sha256" not in naive_res
    assert verify_receipt(naive_res)[0] is True

    staff_res = grade_interview_loop(get_staff_answers(), candidate_name="Staff")
    assert staff_res["total_passed"] == 12
    assert staff_res["score_pct"] == 100.0
    assert staff_res["passed"] is True
    assert staff_res["verdict"] == "Strong Hire (Principal)"
    assert staff_res["remediation_plan"] == []
    assert all(r["passed"] == 3 and r["total"] == 3 for r in staff_res["per_round"])
    assert "transcript_sha256" not in staff_res
    assert verify_receipt(staff_res)[0] is True


def test_public_payload_does_not_leak_staff_answers_or_passing_presets() -> None:
    payload = get_public_interview_payload()
    assert payload["rounds_total"] == 4
    assert payload["scenarios_total"] == 12
    serialized = json.dumps(payload)
    assert "staff_answer" not in serialized
    assert "naive_answer" not in serialized

    for sc in payload["scenarios"]:
        sid = sc["id"]
        assert not grade_scenario(sid, sc["initial_answer"])["passed"], (
            f"Initial answer for {sid} must not pass"
        )
        assert len(sc["presets"]) >= 2
        for preset in sc["presets"]:
            assert not grade_scenario(sid, preset["answer"])["passed"], (
                f"Public preset {preset['label']!r} for {sid} must not pass"
            )


def test_all_remediation_links_exist_on_disk_in_site() -> None:
    for sc in SCENARIOS:
        assert len(sc["remediation_links"]) >= 2
        for link in sc["remediation_links"]:
            href = link["href"]
            assert href.endswith(".html"), f"Unexpected href: {href}"
            assert "://" not in href, f"External href forbidden: {href}"
            target = SITE_DIR / href
            assert target.is_file(), f"Remediation link target missing on disk: {target}"


def test_per_round_gating_and_hire_bar_verdicts() -> None:
    # 10/12 with >= 2/3 in every round -> Hire (Staff)
    ans_staff_hire = get_staff_answers()
    ans_staff_hire["INT-01"] = get_naive_answers()["INT-01"]
    ans_staff_hire["INT-10"] = get_naive_answers()["INT-10"]
    res_hire = grade_interview_loop(ans_staff_hire)
    assert res_hire["total_passed"] == 10
    assert res_hire["passed"] is True
    assert res_hire["verdict"] == "Hire (Staff)"
    assert len(res_hire["remediation_plan"]) == 2

    # 10/12 but Round 3 has only 1/3 -> Lean / Developing (must NOT pass)
    ans_round_fail = get_staff_answers()
    ans_round_fail["INT-07"] = get_naive_answers()["INT-07"]
    ans_round_fail["INT-08"] = get_naive_answers()["INT-08"]
    res_lean = grade_interview_loop(ans_round_fail)
    assert res_lean["total_passed"] == 10
    assert res_lean["passed"] is False
    assert res_lean["verdict"] == "Lean / Developing"
    # Lowest-scoring round (Round 3) must appear first in adaptive remediation plan
    assert res_lean["remediation_plan"][0]["round_id"] == "round_3_security"

    # 5/12 -> No Hire (Needs Remediation)
    ans_low = get_naive_answers()
    for sid in ("INT-01", "INT-04", "INT-07", "INT-10", "INT-11"):
        ans_low[sid] = get_staff_answers()[sid]
    res_low = grade_interview_loop(ans_low)
    assert res_low["total_passed"] == 5
    assert res_low["passed"] is False
    assert res_low["verdict"] == "No Hire (Needs Remediation)"


def test_grade_request_payload_validation_and_malformed_inner_fields() -> None:
    # Valid single-scenario request
    single = grade_request_payload(
        {"scenario_id": "INT-01", "answer": get_staff_answers()["INT-01"]}
    )
    assert single["scenario_id"] == "INT-01"
    assert single["passed"] is True

    # Valid full-loop request
    full = grade_request_payload(
        {
            "answers": get_staff_answers(),
            "candidate_name": "Principal Candidate",
            "elapsed_sec": 600,
        }
    )
    assert full["passed"] is True
    assert full["verdict"] == "Strong Hire (Principal)"

    # Malformed/unhashable inner fields must fail checks cleanly without raising
    malformed = grade_request_payload(
        {
            "scenario_id": "INT-02",
            "answer": {
                "retrieval_mode": ["hybrid_rrf"],
                "filter_strategy": {"nested": "pre_filter_bitmask"},
                "hnsw_ef_search": True,
                "reranker_top_k": float("inf"),
            },
        }
    )
    assert malformed["passed"] is False
    assert malformed["checks_passed"] == 0

    # Invalid top-level inputs must raise ValueError / TypeError / KeyError for HTTP 400
    with pytest.raises(ValueError):
        grade_request_payload("not-a-dict")
    with pytest.raises(ValueError):
        grade_request_payload({})
    with pytest.raises(KeyError):
        grade_request_payload({"scenario_id": "INT-99", "answer": {}})
    with pytest.raises(ValueError):
        grade_request_payload({"scenario_id": "INT-01", "answer": ["bad"]})
    with pytest.raises(ValueError):
        grade_request_payload({"answers": ["not-a-dict"]})
    with pytest.raises(KeyError):
        grade_request_payload({"answers": {"INT-99": {}}})
    with pytest.raises(TypeError):
        grade_request_payload({"answers": {"INT-01": "not-a-dict"}})
    with pytest.raises(ValueError):
        grade_request_payload({"answers": {}, "elapsed_sec": True})
    with pytest.raises(ValueError):
        grade_request_payload({"answers": {}, "elapsed_sec": -5.0})
    with pytest.raises(ValueError):
        grade_request_payload({"answers": {}, "elapsed_sec": float("nan")})
    with pytest.raises(ValueError):
        grade_request_payload({"answers": {}, "elapsed_sec": 10**500})
    with pytest.raises(ValueError):
        grade_request_payload({"answers": {}, "candidate_name": "x" * 121})

    # Large JSON integers (10**500) in inner fields must fail cleanly without OverflowError
    huge_int_01 = grade_request_payload(
        {
            "scenario_id": "INT-01",
            "answer": {
                "tensor_parallel": 10**500,
                "kv_cache_dtype": "fp8",
                "disaggregate_prefill_decode": True,
                "max_batch_tokens": 4096,
            },
        }
    )
    assert huge_int_01["passed"] is False

    huge_int_03 = grade_request_payload(
        {
            "scenario_id": "INT-03",
            "answer": {
                "quant_format": "awq_int4",
                "max_ram_gb": 10**500,
                "max_power_watts": 10**500,
                "offload_layers": 0,
            },
        }
    )
    assert huge_int_03["passed"] is False


def test_receipt_signing_tamper_detection_and_cli(tmp_path: Path) -> None:
    out_file = tmp_path / "interview_sim_receipt.json"
    receipt = verify_interview_sim_suite(write_receipt=True, out_path=out_file)
    assert out_file.is_file()
    assert receipt["status"] == "PASS"
    assert receipt["all_verified"] is True
    assert receipt["invariants_passed"] == receipt["invariants_total"] == 8
    assert receipt["naive_baseline_passed"] == 0
    assert receipt["staff_reference_passed"] == 12
    assert receipt["scenarios_total"] == 12
    assert receipt["rounds_total"] == 4
    assert "transcript_sha256" not in receipt
    assert len(receipt["receipt_sha256"]) == 64

    # Verify canonical hash matches command_center.py stripping rule
    body_only = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    assert canonical_sha256(body_only) == receipt["receipt_sha256"]
    assert verify_receipt(receipt)[0] is True

    # Tamper detection
    tampered = dict(receipt)
    tampered["naive_baseline_passed"] = 1
    assert verify_receipt(tampered)[0] is False

    # Reject transcript_sha256 if injected
    with_extra = sign_receipt({**body_only, "transcript_sha256": "0" * 64})
    assert verify_receipt(with_extra)[0] is False

    # CLI --verify-all & --verify-receipt
    assert main(["--verify-all", "--out", str(out_file)]) == 0
    assert main(["--verify-receipt", str(out_file)]) == 0

    tampered_path = tmp_path / "tampered.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    assert main(["--verify-receipt", str(tampered_path)]) == 1

    bad_json_path = tmp_path / "bad.json"
    bad_json_path.write_text("{not valid json", encoding="utf-8")
    assert main(["--verify-receipt", str(bad_json_path)]) == 1
    assert main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1


def test_html_render_hygiene_and_requirements() -> None:
    html_out = build_interview_sim_html(page_shell)
    assert "Adaptive Staff AI Interview Loop Simulator" in html_out
    assert 'id="isim-svg-scorecard"' in html_out
    assert 'id="isim-radar-poly"' in html_out
    assert 'class="sd-svg"' in html_out
    assert "runtime-mode.json" in html_out
    assert "/api/interview-sim/grade" in html_out
    assert "escHtml" in html_out
    assert "Everyday Mental Model" in html_out
    assert "border-left:4px solid var(--rust);" in html_out
    assert 'class="sd-strip"' in html_out

    # Zero external CDN assets (<link>, <script>, <img> with http:// or https://)
    assert not re.search(
        r'<(?:link|script|img)\b[^>]+(?:href|src)\s*=\s*["\']https?://',
        html_out,
        flags=re.IGNORECASE,
    )

    # Zero banned cliches in visible text (excluding <script> and <style>)
    visible = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", html_out, flags=re.IGNORECASE | re.DOTALL)
    visible_text = re.sub(r"<[^>]+>", " ", visible).lower()
    for cliche in BANNED_CLICHES:
        assert cliche not in visible_text, f"Banned cliche found in visible HTML: {cliche!r}"

    # Zero Staff answer leakage in embedded blueprint
    assert '"staff_answer"' not in html_out
    assert '"naive_answer"' not in html_out
