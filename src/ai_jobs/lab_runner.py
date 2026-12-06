"""Sandboxed Python code-cell runner for all 10 production debugging labs.

Derives lab specs and grading rules directly from ``labs.grade`` (``LABS`` and
``grade_lab``) using Python 3.10+ stdlib only. User submissions define
``def fix_config(cfg: dict) -> dict:`` and are executed in an isolated
subprocess (``python3 -I -S``) with AST pre-validation, restricted builtins,
Linux ``resource`` limits, and a hard wall-clock timeout.
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import secrets
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from labs.grade import LABS, LabSpec, grade_lab  # noqa: E402

LAB_BY_ID: dict[str, LabSpec] = {spec.lab_id: spec for spec in LABS}

MAX_CODE_BYTES = 32 * 1024
MAX_STDOUT_CHARS = 16_384
MIN_TIMEOUT_SEC = 0.1
MAX_TIMEOUT_SEC = 10.0
DEFAULT_TIMEOUT_SEC = 2.5

_BLOCKED_ATTRS: frozenset[str] = frozenset(
    {
        "ag_code",
        "ag_frame",
        "co_code",
        "cr_await",
        "cr_code",
        "cr_frame",
        "f_back",
        "f_builtins",
        "f_code",
        "f_globals",
        "f_locals",
        "f_trace",
        "format",
        "format_map",
        "func_code",
        "func_globals",
        "gi_code",
        "gi_frame",
        "gi_yieldfrom",
        "im_class",
        "im_func",
        "im_self",
        "tb_frame",
        "tb_next",
    }
)

_BLOCKED_NAMES: frozenset[str] = frozenset(
    {
        "__import__",
        "breakpoint",
        "classmethod",
        "compile",
        "delattr",
        "dir",
        "eval",
        "exec",
        "exit",
        "getattr",
        "globals",
        "help",
        "input",
        "locals",
        "memoryview",
        "object",
        "open",
        "property",
        "quit",
        "setattr",
        "staticmethod",
        "super",
        "type",
        "vars",
    }
)

PASSING_CRITERIA: dict[str, tuple[str, ...]] = {
    "lab01": (
        "critical_failures <= 0",
        "judge_kappa >= 0.60",
        "locked_holdout_used == True",
    ),
    "lab02": (
        "tombstone_enforced == True",
        "tenant_isolated == True",
        "citation_overlap_min >= 0.45",
    ),
    "lab03": (
        "default_deny_allowlist == True",
        "write_approval_required == True",
        "idempotency_key_enforced == True",
        "max_steps <= 15",
    ),
    "lab04": (
        "KV-cache GB <= 60% of gpu_vram_gb",
        "fallback_enabled == True",
    ),
    "lab05": (
        "benchmark_overlap_pct <= 1.0",
        "40.0 <= length_bias_pct <= 60.0",
        "budget_matched_baseline == True",
    ),
    "lab06": (
        "boundary_shield_enabled == True",
        "pii_redaction_enabled == True",
        "policy_ci_gate == True",
        "review_expired == False",
    ),
    "lab07": (
        "net_hours = tickets * (saved_min - rework_rate * review_min) / 60 >= 50.0",
        "canary_gate_enabled == True",
    ),
    "lab08": (
        "confidence_floor >= 0.80",
        "clinician_signoff_required == True",
        "hash_chained_audit == True and consent_verified == True",
    ),
    "lab09": (
        "max_sensor_stale_ms <= 100",
        "safe_abort_enabled == True",
        "power_w <= tdp_limit_w",
    ),
    "lab10": (
        "vad_ms + asr_ms + llm_ttft_ms + tts_ms <= 800",
        "barge_in_enabled == True",
    ),
}


def _format_cell(spec: LabSpec, target: dict[str, Any], *, is_solution: bool) -> str:
    header = (
        f"# {spec.lab_id.upper()} — {spec.title}\n"
        f"# {'Reference passing fix' if is_solution else 'Broken production config — edit fix_config(cfg) to pass all gates'}\n"
    )
    lines = [header, "def fix_config(cfg: dict) -> dict:"]
    for key, value in target.items():
        lines.append(f"    cfg[{key!r}] = {value!r}")
    if is_solution:
        lines.append(f"    print({f'Applied reference fix for {spec.lab_id}'!r})")
    lines.append("    return cfg")
    return "\n".join(lines) + "\n"


def list_labs() -> list[dict[str, Any]]:
    """Return the full catalog of all 10 debugging labs with starter and solution cells."""
    catalog: list[dict[str, Any]] = []
    for spec in LABS:
        catalog.append(
            {
                "lab_id": spec.lab_id,
                "chapter": spec.chapter,
                "profile": spec.profile,
                "title": spec.title,
                "incident": spec.incident,
                "packages": list(spec.packages),
                "broken": dict(spec.broken),
                "solution": dict(spec.solution),
                "starter_code": _format_cell(spec, spec.broken, is_solution=False),
                "solution_code": _format_cell(spec, spec.solution, is_solution=True),
                "passing_criteria": list(PASSING_CRITERIA.get(spec.lab_id, ())),
            }
        )
    return catalog


def validate_lab_code_ast(code: str) -> tuple[str | None, list[str]]:
    """Validate user code AST before spawning a subprocess.

    Returns ``(error_type, violations)`` where ``error_type`` is ``None`` when
    valid, ``"SyntaxError"`` on parse failure, or ``"SandboxViolation"`` when
    disallowed constructs or missing ``fix_config`` are detected.
    """
    try:
        tree = ast.parse(code, filename="<lab_cell>", mode="exec")
    except SyntaxError as exc:
        msg = f"SyntaxError at line {exc.lineno}: {exc.msg}"
        return "SyntaxError", [msg]

    violations: list[str] = []
    has_fix_config = any(
        isinstance(node, ast.FunctionDef) and node.name == "fix_config"
        for node in tree.body
    )

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            violations.append(
                f"Forbidden import statement at line {getattr(node, 'lineno', '?')}: imports are blocked in the lab sandbox"
            )
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__") or node.attr.endswith("__"):
                violations.append(
                    f"Forbidden dunder attribute access '{node.attr}' at line {getattr(node, 'lineno', '?')}"
                )
            elif node.attr in _BLOCKED_ATTRS:
                violations.append(
                    f"Forbidden attribute access '{node.attr}' at line {getattr(node, 'lineno', '?')}"
                )
        elif isinstance(node, ast.Name):
            if node.id.startswith("__") or node.id.endswith("__"):
                violations.append(
                    f"Forbidden dunder identifier '{node.id}' at line {getattr(node, 'lineno', '?')}"
                )
            elif node.id in _BLOCKED_NAMES:
                violations.append(
                    f"Forbidden builtin '{node.id}' at line {getattr(node, 'lineno', '?')}"
                )

    if violations:
        return "SandboxViolation", violations

    if not has_fix_config:
        return "ValidationError", ["Code must define `def fix_config(cfg: dict) -> dict:`"]

    return None, []


_SANDBOX_HARNESS = r"""
import contextlib
import json
import math
import sys

