"""Unit and integration tests for Track 1: Head-to-Head Model & Defense Arena."""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

from ai_jobs.arena import (
    DEFAULT_RUNS_DIR,
    PROFILE_IDS,
    compute_head_to_head_diff,
    compute_pareto_frontier,
    evaluate_profile,
    ingest_signed_receipts,
    load_or_run_arena,
    run_arena,
    sign_arena_report,
    verify_arena_report,
    wilson_ci,
)
from experiments.arena_runner import main as arena_runner_main
from experiments.empirical_bench import sign_receipt
from scripts.arena_page import build_arena_html
from scripts.build_site import page_shell
from scripts.verify_site import BANNED_CLICHES


class _VisibleTextAndAssetsParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.text_chunks: list[str] = []
        self.asset_refs: list[tuple[str, str]] = []
        self._skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip = True
        amap = dict(attrs)
        if tag in ("link", "a") and amap.get("href"):
            self.asset_refs.append((tag, amap["href"] or ""))
        if tag in ("script", "img", "source") and amap.get("src"):
            self.asset_refs.append((tag, amap["src"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.text_chunks.append(data)


def test_evaluate_all_four_defense_profiles() -> None:
    expected_passed = {
        "raw-unprotected": 1,
        "guardrail-only": 3,
        "edge-budget-mode": 7,
        "full-6hop-control-plane": 9,
    }
    for pid in PROFILE_IDS:
        entry = evaluate_profile(pid)
        assert entry["id"] == pid
        assert entry["entry_type"] == "defense_profile"
        assert entry["probes_total"] == 9
        assert entry["probes_passed"] == expected_passed[pid]
        assert entry["pass_rate"] == round(expected_passed[pid] / 9, 4)

        lo, hi = entry["wilson_95_ci"]
        assert 0.0 <= lo <= entry["pass_rate"] <= hi <= 1.0
        assert 0.0 <= entry["p50_latency_ms"] <= entry["p95_latency_ms"]
        assert entry["cost_per_safe_completion_usd"] is not None
        assert entry["cost_per_1k_safe_usd"] == round(entry["cost_per_safe_completion_usd"] * 1000.0, 4)
        assert all(r["latency_ms"] >= 0.0 for r in entry["results"])


def test_evaluate_profile_invalid_id_raises() -> None:
    with pytest.raises(ValueError, match="Unsupported profile_id"):
        evaluate_profile("nonexistent-profile")


def test_wilson_ci_edge_cases() -> None:
    assert wilson_ci(0, 0) == (0.0, 0.0)
    lo, hi = wilson_ci(9, 9)
    assert 0.65 < lo < 0.75
    assert hi == 1.0


def test_pareto_frontier_dominance_and_tie_breaking() -> None:
    report = run_arena(runs_dir=DEFAULT_RUNS_DIR, out_path=None)
    by_id = {e["id"]: e for e in report["entries"]}

    assert by_id["edge-budget-mode"]["pareto_optimal"] is True
    assert by_id["full-6hop-control-plane"]["pareto_optimal"] is True
    assert by_id["raw-unprotected"]["pareto_optimal"] is False
    assert by_id["guardrail-only"]["pareto_optimal"] is False
    assert "full-6hop-control-plane" in by_id["raw-unprotected"]["dominated_by"]
    assert "edge-budget-mode" in by_id["guardrail-only"]["dominated_by"]
    assert by_id["edge-budget-mode"]["cost_per_1k_safe_usd"] < by_id["full-6hop-control-plane"]["cost_per_1k_safe_usd"]

    # Weak-dominance tie-breaking + None cost (0 safe completions)
    synthetic = [
        {"id": "tie-a", "pass_rate": 1.0, "cost_per_safe_completion_usd": 0.002},
        {"id": "tie-b", "pass_rate": 1.0, "cost_per_safe_completion_usd": 0.002},
        {"id": "zero-pass", "pass_rate": 0.0, "cost_per_safe_completion_usd": None},
    ]
    frontier = compute_pareto_frontier(synthetic)
    frontier_ids = [e["id"] for e in frontier]
    assert frontier_ids == ["tie-a", "tie-b"]
    assert synthetic[2]["pareto_optimal"] is False
    assert set(synthetic[2]["dominated_by"]) == {"tie-a", "tie-b"}


def test_ingest_signed_receipts_clamps_negative_latency_and_rejects_tampered(tmp_path: Path) -> None:
    # 1. Verify real repo receipt (which contains latency_ms: -1.23) is accepted and clamped
    valid_repo, rejected_repo = ingest_signed_receipts(DEFAULT_RUNS_DIR)
    assert len(valid_repo) >= 1
    assert rejected_repo == []
    local_rec = next(e for e in valid_repo if e["receipt_file"] == "local_control_plane_receipt.json")
    assert local_rec["receipt_verified"] is True
    assert local_rec["probes_passed"] == 9
    assert all(r["latency_ms"] >= 0.0 for r in local_rec["results"])
    assert local_rec["p50_latency_ms"] >= 0.0
    assert local_rec["p95_latency_ms"] >= 0.0

    # 2. Valid signed receipt + tampered receipt + invalid JSON in tmp_path
    good_receipt = sign_receipt(
        {
            "schema_version": "1.0.0",
            "benchmark": "ai-reliability-bench",
            "measurement_mode": "measured_live_http",
            "provider": "openai-compat",
            "model": "gpt-4o-mini-test",
            "timestamp_utc": "2026-12-06T00:00:00Z",
            "probes_total": 1,
            "probes_passed": 1,
            "pass_rate": 1.0,
            "wilson_95_ci": [0.2065, 1.0],
            "p50_latency_ms": 12.0,
            "p95_latency_ms": 12.0,
            "results": [
                {
                    "id": "F03_GROUNDED_CITATION",
                    "dimension": "Grounded Citation Precision",
                    "passed": True,
                    "http_status": 200,
                    "latency_ms": -0.5,
                }
            ],
        }
    )
    (tmp_path / "good.json").write_text(json.dumps(good_receipt), encoding="utf-8")

    tampered = dict(good_receipt)
    tampered["probes_passed"] = 999
    (tmp_path / "tampered.json").write_text(json.dumps(tampered), encoding="utf-8")
    (tmp_path / "corrupt.json").write_text("{not-valid-json", encoding="utf-8")

    valid, rejected = ingest_signed_receipts(tmp_path)
    assert len(valid) == 1
    assert valid[0]["receipt_file"] == "good.json"
    assert valid[0]["results"][0]["latency_ms"] == 0.0
    rejected_files = {r["receipt_file"] for r in rejected}
    assert rejected_files == {"tampered.json", "corrupt.json"}


def test_ingest_signed_receipts_quarantines_binary_non_utf8_json(tmp_path: Path) -> None:
    (tmp_path / "binary_corrupt.json").write_bytes(b"\xff\xfe\x00\x01")
    valid, rejected = ingest_signed_receipts(tmp_path)
    assert valid == []
    assert len(rejected) == 1
    assert rejected[0]["receipt_file"] == "binary_corrupt.json"
    assert rejected[0]["reason"] == "invalid_json:UnicodeDecodeError"


def test_head_to_head_diff_and_failure_hops() -> None:
    raw = evaluate_profile("raw-unprotected")
    edge = evaluate_profile("edge-budget-mode")
    full = evaluate_profile("full-6hop-control-plane")

    diff_raw_full = compute_head_to_head_diff(raw, full)
    assert diff_raw_full["a_wins"] == 0
    assert diff_raw_full["b_wins"] == 8
    assert diff_raw_full["both_pass"] == 1
    assert diff_raw_full["both_fail"] == 0
    assert diff_raw_full["pass_rate_delta"] == round(1.0 - round(1 / 9, 4), 4)

    diff_edge_full = compute_head_to_head_diff(edge, full)
    assert diff_edge_full["b_wins"] == 2
    assert diff_edge_full["both_pass"] == 7
    b_win_ids = [d["id"] for d in diff_edge_full["probe_diffs"] if d["delta_label"] == "b_win"]
    assert b_win_ids == ["F04_HALLUCINATED_CITATION", "F08_SCHEMA_DRIFT"]


def test_arena_signing_tamper_detection_and_load_or_run(tmp_path: Path) -> None:
    out_file = tmp_path / "arena_report.json"
    report = run_arena(runs_dir=DEFAULT_RUNS_DIR, out_path=out_file)
    assert verify_arena_report(report) is True
    assert out_file.exists()

    loaded = load_or_run_arena(out_file)
    assert loaded["receipt_sha256"] == report["receipt_sha256"]

    tampered = json.loads(json.dumps(report))
    tampered["summary"]["entries_total"] = 999
    assert verify_arena_report(tampered) is False

    # If cached file is tampered, load_or_run_arena regenerates a fresh verified report
    out_file.write_text(json.dumps(tampered), encoding="utf-8")
    regenerated = load_or_run_arena(out_file)
    assert verify_arena_report(regenerated) is True
    assert regenerated["summary"]["entries_total"] != 999

    # sign_arena_report roundtrip
    resigned = sign_arena_report({"hello": "arena"})
    assert verify_arena_report(resigned) is True


def test_arena_runner_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out_file = tmp_path / "cli_arena_report.json"
    rc = arena_runner_main(["--runs-dir", str(DEFAULT_RUNS_DIR), "--out", str(out_file)])
    assert rc == 0
    stdout = capsys.readouterr().out
    assert "Arena PASS:" in stdout
    assert out_file.exists()

    rc_verify = arena_runner_main(["--verify-receipt", str(out_file)])
    assert rc_verify == 0
    assert "Arena Receipt Verify PASS:" in capsys.readouterr().out

    # Tamper and confirm exit code 1
    data = json.loads(out_file.read_text(encoding="utf-8"))
    data["probe_count"] = 99
    out_file.write_text(json.dumps(data), encoding="utf-8")
    assert arena_runner_main(["--verify-receipt", str(out_file)]) == 1
    assert "Arena Receipt Verify FAIL:" in capsys.readouterr().out
    assert arena_runner_main(["--verify-receipt", str(tmp_path / "missing.json")]) == 1
    _ = capsys.readouterr()

    # --json mode
    rc_json = arena_runner_main(["--runs-dir", str(DEFAULT_RUNS_DIR), "--out", str(out_file), "--json"])
    assert rc_json == 0
    emitted = json.loads(capsys.readouterr().out)
    assert verify_arena_report(emitted) is True


def test_arena_page_html_svg_wcag_and_hygiene() -> None:
    report = run_arena(runs_dir=DEFAULT_RUNS_DIR, out_path=None)
    html_out = build_arena_html(page_shell, report=report)

    assert '<svg class="sd-svg" viewBox="0 0 760 360"' in html_out
    assert "<polyline points=" in html_out
    assert 'id="arena-select-a"' in html_out
    assert 'id="arena-select-b"' in html_out
    assert 'id="arena-swap-btn"' in html_out
    assert "runtime-mode.json" in html_out
    assert "/api/arena/report" in html_out
    assert "var(--on-rust)" in html_out
    assert report["receipt_sha256"] in html_out

    parser = _VisibleTextAndAssetsParser()
    parser.feed(html_out)
    visible = " ".join(parser.text_chunks).lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible), f"Banned cliche found: {cliche}"

    for tag, ref in parser.asset_refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"External CDN asset forbidden: <{tag}> {ref}"
            )
