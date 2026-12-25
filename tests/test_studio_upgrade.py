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
STUDIO_BUNDLE_PATH = REPO_ROOT / "web" / "public" / "data" / "studio-bundle.json"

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
    assert STUDIO_BUNDLE_PATH.is_file(), "Missing web/public/data/studio-bundle.json"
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


def test_compiled_studio_is_not_published() -> None:
    assert not STUDIO_DIR.exists(), "site/studio must not be published: it carries a private design kit"
    guard = _load_script("check_no_studio.py")
    assert guard.problems() == []
    assert guard.main() == 0


def test_site_index_names_studio_without_a_link() -> None:
    index_html = (SITE_DIR / "index.html").read_text(encoding="utf-8")
    assert 'href="studio/' not in index_html
    assert "The studio is available on request." in index_html

    no_script = re.sub(r"<script\b[^>]*>.*?</script>", " ", index_html, flags=re.DOTALL | re.IGNORECASE)
    no_style = re.sub(r"<style\b[^>]*>.*?</style>", " ", no_script, flags=re.DOTALL | re.IGNORECASE)
    visible = re.sub(r"<[^>]+>", " ", no_style).lower()
    for word in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(word)}\b", visible), f"Banned cliche '{word}' in site/index.html"


def test_search_index_has_no_studio_entry() -> None:
    search_index_path = SITE_DIR / "assets" / "search-index.json"
    assert search_index_path.is_file()
    data = json.loads(search_index_path.read_text(encoding="utf-8"))
    ok, errs = verify_search_index(data)
    assert ok, f"search-index.json failed verification: {errs}"
    assert data["counts"]["pages"] == EXPECTED_COUNTS["pages"] == 58
    assert data["counts"]["total"] == sum(EXPECTED_COUNTS.values()) == 156
    hrefs = {item["href"] for item in data["items"]}
    assert "studio/index.html" not in hrefs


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
    guard_pos = go_text.index("scripts/check_no_studio.py")
    snapshots_pos = go_text.index("scripts/visual_snapshots.py")
    pytest_pos = go_text.index("pytest -q")
    assert export_pos < build_pos < verify_site_pos < guard_pos < snapshots_pos < pytest_pos
