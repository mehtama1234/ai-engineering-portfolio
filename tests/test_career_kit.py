"""Verification suite for the 17-track Target-Role Conversion Kit and Career Command Center."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_INDEX_HTML = REPO_ROOT / "docs" / "index.html"
TOUR_HTML = REPO_ROOT / "docs" / "tour.html"
EVIDENCE_HTML = REPO_ROOT / "docs" / "evidence.html"
ARCHITECTURE_HTML = REPO_ROOT / "docs" / "architecture.html"
DOCS_MANIFEST_JSON = REPO_ROOT / "docs" / "manifest.json"
CAREER_KIT_DIR = REPO_ROOT / "docs" / "career-kit"
INDEX_HTML = CAREER_KIT_DIR / "index.html"
README_MD = CAREER_KIT_DIR / "README.md"

EXPECTED_PLAYBOOKS = {
    "JF01": "jf01_frontier_research_pretraining_playbook.md",
    "JF02": "jf02_post_training_rl_evals_playbook.md",
    "JF03": "jf03_applied_ai_grounded_rag_playbook.md",
    "JF04": "jf04_agentic_harness_engineer_playbook.md",
    "JF05": "jf05_ai_platform_inference_playbook.md",
    "JF06": "jf06_gpu_kernels_compilers_playbook.md",
    "JF07": "jf07_ai_hardware_silicon_playbook.md",
    "JF08": "jf08_robotics_physical_ai_playbook.md",
    "JF09": "jf09_ai_security_safety_playbook.md",
    "JF10": "jf10_clinical_regulated_ai_playbook.md",
    "JF11": "jf11_forward_deployed_ai_architect_playbook.md",
    "JF12": "jf12_ai_product_design_governance_playbook.md",
    "NE01": "ne01_chief_ai_officer_strategy_playbook.md",
    "NE02": "ne02_ai_legal_ip_privacy_counsel_playbook.md",
    "NE03": "ne03_ai_procurement_finops_capacity_playbook.md",
    "NE04": "ne04_ai_workforce_enablement_ux_playbook.md",
    "NE05": "ne05_public_sector_defense_national_labs_playbook.md",
}

BANNED_CLICHES = [
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
]

EXTERNAL_CDN_PATTERNS = [
    r"https?://cdn\.",
    r"https?://unpkg\.com",
    r"https?://cdn\.jsdelivr\.net",
    r"https?://cdnjs\.cloudflare\.com",
    r"https?://fonts\.googleapis\.com",
    r"https?://fonts\.gstatic\.com",
    r"<script[^>]+src=",
    r"<link[^>]+rel=[\"']stylesheet[\"'][^>]+href=[\"']https?://",
]

LIVE_ATLAS_URLS = [
    "https://mehtama1234.github.io/ai-market-intelligence-atlas/",
    "https://mehtama1234.github.io/fortune-1000-ai-jobs/",
    "https://mehtama1234.github.io/all-market-ai-jobs/",
]

FLAGSHIP_REPO_URLS = [
    "https://github.com/mehtama1234/ai-platform-mesh",
    "https://github.com/mehtama1234/vericite-rag",
    "https://github.com/mehtama1234/inferlens-bench",
    "https://github.com/mehtama1234/dataforge-align",
    "https://github.com/mehtama1234/trustplane-firewall",
    "https://github.com/mehtama1234/clinical-audit-workbench",
]

ALL_NINE_ECOSYSTEM_REPO_URLS = [
    *FLAGSHIP_REPO_URLS,
    "https://github.com/mehtama1234/ai-market-intelligence-atlas",
    "https://github.com/mehtama1234/fortune-1000-ai-jobs",
    "https://github.com/mehtama1234/all-market-ai-jobs",
]


def test_all_seventeen_playbooks_exist_and_are_structured() -> None:
    assert len(EXPECTED_PLAYBOOKS) == 17
    for track_id, filename in EXPECTED_PLAYBOOKS.items():
        path = CAREER_KIT_DIR / filename
        assert path.exists(), f"Missing playbook for {track_id}: {path}"
        content = path.read_text(encoding="utf-8")
        assert track_id in content, f"{filename} missing track ID {track_id}"
        assert "## 1." in content, f"{filename} missing Section 1 (Market Demand)"
        assert "## 2." in content, f"{filename} missing Section 2 (Resume Blueprint)"
        assert "## 3." in content, f"{filename} missing Section 3 (Interview Drills)"
        assert "## 4." in content, f"{filename} missing Section 4 (Red Flags)"
        assert content.count("### Drill ") == 3, f"{filename} must have exactly 3 timed drills"


def test_readme_indexes_all_seventeen_tracks() -> None:
    assert README_MD.exists(), "Missing docs/career-kit/README.md"
    readme = README_MD.read_text(encoding="utf-8")
    for track_id, filename in EXPECTED_PLAYBOOKS.items():
        assert track_id in readme, f"README missing track ID {track_id}"
        assert filename in readme, f"README missing link to {filename}"


def test_zero_banned_cliches_across_playbooks_readme_and_html() -> None:
    files = [CAREER_KIT_DIR / fn for fn in EXPECTED_PLAYBOOKS.values()]
    files.extend([README_MD, INDEX_HTML, DOCS_INDEX_HTML, TOUR_HTML, EVIDENCE_HTML, ARCHITECTURE_HTML])
    for path in files:
        assert path.exists(), f"Expected file does not exist: {path}"
        lower_text = path.read_text(encoding="utf-8").lower()
        for cliche in BANNED_CLICHES:
            assert cliche not in lower_text, f"Banned cliche '{cliche}' found in {path.name}"


def test_career_kit_html_zero_cdn_and_all_tracks_and_features() -> None:
    assert INDEX_HTML.exists(), "Missing compiled docs/career-kit/index.html"
    html_text = INDEX_HTML.read_text(encoding="utf-8")

    # Zero external CDN links or external script/stylesheet tags
    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, html_text, flags=re.IGNORECASE), (
            f"External CDN/asset pattern '{pattern}' found in {INDEX_HTML}"
        )

    # All 17 track IDs (JF01-JF12 + NE01-NE05) present
    for track_id in EXPECTED_PLAYBOOKS:
        assert f'"{track_id}"' in html_text, f"Track ID {track_id} missing from {INDEX_HTML}"

    # Category filter (All 17 / Technical JF01-JF12 / Executive & Public Sector NE01-NE05)
    assert 'data-category-filter="all"' in html_text
    assert 'data-category-filter="technical"' in html_text
    assert 'data-category-filter="executive_public"' in html_text
    assert "All 17" in html_text
    assert "Technical JF01–JF12" in html_text
    assert "Executive &amp; Public Sector NE01–NE05" in html_text

    # Interactive studio & 60-Second Role Matcher features present (technical + executive/public)
    assert "Copy Resume Blueprint" in html_text
    assert "localStorage" in html_text
    assert "themeToggle" in html_text
    assert "roleMatcher" in html_text
    assert "Which Track Fits Me? (60-Second Role Matcher)" in html_text
    assert "matcherResults" in html_text
    assert "data-jump-track" in html_text
    assert "exec_strategy" in html_text
    assert "legal_ip_privacy" in html_text
    assert "finops_procurement" in html_text
    assert "enablement_ux" in html_text
    assert "public_defense" in html_text

    # Print-to-PDF cheat sheet & 1-click Markdown Study Packet export
    assert "@media print" in html_text
    assert "Print Cheat Sheet" in html_text
    assert "window.print()" in html_text
    assert "Download Study Packet (.md)" in html_text
    assert "downloadStudyPacket" in html_text
    assert "new Blob(" in html_text
    assert '"full_markdown"' in html_text

    # All 3 live GitHub Pages market atlas links present
    for url in LIVE_ATLAS_URLS:
        assert url in html_text, f"Missing live market atlas link {url} in {INDEX_HTML}"


def test_docs_hub_index_html_zero_cdn_cliches_and_links() -> None:
    assert DOCS_INDEX_HTML.exists(), "Missing compiled docs/index.html"
    html_text = DOCS_INDEX_HTML.read_text(encoding="utf-8")

    # Zero external CDN links or external script/stylesheet tags
    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, html_text, flags=re.IGNORECASE), (
            f"External CDN/asset pattern '{pattern}' found in {DOCS_INDEX_HTML}"
        )

    # Zero banned cliches
    lower_text = html_text.lower()
    for cliche in BANNED_CLICHES:
        assert cliche not in lower_text, f"Banned cliche '{cliche}' found in {DOCS_INDEX_HTML}"

    # Links Career Command Center with live track counts and light/dark toggle
    assert 'href="career-kit/index.html"' in html_text
    assert "12 Technical JF01–JF12" in html_text
    assert "5 Executive &amp; Public Sector NE01–NE05" in html_text
    assert "themeToggle" in html_text
    assert "localStorage" in html_text

    # Links all 3 live GitHub Pages market intelligence hubs
    for url in LIVE_ATLAS_URLS:
        assert url in html_text, f"Missing live market hub link {url} in {DOCS_INDEX_HTML}"

    # Links all 6 flagship engineering repositories
    for url in FLAGSHIP_REPO_URLS:
        assert url in html_text, f"Missing flagship repo link {url} in {DOCS_INDEX_HTML}"

    # Links the 90-Second Recruiter Tour, 17-Track Evidence Proof Matrix & Flagship Architecture Walkthrough
    assert 'href="tour.html"' in html_text
    assert "90-Second Recruiter Tour" in html_text
    assert 'href="evidence.html"' in html_text
    assert "17-Track Evidence Proof Matrix" in html_text
    assert 'href="architecture.html"' in html_text
    assert "Flagship Architecture Walkthrough" in html_text

    # Synced live F1000 & All-Market KPI counts
    assert "577" in html_text
    assert "91 enterprises" in html_text
    assert "216 public" in html_text
    assert "$168,750" in html_text
    assert "470" in html_text
    assert "324 employers" in html_text
    assert "$190,000" in html_text


def test_evidence_matrix_html_zero_cdn_cliches_tracks_and_repos() -> None:
    assert EVIDENCE_HTML.exists(), "Missing compiled docs/evidence.html"
    html_text = EVIDENCE_HTML.read_text(encoding="utf-8")

    # Zero external CDN links or external script/stylesheet tags
    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, html_text, flags=re.IGNORECASE), (
            f"External CDN/asset pattern '{pattern}' found in {EVIDENCE_HTML}"
        )

    # Zero banned cliches
    lower_text = html_text.lower()
    for cliche in BANNED_CLICHES:
        assert cliche not in lower_text, f"Banned cliche '{cliche}' found in {EVIDENCE_HTML}"

    # All 17 track IDs (JF01-JF12 + NE01-NE05) present
    for track_id in EXPECTED_PLAYBOOKS:
        assert f'"{track_id}"' in html_text, f"Track ID {track_id} missing from {EVIDENCE_HTML}"

    # All 9 ecosystem repos linked with GitHub URLs
    assert len(ALL_NINE_ECOSYSTEM_REPO_URLS) == 9
    for url in ALL_NINE_ECOSYSTEM_REPO_URLS:
        assert url in html_text, f"Missing ecosystem repo URL {url} in {EVIDENCE_HTML}"

    # Interactive controls & navigation links
    assert 'data-category-filter="all"' in html_text
    assert 'data-category-filter="technical"' in html_text
    assert 'data-category-filter="executive_public"' in html_text
    assert 'id="repoFilter"' in html_text
    assert 'id="keywordSearch"' in html_text
    assert 'id="themeToggle"' in html_text
    assert 'href="index.html"' in html_text
    assert 'href="career-kit/index.html"' in html_text
    assert "localStorage" in html_text


def test_architecture_walkthrough_html_zero_cdn_cliches_svg_and_six_systems() -> None:
    assert ARCHITECTURE_HTML.exists(), "Missing compiled docs/architecture.html"
    html_text = ARCHITECTURE_HTML.read_text(encoding="utf-8")

    # Zero external CDN links or external script/stylesheet tags
    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, html_text, flags=re.IGNORECASE), (
            f"External CDN/asset pattern '{pattern}' found in {ARCHITECTURE_HTML}"
        )

    # Zero banned cliches
    lower_text = html_text.lower()
    for cliche in BANNED_CLICHES:
        assert cliche not in lower_text, f"Banned cliche '{cliche}' found in {ARCHITECTURE_HTML}"

    # Inline SVG architecture diagram present
    assert "<svg" in html_text
    assert "</svg>" in html_text

    # All 6 flagship systems referenced by name and GitHub URL
    expected_systems = [
        "ai-platform-mesh",
        "vericite-rag",
        "inferlens-bench",
        "dataforge-align",
        "trustplane-firewall",
        "clinical-audit-workbench",
    ]
    for sys_name in expected_systems:
        assert sys_name in html_text, f"Missing flagship system '{sys_name}' in {ARCHITECTURE_HTML}"
    for url in FLAGSHIP_REPO_URLS:
        assert url in html_text, f"Missing flagship repo URL {url} in {ARCHITECTURE_HTML}"

    # Interactive inspector, print support, theme toggle, and hub navigation links
    assert 'id="inspectorCard"' in html_text
    assert "@media print" in html_text
    assert 'id="themeToggle"' in html_text
    assert "localStorage" in html_text
    assert 'href="index.html"' in html_text
    assert 'href="evidence.html"' in html_text
    assert 'href="career-kit/index.html"' in html_text


def test_recruiter_tour_html_zero_cdn_cliches_five_steps_and_links() -> None:
    assert TOUR_HTML.exists(), "Missing compiled docs/tour.html"
    html_text = TOUR_HTML.read_text(encoding="utf-8")

    # Zero external CDN links or external script/stylesheet tags
    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, html_text, flags=re.IGNORECASE), (
            f"External CDN/asset pattern '{pattern}' found in {TOUR_HTML}"
        )

    # Zero banned cliches
    lower_text = html_text.lower()
    for cliche in BANNED_CLICHES:
        assert cliche not in lower_text, f"Banned cliche '{cliche}' found in {TOUR_HTML}"

    # All 5 guided tour steps + progress bar + keyboard navigation + theme toggle
    for step_num in range(1, 6):
        assert f'data-step-panel="{step_num}"' in html_text, f"Missing Step {step_num} panel in {TOUR_HTML}"
        assert f'data-step="{step_num}"' in html_text, f"Missing Step {step_num} tab in {TOUR_HTML}"

    assert "What This Ecosystem Proves" in html_text
    assert "6 Production Flagship Systems" in html_text
    assert "3-Way Live AI Job Market Intelligence" in html_text
    assert "17-Track Career Command Center &amp; Evidence Matrix" in html_text
    assert "Verify Everything Yourself in 60 Seconds" in html_text
    assert "ArrowLeft" in html_text
    assert "ArrowRight" in html_text
    assert 'role="progressbar"' in html_text
    assert 'id="themeToggle"' in html_text
    assert "localStorage" in html_text

    # Internal hub links
    assert 'href="index.html"' in html_text
    assert 'href="architecture.html"' in html_text
    assert 'href="evidence.html"' in html_text
    assert 'href="career-kit/index.html"' in html_text

    # All 3 live GitHub Pages market intelligence hubs and all 6 flagship systems
    for url in LIVE_ATLAS_URLS:
        assert url in html_text, f"Missing live market hub link {url} in {TOUR_HTML}"
    for url in FLAGSHIP_REPO_URLS:
        assert url in html_text, f"Missing flagship repo link {url} in {TOUR_HTML}"

    # Key empirical metrics & verification commands
    assert "21,328" in html_text
    assert "1,000/1,000" in html_text
    assert "577" in html_text
    assert "91 enterprises" in html_text
    assert "216 verified" in html_text
    assert "$168,750" in html_text
    assert "470" in html_text
    assert "324 employers" in html_text
    assert "$190,000" in html_text
    assert "pytest -q" in html_text
    assert "ruff" in html_text


def test_docs_manifest_receipt_and_sha256_integrity() -> None:
    assert DOCS_MANIFEST_JSON.exists(), "Missing docs/manifest.json receipt"
    raw_manifest = DOCS_MANIFEST_JSON.read_bytes()
    assert b"\r\n" not in raw_manifest, "docs/manifest.json must use LF line endings only"

    manifest = json.loads(raw_manifest.decode("utf-8"))
    assert manifest["schema"] == "ai_engineering_portfolio.docs_manifest.v1"
    assert manifest["total_pages"] == 5
    assert manifest["all_zero_cdn"] is True
    assert manifest["all_zero_cliches"] is True
    assert manifest["expansion_sqlite_unmodified"] is True

    expected_paths = [
        "docs/index.html",
        "docs/tour.html",
        "docs/architecture.html",
        "docs/evidence.html",
        "docs/career-kit/index.html",
    ]
    pages = manifest["pages"]
    assert len(pages) == 5
    assert [p["path"] for p in pages] == expected_paths

    for entry in pages:
        page_path = REPO_ROOT / entry["path"]
        assert page_path.is_file(), f"Manifest page missing on disk: {entry['path']}"
        normalized = page_path.read_bytes().replace(b"\r\n", b"\n")
        assert len(normalized) > 0, f"Manifest page is empty: {entry['path']}"
        assert entry["bytes"] == len(normalized), (
            f"Byte count mismatch for {entry['path']}: "
            f"manifest={entry['bytes']} disk={len(normalized)}"
        )
        disk_sha256 = hashlib.sha256(normalized).hexdigest()
        assert entry["sha256"] == disk_sha256, (
            f"SHA-256 mismatch for {entry['path']}: "
            f"manifest={entry['sha256']} disk={disk_sha256}"
        )
        assert entry["zero_cdn"] is True
        assert entry["zero_cliches"] is True


def test_keynote_01_agents_monograph_and_deck() -> None:
    md_path = REPO_ROOT / "docs" / "keynotes" / "01_ai_agents_in_production.md"
    deck_path = REPO_ROOT / "docs" / "keynotes" / "01_ai_agents_in_production_deck.html"
    assert md_path.is_file(), "Missing Keynote 1 monograph"
    assert deck_path.is_file(), "Missing Keynote 1 visual deck"

    md_text = md_path.read_text(encoding="utf-8")
    deck_text = deck_path.read_text(encoding="utf-8")

    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, deck_text, flags=re.IGNORECASE), f"External CDN in {deck_path}"

    for label, txt in (("monograph", md_text.lower()), ("deck", deck_text.lower())):
        for cliche in BANNED_CLICHES:
            assert cliche not in txt, f"Banned cliche '{cliche}' in Keynote 1 {label}"

    assert deck_text.count('<section class="slide') == 12
    assert deck_text.count("<svg") >= 6
    assert "@media print" in deck_text
    assert "ArrowRight" in deck_text and "ArrowLeft" in deck_text
    for expected in ("ai-platform-mesh", "24 / 24", "41.17 ms", "65%", "What This Proof"):
        assert expected in deck_text, f"Missing expected content '{expected}' in Keynote 1 deck"


def test_keynote_02_security_monograph_and_deck() -> None:
    md_path = REPO_ROOT / "docs" / "keynotes" / "02_ai_security_safety_compliance.md"
    deck_path = REPO_ROOT / "docs" / "keynotes" / "02_ai_security_safety_compliance_deck.html"
    assert md_path.is_file(), "Missing Keynote 2 monograph"
    assert deck_path.is_file(), "Missing Keynote 2 visual deck"

    md_text = md_path.read_text(encoding="utf-8")
    deck_text = deck_path.read_text(encoding="utf-8")

    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, deck_text, flags=re.IGNORECASE), f"External CDN in {deck_path}"

    for label, txt in (("monograph", md_text.lower()), ("deck", deck_text.lower())):
        for cliche in BANNED_CLICHES:
            assert cliche not in txt, f"Banned cliche '{cliche}' in Keynote 2 {label}"

    assert deck_text.count('<section class="slide') == 12
    assert deck_text.count("<svg") >= 5
    assert "@media print" in deck_text
    assert "ArrowRight" in deck_text and "ArrowLeft" in deck_text
    for expected in ("trustplane-firewall", "41 / 42", "ATK-DIR-05", "64 / 64", "111"):
        assert expected in deck_text, f"Missing expected content '{expected}' in Keynote 2 deck"


def test_keynote_03_inference_monograph_and_deck() -> None:
    md_path = REPO_ROOT / "docs" / "keynotes" / "03_inference_hosting_multicloud_finops.md"
    deck_path = REPO_ROOT / "docs" / "keynotes" / "03_inference_hosting_multicloud_finops_deck.html"
    assert md_path.is_file(), "Missing Keynote 3 monograph"
    assert deck_path.is_file(), "Missing Keynote 3 visual deck"

    md_text = md_path.read_text(encoding="utf-8")
    deck_text = deck_path.read_text(encoding="utf-8")

    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, deck_text, flags=re.IGNORECASE), f"External CDN in {deck_path}"

    for label, txt in (("monograph", md_text.lower()), ("deck", deck_text.lower())):
        for cliche in BANNED_CLICHES:
            assert cliche not in txt, f"Banned cliche '{cliche}' in Keynote 3 {label}"

    assert deck_text.count('<section class="slide') == 12
    assert deck_text.count("<svg") >= 5
    assert "@media print" in deck_text
    assert "ArrowRight" in deck_text and "ArrowLeft" in deck_text
    for expected in ("inferlens-bench", "590.8", "61", "545.11 ms", "10 / 10"):
        assert expected in deck_text, f"Missing expected content '{expected}' in Keynote 3 deck"


def test_keynote_04_rag_clinical_monograph_and_deck() -> None:
    md_path = REPO_ROOT / "docs" / "keynotes" / "04_grounded_rag_regulated_clinical_ai.md"
    deck_path = REPO_ROOT / "docs" / "keynotes" / "04_grounded_rag_regulated_clinical_ai_deck.html"
    assert md_path.is_file(), "Missing Keynote 4 monograph"
    assert deck_path.is_file(), "Missing Keynote 4 visual deck"

    md_text = md_path.read_text(encoding="utf-8")
    deck_text = deck_path.read_text(encoding="utf-8")

    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, deck_text, flags=re.IGNORECASE), f"External CDN in {deck_path}"

    for label, txt in (("monograph", md_text.lower()), ("deck", deck_text.lower())):
        for cliche in BANNED_CLICHES:
            assert cliche not in txt, f"Banned cliche '{cliche}' in Keynote 4 {label}"

    assert deck_text.count('<section class="slide') == 12
    assert deck_text.count("<svg") >= 4
    assert "@media print" in deck_text
    assert "ArrowRight" in deck_text and "ArrowLeft" in deck_text
    for expected in ("vericite-rag", "clinical-audit-workbench", "0.9722", "ABSTAIN_ESCALATE", "21 CFR Part 11"):
        assert expected in deck_text, f"Missing expected content '{expected}' in Keynote 4 deck"


def test_keynote_05_post_training_monograph_and_deck() -> None:
    md_path = REPO_ROOT / "docs" / "keynotes" / "05_post_training_evals_reliability.md"
    deck_path = REPO_ROOT / "docs" / "keynotes" / "05_post_training_evals_reliability_deck.html"
    assert md_path.is_file(), "Missing Keynote 5 monograph"
    assert deck_path.is_file(), "Missing Keynote 5 visual deck"

    md_text = md_path.read_text(encoding="utf-8")
    deck_text = deck_path.read_text(encoding="utf-8")

    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, deck_text, flags=re.IGNORECASE), f"External CDN in {deck_path}"

    for label, txt in (("monograph", md_text.lower()), ("deck", deck_text.lower())):
        for cliche in BANNED_CLICHES:
            assert cliche not in txt, f"Banned cliche '{cliche}' in Keynote 5 {label}"

    assert deck_text.count('<section class="slide') == 12
    assert deck_text.count("<svg") >= 4
    assert "@media print" in deck_text
    assert "ArrowRight" in deck_text and "ArrowLeft" in deck_text
    for expected in ("dataforge-align", "+18.75 pp", "0.0660", "MinHash", "cpu_preference_smoke"):
        assert expected in deck_text, f"Missing expected content '{expected}' in Keynote 5 deck"


def test_keynote_06_physical_fde_monograph_and_deck() -> None:
    md_path = REPO_ROOT / "docs" / "keynotes" / "06_physical_ai_forward_deployed_engineering.md"
    deck_path = REPO_ROOT / "docs" / "keynotes" / "06_physical_ai_forward_deployed_engineering_deck.html"
    assert md_path.is_file(), "Missing Keynote 6 monograph"
    assert deck_path.is_file(), "Missing Keynote 6 visual deck"

    md_text = md_path.read_text(encoding="utf-8")
    deck_text = deck_path.read_text(encoding="utf-8")

    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, deck_text, flags=re.IGNORECASE), f"External CDN in {deck_path}"

    for label, txt in (("monograph", md_text.lower()), ("deck", deck_text.lower())):
        for cliche in BANNED_CLICHES:
            assert cliche not in txt, f"Banned cliche '{cliche}' in Keynote 6 {label}"

    assert deck_text.count('<section class="slide') == 12
    assert deck_text.count("<svg") >= 4
    assert "@media print" in deck_text
    assert "ArrowRight" in deck_text and "ArrowLeft" in deck_text
    for expected in ("$222,775", "$202,323", "20.0%", "ISO 10218", "What This Does Not Show"):
        assert expected in deck_text, f"Missing expected content '{expected}' in Keynote 6 deck"


def test_keynotes_series_index_and_hub_link() -> None:
    idx_path = REPO_ROOT / "docs" / "keynotes" / "index.html"
    assert idx_path.is_file(), "Missing Unified Keynote Series Index docs/keynotes/index.html"
    idx_text = idx_path.read_text(encoding="utf-8")

    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, idx_text, flags=re.IGNORECASE), f"External CDN in {idx_path}"
    for cliche in BANNED_CLICHES:
        assert cliche not in idx_text.lower(), f"Banned cliche '{cliche}' in Keynote Series Index"

    expected_links = [
        "00_state_of_production_ai_2026_keynote.html",
        "00_state_of_production_ai_2026.md",
        "01_ai_agents_in_production_deck.html",
        "02_ai_security_safety_compliance_deck.html",
        "03_inference_hosting_multicloud_finops_deck.html",
        "04_grounded_rag_regulated_clinical_ai_deck.html",
        "05_post_training_evals_reliability_deck.html",
        "06_physical_ai_forward_deployed_engineering_deck.html",
        "07_frontier_horizon_2026_2028_deck.html",
        "01_ai_agents_in_production.md",
        "02_ai_security_safety_compliance.md",
        "03_inference_hosting_multicloud_finops.md",
        "04_grounded_rag_regulated_clinical_ai.md",
        "05_post_training_evals_reliability.md",
        "06_physical_ai_forward_deployed_engineering.md",
        "07_frontier_horizon_2026_2028.md",
    ]
    for href in expected_links:
        assert href in idx_text, f"Missing link '{href}' in docs/keynotes/index.html"

    hub_text = DOCS_INDEX_HTML.read_text(encoding="utf-8")
    assert 'href="keynotes/index.html"' in hub_text, "docs/index.html must link to keynotes/index.html"


def test_keynote_00_master_visionary_deck_and_brief() -> None:
    md_path = REPO_ROOT / "docs" / "keynotes" / "00_state_of_production_ai_2026.md"
    deck_path = REPO_ROOT / "docs" / "keynotes" / "00_state_of_production_ai_2026_keynote.html"
    assert md_path.is_file(), "Missing Flagship Master Keynote executive brief"
    assert deck_path.is_file(), "Missing Flagship Master Keynote deck"

    md_text = md_path.read_text(encoding="utf-8")
    deck_text = deck_path.read_text(encoding="utf-8")

    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, deck_text, flags=re.IGNORECASE), f"External CDN in {deck_path}"

    for label, txt in (("brief", md_text.lower()), ("deck", deck_text.lower())):
        for cliche in BANNED_CLICHES:
            assert cliche not in txt, f"Banned cliche '{cliche}' in Master Keynote {label}"

    assert deck_text.count('<section class="slide') == 16
    assert deck_text.count("<svg") >= 14
    assert "show-notes" in deck_text
    assert "@media print" in deck_text
    assert "ArrowRight" in deck_text and "ArrowLeft" in deck_text
    # Ensure zero internal track codes leak into headings
    headings = re.findall(r"<h[12][^>]*>.*?</h[12]>", deck_text, flags=re.DOTALL)
    for h in headings:
        assert not re.search(r"\b(JF0|JF1|NE0)\d\b", h), f"Internal jargon code leaked in heading: {h}"
    for expected in ("23,324", "$240,000", "35.8%", "+18.75 pp", "What This Does Not Show", "Aviation, Not Magic"):
        assert expected in deck_text, f"Missing expected content '{expected}' in Master Keynote deck"


def test_keynote_07_frontier_horizon_monograph_and_deck() -> None:
    md_path = REPO_ROOT / "docs" / "keynotes" / "07_frontier_horizon_2026_2028.md"
    deck_path = REPO_ROOT / "docs" / "keynotes" / "07_frontier_horizon_2026_2028_deck.html"
    assert md_path.is_file(), "Missing Keynote 7 monograph"
    assert deck_path.is_file(), "Missing Keynote 7 visual deck"

    md_text = md_path.read_text(encoding="utf-8")
    deck_text = deck_path.read_text(encoding="utf-8")

    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, deck_text, flags=re.IGNORECASE), f"External CDN in {deck_path}"

    for label, txt in (("monograph", md_text.lower()), ("deck", deck_text.lower())):
        for cliche in BANNED_CLICHES:
            assert cliche not in txt, f"Banned cliche '{cliche}' in Keynote 7 {label}"

    assert deck_text.count('<section class="slide') == 12
    assert deck_text.count("<svg") >= 4
    assert "@media print" in deck_text
    assert "ArrowRight" in deck_text and "ArrowLeft" in deck_text
    for expected in ("Co-Packaged Optics", "350 ms", "hERG", "Sparse Autoencoder", "What This Does Not Show"):
        assert expected in deck_text, f"Missing expected content '{expected}' in Keynote 7 deck"


def test_keynotes_08_09_10_and_interactive_taxonomy() -> None:
    specs = [
        (
            "08_coding_agents_ai_software_engineering.md",
            "08_coding_agents_ai_software_engineering_deck.html",
            ("SWE-bench", "Reward Hacking", "Evaluator Isolation", "What This Does Not Show"),
        ),
        (
            "09_gpu_kernels_compilers_megaclusters.md",
            "09_gpu_kernels_compilers_megaclusters_deck.html",
            ("989 TFLOPS", "FlashAttention", "Silent Data Corruption", "What This Does Not Show"),
        ),
        (
            "10_executive_strategy_product_legal_sovereign_ai.md",
            "10_executive_strategy_product_legal_sovereign_ai_deck.html",
            ("$280k–$500k+", "EU AI Act", "Air-Gapped", "What This Does Not Show"),
        ),
    ]
    for md_name, deck_name, checks in specs:
        md_path = REPO_ROOT / "docs" / "keynotes" / md_name
        deck_path = REPO_ROOT / "docs" / "keynotes" / deck_name
        assert md_path.is_file(), f"Missing {md_name}"
        assert deck_path.is_file(), f"Missing {deck_name}"
        md_text = md_path.read_text(encoding="utf-8")
        deck_text = deck_path.read_text(encoding="utf-8")
        for pattern in EXTERNAL_CDN_PATTERNS:
            assert not re.search(pattern, deck_text, flags=re.IGNORECASE), f"External CDN in {deck_name}"
        for label, txt in (("md", md_text.lower()), ("deck", deck_text.lower())):
            for cliche in BANNED_CLICHES:
                assert cliche not in txt, f"Banned cliche '{cliche}' in {deck_name} ({label})"
        assert deck_text.count('<section class="slide') == 12, f"{deck_name} must have 12 slides"
        assert deck_text.count("<svg") >= 3, f"{deck_name} must include inline SVGs"
        assert "@media print" in deck_text
        for token in checks:
            assert token in deck_text, f"Missing '{token}' in {deck_name}"

    tax_path = REPO_ROOT / "docs" / "keynotes" / "taxonomy.html"
    assert tax_path.is_file(), "Missing docs/keynotes/taxonomy.html"
    tax_text = tax_path.read_text(encoding="utf-8")
    for pattern in EXTERNAL_CDN_PATTERNS:
        assert not re.search(pattern, tax_text, flags=re.IGNORECASE), "External CDN in taxonomy.html"
    for cliche in BANNED_CLICHES:
        assert cliche not in tax_text.lower(), f"Banned cliche '{cliche}' in taxonomy.html"
    for expected in ("90 Sub-Sub-Trends", "searchBox", "08_coding_agents_ai_software_engineering_deck.html", "10_executive_strategy_product_legal_sovereign_ai_deck.html"):
        assert expected in tax_text, f"Missing '{expected}' in taxonomy.html"


def test_all_docs_internal_links_pdf_and_distribution_kit() -> None:
    # 1. Verify print-ready Master Keynote PDF exists and is valid PDF
    pdf_path = REPO_ROOT / "docs" / "keynotes" / "00_state_of_production_ai_2026_keynote.pdf"
    assert pdf_path.is_file(), "Missing print-ready Master Keynote PDF"
    raw_pdf = pdf_path.read_bytes()
    assert raw_pdf.startswith(b"%PDF-"), "Exported file is not a valid PDF"
    assert len(raw_pdf) > 50_000, f"PDF unexpectedly small: {len(raw_pdf)} bytes"

    # 2. Verify Distribution Kit exists and has zero banned cliches
    dist_path = REPO_ROOT / "docs" / "keynotes" / "DISTRIBUTION_KIT.md"
    assert dist_path.is_file(), "Missing DISTRIBUTION_KIT.md"
    dist_lower = dist_path.read_text(encoding="utf-8").lower()
    for cliche in BANNED_CLICHES:
        assert cliche not in dist_lower, f"Banned cliche '{cliche}' in DISTRIBUTION_KIT.md"

    # 3. Verify every relative href across all docs/ and docs/keynotes/ HTML files resolves on disk
    html_files = list((REPO_ROOT / "docs").glob("*.html")) + list((REPO_ROOT / "docs" / "keynotes").glob("*.html"))
    assert len(html_files) >= 15
    for html_file in html_files:
        text = html_file.read_text(encoding="utf-8")
        for href in re.findall(r'href="([^"]+)"', text):
            if href.startswith(("http://", "https://", "#", "mailto:", "javascript:")) or "${" in href:
                continue
            target = (html_file.parent / href.split("#")[0]).resolve()
            assert target.exists(), f"Broken relative link '{href}' in {html_file.relative_to(REPO_ROOT)}"






