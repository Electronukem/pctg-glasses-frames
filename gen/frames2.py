"""
Curved, slim eyeglass frames v2 (5 styles) + fit-test kit, for the lenses traced from the photo.

Each half-frame is built in a LOCAL frame where the right lens (OD) sits at (cx, 0) and the
rim is a shell that follows the lens's front-surface sphere. The half is then turned by the
wrap angle about the vertical axis (temporal side swings back), trimmed at x = 0 and mirrored.
Hinges and temples are added in GLOBAL coordinates.

Coordinates (mm): X = wearer's right, Y = up, Z = toward the face.
Print: frame stands upright on the small flat 'foot' under the rims, with break-off ribs in the
lens openings; temples lie on their outer face.
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from frames import contours, thin, smin, smax, sd_roundbox, sd_capsule, sd_poly, clamp, write, sketch_block  # noqa

# ----------------------------------------------------------------------------
# PARAMETERS
# ----------------------------------------------------------------------------
P = dict(
    DBL=18.0,          # gap between the lenses: the original frame is a 50-18-137 (Goggles4U 141784-c); 15 was too narrow for the nose
    BC=3.5,            # lens front base curve: the printed gauges read about 3.5 (2026-12-20)
    t_apex=1.0,        # bevel apex behind the lens front surface
    d_f=1.85,          # rim front surface in front of the apex sphere
    d_b=1.85,          # rim back surface behind the apex sphere  -> rim depth 3.7 mm
    g=0.70,            # lip overlap onto the lens (groove depth)
    fit=0.25,          # radial clearance at the groove bottom with the split open; closing the split takes up about 0.24
    bevel_half=57.5, w0=0.10, n_slices=5,
    # hinge (frame has ONE middle knuckle, temple has two ears)
    y_h=7.0, knR=2.4, T=2.6, axis_gap=2.8, stub_gap=0.3,
    k_frame=3.4, k_gap=0.2, k_ear=2.5,
    pin_frame=2.1,     # free-running hole in frame knuckle (1.75 mm filament pin)
    pin_temple=1.8,    # grip holes in the temple ears
    pad_depth=2.5,
    temple_len=137.0, bend_at=98.0, bend_R=28.0, bend_deg=40.0, panto=7.0,
    rib_pitch=6.0, rib_t=0.8, rib_gap=0.25, foot=0.3,
    tie_y=(-11.0, -4.0, 3.0, 10.0), tie_h=0.8, tie_d=1.6,   # crossbars between the ribs
    # split rim: a solid rim can't stretch over the lens (the first test rim snapped), so each rim
    # is cut through at the temple side and closed again with a 1.75 mm filament pin
    split=True,
    # print the frame and test rims lying flat, face side down (gen/make_gcode.py turns them). Upright,
    # the split test rim snapped twice across its layer lines. Flat needs no support grid in the openings.
    flat_print=True,
    split_y=0.0,       # apex of the cut, local y
    split_gap=1.5,     # vertical gap of the cut: squeezing it shut shortens the groove by 1.5 mm and grips the lens
    split_w=3.5,       # half-width of the roof-shaped cut, across the rim depth
    lug_drop=8.0,      # clamp block runs down to split_y - lug_drop at the rim, 45 deg underside
    lug_w=5.6,         # clamp block width, from just inside the rim to Xe
    clamp_d=1.8, clamp_in=2.1,   # clamp pin hole and its distance in from the block's outer edge
)
SC_DIR = os.environ.get("SC_DIR", "SOLIDCRAFT_SESSION_DIR")  # set SC_DIR to the SolidCraft MCP temp folder; it changes every CAD session
GRID = 0.15

# ----------------------------------------------------------------------------
# Lens outline (traced) and its SDF
# ----------------------------------------------------------------------------
LENS = [tuple(p) for p in json.load(open(os.path.join(HERE, "lens_outline.json")))["points"]]  # CCW, centred
# The traced shape, scaled to the original frame's listed lens size (eye width 50, eye height 35). The trace
# measured 49.8 x 34.4; the first full frame printed from it would not close round the lens.
LENS_SIZE = (50.0, 35.0)
_a = max(p[0] for p in LENS) - min(p[0] for p in LENS)
_b = max(p[1] for p in LENS) - min(p[1] for p in LENS)
LENS = [(x * LENS_SIZE[0] / _a, y * LENS_SIZE[1] / _b) for x, y in LENS]
A = max(p[0] for p in LENS) - min(p[0] for p in LENS)
B = max(p[1] for p in LENS) - min(p[1] for p in LENS)
CX = (A + P['DBL']) / 2.0
RA = 530.0 / P['BC'] - P['t_apex']
ZC = RA
STACK = P['k_frame'] + 2 * P['k_gap'] + 2 * P['k_ear']


def offset_outline(d, step=0.4, cx=0.0, cy=0.0):
    n = len(LENS)
    out = []
    for i in range(n):
        ax, ay = LENS[i - 1]
        bx, by = LENS[(i + 1) % n]
        tx, ty = bx - ax, by - ay
        L = math.hypot(tx, ty)
        nx, ny = ty / L, -tx / L          # outward for CCW
        out.append((LENS[i][0] + nx * d + cx, LENS[i][1] + ny * d + cy))
    return thin(out, step)


def _build_grid():
    cache = os.path.join(HERE, "..", "build", "lens_sdf_grid.json")
    poly = LENS[::4]
    x0, y0, st, nx, ny = -40.0, -32.0, 0.25, 321, 257
    if os.path.exists(cache):
        g = json.load(open(cache))
        if g.get('n') == len(LENS) and abs(g.get('A', 0) - A) < 1e-6:
            return g
    V = [[sd_poly(x0 + i * st, y0 + j * st, poly) for i in range(nx)] for j in range(ny)]
    g = dict(x0=x0, y0=y0, st=st, nx=nx, ny=ny, V=V, n=len(LENS), A=A)
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    json.dump(g, open(cache, "w"))
    return g


G = _build_grid()


def lens_sd(x, y):
    """Signed distance to the lens outline (lens centred at 0,0)."""
    fx = (x - G['x0']) / G['st']; fy = (y - G['y0']) / G['st']
    if fx < 0 or fy < 0 or fx >= G['nx'] - 1 or fy >= G['ny'] - 1:
        return max(abs(x) - A / 2, abs(y) - B / 2)
    i, j = int(fx), int(fy); u, v = fx - i, fy - j
    V = G['V']
    return (V[j][i] * (1 - u) * (1 - v) + V[j][i + 1] * u * (1 - v) +
            V[j + 1][i] * (1 - u) * v + V[j + 1][i + 1] * u * v)


def smoothstep(a, b, t):
    t = clamp((t - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------
# Styles (local coords, right half; ax = |x|)
# ----------------------------------------------------------------------------
X_NASAL = CX - A / 2          # nasal lens edge
X_TEMP = CX + A / 2           # temporal lens edge


def endpiece(ax, y, Xe, k=2.5):
    e = sd_roundbox(ax - (Xe - 4.5), y - P['y_h'], 4.5, STACK / 2 + 1.0, 2.0, 2.0)
    if P['split']:   # clamp block below the hinge: the rim is cut through it at split_y
        x0, yb = Xe - P['lug_w'], P['split_y'] - P['lug_drop']
        box = sd_roundbox(ax - (x0 + Xe) / 2, y - (yb + P['y_h']) / 2, (Xe - x0) / 2, (P['y_h'] - yb) / 2, 1.0, 1.0)
        under = -((y - yb) - (ax - x0)) / math.sqrt(2)      # 45 deg underside: prints without support
        e = min(e, max(box, under))
    return e


def lens_edge_x(y):
    """x of the lens's temple-side edge at height y (lens centred at 0)."""
    return max(p[0] for p in LENS if abs(p[1] - y) < 0.4)


