"""drawkit.scene: 30-degree isometric line drawings as inline SVG.

One line style: 30-degree axes, 1.25px ink edges, three face tones, a hatched ground shadow, a dashed hatched
"not known / not run" mark, and one focus colour (rust) for the single thing the drawing is about.

x runs down-right, y runs down-left, z is up. The viewer looks along (-1,-1,-1), so the top (+z), the left front (+y)
and the right front (+x) faces show. Solids are painted back to front by depth (x + y + z) unless you pass key=.

Every drawing is inline SVG that uses only CSS variables (see drawkit.css and ../tokens.css), so dark mode needs no
second drawing. Each has a <title>, role="img" and an aria-label.

Use on a page:  put defs() once (shared hatch patterns), then any drawing's .svg(title). Link drawkit.css.
"""
import math
from html import escape

K30 = math.cos(math.radians(30))


def _a(s):
    return escape(s, quote=True)


def defs():
    """The shared hatch patterns. Put this once per page, before any drawing."""
    return ('<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>'
            '<pattern id="dk-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            '<rect width="6" height="6" style="fill:var(--dk-hatch-bg)"/><line x1="0" y1="0" x2="0" y2="6" style="stroke:var(--dk-hatch)" stroke-width="1"/></pattern>'
            '<pattern id="dk-shade" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(-30)">'
            '<line x1="0" y1="0" x2="0" y2="5" style="stroke:var(--dk-shadow)" stroke-width=".8" opacity=".6"/></pattern>'
            '<pattern id="dk-focus" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            '<rect width="5" height="5" style="fill:var(--dk-focus-bg)"/><line x1="0" y1="0" x2="0" y2="5" style="stroke:var(--dk-focus)" stroke-width="1.3"/></pattern>'
            '</defs></svg>')


def _add(a, b): return tuple(x + y for x, y in zip(a, b))
def _sub(a, b): return tuple(x - y for x, y in zip(a, b))
def _mul(a, t): return tuple(x * t for x in a)
def _dot(a, b): return sum(x * y for x, y in zip(a, b))
def _cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def _nrm(a): return _mul(a, 1 / math.sqrt(_dot(a, a)))


def _hull(pts):
    """Convex hull (monotone chain) of 2D points."""
    P = sorted(set((round(a, 2), round(b, 2)) for a, b in pts))
    if len(P) < 3:
        return P
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in P:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


