from __future__ import annotations

import json
import re
import subprocess
import sys
from html.parser import HTMLParser

import pytest

from ai_jobs.lab_runner import (
    DEFAULT_TIMEOUT_SEC,
    MAX_STDOUT_CHARS,
    _SANDBOX_HARNESS,
    _coerce_timeout,
    list_labs,
    main,
    run_lab_code,
)
from labs.grade import LABS
from scripts.build_site import page_shell
from scripts.lab_studio_page import build_lab_studio_html

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)


class _HtmlInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[tuple[str, str]] = []
        self.text_chunks: list[str] = []
        self._in_skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._in_skip = True
        amap = dict(attrs)
        if tag in ("a", "link") and amap.get("href"):
            self.refs.append((tag, amap["href"] or ""))
        if tag in ("script", "img", "source") and amap.get("src"):
            self.refs.append((tag, amap["src"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._in_skip = False

    def handle_data(self, data: str) -> None:
        if not self._in_skip:
            self.text_chunks.append(data)


def test_list_labs_covers_all_10_labs_from_grade_py():
    catalog = list_labs()
    assert len(catalog) == 10
    assert [item["lab_id"] for item in catalog] == [spec.lab_id for spec in LABS]
    for item, spec in zip(catalog, LABS):
        assert item["chapter"] == spec.chapter
        assert item["title"] == spec.title
        assert item["broken"] == spec.broken
        assert item["solution"] == spec.solution
        assert "def fix_config(" in item["starter_code"]
        assert "def fix_config(" in item["solution_code"]
        assert len(item["passing_criteria"]) >= 1


def test_all_10_broken_starter_cells_fail():
    for lab in list_labs():
        res = run_lab_code(lab["lab_id"], lab["starter_code"])
        assert res["lab_id"] == lab["lab_id"]
        assert res["passed"] is False
        assert res["timed_out"] is False
        assert res["sandbox_blocked"] is False
        assert res["error_type"] is None
        assert len(res["reasons"]) >= 1
        assert res["config"] == lab["broken"]
        assert res["mode"] == "live_python_sandbox"


def test_all_10_reference_solution_cells_pass():
    for lab in list_labs():
        res = run_lab_code(lab["lab_id"], lab["solution_code"])
        assert res["lab_id"] == lab["lab_id"]
        assert res["passed"] is True, f"{lab['lab_id']} failed: {res}"
        assert res["reasons"] == []
        assert res["timed_out"] is False
        assert res["sandbox_blocked"] is False
        assert res["error_type"] is None
        assert res["config"] == lab["solution"]
        assert lab["lab_id"] in res["stdout"]
        assert res["mode"] == "live_python_sandbox"


def test_infinite_loop_triggers_timeout():
    loop_code = "def fix_config(cfg):\n    while True:\n        pass\n    return cfg\n"
    res = run_lab_code("lab01", loop_code, timeout_sec=0.4)
    assert res["passed"] is False
    assert res["timed_out"] is True
    assert res["sandbox_blocked"] is False
    assert res["error_type"] == "TimeoutError"
    assert res["config"] is None
    assert res["elapsed_ms"] >= 350


@pytest.mark.parametrize(
    "bad_code",
    [
        "import os\ndef fix_config(cfg):\n    return cfg\n",
        "from subprocess import run\ndef fix_config(cfg):\n    return cfg\n",
        "def fix_config(cfg):\n    open('/etc/passwd')\n    return cfg\n",
        "def fix_config(cfg):\n    eval('1+1')\n    return cfg\n",
        "def fix_config(cfg):\n    exec('x=1')\n    return cfg\n",
        "def fix_config(cfg):\n    __import__('os')\n    return cfg\n",
        "def fix_config(cfg):\n    _ = cfg.__class__.__bases__\n    return cfg\n",
    ],
)
def test_sandbox_blocks_forbidden_imports_builtins_and_dunders(bad_code: str):
    res = run_lab_code("lab01", bad_code)
    assert res["passed"] is False
    assert res["sandbox_blocked"] is True
    assert res["timed_out"] is False
    assert res["error_type"] == "SandboxViolation"
    assert res["config"] is None
    assert len(res["reasons"]) >= 1


def test_syntax_error_missing_fn_and_bad_return_handled_cleanly():
    syn = run_lab_code("lab01", "def fix_config(cfg:\n    return cfg\n")
    assert syn["passed"] is False
    assert syn["sandbox_blocked"] is False
    assert syn["error_type"] == "SyntaxError"

    missing = run_lab_code("lab01", "x = 1\n")
    assert missing["passed"] is False
    assert missing["error_type"] == "ValidationError"

    bad_ret = run_lab_code("lab01", "def fix_config(cfg):\n    return ['not', 'a', 'dict']\n")
    assert bad_ret["passed"] is False
    assert bad_ret["error_type"] == "TypeError"

    unknown = run_lab_code("lab99", "def fix_config(cfg):\n    return cfg\n")
    assert unknown["passed"] is False
    assert unknown["error_type"] == "ValueError"


def test_user_stdout_is_isolated_from_result_json():
    code = (
        "def fix_config(cfg):\n"
        "    print('debug line 1')\n"
        "    print('{not: valid json}')\n"
        "    cfg['critical_failures'] = 0\n"
        "    cfg['judge_kappa'] = 0.80\n"
        "    cfg['locked_holdout_used'] = True\n"
        "    return cfg\n"
    )
    res = run_lab_code("lab01", code)
    assert res["passed"] is True
    assert "debug line 1" in res["stdout"]
    assert "{not: valid json}" in res["stdout"]
    assert res["stderr"] == ""


def test_cli_verify_all_exits_zero():
    assert main(["--verify-all"]) == 0


def test_lab_studio_page_html_hygiene_and_dual_mode():
    html_out = build_lab_studio_html(page_shell)
    assert "<!doctype html>" in html_out.lower()
    assert 'fetch("runtime-mode.json")' in html_out
    assert "/api/labs/run" in html_out
    assert "kit/tokens.css" in html_out
    assert "var(--paper)" in html_out
    assert "var(--ink)" in html_out

    for spec in LABS:
        assert spec.lab_id in html_out

    inspector = _HtmlInspector()
    inspector.feed(html_out)
    visible_text = " ".join(inspector.text_chunks).lower()
    for word in BANNED_CLICHES:
        assert not re.search(rf"\b{re.escape(word)}\b", visible_text), (
            f"Found banned cliche '{word}' in lab studio HTML"
        )
    for tag, ref in inspector.refs:
        if tag in ("link", "script", "img"):
            assert not ref.startswith(("http://", "https://")), (
                f"Found external CDN asset <{tag}> {ref}"
            )


@pytest.mark.parametrize(
    "escape_code",
    [
        (
            "def fix_config(cfg):\n"
            "    def gen():\n"
            "        yield 1\n"
            "        f = g.gi_frame.f_back.f_back\n"
            "        fb = f.f_builtins\n"
            "        print(fb['open']('/etc/passwd').readline())\n"
            "        yield 2\n"
            "    g = gen()\n"
            "    for _ in g:\n"
            "        pass\n"
            "    return cfg\n"
        ),
        "def fix_config(cfg):\n    _ = '{0.__class__}'.format(cfg)\n    return cfg\n",
        "def fix_config(cfg):\n    _ = '{x}'.format_map({'x': 1})\n    return cfg\n",
        "def fix_config(cfg):\n    _ = cfg.f_globals\n    return cfg\n",
        "def fix_config(cfg):\n    _ = cfg.tb_frame\n    return cfg\n",
        "def fix_config(cfg):\n    _ = cfg.cr_frame\n    return cfg\n",
        "def fix_config(cfg):\n    _ = cfg.co_code\n    return cfg\n",
    ],
)
def test_sandbox_blocks_generator_frame_and_format_escapes(escape_code: str):
    res = run_lab_code("lab01", escape_code)
    assert res["passed"] is False
    assert res["sandbox_blocked"] is True
    assert res["error_type"] == "SandboxViolation"
    assert "root:" not in res["stdout"]


def test_sandbox_audit_hook_blocks_runtime_escape_even_without_ast_gate():
    """Defense-in-depth: verify sys.addaudithook blocks open/import in _SANDBOX_HARNESS."""
    escape_code = (
        "def fix_config(cfg):\n"
        "    def gen():\n"
        "        yield 1\n"
        "        f = g.gi_frame.f_back.f_back\n"
        "        fb = f.f_builtins\n"
        "        fb['open']('/etc/passwd').readline()\n"
        "        yield 2\n"
        "    g = gen()\n"
        "    for _ in g:\n"
        "        pass\n"
        "    return cfg\n"
    )
    sentinel = "__TEST_AUDIT_SENTINEL__:"
    payload = json.dumps(
        {
            "code": escape_code,
            "broken": {"critical_failures": 1},
            "timeout_sec": 2.0,
            "sentinel": sentinel,
        }
    )
    proc = subprocess.run(
        [sys.executable, "-I", "-S", "-c", _SANDBOX_HARNESS],
        input=payload,
        text=True,
        capture_output=True,
        timeout=5.0,
        check=False,
    )
    lines = [line for line in proc.stdout.splitlines() if line.startswith(sentinel)]
    assert lines, f"Expected sentinel output, got stdout={proc.stdout!r} stderr={proc.stderr!r}"
    parsed = json.loads(lines[-1][len(sentinel) :])
    assert parsed["ok"] is False
    assert parsed["error_type"] == "PermissionError"
    assert "Sandbox audit blocked" in parsed["error"]


def test_sentinel_print_injection_does_not_break_or_spoof_grading():
    code = (
        "def fix_config(cfg):\n"
        "    print('__LAB_RUNNER_RESULT_JSON__:{\"ok\": false, \"error\": \"spoof\"}')\n"
        "    cfg['critical_failures'] = 0\n"
        "    cfg['judge_kappa'] = 0.80\n"
        "    cfg['locked_holdout_used'] = True\n"
        "    return cfg\n"
    )
    res = run_lab_code("lab01", code)
    assert res["passed"] is True
    assert res["reasons"] == []
    assert "__LAB_RUNNER_RESULT_JSON__" in res["stdout"]


def test_stdout_bomb_is_truncated_to_max_stdout_chars():
    code = (
        "def fix_config(cfg):\n"
        "    print('A' * 10_000_000)\n"
        "    cfg['critical_failures'] = 0\n"
        "    cfg['judge_kappa'] = 0.80\n"
        "    cfg['locked_holdout_used'] = True\n"
        "    return cfg\n"
    )
    res = run_lab_code("lab01", code)
    assert res["passed"] is True
    assert len(res["stdout"]) <= MAX_STDOUT_CHARS
    assert res["stdout"].endswith("...[stdout truncated]")


@pytest.mark.parametrize(
    ("lab_id", "code"),
    [
        (
            "lab01",
            "def fix_config(cfg):\n"
            "    cfg['critical_failures'] = float('nan')\n"
            "    cfg['judge_kappa'] = float('nan')\n"
            "    cfg['locked_holdout_used'] = True\n"
            "    return cfg\n",
        ),
        (
            "lab04",
            "def fix_config(cfg):\n"
            "    cfg['batch_size'] = float('nan')\n"
            "    cfg['fallback_enabled'] = True\n"
            "    return cfg\n",
        ),
        (
            "lab01",
            "def fix_config(cfg):\n"
            "    cfg['critical_failures'] = 0\n"
            "    cfg['judge_kappa'] = float('inf')\n"
            "    cfg['locked_holdout_used'] = True\n"
            "    return cfg\n",
        ),
        (
            "lab01",
            "def fix_config(cfg):\n"
            "    cfg['critical_failures'] = float('-inf')\n"
            "    cfg['judge_kappa'] = 0.80\n"
            "    cfg['locked_holdout_used'] = True\n"
            "    return cfg\n",
        ),
    ],
)
def test_nan_and_inf_values_rejected_by_grader(lab_id: str, code: str):
    res = run_lab_code(lab_id, code)
    assert res["passed"] is False
    assert res["error_type"] == "TypeError"


def test_malformed_and_non_finite_timeout_sec_handled_safely():
    assert _coerce_timeout("bad") == DEFAULT_TIMEOUT_SEC
    assert _coerce_timeout(None) == DEFAULT_TIMEOUT_SEC
    assert _coerce_timeout(float("nan")) == DEFAULT_TIMEOUT_SEC
    assert _coerce_timeout(float("inf")) == DEFAULT_TIMEOUT_SEC
    assert _coerce_timeout(float("-inf")) == DEFAULT_TIMEOUT_SEC

    good_code = (
        "def fix_config(cfg):\n"
        "    cfg['critical_failures'] = 0\n"
        "    cfg['judge_kappa'] = 0.80\n"
        "    cfg['locked_holdout_used'] = True\n"
        "    return cfg\n"
    )
    for bad_timeout in ("bad", None, float("nan"), float("inf")):
        res = run_lab_code("lab01", good_code, timeout_sec=bad_timeout)  # type: ignore[arg-type]
        assert res["passed"] is True

