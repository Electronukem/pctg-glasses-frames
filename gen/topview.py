"""Height-shaded top view of a print-ready STL (Z up): python topview.py in.stl out.png px_per_mm [x0 x1 y0 y1]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R
from preview2d import png


def top(src, out, S, box=None):
    t = R.load(src)
    xs = [v[i] for v in t for i in (0, 3, 6)]; ys = [v[i] for v in t for i in (1, 4, 7)]
    x0, x1, y0, y1 = box or (min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1)
    W, H = int((x1 - x0) * S), int((y1 - y0) * S)
    Z = [[-1.0] * W for _ in range(H)]
    for (ax, ay, az, bx, by, bz, cx, cy, cz) in t:
        ax, bx, cx = [(v - x0) * S for v in (ax, bx, cx)]
        ay, by, cy = [(y1 - v) * S for v in (ay, by, cy)]
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-9: continue
        for j in range(max(0, int(min(ay, by, cy))), min(H, int(max(ay, by, cy)) + 2)):
            for i in range(max(0, int(min(ax, bx, cx))), min(W, int(max(ax, bx, cx)) + 2)):
                u = ((by - cy) * (i - cx) + (cx - bx) * (j - cy)) / d
                v = ((cy - ay) * (i - cx) + (ax - cx) * (j - cy)) / d
                if u >= 0 and v >= 0 and u + v <= 1:
                    z = u * az + v * bz + (1 - u - v) * cz
                    if z > Z[j][i]: Z[j][i] = z
    zm = max(max(r) for r in Z)
    rows = []
    for r in Z:
        row = []
        for z in r:
            g = 30 if z < 0 else int(70 + 185 * (z / zm) ** 1.5)
            row += [g, g, g]
        rows.append(row)
    png(out, rows, W, H)
    print(out, W, H, 'x', min(xs), max(xs), 'y', min(ys), max(ys), 'zmax', zm)


if __name__ == "__main__":
    a = sys.argv
    top(a[1], a[2], float(a[3]), tuple(map(float, a[4:8])) if len(a) > 4 else None)
