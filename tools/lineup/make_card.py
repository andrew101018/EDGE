#!/usr/bin/env python3
"""EDGE lineup card generator.

Renders a 1080x1350 lineup card (pitch, both XIs, numbers, formation strip)
from a JSON payload. Fonts live next to this file in ./fonts so a sandbox
reset cannot take them.

Usage:
    python3 make_card.py payload.json out.png
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")

W, H = 1080, 1350
BG = (10, 10, 12)
PITCH_DARK = (18, 78, 46)
PITCH_LIGHT = (24, 96, 56)
LINE = (245, 245, 245, 210)
WHITE = (255, 255, 255)
GREY = (168, 168, 172)
ORANGE = (255, 122, 0)
BLACK = (0, 0, 0)

AR_BOLD = os.path.join(FONTS, "NotoSansArabic-Bold.ttf")
AR_REG = os.path.join(FONTS, "NotoSansArabic-Regular.ttf")
NUM_BOLD = os.path.join(FONTS, "DejaVuSans-Bold.ttf")


def f_ar_bold(size):
    return ImageFont.truetype(AR_BOLD, size)


def f_ar_reg(size):
    return ImageFont.truetype(AR_REG, size)


def f_num(size):
    return ImageFont.truetype(NUM_BOLD, size)


def ar(draw, xy, text, font, fill=WHITE, anchor="mm", stroke=0, stroke_fill=BLACK):
    draw.text(xy, text, font=font, fill=fill, anchor=anchor,
              direction="rtl", language="ar",
              stroke_width=stroke, stroke_fill=stroke_fill)


def ltr(draw, xy, text, font, fill=WHITE, anchor="mm", stroke=0, stroke_fill=BLACK):
    draw.text(xy, text, font=font, fill=fill, anchor=anchor,
              direction="ltr", language="en",
              stroke_width=stroke, stroke_fill=stroke_fill)


def draw_pitch(draw, box):
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=18, fill=PITCH_DARK)
    # mown stripes
    stripes = 10
    sh = (y1 - y0) / stripes
    for i in range(stripes):
        if i % 2:
            draw.rectangle([x0, y0 + i * sh, x1, y0 + (i + 1) * sh], fill=PITCH_LIGHT)
    lw = 4
    draw.rounded_rectangle(box, radius=18, outline=LINE, width=lw)
    # halfway line + circle
    cy = (y0 + y1) / 2
    draw.line([x0, cy, x1, cy], fill=LINE, width=lw)
    r = 92
    draw.ellipse([W / 2 - r, cy - r, W / 2 + r, cy + r], outline=LINE, width=lw)
    draw.ellipse([W / 2 - 7, cy - 7, W / 2 + 7, cy + 7], fill=LINE)
    # boxes
    bw, bh = 380, 150
    draw.rectangle([W / 2 - bw / 2, y0, W / 2 + bw / 2, y0 + bh], outline=LINE, width=lw)
    draw.rectangle([W / 2 - bw / 2, y1 - bh, W / 2 + bw / 2, y1], outline=LINE, width=lw)
    sbw, sbh = 180, 62
    draw.rectangle([W / 2 - sbw / 2, y0, W / 2 + sbw / 2, y0 + sbh], outline=LINE, width=lw)
    draw.rectangle([W / 2 - sbw / 2, y1 - sbh, W / 2 + sbw / 2, y1], outline=LINE, width=lw)


def formation_rows(formation):
    """'4-2-3-1' -> [4,2,3,1]; anything unparsable falls back to 4-4-2."""
    try:
        rows = [int(p) for p in str(formation).replace(" ", "").split("-") if p.strip()]
    except ValueError:
        rows = [4, 4, 2]
    if not rows:
        rows = [4, 4, 2]
    while sum(rows) < 10:
        rows.append(1)
    while sum(rows) > 10:
        rows[-1] -= 1
        if rows[-1] <= 0:
            rows.pop()
    return rows


def draw_name(draw, cx, cy, name):
    if not name:
        return
    fnt = f_ar_bold(20)
    tw = draw.textlength(name, font=fnt, direction="rtl", language="ar")
    pad_x, pad_y = 8, 3
    draw.rounded_rectangle([cx - tw / 2 - pad_x, cy - 14 - pad_y, cx + tw / 2 + pad_x, cy + 14 + pad_y],
                           radius=7, fill=(0, 0, 0))
    ar(draw, (cx, cy), name, fnt, WHITE)


def place_team(draw, box, team, top_half):
    """Draw GK + outfield lines for one team inside the pitch box."""
    x0, y0, x1, y1 = box
    pw = x1 - x0
    ph = y1 - y0
    colour = tuple(team.get("color") or (28, 40, 90))
    players = team.get("players") or []
    if len(players) < 11:
        players = players + [[0, ""] for _ in range(11 - len(players))]
    gk, outfield = players[0], players[1:11]
    rows = formation_rows(team.get("formation", "4-4-2"))

    # depth fractions from the team's own goal line towards the halfway line
    depth = [0.070]
    n = len(rows)
    for i in range(n):
        depth.append(0.070 + (0.285 * (i + 1)) / max(n, 1))
    depth = depth[:n + 1]

    def ypos(frac):
        return (y0 + frac * ph) if top_half else (y1 - frac * ph)

    marker_r = 25
    idx = 0
    # goalkeeper
    num, name = gk
    cx, cy = W / 2, ypos(depth[0])
    draw.ellipse([cx - marker_r, cy - marker_r, cx + marker_r, cy + marker_r],
                 fill=colour, outline=WHITE, width=3)
    ltr(draw, (cx, cy), str(num), f_num(26), WHITE)
    draw_name(draw, cx, cy + (-1 if top_half else 1) * (marker_r + 15), name)
    idx = 1
    for li, count in enumerate(rows):
        frac = depth[min(li + 1, len(depth) - 1)]
        cy = ypos(frac)
        for k in range(count):
            if idx >= len(outfield):
                break
            num, name = outfield[idx]
            idx += 1
            margin = 0.10
            span = 1 - 2 * margin
            fx = margin + (span * (k + 0.5) / count) if count > 1 else 0.5
            cx = x0 + fx * pw
            draw.ellipse([cx - marker_r, cy - marker_r, cx + marker_r, cy + marker_r],
                         fill=colour, outline=WHITE, width=3)
            ltr(draw, (cx, cy), str(num), f_num(26), WHITE)
            draw_name(draw, cx, cy + marker_r + 15, name)


def render(payload, out_path):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    comp = payload.get("competition", "")
    rnd = payload.get("round", "")
    kick = payload.get("kickoff", "")
    home = payload.get("home", {})
    away = payload.get("away", {})

    # top strip
    d.rectangle([0, 0, W, 96], fill=(18, 18, 20))
    d.rectangle([0, 96, W, 100], fill=ORANGE)
    head = " - ".join([x for x in [comp, rnd] if x])
    for a, b in (("\u0661", "1"), ("\u0662", "2"), ("\u0663", "3"), ("\u0664", "4"), ("\u0665", "5"), ("\u0666", "6"), ("\u0667", "7"), ("\u0668", "8"), ("\u0669", "9"), ("\u0660", "0")):
        head = head.replace(a, b)
    if any(ch.isdigit() for ch in head):
        head = "\u200e" + head
    ar(d, (W - 36, 48), head, f_ar_bold(34), WHITE, anchor="rm")
    if kick:
        ltr(d, (36, 48), kick, f_num(32), ORANGE, anchor="lm")

    # match line
    ar(d, (W / 2, 158), f'{home.get("name","")} ضد {away.get("name","")}', f_ar_bold(46), WHITE)

    # pitch
    pitch_box = (48, 210, W - 48, 1010)
    draw_pitch(d, pitch_box)
    place_team(d, pitch_box, home, top_half=True)
    place_team(d, pitch_box, away, top_half=False)

    # team strips under the pitch
    y = 1074
    for team, side in ((home, "home"), (away, "away")):
        name = team.get("name", "")
        form = team.get("formation", "")
        colour = tuple(team.get("color") or (28, 40, 90))
        bx = 48 if side == "home" else W / 2 + 12
        bw = W / 2 - 60
        d.rounded_rectangle([bx, y, bx + bw, y + 104], radius=14, fill=(20, 20, 22),
                            outline=colour, width=4)
        ar(d, (bx + bw - 22, y + 34), name, f_ar_bold(34), WHITE, anchor="rm")
        ar(d, (bx + bw - 22, y + 76), form, f_ar_reg(26), GREY, anchor="rm")

    # footer
    d.rectangle([0, H - 96, W, H], fill=(16, 16, 18))
    d.rectangle([0, H - 96, W, H - 92], fill=ORANGE)
    ar(d, (W - 36, H - 48), "إيدج", f_ar_bold(40), WHITE, anchor="rm")
    ltr(d, (36, H - 48), "EDGE", f_num(34), ORANGE, anchor="lm")

    img.save(out_path, "PNG")
    return out_path


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    payload = json.load(open(sys.argv[1], encoding="utf-8"))
    render(payload, sys.argv[2])
    print("WROTE", sys.argv[2])
    return 0


if __name__ == "__main__":
    sys.exit(main())