def split_cut_cmds(x_from, x_to, zc, target, prefix):
    """Cut the rim through at split_y with a roof-shaped (/\\) slot, x_from..x_to (local x).
    Both faces of the slot are at 45 deg, so the part above it prints without support."""
    ys, g, w = P['split_y'], P['split_gap'], P['split_w']
    pts = [[ys - w, zc - w], [ys, zc], [ys - w, zc + w], [ys - w + g, zc + w], [ys + g, zc], [ys - w + g, zc - w]]
    pts = [[round(u, 4), round(v, 4)] for u, v in pts]
    return [{"command": "sketch.create", "params": {"plane": "YZ", "offset": round(x_from, 4), "name": prefix + "Split_sk"}},
            {"command": "sketch.line", "params": {"points": pts, "closed": True}},
            {"command": "sketch.finish", "params": {}},
            {"command": "solid.extrude", "params": {"distance": round(x_to - x_from, 4), "operation": "cut",
                                                    "targets": [target], "name": prefix + "SplitCut"}}]


def clamp_hole_cmd(gx, gz, y0, y1, target, name):
    return {"command": "solid.cylinder", "params": {"diameter": P['clamp_d'], "height": round(y1 - y0, 4),
            "base": [round(gx, 4), round(y0, 4), round(gz, 4)], "axis": [0, 1, 0], "operation": "cut",
            "targets": [target], "name": name}}


def style_slim(ax, y, Xe):
    rim = lens_sd(ax - CX, y) - 1.7
    br = sd_roundbox(ax, y - 9.0, X_NASAL + 1.0, 1.5, 1.0, 1.0)
    f = smin(rim, br, 1.5)
    return smin(f, endpiece(ax, y, Xe), 2.5)


def style_wrap(ax, y, Xe):
    w = 1.6 + 0.8 * smoothstep(-4, 10, y)
    rim = lens_sd(ax - CX, y) - w
    br = sd_roundbox(ax, y - 11.0, X_NASAL + 1.0, 1.4, 1.0, 1.0)
    low = sd_roundbox(ax, y - 4.5, X_NASAL + 0.5, 0.9, 0.8, 0.8)   # thin second bar
    f = smin(smin(rim, br, 1.5), low, 1.0)
    return smin(f, endpiece(ax, y, Xe), 3.0)


def style_browline(ax, y, Xe):
    w = 1.4 + 3.0 * smoothstep(3.0, 13.0, y)
    rim = lens_sd(ax - CX, y) - w
    br = sd_roundbox(ax, y - 14.4, X_NASAL + 2.0, 2.4, 1.5, 1.5)
    f = smin(rim, br, 2.0)
    return smin(f, endpiece(ax, y, Xe), 3.0)


def style_keyhole(ax, y, Xe):
    rim = lens_sd(ax - CX, y) - 1.9
    br = sd_roundbox(ax, y - 8.6, X_NASAL + 1.2, 4.0, 2.0, 2.0)
    f = smin(rim, br, 2.0)
    f = smin(f, endpiece(ax, y, Xe), 2.5)
    head = math.hypot(ax, y - 7.0) - 2.6
    neck = sd_roundbox(ax, y - 2.0, 1.8, 5.0, 0.0, 0.0)
    flare = sd_roundbox(ax, y + 8.0, 4.0, 10.0, 0.0, 0.0)
    k = smin(smin(head, neck, 1.0), flare, 2.0)
    return smax(f, -k, 1.0)


