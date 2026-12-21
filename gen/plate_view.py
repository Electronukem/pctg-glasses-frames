"""Render a sliced G-code job as it will sit on the build plate: a 3/4 view drawn from the toolpaths,
part in white, supports in green, on a PEI-coloured bed with a 10 mm grid.

    python gen/plate_view.py out/6_Slim/gcode/6_Slim_Ernest_PCTG_1h54m.gcode out/6_Slim/plate_frame.png
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gcode_view import moves
from preview2d import png

SUP = ("Support material", "Support material interface")
PART = (238, 236, 228)
SUPPORT = (96, 196, 120)
BED, GRID, BG = (58, 54, 50), (78, 74, 68), (28, 30, 36)


def render(gcode, out, W=1500, H=900, az=-35.0, el=38.0, step=0.22):
    segs = list(moves(gcode))
    xs = [v for m in segs for v in (m[2], m[4])]; ys = [v for m in segs for v in (m[3], m[5])]
    zt = max(m[1] for m in segs)
    bx0, bx1, by0, by1 = min(xs) - 12, max(xs) + 12, min(ys) - 12, max(ys) + 12
    ca, sa = math.cos(math.radians(az)), math.sin(math.radians(az))
    se, ce = math.sin(math.radians(el)), math.cos(math.radians(el))

    def proj(x, y, z):
        X = x * ca - y * sa
        Y = x * sa + y * ca
        return X, -(Y * se + z * ce), Y * ce - z * se      # screen x, screen y, depth (bigger = farther)

    corners = [proj(x, y, z) for x in (bx0, bx1) for y in (by0, by1) for z in (0, zt)]
    u0, u1 = min(c[0] for c in corners), max(c[0] for c in corners)
    v0, v1 = min(c[1] for c in corners), max(c[1] for c in corners)
    S = min((W - 60) / (u1 - u0), (H - 60) / (v1 - v0))
    ou, ov = (W - (u1 - u0) * S) / 2 - u0 * S, (H - (v1 - v0) * S) / 2 - v0 * S
    img = [[list(BG) for _ in range(W)] for _ in range(H)]
    zb = [[1e18] * W for _ in range(H)]
    hz = [[0.0] * W for _ in range(H)]
    kind = [[0] * W for _ in range(H)]

    # bed: fill the plate quad by sampling it
    n = 2.0 / S
    y = by0
    while y <= by1:
        x = bx0
        while x <= bx1:
            a, b, d = proj(x, y, 0)
            i, j = int(a * S + ou), int(b * S + ov)
            if 0 <= i < W and 0 <= j < H:
                on_grid = min(x % 10, 10 - x % 10) < 0.35 or min(y % 10, 10 - y % 10) < 0.35
                img[j][i] = list(GRID if on_grid else BED); zb[j][i] = 1e17
            x += n * 0.5
        y += n * 0.5

    r = max(1, int(0.25 * S))
    for typ, z, ax, ay, bx, by, e in segs:
        col = 2 if typ in SUP else 1
        L = math.hypot(bx - ax, by - ay)
        k = max(1, int(L / step))
        for t in range(k + 1):
            x, yy = ax + (bx - ax) * t / k, ay + (by - ay) * t / k
            a, b, d = proj(x, yy, z)
            ci, cj = int(a * S + ou), int(b * S + ov)
            for j in range(cj - r, cj + r + 1):
                if 0 <= j < H:
                    for i in range(ci - r, ci + r + 1):
                        if 0 <= i < W and d < zb[j][i]:
                            zb[j][i] = d; hz[j][i] = z; kind[j][i] = col

    # shade: soft light from the height gradient, dark outlines where depth jumps
    for j in range(1, H - 1):
        for i in range(1, W - 1):
            kd = kind[j][i]
            if not kd:
                continue
            base = SUPPORT if kd == 2 else PART
            d = zb[j][i]
            dz = hz[j][i] - hz[j - 1][i] if kind[j - 1][i] else 0.0
            f = 0.82 + 0.12 * math.tanh(dz * 3) + 0.06 * ((int(hz[j][i] / 0.12)) % 2)
            jump = max(abs(zb[j + 1][i] - d), abs(zb[j][i + 1] - d), abs(zb[j - 1][i] - d), abs(zb[j][i - 1] - d))
            if jump > 1.2:
                f *= 0.55
            img[j][i] = [min(255, int(c * f)) for c in base]
    png(out, [[c for p in row for c in p] for row in img], W, H)
    print(out)


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2])
