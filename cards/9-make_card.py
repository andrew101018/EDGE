#!/usr/bin/env python3
"""EDGE card renderer.

One script for every card EDGE publishes: result, stat, store CTA and line-up.
Arabic is shaped through Pillow's raqm layout (direction=rtl, language=ar).

Fonts: Noto Kufi Arabic for Arabic headlines, Noto Sans Arabic for any line that
carries digits or a hyphen (the Kufi face has no ASCII hyphen and shows boxes),
DejaVu Sans Bold for Latin and numeric runs such as the score and the wordmark.

Canonical location: /home/sandbox/edge-cards/make_card.py
Keep this file out of /downloads: that area is temporary and gets cleared.
A copy belongs in the EDGE repo (assets/cards/make_card.py) once a pass with
write access can commit it.

Usage
  make_card.py result  --home "مانشستر سيتي" --away "تشيلسي" --score "3-3" \
                       --comp "الدوري الإنجليزي - الجولة 16" --out out.png
  make_card.py stat    --big "3" --title "أهداف في الشوط الأول" \
                       --sub "مانشستر سيتي 3-3 تشيلسي" --out out.png
  make_card.py store   --title "تيشيرت إيدج" --sub "الطلب من رسايل إنستجرام" --out out.png
  make_card.py lineup  --teams teams.json --formation "4-3-3" \
                       --kickoff "الساعة 4 العصر" --comp "الدوري الإنجليزي" --out out.png

  teams.json = [{"name": "أرسنال", "players": [["22","رايا"], ...]}, {...}]
  A player with no shirt number is ["", "الاسم"] and prints the name alone.

Common options: --size feed|story|square (default feed = 1080x1350),
                --accent "#F2673A", --bg "#0B0F0C"
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

SIZES = {"feed": (1080, 1350), "story": (1080, 1920), "square": (1080, 1080)}
BG = "#0B0F0C"
ACCENT_DEFAULT = "#F2673A"
ACCENT = ACCENT_DEFAULT
WHITE = "#F5F3EE"
MUTED = "#8C9490"

FONT_DIR = "/usr/share/fonts/truetype/noto"
FONT_KUFI = os.path.join(FONT_DIR, "NotoKufiArabic-Black.ttf")
FONT_KUFI_BOLD = os.path.join(FONT_DIR, "NotoKufiArabic-Bold.ttf")
FONT_AR_REG = os.path.join(FONT_DIR, "NotoSansArabic-Regular.ttf")
FONT_AR_BOLD = os.path.join(FONT_DIR, "NotoSansArabic-Bold.ttf")
FONT_LATIN = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

NEEDS_AR_BOLD = re.compile(r"[-0-9٠-٩]")
HAS_LATIN = re.compile(r"[A-Za-z]")
HAS_ARABIC = re.compile(r"[\u0600-\u06FF]")


def _load(path, size, fallbacks):
    for candidate in (path, *fallbacks):
        if os.path.exists(candidate):
            return ImageFont.truetype(candidate, size)
    raise SystemExit(f"no usable font, looked for {path}")


def latin(size: int) -> ImageFont.FreeTypeFont:
    return _load(FONT_LATIN, size, (FONT_AR_BOLD, FONT_KUFI_BOLD))


def rtl_font(size: int, text: str, headline: bool = False) -> ImageFont.FreeTypeFont:
    """Pick the face that actually has the glyphs a line needs.

    Kufi has no Latin and no ASCII hyphen and draws boxes for both; Noto Sans
    Arabic has digits and the hyphen but no Latin; DejaVu has both scripts and
    shapes Arabic correctly through raqm, so mixed Arabic/Latin lines use it.
    """
    if HAS_LATIN.search(text or ""):
        return _load(FONT_LATIN, size, (FONT_AR_BOLD,))
    if NEEDS_AR_BOLD.search(text or ""):
        return _load(FONT_AR_BOLD, size, (FONT_KUFI_BOLD,))
    path = FONT_KUFI if headline else FONT_KUFI_BOLD
    return _load(path, size, (FONT_AR_BOLD,))


def draw_rtl(draw, xy, text, size, fill, anchor="mm", headline=False):
    if text and not HAS_ARABIC.search(text):
        draw_ltr(draw, xy, text, size, fill, anchor=anchor)
        return
    draw.text(xy, text, font=rtl_font(size, text, headline), fill=fill, anchor=anchor,
              direction="rtl", language="ar")


def draw_ltr(draw, xy, text, size, fill, anchor="mm"):
    draw.text(xy, text, font=latin(size), fill=fill, anchor=anchor,
              direction="ltr", language="en")


def fit(draw, text, size, min_size, max_width, headline=False):
    while size > min_size:
        font = rtl_font(size, text, headline)
        box = draw.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
        if box[2] - box[0] <= max_width:
            return size
        size -= 4
    return min_size


def fit_ltr(draw, text, size, min_size, max_width):
    while size > min_size:
        box = latin(size).getbbox(text)
        if box[2] - box[0] <= max_width:
            return size
        size -= 10
    return min_size


def wrap(draw, text, size, max_width):
    font = rtl_font(size, text)
    words = text.split()
    lines, line = [], ""
    for w in words:
        trial = (line + " " + w).strip()
        box = draw.textbbox((0, 0), trial, font=font, direction="rtl", language="ar")
        if box[2] - box[0] <= max_width or not line:
            line = trial
        else:
            lines.append(line)
            line = w
    if line:
        lines.append(line)
    return lines


def base_canvas(size_key, bg):
    w, h = SIZES[size_key]
    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 14, h], fill=ACCENT)
    return img, draw, w, h


def footer(draw, w, h):
    draw_ltr(draw, (w - 70, h - 70), "EDGE", 54, MUTED, anchor="rm")
    draw_rtl(draw, (w - 70, h - 122), "إيدج", 30, MUTED, anchor="rm")


def card_result(args):
    img, draw, w, h = base_canvas(args.size, args.bg)
    margin = 90
    maxw = w - 2 * margin

    if args.comp:
        draw_rtl(draw, (w // 2, int(h * 0.16)), args.comp,
                 fit(draw, args.comp, 40, 24, maxw), MUTED)

    # One row per team, each carrying its own number: «ليفربول 2» / «أرسنال 1».
    # This is the only result layout. There is deliberately no stacked-pair variant
    # and no switch that can bring one back: a combined scoreline forces the reader
    # to know which side belongs to which team, and that is how the order bug lived.
    m = re.match(r"^\s*(\d+)\s*-\s*(\d+)\s*(.*)$", args.score or "")
    if not m:
        raise SystemExit(
            "result card needs a score as two numbers, e.g. --score 2-1 "
            "(got %r); each team row prints its own number" % (args.score,))
    home_goals, away_goals, suffix = m.group(1), m.group(2), m.group(3).strip()
    rows = [(args.home, home_goals), (args.away, away_goals)]

    for (name, goals), y in zip(rows, (int(h * 0.40), int(h * 0.58))):
        row_text = (name + " " + goals).strip()
        draw_rtl(draw, (w // 2, y), row_text,
                 fit(draw, row_text, 84, 40, maxw), WHITE, headline=True)

    if suffix:
        # penalties or extra time live on their own muted line, never inside the score
        draw_rtl(draw, (w // 2, int(h * 0.68)), suffix,
                 fit(draw, suffix, 40, 24, maxw), MUTED)

    if args.note:
        draw_rtl(draw, (w // 2, int(h * 0.78)), args.note,
                 fit(draw, args.note, 38, 22, maxw), MUTED)

    footer(draw, w, h)
    return img


def card_stat(args):
    img, draw, w, h = base_canvas(args.size, args.bg)
    margin = 90
    maxw = w - 2 * margin

    if args.title:
        draw_rtl(draw, (w // 2, int(h * 0.24)), args.title,
                 fit(draw, args.title, 60, 30, maxw, headline=True), WHITE, headline=True)

    draw_ltr(draw, (w // 2, int(h * 0.50)), args.big,
             fit_ltr(draw, args.big, 330, 110, maxw), ACCENT)

    if args.sub:
        draw_rtl(draw, (w // 2, int(h * 0.74)), args.sub,
                 fit(draw, args.sub, 44, 24, maxw), MUTED)

    footer(draw, w, h)
    return img


def card_store(args):
    img, draw, w, h = base_canvas(args.size, args.bg)
    margin = 90
    maxw = w - 2 * margin

    draw_rtl(draw, (w // 2, int(h * 0.34)), args.title,
             fit(draw, args.title, 96, 44, maxw, headline=True), WHITE, headline=True)

    if args.sub:
        size = fit(draw, args.sub, 46, 24, maxw)
        y = int(h * 0.50)
        for line in wrap(draw, args.sub, size, maxw)[:4]:
            draw_rtl(draw, (w // 2, y), line, size, MUTED)
            y += int(size * 1.5)

    box_top, box_h = int(h * 0.70), 150
    draw.rounded_rectangle([margin, box_top, w - margin, box_top + box_h], 28,
                           outline=ACCENT, width=4)
    cta_size = fit(draw, args.cta, 42, 20, (w - 2 * margin) - 90)
    draw_rtl(draw, (w // 2, box_top + box_h // 2 - 26), args.cta, cta_size, WHITE)
    draw_rtl(draw, (w // 2, box_top + box_h // 2 + 34), "Edge Store", 34, ACCENT)

    footer(draw, w, h)
    return img


def card_lineup(args):
    with open(args.teams, encoding="utf-8") as fh:
        teams = json.load(fh)

    img, draw, w, h = base_canvas(args.size, args.bg)
    margin = 70
    maxw = w - 2 * margin

    if args.comp:
        draw_rtl(draw, (w // 2, 80), args.comp,
                 fit(draw, args.comp, 38, 22, maxw), MUTED)

    head = " - ".join(t["name"] for t in teams)
    draw_rtl(draw, (w // 2, 150), head, fit(draw, head, 58, 28, maxw, headline=True),
             WHITE, headline=True)

    bits = [b for b in (args.formation, args.kickoff) if b]
    if bits:
        line = " - ".join(bits)
        draw_rtl(draw, (w // 2, 218), line, fit(draw, line, 38, 22, maxw), ACCENT)

    col_w = (w - 2 * margin) // 2
    labels_y = 296
    top = 350
    row_h = min(74, max(34, (h - top - 190) // 11))
    name_size = max(22, row_h - 14)
    num_size = max(20, row_h - 18)

    for i, team in enumerate(teams[:2]):
        col = 1 - i  # RTL: teams[0] sits in the right-hand column
        cx = margin + col_w * col + col_w // 2
        draw_rtl(draw, (cx, labels_y), team["name"], 38, ACCENT)
        for j, player in enumerate(team["players"][:11]):
            if isinstance(player, list):
                num, name = (player + ["", ""])[:2]
            else:
                num, name = "", str(player)
            y = top + j * row_h
            if col == 0:
                num_x, name_x, anchor = cx + col_w // 2 - 44, cx + col_w // 2 - 84, "rm"
            else:
                num_x, name_x, anchor = cx - col_w // 2 + 44, cx - col_w // 2 + 84, "lm"
            if num:
                draw_ltr(draw, (num_x, y), str(num), num_size, MUTED)
            draw_rtl(draw, (name_x, y), name, name_size, WHITE, anchor=anchor)

    if args.note:
        draw_rtl(draw, (w // 2, h - 150), args.note, 30, MUTED)

    footer(draw, w, h)
    return img


def main(argv=None):
    p = argparse.ArgumentParser(description="EDGE card renderer")
    p.add_argument("kind", choices=["result", "stat", "store", "lineup"])
    p.add_argument("--out", required=True)
    p.add_argument("--size", default="feed", choices=sorted(SIZES))
    p.add_argument("--accent", default=ACCENT_DEFAULT)
    p.add_argument("--bg", default=BG)
    p.add_argument("--comp", default="")
    p.add_argument("--note", default="")
    p.add_argument("--home", default="")
    p.add_argument("--away", default="")
    p.add_argument("--score", default="")
    p.add_argument("--big", default="")
    p.add_argument("--title", default="")
    p.add_argument("--sub", default="")
    p.add_argument("--cta", default="الطلب على واتساب أو رسايل إنستجرام أو فيسبوك")
    p.add_argument("--teams", default="")
    p.add_argument("--formation", default="")
    p.add_argument("--kickoff", default="")
    args = p.parse_args(argv)

    global ACCENT
    ACCENT = args.accent

    builder = {"result": card_result, "stat": card_stat,
               "store": card_store, "lineup": card_lineup}[args.kind]
    img = builder(args)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    img.save(args.out, "PNG")
    print(f"{args.out} {img.size[0]}x{img.size[1]} {args.kind}")


if __name__ == "__main__":
    sys.exit(main())