def style_cateye(ax, y, Xe):
    w = 1.6 + 0.6 * smoothstep(0, 12, y)
    rim = lens_sd(ax - CX, y) - w
    wing = sd_capsule(ax, y, CX + 4.0, 17.6, Xe - 2.2, 16.4, 2.5)
    br = sd_roundbox(ax, y - 10.5, X_NASAL + 1.0, 1.6, 1.0, 1.0)
    f = smin(rim, br, 1.5)
    f = smin(f, wing, 5.0)
    return smin(f, endpiece(ax, y, Xe), 3.0)


STYLES = {
    "6_Slim":     dict(f=style_slim,     w_h=1.7, wrap=6.0, H1=5.0, desc="Slim: 2.4 mm rims all round, straight bar bridge - closest to your old pair"),
    "7_Wrap":     dict(f=style_wrap,     w_h=2.3, wrap=10.0, H1=5.5, desc="Wrap: strongest 10 deg face wrap, slightly heavier top, double bridge"),
    "8_Browline": dict(f=style_browline, w_h=3.6, wrap=6.0, H1=5.5, desc="Browline: 4.4 mm brow, 2.1 mm lower rims"),
    "9_Keyhole":  dict(f=style_keyhole,  w_h=1.9, wrap=5.0, H1=5.0, desc="Keyhole: soft 2.6 mm rims with a vintage keyhole bridge"),
    "10_CatEye":  dict(f=style_cateye,   w_h=2.2, wrap=7.0, H1=5.5, desc="Cat-eye: upswept outer top corners"),
}


def xe_of(st):
    return X_TEMP + st['w_h'] + 3.6


# ----------------------------------------------------------------------------
# Geometry helpers (local <-> global)
# ----------------------------------------------------------------------------
def sph_z(x, y, R):
    """local z of the sphere of radius R (centre (CX,0,ZC)) at (x, y)."""
    return ZC - math.sqrt(R * R - (x - CX) ** 2 - y * y)


def to_global(x, y, z, th):
    c, s = math.cos(th), math.sin(th)
    return (x * c - z * s, y, x * s + z * c)


def rot_matrix(th):
    c, s = math.cos(th), math.sin(th)
    return [[c, 0, -s, 0], [0, 1, 0, 0], [s, 0, c, 0]]


def shell_cmds(targets, tag, Rf=None, Rb=None):
    Rf = RA + P['d_f'] if Rf is None else Rf
    Rb = RA - P['d_b'] if Rb is None else Rb
    return [{"command": "solid.sphere", "params": {"radius": round(Rf, 4), "center": [round(CX, 4), 0, round(ZC, 4)],
                                                   "operation": "intersect", "targets": targets, "name": tag + "_front"}},
            {"command": "solid.sphere", "params": {"radius": round(Rb, 4), "center": [round(CX, 4), 0, round(ZC, 4)],
                                                   "operation": "cut", "targets": targets, "name": tag + "_back"}}]


def groove_slices():
    tanb = math.tan(math.radians(P['bevel_half']))
    g, c, N = P['g'], P['fit'], P['n_slices']
    dl = [-c + k * (g + c) / N for k in range(N + 1)]
    return [(-dl[k], max(dl[k + 1], 0.0) * tanb + P['w0']) for k in range(N)]


def groove_cmds(cx, target, prefix, fit=None):
    saved = P['fit']
    if fit is not None:
        P['fit'] = fit
    cmds, names = [], []
    for k, (off, hw) in enumerate(groove_slices()):
        nm = f"{prefix}G{k}"
        cmds += sketch_block(nm + "_sk", "XY", -5, [offset_outline(off, 0.4, cx)], tol=0.005)
        cmds.append({"command": "solid.extrude", "params": {"distance": 22, "operation": "new", "name": nm, "body_name": nm}})
        cmds += shell_cmds([nm], nm, Rf=RA + hw, Rb=RA - hw)
        names.append(nm)
    ap = prefix + "Ap"
    cmds += sketch_block(ap + "_sk", "XY", -5, [offset_outline(-P['g'], 0.4, cx)], tol=0.005)
    cmds.append({"command": "solid.extrude", "params": {"distance": 22, "operation": "new", "name": ap, "body_name": ap}})
    cmds.append({"command": "solid.combine", "params": {"target": names[0], "tools": names[1:] + [ap],
                                                        "operation": "join", "name": prefix + "GrooveTool"}})
    cmds.append({"command": "solid.combine", "params": {"target": target, "tools": [names[0]], "operation": "cut",
                                                        "name": prefix + "LensSeat"}})
    P['fit'] = saved
    return cmds


def aperture_y_range(cx, x0, x1):
    """min top / min bottom of the aperture outline over x in [x0, x1] (lens at cx)."""
    pts = offset_outline(-P['g'], 0.05, cx)
    top = [p[1] for p in pts if x0 - 0.05 <= p[0] <= x1 + 0.05 and p[1] > 0]
    bot = [p[1] for p in pts if x0 - 0.05 <= p[0] <= x1 + 0.05 and p[1] < 0]
    return min(top), min(bot)


