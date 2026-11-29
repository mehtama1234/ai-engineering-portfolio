"""Run every guard.
    python3 guards/run_all.py --self-test                      every guard's self-test
    python3 guards/run_all.py SITE_DIR --terms LIST [--click SEL]... [--budget 12] [--token-file tokens.css]
SITE_DIR holds your built .html and .css. --terms is your project's banned-terms list (required: no list, no pass).
The browser guards (tap, length, layout) run on every .html in SITE_DIR."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATIC = ["h1_guard.py", "token_guard.py", "type_guard.py", "terms_guard.py"]
BROWSER = ["tap_guard.py", "length_guard.py", "layout_guard.py"]


def run(script, *args):
    r = subprocess.run([sys.executable, "-I", str(HERE / script), *args])
    return r.returncode


if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--self-test" in argv:
        rc = [run(s, "--self-test") for s in STATIC + BROWSER]
        sys.exit(1 if any(rc) else 0)
    opt = {"--terms": None, "--budget": "12", "--token-file": None}
    clicks, site, skip = [], None, False
    for i, a in enumerate(argv):
        if skip:
            skip = False
        elif a in opt or a == "--click":
            skip = True
            if a == "--click": clicks.append(argv[i + 1])
            else: opt[a] = argv[i + 1]
        elif not a.startswith("--"):
            site = a
    if not site or not opt["--terms"]:
        sys.exit("usage: run_all.py SITE_DIR --terms LIST | --self-test")
    pages = [str(p) for p in sorted(Path(site).rglob("*.html"))]
    tf = ["--token-file", opt["--token-file"]] if opt["--token-file"] else []
    rc = [run("h1_guard.py", site), run("token_guard.py", site, *tf), run("type_guard.py", site),
          run("terms_guard.py", "--terms", opt["--terms"], site)]
    cl = [x for c in clicks for x in ("--click", c)]
    rc += [run("tap_guard.py", *pages, *cl), run("tap_guard.py", *pages, "--width", "1440", *cl),
           run("length_guard.py", *pages, "--budget", opt["--budget"]), run("layout_guard.py", *pages)]
    print("ALL GUARDS PASSED" if not any(rc) else "SOME GUARDS FAILED")
    sys.exit(1 if any(rc) else 0)
