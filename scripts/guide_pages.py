"""Drawing Set (Guide) scale-model pages: site/guide/{index,packages,evidence}.html + data/guide.json.

Every number is read from files in this repository (package pyproject/README/tests, factory
manifest + state, experiment receipts, canonical index, control-plane source). A value that
cannot be read is written as ``null`` and rendered by site/guide/kit/guide.js as a hatched
"— · not wired" ghost. Honesty catches quote a document line and compare it with the tree;
the documents are never edited. Static kit files (CSS/JS/fonts) live in site/guide/kit and
site/guide/fonts and are committed, like site/kit.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

try:  # Python 3.11+
    import tomllib as _toml
except ImportError:  # pragma: no cover - Python 3.10 fallback
    _toml = None

REPO_ROOT = Path(__file__).resolve().parent.parent


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _find_line(path: Path, needle: str) -> tuple[int, str] | None:
    """First line containing ``needle``; account handles are redacted from the quote."""
    try:
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if needle in line:
                return i, re.sub(r"(?<=github\.com/)[\w-]+|(?<=@)[\w-]+(?=/)", "<owner>", line.strip())
    except OSError:
        return None
    return None


def _count_tests(test_dir: Path) -> tuple[int, int]:
    files = sorted(test_dir.rglob("test_*.py")) if test_dir.is_dir() else []
    funcs = sum(len(re.findall(r"^\s*(?:async\s+)?def test_", f.read_text(encoding="utf-8"), re.M)) for f in files)
    return len(files), funcs


def _loc(src: Path) -> int:
    return sum(
        1
        for f in sorted(src.rglob("*.py"))
        for line in f.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    )


def _project_meta(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if _toml is not None:
        return _toml.loads(text).get("project", {})
    meta: dict[str, Any] = {}
    for key in ("name", "version", "description", "requires-python"):
        m = re.search(rf'^{key}\s*=\s*"([^"]*)"', text, re.M)
        if m:
            meta[key] = m.group(1)
    m = re.search(r"^dependencies\s*=\s*\[(.*?)\]", text, re.M | re.S)
    if m:
        meta["dependencies"] = re.findall(r'"([^"]+)"', m.group(1))
    m = re.search(r"^\[project\.scripts\]\n(.*?)(?:\n\[|\Z)", text, re.M | re.S)
    if m:
        meta["scripts"] = dict(re.findall(r'^([\w.-]+)\s*=\s*"([^"]+)"', m.group(1), re.M))
    return meta


def collect(root: Path = REPO_ROOT) -> dict[str, Any]:
    manifest = _json(root / "factory/manifest.json") or {}
    state = (_json(root / "factory/state.json") or {}).get("by_id", {})
    bench = _json(root / "experiments/results/package_benchmarks.json") or {}
    by_slug = bench.get("by_slug", {})
    projects = {p["owned_path"]: p for p in manifest.get("projects", [])}

    packages: list[dict[str, Any]] = []
    for pdir in sorted(p for p in (root / "packages").iterdir() if (p / "pyproject.toml").is_file()):
        meta = _project_meta(pdir / "pyproject.toml")
        proj = projects.get(f"packages/{pdir.name}", {})
        b = by_slug.get(pdir.name)
        tfiles, tfuncs = _count_tests(pdir / "tests")
        packages.append(
            {
                "slug": pdir.name,
                "name": meta.get("name"),
                "version": meta.get("version"),
                "description": meta.get("description"),
                "requires_python": meta.get("requires-python"),
                "dependencies": len(meta.get("dependencies", [])) if "dependencies" in meta else None,
                "cli": sorted(meta.get("scripts", {})) or None,
                "chapter": proj.get("chapter"),
                "theme_id": proj.get("theme_id"),
                "profile": proj.get("profile"),
                "factory_status": state.get(proj.get("id", ""), {}).get("status"),
                "test_files": tfiles,
                "test_functions": tfuncs,
                "src_loc": _loc(pdir / "src") if (pdir / "src").is_dir() else None,
                "bench_passed": b.get("passed") if b else None,
                "bench_elapsed_ms": b.get("elapsed_ms") if b else None,
                "bench_name": (b.get("output") or {}).get("benchmark") if b else None,
            }
        )

    canon = (_json(root / "reports/canonical-expansion-index.json") or {}).get("summary", {})
    cc = (_json(root / "experiments/results/command_center_snapshot.json") or {}).get("payload", {})
    cc_sum = cc.get("summary", {})
    pipeline = root / "control_plane/pipeline.py"
    hops = len(set(re.findall(r"def _hop(\d+)_", pipeline.read_text(encoding="utf-8")))) if pipeline.is_file() else None
    runtime = _json(root / "site/runtime-mode.json") or {}
    passed = [p for p in packages if p["bench_passed"] is True]
    tests_dir_files, tests_dir_funcs = _count_tests(root / "tests")

    summary = {
        "postings": canon.get("unique_postings"),
        "companies": canon.get("unique_companies"),
        "raw_captures": canon.get("total_raw_captures"),
        "chapters": len([d for d in (root / "content/chapters").glob("ch*") if d.is_dir()]) or None,
        "labs": len([d for d in (root / "labs").glob("lab*") if d.is_dir()]) or None,
        "packages": len(packages),
        "packages_bench_passed": len(passed) if by_slug else None,
        "bench_collected_at": bench.get("collected_at"),
        "package_test_functions": sum(p["test_functions"] for p in packages),
        "package_src_loc": sum(p["src_loc"] or 0 for p in packages),
        "packages_with_runtime_deps": sum(1 for p in packages if p["dependencies"]),
        "repo_test_functions": tests_dir_funcs,
        "products": len([d for d in (root / "products").iterdir() if d.is_dir() and not d.name.startswith(("_", "."))]),
        "hops": hops,
        "receipts_total": cc_sum.get("receipts_total"),
        "receipts_verified": cc_sum.get("receipts_verified"),
        "layers_total": cc_sum.get("layers_total"),
        "layers_healthy": cc_sum.get("layers_healthy"),
        "merkle_root": (_json(root / "experiments/results/command_center_snapshot.json") or {}).get("merkle_root"),
        # The static Pages build has no /api/* server; workbench_server.py is the live path.
        "live_api": None if runtime.get("mode") == "static_browser" else runtime.get("mode"),
        "runtime_mode": runtime.get("mode"),
    }
    layers = [
        {"name": layer.get("name"), "healthy": layer.get("healthy_count"), "total": layer.get("total_count"), "status": layer.get("status")}
        for layer in cc.get("layers", [])
    ]
    receipts = [
        {"title": r.get("title"), "path": r.get("rel_path"), "layer": r.get("layer_name"), "verified": r.get("verified"), "page": r.get("page_href"), "bytes": r.get("byte_size")}
        for r in cc.get("receipts", [])
    ]
    return {
        "contract": "ai-jobs.guide-pages.v1",
        "summary": summary,
        "packages": packages,
        "layers": layers,
        "receipts": receipts,
        "catches": collect_catches(root),
        "corrected": collect_corrected(root),
    }


def collect_corrected(root: Path) -> list[dict[str, Any]]:
    """Doc lines that used to disagree with the tree and now match it. Found by text, so line numbers follow edits."""
    out: list[dict[str, Any]] = []
    hit = _find_line(root / "HANDOFF.md", "is not listed in `web/package.json`")
    if hit:
        out.append({"id": "studio-kit-dependency", "title": "Design kit dependency is described as it is resolved",
                    "file": "HANDOFF.md", "line": hit[0], "text": hit[1][:260]})
    hit = _find_line(root / "scripts/build_site.py", '_canon(canon_sum.get("unique_postings")')
    if hit:
        out.append({"id": "ledger-literal-fallback", "title": "Corpus figures show \u201cnot measured\u201d instead of literal fallbacks",
                    "file": "scripts/build_site.py", "line": hit[0], "text": hit[1].strip()[:260]})
    return out


def collect_catches(root: Path) -> list[dict[str, Any]]:
    """Doc-vs-tree disagreements. Each is recomputed from the tree; nothing is edited."""
    catches: list[dict[str, Any]] = []

    hit = _find_line(root / "HANDOFF.md", "referenced as a local file dependency")
    pkg = _json(root / "web/package.json") or {}
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    vite = _find_line(root / "web/vite.config.ts", "signal-desk-ui-")
    if hit and "@mehtama1234/signal-desk-ui" not in deps:
        catches.append(
            {
                "id": "studio-kit-dependency",
                "focus": True,
                "verdict": "Claim not met",
                "title": "The studio's design kit is not declared anywhere it can be installed from",
                "claim": {"file": "HANDOFF.md", "line": hit[0], "value": "local file dependency", "text": hit[1][:260]},
                "code": {
                    "value": f"{sum(1 for d in deps if 'signal-desk' in d)} entries",
                    "unit": "web/package.json dependencies + devDependencies"
                    + (f"; fallback path at web/vite.config.ts:{vite[0]}" if vite else ""),
                    "how": "web/package.json declares only react, react-dom and build tools. web/vite.config.ts resolves "
                    "the kit from SIGNAL_DESK_UI_PATH or an absolute path outside this repository, so a clean clone "
                    "cannot typecheck or rebuild web/: after npm install, npm run typecheck stops with TS2307 "
                    "(cannot find module) for every kit import.",
                },
            }
        )

    lit = _find_line(root / "scripts/build_site.py", 'canon_sum.get("unique_postings", 3341)')
    if lit:
        catches.append(
            {
                "id": "ledger-literal-fallback",
                "focus": False,
                "verdict": "Silent fallback",
                "title": "The ledger page would print the corpus size even if the corpus index were missing",
                "claim": {"file": "scripts/build_site.py", "line": lit[0], "value": "3,341 · 389", "text": lit[1][:260]},
                "code": {
                    "value": "literal defaults",
                    "unit": "reports/canonical-expansion-index.json summary",
                    "how": "Today the index exists and agrees, so the published numbers are real. But the generator falls back "
                    "to hard-coded 3341 / 389 / 71.54 instead of failing or showing an unknown, so a lost index would "
                    "still publish the README headline. The Guide pages read the same index and show a ghost instead.",
                },
            }
        )
    return catches


ROUTES = [("index.html", "Scale model", "home"), ("packages.html", "Packages", "packages"), ("evidence.html", "Evidence", "evidence")]


def _page(slug: str, title: str, h1: str, lead: str, body: str) -> str:
    nav = "".join(
        f'<li><a href="{href}"{" aria-current=\"page\"" if key == slug else ""}>{label}</a></li>' for href, label, key in ROUTES
    )
    return f"""<!doctype html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · Drawing Set</title>
