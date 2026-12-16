"""Tests for Site-Wide Cmd+K Zero-CDN Search Index & Self-Host Quickstart Hub (Track 3)."""
from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_jobs.search_index import (
    EXPECTED_COUNTS,
    SEARCH_INDEX_PATH,
    build_search_index,
    compute_index_sha256,
    verify_search_index,
)
from ai_jobs.search_index import (
    main as search_index_main,
)
from scripts.build_site import page_shell
from scripts.quickstart_page import CLI_SUBCOMMANDS, build_quickstart_html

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
        self._skip_depth = 0
        self.text_chunks: list[str] = []
        self.external_assets: list[str] = []
        self.local_refs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in ("script", "style"):
            self._skip_depth += 1
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t == "link" and attr_map.get("href"):
            href = attr_map["href"]
            if href.startswith(("http://", "https://", "//")):
                self.external_assets.append(href)
        elif t in ("script", "img") and attr_map.get("src"):
            src = attr_map["src"]
            if src.startswith(("http://", "https://", "//")):
                self.external_assets.append(src)
            elif not src.startswith("data:"):
                self.local_refs.append(src)
        elif t == "a" and attr_map.get("href"):
            href = attr_map["href"]
            if not href.startswith(("#", "http://", "https://", "mailto:")):
                self.local_refs.append(href)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.text_chunks.append(data)


def test_build_search_index_exact_counts_and_v4_pages() -> None:
    index = build_search_index()
    ok, errors = verify_search_index(index)
    assert ok, f"verify_search_index failed: {errors}"

    counts = index["counts"]
    assert counts["packages"] == 50
    assert counts["chapters"] == 10
    assert counts["labs"] == 10
    assert counts["products"] == 9
    assert counts["war_room"] == 8
    assert counts["design_studio"] == 6
    assert counts["agent_dags"] == 5
    assert counts["pages"] == 59
    assert counts["total"] == 157
    assert len(index["items"]) == 157

    hrefs = {item["href"] for item in index["items"]}
    assert "flagships.html" in hrefs
    assert "deck.html" in hrefs
    assert "one-pager.html" in hrefs
    assert "roofline.html" in hrefs
    assert "rollout-lab.html" in hrefs
    assert "quickstart.html" in hrefs
    assert "posttrain-lab.html" in hrefs
    assert "rag-lab.html" in hrefs
    assert "voice-lab.html" in hrefs
    assert "command-center.html" in hrefs
    assert "certification.html" in hrefs
    assert "api-docs.html" in hrefs
    assert "data-curation-lab.html" in hrefs
    assert "edge-quant-lab.html" in hrefs
    assert "ann-index-lab.html" in hrefs
    assert "specdecode-lab.html" in hrefs
    assert "multiregion-lab.html" in hrefs
    assert "toolbench-lab.html" in hrefs
    assert "kernel-fusion-lab.html" in hrefs
    assert "privacy-guardrails-lab.html" in hrefs
    assert "eval-flywheel-lab.html" in hrefs
    assert "moe-routing-lab.html" in hrefs
    assert "testtime-scaling-lab.html" in hrefs
    assert "multimodal-vlm-lab.html" in hrefs
    assert "tour.html" in hrefs


def test_build_search_index_is_deterministic_and_timestamp_free() -> None:
    first = build_search_index()
    second = build_search_index()
    assert first["index_sha256"] == second["index_sha256"]
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
    assert "timestamp" not in first
    assert "generated_at" not in first


def test_search_index_href_hygiene() -> None:
    index = build_search_index()
    for item in index["items"]:
        href = item["href"]
        assert isinstance(href, str) and href.endswith(".html"), f"bad href: {href!r}"
        assert not href.startswith("/"), f"leading slash in href: {href!r}"
        assert "?" not in href, f"query string in href: {href!r}"
        assert "http://" not in href and "https://" not in href, f"absolute URL in href: {href!r}"


