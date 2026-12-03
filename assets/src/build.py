"""Draws the profile README's SVGs in the jaymee.dev drawing-sheet style.

    python -m pip install fonttools brotli
    python assets/src/build.py

Fonts (Archivo, IBM Plex Mono; SIL Open Font License) are subset and embedded
in each SVG, so the type looks the same on every machine. Project pictures in
img/ are 960x480 crops, embedded as WebP. Edit the data below and re-run.
"""

import base64
import io
import math
import re
import sys
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

SRC = Path(__file__).resolve().parent
OUT = SRC.parent

INK, CHAR = "#0b0b0a", "#181816"
PAPER, DIM, GREY, GREY2 = "#ece8df", "#b9b4aa", "#8f8a81", "#5f5c57"
RULE, RULE_STRONG = "rgba(236,232,223,.12)", "rgba(236,232,223,.3)"
SIGNAL = "#ff4f00"

FONTS = {
    "cond": "Archivo-Condensed-800.ttf",  # display, wdth 62 / wght 800
    "narrow": "Archivo-Narrow-800.ttf",  # card titles, wdth 75 / wght 800
    "body": "Archivo-400.ttf",
    "bodym": "Archivo-500.ttf",
    "mono": "PlexMono-Regular.ttf",
    "monom": "PlexMono-Medium.ttf",
}
_fonts = {k: TTFont(SRC / "fonts" / f) for k, f in FONTS.items()}
_cmaps = {k: f.getBestCmap() for k, f in _fonts.items()}

SHEETS = 5
REV = "Rev 26.1"

CSS = """
text{font-kerning:normal}
.cond{font-family:JFcond}.narrow{font-family:JFnarrow}.body{font-family:JFbody}
.bodym{font-family:JFbodym}.mono{font-family:JFmono}.monom{font-family:JFmonom}
@media (prefers-reduced-motion:no-preference){
.dr{stroke-dasharray:1;animation:dr 1.1s cubic-bezier(.65,0,.35,1) both}
.rise{transform-box:fill-box;animation:rise 1s cubic-bezier(.16,1,.3,1) both}
.meas{transform-box:fill-box;animation:meas .7s cubic-bezier(.16,1,.3,1) both}
.wipe{transform-box:fill-box;transform-origin:0 0;animation:wipe 1.2s cubic-bezier(.65,0,.35,1) both}
.growx{transform-box:fill-box;transform-origin:0 50%;animation:wipe 1s cubic-bezier(.65,0,.35,1) both}
.spin{animation:spin 90s linear infinite}
.spinr{animation:spin 140s linear infinite reverse}
.blink{animation:blink 2.4s ease-in-out infinite}
.plot{animation:plot 9s cubic-bezier(.65,0,.35,1) infinite}
}
@keyframes dr{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes rise{from{transform:translateY(105%)}}
@keyframes meas{from{opacity:0;transform:translateX(-10px)}}
@keyframes wipe{from{transform:scaleX(0)}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes blink{0%,55%,100%{opacity:1}75%{opacity:.15}}
"""


def width(s, font, size, ls=0.0):
    """Advance width of s in px (no kerning), plus letter-spacing in em."""
    f = _fonts[font]
    upm = f["head"].unitsPerEm
    hmtx, cmap = f["hmtx"], _cmaps[font]
    units = sum(hmtx[cmap[ord(c)]][0] for c in s if ord(c) in cmap)
    return units / upm * size + ls * size * len(s)


def wrap(s, font, size, maxw, ls=0.0):
    lines, cur = [], ""
    for word in s.split():
        test = f"{cur} {word}".strip()
        if cur and width(test, font, size, ls) > maxw:
            lines.append(cur)
            cur = word
        else:
            cur = test
    return lines + [cur]


def delay(d):
    return f' style="animation-delay:{d:.2f}s"' if d else ""