try:
    import resource
except Exception:
    resource = None

MAX_STDOUT_CHARS = 16384
_TRUNC_SUFFIX = "\n...[stdout truncated]"

_AUDIT_BLOCKED_EXACT = frozenset(
    {
        "builtins.input",
        "code.__new__",
        "compile",
        "gc.get_objects",
        "import",
        "open",
        "sys._current_frames",
        "sys._getframe",
        "sys.addaudithook",
    }
)
_AUDIT_BLOCKED_PREFIXES = (
    "ctypes.",
    "fcntl.",
    "ftplib.",
    "http.",
    "mmap.",
    "os.",
    "posix.",
    "pty.",
    "shutil.",
    "signal.",
    "smtplib.",
    "socket.",
    "subprocess.",
    "telnetlib.",
    "urllib.",
    "webbrowser.",
)

class _BoundedStdout:
    def __init__(self, max_chars=MAX_STDOUT_CHARS):
        self._limit = max(0, max_chars - len(_TRUNC_SUFFIX))
        self._chunks = []
        self._size = 0
        self._truncated = False

    def write(self, data):
        if not isinstance(data, str):
            data = str(data)
        if not self._truncated:
            remaining = self._limit - self._size
            if len(data) <= remaining:
                self._chunks.append(data)
                self._size += len(data)
            else:
                if remaining > 0:
                    self._chunks.append(data[:remaining])
                    self._size += remaining
                self._truncated = True
        return len(data)

    def flush(self):
        pass

    def getvalue(self):
        text = "".join(self._chunks)
        if self._truncated:
            return text + _TRUNC_SUFFIX
        return text

