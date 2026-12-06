"""Unit and integration tests for Track 1: Autonomous Market Flywheel + Career OS."""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from urllib.error import HTTPError

import pytest

from ai_jobs.ats_ingestor import (
    CONTRACT_VERSION as INGESTOR_CONTRACT,
    build_fixture_payload,
    ingest_panel,
    load_matched_panel,
    main as ats_ingestor_main,
)
from ai_jobs.canonical_store import DEFAULT_DB_PATH
from ai_jobs.career_os import (
    CONTRACT_VERSION as CAREER_OS_CONTRACT,
    analyze_role_gap,
    export_career_os_bootstrap,
    main as career_os_main,
)
from ai_jobs.proof_passport import PASSPORT_PATH, REPO_ROOT
from ai_jobs.war_room import INCIDENTS as WAR_ROOM_INCIDENTS
from labs.grade import LABS as DEBUGGING_LABS
from scripts.build_site import page_shell
from scripts.career_os_page import build_career_os_html

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


# ---------------------------------------------------------------------------
# 1. Autonomous ATS Market Flywheel (`src/ai_jobs/ats_ingestor.py`)
# ---------------------------------------------------------------------------


def test_ats_ingestor_dry_run_plans_all_50_panel_sources_without_db_mutation(tmp_path: Path) -> None:
    report_path = tmp_path / "dry_run_report.json"
    db_path = tmp_path / "should_not_exist.sqlite"

    report = ingest_panel(mode="dry-run", db_path=db_path, report_out=report_path)

    assert report["contract"] == INGESTOR_CONTRACT
    assert report["mode"] == "dry-run"
    assert report["panel_size"] == 50
    assert report["planned_requests"] == 50
    assert report["paid_requests"] == 0
    assert report["db_mutated"] is False
    assert not db_path.exists()
    assert report_path.exists()
    assert set(report["provider_counts"].keys()) == {"ashby", "greenhouse", "lever"}
    assert sum(report["provider_counts"].values()) == 50


def test_ats_ingestor_fixture_mode_upserts_all_three_providers_and_deduplicates(tmp_path: Path) -> None:
    tmp_db = tmp_path / "flywheel_test.sqlite"
    orig_mtime = DEFAULT_DB_PATH.stat().st_mtime_ns

    # First run: all 50 panel sources (Greenhouse, Ashby, Lever) -> all new postings
    first = ingest_panel(mode="fixture", db_path=tmp_db, cycle_id="ci-cycle-001")
    assert first["mode"] == "fixture"
    assert first["boards_attempted"] == 50
    assert first["boards_succeeded"] == 50
    assert first["failures_count"] == 0
    assert first["captured_rows"] == 100
    assert first["new_postings"] == 100
    assert first["recurring_postings"] == 0
    assert first["market_deltas"]["postings_before"] == 0
    assert first["market_deltas"]["postings_after"] == 100
    assert first["market_deltas"]["net_new_postings"] == 100
    assert first["market_deltas"]["panel_coverage_after"] == 50
    assert len(first["market_deltas"]["theme_deltas"]) >= 5
    assert first["market_pulse"]["matched_panel"]["observed_companies"] == 50

    # Second run on same DB: URL deduplication turns all 100 into recurring postings
    second = ingest_panel(mode="fixture", db_path=tmp_db, cycle_id="ci-cycle-002")
    assert second["new_postings"] == 0
    assert second["recurring_postings"] == 100
    assert second["market_deltas"]["net_new_postings"] == 0

    # Verify runs table logged both executions
    conn = sqlite3.connect(str(tmp_db))
    try:
        runs = conn.execute("SELECT cycle_id, mode, new_postings, recurring_postings FROM runs ORDER BY rowid").fetchall()
    finally:
        conn.close()
    assert len(runs) == 2
    assert runs[0][0] == "ci-cycle-001" and runs[0][2] == 100
    assert runs[1][0] == "ci-cycle-002" and runs[1][3] == 100

    # Repo canonical DB must remain untouched
    assert DEFAULT_DB_PATH.stat().st_mtime_ns == orig_mtime


