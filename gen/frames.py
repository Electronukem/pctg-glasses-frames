"""
Parametric 3D-printable eyeglass frame generator (5 styles + lens fit-test rings).

Writes SolidCraft batch JSON files to build/<style>/stage*.json.
All styles share the same lens opening (with a sphere-following V groove),
hinge, pads and temple geometry; only the outer silhouette and temple height differ.

Coordinates (mm): X = wearer's right, Y = up, Z = toward the face.
Frame front face at Z = 0 (prints face-down), back face at Z = D.
Right lens (OD) is centred at x = +cx, left lens (OS) at x = -cx.
"""
import json, math, os, sys

# ----------------------------------------------------------------------------
# PARAMETERS: measure your lenses / old frame and change these
# ----------------------------------------------------------------------------
P = dict(
    # Lens outline at the bevel apex (the lens's full edged size)
    A=52.0,          # lens width  (boxing A)
    B=30.0,          # lens height (boxing B)
    DBL=18.0,        # distance between lenses (bridge size printed on old temple, e.g. 52[]18-140)
    r_top=6.0,       # lens corner radius, top corners
    r_bot=9.0,       # lens corner radius, bottom corners
    # Lens curvature: front base curve (dioptres, 1.53 tooling index) and where the bevel apex sits
    BC=4.0,
    t_apex=1.2,      # bevel apex behind the lens front surface at the edge
    # Groove / fit
    D=6.2,           # frame front thickness
    groove_depth=0.8,  # how far the rim lips overlap the lens edge (aperture = apex - this)
    fit=0.15,        # radial clearance at the groove bottom (tune with the fit-test rings)
    bevel_half=57.5, # half included angle of the lens V-bevel (115 deg included)
    w0=0.10,         # extra groove width each side
    n_slices=6,      # stepped approximation of the V groove
    # Hinge
    y_h=5.0,         # hinge height above lens centre
    knR=2.6,         # knuckle radius
    T=3.2,           # temple thickness
    axis_gap=3.0,    # hinge axis behind frame back face
    stub_gap=0.3,    # temple stop face gap to frame back (sets over-open stop ~7 deg)
    pin_frame=1.8,   # pin hole in frame knuckles (1.75 mm filament pin, press fit)
    pin_temple=2.1,  # pin hole in temple knuckle (free running)
    # Pads
    pad_depth=2.0,
    # Temples
    temple_len=140.0, bend_at=98.0, bend_R=28.0, bend_deg=40.0, panto=7.0,
)

GRID = 0.15  # marching-squares resolution for outlines


# ----------------------------------------------------------------------------
# 2D SDF helpers
# ----------------------------------------------------------------------------
def clamp(v, a, b):
    return a if v < a else b if v > b else v


def sd_roundbox(px, py, hx, hy, rt, rb):
    """Box centred at origin, half sizes hx, hy, top corner radius rt, bottom rb."""
    r = rt if py > 0 else rb
    qx = abs(px) - hx + r
    qy = abs(py) - hy + r
    return min(max(qx, qy), 0.0) + math.hypot(max(qx, 0.0), max(qy, 0.0)) - r


def sd_poly(px, py, V):
    d = (px - V[0][0]) ** 2 + (py - V[0][1]) ** 2
    s = 1.0
    n = len(V)
    j = n - 1
    for i in range(n):
        vix, viy = V[i]
        vjx, vjy = V[j]
        ex, ey = vjx - vix, vjy - viy
        wx, wy = px - vix, py - viy
        t = clamp((wx * ex + wy * ey) / (ex * ex + ey * ey), 0.0, 1.0)
        bx, by = wx - ex * t, wy - ey * t
        d = min(d, bx * bx + by * by)
        c1 = py >= viy
        c2 = py < vjy
        c3 = ex * wy > ey * wx
        if (c1 and c2 and c3) or (not c1 and not c2 and not c3):
            s = -s
        j = i
    return s * math.sqrt(d)