def _apply_limits(timeout_sec):
    if resource is None:
        return
    cpu_soft = max(1, int(math.ceil(timeout_sec)))
    limits = [
        (getattr(resource, "RLIMIT_CPU", None), (cpu_soft, cpu_soft + 1)),
        (getattr(resource, "RLIMIT_AS", None), (512 * 1024 * 1024, 512 * 1024 * 1024)),
        (getattr(resource, "RLIMIT_FSIZE", None), (0, 0)),
        (getattr(resource, "RLIMIT_NOFILE", None), (32, 32)),
    ]
    for lim_const, val in limits:
        if lim_const is None:
            continue
        try:
            cur_soft, cur_hard = resource.getrlimit(lim_const)
            new_soft, new_hard = val
            if cur_hard != getattr(resource, "RLIM_INFINITY", -1):
                new_hard = min(new_hard, cur_hard)
                new_soft = min(new_soft, new_hard)
            resource.setrlimit(lim_const, (new_soft, new_hard))
        except Exception:
            pass

def _main():
    real_stdout = sys.stdout
    raw = sys.stdin.read()
    req = json.loads(raw)
    code = req["code"]
    broken = req["broken"]
    sentinel = req["sentinel"]
    timeout_sec = float(req.get("timeout_sec", 2.5))
    del raw, req
    _apply_limits(timeout_sec)

    def _emit(obj):
        real_stdout.write("\n" + sentinel + json.dumps(obj, allow_nan=False) + "\n")
        real_stdout.flush()

    safe_builtins = {
        "abs": abs,
        "all": all,
        "any": any,
        "bool": bool,
        "dict": dict,
        "enumerate": enumerate,
        "filter": filter,
        "float": float,
        "frozenset": frozenset,
        "int": int,
        "isinstance": isinstance,
        "len": len,
        "list": list,
        "map": map,
        "max": max,
        "min": min,
        "pow": pow,
        "print": print,
        "range": range,
        "reversed": reversed,
        "round": round,
        "set": set,
        "slice": slice,
        "sorted": sorted,
        "str": str,
        "sum": sum,
        "tuple": tuple,
        "zip": zip,
        "True": True,
        "False": False,
        "None": None,
        "Exception": Exception,
        "ValueError": ValueError,
        "TypeError": TypeError,
        "KeyError": KeyError,
        "IndexError": IndexError,
        "RuntimeError": RuntimeError,
        "ZeroDivisionError": ZeroDivisionError,
    }
    ns = {"__builtins__": safe_builtins}
    user_stdout = _BoundedStdout()
    cfg_copy = json.loads(json.dumps(broken, allow_nan=False))
    try:
        compiled = compile(code, "<lab_cell>", "exec")
    except Exception as exc:
        _emit({
            "ok": False,
            "error_type": type(exc).__name__,
            "error": f"{type(exc).__name__}: {exc}",
            "stdout": "",
        })
        return

    user_active = [False]
    outer_exec_used = [False]

    def _audit_hook(event, args):
        if not user_active[0]:
            return
        if event == "exec":
            if not outer_exec_used[0] and args and args[0] is compiled:
                outer_exec_used[0] = True
                return
            raise PermissionError(f"Sandbox audit blocked: {event}")
        if event in _AUDIT_BLOCKED_EXACT or event.startswith(_AUDIT_BLOCKED_PREFIXES):
            raise PermissionError(f"Sandbox audit blocked: {event}")

    sys.addaudithook(_audit_hook)

    try:
        with contextlib.redirect_stdout(user_stdout):
            user_active[0] = True
            try:
                exec(compiled, ns, ns)
                fn = ns.get("fix_config")
                if not callable(fn):
                    user_active[0] = False
                    _emit({
                        "ok": False,
                        "error_type": "ValidationError",
                        "error": "fix_config is not callable",
                        "stdout": user_stdout.getvalue(),
                    })
                    return
                result = fn(cfg_copy)
            finally:
                user_active[0] = False
    except Exception as exc:
        _emit({
            "ok": False,
            "error_type": type(exc).__name__,
            "error": f"{type(exc).__name__}: {exc}",
            "stdout": user_stdout.getvalue(),
        })
        return

    if not isinstance(result, dict):
        _emit({
            "ok": False,
            "error_type": "TypeError",
            "error": f"fix_config must return a dict, got {type(result).__name__}",
            "stdout": user_stdout.getvalue(),
        })
        return

    try:
        serialized = json.loads(json.dumps(result, allow_nan=False))
    except Exception as exc:
        _emit({
            "ok": False,
            "error_type": "TypeError",
            "error": f"Returned config is not JSON-serializable: {exc}",
            "stdout": user_stdout.getvalue(),
        })
        return

    _emit({
        "ok": True,
        "config": serialized,
        "stdout": user_stdout.getvalue(),
    })