def rib_cmds(cx, prefix):
    """One break-off support grid for a lens opening at cx (local frame). Returns (cmds, body name).

    Upright ribs stand on the bottom lip and stop rib_gap below the top lip. Alone they'd be
    0.8 mm wide and 33 mm tall and would sway under the nozzle, so crossbars tie them together."""
    pts = offset_outline(-P['g'], 0.2, cx)
    xmin = min(p[0] for p in pts) + 3.0
    xmax = max(p[0] for p in pts) - 3.0
    n = int((xmax - xmin) / P['rib_pitch']) + 1
    pitch = (xmax - xmin) / (n - 1)
    t, ht = P['rib_t'], P['tie_h']
    cmds, ribs, ties, spans = [], [], [], []

    def box(nm, x0, x1, y0, y1):
        cmds.append({"command": "solid.box", "params": {"length": round(x1 - x0, 4), "width": round(y1 - y0, 4), "height": 22,
                                                        "center": [round((x0 + x1) / 2, 4), round((y0 + y1) / 2, 4), 6.0],
                                                        "operation": "new", "name": nm, "body_name": nm}})

    def shell(targets, tag, rf, rb):
        for r, op, e in ((rf, "intersect", "_front"), (rb, "cut", "_back")):
            cmds.append({"command": "solid.sphere", "params": {"radius": round(r, 4), "center": [round(cx, 4), 0, round(ZC, 4)],
                                                               "operation": op, "targets": targets, "name": tag + e}})

    for k in range(n):
        xr = xmin + k * pitch
        yt, yb = aperture_y_range(cx, xr - t / 2, xr + t / 2)
        y0, y1 = yb - 0.5, yt - P['rib_gap']   # the foot is trimmed to the lip's curve below
        ribs.append(f"{prefix}Rib{k}")
        box(ribs[-1], xr - t / 2, xr + t / 2, y0, y1)
        spans.append((xr, y0, y1))
    for j, y in enumerate(P['tie_y']):
        xs = [xr for xr, y0, y1 in spans if y0 + 0.5 < y - ht / 2 and y + ht / 2 < y1 - 0.5]
        if len(xs) > 1:
            ties.append(f"{prefix}Tie{j}")
            box(ties[-1], xs[0], xs[-1], y - ht / 2, y + ht / 2)
    shell(ribs, prefix + "RibShell", RA + P['d_f'], RA - P['d_b'])
    shell(ties, prefix + "TieShell", RA + P['tie_d'] / 2, RA - P['tie_d'] / 2)
    cmds.append({"command": "solid.combine", "params": {"target": ribs[0], "tools": ribs[1:] + ties, "operation": "join",
                                                        "name": prefix + "RibGrid"}})
    # feet follow the lip (0.1 mm into it), so each rib stands on the rim over its whole width
    trim = prefix + "RibTrim"
    cmds += sketch_block(trim + "_sk", "XY", -5, [offset_outline(-P['g'] + 0.1, 0.4, cx)], tol=0.005)
    cmds.append({"command": "solid.extrude", "params": {"distance": 22, "operation": "new", "name": trim, "body_name": trim}})
    cmds.append({"command": "solid.combine", "params": {"target": ribs[0], "tools": [trim], "operation": "intersect",
                                                        "name": prefix + "RibFeet"}})
    return cmds, ribs[0]


# ----------------------------------------------------------------------------
# Hinge placement (global)
# ----------------------------------------------------------------------------
def hinge_geom(Xe, th):
    yh, R = P['y_h'], P['knR']
    zb = sph_z(Xe, yh, RA - P['d_b'])
    X_out = Xe * math.cos(th) - zb * math.sin(th) - 0.1
    x_a = X_out - R
    Zs = []
    for i in range(0, 121):
        x = Xe - 9.0 + i * 0.075
        for y in (yh - STACK / 2, yh, yh + STACK / 2):
            gx, _, gz = to_global(x, y, sph_z(x, y, RA - P['d_b']), th)
            if x_a - R - 0.6 <= gx <= X_out:
                Zs.append(gz)
    z_s = max(Zs) + 0.2
    z0 = min(Zs) - 0.8
    z_a = z_s + P['axis_gap']
    return dict(X_out=X_out, x_a=x_a, z_s=z_s, z0=z0, z_a=z_a)


def frame_hinge_cmds(h, side):
    R, yh, kf = P['knR'], P['y_h'], P['k_frame']
    s = side
    tag = "R" if side > 0 else "L"
    xo, xa, z0, zs, za = h['X_out'], h['x_a'], h['z0'], h['z_s'], h['z_a']
    xi = xa - R
    c = []
    c.append({"command": "solid.box", "params": {
        "length": round(xo - xi, 4), "width": round(STACK, 4), "height": round(zs - z0, 4),
        "center": [round(s * (xo + xi) / 2, 4), yh, round((zs + z0) / 2, 4)],
        "operation": "join", "targets": ["Frame"], "name": f"StopBlock{tag}"}})
    c.append({"command": "solid.box", "params": {
        "length": 2 * R, "width": kf, "height": round(za - z0, 4),
        "center": [round(s * xa, 4), yh, round((za + z0) / 2, 4)],
        "operation": "join", "targets": ["Frame"], "name": f"Knuckle{tag}_blk"}})
    c.append({"command": "solid.cylinder", "params": {
        "radius": R, "height": kf, "base": [round(s * xa, 4), round(yh - kf / 2, 4), round(za, 4)],
        "axis": [0, 1, 0], "operation": "join", "targets": ["Frame"], "name": f"Knuckle{tag}_cyl"}})
    c.append({"command": "solid.cylinder", "params": {
        "diameter": P['pin_frame'], "height": 20.0, "base": [round(s * xa, 4), round(yh - 10.0, 4), round(za, 4)],
        "axis": [0, 1, 0], "operation": "cut", "targets": ["Frame"], "name": f"PinHole{tag}"}})
    return c


# ----------------------------------------------------------------------------
# Temples (global)
# ----------------------------------------------------------------------------
def temple_centerline(h):
    yh, za = P['y_h'], h['z_a']
    th = math.radians(P['panto'])
    pts, s, y, z = [], 0.0, yh, za
    dy, dz = -math.sin(th), math.cos(th)
    ds = 1.0
    while s < P['bend_at']:
        pts.append((s, y, z)); y += dy * ds; z += dz * ds; s += ds
    R = P['bend_R']
    n = int(math.radians(P['bend_deg']) * R / ds)
    dth = math.radians(P['bend_deg']) / n
    for _ in range(n):
        pts.append((s, y, z))
        a = math.atan2(dy, dz) - dth
        dz, dy = math.cos(a), math.sin(a)
        y += dy * ds; z += dz * ds; s += ds
    while s <= P['temple_len']:
        pts.append((s, y, z)); y += dy * ds; z += dz * ds; s += ds
    return pts


