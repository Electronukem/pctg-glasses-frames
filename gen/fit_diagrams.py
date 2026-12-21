"""
Draw the fit-check how-to diagrams (SVG) into docs/fit_check/.

Shapes come from the real data: the traced lens outline (gen/lens_outline.json), the test-rim
offsets, notch positions and support grid from frames2.P, and the gauge plates (50 x 12 mm,
concave edge of radius 530/BC, BC holes). Side views of the gauge on the lens are exaggerated.

    python gen/fit_diagrams.py
"""
import glob, json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "fit_check")
LENS = [tuple(p) for p in json.load(open(os.path.join(HERE, "lens_outline.json")))["points"]]  # right lens, nasal = -x

FONT = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
INK, MUTED, LINE = "#1f2328", "#59636e", "#d0d7de"
BLUE, GREEN, RED, ORANGE = "#0969da", "#1a7f37", "#cf222e", "#bc4c00"
PART, PART_EDGE = "#f6f8fa", "#57606a"
LENS_FILL, LIGHT = "#cfe5ff", "#ffd33d"
G_RIM, G_LIP, PITCH, RIB_T, TIES, TIE_H = 2.0, 0.7, 6.0, 0.8, (-11.0, -4.0, 3.0, 10.0), 0.8


# ---------------------------------------------------------------- svg helpers
class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.items, self.defs = w, h, [], []

    def add(self, s):
        self.items.append(s)

    def text(self, x, y, s, size=15, weight=400, anchor="start", fill=INK, italic=False):
        s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        st = ' font-style="italic"' if italic else ""
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
                 f'text-anchor="{anchor}" fill="{fill}"{st}>{s}</text>')

    def lines(self, x, y, rows, size=14, gap=1.45, **kw):
        for i, r in enumerate(rows):
            self.text(x, y + i * size * gap, r, size=size, **kw)
        return y + len(rows) * size * gap

    def path(self, pts, fill="none", stroke=INK, sw=1.5, close=True, extra=""):
        d = "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in pts) + (" Z" if close else "")
        self.add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" '
                 f'stroke-linejoin="round" {extra}/>')

    def arrow(self, x1, y1, x2, y2, color=INK, sw=1.6, head=8):
        a = math.atan2(y2 - y1, x2 - x1)
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2 - math.cos(a) * head * 0.6:.1f}" '
                 f'y2="{y2 - math.sin(a) * head * 0.6:.1f}" stroke="{color}" stroke-width="{sw}"/>')
        p = [(x2, y2), (x2 - head * math.cos(a - 0.42), y2 - head * math.sin(a - 0.42)),
             (x2 - head * math.cos(a + 0.42), y2 - head * math.sin(a + 0.42))]
        self.path(p, fill=color, stroke=color, sw=1)

    def leader(self, x1, y1, x2, y2, color=MUTED):
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="1"/>')
        self.add(f'<circle cx="{x2:.1f}" cy="{y2:.1f}" r="2.6" fill="{color}"/>')

    def box(self, x, y, w, h, fill="#ffffff", stroke=LINE, r=10, sw=1.2):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def badge(self, x, y, n, color=BLUE):
        self.add(f'<circle cx="{x}" cy="{y}" r="13" fill="{color}"/>')
        self.text(x, y + 5, str(n), size=15, weight=700, anchor="middle", fill="#ffffff")

    def tick(self, x, y, ok=True, size=11):
        if ok:
            self.path([(x - size * .55, y), (x - size * .1, y + size * .45), (x + size * .6, y - size * .5)],
                      stroke=GREEN, sw=3, close=False, extra='stroke-linecap="round"')
        else:
            self.add(f'<path d="M{x - size*.45},{y - size*.45} L{x + size*.45},{y + size*.45} M{x + size*.45},{y - size*.45} '
                     f'L{x - size*.45},{y + size*.45}" stroke="{RED}" stroke-width="3" stroke-linecap="round"/>')

    def save(self, name, title):
        os.makedirs(OUT, exist_ok=True)
        body = "\n".join(self.items)
        defs = f"<defs>{''.join(self.defs)}</defs>" if self.defs else ""
        svg = (f'<?xml version="1.0" encoding="UTF-8"?>\n'
               f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}" font-family="{FONT}">\n<title>{title}</title>\n{defs}\n'
               f'<rect width="100%" height="100%" fill="#ffffff"/>\n{body}\n</svg>\n')
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(svg)
        print("wrote", os.path.normpath(os.path.join(OUT, name)))


