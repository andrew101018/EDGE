#!/usr/bin/env python3
"""Per-article share cards: articles/og-<slug>.jpg (1200x630).

Every articles/<slug>.html page names articles/og-<slug>.jpg as its og:image,
so a page without that file shares with no picture at all. This renders a card
for every article page from its og:title, on the site palette (black and orange).

Deterministic: the same page always produces the same JPEG, so a run with
nothing new leaves the working tree untouched. Run from the repo root:
    python3 scripts/build_article_og.py
"""
import glob
import html as htmlmod
import os
import re
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# Site images are black and orange. brand.py stays the palette of the approved prediction, lineup
# and result cards; this module is the new-surface half of main's 2 January 2027 split.
from brand_site import SUB, TEXT, RTL, font, gradient, bottom_bar, brand_row, wrap  # noqa: E402

W, H = 1200, 630
TITLE_RE = re.compile(r'<meta property="og:title" content="([^"]+)"')
SUB_LINE = "مقال من إيدج · نتائج وأخبار الكورة"


def card(title, out_path):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    gradient(img)
    bottom_bar(d, W, H)
    brand_row(img, d, x=64, y=48, logo_px=64, name_size=34)

    font_title = font(64)
    font_sub = font(30)
    lines = wrap(d, title, font_title, W - 160)
    y = 200 if len(lines) > 1 else 240
    for line in lines:
        width = d.textlength(line, font=font_title, **RTL)
        d.text((W - 72 - width, y), line, font=font_title, fill=TEXT, **RTL)
        y += 88
    sub_w = d.textlength(SUB_LINE, font=font_sub, **RTL)
    d.text((W - 72 - sub_w, y + 24), SUB_LINE, font=font_sub, fill=SUB, **RTL)
    img.save(out_path, "JPEG", quality=85)


def main():
    if not os.path.isdir("articles"):
        print("no articles/ directory - run from the repo root")
        return 1
    made = 0
    for path in sorted(glob.glob("articles/*.html")):
        with open(path, encoding="utf-8") as f:
            page = f.read()
        match = TITLE_RE.search(page)
        if not match:
            continue
        slug = os.path.basename(path)[:-5]
        card(htmlmod.unescape(match.group(1)), "articles/og-%s.jpg" % slug)
        made += 1
    print("%d article card(s) rendered" % made)
    return 0


if __name__ == "__main__":
    sys.exit(main())
