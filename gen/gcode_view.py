"""Draw toolpaths from a G-code file, coloured by type. Used to check the slice."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preview2d import png
COL = {"External perimeter": (255, 150, 60), "Perimeter": (250, 215, 90), "Overhang perimeter": (60, 110, 255), "Bridge infill": (60, 110, 255),
       "Support material": (70, 190, 90), "Support material interface": (0, 255, 160), "Skirt/Brim": (90, 120, 110),
       "Solid infill": (190, 90, 200), "Top solid infill": (240, 80, 80), "Gap fill": (255, 255, 255), "Internal infill": (190, 60, 60)}


def moves(path):
    x = y = z = 0.0; typ = ""; on = False
    for line in open(path, errors="ignore"):
        if line.startswith(";TYPE:"): typ = line[6:].strip(); continue
        if line.startswith(";AFTER_LAYER_CHANGE"): on = True
        if not line.startswith("G1 "): continue
        d = dict((m[0], float(m[1])) for m in re.findall(r"([XYZEF])(-?\d*\.?\d+)", line.split(";")[0]))
        nx, ny, nz = d.get("X", x), d.get("Y", y), d.get("Z", z)
        if on and d.get("E", 0) > 0 and (nx != x or ny != y) and typ != "Custom": yield typ, z, x, y, nx, ny, d["E"]
        x, y, z = nx, ny, nz


def draw(segs, box, S, out, width=0.42):
    x0, x1, y0, y1 = box; W, H = int((x1 - x0) * S), int((y1 - y0) * S)
    img = [bytearray((24, 26, 32) * W) for _ in range(H)]
    for typ, ax, ay, bx, by in segs:
        n = max(1, int(max(abs(bx - ax), abs(by - ay)) * S * 1.5)); r = max(0, int(width * S / 2 - 0.5)); c = bytes(COL.get(typ, (200, 200, 200)))
        for k in range(n + 1):
            i = int((ax + (bx - ax) * k / n - x0) * S); j = int((y1 - ay - (by - ay) * k / n) * S)
            for jj in range(j - r, j + r + 1):
                if 0 <= jj < H:
                    a, b = max(0, i - r), min(W, i + r + 1)
                    if b > a: img[jj][3 * a:3 * b] = c * (b - a)
    png(out, img, W, H)