def temple_sd_factory(h, H1):
    cl = temple_centerline(h)
    L, b = P['temple_len'], P['bend_at']
    H0 = STACK

    def hh(s):
        if s < 5: return H0
        if s < 24: return H0 + (H1 - H0) * smoothstep(5, 24, s)
        if s < b: return H1 + (4.0 - H1) * (s - 24) / (b - 24)
        return 4.0 + (3.4 - 4.0) * (s - b) / (L - b)

    segs = []
    for i in range(len(cl) - 1):
        s0, y0, z0 = cl[i]
        s1, y1, z1 = cl[i + 1]
        segs.append((y0, z0, y1, z1, hh(s0) / 2, hh(s1) / 2))
    zfront = h['z_a'] + P['knR'] + 0.3

    def f(y, z):
        best = 1e9
        for (y0, z0, y1, z1, r0, r1) in segs:
            if abs(z - z0) > 8 and abs(z - z1) > 8 and (z - z0) * (z - z1) > 0:
                continue
            pax, pay = y - y0, z - z0
            bax, bay = y1 - y0, z1 - z0
            t = clamp((pax * bax + pay * bay) / (bax * bax + bay * bay), 0.0, 1.0)
            dd = math.hypot(pax - bax * t, pay - bay * t) - (r0 + (r1 - r0) * t)
            best = min(best, dd)
        return max(best, zfront - z)

    return f, cl, hh


def temple_cmds(h, side, loops):
    nm = "Temple_R" if side > 0 else "Temple_L"
    off = (h['X_out'] - P['T']) if side > 0 else -h['X_out']
    c = sketch_block(nm + "_sk", "YZ", round(off, 4), loops, tol=0.02)
    c.append({"command": "solid.extrude", "params": {"distance": P['T'], "operation": "new", "name": nm + "_arm", "body_name": nm}})
    R, yh, T = P['knR'], P['y_h'], P['T']
    s = side
    xo, xa, za, zs = h['X_out'], h['x_a'], h['z_a'], h['z_s']
    zf = zs + P['stub_gap']
    zb = za + 4.0
    xi = xo - T
    half_k = P['k_frame'] / 2 + P['k_gap']
    for tag, (y0, y1) in (("top", (yh + half_k, yh + STACK / 2)), ("bot", (yh - STACK / 2, yh - half_k))):
        c.append({"command": "solid.box", "params": {
            "length": T, "width": round(y1 - y0, 4), "height": round(zb - zf, 4),
            "center": [round(s * (xo + xi) / 2, 4), round((y0 + y1) / 2, 4), round((zf + zb) / 2, 4)],
            "operation": "join", "targets": [nm], "name": f"{nm}_ear{tag}_blk"}})
        c.append({"command": "solid.cylinder", "params": {
            "radius": R, "height": round(y1 - y0, 4), "base": [round(s * xa, 4), round(y0, 4), round(za, 4)],
            "axis": [0, 1, 0], "operation": "join", "targets": [nm], "name": f"{nm}_ear{tag}_cyl"}})
    c.append({"command": "solid.cylinder", "params": {
        "diameter": P['pin_temple'], "height": round(STACK + 4, 4), "base": [round(s * xa, 4), round(yh - STACK / 2 - 2, 4), round(za, 4)],
        "axis": [0, 1, 0], "operation": "cut", "targets": [nm], "name": f"{nm}_pin"}})
    return c


# ----------------------------------------------------------------------------
# Engraved name on a temple's inner face (the face that prints facing up)
# ----------------------------------------------------------------------------
ENGRAVE = {"6_Slim": dict(text="Ernest", side=-1, s_mid=14.5, height=4.0, depth=0.6, font="Arial Rounded MT Bold")}


def engrave_cmds(h, cl, e):
    """Cut e['text'] into the inner face, centred at arc length s_mid along the arm, readable from
    inside the glasses: for the wearer's left arm it runs from the ear side toward the hinge."""
    side, nm = e['side'], "Temple_R" if e['side'] > 0 else "Temple_L"
    _, y, z = cl[int(e['s_mid'])]
    _, y2, z2 = cl[int(e['s_mid']) + 1]
    f = e['s_mid'] - int(e['s_mid'])
    y, z = y + (y2 - y) * f, z + (z2 - z) * f
    x_in = side * (h['X_out'] - P['T'])
    # Sketch on YZ (u = Y, v = Z, normal +X). Seen from inside, the left arm is seen along -X.
    if side > 0:
        raise NotImplementedError("the right arm's inner face points to -X: the text would be mirrored")
    angle = -90.0 + P['panto']
    return [{"command": "sketch.create", "params": {"plane": "YZ", "offset": round(x_in - e['depth'], 4), "name": "Name_sk"}},
            {"command": "sketch.text", "params": {"text": e['text'], "at": [round(y, 4), round(z, 4)], "height": e['height'],
                                                  "angle": round(angle, 3), "font": e['font'], "align": "center",
                                                  "vertical_align": "middle", "letter_spacing": 0.15}},
            {"command": "sketch.finish", "params": {}},
            {"command": "solid.extrude", "params": {"distance": e['depth'] + 1.0, "operation": "cut", "targets": [nm],
                                                    "name": "NameEngraving"}}]