def test_ats_ingestor_live_mode_isolates_http_errors_with_mock_fetcher(tmp_path: Path) -> None:
    tmp_db = tmp_path / "live_mock.sqlite"
    panel = load_matched_panel()
    subset = panel["sources"][:3]

    def fake_fetcher(url: str):
        if subset[1]["board"] in url:
            raise HTTPError(url=url, code=503, msg="Service Unavailable", hdrs=None, fp=None)  # type: ignore[arg-type]
        for src in subset:
            if src["board"] in url:
                return build_fixture_payload(src["provider"], src["company"], src["board"], src["theme_id"])
        raise ValueError(f"Unexpected URL: {url}")

    report = ingest_panel(mode="live", db_path=tmp_db, max_boards=3, fetcher=fake_fetcher, cycle_id="live-test-1")
    assert report["mode"] == "live"
    assert report["boards_attempted"] == 3
    assert report["boards_succeeded"] == 2
    assert report["failures_count"] == 1
    assert report["failures"][0]["company"] == subset[1]["company"]
    assert report["new_postings"] == 4


def test_ats_ingestor_cli_dry_run_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    rc = ats_ingestor_main(["--mode", "dry-run"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "DRY-RUN PASS" in out
    assert "panel=50" in out


# ---------------------------------------------------------------------------
# 2. Role-to-Proof Gap Engine (`src/ai_jobs/career_os.py`)
# ---------------------------------------------------------------------------


def test_career_os_analyze_role_gap_against_389_company_corpus_and_passport() -> None:
    jd = (
        "Build vLLM inference serving, KV-cache optimization, RAG retrieval with citations, "
        "MCP agent guardrails, and automated CI eval gates."
    )
    res = analyze_role_gap(
        jd,
        title="Senior AI Infrastructure Engineer",
        db_path=DEFAULT_DB_PATH,
        passport_path=PASSPORT_PATH,
    )

    assert res["contract"] == CAREER_OS_CONTRACT
    assert res["target_title"] == "Senior AI Infrastructure Engineer"
    assert res["corpus_stats"]["unique_companies"] >= 389
    assert res["corpus_stats"]["unique_postings"] >= 3341
    assert 0.0 <= res["readiness_score_pct"] <= 100.0

    matrix = res["skill_gap_matrix"]
    assert len(matrix) >= 5
    assert any(row["corpus_company_count"] > 0 for row in matrix)
    for row in matrix:
        assert row["status"] in {"verified", "gap"}
        assert row["recommended_lab"] in {lab.lab_id for lab in DEBUGGING_LABS}
        assert row["recommended_war_room"] in {inc["id"] for inc in WAR_ROOM_INCIDENTS}

    # Verify exact 14-day sprint plan with valid lab & war-room IDs
    sprint = res["sprint_plan_14d"]
    assert len(sprint) == 14
    assert [item["day"] for item in sprint] == list(range(1, 15))
    valid_lab_ids = {lab.lab_id for lab in DEBUGGING_LABS}
    valid_wr_ids = {inc["id"] for inc in WAR_ROOM_INCIDENTS}
    lab_days = [d for d in sprint if d["artifact_type"] == "lab"]
    wr_days = [d for d in sprint if d["artifact_type"] == "war_room"]
    assert len(lab_days) == 7
    assert len(wr_days) == 5
    assert all(d["artifact_id"] in valid_lab_ids for d in lab_days)
    assert all(d["artifact_id"] in valid_wr_ids for d in wr_days)

    # Verify tailored resume links to real PROOF_PASSPORT.json hashes
    passport_raw = json.loads(PASSPORT_PATH.read_text(encoding="utf-8"))
    expected_merkle = passport_raw["attestation"]["merkle_root"]
    expected_claims = passport_raw["attestation"]["claims_sha256"]
    tr = res["tailored_resume"]
    assert tr["passport_verification"]["valid"] is True
    assert tr["passport_verification"]["merkle_root"] == expected_merkle
    assert tr["passport_verification"]["claims_sha256"] == expected_claims
    assert len(tr["bullets"]) >= 4
    assert all(b["merkle_root_short"] == expected_merkle[:12] for b in tr["bullets"])
    assert all(b["claims_sha256_short"] == expected_claims[:12] for b in tr["bullets"])


def test_career_os_candidate_skills_filter_marks_missing_skills_as_gap() -> None:
    jd = "Need vLLM inference serving, RAG retrieval with citations, and MCP agent guardrails."
    res = analyze_role_gap(
        jd,
        title="AI Platform Engineer",
        candidate_skills=["vllm_inference_serving"],
    )
    by_id = {row["skill_id"]: row for row in res["skill_gap_matrix"]}
    assert by_id["vllm_inference_serving"]["status"] == "verified"
    assert by_id["mcp_agent_guardrails"]["status"] == "gap"
    assert res["gap_skill_count"] >= 1
    assert res["readiness_score_pct"] < 100.0


def test_career_os_export_bootstrap_and_cli(capsys: pytest.CaptureFixture[str]) -> None:
    boot = export_career_os_bootstrap()
    assert boot["contract"] == "ai-jobs.career-os-bootstrap.v1"
    assert boot["corpus_stats"]["unique_companies"] >= 389
    assert len(boot["skills"]) >= 15
    assert len(boot["labs"]) == 10
    assert len(boot["war_room"]) == 8
    assert len(boot["sample_jds"]) >= 4

    rc = career_os_main(["--title", "Senior AI Infrastructure Engineer", "--jd", "vLLM serving and eval gates"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Career OS PASS" in out


# ---------------------------------------------------------------------------
# 3. Dual-Mode Career OS Page (`scripts/career_os_page.py`)
# ---------------------------------------------------------------------------


def test_career_os_page_html_hygiene_dual_mode_and_embedded_bootstrap() -> None:
    html_out = build_career_os_html(page_shell)

    # Zero banned cliches in visible text (strip script/style before checking)
    visible_text = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", html_out, flags=re.IGNORECASE | re.DOTALL)
    visible_text = re.sub(r"<[^>]+>", " ", visible_text)
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text, flags=re.IGNORECASE), (
            f"Found banned cliche {cliche!r} in career-os.html visible text"
        )

    # Zero external CDN links in <link>, <script>, <img>
    assert not re.search(r"<(link|script|img)\b[^>]*(?:href|src)=['\"]https?://", html_out, flags=re.IGNORECASE)

    # Dual-mode hooks & mobile-safe wrappers present
    assert 'fetch("runtime-mode.json")' in html_out
    assert "/api/career-os/analyze" in html_out
    assert 'class="sd-table-wrap"' in html_out

    # Valid embedded bootstrap JSON
    match = re.search(
        r'<script id="career-os-bootstrap" type="application/json">(.*?)</script>',
        html_out,
        flags=re.DOTALL,
    )
    assert match is not None
    embedded = json.loads(match.group(1).replace("<\\/", "</"))
    assert embedded["corpus_stats"]["unique_companies"] >= 389
    assert embedded["passport_summary"]["valid"] is True


# ---------------------------------------------------------------------------
# 4. Weekly Market Pulse Workflow (`.github/workflows/weekly-market-pulse.yml`)
# ---------------------------------------------------------------------------


def test_weekly_market_pulse_workflow_structure() -> None:
    wf_path = REPO_ROOT / ".github/workflows/weekly-market-pulse.yml"
    assert wf_path.exists()
    text = wf_path.read_text(encoding="utf-8")
    assert "schedule:" in text
    assert 'cron: "0 9 * * 4"' in text
    assert 'cron: "0 9 * * 1"' not in text
    assert "workflow_dispatch:" in text
    assert "ai_jobs.ats_ingestor" in text
    assert "ai_jobs.market_pulse" in text
    assert "scripts/build_site.py" in text
    assert "gh pr create" in text
    assert "git status --porcelain data/canonical/ reports/ site/" in text
    assert "git diff --quiet data/canonical/ reports/ site/" not in text

    # Verify non-collision with existing weekly-pulse.yml
    existing_wf = REPO_ROOT / ".github/workflows/weekly-pulse.yml"
    if existing_wf.exists():
        existing_crons = set(re.findall(r'cron:\s*"([^"]+)"', existing_wf.read_text(encoding="utf-8")))
        new_crons = set(re.findall(r'cron:\s*"([^"]+)"', text))
        assert existing_crons.isdisjoint(new_crons)


def test_ats_ingestor_isolates_malformed_payloads_without_crashing_batch(tmp_path: Path) -> None:
    from ai_jobs.ats_ingestor import normalize_ats_records

    for prov, bad_payload in [
        ("ashby", {"jobs": 42}),
        ("greenhouse", {"jobs": [1, 2, 3]}),
        ("ashby", {"jobs": [None]}),
        ("lever", [{"text": "AI Eng", "hostedUrl": "https://jobs.lever.co/x/1", "lists": "bad"}]),
    ]:
        with pytest.raises(ValueError):
            normalize_ats_records(prov, "BadCo", "badco", "T01", bad_payload)

    tmp_db = tmp_path / "malformed_live.sqlite"
    report = ingest_panel(
        mode="live",
        db_path=tmp_db,
        max_boards=3,
        fetcher=lambda _url: {"jobs": [123]},
        cycle_id="malformed-test-1",
    )
    assert report["boards_attempted"] == 3
    assert report["boards_succeeded"] == 0
    assert report["failures_count"] == 3
    assert len(report["failures"]) == 3


def test_career_os_large_jd_completes_fast_and_non_string_candidate_skills_safe() -> None:
    import time

    huge_jd = "Build vLLM inference serving and RAG retrieval. " * 10_000
    t0 = time.perf_counter()
    res = analyze_role_gap(huge_jd, title="Senior AI Infrastructure Engineer")
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 250.0, f"Large JD analysis too slow: {elapsed_ms:.1f}ms"
    assert len(res["skill_gap_matrix"]) >= 2

    mixed_res = analyze_role_gap(
        "Build vLLM inference serving and MCP agent guardrails.",
        title="AI Platform Engineer",
        candidate_skills=[None, 123, "vllm"],  # type: ignore[list-item]
    )
    by_id = {row["skill_id"]: row for row in mixed_res["skill_gap_matrix"]}
    assert by_id["vllm_inference_serving"]["status"] == "verified"
    assert by_id["mcp_agent_guardrails"]["status"] == "gap"


def test_career_os_page_dark_mode_badge_and_js_word_boundaries() -> None:
    html_out = build_career_os_html(page_shell)
    assert "@media (prefers-color-scheme: dark)" in html_out
    assert ':root[data-theme="dark"] .cos-badge--ok' in html_out
    assert "#9bd6af" in html_out
    assert 'k.length <= 3 && /^[a-z]+$/.test(k)' in html_out
    assert 'new RegExp("\\\\b" + k + "\\\\b")' in html_out
    assert ".sd-card .sd-btn:not(.sd-btn--rust)" in html_out
    assert "document.getElementById('sd-theme-toggle')" not in html_out


def test_career_os_huge_title_is_capped_and_fast() -> None:
    import time

    # Warm corpus cache first
    analyze_role_gap("vLLM inference serving", title="Warmup")
    huge_title = "AI Infrastructure vLLM Engineer " * 15_000  # ~480 KB
    t0 = time.perf_counter()
    res = analyze_role_gap("Build vLLM serving and RAG.", title=huge_title)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 100.0, f"Huge title analysis too slow: {elapsed_ms:.1f}ms"
    assert len(res["target_title"]) == 256


