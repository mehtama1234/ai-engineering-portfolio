"""Tests for Wave 1 Track 1: flagship home renderer (scripts/flagship_home.py) and flagship README.md."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(REPO_ROOT), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from build_site import page_shell  # noqa: E402
from flagship_home import FLAGSHIP_LABS, ROLE_TOURS, build_flagship_index_html  # noqa: E402

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


def _visible_text(html_doc: str) -> str:
    stripped = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", html_doc, flags=re.DOTALL | re.IGNORECASE)
    return re.sub(r"<[^>]+>", " ", stripped).lower()


def test_build_flagship_index_html_renders_18_receipt_status_strip() -> None:
    snap_path = REPO_ROOT / "experiments" / "results" / "command_center_snapshot.json"
    expected_snap = json.loads(snap_path.read_text(encoding="utf-8"))
    expected_sum = expected_snap["payload"]["summary"]
    expected_merkle_prefix = expected_snap["merkle_root"][:16]

    html_doc = build_flagship_index_html(page_shell)

    assert 'id="fh-status-strip"' in html_doc
    assert f'{expected_sum["receipts_verified"]}/{expected_sum["receipts_total"]}' in html_doc
    assert f'{expected_sum["layers_healthy"]}/{expected_sum["layers_total"]}' in html_doc
    assert expected_sum["overall_status"] in html_doc
    assert expected_merkle_prefix in html_doc
    assert 'href="command-center.html"' in html_doc

    # Embedded summary JSON script matches live snapshot
    match = re.search(
        r'<script id="fh-snapshot-data" type="application/json">(.*?)</script>',
        html_doc,
        flags=re.DOTALL,
    )
    assert match is not None
    embedded = json.loads(match.group(1))
    assert embedded["receipts_verified"] == expected_sum["receipts_verified"]
    assert embedded["receipts_total"] == expected_sum["receipts_total"]
    assert embedded["layers_healthy"] == expected_sum["layers_healthy"]
    assert embedded["merkle_prefix"] == expected_merkle_prefix


def test_flagship_home_degraded_snapshot_handling() -> None:
    degraded_snap = {
        "contract": "ai-portfolio.command-center-snapshot.v1",
        "payload": {
            "summary": {
                "receipts_total": 18,
                "receipts_verified": 16,
                "layers_total": 5,
                "layers_healthy": 4,
                "all_verified": False,
                "overall_status": "DEGRADED",
            }
        },
        "merkle_root": "abcdef0123456789fedcba9876543210abcdef0123456789fedcba9876543210",
    }

    html_doc = build_flagship_index_html(page_shell, snapshot=degraded_snap)
    assert "16/18" in html_doc
    assert "4/5" in html_doc
    assert "DEGRADED" in html_doc
    assert "fh-pill--warn" in html_doc
    assert "abcdef0123456789" in html_doc


def test_flagship_home_dual_mode_live_static_fallback() -> None:
    html_doc = build_flagship_index_html(page_shell)
    assert 'fetch("runtime-mode.json")' in html_doc
    assert 'd.mode === "live_python_backend"' in html_doc
    assert "if (!live) return;" in html_doc
    assert 'fetch("/api/command-center/snapshot")' in html_doc
    # Ensure static guard precedes live API call
    assert html_doc.index("if (!live) return;") < html_doc.index('fetch("/api/command-center/snapshot")')


def test_flagship_home_five_role_filters_and_ctas() -> None:
    html_doc = build_flagship_index_html(page_shell)

    expected_roles = [
        "CTO/VP Eng",
        "Staff AI Infra",
        "AI Security Lead",
        "Applied AI/Agents",
        "Technical Recruiter",
    ]
    assert [r["label"] for r in ROLE_TOURS] == expected_roles
    for role in ROLE_TOURS:
        assert len(role["pages"]) == 4
        assert f'data-role="{role["id"]}"' in html_doc
        assert role["label"] in html_doc
        for page in role["pages"]:
            assert page["href"].endswith(".html")
            assert not page["href"].startswith(("http://", "https://", "/"))

    # Embedded role tours JSON matches Python constant
    match = re.search(
        r'<script id="fh-role-tours-data" type="application/json">(.*?)</script>',
        html_doc,
        flags=re.DOTALL,
    )
    assert match is not None
    embedded_roles = json.loads(match.group(1))
    assert len(embedded_roles) == 5
    assert [r["label"] for r in embedded_roles] == expected_roles

    # Required direct CTAs
    assert 'href="tour.html"' in html_doc
    assert 'href="products.html"' in html_doc


def test_flagship_home_six_flagship_lab_cards_with_inline_svgs() -> None:
    html_doc = build_flagship_index_html(page_shell)

    expected_labs = [
        ("Command Center", "command-center.html"),
        ("Control Plane", "control-plane.html"),
        ("P1 War-Room", "war-room.html"),
        ("GPU Roofline", "roofline.html"),
        ("Distributed Cluster Lab", "cluster-lab.html"),
        ("Staff Certification Exam", "certification.html"),
    ]
    assert [(lab["title"], lab["href"]) for lab in FLAGSHIP_LABS] == expected_labs

    lab_cards = re.findall(r'<article class="fh-lab-card".*?</article>', html_doc, flags=re.DOTALL)
    assert len(lab_cards) == 6
    for card_html, (title, href) in zip(lab_cards, expected_labs):
        assert title in card_html
        assert f'href="{href}"' in card_html
        svg_match = re.search(r"<svg\b.*?</svg>", card_html, flags=re.DOTALL)
        assert svg_match is not None
        svg_html = svg_match.group(0)
        assert "var(--" in svg_html
        # Inline SVGs use theme CSS variables, zero hardcoded hex colors
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b", svg_html)


def test_flagship_home_optional_architecture_svgs_and_chapters() -> None:
    sample_pipeline = '<svg class="sd-svg" viewBox="0 0 100 20"><rect width="100" height="20"/></svg>'
    sample_ladder = '<svg class="sd-svg" viewBox="0 0 100 20"><circle cx="10" cy="10" r="5"/></svg>'
    sample_chapters = [
        {
            "chapter": 1,
            "theme_id": "eval",
            "title": "Evaluation Gates",
            "question": "How do teams block silent regressions?",
            "profile": "Staff AI Engineer",
        }
    ]

    html_with = build_flagship_index_html(
        page_shell,
        pipeline_svg_html=sample_pipeline,
        ladder_svg_html=sample_ladder,
        ch_projects=sample_chapters,
    )
    assert 'id="fh-architecture"' in html_with
    assert sample_pipeline in html_with
    assert sample_ladder in html_with
    assert 'href="chapter-01.html"' in html_with
    assert "Evaluation Gates" in html_with

    html_without = build_flagship_index_html(page_shell, ch_projects=[])
    assert 'id="fh-architecture"' not in html_without
    assert 'id="fh-curriculum"' not in html_without


def test_flagship_home_css_tokens_zero_cdn_and_zero_banned_cliches() -> None:
    html_doc = build_flagship_index_html(page_shell)

    # Extra CSS tokens block: uses CSS vars, zero hardcoded hex colors
    fh_style_match = re.search(r"\.fh-eyebrow\b.*?</style>", html_doc, flags=re.DOTALL)
    assert fh_style_match is not None
    fh_style = fh_style_match.group(0)
    for token in ("var(--paper)", "var(--ink)", "var(--rust)", "var(--on-rust)", "var(--peach-soft)"):
        assert token in fh_style
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", fh_style)

    # Zero external CDN assets in <link>, <script>, <img>
    assert not re.search(r'<(?:link|script|img)\b[^>]+(?:href|src)="https?://', html_doc, flags=re.IGNORECASE)

    # Zero banned cliches in visible text
    visible = _visible_text(html_doc)
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible), f"Banned cliche '{cliche}' in flagship home HTML"


def test_readme_flagship_showcase_structure_and_guardrails() -> None:
    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    # Light/dark <picture> profile card embeds
    assert "<picture>" in readme_text
    assert 'media="(prefers-color-scheme: dark)"' in readme_text
    assert 'srcset="site/assets/profile-card-dark.svg"' in readme_text
    assert 'media="(prefers-color-scheme: light)"' in readme_text
    assert 'srcset="site/assets/profile-card-light.svg"' in readme_text
    assert (REPO_ROOT / "site" / "assets" / "profile-card-dark.svg").exists()
    assert (REPO_ROOT / "site" / "assets" / "profile-card-light.svg").exists()

    # Live GitHub Pages base URL
    assert "https://mehtama1234.github.io/ai-engineering-portfolio/" in readme_text

    # Start Here by Role table (5 roles)
    assert "Start Here by Role" in readme_text
    for role_label in (
        "CTO/VP Eng",
        "Staff AI Infra",
        "AI Security Lead",
        "Applied AI/Agents",
        "Technical Recruiter",
    ):
        assert role_label in readme_text

    # 6-hop Control Plane summary
    for hop in ("TrustPlane", "InferLens", "AgentBox", "VeriCite", "Gatekeeper", "PilotPulse"):
        assert hop in readme_text

    # 1-command run instructions
    assert "docker compose up" in readme_text
    assert "ai-portfolio serve" in readme_text
    assert "./go" in readme_text

    # Zero banned cliches
    lower_readme = readme_text.lower()
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", lower_readme), f"Banned cliche '{cliche}' in README.md"