# ----------------------------------------------------------------------------
# Build one style
# ----------------------------------------------------------------------------
def pad_sd(ax, y):
    cap = sd_capsule(ax, y, X_NASAL - 0.7, -4.0, X_NASAL + 0.8, -14.0, 2.0)
    return smax(cap, 0.4 - lens_sd(ax - CX, y), 0.6)


def build_style(name, root):
    st = STYLES[name]
    th = math.radians(st['wrap'])
    Xe = xe_of(st)
    f2 = st['f']
    out = os.path.join(root, "build", name)

    def f(x, y):
        return max(f2(abs(x), y, Xe), -x - 3.0)

    loops = [thin(lp, 0.2) for lp in contours(f, -3.6, Xe + 3, -28, 30, GRID)]
    picks = [max(lp, key=lambda q: q[1] - 0.001 * abs(q[0] - CX)) for lp in loops]
    pad_loops = [thin(lp, 0.2) for lp in contours(lambda x, y: pad_sd(abs(x), y), 0, 14, -19, 0, 0.1)]
    ymin = min(p[1] for lp in loops for p in lp)

    # S1: local half shell + pads + rounding
    s1 = [{"command": "new_design", "params": {}}]
    s1 += sketch_block("Outline", "XY", -5, loops)
    s1.append({"command": "solid.extrude", "params": {"distance": 22, "operation": "new", "name": "HalfPlate", "body_name": "Frame"}})
    s1 += shell_cmds(["Frame"], "Shell")
    s1 += sketch_block("Pads_sk", "XY", -5, pad_loops)
    s1.append({"command": "solid.extrude", "params": {"distance": 22, "operation": "new", "name": "Pads", "body_name": "PadR"}})
    s1 += shell_cmds(["PadR"], "PadShell", Rf=RA - P['d_b'] + 0.3, Rb=RA - P['d_b'] - P['pad_depth'])
    s1.append({"command": "solid.combine", "params": {"target": "Frame", "tools": ["PadR"], "operation": "join", "name": "PadJoin"}})
    write(os.path.join(out, "s1_shell.json"), s1)

    rf = st.get('rf', 0.6)
    s2 = []
    for p in picks:
        zf = sph_z(p[0], p[1], RA + P['d_f'])
        zb = sph_z(p[0], p[1], RA - P['d_b'])
        s2.append({"command": "solid.fillet", "params": {"edges": [[p[0], p[1], round(zf, 4)]], "radius": rf, "body": "Frame", "name": "FrontRound"}})
        s2.append({"command": "solid.fillet", "params": {"edges": [[p[0], p[1], round(zb, 4)]], "radius": 0.5, "body": "Frame", "name": "BackRound"}})
    write(os.path.join(out, "s2_round.json"), s2)

    s3 = groove_cmds(CX, "Frame", "")
    ys = P['split_y']
    if P['split']:
        x_from, x_to = CX + lens_edge_x(ys) - P['g'] - 1.0, Xe + 1.0
        s3 += split_cut_cmds(x_from, x_to, sph_z((x_from + x_to) / 2, ys, RA), "Frame", "")
    write(os.path.join(out, "s3_lens_seat.json"), s3)

    # S4: wrap, trim, mirror
    s4 = [{"command": "solid.move", "params": {"bodies": ["Frame"], "matrix": rot_matrix(th), "name": "Wrap"}},
          {"command": "solid.box", "params": {"length": 100, "width": 200, "height": 200, "center": [-50, 0, 0],
                                              "operation": "cut", "targets": ["Frame"], "name": "TrimCentre"}},
          {"command": "solid.mirror", "params": {"bodies": ["Frame"], "plane": "YZ", "name": "MirrorHalf"}},
          {"command": "solid.combine", "params": {"target": "Frame", "tools": ["Frame (2)"], "operation": "join", "name": "JoinHalves"}}]
    write(os.path.join(out, "s4_wrap.json"), s4)

    h = hinge_geom(Xe, th)
    s5 = frame_hinge_cmds(h, 1) + frame_hinge_cmds(h, -1)
    if P['split']:   # clamp pin holes, cut after the hinge blocks so nothing fills them again
        xp = Xe - P['clamp_in']
        gx, _, gz = to_global(xp, ys, sph_z(xp, ys, RA), th)
        dk = math.hypot(gx - h['x_a'], gz - h['z_a'])
        assert dk > P['clamp_d'] / 2 + P['pin_frame'] / 2 + 0.8, f"clamp hole too close to the hinge pin ({dk:.2f})"
        y0, y1 = ys - P['lug_drop'] - 2.0, P['y_h'] + STACK / 2 + 3.0
        s5 += [clamp_hole_cmd(gx, gz, y0, y1, "Frame", "ClampHoleR"), clamp_hole_cmd(-gx, gz, y0, y1, "Frame", "ClampHoleL")]
        print(f"  clamp hole at x={gx:.2f} z={gz:.2f}, {dk:.2f} mm from the hinge pin")
    s5.append({"command": "solid.box", "params": {"length": 300, "width": 20, "height": 200,
                                                  "center": [0, round(ymin + P['foot'] - 10, 4), 0],
                                                  "operation": "cut", "targets": ["Frame"], "name": "Foot"}})
    write(os.path.join(out, "s5_hinge_foot.json"), s5)

    tf, cl, hh = temple_sd_factory(h, st['H1'])
    ys = [p[1] for p in cl]; zs = [p[2] for p in cl]
    tloops = [thin(lp, 0.25) for lp in contours(tf, min(ys) - 6, max(ys) + 6, min(zs) - 1, max(zs) + 4, 0.2)]
    s6 = temple_cmds(h, 1, tloops) + temple_cmds(h, -1, tloops)
    if name in ENGRAVE:
        s6 += engrave_cmds(h, cl, ENGRAVE[name])
    write(os.path.join(out, "s6_temples.json"), s6)

    cm = cl[40]
    thp = math.radians(P['panto'])
    hm = hh(40)
    ey, ez = cm[1] + hm / 2 * math.cos(thp), cm[2] + hm / 2 * math.sin(thp)
    s7 = []
    for side, nm in ((1, "Temple_R"), (-1, "Temple_L")):
        for xx, tag in ((h['X_out'], "o"), (h['X_out'] - P['T'], "i")):
            s7.append({"command": "solid.fillet", "params": {"edges": [[side * round(xx, 4), round(ey, 3), round(ez, 3)]], "radius": 0.5,
                                                             "body": nm, "name": f"{nm}_round_{tag}"}})
    write(os.path.join(out, "s7_temple_round.json"), s7)

    # S8: clean exports, then ribs (print aids) + print exports
    SCOUT = SC_DIR + "/out/" + name + "/" + name
    s8 = [{"command": "file.export", "params": {"path": SCOUT + "_assembled.step", "format": "step"}},
          {"command": "file.export_stl", "params": {"path": SCOUT + "_assembled_preview.stl", "quality": "standard"}}]
    if not P['flat_print']:
        grid, rib = rib_cmds(CX, "")
        s8 += grid
        s8.append({"command": "solid.move", "params": {"bodies": [rib], "matrix": rot_matrix(th), "name": "RibWrap"}})
        s8.append({"command": "solid.mirror", "params": {"bodies": [rib], "plane": "YZ", "name": "RibMirror"}})
        s8.append({"command": "solid.combine", "params": {"target": "Frame", "tools": [rib, rib + " (2)"],
                                                          "operation": "join", "name": "PrintRibs"}})
    # foot point (global): bottom-most silhouette point
    bp = min((p for lp in loops for p in lp), key=lambda q: q[1])
    zmid = sph_z(bp[0], bp[1], RA)
    gx, _, gz = to_global(bp[0], 0, zmid, th)
    foot_pt = [round(gx, 3), round(ymin + P['foot'], 3), round(gz, 3)]
    flat = P['flat_print']    # flat: the frame is exported as worn; make_gcode lays it face side down
    s8 += ([] if flat else [{"command": "body.print_face", "params": {"body": "Frame", "point": foot_pt}}]) + [
           {"command": "body.print_face", "params": {"body": "Temple_R", "point": [round(h['X_out'], 3), round(cm[1], 3), round(cm[2], 3)]}},
           {"command": "body.print_face", "params": {"body": "Temple_L", "point": [round(-h['X_out'], 3), round(cm[1], 3), round(cm[2], 3)]}},
           {"command": "file.export_stl", "params": {"path": SCOUT + "_Frame_print.stl", "bodies": ["Frame"], "lay_on_print_faces": not flat, "quality": "fine"}},
           {"command": "file.export_stl", "params": {"path": SCOUT + "_Temple_R.stl", "bodies": ["Temple_R"], "lay_on_print_faces": True, "quality": "fine"}},
           {"command": "file.export_stl", "params": {"path": SCOUT + "_Temple_L.stl", "bodies": ["Temple_L"], "lay_on_print_faces": True, "quality": "fine"}},
           {"command": "save", "params": {"path": SCOUT + ".sc"}}]
    write(os.path.join(out, "s8_finish.json"), s8)

    meta = dict(name=name, Xe=Xe, wrap=st['wrap'], hinge=h, loops=len(loops), loop_pts=[len(l) for l in loops],
                picks=picks, pad_loops=len(pad_loops), temple_pts=[len(l) for l in tloops], ymin=ymin,
                foot_pt=foot_pt, temple_mid=[cm[1], cm[2]], rib_grid_steps=0 if P["flat_print"] else len(grid))
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1)
    return meta


