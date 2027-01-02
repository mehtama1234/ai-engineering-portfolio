"""Invariant verification suite for newly built Signal Desk HTML pages."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

SIGNAL_DESK_PAGES: tuple[str, ...] = (
    "docs/proofs.html",
    "docs/ecosystem-status.html",
    "docs/executive-sheet.html",
    "docs/search.html",
    "docs/downloads.html",
    "docs/keynotes/distribution.html",
    "docs/career-kit/apply.html",
    "docs/career-kit/resume-builder.html",
    "docs/career-kit/tracker.html",
    "docs/career-kit/pitch-coach.html",
    "docs/career-kit/case-study-studio.html",
)

BANNED_CLICHES: tuple[str, ...] = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)

EXTERNAL_ASSET_TAG_PATTERNS: tuple[str, ...] = (
    r"<script\b[^>]*\bsrc\s*=\s*[\"']?https?://",
    r"<link\b[^>]*\bhref\s*=\s*[\"']?https?://",
    r"<img\b[^>]*\bsrc\s*=\s*[\"']?https?://",
)

EXPECTED_EXPANSION_SQLITE_SHA256 = (
    "8a7f48965217673224aeae78ccdd8fce76746f4a915d877748116c3655bc095b"
)

EXPECTED_LIVE_DESTINATIONS: tuple[str, ...] = (
    "https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/distribution.html",
    "https://mehtama1234.github.io/ai-engineering-portfolio/docs/executive-sheet.html",
    "https://mehtama1234.github.io/ai-engineering-portfolio/docs/search.html",
    "https://mehtama1234.github.io/ai-engineering-portfolio/docs/downloads.html",
    "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/pitch-coach.html",
    "https://mehtama1234.github.io/ai-engineering-portfolio/docs/career-kit/case-study-studio.html",
    "https://mehtama1234.github.io/fortune-1000-ai-jobs/company-lookup.html",
    "https://mehtama1234.github.io/fortune-1000-ai-jobs/trends.html",
    "https://mehtama1234.github.io/fortune-1000-ai-jobs/open-data.html",
    "https://mehtama1234.github.io/fortune-1000-ai-jobs/roles.html",
    "https://mehtama1234.github.io/all-market-ai-jobs/matcher.html",
    "https://mehtama1234.github.io/all-market-ai-jobs/trends.html",
    "https://mehtama1234.github.io/all-market-ai-jobs/open-data.html",
    "https://mehtama1234.github.io/all-market-ai-jobs/cross-census.html",
    "https://mehtama1234.github.io/all-market-ai-jobs/negotiation.html",
    "https://mehtama1234.github.io/all-market-ai-jobs/employers.html",
    "https://mehtama1234.github.io/triton-kernel-lab/",
    "https://mehtama1234.github.io/silicon-roofline-rtl/",
    "https://mehtama1234.github.io/physai-safety-sim/",
)

EXPECTED_PROOF_DEMO_URLS: tuple[str, ...] = (
    "https://mehtama1234.github.io/triton-kernel-lab/",
    "https://mehtama1234.github.io/silicon-roofline-rtl/",
    "https://mehtama1234.github.io/physai-safety-sim/",
)


@pytest.mark.parametrize("rel_path", SIGNAL_DESK_PAGES)
def test_signal_desk_page_exists_and_lf_only(rel_path: str) -> None:
    path = REPO_ROOT / rel_path
    assert path.is_file(), f"Missing Signal Desk page: {rel_path}"
    raw = path.read_bytes()
    assert len(raw) > 0, f"Empty Signal Desk page: {rel_path}"
    assert b"\r\n" not in raw, f"CRLF line endings detected in {rel_path}"


@pytest.mark.parametrize("rel_path", SIGNAL_DESK_PAGES)
def test_signal_desk_page_zero_external_cdns(rel_path: str) -> None:
    text = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
    for pattern in EXTERNAL_ASSET_TAG_PATTERNS:
        matches = re.findall(pattern, text, flags=re.IGNORECASE)
        assert not matches, f"External CDN/asset tag matched '{pattern}' in {rel_path}: {matches}"


@pytest.mark.parametrize("rel_path", SIGNAL_DESK_PAGES)
def test_signal_desk_page_zero_banned_cliches(rel_path: str) -> None:
    lower_text = (REPO_ROOT / rel_path).read_text(encoding="utf-8").lower()
    for cliche in BANNED_CLICHES:
        assert cliche not in lower_text, f"Banned cliche '{cliche}' found in {rel_path}"


@pytest.mark.parametrize("rel_path", SIGNAL_DESK_PAGES)
def test_signal_desk_page_has_explicit_boundary_section(rel_path: str) -> None:
    text = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
    assert "what this does not show" in text.lower(), (
        f"Missing explicit 'What This Does Not Show' boundary text in {rel_path}"
    )


def test_canonical_expansion_sqlite_sha256_unchanged() -> None:
    sqlite_path = REPO_ROOT / "data" / "canonical" / "expansion.sqlite"
    assert sqlite_path.is_file(), "Missing data/canonical/expansion.sqlite"
    digest = hashlib.sha256()
    with sqlite_path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    actual_sha256 = digest.hexdigest().lower()
    assert actual_sha256 == EXPECTED_EXPANSION_SQLITE_SHA256, (
        f"Canonical expansion.sqlite SHA-256 mismatch: "
        f"expected {EXPECTED_EXPANSION_SQLITE_SHA256}, got {actual_sha256}"
    )


def test_ecosystem_status_and_receipt_include_all_live_destinations() -> None:
    status_html = (REPO_ROOT / "docs" / "ecosystem-status.html").read_text(encoding="utf-8")
    receipt_path = REPO_ROOT / "docs" / "ecosystem_receipt.json"
    assert receipt_path.is_file(), "Missing docs/ecosystem_receipt.json"
    raw_receipt = receipt_path.read_bytes()
    assert b"\r\n" not in raw_receipt, "docs/ecosystem_receipt.json must use LF line endings only"
    receipt_text = raw_receipt.decode("utf-8")
    receipt = json.loads(receipt_text)

    assert receipt["local_audit_summary"]["all_local_invariants_pass"] is True
    assert receipt["expansion_sqlite"]["verified"] is True
    assert receipt["expansion_sqlite"]["actual_sha256"] == EXPECTED_EXPANSION_SQLITE_SHA256

    for url in EXPECTED_LIVE_DESTINATIONS:
        assert url in status_html, f"Missing live destination '{url}' in docs/ecosystem-status.html"
        assert url in receipt_text, f"Missing live destination '{url}' in docs/ecosystem_receipt.json"


def test_proofs_page_includes_live_interactive_demo_links() -> None:
    proofs_html = (REPO_ROOT / "docs" / "proofs.html").read_text(encoding="utf-8")
    assert "Live Interactive Demo" in proofs_html, (
        "Missing 'Live Interactive Demo' link label in docs/proofs.html"
    )
    for url in EXPECTED_PROOF_DEMO_URLS:
        assert url in proofs_html, f"Missing interactive demo URL '{url}' in docs/proofs.html"


def test_ecosystem_search_portal_and_index_invariants() -> None:
    index_path = REPO_ROOT / "docs" / "ecosystem_search_index.json"
    assert index_path.is_file(), "Missing docs/ecosystem_search_index.json"
    raw = index_path.read_bytes()
    assert b"\r\n" not in raw, "docs/ecosystem_search_index.json must use LF line endings only"
    payload = json.loads(raw.decode("utf-8"))

    assert payload["total_entries"] >= 60
    counts = payload["category_counts"]
    assert counts["hubs"] >= 33
    assert counts["repos"] == 9
    assert counts["tracks"] == 17
    assert counts["f1000"] == 20
    assert counts["interviews"] == 12
    assert len(payload["entries"]) == payload["total_entries"]

    search_html = (REPO_ROOT / "docs" / "search.html").read_text(encoding="utf-8")
    assert not re.search(
        r"\b(?:green|lime|emerald|forestgreen|seagreen|mediumseagreen|limegreen|lightgreen|darkgreen)\b",
        search_html,
        flags=re.IGNORECASE,
    ), "Disallowed green color keyword found in docs/search.html"


def test_pitch_coach_covers_all_repos_tracks_and_zero_green() -> None:
    pitch_html = (REPO_ROOT / "docs" / "career-kit" / "pitch-coach.html").read_text(encoding="utf-8")
    assert not re.search(
        r"\b(?:green|lime|emerald|forestgreen|seagreen|mediumseagreen|limegreen|lightgreen|darkgreen)\b",
        pitch_html,
        flags=re.IGNORECASE,
    ), "Disallowed green color keyword found in docs/career-kit/pitch-coach.html"

    for slug in (
        "ai-platform-mesh",
        "trustplane-firewall",
        "inferlens-bench",
        "vericite-rag",
        "clinical-audit-workbench",
        "dataforge-align",
        "triton-kernel-lab",
        "silicon-roofline-rtl",
        "physai-safety-sim",
    ):
        assert slug in pitch_html, f"Missing proof repo '{slug}' in pitch-coach.html"

    for tid in (
        "JF01", "JF02", "JF03", "JF04", "JF05", "JF06",
        "JF07", "JF08", "JF09", "JF10", "JF11", "JF12",
        "NE01", "NE02", "NE03", "NE04", "NE05",
    ):
        assert tid in pitch_html, f"Missing career track '{tid}' in pitch-coach.html"

    for nav_href in (
        "../index.html",
        "index.html",
        "apply.html",
        "resume-builder.html",
        "tracker.html",
        "../proofs.html",
    ):
        assert f'href="{nav_href}"' in pitch_html, f"Missing nav link '{nav_href}' in pitch-coach.html"


def test_case_study_studio_covers_all_repos_tracks_presets_and_zero_green() -> None:
    studio_html = (REPO_ROOT / "docs" / "career-kit" / "case-study-studio.html").read_text(encoding="utf-8")
    assert not re.search(
        r"\b(?:green|lime|emerald|forestgreen|seagreen|mediumseagreen|limegreen|lightgreen|darkgreen)\b",
        studio_html,
        flags=re.IGNORECASE,
    ), "Disallowed green color keyword found in docs/career-kit/case-study-studio.html"

    for slug in (
        "ai-platform-mesh",
        "trustplane-firewall",
        "inferlens-bench",
        "vericite-rag",
        "clinical-audit-workbench",
        "dataforge-align",
        "triton-kernel-lab",
        "silicon-roofline-rtl",
        "physai-safety-sim",
    ):
        assert slug in studio_html, f"Missing proof repo '{slug}' in case-study-studio.html"

    for tid in (
        "JF01", "JF02", "JF03", "JF04", "JF05", "JF06",
        "JF07", "JF08", "JF09", "JF10", "JF11", "JF12",
        "NE01", "NE02", "NE03", "NE04", "NE05",
    ):
        assert tid in studio_html, f"Missing career track '{tid}' in case-study-studio.html"

    for company in ("Nvidia", "Capital One", "Booz Allen", "Varian Medical", "State Street", "Visa"):
        assert company in studio_html, f"Missing enterprise preset '{company}' in case-study-studio.html"

    for nav_href in (
        "../index.html",
        "index.html",
        "apply.html",
        "resume-builder.html",
        "pitch-coach.html",
        "tracker.html",
        "../proofs.html",
    ):
        assert f'href="{nav_href}"' in studio_html, f"Missing nav link '{nav_href}' in case-study-studio.html"


def test_downloads_library_catalogs_all_54_pdfs_and_zero_green() -> None:
    downloads_html = (REPO_ROOT / "docs" / "downloads.html").read_text(encoding="utf-8")
    assert not re.search(
        r"\b(?:green|lime|emerald|forestgreen|seagreen|mediumseagreen|limegreen|lightgreen|darkgreen)\b",
        downloads_html,
        flags=re.IGNORECASE,
    ), "Disallowed green color keyword found in docs/downloads.html"

    # Verify 5 Executive Decks & Reports
    for url in (
        "keynotes/00_state_of_production_ai_2026_keynote.pdf",
        "EXECUTIVE_PORTFOLIO_SHEET_2027.pdf",
        "https://mehtama1234.github.io/fortune-1000-ai-jobs/F1000_EXECUTIVE_BRIEFING_2027.pdf",
        "https://mehtama1234.github.io/all-market-ai-jobs/ALL_MARKET_PULSE_DIGEST_2027.pdf",
        "https://mehtama1234.github.io/all-market-ai-jobs/CROSS_CENSUS_REPORT_2027.pdf",
    ):
        assert url in downloads_html, f"Missing executive PDF '{url}' in docs/downloads.html"

    # Verify 17/17 Track Resume PDFs from pdf_manifest.json
    manifest = json.loads(
        (REPO_ROOT / "docs" / "career-kit" / "pdfs" / "pdf_manifest.json").read_text(encoding="utf-8")
    )
    resume_entries = [
        p for p in manifest["pdfs"] if str(p.get("path", "")).startswith("docs/career-kit/pdfs/")
    ]
    assert len(resume_entries) == 17
    for entry in resume_entries:
        rel_pdf = f"career-kit/pdfs/{entry['filename']}"
        assert rel_pdf in downloads_html, f"Missing track resume PDF '{rel_pdf}' in docs/downloads.html"

    # Verify 20/20 Flagship F1000 Target-Company Brief PDFs
    f1000_slugs = (
        "nvidia", "booz-allen", "state-street", "adobe", "capital-one",
        "varian-medical", "hp", "mastercard", "micron", "mckesson",
        "intel", "merck", "general-mills", "hartford", "chubb",
        "visa", "coca-cola", "pall", "equinix", "honeywell",
    )
    for slug in f1000_slugs:
        brief_url = f"https://mehtama1234.github.io/fortune-1000-ai-jobs/briefs/{slug}_brief_2027.pdf"
        assert brief_url in downloads_html, f"Missing F1000 brief PDF '{brief_url}' in docs/downloads.html"

    # Verify 12/12 5-Round Technical Interview Prep PDFs (JF01-JF12)
    for i in range(1, 13):
        tid = f"JF{i:02d}"
        iv_url = f"https://mehtama1234.github.io/all-market-ai-jobs/interview-pdfs/{tid}_interview_pack_2027.pdf"
        assert iv_url in downloads_html, f"Missing interview pack PDF '{iv_url}' in docs/downloads.html"

    # Verify required nav links
    for nav_href in (
        "index.html",
        "executive-sheet.html",
        "proofs.html",
        "search.html",
        "career-kit/apply.html",
        "career-kit/resume-builder.html",
    ):
        assert f'href="{nav_href}"' in downloads_html, f"Missing nav link '{nav_href}' in docs/downloads.html"