def test_verify_search_index_detects_tampering_and_violations() -> None:
    base = build_search_index()

    # 1. Tamper item title without updating hash
    tampered = copy.deepcopy(base)
    tampered["items"][0]["title"] = "Tampered Title"
    ok, errors = verify_search_index(tampered)
    assert not ok
    assert any("index_sha256 mismatch" in e for e in errors)

    # 2. Leading slash in href (even if re-hashed)
    bad_href = copy.deepcopy(base)
    bad_href["items"][0]["href"] = "/index.html"
    bad_href["index_sha256"] = compute_index_sha256(bad_href)
    ok, errors = verify_search_index(bad_href)
    assert not ok
    assert any("non-relative href" in e for e in errors)

    # 3. Query string in href
    bad_query = copy.deepcopy(base)
    bad_query["items"][0]["href"] = "packages.html?q=eval-gate"
    bad_query["index_sha256"] = compute_index_sha256(bad_query)
    ok, errors = verify_search_index(bad_query)
    assert not ok
    assert any("query string" in e for e in errors)

    # 4. Duplicate ID
    dup = copy.deepcopy(base)
    dup["items"][1]["id"] = dup["items"][0]["id"]
    dup["index_sha256"] = compute_index_sha256(dup)
    ok, errors = verify_search_index(dup)
    assert not ok
    assert any("duplicate item id" in e for e in errors)


def test_search_index_cli_write_and_verify(tmp_path: Path) -> None:
    out_file = tmp_path / "search-index.json"
    rc_write = search_index_main(["--out", str(out_file)])
    assert rc_write == 0
    assert out_file.exists()

    rc_verify = search_index_main(["--verify", str(out_file)])
    assert rc_verify == 0

    # Tamper written file and confirm CLI returns non-zero
    raw = json.loads(out_file.read_text(encoding="utf-8"))
    raw["items"][0]["summary"] = "corrupted"
    out_file.write_text(json.dumps(raw), encoding="utf-8")
    assert search_index_main(["--verify", str(out_file)]) == 1

    # Missing file returns non-zero
    assert search_index_main(["--verify", str(tmp_path / "missing.json")]) == 1


def test_committed_search_index_artifact_is_valid() -> None:
    assert SEARCH_INDEX_PATH.exists(), "site/assets/search-index.json must be generated"
    data = json.loads(SEARCH_INDEX_PATH.read_text(encoding="utf-8"))
    ok, errors = verify_search_index(data)
    assert ok, f"site/assets/search-index.json failed verification: {errors}"
    for key, expected in EXPECTED_COUNTS.items():
        assert data["counts"][key] == expected


