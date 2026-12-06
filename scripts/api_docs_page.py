"""Generate site/assets/openapi.json, light/dark SVG profile cards, and site/api-docs.html."""
from __future__ import annotations

import html
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_jobs.openapi_gen import (
    build_embed_snippets,
    build_openapi_spec,
    load_passport_metrics,
    write_openapi_and_cards,
)


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, separators=(",", ":")).replace("</", "<\\/")


def _extract_example_from_operation(op: dict[str, Any]) -> tuple[dict[str, Any] | str | None, dict[str, Any] | None]:
    """Return (request_example, response_example) from an OpenAPI operation."""
    req_ex: dict[str, Any] | None = None
    req_body = op.get("requestBody")
    if isinstance(req_body, dict):
        app_json = (req_body.get("content") or {}).get("application/json") or {}
        if "example" in app_json:
            req_ex = app_json["example"]

    resp_ex: dict[str, Any] | str | None = None
    resp_200 = (op.get("responses") or {}).get("200") or {}
    content = resp_200.get("content") or {}
    if "application/json" in content and "example" in content["application/json"]:
        resp_ex = content["application/json"]["example"]
    elif content:
        first_media = next(iter(content.values()))
        resp_ex = first_media.get("example")
    return req_ex, resp_ex


def _flatten_operations(spec: dict[str, Any]) -> list[dict[str, Any]]:
    ops: list[dict[str, Any]] = []
    idx = 0
    for path, path_item in (spec.get("paths") or {}).items():
        for method, op in path_item.items():
            method_up = method.upper()
            req_ex, resp_ex = _extract_example_from_operation(op)
            req_schema = ((op.get("requestBody") or {}).get("content") or {}).get("application/json", {}).get("schema")
            resp_200 = (op.get("responses") or {}).get("200") or {}
            resp_schema = (resp_200.get("content") or {}).get("application/json", {}).get("schema")
            tags = op.get("tags") or ["System"]
            ops.append(
                {
                    "idx": idx,
                    "method": method_up,
                    "path": path,
                    "operationId": op.get("operationId", f"op_{idx}"),
                    "summary": op.get("summary", ""),
                    "description": op.get("description", ""),
                    "tags": tags,
                    "primary_tag": tags[0],
                    "server": op.get("x-server", "workbench"),
                    "source": op.get("x-source", "workbench_server.py"),
                    "parameters": op.get("parameters") or [],
                    "request_schema": req_schema,
                    "request_example": req_ex,
                    "response_schema": resp_schema,
                    "response_example": resp_ex,
                    "status_codes": sorted((op.get("responses") or {}).keys()),
                }
            )
            idx += 1
    return ops


