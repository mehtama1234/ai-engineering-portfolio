"""Build demo/index.html from index.src.html: fills the drawing markers with drawkit SVG.  python3 demo/build.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from drawkit.scene import defs
from drawkit.demos import DEMOS

src = (HERE / "index.src.html").read_text(encoding="utf-8")
src = src.replace("<!--DEFS-->", defs())
for name, fn in DEMOS.items():
    src = src.replace(f"<!--DRAW:{name}-->", fn())
(HERE / "index.html").write_text(src, encoding="utf-8")
print("wrote", HERE / "index.html", len(src), "bytes")