class Svg:
    def __init__(self, w, h, title, desc=""):
        self.w, self.h, self.title, self.desc = w, h, title, desc
        self.parts, self.defs = [], []
        self.used = {k: set(" ") for k in FONTS}
        # Transparent space beside the sheet, so a pair of 50%-wide cards lines
        # up with the full-width sheets: gutter is the extra width, gx the shift.
        self.gutter = self.gx = 0
        self._ids = 0

    def id(self, p="i"):
        self._ids += 1
        return f"jf-{p}{self._ids}"

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, font="mono", size=12, fill=PAPER, anchor="start",
             ls=0.0, upper=False, cls="", d=0, fit=None, extra="", ws=0.0):
        s = s.upper() if upper else s
        self.used[font].update(s)
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        l = f' letter-spacing="{ls * size:.2f}"' if ls else ""
        f = f' textLength="{fit:.1f}" lengthAdjust="spacingAndGlyphs"' if fit else ""
        f += f' word-spacing="{ws * size:.1f}"' if ws else ""
        c = f"{font} {cls}".strip()
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" class="{c}" font-size="{size}" '
                 f'fill="{fill}"{a}{l}{f}{delay(d)}{extra}>{escape(s)}</text>')

    def label(self, x, y, s, fill=GREY, size=11, anchor="start", d=0, cls="", font="mono"):
        self.text(x, y, s, font, size, fill, anchor, ls=0.08, upper=True, d=d, cls=cls)

    def line(self, x1, y1, x2, y2, stroke=RULE_STRONG, sw=1, d=None, extra=""):
        anim = f' class="dr" pathLength="1"{delay(d)}' if d is not None else ""
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                 f'stroke="{stroke}" stroke-width="{sw}"{anim}{extra}/>')

    def frame(self):
        self.add(f'<rect width="{self.w}" height="{self.h}" fill="{INK}"/>')
        self.add(f'<rect x=".5" y=".5" width="{self.w - 1}" height="{self.h - 1}" '
                 f'fill="none" stroke="{RULE_STRONG}"/>')
        for x, y in [(14, 14), (self.w - 14, 14), (14, self.h - 14), (self.w - 14, self.h - 14)]:
            self.reg(x, y)

    def reg(self, x, y, r=4.5, stroke=GREY2):
        self.add(f'<g stroke="{stroke}" fill="none" stroke-width="1">'
                 f'<circle cx="{x}" cy="{y}" r="{r}"/>'
                 f'<path d="M{x - r * 2} {y}H{x + r * 2}M{x} {y - r * 2}V{y + r * 2}"/></g>')

    def strip(self, no, title, right, y=34, x0=32):
        """Sheet title strip: SHEET 0n / 05 — TITLE ........ right."""
        lead = f"Sheet {no} / {SHEETS:02d}"
        self.label(x0, y, lead, fill=PAPER, font="monom")
        lw = width(lead.upper(), "monom", 11, 0.08)
        self.label(x0 + lw + 10, y, f"— {title}")
        self.label(self.w - x0, y, right, anchor="end")
        self.line(x0, y + 12, self.w - x0, y + 12, RULE_STRONG, d=0.05)

    def dim(self, x1, x2, y, text, d=0.0, stroke=GREY, fill=PAPER, size=11):
        """Dimension line with end ticks and a centred value."""
        tw = width(text.upper(), "mono", size, 0.08) + 18
        cx = (x1 + x2) / 2
        self.line(x1, y - 7, x1, y + 7, stroke, d=d)
        self.line(x2, y - 7, x2, y + 7, stroke, d=d)
        self.line(cx - tw / 2, y, x1, y, stroke, d=d + 0.1)
        self.line(cx + tw / 2, y, x2, y, stroke, d=d + 0.1)
        for x, s in [(x1, 1), (x2, -1)]:
            self.add(f'<path d="M{x} {y}l{8 * s} -3v6z" fill="{stroke}" class="meas"{delay(d + 0.6)}/>')
        self.label(cx, y + size * 0.36, text, fill=fill, size=size, anchor="middle",
                   cls="meas", d=d + 0.7)

    def grain(self):
        fid = self.id("g")
        self.defs.append(
            f'<filter id="{fid}" x="0" y="0" width="100%" height="100%">'
            f'<feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" stitchTiles="stitch"/>'
            f'<feColorMatrix values="0 0 0 0 .93 0 0 0 0 .91 0 0 0 0 .87 0 0 0 .9 0"/></filter>')
        self.add(f'<rect width="{self.w}" height="{self.h}" filter="url(#{fid})" opacity=".05" '
                 f'style="mix-blend-mode:screen" pointer-events="none"/>')

    def _font_faces(self):
        faces = []
        for k, chars in self.used.items():
            if chars == {" "}:
                continue
            opts = subset.Options()
            opts.flavor = "woff2"
            opts.layout_features = ["kern", "liga", "calt", "tnum"]
            opts.drop_tables += ["meta", "DSIG"]
            f = TTFont(SRC / "fonts" / FONTS[k])
            ss = subset.Subsetter(opts)
            ss.populate(text="".join(chars))
            ss.subset(f)
            buf = io.BytesIO()
            f.flavor = "woff2"
            f.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode()
            faces.append(f"@font-face{{font-family:JF{k};src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
        return "".join(faces)

    def save(self, name, out=OUT):
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w + self.gutter} {self.h}" '
            f'width="{self.w + self.gutter}" height="{self.h}" role="img" aria-labelledby="jf-t jf-d">'
            f'<title id="jf-t">{escape(self.title)}</title><desc id="jf-d">{escape(self.desc)}</desc>'
            f'<defs><style>{self._font_faces()}{CSS}</style>{"".join(self.defs)}</defs>'
            + f'<g transform="translate({self.gx} 0)">' + "".join(self.parts) + "</g></svg>"
        )
        (Path(out) / name).write_text(svg, encoding="utf-8")
        print(f"{name:28} {len(svg) / 1024:7.1f} KB")


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.cos(a), cy + r * math.sin(a)