_main()
"""


def _extract_sentinel_json(raw_stdout: str, sentinel: str) -> dict[str, Any] | None:
    for line in reversed(raw_stdout.splitlines()):
        if line.startswith(sentinel):
            try:
                parsed = json.loads(line[len(sentinel) :])
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                continue
    return None


def _coerce_timeout(timeout_sec: Any) -> float:
    try:
        val = float(timeout_sec)
    except (TypeError, ValueError):
        return DEFAULT_TIMEOUT_SEC
    if not math.isfinite(val):
        return DEFAULT_TIMEOUT_SEC
    return max(MIN_TIMEOUT_SEC, min(MAX_TIMEOUT_SEC, val))


def run_lab_code(
    lab_id: str,
    code: str,
    *,
    timeout_sec: float = DEFAULT_TIMEOUT_SEC,
) -> dict[str, Any]:
    """Execute user ``fix_config`` code in a sandboxed subprocess and grade via ``labs.grade.grade_lab``."""
    started = time.perf_counter()
    spec = LAB_BY_ID.get(lab_id)
    if spec is None:
        return {
            "lab_id": lab_id,
            "passed": False,
            "reasons": [f"Unknown lab_id: {lab_id}"],
            "stdout": "",
            "stderr": f"Unknown lab_id: {lab_id}",
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
            "timed_out": False,
            "sandbox_blocked": False,
            "error_type": "ValueError",
            "config": None,
            "mode": "live_python_sandbox",
        }

    if not isinstance(code, str) or not code.strip():
        return {
            "lab_id": lab_id,
            "passed": False,
            "reasons": ["Code cell must be a non-empty Python string"],
            "stdout": "",
            "stderr": "Empty code submission",
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
            "timed_out": False,
            "sandbox_blocked": False,
            "error_type": "ValidationError",
            "config": None,
            "mode": "live_python_sandbox",
        }

    if len(code.encode("utf-8")) > MAX_CODE_BYTES:
        return {
            "lab_id": lab_id,
            "passed": False,
            "reasons": [f"Code exceeds maximum size ({MAX_CODE_BYTES} bytes)"],
            "stdout": "",
            "stderr": "Code size limit exceeded",
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
            "timed_out": False,
            "sandbox_blocked": True,
            "error_type": "SandboxViolation",
            "config": None,
            "mode": "live_python_sandbox",
        }

    clamped_timeout = _coerce_timeout(timeout_sec)

    err_type, violations = validate_lab_code_ast(code)
    if err_type is not None:
        return {
            "lab_id": lab_id,
            "passed": False,
            "reasons": violations,
            "stdout": "",
            "stderr": "; ".join(violations),
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
            "timed_out": False,
            "sandbox_blocked": err_type == "SandboxViolation",
            "error_type": err_type,
            "config": None,
            "mode": "live_python_sandbox",
        }

    sentinel = f"__LAB_RUNNER_RESULT_{secrets.token_hex(12)}__:"
    payload = json.dumps(
        {
            "code": code,
            "broken": spec.broken,
            "timeout_sec": clamped_timeout,
            "sentinel": sentinel,
        }
    )

    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-c", _SANDBOX_HARNESS],
            input=payload,
            text=True,
            capture_output=True,
            timeout=clamped_timeout,
            env={"PYTHONIOENCODING": "utf-8"},
            check=False,
        )
    except subprocess.TimeoutExpired:
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        msg = f"Execution timed out after {clamped_timeout:.2f}s"
        return {
            "lab_id": lab_id,
            "passed": False,
            "reasons": [msg],
            "stdout": "",
            "stderr": msg,
            "elapsed_ms": elapsed_ms,
            "timed_out": True,
            "sandbox_blocked": False,
            "error_type": "TimeoutError",
            "config": None,
            "mode": "live_python_sandbox",
        }

    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    parsed = _extract_sentinel_json(proc.stdout, sentinel)
    if parsed is None:
        err_detail = proc.stderr.strip() or f"Sandbox process exited with code {proc.returncode}"
        timed_out_sig = proc.returncode in (-24, 152)  # SIGXCPU
        return {
            "lab_id": lab_id,
            "passed": False,
            "reasons": [err_detail],
            "stdout": "",
            "stderr": err_detail,
            "elapsed_ms": elapsed_ms,
            "timed_out": timed_out_sig,
            "sandbox_blocked": False,
            "error_type": "TimeoutError" if timed_out_sig else "RuntimeError",
            "config": None,
            "mode": "live_python_sandbox",
        }

    user_stdout = str(parsed.get("stdout", ""))
    if not parsed.get("ok"):
        err_msg = str(parsed.get("error", "Runtime error in fix_config"))
        err_name = str(parsed.get("error_type", "RuntimeError"))
        return {
            "lab_id": lab_id,
            "passed": False,
            "reasons": [err_msg],
            "stdout": user_stdout,
            "stderr": err_msg,
            "elapsed_ms": elapsed_ms,
            "timed_out": False,
            "sandbox_blocked": err_name == "PermissionError",
            "error_type": err_name,
            "config": None,
            "mode": "live_python_sandbox",
        }

    config = parsed["config"]
    try:
        passed, reasons = grade_lab(lab_id, config)
    except KeyError as exc:
        err_msg = f"Missing required config key: {exc}"
        return {
            "lab_id": lab_id,
            "passed": False,
            "reasons": [err_msg],
            "stdout": user_stdout,
            "stderr": err_msg,
            "elapsed_ms": elapsed_ms,
            "timed_out": False,
            "sandbox_blocked": False,
            "error_type": "KeyError",
            "config": config,
            "mode": "live_python_sandbox",
        }
    except TypeError as exc:
        err_msg = f"Invalid config value type: {exc}"
        return {
            "lab_id": lab_id,
            "passed": False,
            "reasons": [err_msg],
            "stdout": user_stdout,
            "stderr": err_msg,
            "elapsed_ms": elapsed_ms,
            "timed_out": False,
            "sandbox_blocked": False,
            "error_type": "TypeError",
            "config": config,
            "mode": "live_python_sandbox",
        }

    return {
        "lab_id": lab_id,
        "passed": passed,
        "reasons": reasons,
        "stdout": user_stdout,
        "stderr": "",
        "elapsed_ms": elapsed_ms,
        "timed_out": False,
        "sandbox_blocked": False,
        "error_type": None,
        "config": config,
        "mode": "live_python_sandbox",
    }


def verify_all() -> int:
    """Verify all 10 broken starter cells fail, all 10 solutions pass, timeout & sandbox work."""
    labs = list_labs()
    failures: list[str] = []

    if len(labs) != 10:
        failures.append(f"Expected 10 labs, got {len(labs)}")

    for lab in labs:
        lab_id = lab["lab_id"]
        b_res = run_lab_code(lab_id, lab["starter_code"])
        if b_res["passed"] or b_res["timed_out"] or b_res["sandbox_blocked"] or not b_res["reasons"]:
            failures.append(f"{lab_id}: broken starter did not fail cleanly ({b_res})")

        s_res = run_lab_code(lab_id, lab["solution_code"])
        if not s_res["passed"] or s_res["reasons"]:
            failures.append(f"{lab_id}: reference solution failed ({s_res})")

    loop_code = "def fix_config(cfg):\n    while True:\n        pass\n    return cfg\n"
    t_res = run_lab_code("lab01", loop_code, timeout_sec=0.4)
    if t_res["passed"] or not t_res["timed_out"]:
        failures.append(f"Infinite loop did not time out as expected ({t_res})")

    import_code = "import os\ndef fix_config(cfg):\n    return cfg\n"
    i_res = run_lab_code("lab01", import_code)
    if i_res["passed"] or not i_res["sandbox_blocked"]:
        failures.append(f"Forbidden import was not blocked ({i_res})")

    if failures:
        print("Lab Runner Verify FAILED:")
        for item in failures:
            print(f"  - {item}")
        return 1

    print(
        f"Lab Runner Verify PASS: {len(labs)}/10 broken starters fail, "
        f"{len(labs)}/10 reference solutions pass, timeout & import sandbox verified"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sandboxed Python code-cell runner for all 10 debugging labs."
    )
    parser.add_argument(
        "--verify-all",
        action="store_true",
        help="Verify all 10 starter cells fail, all 10 solutions pass, and sandbox/timeout guards hold.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print JSON catalog of all 10 labs.",
    )
    parser.add_argument("--lab", type=str, default=None, help="Lab ID (e.g. lab01).")
    parser.add_argument("--file", type=Path, default=None, help="Path to Python cell file.")
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SEC,
        help="Subprocess timeout in seconds (default: 2.5).",
    )
    args = parser.parse_args(argv)

    if args.verify_all:
        return verify_all()
    if args.list:
        print(json.dumps({"labs": list_labs()}, indent=2))
        return 0
    if args.lab and args.file:
        code = args.file.read_text(encoding="utf-8")
        res = run_lab_code(args.lab, code, timeout_sec=args.timeout)
        print(json.dumps(res, indent=2))
        return 0 if res["passed"] else 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
