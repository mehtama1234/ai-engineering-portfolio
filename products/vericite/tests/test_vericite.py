"""Unit and integration tests for products/vericite."""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

PRODUCT_ROOT = Path(__file__).resolve().parents[1]
PRODUCT_SRC = PRODUCT_ROOT / "src"
if str(PRODUCT_SRC) not in sys.path:
    sys.path.insert(0, str(PRODUCT_SRC))

from vericite import (  # noqa: E402
    ProductEngine,
    VeriCiteEngine,
    WRAPPED_PACKAGES,
    create_server,
    run_benchmark,
    run_demo,
)

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)

REQUIRED_CSS_TOKENS = (
    "--page",
    "--paper",
    "--sand",
    "--ink",
    "--muted",
    "--rust",
    "--line",
    "--line-strong",
    "--peach-soft",
    "--espresso",
    "--on-espresso",
)


def test_exports_and_scenarios() -> None:
    assert ProductEngine is VeriCiteEngine
    assert WRAPPED_PACKAGES == (
        "hybrid-rag-eval",
        "chunk-provenance",
        "citation-verifier",
        "context-budgeter",
        "lineage-guard",
    )
    engine = VeriCiteEngine()
    scenarios = engine.list_scenarios()
    ids = {s["scenario_id"] for s in scenarios}
    assert len(scenarios) >= 3
    assert {"tenant_grounded_pass", "budget_tight_warn", "stale_contradicted_block"} <= ids


def test_all_five_packages_exercised_across_scenarios() -> None:
    engine = VeriCiteEngine()

    res_pass = engine.run_demo("tenant_grounded_pass")
    assert res_pass["product"] == "vericite"
    assert res_pass["status"] == "ok"
    assert res_pass["decision"] == "pass"
    assert set(res_pass["wrapped_packages"]) == set(WRAPPED_PACKAGES)

    stages = res_pass["stages"]
    assert set(stages.keys()) == {
        "chunk_provenance",
        "hybrid_rag_eval",
        "context_budgeter",
        "citation_verifier",
        "lineage_guard",
    }
    assert stages["chunk_provenance"]["active_chunk_count"] >= 4
    assert stages["chunk_provenance"]["sample_proof_verified"] is True
    assert stages["chunk_provenance"]["all_lineages_valid"] is True
    assert len(stages["chunk_provenance"]["corpus_root"]) == 64

    assert stages["hybrid_rag_eval"]["mean_ndcg_at_10"] > 0.7
    assert stages["hybrid_rag_eval"]["mean_mrr"] > 0.0
    assert len(stages["hybrid_rag_eval"]["top_hits"]) >= 3

    assert stages["context_budgeter"]["used_tokens"] > 0
    assert stages["context_budgeter"]["evicted_count"] == 0
    assert stages["context_budgeter"]["dropped_count"] == 0

    assert stages["citation_verifier"]["grounded_ratio"] >= 0.9
    assert stages["citation_verifier"]["contradicted_count"] == 0

    assert stages["lineage_guard"]["allowed"] is True
    assert stages["lineage_guard"]["violation_count"] == 0

    res_warn = engine.run_demo("budget_tight_warn")
    assert res_warn["decision"] == "warn"
    assert (
        res_warn["stages"]["context_budgeter"]["evicted_count"] > 0
        or res_warn["stages"]["context_budgeter"]["dropped_count"] > 0
        or res_warn["stages"]["context_budgeter"]["truncated_count"] > 0
    )

    res_block = engine.run_demo("stale_contradicted_block")
    assert res_block["decision"] == "block"
    assert res_block["stages"]["lineage_guard"]["allowed"] is False
    assert (
        res_block["stages"]["citation_verifier"]["contradiction_finding_count"] > 0
        or res_block["stages"]["citation_verifier"]["contradicted_count"] > 0
    )


def test_input_sensitivity_flows_into_real_packages() -> None:
    engine = VeriCiteEngine()
    base = engine.run_workflow({"scenario_id": "tenant_grounded_pass"})

    # 1. Tenant ID changes Merkle corpus root & lineage slice ID
    alt_tenant = engine.run_workflow(
        {"scenario_id": "tenant_grounded_pass", "tenant_id": "globex-sec"}
    )
    assert alt_tenant["tenant_id"] == "globex-sec"
    assert (
        alt_tenant["stages"]["chunk_provenance"]["corpus_root"]
        != base["stages"]["chunk_provenance"]["corpus_root"]
    )
    assert "globex-sec" in alt_tenant["stages"]["lineage_guard"]["slice_id"]

    # 2. Tightening window_limit triggers real eviction/dropping in context-budgeter
    tight = engine.run_workflow(
        {"scenario_id": "tenant_grounded_pass", "window_limit": 220, "reserve_output": 80}
    )
    assert tight["stages"]["context_budgeter"]["window_limit"] == 220
    assert (
        tight["stages"]["context_budgeter"]["evicted_count"] > 0
        or tight["stages"]["context_budgeter"]["dropped_count"] > 0
    )

    # 3. Changing rrf_k changes RRF scores in hybrid-rag-eval
    alt_rrf = engine.run_workflow({"scenario_id": "tenant_grounded_pass", "rrf_k": 5})
    assert (
        alt_rrf["stages"]["hybrid_rag_eval"]["top_hits"][0]["score"]
        != base["stages"]["hybrid_rag_eval"]["top_hits"][0]["score"]
    )

    # 4. Tightening max_age_hours blocks lineage-guard
    strict_age = engine.run_workflow(
        {"scenario_id": "tenant_grounded_pass", "max_age_hours": 0.5}
    )
    assert strict_age["stages"]["lineage_guard"]["allowed"] is False
    assert strict_age["decision"] == "block"

    # 5. Contradicted candidate_answer triggers citation-verifier contradiction & block
    contradicted = engine.run_workflow(
        {
            "scenario_id": "tenant_grounded_pass",
            "candidate_answer": "Production KMS access keys rotate automatically every 365 days [S2].",
        }
    )
    assert contradicted["stages"]["citation_verifier"]["contradiction_finding_count"] > 0
    assert contradicted["decision"] == "block"