def _render_endpoint_card(op: dict[str, Any]) -> str:
    idx = op["idx"]
    method = op["method"]
    method_cls = "api-meth--get" if method == "GET" else "api-meth--post"
    server = op["server"]
    server_label = "Workbench :8080" if server == "workbench" else "Control Plane :8090"
    server_cls = "api-srv--wb" if server == "workbench" else "api-srv--cp"

    params_html = ""
    if op["parameters"]:
        rows = []
        for p in op["parameters"]:
            pname = str(p.get("name", ""))
            pin = str(p.get("in", "query"))
            preq = "required" if p.get("required") else "optional"
            pex = p.get("example", "")
            pdesc = str(p.get("description", ""))
            rows.append(
                f'<div class="api-param-row">'
                f'  <div class="api-param-meta">'
                f'    <code>{_esc(pname)}</code>'
                f'    <span class="api-pill">{_esc(pin)}</span>'
                f'    <span class="api-pill">{_esc(preq)}</span>'
                f'  </div>'
                f'  <div class="api-param-desc">{_esc(pdesc)}</div>'
                f'  <input class="api-input api-param-input" type="text" '
                f'    data-op-idx="{idx}" data-param-name="{_esc(pname)}" data-param-in="{_esc(pin)}" '
                f'    value="{_esc(pex)}" aria-label="{_esc(pname)} ({_esc(pin)} parameter)">'
                f"</div>"
            )
        params_html = (
            '<div class="api-section">'
            '  <div class="api-section__lbl">Parameters</div>'
            f'  <div class="api-params">{"".join(rows)}</div>'
            "</div>"
        )

    req_html = ""
    if method == "POST":
        pretty_req = json.dumps(op["request_example"] if op["request_example"] is not None else {}, indent=2)
        schema_str = json.dumps(op["request_schema"] or {"type": "object"}, indent=2)
        req_html = (
            '<div class="api-section">'
            '  <div class="api-section__lbl">Request Body (application/json)</div>'
            f'  <textarea class="api-textarea" data-body-idx="{idx}" rows="5" spellcheck="false" '
            f'    aria-label="JSON request payload for {_esc(op["path"])}">{_esc(pretty_req)}</textarea>'
            '  <details class="api-schema-det">'
            '    <summary>Inspect Request JSON Schema</summary>'
            f'    <pre class="api-pre"><code>{_esc(schema_str)}</code></pre>'
            "  </details>"
            "</div>"
        )

    resp_schema_str = json.dumps(op["response_schema"] or {"type": "object"}, indent=2)
    resp_ex_str = (
        json.dumps(op["response_example"], indent=2)
        if isinstance(op["response_example"], (dict, list))
        else str(op["response_example"] or "")
    )
    codes_html = "".join(f'<span class="api-pill">{_esc(c)}</span>' for c in op["status_codes"])

    search_blob = f"{method} {op['path']} {op['summary']} {op['description']} {' '.join(op['tags'])} {server}".lower()
    return (
        f'<details class="api-card" data-idx="{idx}" data-method="{_esc(method)}" '
        f'data-server="{_esc(server)}" data-tag="{_esc(op["primary_tag"])}" data-search="{_esc(search_blob)}">\n'
        f'  <summary class="api-card__sum">\n'
        f'    <span class="api-meth {method_cls}">{_esc(method)}</span>\n'
        f'    <code class="api-path">{_esc(op["path"])}</code>\n'
        f'    <span class="api-summary">{_esc(op["summary"])}</span>\n'
        f'    <span class="api-badges">\n'
        f'      <span class="api-srv {server_cls}">{_esc(server_label)}</span>\n'
        f'      <span class="api-tag">{_esc(op["primary_tag"])}</span>\n'
        f'    </span>\n'
        f'  </summary>\n'
        f'  <div class="api-card__body">\n'
        f'    <p class="api-desc">{_esc(op["description"])}</p>\n'
        f'    <div class="api-meta-line">'
        f'      <span>Operation ID: <code>{_esc(op["operationId"])}</code></span>'
        f'      <span>Source: <code>{_esc(op["source"])}</code></span>'
        f'      <span>Status codes: {codes_html}</span>'
        f'    </div>\n'
        f'    {params_html}\n'
        f'    {req_html}\n'
        f'    <div class="api-actions">\n'
        f'      <button type="button" class="api-btn api-btn--primary" data-try-idx="{idx}">Try It</button>\n'
        f'      <button type="button" class="api-btn" data-curl-idx="{idx}">Copy cURL</button>\n'
        f'      <span class="api-action-msg" data-msg-idx="{idx}" aria-live="polite"></span>\n'
        f'    </div>\n'
        f'    <div class="api-response" data-resp-box="{idx}" hidden>\n'
        f'      <div class="api-response__bar">\n'
        f'        <span class="api-response__status" data-resp-status="{idx}">200 OK</span>\n'
        f'        <span class="api-response__mode" data-resp-mode="{idx}">STATIC PREVIEW</span>\n'
        f'      </div>\n'
        f'      <pre class="api-pre"><code data-resp-out="{idx}">{_esc(resp_ex_str)}</code></pre>\n'
        f'    </div>\n'
        f'    <details class="api-schema-det">\n'
        f'      <summary>Inspect 200 Response Schema &amp; Deterministic Sample</summary>\n'
        f'      <div class="api-schema-grid">\n'
        f'        <div><div class="api-section__lbl">200 JSON Schema</div><pre class="api-pre"><code>{_esc(resp_schema_str)}</code></pre></div>\n'
        f'        <div><div class="api-section__lbl">Deterministic Sample</div><pre class="api-pre"><code>{_esc(resp_ex_str)}</code></pre></div>\n'
        f'      </div>\n'
        f'    </details>\n'
        f'  </div>\n'
        f'</details>'
    )


