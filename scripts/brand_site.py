#!/usr/bin/env python3
"""The site's own palette for new surfaces: black and orange.

`brand.py` is the palette of the cards Andrew approved on 6 December — gold on navy: the
prediction, lineup and result cards. Main's decision of 2 January 2027 splits the two rather
than recolouring one into the other:

  * an APPROVED card keeps `brand.py` and does not move because a site image changed;
  * a NEW surface is black and orange, the colours the site itself uses (#0b0d10 page,
    #ff8a1f accent, #f4f1ea text).

Nothing here redefines `brand.py`. It re-exports the helpers that carry no colour (font, wrap,
check_footer, RTL) and reimplements the three that do (gradient, bottom_bar, brand_row) in the
site palette, so switching a surface is one import line and nothing else changes.

    from brand_site import SUB, TEXT, RTL, font, gradient, bottom_bar, brand_row, wrap
"""
import os

from PIL import Image, ImageDraw

import brand

SITE_BLACK_TOP = (11, 13, 16)   # #0b0d10 — the page background
SITE_BLACK_BOT = (17, 19, 23)   # #111317 — the panel background
ORANGE = (255, 138, 31)         # #ff8a1f — the site accent, the same value scripts/thumb.py draws with
TEXT = (244, 241, 234)          # #f4f1ea — the site's text colour
SUB = (170, 165, 155)           # the line under a title: warm, so it sits with the text rather than beside it

# Unchanged behaviour, borrowed rather than copied: a second copy of the Arabic wrapper would drift.
RTL = brand.RTL
font = brand.font
wrap = brand.wrap
check_footer = brand.check_footer


def gradient(img):
    """Fill the whole image with the site's black gradient (was navy in brand.py)."""
    w, h = img.size
    for y in range(h):
        t = y / h
        img.paste(tuple(int(SITE_BLACK_TOP[i] + (SITE_BLACK_BOT[i] - SITE_BLACK_TOP[i]) * t) for i in range(3)),
                  (0, y, w, y + 1))


def bottom_bar(d, w, h, thickness=10):
    """The accent bar along the bottom edge, in the site orange (was amber in brand.py)."""
    d.rectangle([0, h - thickness, w, h], fill=ORANGE)


def brand_row(img, d, x=64, y=48, logo_px=64, name_size=34):
    """Logo disc + brand name in orange, top-left."""
    if os.path.exists(brand.LOGO_PATH):
        logo = Image.open(brand.LOGO_PATH).convert("RGB").resize((logo_px, logo_px))
        mask = Image.new("L", (logo_px, logo_px), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, logo_px, logo_px], fill=255)
        img.paste(logo, (x, y), mask)
    d.text((x + logo_px + 16, y + 10), brand.BRAND_NAME, font=font(name_size), fill=ORANGE)