class Scene:
    """A scene of solids and flat marks. k is the scale in pixels per model unit; gp adds a ground plane."""

    def __init__(self, k=14, gp=True):
        self.k = k
        self.gp = gp
        self.items = []   # (paint key, order, svg)
        self.pts = []     # every 2D point drawn, for the viewBox
        self.p3 = []      # every 3D point drawn, for the ground plane
        self.sp = None    # the named sub-part the next items belong to

    # --- projection
    def P(self, x, y, z):
        q = self.Q(x, y, z)
        self.pts.append(q)
        self.p3.append((x, y, z))
        return q

    def Q(self, x, y, z):
        """The projection alone: nothing is added to the drawing's extent."""
        return ((x - y) * self.k * K30, (x + y) * self.k * .5 - z * self.k)

    def sub(self, name):
        """The items drawn next form the named sub-part (data-sp on the drawing) until the next sub()."""
        self.sp = name

    def _ps(self, pts):
        return " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)

    def add(self, key, svg):
        if self.sp:
            svg = f'<g data-sp="{_a(self.sp)}">{svg}</g>'
        self.items.append((key, len(self.items), svg))

    def _wrap(self, body, cls, part):
        attrs = (f' class="{cls}"' if cls else "") + (f' data-part="{_a(part)}"' if part is not None else "")
        return f"<g{attrs}>{body}</g>" if attrs else body

    # --- solids
    def solid(self, faces, cls="", part=None, key=None):
        allp = [p for f in faces for p in f]
        C = _mul(tuple(sum(p[i] for p in allp) for i in range(3)), 1 / len(allp))
        out = []
        for f in faces:
            n = [0.0, 0.0, 0.0]
            for i, a in enumerate(f):   # Newell's method: the face normal
                b = f[(i + 1) % len(f)]
                n[0] += (a[1] - b[1]) * (a[2] + b[2]); n[1] += (a[2] - b[2]) * (a[0] + b[0]); n[2] += (a[0] - b[0]) * (a[1] + b[1])
            F = _mul(tuple(sum(p[i] for p in f) for i in range(3)), 1 / len(f))
            if _dot(n, _sub(F, C)) < 0:
                n = [-v for v in n]
            if _dot(n, (1, 1, 1)) <= 1e-6:   # faces turned away from the viewer are not drawn
                continue
            a = [abs(v) for v in n]
            fc = "ft" if a[2] >= a[0] and a[2] >= a[1] else "fl" if a[1] >= a[0] else "fr"
            out.append(f'<polygon class="{fc} e" points="{self._ps(self.P(*p) for p in f)}"/>')
        k = sum(C) if key is None else key
        self.add(k, self._wrap("".join(out), cls, part))
        return C

    def box(self, x, y, z, w, d, h, cls="", part=None, key=None):
        c = [(x, y, z), (x + w, y, z), (x + w, y + d, z), (x, y + d, z), (x, y, z + h), (x + w, y, z + h), (x + w, y + d, z + h), (x, y + d, z + h)]
        F = [[c[0], c[1], c[2], c[3]], [c[4], c[5], c[6], c[7]], [c[0], c[1], c[5], c[4]], [c[3], c[2], c[6], c[7]], [c[0], c[3], c[7], c[4]], [c[1], c[2], c[6], c[5]]]
        return self.solid(F, cls, part, key)

    def prism(self, p0, p1, sec, up=(0, 0, 1), cls="", part=None, key=None):
        """A bar between two 3D points with a rectangular ({w,h}) or n-sided ({n,r}) section."""
        ax = _nrm(_sub(p1, p0))
        cu = _cross(ax, up)
        u = _nrm(cu if _dot(cu, cu) > 1e-9 else _cross(ax, (1, 0, 0)))
        v = _cross(u, ax)
        if "n" in sec:
            ring = [_add(_mul(u, sec["r"] * math.cos((i + .5) / sec["n"] * 2 * math.pi)), _mul(v, sec["r"] * math.sin((i + .5) / sec["n"] * 2 * math.pi))) for i in range(sec["n"])]
        else:
            w, h = sec["w"] / 2, sec["h"] / 2
            ring = [_add(_mul(u, w), _mul(v, h)), _add(_mul(u, -w), _mul(v, h)), _add(_mul(u, -w), _mul(v, -h)), _add(_mul(u, w), _mul(v, -h))]
        A, B = [_add(p0, q) for q in ring], [_add(p1, q) for q in ring]
        F = [[A[i], A[(i + 1) % len(ring)], B[(i + 1) % len(ring)], B[i]] for i in range(len(ring))] + [A[::-1], B]
        return self.solid(F, cls, part, key)

    def extrude(self, prof, axis, a0, a1, cls="", part=None, key=None):
        """A convex profile [(u, v)] extruded along an axis: 'y' takes (x, z) profiles, 'x' takes (y, z), 'z' takes (x, y)."""
        pt = {"y": lambda u, v, t: (u, t, v), "x": lambda u, v, t: (t, u, v), "z": lambda u, v, t: (u, v, t)}[axis]
        A = [pt(u, v, a0) for u, v in prof]
        B = [pt(u, v, a1) for u, v in prof]
        n = len(prof)
        F = [[A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]] for i in range(n)] + [A, B]
        return self.solid(F, cls, part, key)

    def _ring3(self, axis, c, r, a, n=40):
        out = []
        for i in range(n):
            t = i / n * 2 * math.pi
            u, v = r * math.cos(t), r * math.sin(t)
            out.append({"z": (c[0] + u, c[1] + v, a), "y": (c[0] + u, a, c[1] + v), "x": (a, c[0] + u, c[1] + v)}[axis])
        return out

    def cyl(self, axis, c, r, a0, a1, r1=None, cls="", part=None, key=None, cap="", rings=()):
        """A cylinder (or a cone when r1 differs) along an axis. c is the centre in the other two axes: (x, y) for 'z',
        (x, z) for 'y', (y, z) for 'x'. Drawn as its outline plus the one end that faces the viewer; rings adds
        circles on that end as (radius, class) pairs."""
        r1 = r if r1 is None else r1
        side = {"z": "fr", "y": "fr", "x": "fl"}[axis]
        endc = {"z": "ft", "y": "fl", "x": "fr"}[axis]
        lo, hi = (a0, a1) if a1 > a0 else (a1, a0)
        rlo, rhi = (r, r1) if a1 > a0 else (r1, r)
        A = [self.P(*p) for p in self._ring3(axis, c, max(rlo, .001), lo)]
        B = [self.P(*p) for p in self._ring3(axis, c, max(rhi, .001), hi)]
        body = f'<polygon class="{side} e" points="{self._ps(_hull(A + B))}"/>'
        if rhi > .01:
            body += f'<polygon class="{cap or endc} e" points="{self._ps(B)}"/>'
            for rr, rc in rings:
                body += f'<polygon class="{rc}" points="{self._ps(self.P(*p) for p in self._ring3(axis, c, rr, hi))}"/>'
        mid = {"z": (c[0], c[1], (lo + hi) / 2), "y": (c[0], (lo + hi) / 2, c[1]), "x": ((lo + hi) / 2, c[0], c[1])}[axis]
        self.add(sum(mid) if key is None else key, self._wrap(body, cls, part))
        return mid

    def ball(self, c, r, cls="", part=None, key=None, fc="ft"):
        x, y = self.P(*c)
        R = r * self.k * math.sqrt(1.5)
        self.P(c[0] - r, c[1] - r, c[2] + r * 1.4)
        self.P(c[0] + r, c[1] + r, c[2] - r * 1.4)
        self.add(sum(c) if key is None else key, self._wrap(f'<circle class="{fc} e" cx="{x:.1f}" cy="{y:.1f}" r="{R:.1f}"/>', cls, part))

    # --- flat marks, shadow, ground
    def flat(self, pts, cls, key=None, part=None):
        """A flat polygon. cls: fd (dark fill), tex (the dashed-hatch 'not known' fill), sh (shadow), gp (ground), ln, ..."""
        C = _mul(tuple(sum(p[i] for p in pts) for i in range(3)), 1 / len(pts))
        k = sum(C) + .01 if key is None else key
        q = [self.P(*p) for p in pts]
        self.add(k, self._wrap(f'<polygon class="{cls}" points="{self._ps(q)}"/>', "", part))

    def disc(self, axis, c, r, a, cls, key=None, part=None):
        self.flat(self._ring3(axis, c, r, a), cls, key, part)

    def shadow(self, x, y, w, d, dx=.8, dy=.8):
        """The hatched ground shadow, cast down and to the right. Always painted first."""
        sp, self.sp = self.sp, None
        self.flat([(x + dx, y + dy, 0), (x + w + dx, y + dy, 0), (x + w + dx, y + d + dy, 0), (x + dx, y + d + dy, 0)], "sh", key=-1e9)
        self.sp = sp

    def ground(self, x0=None, y0=None, x1=None, y1=None, z=None, pad=1.0):
        """A hairline ground plane under the drawing (by default round everything drawn at its lowest level)."""
        if x0 is None:
            z = min(p[2] for p in self.p3) if z is None else z
            low = [p for p in self.p3 if p[2] <= z + .3] or self.p3
            x0, x1 = min(p[0] for p in low) - pad, max(p[0] for p in low) + pad
            y0, y1 = min(p[1] for p in low) - pad, max(p[1] for p in low) + pad
        z = 0 if z is None else z
        sp, self.sp = self.sp, None
        self.flat([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], "gp", key=-2e9)
        self.sp = sp

    def line(self, a, b, cls="ln", key=None):
        (x0, y0), (x1, y1) = self.P(*a), self.P(*b)
        self.add(sum(_mul(_add(a, b), .5)) + .02 if key is None else key, f'<path class="{cls}" d="M{x0:.1f} {y0:.1f}L{x1:.1f} {y1:.1f}"/>')

    def path(self, pts, cls="ln", key=None):
        q = [self.P(*p) for p in pts]
        C = _mul(tuple(sum(p[i] for p in pts) for i in range(3)), 1 / len(pts))
        self.add(sum(C) + .02 if key is None else key, f'<path class="{cls}" d="M' + " L".join(f"{a:.1f} {b:.1f}" for a, b in q) + '"/>')

    def tube(self, pts, r, key=None, cls="", part=None):
        """A bent tube: an ink stroke with a lighter one inside, so it reads as an outlined round bar."""
        q = [self.P(*p) for p in pts]
        R = r * self.k * math.sqrt(1.5)
        for a, b in q:
            self.pts += [(a - R, b - R), (a + R, b + R)]
        d = "M" + " L".join(f"{a:.1f} {b:.1f}" for a, b in q)
        C = _mul(tuple(sum(p[i] for p in pts) for i in range(3)), 1 / len(pts))
        self.add(sum(C) if key is None else key, self._wrap(f'<path class="tb tb-o" d="{d}" stroke-width="{2 * R + 2.5:.1f}"/><path class="tb tb-i" d="{d}" stroke-width="{2 * R:.1f}"/>', cls, part))

    def raw(self, key, svg):
        self.add(key, svg)

    # --- output
    def svg(self, title, cls="dk", pad=6, extra="", width=None, after=""):
        if self.gp and not any('class="gp"' in t for _, _, t in self.items):
            self.ground()
        body = "".join(s for _, _, s in sorted(self.items, key=lambda t: (t[0], t[1])))
        xs, ys = [p[0] for p in self.pts], [p[1] for p in self.pts]
        x0, y0 = min(xs) - pad, min(ys) - pad
        w, h = max(xs) - x0 + pad, max(ys) - y0 + pad
        wa = f' width="{w:.0f}" height="{h:.0f}"' if width == "natural" else ""
        return (f'<svg class="{cls}" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}"{wa} role="img" aria-label="{_a(title)}">'
                f"<title>{escape(title)}</title>{extra}{body}{after}</svg>")
