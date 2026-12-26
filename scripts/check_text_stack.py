#!/usr/bin/env python3
"""Refuse to draw if the fonts or the bidi shaping are not what the card needs."""
import os, sys

NEED = [
    "/usr/share/fonts/truetype/noto/NotoKufiArabic-Black.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-SemiBold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

missing = [p for p in NEED if not os.path.exists(p)]
if missing:
    sys.exit("missing fonts: " + ", ".join(missing))

from PIL import features                       # noqa: E402
if not features.check("raqm"):
    sys.exit("Pillow has no libraqm: the card's bidi shaping would be wrong")
print("text stack ok")