# ---------------------------------------------------------------- geometry
def offset(d, step=3):
    n, out = len(LENS), []
    for i in range(0, n, step):
        ax, ay = LENS[i - 1]
        bx, by = LENS[(i + 1) % n]
        L = math.hypot(bx - ax, by - ay)
        nx, ny = (by - ay) / L, -(bx - ax) / L
        out.append((LENS[i][0] + nx * d, LENS[i][1] + ny * d))
    return out


def front_view(pts, cx, cy, s):
    """wearer coords (x = wearer's right) -> drawing seen from the front: the right lens's nose side is on the right."""
    return [(cx - x * s, cy - y * s) for x, y in pts]


OUTER, INNER, LENS_PTS = offset(G_RIM), offset(-G_LIP), offset(0.0)
YTOP = max(p[1] for p in OUTER)
YMIN = min(p[1] for p in OUTER)
XMAX = max(abs(p[0]) for p in OUTER)
_clip_id = [0]


XE = max(p[0] for p in LENS) + 1.7 + 3.6        # clamp block outer edge (same as frames2: rim 1.7 + 3.6)
LUG = [(XE - 5.6, -8.0), (XE, -2.4), (XE, 3.0), (XE - 5.6, 8.6)]   # test-rim clamp block (wearer coords)
PIN_X, PIN_Y = XE - 2.1, (-4.6, 5.1)


