"""Unit & integration tests for the Signal Desk v0.4.0 Studio upgrade (Wave 2)."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

from ai_jobs.search_index import EXPECTED_COUNTS, verify_search_index

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = REPO_ROOT / "site"
STUDIO_DIR = SITE_DIR / "studio"
STUDIO_BUNDLE_PATH = STUDIO_DIR / "data" / "studio-bundle.json"

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


def _load_script(script_name: str):
    path = REPO_ROOT / "scripts" / script_name
    spec = importlib.util.spec_from_file_location(script_name.replace(".py", ""), path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_studio_bundle_schema_and_counts() -> None:
    assert STUDIO_BUNDLE_PATH.is_file(), "Missing site/studio/data/studio-bundle.json"
    bundle = json.loads(STUDIO_BUNDLE_PATH.read_text(encoding="utf-8"))
    assert (bundle.get("schema_version") or bundle.get("schema")) == "studio-bundle.v1"

    cc = bundle["command_center"]
    cc_summary = cc.get("payload", cc)["summary"]
    assert cc_summary["receipts_total"] == 31
    assert cc_summary["receipts_verified"] == 31

    assert len(bundle["chapters"]) == 10
    assert len(bundle["labs"]) == 10
    assert len(bundle["packages"]) == 50
    prods = bundle["products"]
    assert len(prods["products"] if isinstance(prods, dict) else prods) == 9
    assert len(bundle["control_plane"]["hops"]) == 6
    assert len(bundle["control_plane"]["gameday"]["scenarios"]) == 10
    assert len(bundle["agent_dags"]) == 5
    assert len(bundle["simulators"]) == 20
    assert len(bundle["war_room"]["incidents"]) == 8
    cert = bundle["certification"]
    assert len(cert.get("exam", cert)["challenges"]) == 12


def test_export_studio_data_verify_passes() -> None:
    exporter = _load_script("export_studio_data.py")
    assert exporter.main(["--verify"]) == 0


def test_verify_studio_static_integrity_zero_cdn_local_fonts_zero_cliches() -> None:
    verifier = _load_script("verify_studio.py")
    errors, stats = verifier.verify_static_studio()
    assert errors == [], f"Studio static integrity errors: {errors}"
    assert stats["woff2_count"] >= 8
    assert stats["css_count"] >= 1
    assert stats["js_count"] >= 1
    assert stats["bundle_bytes"] > 100_000


def test_site_index_has_studio_cta_and_nav_link() -> None:
    index_html = (SITE_DIR / "index.html").read_text(encoding="utf-8")
    assert 'href="studio/index.html"' in index_html
    assert "Launch Signal Desk v0.4 Studio" in index_html
    assert "Signal Desk Studio" in index_html

    no_script = re.sub(r"<script\b[^>]*>.*?</script>", " ", index_html, flags=re.DOTALL | re.IGNORECASE)
    no_style = re.sub(r"<style\b[^>]*>.*?</style>", " ", no_script, flags=re.DOTALL | re.IGNORECASE)
    visible = re.sub(r"<[^>]+>", " ", no_style).lower()
    for word in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(word)}\b", visible), f"Banned cliche '{word}' in site/index.html"


def test_search_index_includes_studio_entry() -> None:
    search_index_path = SITE_DIR / "assets" / "search-index.json"
    assert search_index_path.is_file()
    data = json.loads(search_index_path.read_text(encoding="utf-8"))
    ok, errs = verify_search_index(data)
    assert ok, f"search-index.json failed verification: {errs}"
    assert data["counts"]["pages"] == EXPECTED_COUNTS["pages"] == 59
    assert data["counts"]["total"] == sum(EXPECTED_COUNTS.values()) == 157
    hrefs = {item["href"] for item in data["items"]}
    assert "studio/index.html" in hrefs


def test_gitignore_excludes_web_node_modules_and_dist() -> None:
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "web/node_modules/" in gitignore
    assert "web/dist/" in gitignore


def test_go_script_includes_studio_stages_in_order() -> None:
    go_text = (REPO_ROOT / "go").read_text(encoding="utf-8")
    matches = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(r'"(\d+)/(\d+)\s+', go_text)]
    totals = {total for _, total in matches}
    assert totals == {55}
    assert [idx for idx, _ in matches] == list(range(1, 56))

    export_pos = go_text.index("scripts/export_studio_data.py")
    build_pos = go_text.index("scripts/build_site.py")
    verify_site_pos = go_text.index("scripts/verify_site.py")
    verify_studio_pos = go_text.index("scripts/verify_studio.py")
    snapshots_pos = go_text.index("scripts/visual_snapshots.py")
    pytest_pos = go_text.index("pytest -q")
    assert export_pos < build_pos < verify_site_pos < verify_studio_pos < snapshots_pos < pytest_pos
