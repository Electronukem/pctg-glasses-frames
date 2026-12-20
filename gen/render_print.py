"""Render a print-oriented (Z-up) frame STL from the front and 3/4: python render_print.py in.stl out.png"""
import sys, math, os
sys.path.insert(0, os.path.dirname(__file__))
import render as R
from preview2d import png
t = R.load(sys.argv[1])
xs = [tr[i] for tr in t for i in (0, 3, 6)]; zs = [tr[i] for tr in t for i in (2, 5, 8)]
cx = (max(xs) + min(xs)) / 2; cz = (max(zs) + min(zs)) / 2
t = [(a - cx, c - cz, b, d - cx, f - cz, e, g - cx, i - cz, h) for (a, b, c, d, e, f, g, h, i) in t]
W, H = 520, 300
views = [(0.0, 0.0, 3.6, 0, 0), (math.radians(-35), math.radians(22), 3.0, 0, 0)]
imgs = [R.render(t, yw, pt, W, H, sc, a, b) for yw, pt, sc, a, b in views]
rows = []
for y in range(H):
    r = []
    for im in imgs:
        for px in im[y]: r += px
    rows.append(r)
png(sys.argv[2], rows, W * 2, H)