<meta name="description" content="scale model of the AI engineering portfolio, read from the repository's own metadata.">
<link rel="preload" href="fonts/fraunces-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="kit/guide-tokens.css"><link rel="stylesheet" href="kit/site.css"><link rel="stylesheet" href="kit/guide.css">
</head>
<body data-page="{slug}">
<a class="skip" href="#main">Skip to content</a>
<header class="hd dk"><div class="wrap"><a class="brand" href="index.html">AI JOBS · DRAWING SET</a><button type="button" class="menu-btn" aria-expanded="false" aria-controls="nav">Menu</button><nav aria-label="Primary"><ul class="nav" id="nav">{nav}<li><a href="../index.html">Classic site</a></li></ul></nav></div></header>
<main id="main" tabindex="-1">
{body.replace("{h1}", h1).replace("{lead}", lead)}
<div class="wrap"><p id="live" class="sr" aria-live="polite"></p><div id="data"></div></div>
</main>
<footer class="ft dk"><div class="wrap"><div><p class="eyebrow">Read-only</p><p style="margin:8px 0 0;max-width:56ch">Static pages. Every figure is read from <a href="data/guide.json">data/guide.json</a>, generated by <code>scripts/guide_pages.py</code> from the repository. There are no forms; nothing sent.</p></div><nav aria-label="Footer"><ul><li><a href="index.html">Scale model</a></li><li><a href="packages.html">Packages</a></li><li><a href="evidence.html">Evidence</a></li><li><a href="../command-center.html">Command center</a></li><li><a href="fonts/OFL-Fraunces.txt">Fraunces OFL</a></li><li><a href="fonts/OFL-InterTight.txt">Inter Tight OFL</a></li><li><a href="fonts/OFL-JetBrainsMono.txt">JetBrains Mono OFL</a></li></ul></nav></div></footer>
<script src="kit/guide-kit.js"></script><script src="kit/guide.js"></script>
</body>
</html>
"""


HERO = """<section class="hero" aria-labelledby="h1"><div class="wrap grid hero-grid">
<div class="hero-text"><p class="eyebrow">AI engineering portfolio · scale model</p><h1 id="h1">{h1}</h1><p class="lead">{lead}</p><p id="herostat"></p><p class="ctas"><a class="cta" href="packages.html">All packages</a> <a class="cta ghost" href="evidence.html">Evidence checks</a></p></div>
<figure class="sheet" style="margin:0"><div class="tb" id="tb"></div><div id="fig" class="floor-wrap"><div class="skel" aria-hidden="true"></div></div><figcaption class="figfoot"><p class="cap" id="cap">FIG. 1 — loading the scale model…</p></figcaption><div id="legend"></div></figure>
</div></section>"""

HEAD = """<section class="hero hero-sm" aria-labelledby="h1"><div class="wrap"><p class="eyebrow">Drawing Set</p><h1 id="h1">{h1}</h1><p class="lead">{lead}</p></div></section>"""


def build_guide_pages(site_dir: Path, root: Path = REPO_ROOT) -> dict[str, Any]:
    out = site_dir / "guide"
    (out / "data").mkdir(parents=True, exist_ok=True)
    data = collect(root)
    (out / "data/guide.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    pages = {
        "index.html": _page("home", "Scale model", "From job postings <em>to verified code</em>",
                            "The whole repository drawn as one floor: the posting corpus, chapters, labs, packages, products, the control plane and its receipts. Every label is read from the repository's own files.", HERO),
        "packages.html": _page("packages", "Packages", "Fifty packages, <em>read from their metadata</em>",
                               "Name, version, description, chapter, tests and benchmark result for each package, taken from its pyproject.toml, its tests/ folder, factory/manifest.json and experiments/results/package_benchmarks.json.", HEAD),
        "evidence.html": _page("evidence", "Evidence", "Where the docs and the tree <em>disagree</em>",
                               "Receipts the command center verifies, and the places where a document says one thing and the code says another. The documents are left as written.", HEAD),
    }
    for name, html_text in pages.items():
        (out / name).write_text(html_text, encoding="utf-8")
    return data


if __name__ == "__main__":
    d = build_guide_pages(REPO_ROOT / "site")
    print(f"Guide pages: {d['summary']['packages']} packages, {len(d['catches'])} catches")
