"""Tiny software renderer: STL -> shaded PNG (orthographic), several views per file."""
import struct, sys, math, zlib, os
sys.path.insert(0, os.path.dirname(__file__))
from preview2d import png

def load(p):
    d = open(p, 'rb').read(); n = struct.unpack('<I', d[80:84])[0]
    return [struct.unpack('<12f', d[84 + i * 50:84 + i * 50 + 48])[3:] for i in range(n)]

def rot(yaw, pitch):
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    def f(x, y, z):
        # model: X right, Y up, Z toward face (viewer of front stands at -Z)
        x1, z1 = cy * x + sy * z, -sy * x + cy * z
        y2, z2 = cp * y - sp * z1, sp * y + cp * z1
        return x1, y2, z2
    return f

def render(tris, yaw, pitch, W, H, scale, cx, cy_, col=(245, 245, 240)):
    R = rot(yaw, pitch)
    zb = [[1e9] * W for _ in range(H)]
    img = [[[34, 38, 46] for _ in range(W)] for _ in range(H)]
    L = (-0.35, 0.55, -0.75); ln = math.sqrt(sum(c * c for c in L)); L = tuple(c / ln for c in L)
    for t in tris:
        a = R(*t[0:3]); b = R(*t[3:6]); c = R(*t[6:9])
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
        nx, ny, nz = nx / nl, ny / nl, nz / nl
        sh = abs(nx * L[0] + ny * L[1] + nz * L[2])
        sh = 0.30 + 0.70 * sh
        P = [(W / 2 + (p[0] - cx) * scale, H / 2 - (p[1] - cy_) * scale, p[2]) for p in (a, b, c)]
        x0 = max(0, int(min(p[0] for p in P))); x1 = min(W - 1, int(max(p[0] for p in P)) + 1)
        y0 = max(0, int(min(p[1] for p in P))); y1 = min(H - 1, int(max(p[1] for p in P)) + 1)
        (ax, ay, az), (bx, by, bz), (qx, qy, qz) = P
        den = (by - qy) * (ax - qx) + (qx - bx) * (ay - qy)
        if abs(den) < 1e-12: continue
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px, py = x + 0.5, y + 0.5
                w0 = ((by - qy) * (px - qx) + (qx - bx) * (py - qy)) / den
                w1 = ((qy - ay) * (px - qx) + (ax - qx) * (py - qy)) / den
                w2 = 1 - w0 - w1
                if w0 < -1e-6 or w1 < -1e-6 or w2 < -1e-6: continue
                z = w0 * az + w1 * bz + w2 * qz
                if z < zb[y][x]:
                    zb[y][x] = z
                    img[y][x] = [int(col[0] * sh), int(col[1] * sh), int(col[2] * sh)]
    return img

if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]
    tris = load(src)
    W, H = 520, 300
    views = [(0.0, 0.0, 3.6, 0, 0),            # front
             (math.radians(-35), math.radians(22), 3.0, 0, -8)]  # 3/4 view
    rows = []
    imgs = [render(tris, yw, pt, W, H, sc, cx, cy) for yw, pt, sc, cx, cy in views]
    for y in range(H):
        r = []
        for im in imgs: 
            for px in im[y]: r += px
        rows.append(r)
    png(out, rows, W * len(imgs), H)
    print(out)
