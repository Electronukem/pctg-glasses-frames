"""Render the 2D front silhouettes of all styles (with lens apertures and pads) to a PNG."""
import json, math, os, sys, zlib, struct
sys.path.insert(0, os.path.dirname(__file__))
import frames as F

S = 4.0  # px per mm
W, H = int(150 * S), int(62 * S)


def png(path, rows, w, h):
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
                 chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def render(style):
    f = F.STYLES[style]['f']
    img = [[255, 255, 255] * W for _ in range(H)]
    for j in range(H):
        y = 33 - j / S
        row = img[j]
        for i in range(W):
            x = -75 + i / S
            ap = F.lens_sd(x, y) + F.P['groove_depth']
            d = min(f(x, y), F.pad_sd(x, y))
            if ap < 0:
                c = (215, 232, 245)  # lens
            elif F.pad_sd(x, y) < 0:
                c = (150, 150, 150)
            elif d < 0:
                c = (60, 60, 60)
            else:
                c = (255, 255, 255)
            if abs(F.lens_sd(x, y)) < 0.15:
                c = (40, 120, 220)
            row[3 * i:3 * i + 3] = c
    return img


if __name__ == "__main__":
    styles = list(F.STYLES)
    allrows = []
    for s in styles:
        allrows += render(s)
        allrows += [[255, 0, 0] * W]
    out = os.path.join(os.path.dirname(os.path.dirname(__file__)), "out", "preview_fronts.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    png(out, allrows, W, len(allrows))
    print(out)