# ----------------------------------------------------------------------------
# Fit-test kit: 3 curved rings (tight / nominal / loose) + base-curve gauges
# ----------------------------------------------------------------------------
def build_fit_kit(root, gauges_too=False, which=(1,)):
    """Test rims: 0 tight, 1 nominal (the frame's fit), 2 loose. Only the nominal one is built by default."""
    out = os.path.join(root, "build", "0_FitTest")
    fits = [P['fit'] - 0.3, P['fit'], P['fit'] + 0.3]
    SCOUT = SC_DIR + "/out/0_FitTest2/FitTest2"
    cmds = [{"command": "new_design", "params": {}}]
    rings = []
    for i, ft in enumerate(fits):
        if i not in which:
            continue
        cx = CX + i * 62.0
        nm = f"Ring{i+1}"
        loop = offset_outline(2.0, 0.4, cx)
        cmds += sketch_block(nm + "_sk", "XY", -5, [loop], tol=0.005)
        cmds.append({"command": "solid.extrude", "params": {"distance": 22, "operation": "new", "name": nm, "body_name": nm}})
        cmds += [dict(c, params=dict(c['params'], center=[round(cx, 4), 0, round(ZC, 4)])) for c in shell_cmds([nm], nm)]
        ys = P['split_y']
        xe = cx + xe_of(STYLES['6_Slim']) - CX          # same clamp block as the 6_Slim frame
        zr = lambda x: sph_z(x - (cx - CX), ys, RA)
        if P['split']:
            x0, yb = xe - P['lug_w'], ys - P['lug_drop']
            lug = [[x0, yb], [xe, yb + P['lug_w']], [xe, ys + 3.0], [x0, ys + 3.0 + P['lug_w']]]
            cmds += [{"command": "sketch.create", "params": {"plane": "XY", "offset": -5, "name": nm + "_lug_sk"}},
                     {"command": "sketch.line", "params": {"points": [[round(a, 4), round(b, 4)] for a, b in lug], "closed": True}},
                     {"command": "sketch.finish", "params": {}},
                     {"command": "solid.extrude", "params": {"distance": 22, "operation": "new", "name": nm + "_lug", "body_name": nm + "_lug"}}]
            cmds += [dict(c, params=dict(c['params'], center=[round(cx, 4), 0, round(ZC, 4)])) for c in shell_cmds([nm + "_lug"], nm + "_lug")]
            cmds.append({"command": "solid.combine", "params": {"target": nm, "tools": [nm + "_lug"], "operation": "join", "name": nm + "_lugjoin"}})
        # groove centred on this ring: shift the sphere centres too
        gc = groove_cmds(cx, nm, f"R{i+1}", fit=ft)
        for c in gc:
            if c['command'] == 'solid.sphere':
                c['params']['center'] = [round(cx, 4), 0, round(ZC, 4)]
        cmds += gc
        for n in range(i + 1):   # notch marks on the top edge
            ytop = max(p[1] for p in loop)
            cmds.append({"command": "solid.cylinder", "params": {
                "diameter": 1.6, "height": 22, "base": [round(cx - 3 + 3 * n, 4), round(ytop, 4), -5],
                "axis": [0, 0, 1], "operation": "cut", "targets": [nm], "name": f"{nm}_mark{n}"}})
        if P['split']:
            x_from, x_to = cx + lens_edge_x(ys) - P['g'] - 1.0, xe + 1.0
            cmds += split_cut_cmds(x_from, x_to, zr((x_from + x_to) / 2), nm, nm + "_")
            xp = xe - P['clamp_in']
            cmds.append(clamp_hole_cmd(xp, zr(xp), ys - P['lug_drop'] - 2.0, ys + 3.0 + P['lug_w'] + 2.0, nm, nm + "_clamp"))
        if not P['flat_print']:
            grid, rib = rib_cmds(cx, nm)
            cmds += grid
            cmds.append({"command": "solid.combine", "params": {"target": nm, "tools": [rib], "operation": "join", "name": nm + "_ribs"}})
        rings.append((nm, cx, min(p[1] for p in loop)))
    ymin = min(r[2] for r in rings)
    names = [r[0] for r in rings]
    cmds.append({"command": "solid.box", "params": {"length": 400, "width": 20, "height": 200, "center": [100, round(ymin + P['foot'] - 10, 4), 0],
                                                    "operation": "cut", "targets": names, "name": "Feet"}})
    for nm, cx, _ in ([] if P['flat_print'] else rings):
        cmds.append({"command": "body.print_face", "params": {"body": nm, "point": [round(cx, 3), round(ymin + P['foot'], 3), round(sph_z(CX, ymin, RA), 3)]}})
    # base-curve gauges: flat plates, concave arc of radius 530/BC on the top edge, BC holes
    gauges = []
    for j, bc in enumerate([3, 4, 5, 6, 7] if gauges_too else []):
        R = 530.0 / bc
        x0, y0 = 0.0, -60.0 - j * 18.0
        L, Hh, half = 50.0, 12.0, 22.0
        sagm = R - math.sqrt(R * R - half * half)
        nm = f"BC{bc}"
        cmds.append({"command": "solid.box", "params": {"length": L, "width": Hh, "height": 2.0, "center": [x0, y0 + Hh / 2, 1.0],
                                                        "operation": "new", "name": nm, "body_name": nm}})
        cmds.append({"command": "solid.cylinder", "params": {"radius": round(R, 4), "height": 4, "base": [x0, round(y0 + Hh - sagm + R, 4), -1],
                                                             "axis": [0, 0, 1], "operation": "cut", "targets": [nm], "name": nm + "_arc"}})
        for k in range(bc):
            cmds.append({"command": "solid.cylinder", "params": {
                "diameter": 1.8, "height": 4, "base": [round(x0 - 1.5 * (bc - 1) + 3.0 * k, 4), round(y0 + 3.0, 4), -1],
                "axis": [0, 0, 1], "operation": "cut", "targets": [nm], "name": f"{nm}_h{k}"}})
        gauges.append(nm)
    labels = {"Ring1": "FitRing1_tight_1notch", "Ring2": "FitRing2_nominal_2notches", "Ring3": "FitRing3_loose_3notches"}
    for nm, label in ((n, labels[n]) for n in names):
        cmds.append({"command": "file.export_stl", "params": {"path": os.path.dirname(SCOUT) + "/" + label + ".stl", "bodies": [nm],
                                                              "lay_on_print_faces": not P['flat_print'], "quality": "fine"}})
    if gauges:
        cmds.append({"command": "file.export_stl", "params": {"path": SCOUT + "_basecurve_gauges.stl", "bodies": gauges, "quality": "fine"}})
    cmds.append({"command": "save", "params": {"path": SCOUT + ".sc"}})
    write(os.path.join(out, "fit2.json"), cmds)


if __name__ == "__main__":
    root = os.path.dirname(HERE)
    which = sys.argv[1:] or list(STYLES) + ["fit"]
    print(f"A={A:.2f} B={B:.2f} CX={CX:.2f} RA={RA:.2f} stack={STACK:.2f} slices={[(round(a,3),round(b,3)) for a,b in groove_slices()]}")
    for w in which:
        if w == "fit":
            build_fit_kit(root); print("fit kit written")
        else:
            m = build_style(w, root)
            print(w, "Xe=%.2f" % m['Xe'], "loops", m['loop_pts'], "pads", m['pad_loops'], "temple", m['temple_pts'],
                  "hinge", {k: round(v, 2) for k, v in m['hinge'].items()}, "ymin %.2f" % m['ymin'])