def test_search_js_syntax_and_zero_cdn_contract() -> None:
    js_path = REPO_ROOT / "site/kit/search.js"
    assert js_path.exists()
    res = subprocess.run(
        ["node", "--check", str(js_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"node --check failed: {res.stderr}"

    src = js_path.read_text(encoding="utf-8")
    assert '"assets/search-index.json"' in src
    assert '"/assets/search-index.json"' not in src
    assert "http://" not in src and "https://" not in src
    assert "sd-cmdk-style" in src
    assert "var(--rust)" in src and "var(--on-rust)" in src
    assert 'role", "dialog"' in src
    assert 'role", "combobox"' in src
    assert 'role", "listbox"' in src
    assert 'role", "option"' in src
    assert "#cmdk-trigger" in src
    assert "[data-search-trigger]" in src


def test_search_js_fuzzy_ranking_contract_in_node() -> None:
    js_path = REPO_ROOT / "site/kit/search.js"
    idx_path = SEARCH_INDEX_PATH
    node_script = f"""
const fs = require("fs");
const vm = require("vm");
const idx = JSON.parse(fs.readFileSync({json.dumps(str(idx_path))}, "utf8"));
const code = fs.readFileSync({json.dumps(str(js_path))}, "utf8");
const sandbox = {{ globalThis: null }};
sandbox.globalThis = sandbox;
sandbox.__SEARCH_INDEX__ = idx;
vm.runInNewContext(code, sandbox);

const api = sandbox.AIPortfolioSearch;
if (!api || typeof api.open !== "function" || typeof api.close !== "function" || typeof api.toggle !== "function" || typeof api.search !== "function") {{
  throw new Error("AIPortfolioSearch API incomplete");
}}

const rExact = api.search("eval-gate", "all", idx.items);
if (!rExact.length || rExact[0].id !== "pkg:eval-gate") {{
  throw new Error("Expected pkg:eval-gate first, got: " + JSON.stringify(rExact[0]));
}}

const rRoof = api.search("roofline", "all", idx.items);
if (!rRoof.length || rRoof[0].href !== "roofline.html") {{
  throw new Error("Expected roofline.html first, got: " + JSON.stringify(rRoof[0]));
}}

const rQuick = api.search("quickstart", "all", idx.items);
if (!rQuick.length || rQuick[0].href !== "quickstart.html") {{
  throw new Error("Expected quickstart.html first, got: " + JSON.stringify(rQuick[0]));
}}

const rFuzzy = api.search("kvcache", "all", idx.items);
if (!rFuzzy.length) {{
  throw new Error("Expected fuzzy match for kvcache");
}}

const rWar = api.search("", "war_room", idx.items);
if (rWar.length !== 8 || !rWar.every((x) => x.category === "war_room")) {{
  throw new Error("Expected 8 war_room items, got: " + rWar.length);
}}

const rDs = api.search("", "design_studio", idx.items);
if (rDs.length !== 6 || !rDs.every((x) => x.category === "design_studio")) {{
  throw new Error("Expected 6 design_studio items, got: " + rDs.length);
}}

const rDag = api.search("", "agent_dag", idx.items);
if (rDag.length !== 5 || !rDag.every((x) => x.category === "agent_dag")) {{
  throw new Error("Expected 5 agent_dag items, got: " + rDag.length);
}}

const rEmpty = api.search("", "all", idx.items);
if (rEmpty.length === 0 || rEmpty.length > 15) {{
  throw new Error("Expected curated results on empty query, got: " + rEmpty.length);
}}

console.log("NODE_SEARCH_CONTRACT_OK");
"""
    res = subprocess.run(
        ["node", "-e", node_script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"Node contract test failed:\nSTDOUT:{res.stdout}\nSTDERR:{res.stderr}"
    assert "NODE_SEARCH_CONTRACT_OK" in res.stdout


def test_quickstart_page_sections_hygiene_and_links() -> None:
    html_out = build_quickstart_html(page_shell)
    assert "<title>Quickstart &amp; Self-Host Hub" in html_out
    assert 'id="docker"' in html_out
    assert 'id="cli"' in html_out
    assert 'id="byok"' in html_out
    assert 'id="passport"' in html_out

    # Docker Compose stacks
    assert "docker-compose.yml" in html_out
    assert "compose.yaml" in html_out
    assert "docker compose up --build" in html_out
    assert "docker compose -f compose.yaml up --build" in html_out

    # All 9 unified ai-portfolio CLI subcommands
    assert len(CLI_SUBCOMMANDS) == 9
    for subcmd, _, _ in CLI_SUBCOMMANDS:
        assert f"<code>{subcmd}</code>" in html_out

    # BYOK providers & receipt verification
    for provider in ("local-control-plane", "openai-compat", "anthropic", "gemini"):
        assert provider in html_out
    assert "--verify-receipt" in html_out

    # Fork-and-Prove Skill Passport & copy buttons
    assert "PROOF_PASSPORT.json" in html_out
    assert "assets/proof-passport-badge.svg" in html_out
    assert 'class="qs-copy"' in html_out

    # Parse HTML for zero external CDN assets, zero banned cliches, and zero broken local links
    parser = _VisibleTextAndAssetParser()
    parser.feed(html_out)
    assert parser.external_assets == [], f"External CDN assets found: {parser.external_assets}"

    visible_text = " ".join(parser.text_chunks)
    for cliche in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(cliche)}\b", visible_text, re.IGNORECASE), (
            f"Banned cliche found in quickstart HTML: {cliche!r}"
        )

    site_dir = REPO_ROOT / "site"
    for ref in parser.local_refs:
        clean_ref = ref.split("#", 1)[0]
        if not clean_ref:
            continue
        target = (site_dir / clean_ref).resolve()
        assert target.exists(), f"Broken local link in quickstart HTML: {ref!r} -> {target}"


def test_quickstart_page_handles_empty_fallback_inputs() -> None:
    html_out = build_quickstart_html(page_shell, passport={}, bench_receipt={})
    assert "Quickstart &amp; Self-Host Hub" in html_out
    assert "pending-local-mint" in html_out
    assert "local-control-plane" in html_out


def test_verify_search_index_rejects_javascript_and_traversal_hrefs() -> None:
    base = build_search_index()
    for bad_href in ("javascript:alert(1)//.html", "../secret.html", "..html", "sub/../page.html", "a/b/c.html"):
        tampered = copy.deepcopy(base)
        tampered["items"][0]["href"] = bad_href
        tampered["index_sha256"] = compute_index_sha256(tampered)
        ok, errors = verify_search_index(tampered)
        assert not ok, f"Expected verify_search_index to reject {bad_href!r}"
        assert any("invalid relative html href" in e for e in errors)


def test_search_js_rejects_punctuation_only_queries_and_null_items_in_node() -> None:
    js_path = REPO_ROOT / "site/kit/search.js"
    idx_path = SEARCH_INDEX_PATH
    node_script = f"""
const fs = require("fs");
const vm = require("vm");
const idx = JSON.parse(fs.readFileSync({json.dumps(str(idx_path))}, "utf8"));
const code = fs.readFileSync({json.dumps(str(js_path))}, "utf8");
const sandbox = {{ globalThis: null }};
sandbox.globalThis = sandbox;
sandbox.__SEARCH_INDEX__ = idx;
vm.runInNewContext(code, sandbox);

const api = sandbox.AIPortfolioSearch;
for (const q of ["---", "___", " - _ - "]) {{
  const res = api.search(q, "all", idx.items);
  if (res.length !== 0) {{
    throw new Error("Expected empty results for punctuation query " + JSON.stringify(q) + ", got " + res.length);
  }}
}}

const withNulls = [null, undefined, "bad", 42].concat(idx.items);
const resWithNulls = api.search("roofline", "all", withNulls);
if (!resWithNulls.length || resWithNulls[0].href !== "roofline.html") {{
  throw new Error("Expected roofline.html with null entries in itemsOverride, got: " + JSON.stringify(resWithNulls[0]));
}}

console.log("NODE_SEARCH_REGRESSION_OK");
"""
    res = subprocess.run(
        ["node", "-e", node_script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"Node regression test failed:\nSTDOUT:{res.stdout}\nSTDERR:{res.stderr}"
    assert "NODE_SEARCH_REGRESSION_OK" in res.stdout


def test_quickstart_page_handles_corrupted_and_partial_inputs() -> None:
    corrupted_cases = [
        ({"claims": {"labs_verified": None, "labs_total": None, "products_shipped": 42}}, {"probes_passed": None}),
        ({"claims": {"labs_verified": "ten", "packages_benchmarked": True}}, {"probes_passed": "nine", "probes_total": False}),
        ({"claims": "corrupted", "attestation": ["not", "a", "dict"]}, {"p95_latency_ms": None}),
        ({"attestation": {"leaf_count": None}}, {}),
        ([], "corrupted"),
    ]
    for passport_in, bench_in in corrupted_cases:
        html_out = build_quickstart_html(page_shell, passport=passport_in, bench_receipt=bench_in)  # type: ignore[arg-type]
        assert "Quickstart &amp; Self-Host Hub" in html_out
        assert "10/10" in html_out or "50/50" in html_out

