from __future__ import annotations

import json
from pathlib import Path

from ai_jobs.canonical_store import (
    CONTROLLED_TAXONOMY,
    DEFAULT_JSON_EXPORT,
    DEFAULT_MD_EXPORT,
    canonicalize_url,
    classify_theme,
    deduplicate_rows,
    export_canonical_artifacts,
    init_db,
    upsert_postings,
)


def test_canonicalize_url_strips_tracking_and_trailing_slash():
    u1 = "https://job-boards.greenhouse.io/arizeai/jobs/5818115004/?utm_source=linkedin&gh_src=abc"
    u2 = "https://job-boards.greenhouse.io/arizeai/jobs/5818115004"
    assert canonicalize_url(u1) == canonicalize_url(u2) == u2


def test_classify_theme_uses_word_boundaries():
    # 'three' contains 'hr', 'provider' contains 'ide' — must not misclassify as T15 or T03
    tid, _ = classify_theme("AI inference and serving runtime", "three provider latency", "Inference Engineer")
    assert tid == "T04"

    tid_rob, _ = classify_theme("Robotics and physical-AI deployment", "", "Manipulation Engineer")
    assert tid_rob == "T07"

    tid_hw, _ = classify_theme("AI hardware and accelerator systems", "", "RTL Verification Engineer")
    assert tid_hw == "T08"


def test_deduplicate_and_incremental_sqlite_upsert(tmp_path: Path):
    rows = [
        {
            "evidence_id": "v100-01",
            "cycle": "v100",
            "company": "Acme Robotics",
            "title": "Robotics Perception Engineer",
            "source_url": "https://jobs.ashbyhq.com/acme/123?utm_source=x",
            "capture_date": "2026-11-20",
            "theme": "robotics and physical-AI deployment",
            "subtheme": "perception and control",
            "evidence_span": "Build perception pipelines for humanoid robots.",
        },
        {
            "evidence_id": "v200-01",
            "cycle": "v200",
            "company": "Acme Robotics",
            "title": "Robotics Perception Engineer",
            "source_url": "https://jobs.ashbyhq.com/acme/123/",
            "capture_date": "2026-11-25",
            "theme": "Robotics and physical AI",
            "subtheme": "sim-to-real",
            "evidence_span": "Deploy sim-to-real policies on fleet hardware.",
        },
    ]
    postings, stats = deduplicate_rows(rows)
    assert stats["raw_row_count"] == 2
    assert stats["unique_posting_count"] == 1
    assert stats["duplicate_rows_collapsed"] == 1
    assert postings[0]["capture_count"] == 2
    assert postings[0]["canonical_theme_id"] == "T07"
    assert postings[0]["first_cycle"] == "v100"
    assert postings[0]["last_cycle"] == "v200"

    db_path = tmp_path / "canonical.sqlite"
    conn = init_db(db_path)
    try:
        new_c, upd_c = upsert_postings(conn, postings)
        assert (new_c, upd_c) == (1, 0)
        # Re-upserting the same posting updates without duplicating rows
        new_c2, upd_c2 = upsert_postings(conn, postings)
        assert (new_c2, upd_c2) == (0, 1)
        count = conn.execute("SELECT COUNT(*) FROM postings").fetchone()[0]
        assert count == 1

        out_json = tmp_path / "index.json"
        out_md = tmp_path / "synthesis.md"
        payload = export_canonical_artifacts(conn, out_json, out_md, source_stats=stats)
        assert payload["summary"]["unique_postings"] == 1
        assert out_json.exists() and out_md.exists()
    finally:
        conn.close()


def test_generated_canonical_artifacts_invariants():
    assert DEFAULT_JSON_EXPORT.exists()
    assert DEFAULT_MD_EXPORT.exists()
    data = json.loads(DEFAULT_JSON_EXPORT.read_text(encoding="utf-8"))
    summary = data["summary"]
    assert summary["unique_postings"] == len(data["postings"])
    assert summary["unique_postings"] == 3341
    assert summary["total_raw_captures"] == 11741
    assert summary["controlled_themes"] == len(CONTROLLED_TAXONOMY)
    valid_ids = {t.theme_id for t in CONTROLLED_TAXONOMY}
    assert all(p["theme_id"] in valid_ids for p in data["postings"])
    assert len({p["posting_id"] for p in data["postings"]}) == len(data["postings"])
