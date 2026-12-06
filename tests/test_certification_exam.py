"""Tests for Staff AI Engineering Practical Capstone Exam (Track 2)."""
from __future__ import annotations

import copy
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(SRC_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from build_site import page_shell
from certification_page import build_certification_html

from ai_jobs import certification_exam as ce

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


class _VisibleTextAndAssetParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip = 0
        self.text_chunks: list[str] = []
        self.external_assets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip += 1
        attr_map = dict(attrs)
        if tag in ("link", "script", "img", "source"):
            url = attr_map.get("href") or attr_map.get("src") or ""
            if url.startswith(("http://", "https://", "//")):
                self.external_assets.append(f"<{tag}> {url}")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip > 0:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if self._skip == 0:
            self.text_chunks.append(data)


def test_public_payload_has_12_challenges_across_6_domains_and_no_answer_leak() -> None:
    payload = ce.get_exam_public_payload()
    assert payload["total_challenges"] == 12
    assert len(payload["domains"]) == 6
    assert len(payload["challenges"]) == 12

    counts_by_domain: dict[str, int] = {}
    ref_answers = ce.get_reference_answers()
    for ch in payload["challenges"]:
        assert "reference_answer" not in ch
        assert "wrong_answer" not in ch
        assert "initial_answer" in ch
        # Verify zero answer-key leakage: no preset may pass its challenge or match reference_answer
        for preset in ch.get("presets", []):
            assert preset["answer"] != ref_answers[ch["id"]], f"Reference leaked in preset of {ch['id']}"
            graded_preset = ce.grade_challenge(ch["id"], preset["answer"])
            assert graded_preset["passed"] is False, (
                f"Preset {preset['label']!r} in {ch['id']} passed the challenge (answer-key leak)"
            )
        counts_by_domain[ch["domain_id"]] = counts_by_domain.get(ch["domain_id"], 0) + 1

    # Submitting last preset of every challenge must NOT pass the exam
    last_preset_submission = {
        ch["id"]: ch["presets"][-1]["answer"]
        for ch in payload["challenges"]
        if ch.get("presets")
    }
    exploit_grade = ce.grade_exam(last_preset_submission)
    assert exploit_grade["passed"] is False
    assert exploit_grade["total_passed"] == 0

    assert len(counts_by_domain) == 6
    assert all(count == 2 for count in counts_by_domain.values())


def test_wrong_answers_score_0_of_12() -> None:
    wrong = ce.get_wrong_answers()
    assert len(wrong) == 12
    graded = ce.grade_exam(wrong, candidate_name="Broken Baseline")
    assert graded["total_passed"] == 0
    assert graded["total_challenges"] == 12
    assert graded["score_pct"] == 0.0
    assert graded["passed"] is False
    assert graded["tier"] == "Not Yet Certified"
    assert all(d["passed"] == 0 and d["total"] == 2 for d in graded["per_domain"])
    assert len(graded["receipt_sha256"]) == 64
    assert graded["transcript_sha256"] == graded["receipt_sha256"]
    assert ce.verify_certification_receipt(graded) is True


def test_reference_answers_score_12_of_12() -> None:
    ref = ce.get_reference_answers()
    assert len(ref) == 12
    graded = ce.grade_exam(ref, candidate_name="Principal Candidate", elapsed_sec=1420.5)
    assert graded["total_passed"] == 12
    assert graded["total_challenges"] == 12
    assert graded["score_pct"] == 100.0
    assert graded["passed"] is True
    assert graded["tier"] == "Principal AI Systems Distinction"
    assert all(d["passed"] == 2 and d["total"] == 2 and d["score_pct"] == 100.0 for d in graded["per_domain"])
    # Must self-verify directly without stripping transcript_sha256
    assert ce.verify_certification_receipt(graded) is True
    # Tampering transcript_sha256 must fail verification
    tampered_transcript = copy.deepcopy(graded)
    tampered_transcript["transcript_sha256"] = "0" * 64
    assert ce.verify_certification_receipt(tampered_transcript) is False


def test_partial_answers_exact_per_domain_scores_and_gating() -> None:
    # 10/12 passing with >= 1/2 in every domain -> Staff Certified
    answers = ce.get_reference_answers()
    wrong = ce.get_wrong_answers()
    answers["CERT-01"] = wrong["CERT-01"]  # serving_roofline -> 1/2
    answers["CERT-11"] = wrong["CERT-11"]  # canary_rollout -> 1/2

    graded = ce.grade_exam(answers, candidate_name="Staff Candidate")
    assert graded["total_passed"] == 10
    assert graded["score_pct"] == 83.3
    assert graded["passed"] is True
    assert graded["tier"] == "Staff AI Engineer Certified"

    by_dom = {d["domain_id"]: d for d in graded["per_domain"]}
    assert by_dom["serving_roofline"]["passed"] == 1
    assert by_dom["serving_roofline"]["score_pct"] == 50.0
    assert by_dom["canary_rollout"]["passed"] == 1
    assert by_dom["hybrid_rag"]["passed"] == 2
    assert by_dom["posttrain_kl"]["passed"] == 2
    assert by_dom["redteam_defense"]["passed"] == 2
    assert by_dom["p1_incident"]["passed"] == 2

    # 10/12 passing but 0/2 in one domain -> must NOT pass (domain floor gate)
    answers_zero_dom = ce.get_reference_answers()
    answers_zero_dom["CERT-09"] = wrong["CERT-09"]
    answers_zero_dom["CERT-10"] = wrong["CERT-10"]
    graded_fail = ce.grade_exam(answers_zero_dom)
    assert graded_fail["total_passed"] == 10
    assert graded_fail["passed"] is False
    by_dom_fail = {d["domain_id"]: d for d in graded_fail["per_domain"]}
    assert by_dom_fail["p1_incident"]["passed"] == 0


def test_invalid_inputs_raise_errors() -> None:
    with pytest.raises(KeyError):
        ce.grade_challenge("CERT-99", {})
    with pytest.raises(TypeError):
        ce.grade_challenge("CERT-01", "not-a-dict")  # type: ignore[arg-type]
    with pytest.raises(KeyError):
        ce.grade_exam({"CERT-99": {}})
    with pytest.raises(TypeError):
        ce.grade_exam("not-a-dict")  # type: ignore[arg-type]


def test_malformed_unhashable_and_boundary_inputs_never_crash() -> None:
    ref = ce.get_reference_answers()
    evil_values: list[object] = [[], {}, ["a"], {"k": "v"}, None, "", "bogus", True, False, 1.5, 123, float("inf"), float("nan")]
    for cid, template in ref.items():
        for field in template:
            for val in evil_values:
                mutated = copy.deepcopy(template)
                mutated[field] = val
                res = ce.grade_challenge(cid, mutated)
                assert isinstance(res, dict)
                assert res["challenge_id"] == cid

    # Specific rag_lab boundary ranges that previously crashed
    for bad_k in (1, 9, 101, 200):
        res = ce.grade_challenge("CERT-03", {"pipeline": "hybrid_rerank", "rrf_k": bad_k})
        assert res["passed"] is False

    for bad_cfg in (
        {"chunk_size": 250, "chunk_overlap": 10, "top_k": 5},
        {"chunk_size": 70, "chunk_overlap": 69, "top_k": 5},
        {"chunk_size": 70, "chunk_overlap": 60, "top_k": 5},
    ):
        res = ce.grade_challenge("CERT-04", bad_cfg)
        assert res["passed"] is False

    # CERT-05 missing or invalid lora_rank must fail (no silent default to 16)
    cert05_missing = {k: v for k, v in ref["CERT-05"].items() if k != "lora_rank"}
    assert ce.grade_challenge("CERT-05", cert05_missing)["passed"] is False
    for bad_rank in (None, "", "bogus", 1.5, True, False, [], {}):
        cert05_bad = {**ref["CERT-05"], "lora_rank": bad_rank}
        assert ce.grade_challenge("CERT-05", cert05_bad)["passed"] is False

    # CERT-10 non-list or non-str allowed_tools must fail cleanly
    for bad_tools in (123, True, 1.5, "kb_search", [123, "kb_search"]):
        res = ce.grade_challenge("CERT-10", {"allowed_tools": bad_tools, "require_hmac_token": True})
        assert res["passed"] is False

    # Malformed elapsed_sec must produce finite 0.0 and valid JSON
    for bad_elapsed in ("abc", None, float("inf"), float("nan"), -5.0, True, []):
        g = ce.grade_exam({}, elapsed_sec=bad_elapsed)  # type: ignore[arg-type]
        assert g["elapsed_sec"] == 0.0
        assert ce.verify_certification_receipt(g) is True


def test_signed_receipt_verification_and_tamper_detection(tmp_path: Path) -> None:
    receipt_file = tmp_path / "certification_receipt.json"
    receipt = ce.write_certification_receipt(output_path=receipt_file)
    assert receipt_file.exists()
    assert receipt["status"] == "PASS"
    assert receipt["wrong_baseline_passed"] == 0
    assert receipt["reference_suite_passed"] == 12
    assert ce.verify_certification_receipt(receipt) is True

    # Tamper with a score field -> must fail verification
    tampered = copy.deepcopy(receipt)
    tampered["wrong_baseline_passed"] = 1
    assert ce.verify_certification_receipt(tampered) is False

    # Tamper with signature -> must fail verification
    tampered_sig = copy.deepcopy(receipt)
    tampered_sig["receipt_sha256"] = "0" * 64
    assert ce.verify_certification_receipt(tampered_sig) is False

    # CLI verify-receipt returns 0 on valid, 1 on tampered or malformed JSON shapes
    assert ce.main(["--verify-receipt", str(receipt_file)]) == 0
    tampered_file = tmp_path / "tampered.json"
    tampered_file.write_text(json.dumps(tampered), encoding="utf-8")
    assert ce.main(["--verify-receipt", str(tampered_file)]) == 1

    list_file = tmp_path / "list.json"
    list_file.write_text("[1, 2, 3]", encoding="utf-8")
    assert ce.main(["--verify-receipt", str(list_file)]) == 1

    null_sha_file = tmp_path / "null_sha.json"
    null_sha_file.write_text(json.dumps({"receipt_sha256": None, "status": "PASS"}), encoding="utf-8")
    assert ce.main(["--verify-receipt", str(null_sha_file)]) == 1


def test_generated_html_structure_zero_cdn_zero_cliches_svg_and_webcrypto() -> None:
    receipt = ce.load_or_run_receipt()
    html_text = build_certification_html(page_shell, receipt=receipt)

    parser = _VisibleTextAndAssetParser()
    parser.feed(html_text)
    visible_text = " ".join(parser.text_chunks).lower()

    # Zero external CDN assets
    assert parser.external_assets == [], f"Found external assets: {parser.external_assets}"

    # Zero banned cliches in visible text
    for phrase in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(phrase)}\b", visible_text), f"Banned cliche found: {phrase!r}"

    # Inline SVG 6-domain scorecard
    assert '<svg class="sd-svg" id="cert-svg-scorecard"' in html_text
    for dom in ce.DOMAINS:
        assert f'id="svg-bar-{dom["id"]}"' in html_text
        assert f'id="svg-val-{dom["id"]}"' in html_text

    # All 12 challenges rendered
    for i in range(1, 13):
        assert f'id="card-CERT-{i:02d}"' in html_text

    # Dual-mode API + zero-404 static fallback + Web Crypto SHA-256 + pure-JS fallback
    assert "runtime-mode.json" in html_text
    assert "/api/cert/grade" in html_text
    assert "crypto.subtle.digest" in html_text
    assert "sha256Fallback" in html_text
    assert 'id="cert-download-transcript"' in html_text

    # DOM XSS mitigation: renderChallengeResult escapes c.check and c.detail via escHtml
    assert "function escHtml(" in html_text
    assert "${escHtml(c.check)}" in html_text
    assert "${escHtml(c.detail)}" in html_text

