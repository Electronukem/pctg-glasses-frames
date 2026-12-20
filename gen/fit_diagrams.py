"""
Draw the fit-check how-to diagrams (SVG) into docs/fit_check/.

Shapes come from the real data: the traced lens outline (gen/lens_outline.json), the test-rim
offsets, notch positions and support grid from frames2.P, and the gauge plates (50 x 12 mm,
concave edge of radius 530/BC, BC holes). Side views of the gauge on the lens are exaggerated.

    python gen/fit_diagrams.py
"""
import json, math, os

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


def draw_ring(svg, cx, cy, s, grid=True, grid_style="solid", lens=False, notches=2, labels=False):
    """Test rim seen from the front, with its support grid."""
    _clip_id[0] += 1
    cid = f"ap{_clip_id[0]}"
    inner = front_view(INNER, cx, cy, s)
    d = "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in inner) + " Z"
    svg.defs.append(f'<clipPath id="{cid}"><path d="{d}"/></clipPath>')
    outer = front_view(OUTER, cx, cy, s)
    ring_d = ("M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in outer) + " Z " + d)
    svg.add(f'<path d="{ring_d}" fill="{PART}" fill-rule="evenodd" stroke="{PART_EDGE}" stroke-width="1.5"/>')
    if lens:
        svg.path(front_view(LENS_PTS, cx, cy, s), fill=LENS_FILL, stroke=BLUE, sw=1, extra='fill-opacity="0.85"')
        svg.path(inner, fill="none", stroke=PART_EDGE, sw=1.2)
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
    return dict(top=cy - YTOP * s, bottom=cy - YMIN * s, left=cx - XMAX * s, right=cx + XMAX * s)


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
def diagram_parts():
    W, H = 980, 610
    svg = Svg(W, H)
    header(svg, "Fit check: what comes off the printer",
           "FitCheck_ring2_and_gauges_PCTG_1h20m.gcode prints one test rim and five curve gauges.")
    # test rim
    svg.box(24, 96, 500, 490, fill="#fbfcfd")
    svg.text(44, 128, "Test rim (ring 2)", size=18, weight=700)
    s, cx, cy = 5.2, 210, 340
    r = draw_ring(svg, cx, cy, s, grid=True)
    bed = r["bottom"]
    # supports under the lower curve and the brim on the bed
    low = [p for p in front_view(OUTER, cx, cy, s) if p[1] > cy + 6 * s]
    low.sort()
    hatch = [(low[0][0], bed)] + low + [(low[-1][0], bed)]
    svg.defs.append('<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
                    f'<line x1="0" y1="0" x2="0" y2="6" stroke="{ORANGE}" stroke-width="1.4"/></pattern>')
    svg.path(hatch, fill="url(#hatch)", stroke="none", sw=0, extra='fill-opacity="0.7"')
    svg.add(f'<rect x="{cx - 14 * s}" y="{bed}" width="{28 * s}" height="5" fill="{ORANGE}" opacity="0.8"/>')
    svg.add(f'<line x1="44" y1="{bed + 5}" x2="504" y2="{bed + 5}" stroke="{MUTED}" stroke-width="2"/>')
    svg.text(48, bed + 22, "print bed", size=12, fill=MUTED)
    lx = 384
    svg.leader(lx - 4, 176, cx - 1.5 * s + 4, r["top"] + 1)
    svg.lines(lx, 170, ["2 notches on top:", "ring 2, the size", "the frame uses"], size=13)
    svg.leader(lx - 4, 168 + 92, cx + 3 * s, cy - 7.5 * s)
    svg.lines(lx, 262, ["Support grid:", "snap it out"], size=13)
    svg.leader(lx - 4, 350, r["right"] - 2, cy + 2 * s)
    svg.lines(lx, 346, ["Straight edge:", "the nose side"], size=13)
    svg.leader(lx - 4, 410, cx + 16 * s, bed - 4, color=ORANGE)
    svg.lines(lx, 406, ["Supports and", "brim: peel off"], size=13, fill=ORANGE)
    svg.lines(44, 548, ["Seen from the front. Shaped for your RIGHT lens (OD) only."], size=13, fill=MUTED)
    # gauges
    svg.box(544, 96, 412, 490, fill="#fbfcfd")
    svg.text(564, 128, "Curve gauges", size=18, weight=700)
    gs = 4.6
    for j, bc in enumerate([3, 4, 5, 6, 7]):
        gy = 150 + j * 80
        draw_gauge(svg, bc, 566, gy, gs, hi=(bc == 4))
        svg.text(566 + 50 * gs + 18, gy + 28, f"{bc} holes", size=15, weight=700, fill=BLUE if bc == 4 else INK)
        svg.text(566 + 50 * gs + 18, gy + 47, "expected" if bc == 4 else f"base curve {bc}", size=12,
                 fill=BLUE if bc == 4 else MUTED)
    svg.lines(566, 560, ["Holes = base curve. More holes = more curved edge.",
                         "Peel the brim off cleanly: a stub on the curved edge spoils it."], size=12, fill=MUTED, gap=1.35)
    svg.save("1_what_prints.svg", "Fit check: what comes off the printer")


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
    svg.text(62, 690, "= light showing through.   Side views, curves exaggerated. The frame was built for the 4-hole gauge.",
             size=12, fill=MUTED, italic=True)
    svg.save("2_curve_gauges.svg", "Step 1: find your lens curve")


# ---------------------------------------------------------------- 3. test rim
def diagram_rim():
    W, H = 980, 710
    svg = Svg(W, H)
    header(svg, "Step 2: try your right lens in the test rim",
           "It is the same rim and groove as the frame, so how it fits here is how the frame will fit.")
    s = 2.9
    cards = [
        ("Snap out the grid", ["Cut each rib where it meets", "the rim, then twist it out.",
                               "Shave the stubs flush.", "Don't cut into the groove."]),
        ("Warm the rim", ["Hair dryer on hot, about", "20 s, all the way round.",
                          "Just warm enough to flex."]),
        ("Lens in from the front", ["RIGHT lens (OD), bulging", "side toward you, straight",
                                    "edge on the nose side.", "Start at the straight edge,",
                                    "press round until it clicks."]),
        ("Check the fit", ["Clicks in all the way round.", "No rattle when shaken.",
                           "Won't turn when you twist", "it gently. Rim keeps its", "shape."]),
    ]
    for i, (title, rows) in enumerate(cards):
        x0 = 24 + i * 236
        svg.box(x0, 96, 220, 350, fill="#fbfcfd")
        svg.badge(x0 + 26, 126, i + 1)
        svg.text(x0 + 48, 132, title, size=16, weight=700)
        cx, cy = x0 + 110, 236
        if i == 0:
            draw_ring(svg, cx, cy, s, grid=True, grid_style="dashed")
            for yy in (cy - 15.6 * s, cy + 15.0 * s):   # cut marks where ribs meet the lips
                for xx in (cx - 12 * s, cx, cx + 12 * s):
                    svg.add(f'<path d="M{xx - 5},{yy - 5} L{xx + 5},{yy + 5} M{xx + 5},{yy - 5} L{xx - 5},{yy + 5}" '
                            f'stroke="{RED}" stroke-width="2"/>')
        elif i == 1:
            draw_ring(svg, cx, cy, s, grid=False)
            for k in range(3):
                y = cy - 70 + 0 * k
                xx = cx - 50 + k * 50
                svg.add(f'<path d="M{xx},{cy + 78} q-8,-10 0,-20 q8,-10 0,-20 q-8,-10 0,-20" fill="none" '
                        f'stroke="{ORANGE}" stroke-width="2.4" stroke-linecap="round"/>')
        elif i == 2:
            draw_ring(svg, cx, cy, s, grid=False, lens=True)
            sx, sy = cx + 22.3 * s, cy - 1 * s
            svg.add(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="6" fill="{BLUE}"/>')
            svg.add(f'<path d="M{sx - 6:.1f},{cy - 13 * s:.1f} Q{cx},{cy - 24 * s:.1f} {cx - 24 * s:.1f},{cy - 6 * s:.1f}" '
                    f'fill="none" stroke="{BLUE}" stroke-width="2"/>')
            svg.arrow(cx - 23 * s, cy - 7.5 * s, cx - 24 * s, cy - 5 * s, color=BLUE)
            svg.add(f'<path d="M{sx - 6:.1f},{cy + 11 * s:.1f} Q{cx},{cy + 22 * s:.1f} {cx - 24 * s:.1f},{cy + 4 * s:.1f}" '
                    f'fill="none" stroke="{BLUE}" stroke-width="2"/>')
            svg.arrow(cx - 23 * s, cy + 5.5 * s, cx - 24 * s, cy + 3 * s, color=BLUE)
            svg.text(cx, cy + 82, "Start at the blue dot (nose side)", size=12, anchor="middle", fill=BLUE)
        else:
            draw_ring(svg, cx, cy, s, grid=False, lens=True)
            svg.tick(cx, cy, ok=True, size=26)
        svg.lines(x0 + 18, 346, rows, size=13, gap=1.45)
    # cross-section of the rim with the lens edge in the groove
    svg.box(24, 466, 932, 220, fill="#fbfcfd")
    svg.text(44, 498, "Inside the rim (cut through, 40x)", size=16, weight=700)
    svg.lines(44, 526, ["The lens edge is ground to a V (the bevel).",
                        "It snaps into the V groove inside the rim.",
                        "Going in from the front, the front lip flexes",
                        "outward for a moment, which is why you warm it.",
                        "",
                        "The groove is 0.7 mm deep with 0.15 mm of play."], size=13, gap=1.45)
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
    W, H = 980, 600
    svg = Svg(W, H)
    header(svg, "Step 3: read the result", "Both checks good: print the frame. Otherwise tell me what you saw and I'll rebuild it.")
    # gauge column
    svg.box(24, 96, 300, 300, fill="#fbfcfd")
    svg.text(44, 128, "Curve gauge", size=18, weight=700)
    draw_gauge(svg, 4, 52, 150, 4.6, hi=True)
    svg.tick(56, 236, ok=True)
    svg.lines(74, 241, ["4 holes fits:", "good to go"], size=14, fill=GREEN, weight=700)
    svg.tick(56, 300, ok=False)
    svg.lines(74, 305, ["Another one fits:", "tell me how many holes.",
                        "The frame gets rebuilt", "for that curve."], size=14)
    # rim column
    svg.box(344, 96, 612, 300, fill="#fbfcfd")
    svg.text(364, 128, "Test rim", size=18, weight=700)
    cols = [("Too tight", RED, False, ["Won't click in all round,", "or the rim bends or", "turns white at a corner."],
             "Tell me: too tight."),
            ("Just right", GREEN, True, ["Clicks in all round.", "No rattle. Won't turn", "when twisted gently."],
             "Good to go."),
            ("Too loose", RED, False, ["Rattles, turns when", "twisted, or pops out", "with a light push."],
             "Tell me: too loose.")]
    for i, (title, col, ok, rows, act) in enumerate(cols):
        x0 = 364 + i * 196
        svg.box(x0, 146, 180, 232, fill="#ffffff", stroke=col if ok else LINE, sw=2 if ok else 1.2)
        svg.tick(x0 + 24, 176, ok=ok)
        svg.text(x0 + 42, 182, title, size=16, weight=700, fill=col)
        svg.lines(x0 + 14, 214, rows, size=13, gap=1.45)
        svg.text(x0 + 14, 300, act, size=13, weight=700, fill=col if ok else INK)
        if not ok:
            svg.lines(x0 + 14, 326, ["Ring 1 (tighter) and 3", "(looser) STLs can narrow", "it down."], size=11,
                      fill=MUTED, gap=1.4)
    # outcomes
    svg.box(24, 420, 932, 150, fill="#eef8f0", stroke=GREEN, sw=2)
    svg.tick(56, 462, ok=True, size=16)
    svg.text(80, 470, "4-hole gauge fits AND the rim is just right", size=18, weight=700, fill=GREEN)
    svg.text(80, 500, "Print the frame:  out/6_Slim/gcode/6_Slim_Ernest_PCTG_2h33m.gcode", size=15, weight=700)
    svg.lines(80, 528, ["Same printer, filament and settings as the fit check. 2 h 33 min, about 12 g.",
                        "Anything else: say which gauge fit and how the rim felt, and the frame gets rebuilt first."],
              size=13, fill=INK, gap=1.45)
    svg.save("4_result.svg", "Step 3: read the result")


if __name__ == "__main__":
    diagram_parts()
    diagram_gauges()
    diagram_rim()
    diagram_result()
