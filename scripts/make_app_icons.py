#!/usr/bin/env python3
"""Generate the PWA / app icons in site/icons/ from the EDGE logo.

The logo is a wide wordmark whose "G" is a flaming football. For app icons we
crop to the flame ball, drop the white letter strokes that sit next to it, and
centre it on the brand background. Deterministic: rerunning changes nothing.
"""
import os
import numpy as np
from PIL import Image

SRC = "photo_2024-09-05_19-57-28.jpg"
OUT = "site/icons"
BG = (11, 13, 16)  # #0B0D10


def mark():
    src = Image.open(SRC).convert("RGB")
    a = np.asarray(src).astype(int)
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    warm = (R > 110) & (R > G + 25) & (G > B - 10) & (B < 140)
    ys, xs = np.nonzero(warm)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    side = int(max(x1 - x0, y1 - y0) * 1.03)
    crop = src.crop((cx - side // 2, cy - side // 2, cx + side // 2, cy + side // 2))
    arr = np.asarray(crop).astype(int)
    arr[arr.min(axis=2) > 150] = BG  # white letter strokes -> background
    return Image.fromarray(arr.astype("uint8"))


def compose(m, size, frac):
    canvas = Image.new("RGB", (size, size), BG)
    inner = int(size * frac)
    canvas.paste(m.resize((inner, inner), Image.LANCZOS),
                 ((size - inner) // 2, (size - inner) // 2))
    return canvas


def main():
    os.makedirs(OUT, exist_ok=True)
    m = mark()
    targets = [
        ("icon-192.png", 192, 0.98),
        ("icon-512.png", 512, 0.98),
        ("icon-maskable-512.png", 512, 0.74),
        ("apple-touch-icon.png", 180, 0.98),
    ]
    for name, size, frac in targets:
        compose(m, size, frac).save(os.path.join(OUT, name), optimize=True)
    print("wrote", ", ".join(n for n, _, _ in targets))


if __name__ == "__main__":
    main()