# ---------------------------------------------------------------- Sheet 01


def hero():
    W, H = 960, 560
    s = Svg(W, H, "Jamie Fairweather, full-stack developer",
            "A drawing sheet with the name Jamie Fairweather set large, beside an animated "
            "construction drawing of circles, arcs and dimension lines.")
    s.frame()
    s.strip("01", "General arrangement", "github.com/Jamie-Fairweather")

    # Rulers along the top and left edge.
    ticks = []
    for i, x in enumerate(range(32, W - 31, 8)):
        ticks.append(f"M{x} 46v{6 if i % 10 == 0 else 3}")
    for i, y in enumerate(range(54, H - 80, 8)):
        ticks.append(f"M32 {y}h{6 if i % 10 == 0 else 3}")
    s.add(f'<path d="{"".join(ticks)}" stroke="{GREY2}" stroke-width="1"/>')

    # ---- Construction drawing (right). Drawn before the name so the type sits over it.
    cx, cy = 706, 214
    s.add(f'<g fill="none" stroke-width="1">')
    # Centre lines, long-dash-dot like a real drawing.
    s.add(f'<path d="M{cx - 210} {cy}H{cx + 222}M{cx} {cy - 170}V{cy + 214}" stroke="{GREY2}" '
          f'stroke-dasharray="18 4 2 4"/>')
    # Diagonal construction lines.
    for a in (-30, 30, 210, 150):
        x2, y2 = polar(cx, cy, 196, a)
        s.line(cx, cy, x2, y2, RULE_STRONG, d=0.5)
    # Protractor ring, slowly turning.
    rt = []
    for i in range(120):
        x1, y1 = polar(cx, cy, 176, i * 3)
        x2, y2 = polar(cx, cy, 176 - (10 if i % 10 == 0 else 5 if i % 5 == 0 else 3), i * 3)
        rt.append(f"M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}")
    s.add(f'<g class="spin" style="transform-origin:{cx}px {cy}px">'
          f'<circle cx="{cx}" cy="{cy}" r="176" stroke="{RULE_STRONG}"/>'
          f'<path d="{"".join(rt)}" stroke="{GREY}"/></g>')
    # Dashed counter-turning ring.
    s.add(f'<g class="spinr" style="transform-origin:{cx}px {cy}px">'
          f'<circle cx="{cx}" cy="{cy}" r="148" stroke="{GREY2}" stroke-dasharray="2 6"/></g>')
    # Main circles, drawn on.
    for r, d, col in [(124, 0.3, PAPER), (82, 0.55, RULE_STRONG), (40, 0.8, GREY)]:
        s.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke="{col}" class="dr" pathLength="1" '
              f'transform="rotate(-90 {cx} {cy})"{delay(d)}/>')
    # Square and hexagon, inscribed.
    sq = " ".join(f"{x:.1f},{y:.1f}" for x, y in (polar(cx, cy, 124, a) for a in (45, 135, 225, 315)))
    s.add(f'<polygon points="{sq}" stroke="{GREY2}" class="dr" pathLength="1"{delay(0.9)}/>')
    hx = " ".join(f"{x:.1f},{y:.1f}" for x, y in (polar(cx, cy, 82, a) for a in range(-90, 270, 60)))
    s.add(f'<polygon points="{hx}" stroke="{GREY}" class="dr" pathLength="1"{delay(1.1)}/>')
    s.add("</g>")

    # The one orange accent: an arc that a plotter head keeps redrawing.
    r, a0, a1 = 124, -150, -30
    x0, y0 = polar(cx, cy, r, a0)
    x1, y1 = polar(cx, cy, r, a1)
    s.defs.append(
        "<style>@media (prefers-reduced-motion:no-preference){"
        f".arc{{stroke-dasharray:1;animation:arc 9s cubic-bezier(.65,0,.35,1) infinite}}"
        f"@keyframes arc{{0%{{stroke-dashoffset:1}}35%,80%{{stroke-dashoffset:0}}100%{{stroke-dashoffset:-1}}}}"
        f"@keyframes plot{{0%{{transform:rotate(0deg)}}35%,80%{{transform:rotate(120deg)}}100%{{transform:rotate(240deg)}}}}"
        "}</style>")
    s.add(f'<path d="M{x0:.1f} {y0:.1f}A{r} {r} 0 0 1 {x1:.1f} {y1:.1f}" fill="none" stroke="{SIGNAL}" '
          f'stroke-width="2.5" pathLength="1" class="arc"/>')
    hx0, hy0 = polar(cx, cy, r, a0)
    s.add(f'<g class="plot" style="transform-origin:{cx}px {cy}px">'
          f'<circle cx="{hx0:.1f}" cy="{hy0:.1f}" r="5" fill="{INK}" stroke="{SIGNAL}" stroke-width="1.5"/>'
          f'<path d="M{hx0 - 12:.1f} {hy0:.1f}h24M{hx0:.1f} {hy0 - 12:.1f}v24" stroke="{SIGNAL}" stroke-width="1"/></g>')
    # Angle annotation for the arc.
    s.label(cx + 8, cy - 124 - 10, "120°", fill=SIGNAL, cls="meas", d=1.4)
    # Radius dimension with leader.
    lx, ly = polar(cx, cy, 124, 30)
    s.line(cx, cy, lx, ly, GREY, d=1.2)
    s.add(f'<path d="M{lx:.1f} {ly:.1f}l-9 -1.5l3.5 -5z" fill="{GREY}" '
          f'transform="rotate(30 {lx:.1f} {ly:.1f}) rotate(-30 {lx:.1f} {ly:.1f})" class="meas"{delay(1.6)}/>')
    s.label(lx + 10, ly + 14, "R 124", fill=PAPER, cls="meas", d=1.7)
    # Balloons (numbered callouts) with leaders.
    for n, (bx, by), (tx, ty), d in [
        (1, (cx + 214, cy - 128), polar(cx, cy, 124, -40), 1.8),
        (2, (cx - 214, cy - 128), polar(cx, cy, 82, -150), 1.95),
    ]:
        s.line(bx, by, tx, ty, GREY2, d=d)
        s.add(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="2.5" fill="{GREY}" class="meas"{delay(d + 0.4)}/>')
        s.add(f'<circle cx="{bx}" cy="{by}" r="12" fill="{INK}" stroke="{PAPER}" class="meas"{delay(d + 0.3)}/>')
        s.text(bx, by + 4, str(n), "monom", 11, PAPER, "middle", cls="meas", d=d + 0.35)
    # Centre point.
    s.reg(cx, cy, 3, PAPER)
    # Point labels.
    s.label(cx + 8, cy - 8, "0,0", fill=GREY, size=10)

    # ---- The name.
    x0n, x1n = 40, W - 40
    size = (x1n - x0n) / (width("FAIRWEATHER", "cond", 1, -0.035))
    cap = 0.71 * size
    base2 = 448
    base1 = base2 - size * 0.82
    for i, (word, base) in enumerate([("JAMIE", base1), ("FAIRWEATHER", base2)]):
        cid = s.id("c")
        s.defs.append(f'<clipPath id="{cid}"><rect x="0" y="{base - cap - 6:.1f}" width="{W}" '
                      f'height="{cap + 12:.1f}"/></clipPath>')
        fit = (x1n - x0n) if word == "FAIRWEATHER" else None
        s.add(f'<g clip-path="url(#{cid})">')
        s.text(x0n - 4, base, word, "cond", round(size, 1), PAPER, ls=-0.035, cls="rise",
               d=0.15 + i * 0.15, fit=fit)
        s.add("</g>")

    # Notes beside JAMIE.
    nx, ny = 48, 84
    s.label(nx, ny, "Fig. 1", fill=PAPER, font="monom", cls="meas", d=0.9)
    for i, t in enumerate(["Full-stack developer", "London, UK", "Screen to pipeline"]):
        s.label(nx, ny + 18 + i * 16, t, cls="meas", d=1.0 + i * 0.08)

    # Overall dimension under the name.
    s.dim(x0n, x1n, 476, "14 years writing code · 2012 – 2026", d=1.0)

    # Title block.
    ty = 500
    cells = [("Drawn", "J. Fairweather"), ("Title", "Full-stack developer"), ("Scale", "1 : 1"),
             ("Rev", "26.1"), ("Date", "2026"), ("Status", "Issued")]
    s.line(16, ty, W - 16, ty, RULE_STRONG, d=0.6)
    weights = [1.3, 1.6, 0.8, 0.8, 0.8, 1.0]
    xs = [16 + (W - 32) * sum(weights[:i]) / sum(weights) for i in range(len(cells))]
    for i, (k, v) in enumerate(cells):
        x = xs[i]
        if i:
            s.line(x, ty, x, H - 16, RULE_STRONG, d=0.8)
        s.label(x + 16, ty + 20, k, size=10)
        if k == "Status":
            s.add(f'<circle cx="{x + 20}" cy="{ty + 38}" r="4" fill="{SIGNAL}" class="blink"/>')
            s.label(x + 32, ty + 42, v, fill=SIGNAL, size=12, font="monom")
        else:
            s.label(x + 16, ty + 42, v, fill=PAPER, size=12, font="monom")
    s.grain()
    s.save("hero.svg")


# ---------------------------------------------------------------- Sheet 02

PHASES = [("Self-taught", 2012, 2018, 0), ("College", 2018, 2020, 0),
          ("University", 2020, 2023, 0), ("Work", 2022, None, 1)]
NOW = 2026

ABOUT = [
    "By day I build the software a whole company runs on: its customer portal, its admin "
    "portal, its mobile apps and the APIs other systems plug into, mostly in C# and .NET. "
    "At home I switch stacks: TypeScript, React and Rust.",
    "I enjoy every layer of a product: the screens people use and the dashboards they read, "
    "the APIs, databases and integrations behind them, and the pipelines that get it all live. "
    "I plan first, then prototype and test until I know what works. I measure performance "
    "instead of guessing, and I automate the boring parts.",
]


def notes():
    W = 960
    col_w, lh, top = (W - 32 - 48) / 2 - 24, 25, 360
    cols = [wrap(t, "body", 16, col_w) for t in ABOUT]
    H = int(top + max(len(c) for c in cols) * lh + 24)
    s = Svg(W, H, "General notes: 14 years writing code",
            "A timeline from 2012 to 2026: self-taught 2012 to 2018, college 2018 to 2020, "
            "university 2020 to 2023, and work from 2022 to now. " + " ".join(ABOUT))
    s.frame()
    s.strip("02", "General notes", "How Jamie builds software")

    # Big figure.
    cid = s.id("c")
    s.defs.append(f'<clipPath id="{cid}"><rect x="0" y="66" width="260" height="140"/></clipPath>')
    s.add(f'<g clip-path="url(#{cid})">')
    s.text(30, 196, "14", "cond", 176, PAPER, ls=-0.035, cls="rise", d=0.1)
    s.add("</g>")
    s.label(36, 226, "Years writing code", fill=PAPER, font="monom", cls="meas", d=0.6)
    s.label(36, 244, "2012 → now", cls="meas", d=0.7)

    # Timeline.
    X0, X1 = 270, W - 40
    sx = lambda yr: X0 + (yr - 2012) / (NOW - 2012) * (X1 - X0)
    rows = {0: 126, 1: 178}
    for i, (name, a, b, row) in enumerate(PHASES):
        y = rows[row]
        x1, x2 = sx(a), sx(b or NOW)
        cur = b is None
        col = SIGNAL if cur else PAPER
        d = 0.3 + i * 0.25
        s.line(x1, y - 6, x1, y + 6, col, d=d)
        s.line(x1, y, x2, y, col, 2 if cur else 1, d=d + 0.1)
        if cur:
            s.add(f'<circle cx="{x2:.1f}" cy="{y}" r="5" fill="{SIGNAL}" class="blink"/>')
        else:
            s.line(x2, y - 6, x2, y + 6, col, d=d + 0.3)
        s.text(x1 + 6, y - 12, name, "bodym", 15, col, cls="meas", d=d + 0.4)
        yrs = f"{a} – {b}" if b else f"{a} – now"
        s.label(x1 + 6, y + 20, yrs, fill=GREY, size=10, cls="meas", d=d + 0.5)

    # Axis.
    ay = 222
    s.line(X0, ay, X1, ay, RULE_STRONG, d=0.2)
    t = "".join(f"M{sx(y):.1f} {ay}v{8 if y in (2012, 2018, 2020, 2022, 2023, 2026) else 4}"
                for y in range(2012, NOW + 1))
    s.add(f'<path d="{t}" stroke="{GREY}"/>')
    for y in (2012, 2018, 2020, 2022, 2023, 2026):
        s.label(sx(y), ay + 22, f"’{y % 100:02d}", anchor="middle", fill=PAPER if y == NOW else GREY)
    s.dim(X0, X1, 268, "14 years", d=1.2)

    # The notes themselves, two columns.
    s.line(16, 300, W - 16, 300, RULE_STRONG, d=0.6)
    s.line(W / 2, 300, W / 2, H - 16, RULE, d=0.8)
    for c, lines in enumerate(cols):
        x = 40 + c * (W / 2 - 16)
        s.label(x, 328, f"Note {c + 1}", fill=PAPER, font="monom", size=10, cls="meas", d=0.8 + c * 0.1)
        for i, line in enumerate(lines):
            s.text(x, top + i * lh, line, "body", 16, DIM if c else PAPER, cls="meas",
                   d=0.9 + c * 0.15 + i * 0.04)
    s.grain()
    s.save("notes.svg")


def record(src, dst):
    """FIG. 2.2: wraps the contribution snake (from Platane/snk) in a sheet.

    Run by .github/workflows/record.yml after the snake is drawn.
    """
    snake = Path(src).read_text(encoding="utf-8")
    vb = re.search(r'viewBox="([^"]+)"', snake).group(1)
    _, _, sw, sh = (float(v) for v in vb.split())
    W = 960
    iw = W - 80
    ih = iw * sh / sw
    H = int(64 + ih + 72)
    s = Svg(W, H, "Contribution record",
            "A snake eating Jamie's GitHub contributions for the past year.")
    s.frame()
    s.strip("02", "General notes", "Fig. 2.2 · Contribution record")
    inner = re.sub(r"^<svg[^>]*>", "", snake.strip())
    s.add(f'<svg x="40" y="64" width="{iw:.1f}" height="{ih:.1f}" viewBox="{vb}">{inner}')
    fy = H - 44
    s.line(16, fy, W - 16, fy, RULE_STRONG)
    s.label(32, fy + 26, "Fig. 2.2", fill=PAPER, font="monom")
    s.label(100, fy + 26, "Every contribution in the last year, eaten in order")
    s.label(W - 32, fy + 26, "Redrawn daily", anchor="end")
    s.grain()
    s.save(Path(dst).name, Path(dst).parent)


# ---------------------------------------------------------------- Sheet 03


def section_head(no, title, heading, right, h=128, base=None):
    W = 960
    base = base or h - 30
    s = Svg(W, h, heading, f"Sheet {no}: {heading}.")
    s.frame()
    s.strip(no, title, right)
    cid = s.id("c")
    size = 74
    s.defs.append(f'<clipPath id="{cid}"><rect x="0" y="{base - 2 - size * 0.74:.1f}" width="{W}" '
                  f'height="{size * 0.74 + 4:.1f}"/></clipPath>')
    s.add(f'<g clip-path="url(#{cid})">')
    s.text(28, base, heading, "cond", size, PAPER, ls=-0.03, upper=True, cls="rise", d=0.1, ws=0.14)
    s.add("</g>")
    return s


PROJECTS = [
    dict(code="P-01", slug="open-gen-studio", title="Open Gen Studio", year="2026",
         tagline="AI images on your own graphics card, without the setup.",
         platform="Windows desktop app", medium="Rust · TypeScript · Tauri 2",
         status="in-development", version="0.2.2", fig="The studio, mid-generation",
         source=True, link="opengen.studio"),
    dict(code="P-02", slug="kerb", title="KERB", year="2026",
         tagline="Assetto Corsa tracks, rebuilt as BeamNG.drive levels.",
         platform="Windows command-line tool", medium="TypeScript · Bun",
         status="released", version="1.1.2", fig="A converted track, in BeamNG.drive",
         source=False, link="kerb.jaymee.dev"),
    dict(code="P-03", slug="turbolinks", title="Turbolinks", year="2026",
         tagline="Short links for teams, with the click data behind them.",
         platform="Web app", medium="NestJS · ZenStack · PostgreSQL",
         status="built", version=None, fig="The workspace dashboard",
         source=False, link="jaymee.dev/work/turbolinks"),
    dict(code="P-04", slug="scrivon", title="Scrivon", year="2026",
         tagline="Mermaid diagrams and Markdown, on your own machine.",
         platform="Windows desktop app", medium="TypeScript · Rust · Tauri 2",
         status="released", version="1.6.1", fig="Markdown and diagrams, previewed live",
         source=True, link="github.com/Jamie-Fairweather/scrivon"),
    dict(code="P-05", slug="beam-fx", title="beam-fx", year="2026",
         tagline="Rain that lands, beads up and runs off any car in BeamNG.drive.",
         platform="BeamNG.drive mod", medium="Lua · HLSL · Vue",
         status="in-development", version=None, fig="Beads on the windscreen",
         source=False, link="jaymee.dev/work/beam-fx"),
    dict(code="P-06", slug="structa", title="Structa", year="2026",
         tagline="Turns a JSON description of a diagram into a clean SVG or PNG.",
         platform="Command-line tool for AI agents", medium="TypeScript · Node · ELK",
         status="released", version="1.0.0", fig="How Structa works, drawn by Structa",
         source=True, link="github.com/Jamie-Fairweather/Structa"),
]

STATUS = {"released": "Released", "in-development": "In development", "built": "Built"}


def card(p, n):
    W, H = 480, 566
    s = Svg(W, H, f"{p['code']} {p['title']}: {p['tagline']}",
            f"{p['platform']}. {p['medium']}. Status: {STATUS[p['status']]}.")
    s.frame()
    x0 = 24
    s.label(x0, 34, f"{p['code']} · Exhibit", fill=PAPER, font="monom")
    s.label(W - x0, 34, p["year"], anchor="end")
    s.line(x0, 46, W - x0, 46, RULE_STRONG, d=0.05)

    # Picture plate, wiped in.
    px, py, pw, ph = x0, 60, W - 2 * x0, (W - 2 * x0) / 2
    img = base64.b64encode((SRC / "img" / f"{p['slug']}.webp").read_bytes()).decode()
    cid = s.id("c")
    s.defs.append(f'<clipPath id="{cid}"><rect x="{px}" y="{py}" width="{pw}" height="{ph}" '
                  f'class="wipe" style="animation-delay:.15s"/></clipPath>')
    s.add(f'<image href="data:image/webp;base64,{img}" x="{px}" y="{py}" width="{pw}" height="{ph}" '
          f'preserveAspectRatio="xMidYMid slice" clip-path="url(#{cid})"/>')
    s.add(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" fill="none" stroke="{RULE_STRONG}"/>')
    # Corner crop marks on the plate.
    m = 10
    cm = "".join(f"M{x} {y + m * sy}V{y}H{x + m * sx}" for x, y, sx, sy in
                 [(px - 6, py - 6, 1, 1), (px + pw + 6, py - 6, -1, 1),
                  (px - 6, py + ph + 6, 1, -1), (px + pw + 6, py + ph + 6, -1, -1)])
    s.add(f'<path d="{cm}" fill="none" stroke="{PAPER}" stroke-width="1"/>')
    cap_y = py + ph + 26
    s.label(x0, cap_y, f"Fig. {n}.1  {p['fig']}", size=11)

    # Title, fitted if long.
    ty = cap_y + 62
    tsize = 54
    tw = width(p["title"].upper(), "narrow", tsize, -0.02)
    fit = (W - 2 * x0) if tw > W - 2 * x0 else None
    cid = s.id("c")
    s.defs.append(f'<clipPath id="{cid}"><rect x="0" y="{ty - tsize * 0.74:.1f}" width="{W}" '
                  f'height="{tsize * 0.74 + 4:.1f}"/></clipPath>')
    s.add(f'<g clip-path="url(#{cid})">')
    s.text(x0 - 2, ty, p["title"], "narrow", tsize, PAPER, ls=-0.02, upper=True, cls="rise",
           d=0.35, fit=fit)
    s.add("</g>")

    # Tagline.
    yy = ty + 30
    for i, line in enumerate(wrap(p["tagline"], "body", 17, W - 2 * x0)):
        s.text(x0, yy + i * 23, line, "body", 17, DIM, cls="meas", d=0.6 + i * 0.05)

    # Spec rows.
    ry = H - 30 - 3 * 30 - 8
    st = STATUS[p["status"]] + (f" · v{p['version']}" if p["version"] else "")
    rows = [("Platform", p["platform"], PAPER), ("Medium", p["medium"], PAPER), ("Status", st, None)]
    for i, (k, v, col) in enumerate(rows):
        y = ry + i * 30
        s.line(x0, y, W - x0, y, RULE, d=0.5 + i * 0.1)
        s.label(x0, y + 20, k, size=10)
        vx = x0 + 96
        if k == "Status":
            live = p["status"] == "released"
            if live:
                s.add(f'<circle cx="{vx + 4}" cy="{y + 16}" r="4" fill="{SIGNAL}" class="blink"/>')
            elif p["status"] == "built":
                s.add(f'<circle cx="{vx + 4}" cy="{y + 16}" r="4" fill="{GREY}"/>')
            else:
                s.add(f'<circle cx="{vx + 4}" cy="{y + 16}" r="3.5" fill="none" stroke="{PAPER}"/>')
            s.label(vx + 16, y + 20, v, fill=SIGNAL if live else PAPER, size=11, font="monom")
        else:
            s.text(vx, y + 20, v, "body", 14, col)
    fy = H - 38
    s.line(x0, fy, W - x0, fy, RULE_STRONG, d=0.8)
    s.label(x0, fy + 22, "Source ↗" if p["source"] else "Source private", size=10,
            fill=PAPER if p["source"] else GREY)
    s.label(W - x0, fy + 22, p["link"] + " ↗", size=10, anchor="end", fill=PAPER)
    s.grain()
    s.gutter = 8
    s.gx = 0 if n % 2 else 8  # odd cards sit on the left, even on the right
    s.save(f"work-{p['code'].lower()}.svg")


# ---------------------------------------------------------------- Sheet 04

PARTS = [
    [("LNG", "Languages", [(1, "TypeScript"), (2, "C#"), (3, "Rust"), (4, "Lua / LuaJIT"),
                           (5, "HLSL"), (6, "Python")]),
     ("APP", "Desktop & mobile", [(1, "Tauri 2"), (2, "WebView2"), (3, "WPF / XAML"),
                                  (4, "React Native + Expo")]),
     ("AI", "", [(1, "ComfyUI"), (3, "Claude Code")])],
    [("FRN", "Frontend", [(1, "React"), (2, "Next.js"), (3, "Blazor + MudBlazor"),
                          (4, "Tailwind CSS"), (5, "Base UI / coss ui"), (6, "shadcn/ui"),
                          (7, "TanStack Query"), (14, "Vue"), (15, "GSAP")]),
     ("TST", "Testing", [(1, "Vitest"), (2, "NUnit + Coverlet"), (5, "busted")])],
    [("BKD", "Backend & data", [(1, ".NET / ASP.NET Core"), (2, "NestJS"), (3, "Fastify"),
                                (4, "SignalR"), (5, "oRPC"), (6, "tRPC"), (9, "SQL Server"),
                                (10, "PostgreSQL"), (11, "SQLite"), (13, "EF Core + Dapper"),
                                (14, "ZenStack"), (17, "Clerk")])],
    [("OPS", "Tooling & infra", [(1, "Bun"), (2, "Turborepo"), (3, "Docker"), (4, "Dokploy"),
                                 (5, "Azure"), (6, "GitHub Actions"), (9, "Specta")]),
     ("GAM", "Games & modding", [(1, "BeamNG.drive"), (2, "Assetto Corsa KN5"),
                                 (3, "DDS / BC7"), (5, "DirectX Shader Compiler")])],
]


def parts():
    W = 960
    lh, gap = 25, 22
    col_h = [sum(lh * (len(items) + 1) + gap for _, _, items in col) for col in PARTS]
    body_top = 196
    H = int(body_top + max(col_h) - gap + 30)
    total = sum(len(items) for col in PARTS for _, _, items in col)
    s = section_head("04", "Technical index", "Schedule of parts",
                     f"{total} of 67 parts · full index at jaymee.dev", h=H, base=122)
    s.desc = "The languages, frameworks and tools Jamie uses, by category: " + "; ".join(
        f"{label or code}: " + ", ".join(n for _, n in items) for col in PARTS for code, label, items in col)
    # Column header row.
    s.label(W - 32, 104, "Cut A–A · 8 categories", anchor="end", cls="meas", d=0.5)
    s.label(W - 32, 122, "Everything listed is in use", anchor="end", fill=PAPER, cls="meas", d=0.6)
    s.line(16, body_top - 40, W - 16, body_top - 40, RULE_STRONG, d=0.3)
    cw = (W - 32) / 4
    for c, col in enumerate(PARTS):
        x = 16 + c * cw + 16
        if c:
            s.line(16 + c * cw, body_top - 40, 16 + c * cw, H - 16, RULE, d=0.5)
        y = body_top
        k = 0
        for code, label, items in col:
            s.label(x, y - 8, f"{code} · {label}" if label else code, fill=PAPER, font="monom", size=10)
            s.line(x, y, x + cw - 32, y, RULE_STRONG, d=0.4 + c * 0.1)
            y += lh
            for num, name in items:
                d = 0.5 + c * 0.08 + k * 0.04
                s.label(x, y - 2, f"{code}-{num:02d}", size=10, cls="meas", d=d)
                room = cw - 32 - 58
                fit = room if width(name, "body", 14) > room else None
                s.text(x + 58, y - 2, name, "body", 14, PAPER, cls="meas", d=d, fit=fit)
                y += lh
                k += 1
            y += gap
    s.grain()
    s.save("parts.svg")


# ---------------------------------------------------------------- Sheet 05


def issue():
    W, H = 960, 300
    s = Svg(W, H, "Email contact@jaymee.dev", "Sheet 05, issue: email contact@jaymee.dev.")
    s.frame()
    s.strip("05", "Issue", "Get in touch")
    by, bh = 64, 150
    s.add(f'<rect x="16" y="{by}" width="{W - 32}" height="{bh}" fill="{SIGNAL}" class="growx"/>')
    s.label(36, by + 28, "Email", fill=INK, font="monom", size=11, cls="meas", d=0.6)
    s.label(W - 36, by + 28, "→ Opens your mail app", fill=INK, font="monom", size=11,
            anchor="end", cls="meas", d=0.7)
    text = "CONTACT@JAYMEE.DEV"
    fw = W - 72
    size = fw / width(text, "cond", 1, -0.02)
    size = min(size, 96)
    cid = s.id("c")
    base = by + bh - 22
    s.defs.append(f'<clipPath id="{cid}"><rect x="16" y="{base - size * 0.74:.1f}" width="{W - 32}" '
                  f'height="{size * 0.74 + 4:.1f}"/></clipPath>')
    s.add(f'<g clip-path="url(#{cid})">')
    s.text(34, base, text, "cond", round(size, 1), INK, ls=-0.02, cls="rise", d=0.5,
           fit=W - 72)
    s.add("</g>")
    ty = by + bh + 16
    cells = [("Web", "jaymee.dev"), ("GitHub", "Jamie-Fairweather"), ("Drawn", "J. Fairweather"),
             ("Rev", "26.1"), ("Sheet", f"05 / {SHEETS:02d}")]
    s.line(16, ty, W - 16, ty, RULE_STRONG, d=0.3)
    cw = (W - 32) / len(cells)
    for i, (k, v) in enumerate(cells):
        x = 16 + i * cw
        if i:
            s.line(x, ty, x, H - 16, RULE_STRONG, d=0.5)
        s.label(x + 16, ty + 22, k, size=10)
        s.label(x + 16, ty + 46, v, fill=PAPER, size=12, font="monom")
    s.grain()
    s.save("issue.svg")


if __name__ == "__main__":
    if sys.argv[1:2] == ["record"]:
        record(sys.argv[2], sys.argv[3])
        sys.exit()
    hero()
    notes()
    work = section_head("03", "Details", "Selected work", "Schedule of exhibits · P-01 to P-06", h=150)
    work.grain()
    work.save("work.svg")
    for i, p in enumerate(PROJECTS, 1):
        card(p, i)
    parts()
    issue()