def draw_ring(svg, cx, cy, s, grid=True, grid_style="solid", lens=False, notches=2, split=True, pin=False, opened=0.0):
    """Split test rim seen from the front, with its clamp block and support grid. opened: split gap drawn, mm."""
    _clip_id[0] += 1
    cid = f"ap{_clip_id[0]}"
    inner = front_view(INNER, cx, cy, s)
    d = "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in inner) + " Z"
    svg.defs.append(f'<clipPath id="{cid}"><path d="{d}"/></clipPath>')
    lug = front_view(LUG, cx, cy, s)
    svg.path(lug, fill=PART, stroke=PART_EDGE, sw=1.5)
    outer = front_view(OUTER, cx, cy, s)
    ring_d = ("M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in outer) + " Z " + d)
    svg.add(f'<path d="{ring_d}" fill="{PART}" fill-rule="evenodd" stroke="{PART_EDGE}" stroke-width="1.5"/>')
    svg.path(lug, fill=PART, stroke="none", sw=0)
    if lens:
        svg.path(front_view(LENS_PTS, cx, cy, s), fill=LENS_FILL, stroke=BLUE, sw=1, extra='fill-opacity="0.85"')
        svg.path(inner, fill="none", stroke=PART_EDGE, sw=1.2)
    if split:   # the cut through rim and block, at the top of its roof shape
        xa = max(p[0] for p in LENS if abs(p[1]) < 0.5) - 0.7
        g = max(opened, 0.5) * s
        x1, x2 = cx - xa * s, cx - (XE + 0.3) * s
        svg.add(f'<rect x="{min(x1, x2):.1f}" y="{cy - g / 2:.1f}" width="{abs(x1 - x2):.1f}" height="{g:.1f}" fill="#ffffff" '
                f'stroke="{INK}" stroke-width="1"/>')
    if pin or split:
        px = cx - PIN_X * s
        y0, y1 = cy - PIN_Y[1] * s, cy - PIN_Y[0] * s
        if pin:
            svg.add(f'<line x1="{px:.1f}" y1="{y0 - 6:.1f}" x2="{px:.1f}" y2="{y1 + 6:.1f}" stroke="{BLUE}" stroke-width="{max(1.75 * s * 0.6, 2):.1f}" stroke-linecap="round"/>')
        else:
            svg.add(f'<line x1="{px:.1f}" y1="{y0:.1f}" x2="{px:.1f}" y2="{y1:.1f}" stroke="{MUTED}" stroke-width="1.2" stroke-dasharray="3 2"/>')
    if grid:
        dash = ' stroke-dasharray="3 2"' if grid_style == "dashed" else ""
        g = [f'<g clip-path="url(#{cid})" fill="none" stroke="{PART_EDGE}" stroke-width="{max(RIB_T * s, 1.2):.2f}"{dash}>']
        k = 0
        while k * PITCH <= XMAX:
            for sx in ((1,) if k == 0 else (1, -1)):
                x = cx - sx * k * PITCH * s
                g.append(f'<line x1="{x:.1f}" y1="{cy - 25 * s:.1f}" x2="{x:.1f}" y2="{cy + 25 * s:.1f}"/>')
            k += 1
        for ty in TIES:
            y = cy - ty * s
            g.append(f'<line x1="{cx - 40 * s:.1f}" y1="{y:.1f}" x2="{cx + 40 * s:.1f}" y2="{y:.1f}" '
                     f'stroke-width="{max(TIE_H * s, 1.2):.2f}"/>')
        g.append("</g>")
        svg.add("".join(g))
    for n in range(notches):          # notch marks: 1.6 mm holes on the top edge at x = -3, 0 (wearer coords)
        x = -3 + 3 * n
        svg.add(f'<circle cx="{cx - x * s:.1f}" cy="{cy - YTOP * s:.1f}" r="{0.8 * s + 0.6:.1f}" fill="#ffffff" '
                f'stroke="{PART_EDGE}" stroke-width="1"/>')
    return dict(top=cy - YTOP * s, bottom=cy - YMIN * s, left=cx - XE * s, right=cx + XMAX * s)


def gauge_shape(bc, gx, gy, s):
    """Gauge plate seen from above, curved edge on top. (gx, gy) = top-left of the 50 x 12 plate."""
    R, L, Hh, half = 530.0 / bc, 50.0, 12.0, 22.0
    sag = R - math.sqrt(R * R - half * half)
    to = lambda x, y: (gx + (x + L / 2) * s, gy + (Hh - y) * s)
    pts = [to(-25, 0), to(-25, Hh), to(-22, Hh)]
    for i in range(41):
        x = -half + 2 * half * i / 40
        pts.append(to(x, Hh - sag + R - math.sqrt(R * R - x * x)))
    pts += [to(22, Hh), to(25, Hh), to(25, 0)]
    holes = [to(-1.5 * (bc - 1) + 3.0 * k, 3.0) for k in range(bc)]
    return pts, holes


def draw_gauge(svg, bc, gx, gy, s, hi=False):
    pts, holes = gauge_shape(bc, gx, gy, s)
    svg.path(pts, fill="#e8f1fb" if hi else PART, stroke=BLUE if hi else PART_EDGE, sw=2 if hi else 1.5)
    for hx, hy in holes:
        svg.add(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="{0.9 * s:.1f}" fill="#ffffff" stroke="{PART_EDGE}" stroke-width="1"/>')


def header(svg, title, sub):
    svg.text(32, 46, title, size=24, weight=700)
    svg.text(32, 72, sub, size=15, fill=MUTED)


# ---------------------------------------------------------------- 1. what prints
def fitcheck_name():
    g = sorted(glob.glob(os.path.join(HERE, "..", "out", "6_Slim", "gcode", "FitCheck2_*.gcode")))
    return os.path.basename(g[-1]) if g else "FitCheck2_splitrim_PCTG.gcode"


def frame_gcode_name():
    g = sorted(glob.glob(os.path.join(HERE, "..", "out", "6_Slim", "gcode", "6_Slim_*.gcode")))
    return os.path.basename(g[-1]) if g else "6_Slim_Ernest_PCTG.gcode"


def diagram_parts():
    W, H = 980, 610
    svg = Svg(W, H)
    header(svg, "Fit check 2: the split test rim",
           f"{fitcheck_name()} prints one test rim. It opens at the side, so the lens goes in without stretching it.")
    svg.box(24, 96, 500, 490, fill="#fbfcfd")
    svg.text(44, 128, "Test rim (ring 2)", size=18, weight=700)
    s, cx, cy = 5.0, 290, 330
    r = draw_ring(svg, cx, cy, s, grid=True)
    bed = r["bottom"]
    low = [p for p in front_view(OUTER, cx, cy, s) if p[1] > cy + 6 * s]
    low.sort()
    hatch = [(low[0][0], bed)] + low + [(low[-1][0], bed)]
    svg.defs.append('<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
                    f'<line x1="0" y1="0" x2="0" y2="6" stroke="{ORANGE}" stroke-width="1.4"/></pattern>')
    svg.path(hatch, fill="url(#hatch)", stroke="none", sw=0, extra='fill-opacity="0.7"')
    svg.add(f'<rect x="{cx - 14 * s}" y="{bed}" width="{28 * s}" height="5" fill="{ORANGE}" opacity="0.8"/>')
    svg.add(f'<line x1="44" y1="{bed + 5}" x2="504" y2="{bed + 5}" stroke="{MUTED}" stroke-width="2"/>')
    svg.text(48, bed + 22, "print bed", size=12, fill=MUTED)
    svg.leader(cx + 40, 160, cx + 1.5 * s, r["top"] + 1)
    svg.lines(cx + 44, 156, ["2 notches: ring 2"], size=13)
    svg.leader(cx + 120, cy - 70, cx + 9 * s, cy - 7.5 * s)
    svg.lines(cx + 124, cy - 74, ["Support grid:", "snap it out"], size=13)
    svg.leader(cx + 150, cy + 34, r["right"] - 2, cy + 2 * s)
    svg.lines(cx + 154, cy + 30, ["Straight edge:", "nose side"], size=13)
    svg.leader(64, cy - 64, cx - (XE - 3) * s, cy - 1)
    svg.lines(44, cy - 92, ["Split + clamp", "block (detail", "on the right)"], size=13, fill=BLUE)
    svg.leader(cx + 150, bed + 26, cx + 16 * s, bed - 4, color=ORANGE)
    svg.lines(cx + 154, bed + 30, ["Supports and", "brim: peel off"], size=13, fill=ORANGE)
    svg.lines(44, 548, ["Seen from the front. Shaped for your RIGHT lens (OD) only."], size=13, fill=MUTED)
    # clamp block detail
    svg.box(544, 96, 412, 490, fill="#fbfcfd")
    svg.text(564, 128, "Clamp block, close up", size=18, weight=700)
    s2, cy2 = 22.0, 310
    cx2 = 700 + (XE - 2.8) * s2
    _clip_id[0] += 1
    svg.defs.append(f'<clipPath id="det"><rect x="556" y="140" width="388" height="330"/></clipPath>')
    svg.add('<g clip-path="url(#det)">')
    draw_ring(svg, cx2, cy2, s2, grid=False, notches=0)
    svg.add('</g>')
    px = cx2 - PIN_X * s2
    svg.leader(px - 40, cy2 - 120, px, cy2 - 70)
    svg.lines(px - 150, cy2 - 140, ["Pin hole, 1.8 mm,", "top to bottom"], size=13)
    xs = cx2 - (XE - 6.5) * s2
    svg.leader(xs + 40, cy2 - 60, xs, cy2 - 4, color=BLUE)
    svg.lines(xs + 30, cy2 - 82, ["The split:", "0.5 mm gap"], size=13, fill=BLUE)
    ux, uy = cx2 - (XE - 1.0) * s2, cy2 + 4.4 * s2
    svg.leader(ux - 30, uy + 34, ux, uy)
    svg.lines(560, uy + 44, ["45° underside:", "prints without support"], size=13)
    svg.text(944, cy2 + 46, "lens opening", size=12, anchor="end", fill=MUTED)
    svg.lines(564, 520, ["The split may print lightly stuck together.",
                         "Run a craft knife blade along it to free the halves."], size=13, fill=INK, gap=1.4)
    svg.save("1_what_prints.svg", "Fit check 2: the split test rim")


# ---------------------------------------------------------------- 2. gauges
def side_view(svg, cx, y0, r_g, mode):
    """Exaggerated side view: lens cross-section with a gauge resting on its front surface."""
    R, Rb, half_l, w, tc = 170.0, 135.0, 128.0, 100.0, 7.0
    yl = lambda x: y0 + R - math.sqrt(R * R - x * x)
    yb = lambda x: y0 + tc + Rb - math.sqrt(Rb * Rb - x * x)
    xs = [-half_l + 2 * half_l * i / 60 for i in range(61)]
    lens = [(cx + x, yl(x)) for x in xs] + [(cx + x, yb(x)) for x in reversed(xs)]
    sg = lambda x: r_g - math.sqrt(r_g * r_g - min(abs(x), w) ** 2)
    c = y0 if mode != "curved" else yl(w) - sg(w)          # where the gauge rests
    yg = lambda x: c + sg(x)
    gx = [-112 + 224 * i / 80 for i in range(81)]
    gap = [(cx + x, yg(x)) for x in gx if abs(x) <= w] + [(cx + x, yl(x)) for x in reversed(gx) if abs(x) <= w]
    svg.path(gap, fill=LIGHT, stroke="none", sw=0)
    svg.path(lens, fill=LENS_FILL, stroke=BLUE, sw=1.4)
    top = c - 34
    plate = [(cx - 112, top)] + [(cx + x, yg(x)) for x in gx] + [(cx + 112, top)]
    svg.path(plate, fill=PART, stroke=PART_EDGE, sw=1.6)
    return top, yl(0)


def diagram_gauges():
    W, H = 980, 700
    svg = Svg(W, H)
    header(svg, "Step 1: find your lens curve",
           "Rest each gauge on the front of a lens. The one with no light gap is your base curve.")
    # how to hold
    svg.box(24, 96, 932, 250, fill="#fbfcfd")
    s, cx, cy = 4.2, 190, 218
    svg.path(front_view(LENS_PTS, cx, cy, s), fill=LENS_FILL, stroke=BLUE, sw=1.4)
    svg.add(f'<rect x="{cx - 25 * s}" y="{cy - 5}" width="{50 * s}" height="10" rx="2" fill="{PART}" '
            f'stroke="{PART_EDGE}" stroke-width="1.6"/>')
    svg.text(cx, cy - 22, "gauge, standing on its curved edge", size=12, anchor="middle", fill=INK)
    svg.text(cx, cy + 105, "Seen from above: lens bulging side up", size=12, anchor="middle", fill=MUTED)
    steps = [
        ("Peel the brim off the gauges. The curved edge must be clean.",),
        ("Lay the lens bulging side up, with a window or lamp behind it.",),
        ("Stand a gauge on its curved edge across the lens's width",
         "(the long way), through the middle."),
        ("Get down to lens level and look at the gauge from the side:",
         "is there light between it and the lens? Try all five,", "and rock each one gently end to end."),
    ]
    y = 140
    for i, rows in enumerate(steps):
        svg.badge(430, y - 5, i + 1)
        y = svg.lines(454, y, list(rows), size=14) + 10
    # three outcomes
    panels = [("curved", 128.0, RED, "Gap in the middle", ["Gauge is too curved.", "Try one with fewer holes."]),
              ("match", 170.0, GREEN, "No light, no rocking", ["This is your base curve:", "count its holes."]),
              ("flat", 280.0, RED, "Rocks on the centre", ["Gauge is too flat. Gaps at the ends.",
                                                          "Try one with more holes."])]
    for i, (mode, rg, col, title, rows) in enumerate(panels):
        x0 = 24 + i * 316
        svg.box(x0, 366, 300, 300, fill="#fbfcfd", stroke=col if mode == "match" else LINE, sw=2 if mode == "match" else 1.2)
        cx = x0 + 150
        top, ymid = side_view(svg, cx, 470, rg, mode)
        if mode == "flat":
            svg.add(f'<path d="M{cx - 70},{top - 14} Q{cx},{top - 38} {cx + 70},{top - 14}" fill="none" stroke="{RED}" stroke-width="1.6"/>')
            svg.arrow(cx + 60, top - 18, cx + 72, top - 12, color=RED)
            svg.arrow(cx - 60, top - 18, cx - 72, top - 12, color=RED)
        svg.tick(x0 + 28, 598, ok=(mode == "match"))
        svg.text(x0 + 46, 604, title, size=16, weight=700, fill=col)
        svg.lines(x0 + 22, 628, rows, size=13, fill=INK, gap=1.4)
    svg.add(f'<rect x="32" y="679" width="22" height="12" fill="{LIGHT}"/>')
    svg.text(62, 690, "= light showing through.   Side views, curves exaggerated. Your lenses read about 3.5 (between 3 and 4).",
             size=12, fill=MUTED, italic=True)
    svg.save("2_curve_gauges.svg", "Step 1: find your lens curve")


# ---------------------------------------------------------------- 3. test rim
def diagram_rim():
    W, H = 980, 710
    svg = Svg(W, H)
    header(svg, "Step 2: try your right lens in the test rim",
           "Same rim, groove and clamp as the frame, so how it fits here is how the frame will fit.")
    s = 2.5
    cards = [
        ("Snap out grid", ["Cut each rib where it", "meets the rim, twist it", "out, shave stubs flush.",
                           "Don't cut the groove."]),
        ("Free the split", ["Run a craft knife along", "the gap until the two", "halves of the block",
                            "move apart."]),
        ("Lens in", ["Spread the split 3-4 mm.", "RIGHT lens, bulging side", "toward you, straight edge",
                     "at the nose. Seat it in", "the groove from the nose", "round to the split."]),
        ("Close and pin", ["Squeeze the block shut.", "Push 1.75 mm filament", "through the hole (drill",
                           "1.8 mm if tight). For the", "test, no need to melt", "the ends."]),
        ("Check", ["Lens sits in the groove", "all round. Block closes.", "Pinned, the lens doesn't",
                   "rattle or turn."]),
    ]
    for i, (title, rows) in enumerate(cards):
        x0 = 24 + i * 188
        svg.box(x0, 96, 176, 350, fill="#fbfcfd")
        svg.badge(x0 + 24, 124, i + 1)
        svg.text(x0 + 44, 130, title, size=15, weight=700)
        cx, cy = x0 + 98, 226
        if i == 0:
            draw_ring(svg, cx, cy, s, grid=True, grid_style="dashed")
            for yy in (cy - 15.6 * s, cy + 15.0 * s):
                for xx in (cx - 12 * s, cx, cx + 12 * s):
                    svg.add(f'<path d="M{xx - 4},{yy - 4} L{xx + 4},{yy + 4} M{xx + 4},{yy - 4} L{xx - 4},{yy + 4}" '
                            f'stroke="{RED}" stroke-width="2"/>')
        elif i == 1:
            draw_ring(svg, cx, cy, s, grid=False)
            bx = cx - (XE - 2.5) * s
            svg.add(f'<path d="M{bx - 30},{cy + 30} L{bx + 6},{cy - 2}" stroke="{ORANGE}" stroke-width="3" stroke-linecap="round"/>')
            svg.text(bx - 34, cy + 48, "knife", size=12, fill=ORANGE)
        elif i == 2:
            draw_ring(svg, cx, cy, s, grid=False, lens=True, opened=3.5)
            bx = cx - (XE - 2.5) * s
            svg.arrow(bx, cy - 10, bx, cy - 26, color=BLUE)
            svg.arrow(bx, cy + 10, bx, cy + 26, color=BLUE)
            sx = cx + 22.3 * s
            svg.add(f'<circle cx="{sx:.1f}" cy="{cy:.1f}" r="5" fill="{BLUE}"/>')
            svg.text(cx, cy + 74, "start at the blue dot", size=12, anchor="middle", fill=BLUE)
        elif i == 3:
            draw_ring(svg, cx, cy, s, grid=False, lens=True, pin=True)
            bx = cx - (XE - 0.6) * s
            svg.arrow(bx - 16, cy - 30, bx - 16, cy - 8, color=INK)
            svg.arrow(bx - 16, cy + 30, bx - 16, cy + 8, color=INK)
        else:
            draw_ring(svg, cx, cy, s, grid=False, lens=True, pin=True)
            svg.tick(cx + 4, cy, ok=True, size=24)
        svg.lines(x0 + 14, 330, rows, size=12.5, gap=1.42)
    # cross-section of the rim with the lens edge in the groove
    svg.box(24, 466, 932, 220, fill="#fbfcfd")
    svg.text(44, 498, "Inside the rim (cut through, 40x)", size=16, weight=700)
    svg.lines(44, 526, ["The lens edge is ground to a V (the bevel). It sits",
                        "in the V groove inside the rim, behind a 0.7 mm lip.",
                        "A closed rim would have to stretch to get the lens",
                        "past that lip, and printed PCTG snaps first. That's",
                        "why the rim opens at the split instead.",
                        "Groove: 0.7 mm deep, 0.15 mm of play."], size=13, gap=1.45)
    k, ox, oy = 40.0, 650, 590       # mm -> px ; z (front->back) to the right, radial outward up
    P = lambda z, r: (ox + z * k, oy - r * k)
    t = math.tan(math.radians(57.5))
    gb, lip, zr = 0.15, -G_LIP, 1.85
    half_open = (gb - lip) * t
    rim = [P(-zr, lip), P(-zr, G_RIM), P(zr, G_RIM), P(zr, lip), P(half_open, lip), P(0, gb), P(-half_open, lip)]
    svg.path(rim, fill=PART, stroke=PART_EDGE, sw=1.8)
    zf, zb = -1.0, 1.6                # lens front / back surface at the edge (approx. 2.6 mm edge)
    lens = [P(zf, -2.4), P(zf, zf / t), P(0, 0), P(zb, -zb / t), P(zb, -2.4)]
    svg.path(lens, fill=LENS_FILL, stroke=BLUE, sw=1.6)
    svg.add(f'<line x1="{P(zf, -2.4)[0]:.1f}" y1="{P(zf, -2.4)[1]:.1f}" x2="{P(zb, -2.4)[0]:.1f}" y2="{P(zb, -2.4)[1]:.1f}" '
            f'stroke="{BLUE}" stroke-width="1.6" stroke-dasharray="4 3"/>')
    fx, fy = P(-zr, lip)
    svg.text(P(-zr, 0)[0] - 18, P(0, 1.8)[1], "FRONT", size=13, weight=700, anchor="end", fill=MUTED)
    svg.text(P(-zr, 0)[0] - 18, P(0, 1.8)[1] + 17, "(away from face)", size=12, anchor="end", fill=MUTED)
    svg.text(P(zr, 0)[0] + 14, P(0, 1.8)[1], "BACK", size=13, weight=700, fill=MUTED)
    svg.text(P(zr, 0)[0] + 14, P(0, 1.8)[1] + 17, "(face side)", size=12, fill=MUTED)
    bx, by = P(zr, lip)
    svg.leader(bx + 70, by + 18, bx - 4, by + 2)
    svg.text(bx + 74, by + 22, "back lip", size=13)
    gx_, gy_ = P(-0.55, -0.1)
    svg.leader(P(-zr, 0)[0] - 14, gy_ - 6, gx_, gy_, color=ORANGE)
    svg.text(P(-zr, 0)[0] - 18, gy_ - 2, "V groove", size=13, anchor="end", fill=ORANGE)
    svg.text(P(0, 1.2)[0], P(0, 1.2)[1] + 5, "rim", size=14, weight=700, anchor="middle", fill=PART_EDGE)
    svg.leader(P(0.3, -1.6)[0] + 150, P(0.3, -1.6)[1] + 10, P(0.3, -1.6)[0], P(0.3, -1.6)[1])
    svg.text(P(0.3, -1.6)[0] + 154, P(0.3, -1.6)[1] + 14, "lens edge", size=13, fill=BLUE)
    svg.leader(P(-1.4, -0.4)[0] - 70, P(-1.4, -0.4)[1] + 36, fx + 4, fy + 2)
    svg.text(P(-1.4, -0.4)[0] - 74, P(-1.4, -0.4)[1] + 50, "front lip", size=13, anchor="end")
    svg.save("3_test_rim.svg", "Step 2: try your right lens in the test rim")


# ---------------------------------------------------------------- 4. result
def diagram_result():
    W, H = 980, 540
    svg = Svg(W, H)
    header(svg, "Step 3: read the result", "Just right: print the frame. Otherwise tell me what you saw and I'll rebuild it.")
    cols = [("Too tight", RED, False, ["The lens won't sit in the", "groove all round, or the", "block won't close: the split",
                                       "stays open more than 1 mm."],
             "Tell me: too tight, and how", "wide the split stays open."),
            ("Just right", GREEN, True, ["The lens sits in the groove", "all round. The block closes,", "or nearly. Pinned, the lens",
                                        "doesn't rattle or turn."],
             "Good to go.", ""),
            ("Too loose", RED, False, ["The block closes fully, but", "the lens still rattles or", "turns when you twist it."],
             "Tell me: too loose.", "")]
    for i, (title, col, ok, rows, act, act2) in enumerate(cols):
        x0 = 24 + i * 316
        svg.box(x0, 96, 300, 250, fill="#ffffff", stroke=col if ok else LINE, sw=2 if ok else 1.2)
        svg.tick(x0 + 28, 130, ok=ok)
        svg.text(x0 + 48, 136, title, size=17, weight=700, fill=col)
        svg.lines(x0 + 22, 172, rows, size=14, gap=1.45)
        svg.lines(x0 + 22, 286, [act, act2] if act2 else [act], size=14, weight=700, fill=col if ok else INK, gap=1.4)
    svg.box(24, 370, 932, 140, fill="#eef8f0", stroke=GREEN, sw=2)
    svg.tick(56, 410, ok=True, size=16)
    svg.text(80, 418, "The rim is just right", size=18, weight=700, fill=GREEN)
    svg.text(80, 448, f"Print the frame:  out/6_Slim/gcode/{frame_gcode_name()}", size=15, weight=700)
    svg.lines(80, 476, ["Same printer, filament and settings as the fit check. Each rim splits and pins the same way.",
                        "Anything else: say how the rim felt, and the frame gets rebuilt first."],
              size=13, fill=INK, gap=1.45)
    svg.save("4_result.svg", "Step 3: read the result")


if __name__ == "__main__":
    diagram_parts()
    diagram_gauges()
    diagram_rim()
    diagram_result()