def inset_convex(V, r):
    """Offset a convex polygon inward by r (for exact corner rounding: sd(inset)-r)."""
    n = len(V)
    area = sum(V[i][0] * V[(i + 1) % n][1] - V[(i + 1) % n][0] * V[i][1] for i in range(n))
    sgn = 1.0 if area > 0 else -1.0  # CCW -> inward normal is left
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = V[i], V[(i + 1) % n]
        ex, ey = x1 - x0, y1 - y0
        L = math.hypot(ex, ey)
        nx, ny = -ey / L * sgn, ex / L * sgn  # inward normal
        lines.append((x0 + nx * r, y0 + ny * r, ex, ey))
    out = []
    for i in range(n):
        ax, ay, adx, ady = lines[i - 1]
        bx, by, bdx, bdy = lines[i]
        den = adx * bdy - ady * bdx
        t = ((bx - ax) * bdy - (by - ay) * bdx) / den
        out.append((ax + adx * t, ay + ady * t))
    return out


def smin(a, b, k):
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def sd_capsule(px, py, ax, ay, bx, by, r):
    pax, pay = px - ax, py - ay
    bax, bay = bx - ax, by - ay
    h = clamp((pax * bax + pay * bay) / (bax * bax + bay * bay), 0.0, 1.0)
    return math.hypot(pax - bax * h, pay - bay * h) - r


# ----------------------------------------------------------------------------
# Marching squares -> closed loops
# ----------------------------------------------------------------------------
def contours(f, x0, x1, y0, y1, step):
    nx = int(math.ceil((x1 - x0) / step)) + 1
    ny = int(math.ceil((y1 - y0) / step)) + 1
    xs = [x0 + i * step for i in range(nx)]
    ys = [y0 + j * step for j in range(ny)]
    V = [[f(x, y) for x in xs] for y in ys]
    for row in V:
        for i, v in enumerate(row):
            if v == 0.0:
                row[i] = 1e-9

    def ep(kind, i, j):
        # point on grid edge: 'h' between (i,j)-(i+1,j); 'v' between (i,j)-(i,j+1)
        if kind == 'h':
            a, b = V[j][i], V[j][i + 1]
            t = a / (a - b)
            return (xs[i] + t * step, ys[j])
        a, b = V[j][i], V[j + 1][i]
        t = a / (a - b)
        return (xs[i], ys[j] + t * step)

    adj = {}

    def link(e1, e2):
        adj.setdefault(e1, []).append(e2)
        adj.setdefault(e2, []).append(e1)

    for j in range(ny - 1):
        for i in range(nx - 1):
            a, b, c, d = V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i]
            idx = (a < 0) | ((b < 0) << 1) | ((c < 0) << 2) | ((d < 0) << 3)
            if idx == 0 or idx == 15:
                continue
            eb, er, et, el = ('h', i, j), ('v', i + 1, j), ('h', i, j + 1), ('v', i, j)
            crossed = []
            if (a < 0) != (b < 0): crossed.append(eb)
            if (b < 0) != (c < 0): crossed.append(er)
            if (c < 0) != (d < 0): crossed.append(et)
            if (d < 0) != (a < 0): crossed.append(el)
            if len(crossed) == 2:
                link(crossed[0], crossed[1])
            else:  # saddle
                ctr = (a + b + c + d) / 4.0
                if (ctr < 0) == (a < 0):
                    link(eb, er); link(et, el)
                else:
                    link(eb, el); link(er, et)
    loops = []
    seen = set()
    for start in adj:
        if start in seen:
            continue
        loop = [start]
        seen.add(start)
        prev, cur = None, start
        while True:
            nbrs = adj[cur]
            nxt = nbrs[0] if nbrs[0] != prev else (nbrs[1] if len(nbrs) > 1 else None)
            if nxt is None or nxt == start:
                break
            if nxt in seen:
                break
            loop.append(nxt)
            seen.add(nxt)
            prev, cur = cur, nxt
        pts = [ep(*e) for e in loop]
        if len(pts) > 10:
            loops.append(pts)
    out = []
    for pts in loops:
        area = 0.5 * sum(pts[i][0] * pts[i - 1][1] - pts[i - 1][0] * pts[i][1] for i in range(len(pts)))
        if abs(area) > 2.0:
            out.append(pts)
    return out


def thin(pts, min_d=0.25):
    out = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) >= min_d:
            out.append(p)
    if math.hypot(out[-1][0] - out[0][0], out[-1][1] - out[0][1]) < min_d:
        out.pop()
    return [[round(x, 4), round(y, 4)] for x, y in out]