def build_api_docs_html(
    page_shell: Callable[..., str],
    *,
    spec: dict[str, Any] | None = None,
    root: Path | None = None,
) -> str:
    """Render ``site/api-docs.html`` with zero CDN assets and zero banned clichés."""
    spec_data = spec if spec is not None else build_openapi_spec(root=root)
    ops = _flatten_operations(spec_data)
    metrics = load_passport_metrics(root=root)
    snippets = build_embed_snippets(repo=metrics["repository"])

    wb_count = sum(1 for o in ops if o["server"] == "workbench")
    cp_count = sum(1 for o in ops if o["server"] == "control_plane")
    get_count = sum(1 for o in ops if o["method"] == "GET")
    post_count = sum(1 for o in ops if o["method"] == "POST")

    tags = sorted({o["primary_tag"] for o in ops})
    tag_options = "".join(f'<option value="{_esc(t)}">{_esc(t)}</option>' for t in tags)
    cards_html = "\n".join(_render_endpoint_card(o) for o in ops)

    js_ops = [
        {
            "idx": o["idx"],
            "method": o["method"],
            "path": o["path"],
            "server": o["server"],
            "request_example": o["request_example"],
            "response_example": o["response_example"],
        }
        for o in ops
    ]

    extra_style = """
    *, *::before, *::after { box-sizing: border-box; }
    .api-wrap { max-width: 1120px; margin: 0 auto; padding: 28px 18px 64px; min-width: 0; }
    .api-hero { background: var(--paper); border: 1px solid var(--line); border-top: 4px solid var(--rust); border-radius: var(--radius-research, 6px); padding: 24px; margin-bottom: 24px; }
    .api-kicker { font: 600 12px/1.2 var(--font-label); text-transform: uppercase; letter-spacing: 0.08em; color: var(--rust); margin-bottom: 8px; }
    .api-title { font: 700 clamp(24px, 3.6vw, 34px)/1.15 var(--font-display); color: var(--ink); margin: 0 0 10px; }
    .api-lead { font: 400 16px/1.55 var(--font-body); color: var(--muted); max-width: 72ch; margin: 0 0 18px; }
    .api-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; margin-bottom: 18px; }
    .api-kpi { background: var(--sand); border: 1px solid var(--line); border-radius: 6px; padding: 12px 14px; min-width: 0; }
    .api-kpi__lbl { font: 600 11px/1.2 var(--font-label); text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }
    .api-kpi__val { font: 700 22px/1.2 var(--font-display); color: var(--ink); margin-top: 4px; }
    .api-hero-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
    .api-mode-pill { display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border-radius: 999px; font: 600 12px/1.2 var(--font-label); letter-spacing: 0.05em; background: var(--peach-soft); color: var(--ink); border: 1px solid var(--line-strong); }
    .api-mode-pill.is-live { background: var(--rust); color: var(--on-rust); border-color: var(--rust); }

    .api-controls { background: var(--paper); border: 1px solid var(--line); border-radius: 6px; padding: 16px; margin-bottom: 18px; display: flex; flex-direction: column; gap: 12px; }
    .api-controls__row { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
    .api-search { flex: 1 1 220px; min-width: 0; padding: 9px 12px; border: 1px solid var(--control-border, var(--line-strong)); border-radius: 6px; background: var(--page); color: var(--ink); font: 400 14px/1.3 var(--font-body); }
    .api-select { flex: 0 1 230px; min-width: 0; padding: 9px 10px; border: 1px solid var(--control-border, var(--line-strong)); border-radius: 6px; background: var(--page); color: var(--ink); font: 500 13px/1.3 var(--font-label); }
    .api-pill-group { display: flex; flex-wrap: wrap; gap: 6px; }
    .api-filter-btn { padding: 6px 12px; border-radius: 999px; border: 1px solid var(--line-strong); background: var(--sand); color: var(--ink); font: 600 12px/1.2 var(--font-label); letter-spacing: 0.04em; cursor: pointer; }
    .api-filter-btn.is-on { background: var(--rust); color: var(--on-rust); border-color: var(--rust); }
    .api-count-line { font: 500 13px/1.3 var(--font-label); color: var(--muted); }

    .api-list { display: flex; flex-direction: column; gap: 10px; margin-bottom: 40px; }
    .api-card { background: var(--paper); border: 1px solid var(--line); border-radius: 6px; overflow: hidden; min-width: 0; }
    .api-card[open] { border-color: var(--line-strong); }
    .api-card__sum { list-style: none; cursor: pointer; padding: 12px 14px; display: flex; flex-wrap: wrap; align-items: center; gap: 10px; min-width: 0; }
    .api-card__sum::-webkit-details-marker { display: none; }
    .api-card__sum:hover { background: var(--sand); }
    .api-meth { display: inline-block; min-width: 52px; text-align: center; padding: 3px 8px; border-radius: 4px; font: 700 11px/1.2 ui-monospace, Menlo, Consolas, monospace; letter-spacing: 0.05em; }
    .api-meth--get { background: var(--peach-soft); color: var(--ink); border: 1px solid var(--line-strong); }
    .api-meth--post { background: var(--rust); color: var(--on-rust); border: 1px solid var(--rust); }
    .api-path { font: 600 13.5px/1.3 ui-monospace, Menlo, Consolas, monospace; color: var(--ink); overflow-wrap: anywhere; word-break: break-word; }
    .api-summary { flex: 1 1 200px; min-width: 0; font: 400 14px/1.35 var(--font-body); color: var(--muted); }
    .api-badges { display: flex; flex-wrap: wrap; gap: 6px; margin-left: auto; }
    .api-srv, .api-tag, .api-pill { display: inline-block; padding: 2px 8px; border-radius: 999px; font: 600 11px/1.3 var(--font-label); letter-spacing: 0.03em; border: 1px solid var(--line); background: var(--sand); color: var(--ink); }
    .api-srv--cp { border-color: var(--rust); color: var(--rust); background: var(--paper); }

    .api-card__body { border-top: 1px solid var(--line); padding: 16px; display: flex; flex-direction: column; gap: 14px; min-width: 0; }
    .api-desc { margin: 0; font: 400 14.5px/1.5 var(--font-body); color: var(--ink); }
    .api-meta-line { display: flex; flex-wrap: wrap; gap: 12px; font: 500 12.5px/1.4 var(--font-label); color: var(--muted); }
    .api-meta-line code { font-family: ui-monospace, Menlo, Consolas, monospace; color: var(--ink); }
    .api-section { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
    .api-section__lbl { font: 600 12px/1.2 var(--font-label); text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }
    .api-params { display: flex; flex-direction: column; gap: 8px; }
    .api-param-row { background: var(--sand); border: 1px solid var(--line); border-radius: 6px; padding: 10px; display: flex; flex-direction: column; gap: 6px; }
    .api-param-meta { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
    .api-param-desc { font: 400 13px/1.4 var(--font-body); color: var(--muted); }
    .api-input, .api-textarea { width: 100%; max-width: 100%; padding: 8px 10px; border: 1px solid var(--control-border, var(--line-strong)); border-radius: 6px; background: var(--page); color: var(--ink); font: 400 12.5px/1.45 ui-monospace, Menlo, Consolas, monospace; }
    .api-textarea { resize: vertical; }
    .api-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
    .api-btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; padding: 8px 14px; border-radius: 6px; border: 1px solid var(--line-strong); background: var(--sand); color: var(--ink); font: 600 13px/1.2 var(--font-label); letter-spacing: 0.04em; cursor: pointer; text-decoration: none; }
    .api-btn:hover { border-color: var(--rust); }
    .api-btn--primary { background: var(--rust); color: var(--on-rust); border-color: var(--rust); }
    .api-btn--primary:hover { background: var(--rust-dark); border-color: var(--rust-dark); }
    .api-action-msg { font: 500 12.5px/1.3 var(--font-label); color: var(--rust); }

    .api-response { border: 1px solid var(--line-strong); border-radius: 6px; overflow: hidden; background: var(--page); }
    .api-response__bar { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; padding: 8px 12px; background: var(--sand); border-bottom: 1px solid var(--line); font: 600 12px/1.2 var(--font-label); }
    .api-response__status { color: var(--ink); font-family: ui-monospace, Menlo, Consolas, monospace; }
    .api-response__mode { color: var(--rust); letter-spacing: 0.05em; }

    .api-schema-det { border: 1px solid var(--line); border-radius: 6px; padding: 8px 12px; background: var(--page); }
    .api-schema-det summary { cursor: pointer; font: 600 12.5px/1.3 var(--font-label); color: var(--ink); }
    .api-schema-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; margin-top: 10px; min-width: 0; }
    .api-pre { margin: 6px 0 0; padding: 10px 12px; background: var(--sand); border: 1px solid var(--line); border-radius: 6px; overflow-x: auto; max-width: 100%; font: 400 12px/1.45 ui-monospace, Menlo, Consolas, monospace; color: var(--ink); }
    .api-pre code { white-space: pre; }

    .cards-sec { background: var(--paper); border: 1px solid var(--line); border-radius: 6px; padding: 24px; }
    .cards-sec__title { font: 700 24px/1.2 var(--font-display); color: var(--ink); margin: 0 0 8px; }
    .cards-sec__lead { font: 400 15px/1.5 var(--font-body); color: var(--muted); margin: 0 0 20px; max-width: 70ch; }
    .cards-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 16px; margin-bottom: 20px; }
    .card-box { background: var(--sand); border: 1px solid var(--line); border-radius: 6px; padding: 14px; display: flex; flex-direction: column; gap: 10px; min-width: 0; }
    .card-box__head { display: flex; justify-content: space-between; align-items: center; gap: 8px; font: 600 12.5px/1.2 var(--font-label); color: var(--ink); }
    .card-box img { display: block; width: 100%; max-width: 100%; height: auto; border-radius: 6px; }
    .snippets-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; }
    .snip-box { background: var(--page); border: 1px solid var(--line); border-radius: 6px; padding: 12px; display: flex; flex-direction: column; gap: 8px; min-width: 0; }
    .snip-box__top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
    .snip-box__lbl { font: 600 12px/1.2 var(--font-label); text-transform: uppercase; letter-spacing: 0.05em; color: var(--ink); }
    .snip-code { margin: 0; padding: 8px 10px; background: var(--sand); border: 1px solid var(--line); border-radius: 4px; overflow-x: auto; max-width: 100%; font: 400 11.5px/1.4 ui-monospace, Menlo, Consolas, monospace; color: var(--ink); }

    @media (max-width: 640px) {
      .api-wrap { padding: 16px 12px 48px; }
      .api-hero, .cards-sec { padding: 16px; }
      .api-badges { margin-left: 0; }
    }
    """

    body = f"""
<main class="api-wrap">
  <section class="api-hero">
    <div class="api-kicker">OpenAPI 3.1.0 · Zero-CDN Interactive Explorer &amp; Embeddable Proof Cards</div>
    <h1 class="api-title">API Explorer &amp; Profile Cards</h1>
    <p class="api-lead">
      Every live HTTP route across <code>src/ai_jobs/workbench_server.py</code> (port 8080) and
      <code>control_plane/server.py</code> (port 8090), auto-discovered from source and documented in
      OpenAPI 3.1.0. Execute live requests against your local Python workbench or preview deterministic
      sample responses on static GitHub Pages with zero 404s.
    </p>
    <div class="api-kpis">
      <div class="api-kpi"><div class="api-kpi__lbl">OpenAPI Version</div><div class="api-kpi__val">{_esc(spec_data.get("openapi", "3.1.0"))}</div></div>
      <div class="api-kpi"><div class="api-kpi__lbl">Total Operations</div><div class="api-kpi__val">{len(ops)}</div></div>
      <div class="api-kpi"><div class="api-kpi__lbl">Workbench (:8080)</div><div class="api-kpi__val">{wb_count}</div></div>
      <div class="api-kpi"><div class="api-kpi__lbl">Control Plane (:8090)</div><div class="api-kpi__val">{cp_count}</div></div>
      <div class="api-kpi"><div class="api-kpi__lbl">GET / POST Split</div><div class="api-kpi__val">{get_count} / {post_count}</div></div>
    </div>
    <div class="api-hero-bar">
      <span id="api-mode-pill" class="api-mode-pill">STATIC PREVIEW MODE</span>
      <a class="api-btn api-btn--primary" href="assets/openapi.json" download="openapi.json">Download openapi.json</a>
      <button type="button" class="api-btn" id="api-copy-spec-url">Copy Spec Path</button>
      <a class="api-btn" href="#profile-cards">Jump to Profile Cards</a>
      <span id="api-hero-msg" class="api-action-msg" aria-live="polite"></span>
    </div>
  </section>

  <section class="api-controls" aria-label="Filter API endpoints">
    <div class="api-controls__row">
      <input id="api-search" class="api-search" type="search" placeholder="Filter by path, summary, tag, or operation..." aria-label="Search endpoints">
      <select id="api-tag-select" class="api-select" aria-label="Filter by domain tag">
        <option value="ALL">All Domain Tags ({len(tags)})</option>
        {tag_options}
      </select>
    </div>
    <div class="api-controls__row">
      <div class="api-pill-group" role="group" aria-label="Filter by HTTP method">
        <button type="button" class="api-filter-btn is-on" data-filter-method="ALL">All Methods</button>
        <button type="button" class="api-filter-btn" data-filter-method="GET">GET ({get_count})</button>
        <button type="button" class="api-filter-btn" data-filter-method="POST">POST ({post_count})</button>
      </div>
      <div class="api-pill-group" role="group" aria-label="Filter by server">
        <button type="button" class="api-filter-btn is-on" data-filter-server="ALL">All Servers</button>
        <button type="button" class="api-filter-btn" data-filter-server="workbench">Workbench :8080</button>
        <button type="button" class="api-filter-btn" data-filter-server="control_plane">Control Plane :8090</button>
      </div>
      <span id="api-visible-count" class="api-count-line">Showing {len(ops)} of {len(ops)} endpoints</span>
    </div>
  </section>

  <section id="api-list" class="api-list" aria-label="API endpoints">
    {cards_html}
  </section>

  <section id="profile-cards" class="cards-sec" aria-label="Embeddable SVG Profile Cards">
    <div class="api-kicker">GitHub README &amp; LinkedIn · Live PROOF_PASSPORT.json Metrics</div>
    <h2 class="cards-sec__title">Embeddable SVG Profile Cards</h2>
    <p class="cards-sec__lead">
      Standalone light and dark SVG proof cards styled with the exact <code>site/kit/tokens.css</code>
      palette and populated directly from <code>PROOF_PASSPORT.json</code> (Merkle root
      <code>{_esc(metrics["merkle_root"][:16])}</code>). Zero external fonts or CDN dependencies.
    </p>

    <div class="cards-grid">
      <div class="card-box">
        <div class="card-box__head">
          <span>Light Card (research-light)</span>
          <a class="api-btn" href="assets/profile-card-light.svg" download="profile-card-light.svg">Download SVG</a>
        </div>
        <img src="assets/profile-card-light.svg" alt="Light theme verified AI Engineering Portfolio proof card" width="720" height="244">
      </div>
      <div class="card-box">
        <div class="card-box__head">
          <span>Dark Card (research-dark)</span>
          <a class="api-btn" href="assets/profile-card-dark.svg" download="profile-card-dark.svg">Download SVG</a>
        </div>
        <img src="assets/profile-card-dark.svg" alt="Dark theme verified AI Engineering Portfolio proof card" width="720" height="244">
      </div>
    </div>

    <div class="snippets-grid">
      <div class="snip-box">
        <div class="snip-box__top">
          <span class="snip-box__lbl">GitHub README (Auto Light/Dark)</span>
          <button type="button" class="api-btn" data-copy-snip="snip-auto">Copy</button>
        </div>
        <pre class="snip-code"><code id="snip-auto">{_esc(snippets["github_readme_auto"])}</code></pre>
      </div>
      <div class="snip-box">
        <div class="snip-box__top">
          <span class="snip-box__lbl">Markdown (Light)</span>
          <button type="button" class="api-btn" data-copy-snip="snip-md-light">Copy</button>
        </div>
        <pre class="snip-code"><code id="snip-md-light">{_esc(snippets["markdown_light"])}</code></pre>
      </div>
      <div class="snip-box">
        <div class="snip-box__top">
          <span class="snip-box__lbl">Markdown (Dark)</span>
          <button type="button" class="api-btn" data-copy-snip="snip-md-dark">Copy</button>
        </div>
        <pre class="snip-code"><code id="snip-md-dark">{_esc(snippets["markdown_dark"])}</code></pre>
      </div>
      <div class="snip-box">
        <div class="snip-box__top">
          <span class="snip-box__lbl">HTML Embed</span>
          <button type="button" class="api-btn" data-copy-snip="snip-html">Copy</button>
        </div>
        <pre class="snip-code"><code id="snip-html">{_esc(snippets["html_light"])}</code></pre>
      </div>
    </div>
  </section>
</main>

<script>
(function() {{
  const OPS = {_safe_json_for_script(js_ops)};
  let liveMode = false;
  let activeMethod = "ALL";
  let activeServer = "ALL";
  let activeTag = "ALL";
  let queryText = "";

  const modePill = document.getElementById("api-mode-pill");
  const searchEl = document.getElementById("api-search");
  const tagEl = document.getElementById("api-tag-select");
  const countEl = document.getElementById("api-visible-count");
  const cards = Array.from(document.querySelectorAll(".api-card"));

  fetch("runtime-mode.json", {{ cache: "no-store" }})
    .then(function(r) {{ return r.ok ? r.json() : null; }})
    .then(function(data) {{
      if (data && data.mode === "live_python_backend") {{
        liveMode = true;
        if (modePill) {{
          modePill.textContent = "LIVE PYTHON BACKEND (:8080)";
          modePill.classList.add("is-live");
        }}
      }}
    }})
    .catch(function() {{ /* Static fallback stays active with zero errors */ }});

  function applyFilters() {{
    let visible = 0;
    cards.forEach(function(card) {{
      const m = card.getAttribute("data-method") || "";
      const s = card.getAttribute("data-server") || "";
      const t = card.getAttribute("data-tag") || "";
      const hay = card.getAttribute("data-search") || "";
      const okMethod = activeMethod === "ALL" || m === activeMethod;
      const okServer = activeServer === "ALL" || s === activeServer;
      const okTag = activeTag === "ALL" || t === activeTag;
      const okSearch = !queryText || hay.indexOf(queryText) !== -1;
      const show = okMethod && okServer && okTag && okSearch;
      card.hidden = !show;
      if (show) visible += 1;
    }});
    if (countEl) {{
      countEl.textContent = "Showing " + visible + " of " + cards.length + " endpoints";
    }}
  }}

  if (searchEl) {{
    searchEl.addEventListener("input", function() {{
      queryText = searchEl.value.trim().toLowerCase();
      applyFilters();
    }});
  }}
  if (tagEl) {{
    tagEl.addEventListener("change", function() {{
      activeTag = tagEl.value || "ALL";
      applyFilters();
    }});
  }}
  document.querySelectorAll("[data-filter-method]").forEach(function(btn) {{
    btn.addEventListener("click", function() {{
      activeMethod = btn.getAttribute("data-filter-method") || "ALL";
      document.querySelectorAll("[data-filter-method]").forEach(function(b) {{
        b.classList.toggle("is-on", b === btn);
      }});
      applyFilters();
    }});
  }});
  document.querySelectorAll("[data-filter-server]").forEach(function(btn) {{
    btn.addEventListener("click", function() {{
      activeServer = btn.getAttribute("data-filter-server") || "ALL";
      document.querySelectorAll("[data-filter-server]").forEach(function(b) {{
        b.classList.toggle("is-on", b === btn);
      }});
      applyFilters();
    }});
  }});

  function resolveUrlAndHeaders(op) {{
    let urlPath = op.path;
    const qs = [];
    const headers = {{}};
    const inputs = document.querySelectorAll('[data-op-idx="' + op.idx + '"]');
    inputs.forEach(function(inp) {{
      const name = inp.getAttribute("data-param-name");
      const loc = inp.getAttribute("data-param-in");
      const val = (inp.value || "").trim();
      if (!val) return;
      if (loc === "path") {{
        urlPath = urlPath.replace("{{" + name + "}}", encodeURIComponent(val));
      }} else if (loc === "query") {{
        qs.push(encodeURIComponent(name) + "=" + encodeURIComponent(val));
      }} else if (loc === "header") {{
        headers[name] = val;
      }}
    }});
    if (qs.length) urlPath += "?" + qs.join("&");
    return {{ urlPath: urlPath, headers: headers }};
  }}

  function copyText(text, msgEl) {{
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(text).then(function() {{
        if (msgEl) msgEl.textContent = "Copied to clipboard";
      }}).catch(function() {{
        if (msgEl) msgEl.textContent = "Copy ready";
      }});
    }} else if (msgEl) {{
      msgEl.textContent = "Clipboard unavailable in this browser";
    }}
  }}

  const copySpecBtn = document.getElementById("api-copy-spec-url");
  if (copySpecBtn) {{
    copySpecBtn.addEventListener("click", function() {{
      copyText("assets/openapi.json", document.getElementById("api-hero-msg"));
    }});
  }}

  document.querySelectorAll("[data-copy-snip]").forEach(function(btn) {{
    btn.addEventListener("click", function() {{
      const targetId = btn.getAttribute("data-copy-snip");
      const codeEl = targetId ? document.getElementById(targetId) : null;
      if (!codeEl) return;
      const orig = btn.textContent;
      copyText(codeEl.textContent || "", null);
      btn.textContent = "Copied";
      setTimeout(function() {{ btn.textContent = orig; }}, 1500);
    }});
  }});

  function shQuote(s) {{
    return String(s).replace(/'/g, "'\\\\''");
  }}

  document.querySelectorAll("[data-curl-idx]").forEach(function(btn) {{
    btn.addEventListener("click", function() {{
      const idx = parseInt(btn.getAttribute("data-curl-idx") || "0", 10);
      const op = OPS[idx];
      if (!op) return;
      const resolved = resolveUrlAndHeaders(op);
      const base = op.server === "control_plane" ? "http://127.0.0.1:8090" : "http://127.0.0.1:8080";
      let cmd = "curl -sS -X " + op.method + " '" + shQuote(base + resolved.urlPath) + "'";
      Object.keys(resolved.headers).forEach(function(hk) {{
        const safeHk = shQuote(hk);
        const safeHv = shQuote(resolved.headers[hk]);
        cmd += " -H '" + safeHk + ": " + safeHv + "'";
      }});
      if (op.method === "POST") {{
        const ta = document.querySelector('[data-body-idx="' + idx + '"]');
        const payload = ta ? ta.value.trim() : "{{}}";
        cmd += " -H 'Content-Type: application/json' -d '" + shQuote(payload) + "'";
      }}
      copyText(cmd, document.querySelector('[data-msg-idx="' + idx + '"]'));
    }});
  }});

  document.querySelectorAll("[data-try-idx]").forEach(function(btn) {{
    btn.addEventListener("click", async function() {{
      const idx = parseInt(btn.getAttribute("data-try-idx") || "0", 10);
      const op = OPS[idx];
      if (!op) return;
      const box = document.querySelector('[data-resp-box="' + idx + '"]');
      const statusEl = document.querySelector('[data-resp-status="' + idx + '"]');
      const modeEl = document.querySelector('[data-resp-mode="' + idx + '"]');
      const outEl = document.querySelector('[data-resp-out="' + idx + '"]');
      const msgEl = document.querySelector('[data-msg-idx="' + idx + '"]');
      if (box) box.hidden = false;
      if (msgEl) msgEl.textContent = "";

      let bodyText = null;
      if (op.method === "POST") {{
        const ta = document.querySelector('[data-body-idx="' + idx + '"]');
        bodyText = ta ? ta.value.trim() : "{{}}";
        try {{
          JSON.parse(bodyText || "{{}}");
        }} catch (err) {{
          if (statusEl) statusEl.textContent = "400 CLIENT VALIDATION";
          if (modeEl) modeEl.textContent = "INVALID JSON";
          if (outEl) outEl.textContent = JSON.stringify({{ error: "invalid_json", detail: String(err) }}, null, 2);
          return;
        }}
      }}

      if (liveMode && op.server === "workbench") {{
        const resolved = resolveUrlAndHeaders(op);
        const fetchOpts = {{ method: op.method, headers: Object.assign({{}}, resolved.headers) }};
        if (op.method === "POST") {{
          fetchOpts.headers["Content-Type"] = "application/json";
          fetchOpts.body = bodyText || "{{}}";
        }}
        const t0 = performance.now();
        try {{
          const resp = await fetch(resolved.urlPath, fetchOpts);
          const ms = Math.round(performance.now() - t0);
          const raw = await resp.text();
          let formatted = raw;
          try {{ formatted = JSON.stringify(JSON.parse(raw), null, 2); }} catch (_) {{}}
          if (statusEl) statusEl.textContent = resp.status + " " + resp.statusText + " (" + ms + " ms)";
          if (modeEl) modeEl.textContent = "LIVE PYTHON BACKEND";
          if (outEl) outEl.textContent = formatted;
          return;
        }} catch (err) {{
          if (msgEl) msgEl.textContent = "Live request failed; showing deterministic sample.";
        }}
      }}

      const sample = op.response_example;
      const sampleText = typeof sample === "string" ? sample : JSON.stringify(sample || {{ status: "ok" }}, null, 2);
      if (statusEl) statusEl.textContent = "200 OK (deterministic sample)";
      if (modeEl) {{
        modeEl.textContent = op.server === "control_plane"
          ? "CONTROL PLANE (:8090) SAMPLE PREVIEW"
          : "STATIC PREVIEW (ZERO 404)";
      }}
      if (outEl) outEl.textContent = sampleText;
    }});
  }});
}})();
</script>
"""
    return page_shell("API Explorer & Profile Cards", "api-docs", body, extra_style=extra_style)


def main() -> int:
    from scripts.build_site import page_shell

    summary = write_openapi_and_cards(root=REPO_ROOT)
    spec = build_openapi_spec(root=REPO_ROOT)
    html_out = build_api_docs_html(page_shell, spec=spec, root=REPO_ROOT)
    out_path = REPO_ROOT / "site/api-docs.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_out, encoding="utf-8")
    print(
        f"Generated {out_path} ({len(html_out.encode('utf-8'))} B), "
        f"openapi.json ({summary['operation_count']} operations), "
        f"and light/dark SVG profile cards."
    )
    return 0 if summary["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
