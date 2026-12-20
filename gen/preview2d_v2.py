"""2D front silhouettes of the v2 styles (flat, before wrap) -> out/preview_fronts_v2.png"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import frames2 as F
from preview2d import png
S = 4.0
W, H = int(140 * S), int(56 * S)

def render(style):
    st = F.STYLES[style]; Xe = F.xe_of(st); f = st['f']
    img = []
    for j in range(H):
        y = 28 - j / S
        row = [255] * (3 * W)
        for i in range(W):
            x = -70 + i / S; ax = abs(x)
            ls = F.lens_sd(ax - F.CX, y)
            if ls + F.P['g'] < 0: c = (215, 232, 245)
            elif F.pad_sd(ax, y) < 0 and f(ax, y, Xe) > 0: c = (150, 150, 150)
            elif f(ax, y, Xe) < 0: c = (60, 60, 60)
            else: c = (255, 255, 255)
            if abs(ls) < 0.12: c = (40, 120, 220)
            row[3 * i:3 * i + 3] = c
        img.append(row)
    return img

rows = []
for s in F.STYLES:
    rows += render(s); rows += [[255, 0, 0] * W]
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "preview_fronts_v2.png")
png(out, rows, W, len(rows)); print(out)