def test_benchmark_runs_all_five_packages() -> None:
    bench = run_benchmark()
    assert bench["product"] == "vericite"
    assert bench["status"] == "ok"
    assert bench["elapsed_ms"] >= 0.0
    assert isinstance(bench["packages_benchmarked"], int)
    assert bench["packages_benchmarked"] == 5
    assert set(bench["results"].keys()) == set(WRAPPED_PACKAGES)
    for slug in WRAPPED_PACKAGES:
        assert slug in bench["results"]
        assert bench["results"][slug]["elapsed_ms"] >= 0.0


def test_cli_demo_bench_and_export_report(tmp_path: Path) -> None:
    env = {"PYTHONPATH": str(PRODUCT_SRC)}
    demo_proc = subprocess.run(
        [sys.executable, "-m", "vericite.cli", "--demo"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    demo_data = json.loads(demo_proc.stdout)
    assert demo_data["product"] == "vericite"
    assert demo_data["decision"] == "pass"

    bench_proc = subprocess.run(
        [sys.executable, "-m", "vericite.cli", "--bench"],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    bench_data = json.loads(bench_proc.stdout)
    assert bench_data["product"] == "vericite"
    assert bench_data["packages_benchmarked"] == 5
    assert set(bench_data["results"].keys()) == set(WRAPPED_PACKAGES)

    report_path = tmp_path / "vericite_report.json"
    export_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "vericite.cli",
            "--scenario",
            "budget_tight_warn",
            "--export-report",
            str(report_path),
        ],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    export_summary = json.loads(export_proc.stdout)
    assert export_summary["decision"] == "warn"
    written = json.loads(report_path.read_text(encoding="utf-8"))
    assert written["scenario_id"] == "budget_tight_warn"
    assert written["decision"] == "warn"


def test_http_server_endpoints_and_html_guardrails() -> None:
    server = create_server(host="127.0.0.1", port=0)
    host, port = server.server_address[:2]
    base_url = f"http://{host}:{port}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        # GET /
        with urlopen(f"{base_url}/", timeout=5) as resp:
            assert resp.status == 200
            assert "text/html" in resp.headers.get("Content-Type", "")
            html = resp.read().decode("utf-8")

        # HTML guardrails: zero external CDN assets, light/dark tokens, zero banned clichés
        assert not re.search(
            r"<(?:link|script|img)\b[^>]+(?:href|src)\s*=\s*['\"]https?://",
            html,
            re.IGNORECASE,
        )
        assert "@media (prefers-color-scheme: dark)" in html
        assert '[data-theme="dark"]' in html
        for token in REQUIRED_CSS_TOKENS:
            assert token in html, f"Missing CSS token {token}"

        readme_text = (PRODUCT_ROOT / "README.md").read_text(encoding="utf-8")
        for cliché in BANNED_CLICHES:
            pattern = re.compile(rf"\b{re.escape(cliché)}\b", re.IGNORECASE)
            assert not pattern.search(html), f"Banned cliché {cliché!r} found in HTML"
            assert not pattern.search(readme_text), f"Banned cliché {cliché!r} found in README"

        # GET /api/health
        with urlopen(f"{base_url}/api/health", timeout=5) as resp:
            assert resp.status == 200
            health = json.loads(resp.read().decode("utf-8"))
        assert health["status"] == "ok"
        assert health["product"] == "vericite"
        assert health["package_count"] == 5

        # GET /api/scenarios
        with urlopen(f"{base_url}/api/scenarios", timeout=5) as resp:
            assert resp.status == 200
            sc_data = json.loads(resp.read().decode("utf-8"))
        assert sc_data["product"] == "vericite"
        assert len(sc_data["scenarios"]) >= 3

        # POST /api/run (valid)
        req = Request(
            f"{base_url}/api/run",
            data=json.dumps({"scenario_id": "stale_contradicted_block"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            run_data = json.loads(resp.read().decode("utf-8"))
        assert run_data["decision"] == "block"

        # POST /api/run (malformed JSON -> 400)
        bad_json_req = Request(
            f"{base_url}/api/run",
            data=b"{not valid json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlopen(bad_json_req, timeout=5)
            raise AssertionError("Expected HTTP 400 for malformed JSON")
        except HTTPError as exc:
            assert exc.code == 400
            err_body = json.loads(exc.read().decode("utf-8"))
            assert "error" in err_body

        # POST /api/run (unknown scenario -> 400)
        bad_sc_req = Request(
            f"{base_url}/api/run",
            data=json.dumps({"scenario_id": "does_not_exist"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlopen(bad_sc_req, timeout=5)
            raise AssertionError("Expected HTTP 400 for unknown scenario")
        except HTTPError as exc:
            assert exc.code == 400
            err_body = json.loads(exc.read().decode("utf-8"))
            assert "error" in err_body

        # GET /api/bench
        with urlopen(f"{base_url}/api/bench", timeout=10) as resp:
            assert resp.status == 200
            bench_data = json.loads(resp.read().decode("utf-8"))
        assert bench_data["product"] == "vericite"
        assert bench_data["packages_benchmarked"] == 5
        assert set(bench_data["results"].keys()) == set(WRAPPED_PACKAGES)

        # POST /api/run (Infinity & NaN -> 400, never crash or bypass)
        for bad_raw in (
            b'{"window_limit": Infinity}',
            b'{"max_age_hours": NaN}',
            b'{"chunk_overlap": -Infinity}',
        ):
            bad_num_req = Request(
                f"{base_url}/api/run",
                data=bad_raw,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                urlopen(bad_num_req, timeout=5)
                raise AssertionError(f"Expected HTTP 400 for {bad_raw!r}")
            except HTTPError as exc:
                assert exc.code == 400
                err_body = json.loads(exc.read().decode("utf-8"))
                assert "error" in err_body

        # POST /api/run (chunk_size=80 + chunk_overlap=10 -> 200, no duplicate item_id)
        chunk_req = Request(
            f"{base_url}/api/run",
            data=json.dumps({"chunk_size": 80, "chunk_overlap": 10}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(chunk_req, timeout=5) as resp:
            assert resp.status == 200
            chunk_data = json.loads(resp.read().decode("utf-8"))
        assert chunk_data["status"] == "ok"
        assert chunk_data["stages"]["chunk_provenance"]["active_chunk_count"] > 4

        # POST /api/run (tight window_limit=64 -> 200 with decision=block, never 400)
        tight_req = Request(
            f"{base_url}/api/run",
            data=json.dumps({"window_limit": 64}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(tight_req, timeout=5) as resp:
            assert resp.status == 200
            tight_data = json.loads(resp.read().decode("utf-8"))
        assert tight_data["status"] == "ok"
        assert tight_data["decision"] == "block"
        assert tight_data["stages"]["citation_verifier"]["all_retrieval_evicted"] is True
        assert tight_data["stages"]["citation_verifier"]["grounded_ratio"] == 0.0
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_module_level_run_demo() -> None:
    res = run_demo()
    assert res["product"] == "vericite"
    assert res["decision"] == "pass"


def test_adversarial_regressions_engine() -> None:
    engine = VeriCiteEngine()

    # Defects 1 & 2: Reject Infinity, -Infinity, NaN, bool, and non-integer floats
    invalid_payloads = [
        {"window_limit": float("inf")},
        {"window_limit": float("-inf")},
        {"window_limit": float("nan")},
        {"rrf_k": float("inf")},
        {"chunk_size": float("nan")},
        {"chunk_overlap": float("inf")},
        {"reserve_output": float("inf")},
        {"max_age_hours": float("nan")},
        {"max_age_hours": float("inf")},
        {"max_upstream_age_hours": float("nan")},
        {"bm25_weight": float("nan")},
        {"dense_weight": float("inf")},
        {"min_token_coverage": float("nan")},
        {"window_limit": True},
        {"chunk_overlap": False},
        {"window_limit": 100.5},
    ]
    for bad in invalid_payloads:
        try:
            engine.run_workflow(bad)
            raise AssertionError(f"Expected ValueError for {bad!r}")
        except ValueError:
            pass

    # Defect 3: Multi-chunk split (chunk_size=80, chunk_overlap=10) without duplicate item_id
    multi_chunk = engine.run_workflow({"chunk_size": 80, "chunk_overlap": 10})
    assert multi_chunk["status"] == "ok"
    assert multi_chunk["stages"]["chunk_provenance"]["active_chunk_count"] > 4
    packed_ids = multi_chunk["stages"]["context_budgeter"]["packed_item_ids"]
    assert len(packed_ids) == len(set(packed_ids))

    # Defect 4: Tight window_limit (64 and 120) evicting all retrieval spans -> clean block
    for limit in (64, 120):
        evicted = engine.run_workflow({"window_limit": limit})
        assert evicted["status"] == "ok"
        assert evicted["decision"] == "block"
        assert evicted["stages"]["citation_verifier"]["available_span_ids"] == []
        assert evicted["stages"]["citation_verifier"]["all_retrieval_evicted"] is True
        assert evicted["stages"]["citation_verifier"]["grounded_ratio"] == 0.0