def rr_points(cx, cy, hx, hy, rt, rb, step=0.5):
    """Rounded rectangle outline (CCW), exact arcs + lines, sampled."""
    pts = []

    def arc(ccx, ccy, r, a0, a1):
        n = max(6, int(math.radians(abs(a1 - a0)) * r / step) + 1)
        for k in range(n):
            a = math.radians(a0 + (a1 - a0) * k / n)
            pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))

    def line(x0, y0, x1, y1):
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(L / step))
        for k in range(n):
            pts.append((x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n))

    # right edge (bottom->top)
    line(cx + hx, cy - hy + rb, cx + hx, cy + hy - rt)
    arc(cx + hx - rt, cy + hy - rt, rt, 0, 90)
    line(cx + hx - rt, cy + hy, cx - hx + rt, cy + hy)
    arc(cx - hx + rt, cy + hy - rt, rt, 90, 180)
    line(cx - hx, cy + hy - rt, cx - hx, cy - hy + rb)
    arc(cx - hx + rb, cy - hy + rb, rb, 180, 270)
    line(cx - hx + rb, cy - hy, cx + hx - rb, cy - hy)
    arc(cx + hx - rb, cy - hy + rb, rb, 270, 360)
    return [[round(x, 4), round(y, 4)] for x, y in pts]


# ----------------------------------------------------------------------------
# Derived geometry
# ----------------------------------------------------------------------------
def derived(P):
    d = {}
    A, B = P['A'], P['B']
    d['cx'] = (A + P['DBL']) / 2.0
    d['hx'], d['hy'] = A / 2.0, B / 2.0
    Rf = 530.0 / P['BC']
    Ra = Rf - P['t_apex']
    d['Ra'] = Ra
    # sag range around the apex outline
    pts = rr_points(0, 0, d['hx'], d['hy'], P['r_top'], P['r_bot'], step=0.3)
    sags = [Ra - math.sqrt(Ra * Ra - (x * x + y * y)) for x, y in pts]
    smin_, smax_ = min(sags), max(sags)
    d['sag_min'], d['sag_max'] = smin_, smax_
    z_apex0 = (P['D'] - (smin_ + smax_)) / 2.0
    d['z_apex0'] = z_apex0
    d['Zc'] = z_apex0 + Ra
    tanb = math.tan(math.radians(P['bevel_half']))
    g, c, N = P['groove_depth'], P['fit'], P['n_slices']
    dl = [-c + k * (g + c) / N for k in range(N + 1)]
    d['slices'] = [(-dl[k], max(dl[k + 1], 0.0) * tanb + P['w0']) for k in range(N)]  # (offset, half width)
    d['hw_mouth'] = g * tanb + P['w0']
    d['lip_min'] = (P['D'] - (smax_ - smin_) - 2 * d['hw_mouth']) / 2.0
    d['z_a'] = P['D'] + P['axis_gap']
    return d


DV = derived(P)


def lens_sd(x, y):
    """Apex outline SDF of the right lens, evaluated with |x| (both lenses)."""
    return sd_roundbox(abs(x) - DV['cx'], y, DV['hx'], DV['hy'], P['r_top'], P['r_bot'])


def endpiece(x, y, Xe):
    yh = P['y_h']
    return sd_roundbox(abs(x) - (Xe - 6.0), y - yh, 6.0, 8.5, 2.5, 2.5)


def pad_sd(x, y):
    ax = abs(x)
    cap = sd_capsule(ax, y, 7.4, -3.5, 9.0, -13.0, 1.9)
    return smax(cap, 0.6 - lens_sd(x, y), 0.8)


def box_from_extents(x0, x1, y0, y1):
    return (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2


# ----------------------------------------------------------------------------
# Styles: outer silhouettes
# ----------------------------------------------------------------------------
def style_classic(x, y):
    ax = abs(x)
    cx, cy, hx, hy = box_from_extents(5.2, 65.5, -19.0, 19.5)
    rim = sd_roundbox(ax - cx, y - cy, hx, hy, 10.2, 13.0)
    bridge = sd_roundbox(ax, y - 12.15, 13.0, 6.65, 2.0, 2.0)
    f = smin(rim, bridge, 3.0)
    f = smin(f, endpiece(x, y, 67.0), 5.0)
    gap = sd_roundbox(ax, y + 10.0, 5.0, 16.0, 5.0, 0.0)
    return smax(f, -gap, 1.5)


BROW = [(-4, 10.0), (-4, 20.4), (25, 21.0), (50, 22.4), (61, 23.4), (65.8, 22.2),
        (67.0, 18.5), (66.6, 9.0), (62, 6.0), (40, 11.0), (14, 11.0), (8, 10.0)]


def style_browline(x, y):
    ax = abs(x)
    cx, cy, hx, hy = box_from_extents(6.2, 64.0, -17.8, 17.0)
    rim = sd_roundbox(ax - cx, y - cy, hx, hy, 8.0, 11.8)
    brow = sd_poly(ax, y, BROW) - 0.8
    f = smin(rim, brow, 2.0)
    f = smin(f, endpiece(x, y, 67.0), 4.0)
    gap = sd_roundbox(ax, y + 8.0, 5.6, 17.0, 5.0, 0.0)
    return smax(f, -gap, 1.5)


BOLD = [(4.2, 21.5), (69.0, 21.5), (66.5, -10.0), (60.0, -21.0), (14.0, -21.0), (5.5, -11.0)]
BOLD_IN = inset_convex(BOLD, 2.5)


def style_bold(x, y):
    ax = abs(x)
    rim = sd_poly(ax, y, BOLD_IN) - 2.5
    bridge = sd_roundbox(ax, y - 14.2, 11.0, 6.7, 2.5, 2.5)
    f = smin(rim, bridge, 2.5)
    f = smin(f, endpiece(x, y, 69.0), 4.0)
    gap = sd_roundbox(ax, y + 9.0, 4.8, 16.0, 4.8, 0.0)
    return smax(f, -gap, 1.5)


def style_keyhole(x, y):
    ax = abs(x)
    cx, cy, hx, hy = box_from_extents(5.0, 65.5, -19.5, 19.5)
    rim = sd_roundbox(ax - cx, y - cy, hx, hy, 12.0, 15.0)
    bridge = sd_roundbox(ax, y - 9.4, 13.0, 9.4, 3.0, 3.0)
    f = smin(rim, bridge, 3.0)
    f = smin(f, endpiece(x, y, 67.0), 5.0)
    head = math.hypot(ax, y - 9.0) - 3.6
    neck = sd_roundbox(ax, y - 2.0, 2.6, 7.0, 0.0, 0.0)
    flare = sd_roundbox(ax, y + 12.0, 5.0, 12.0, 0.0, 0.0)
    k = smin(smin(head, neck, 1.0), flare, 2.5)
    return smax(f, -k, 1.0)


OCT = [(5, 12.5), (12, 19.5), (58.5, 19.5), (65.5, 12.5), (65.5, -10.5), (56.5, -19.5), (14, -19.5), (5, -10.5)]
OCT_IN = inset_convex(OCT, 1.2)


def style_geometric(x, y):
    ax = abs(x)
    rim = sd_poly(ax, y, OCT_IN) - 1.2
    low = sd_roundbox(ax, y - 5.0, 7.0, 2.6, 1.5, 1.5)
    top = sd_roundbox(ax, y - 18.6, 13.0, 1.9, 1.2, 1.2)
    f = smin(rim, low, 1.5)
    f = smin(f, top, 1.5)
    f = smin(f, endpiece(x, y, 67.0), 4.0)
    return f


STYLES = {
    "1_Classic":   dict(f=style_classic,   Xe=67.0, H0=6.0, desc="Classic rectangle: even 4-4.5 mm rims, flat-top bridge (closest to your old pair)"),
    "2_Browline":  dict(f=style_browline,  Xe=67.0, H0=7.5, rf=0.6, desc="Browline: heavy 8 mm brow bar, slim 2.8 mm lower rims"),
    "3_Bold":      dict(f=style_bold,      Xe=69.0, H0=8.5, desc="Bold: chunky 6 mm trapezoid rims, upswept top corners, wide temples"),
    "4_Keyhole":   dict(f=style_keyhole,   Xe=67.0, H0=6.0, desc="Keyhole: soft rounded rims with a vintage keyhole bridge"),
    "5_Geometric": dict(f=style_geometric, Xe=67.0, H0=5.0, rf=0.8, desc="Geometric: octagonal rims with a double (aviator-style) bridge"),
}


# ----------------------------------------------------------------------------
# Temple profile (in Y-Z), SDF along a centreline with tapering height
# ----------------------------------------------------------------------------
def temple_centerline():
    yh, za = P['y_h'], DV['z_a']
    th = math.radians(P['panto'])
    pts = []
    s = 0.0
    y, z = yh, za
    dy, dz = -math.sin(th), math.cos(th)
    ds = 1.0
    while s < P['bend_at']:
        pts.append((s, y, z)); y += dy * ds; z += dz * ds; s += ds
    # bend: rotate direction toward -y
    R = P['bend_R']
    n = int(math.radians(P['bend_deg']) * R / ds)
    dth = math.radians(P['bend_deg']) / n
    for _ in range(n):
        pts.append((s, y, z))
        a = math.atan2(dy, dz) - dth  # angle measured from +z toward +y
        dz, dy = math.cos(a), math.sin(a)
        y += dy * ds; z += dz * ds; s += ds
    while s <= P['temple_len']:
        pts.append((s, y, z)); y += dy * ds; z += dz * ds; s += ds
    return pts


def temple_sd_factory(H0):
    cl = temple_centerline()
    L = P['temple_len']
    b = P['bend_at']

    def h(s):
        if s < 12: return H0
        if s < b: return H0 + (4.2 - H0) * (s - 12) / (b - 12)
        return 4.2 + (3.6 - 4.2) * (s - b) / (L - b)

    segs = []
    for i in range(len(cl) - 1):
        s0, y0, z0 = cl[i]
        s1, y1, z1 = cl[i + 1]
        segs.append((y0, z0, y1, z1, h(s0) / 2, h(s1) / 2))
    zfront = DV['z_a'] + P['knR'] + 0.3

    def f(y, z):
        best = 1e9
        for (y0, z0, y1, z1, r0, r1) in segs:
            # quick reject
            if abs(z - z0) > 6 and abs(z - z1) > 6 and (z - z0) * (z - z1) > 0:
                continue
            pax, pay = y - y0, z - z0
            bax, bay = y1 - y0, z1 - z0
            t = clamp((pax * bax + pay * bay) / (bax * bax + bay * bay), 0.0, 1.0)
            dd = math.hypot(pax - bax * t, pay - bay * t) - (r0 + (r1 - r0) * t)
            if dd < best:
                best = dd
        return smax(best, zfront - z, 1.0)

    return f, cl


# ----------------------------------------------------------------------------
# Command builders
# ----------------------------------------------------------------------------
def spline_cmds(loops, tol=0.02):
    return [{"command": "sketch.spline.fit_tolerance",
             "params": {"points": lp, "periodic": True, "tolerance": tol}} for lp in loops]


def sketch_block(name, plane, offset, loops, tol=0.02):
    sk = {"plane": plane, "name": name}
    if offset:
        sk["offset"] = offset
    return ([{"command": "sketch.create", "params": sk}] + spline_cmds(loops, tol) +
            [{"command": "sketch.finish", "params": {}}])


def groove_cmds(cx, cy, prefix, mirror=True, target="Frame"):
    """Stepped V-groove following the lens apex sphere + aperture; cuts target."""
    cmds = []
    hx, hy, rt, rb = DV['hx'], DV['hy'], P['r_top'], P['r_bot']
    Ra, Zc = DV['Ra'], DV['Zc']
    names = []
    for k, (off, hw) in enumerate(DV['slices']):
        nm = f"{prefix}G{k}"
        loop = rr_points(cx, cy, hx + off, hy + off, rt + off, rb + off, step=0.4)
        cmds += sketch_block(f"{nm}_sk", "XY", -1, [loop], tol=0.005)
        cmds.append({"command": "solid.extrude", "params": {"distance": P['D'] + 2, "operation": "new",
                                                            "name": nm, "body_name": nm}})
        cmds.append({"command": "solid.sphere", "params": {"radius": round(Ra + hw, 4), "center": [cx, cy, round(Zc, 4)],
                                                           "operation": "intersect", "targets": [nm], "name": nm + "_so"}})
        cmds.append({"command": "solid.sphere", "params": {"radius": round(Ra - hw, 4), "center": [cx, cy, round(Zc, 4)],
                                                           "operation": "cut", "targets": [nm], "name": nm + "_si"}})
        names.append(nm)
    g = P['groove_depth']
    ap = f"{prefix}Ap"
    loop = rr_points(cx, cy, hx - g, hy - g, rt - g, rb - g, step=0.4)
    cmds += sketch_block(ap + "_sk", "XY", -1, [loop], tol=0.005)
    cmds.append({"command": "solid.extrude", "params": {"distance": P['D'] + P['pad_depth'] + 4, "operation": "new",
                                                        "name": ap, "body_name": ap}})
    tool = names[0]
    cmds.append({"command": "solid.combine", "params": {"target": tool, "tools": names[1:] + [ap],
                                                        "operation": "join", "name": prefix + "GrooveTool"}})
    tools = [tool]
    if mirror:
        cmds.append({"command": "solid.mirror", "params": {"bodies": [tool], "plane": "YZ", "name": prefix + "GrooveMirror"}})
        tools.append(tool + " (2)")
    cmds.append({"command": "solid.combine", "params": {"target": target, "tools": tools, "operation": "cut",
                                                        "name": prefix + "LensSeat"}})
    return cmds


def knuckle_cmds(Xe, side):
    """Frame knuckles (top+bottom) on one side (+1 right, -1 left), joined to Frame."""
    R, yh, za, D = P['knR'], P['y_h'], DV['z_a'], P['D']
    xa = side * (Xe - R)
    cmds = []
    for (y0, y1, tag) in [(yh + 2.4, yh + 6.5, "Top"), (yh - 6.5, yh - 2.4, "Bot")]:
        zb0 = D - 1.0
        cmds.append({"command": "solid.box", "params": {
            "length": 2 * R, "width": round(y1 - y0, 4), "height": round(za - zb0, 4),
            "center": [round(xa, 4), round((y0 + y1) / 2, 4), round((za + zb0) / 2, 4)],
            "operation": "join", "targets": ["Frame"], "name": f"Knuckle{tag}{'R' if side > 0 else 'L'}_blk"}})
        cmds.append({"command": "solid.cylinder", "params": {
            "radius": R, "height": round(y1 - y0, 4), "base": [round(xa, 4), round(y0, 4), round(za, 4)],
            "axis": [0, 1, 0], "operation": "join", "targets": ["Frame"],
            "name": f"Knuckle{tag}{'R' if side > 0 else 'L'}_cyl"}})
    cmds.append({"command": "solid.cylinder", "params": {
        "diameter": P['pin_frame'], "height": 14.0, "base": [round(xa, 4), round(yh - 7.0, 4), round(za, 4)],
        "axis": [0, 1, 0], "operation": "cut", "targets": ["Frame"], "name": f"PinHole{'R' if side > 0 else 'L'}"}})
    return cmds


def temple_cmds(Xe, side, loops):
    R, yh, za, D, T = P['knR'], P['y_h'], DV['z_a'], P['D'], P['T']
    xa_abs = Xe - R
    nm = "Temple_R" if side > 0 else "Temple_L"
    x_in = xa_abs - 0.6  # inner face |x|
    off = x_in if side > 0 else -Xe
    cmds = sketch_block(nm + "_sk", "YZ", off, loops, tol=0.02)
    cmds.append({"command": "solid.extrude", "params": {"distance": T, "operation": "new", "name": nm + "_arm", "body_name": nm}})
    return cmds


def temple_knuckle_cmds(Xe, side):
    R, yh, za, D, T = P['knR'], P['y_h'], DV['z_a'], P['D'], P['T']
    xa = side * (Xe - R)
    nm = "Temple_R" if side > 0 else "Temple_L"
    x_in, x_out = side * (Xe - R - 0.6), side * Xe
    zf = D + P['stub_gap']
    zb = za + 4.0
    cmds = [
        {"command": "solid.box", "params": {
            "length": T, "width": 4.2, "height": round(zb - zf, 4),
            "center": [round((x_in + x_out) / 2, 4), yh, round((zf + zb) / 2, 4)],
            "operation": "join", "targets": [nm], "name": nm + "_kblk"}},
        {"command": "solid.cylinder", "params": {
            "radius": R, "height": 4.2, "base": [round(xa, 4), round(yh - 2.1, 4), round(za, 4)],
            "axis": [0, 1, 0], "operation": "join", "targets": [nm], "name": nm + "_kcyl"}},
        {"command": "solid.cylinder", "params": {
            "diameter": P['pin_temple'], "height": 8.0, "base": [round(xa, 4), round(yh - 4.0, 4), round(za, 4)],
            "axis": [0, 1, 0], "operation": "cut", "targets": [nm], "name": nm + "_pin"}},
    ]
    return cmds


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def write(path, cmds):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        json.dump({"commands": cmds}, fh)


def build_style(name, root):
    st = STYLES[name]
    Xe = st['Xe']
    f = st['f']
    D = P['D']
    out = os.path.join(root, "build", name)
    loops = contours(f, -Xe - 3, Xe + 3, -27, 30, GRID)
    loops = [thin(lp, 0.2) for lp in loops]
    # pick points for fillets: topmost point of each loop
    picks = []
    for lp in loops:
        p = max(lp, key=lambda q: q[1] - 0.001 * abs(q[0]))
        picks.append(p)
    pad_loops = [thin(lp, 0.2) for lp in contours(pad_sd, -14, 14, -17, 0, 0.1)]

    s1 = [{"command": "new_design", "params": {}}]
    s1 += sketch_block("Outline", "XY", 0, loops)
    s1.append({"command": "solid.extrude", "params": {"distance": D, "operation": "new", "name": "FrontPlate", "body_name": "Frame"}})
    write(os.path.join(out, "s1_plate.json"), s1)

    s2 = [{"command": "solid.fillet", "params": {"edges": [[p[0], p[1], 0.0] for p in picks], "radius": st.get('rf', 1.0),
                                                 "body": "Frame", "name": "FrontRound"}},
          {"command": "solid.fillet", "params": {"edges": [[p[0], p[1], D] for p in picks], "radius": min(0.6, st.get('rf', 1.0) - 0.05),
                                                 "body": "Frame", "name": "BackRound"}}]
    write(os.path.join(out, "s2_round.json"), s2)

    s3 = sketch_block("Pads_sk", "XY", 0, pad_loops)
    s3.append({"command": "solid.extrude", "params": {"distance": D + P['pad_depth'], "operation": "join",
                                                      "name": "NosePads"}})
    for side in (1, -1):
        s3 += knuckle_cmds(Xe, side)
    write(os.path.join(out, "s3_pads_hinge.json"), s3)

    s4 = groove_cmds(DV['cx'], 0.0, "")
    write(os.path.join(out, "s4_lens_seat.json"), s4)

    tf, cl = temple_sd_factory(st['H0'])
    ys = [p[1] for p in cl]; zs = [p[2] for p in cl]
    tloops = contours(tf, min(ys) - 6, max(ys) + 6, min(zs) - 1, max(zs) + 4, 0.2)
    tloops = [thin(lp, 0.25) for lp in tloops]
    s5 = []
    for side in (1, -1):
        s5 += temple_cmds(Xe, side, tloops)
    write(os.path.join(out, "s5_temples.json"), s5)

    s6 = []
    for side in (1, -1):
        s6 += temple_knuckle_cmds(Xe, side)
    write(os.path.join(out, "s6_temple_hinge.json"), s6)

    # temple edge rounding + print faces + exports
    SCOUT = os.environ.get("SC_DIR", "SOLIDCRAFT_SESSION_DIR") + "/out/" + name + "/" + name  # SolidCraft can only write its session temp folder
    cm = cl[40]
    hh = st['H0'] + (4.2 - st['H0']) * (28.0 / (P['bend_at'] - 12.0))
    th = math.radians(P['panto'])
    ey, ez = cm[1] + hh / 2 * math.cos(th), cm[2] + hh / 2 * math.sin(th)
    xin = Xe - P['knR'] - 0.6
    s7 = []
    for side, nm in ((1, "Temple_R"), (-1, "Temple_L")):
        for xx, tag in ((Xe, "o"), (xin, "i")):
            s7.append({"command": "solid.fillet", "params": {"edges": [[side * xx, round(ey, 3), round(ez, 3)]], "radius": 0.5,
                                                             "body": nm, "name": f"{nm}_round_{tag}"}})
    write(os.path.join(out, "s5b_temple_round.json"), s7)
    s8 = [{"command": "body.print_face", "params": {"body": "Frame", "point": [35, 17.2, 0]}},
          {"command": "body.print_face", "params": {"body": "Temple_R", "point": [Xe, round(cm[1], 3), round(cm[2], 3)]}},
          {"command": "body.print_face", "params": {"body": "Temple_L", "point": [-Xe, round(cm[1], 3), round(cm[2], 3)]}},
          {"command": "file.export", "params": {"path": SCOUT + "_all.3mf", "lay_on_print_faces": True, "quality": "fine"}},
          {"command": "file.export_stl", "params": {"path": SCOUT + "_Frame.stl", "bodies": ["Frame"], "lay_on_print_faces": True, "quality": "fine"}},
          {"command": "file.export_stl", "params": {"path": SCOUT + "_Temple_R.stl", "bodies": ["Temple_R"], "lay_on_print_faces": True, "quality": "fine"}},
          {"command": "file.export_stl", "params": {"path": SCOUT + "_Temple_L.stl", "bodies": ["Temple_L"], "lay_on_print_faces": True, "quality": "fine"}},
          {"command": "file.export", "params": {"path": SCOUT + "_assembled.step", "format": "step"}},
          {"command": "file.export_stl", "params": {"path": SCOUT + "_assembled_preview.stl", "quality": "standard"}},
          {"command": "save", "params": {"path": SCOUT + ".sc"}}]
    write(os.path.join(out, "s7_finish.json"), s8)
    full = []
    for fn in ("s1_plate", "s2_round", "s3_pads_hinge", "s4_lens_seat", "s5_temples", "s5b_temple_round", "s6_temple_hinge"):
        full += json.load(open(os.path.join(out, fn + ".json")))["commands"]
    full.append({"command": "measure", "params": {"summary": True}})
    write(os.path.join(out, "full_build.json"), full)

    meta = dict(name=name, Xe=Xe, loops=len(loops), loop_pts=[len(l) for l in loops], picks=picks,
                temple_loops=len(tloops), temple_pts=[len(l) for l in tloops], pad_loops=len(pad_loops),
                temple_pick=None)
    # a point on each temple's outer face, and on each temple's perimeter edge, for print faces / fillets
    s_mid = 40
    c = cl[s_mid]
    meta['temple_mid'] = [c[1], c[2]]
    with open(os.path.join(out, "meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    return meta


def build_fit_rings(root):
    global DV
    out = os.path.join(root, "build", "0_FitTest")
    D = P['D']
    cmds = [{"command": "new_design", "params": {}}]
    hx, hy, rt, rb = DV['hx'], DV['hy'], P['r_top'], P['r_bot']
    fits = [0.0, 0.15, 0.30]
    saved = P['fit']
    for i, ft in enumerate(fits):
        cy = i * 45.0
        nm = f"Ring{i+1}"
        loop = rr_points(0.0, cy, hx + 3.5, hy + 3.5, rt + 3.5, rb + 3.5, step=0.4)
        cmds += sketch_block(nm + "_sk", "XY", 0, [loop], tol=0.005)
        cmds.append({"command": "solid.extrude", "params": {"distance": D, "operation": "new", "name": nm, "body_name": nm}})
        P['fit'] = ft
        DV = derived(P)
        cmds += groove_cmds(0.0, cy, f"R{i+1}", mirror=False, target=nm)
        for n in range(i + 1):
            cmds.append({"command": "solid.cylinder", "params": {
                "diameter": 2.0, "height": D + 2, "base": [-hx - 3.5 + 8 + 3 * n, cy - hy - 3.5, -1],
                "operation": "cut", "targets": [nm], "name": f"{nm}_mark{n}"}})
    P['fit'] = saved
    DV = derived(P)
    write(os.path.join(out, "s1_rings.json"), cmds)


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    which = sys.argv[1:] or list(STYLES) + ["fit"]
    print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in DV.items() if k != 'slices'}))
    print("slices (offset, half-width):", [(round(a, 3), round(b, 3)) for a, b in DV['slices']])
    for w in which:
        if w == "fit":
            build_fit_rings(root)
            print("fit rings written")
        else:
            m = build_style(w, root)
            print(w, m['loops'], m['loop_pts'], "temple", m['temple_pts'], "pads", m['pad_loops'])
