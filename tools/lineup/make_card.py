#!/usr/bin/env python3
"""EDGE lineup card generator.

Renders a 1080x1350 lineup card (pitch, both XIs, numbers, formation strip)
from a JSON payload. Fonts live next to this file in ./fonts so a sandbox
reset cannot take them.

Hard rules baked in:
  * a missing or empty player name is a refusal, never a fallback label;
  * the formation string decides the rows (it must add up to ten outfield);
  * name plates never sit on a pitch marking and never overlap each other.

Usage:
    python3 make_card.py payload.json out.png
"""
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")

W, H = 1080, 1350
BG = (10, 10, 12)
PITCH_DARK = (18, 78, 46)
PITCH_LIGHT = (24, 96, 56)
LINE = (245, 245, 255, 205)
WHITE = (255, 255, 255)
GREY = (168, 168, 172)
ORANGE = (255, 122, 0)
BLACK = (0, 0, 0)

BOX_H = 150
SIX_H = 62
MARKER_R = 17
NUM_SIZE = 20
PLATE_SIZES = (17, 15, 13, 11)
PLATE_PAD_X = 7
PLATE_PAD_Y = 3
PLATE_GAP = 6          # marker edge to plate edge
MIN_PLATE_GAP = 8      # plate to plate
MARKING_CLEAR = 5      # plate to pitch marking

POSITION_WORDS = {
    "حارس", "حارس مرمى", "حارس المرمى", "قلب دفاع", "قلب الدفاع", "مدافع",
    "ظهير أيمن", "ظهير أيسر", "ظهير", "وسط", "وسط ملعب", "وسط الميدان",
    "صانع", "صانع ألعاب", "صانع الألعاب", "جناح", "جناح أيمن", "جناح أيسر",
    "مهاجم", "رأس حربة", "لاعب", "gk", "df", "mf", "fw", "position",
}


def _find_font(stem):
    """Locate a font by name stem, tolerating hosting prefixes (e.g. 3-NotoSansArabic-Bold.ttf)."""
    exact = os.path.join(FONTS, stem)
    if os.path.exists(exact):
        return exact
    if os.path.isdir(FONTS):
        for name in sorted(os.listdir(FONTS)):
            if name.lower().endswith(".ttf") and stem[:-4] in name:
                return os.path.join(FONTS, name)
    return exact


AR_BOLD = _find_font("NotoSansArabic-Bold.ttf")
AR_REG = _find_font("NotoSansArabic-Regular.ttf")
NUM_BOLD = _find_font("DejaVuSans-Bold.ttf")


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


# ---------------------------------------------------------------- validation

def formation_rows(formation, side):
    """'4-2-3-1' -> [4,2,3,1]. Refuses anything that is not ten outfield players."""
    raw = str(formation or "").replace(" ", "")
    parts = [p for p in raw.split("-") if p]
    rows = []
    for p in parts:
        if not p.isdigit():
            raise SystemExit(
                "REFUSING TO RENDER: %s formation %r is not a dash-separated set of rows"
                % (side, formation))
        rows.append(int(p))
    if not rows or sum(rows) != 10:
        raise SystemExit(
            "REFUSING TO RENDER: %s formation %r does not add up to ten outfield players"
            % (side, formation))
    return rows


def validate(payload):
    problems = []
    for side in ("home", "away"):
        team = payload.get(side) or {}
        if not str(team.get("name") or "").strip():
            problems.append("%s: team name is empty" % side)
        try:
            formation_rows(team.get("formation"), side)
        except SystemExit as exc:
            problems.append(str(exc).replace("REFUSING TO RENDER: ", ""))
        players = team.get("players") or []
        if len(players) != 11:
            problems.append("%s: %d players, an XI has 11" % (side, len(players)))
        for i, entry in enumerate(players[:11]):
            slot = "%s player %d" % (side, i + 1)
            if not isinstance(entry, (list, tuple)) or len(entry) < 2:
                problems.append("%s: malformed entry %r" % (slot, entry))
                continue
            num, name = entry[0], entry[1]
            try:
                num = int(num)
                if not 1 <= num <= 99:
                    raise ValueError
            except (TypeError, ValueError):
                problems.append("%s: shirt number %r is not 1-99" % (slot, entry[0]))
            clean = str(name or "").strip()
            if not clean:
                problems.append("%s: no name" % slot)
            elif clean.lower() in POSITION_WORDS or clean in POSITION_WORDS:
                problems.append("%s: %r is a position label, not a player name" % (slot, clean))
            elif re.fullmatch(r"[\d\s.-]+", clean):
                problems.append("%s: %r is not a name" % (slot, clean))
    if problems:
        raise SystemExit("REFUSING TO RENDER:\n  - " + "\n  - ".join(problems))


# ------------------------------------------------------------------- drawing

def pitch_lines_y(y0, y1):
    """y of every horizontal marking a plate must not sit on."""
    cy = (y0 + y1) / 2
    return [y0 + SIX_H, y0 + BOX_H, cy, y1 - BOX_H, y1 - SIX_H]


def draw_pitch(draw, box):
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=18, fill=PITCH_DARK)
    stripes = 10
    sh = (y1 - y0) / stripes
    for i in range(stripes):
        if i % 2:
            draw.rectangle([x0, y0 + i * sh, x1, y0 + (i + 1) * sh], fill=PITCH_LIGHT)
    lw = 4
    draw.rounded_rectangle(box, radius=18, outline=LINE, width=lw)
    cy = (y0 + y1) / 2
    draw.line([x0, cy, x1, cy], fill=LINE, width=lw)
    bw = 380
    draw.rectangle([W / 2 - bw / 2, y0, W / 2 + bw / 2, y0 + BOX_H], outline=LINE, width=lw)
    draw.rectangle([W / 2 - bw / 2, y1 - BOX_H, W / 2 + bw / 2, y1], outline=LINE, width=lw)
    sbw = 180
    draw.rectangle([W / 2 - sbw / 2, y0, W / 2 + sbw / 2, y0 + SIX_H], outline=LINE, width=lw)
    draw.rectangle([W / 2 - sbw / 2, y1 - SIX_H, W / 2 + sbw / 2, y1], outline=LINE, width=lw)


def _rect_hits(rect, others, gap):
    x0, y0, x1, y1 = rect
    for o in others:
        ox0, oy0, ox1, oy1 = o
        if x0 < ox1 + gap and ox0 - gap < x1 and y0 < oy1 + gap and oy0 - gap < y1:
            return True
    return False


def _rect_on_line(rect, lines_y):
    x0, y0, x1, y1 = rect
    for ly in lines_y:
        if y0 - MARKING_CLEAR < ly < y1 + MARKING_CLEAR:
            return True
    return False


def place_team(draw, box, team, top_half, taken):
    """Draw GK + outfield rows for one team; return the plates it placed."""
    x0, y0, x1, y1 = box
    pw = x1 - x0
    ph = y1 - y0
    colour = tuple(team.get("color") or (28, 40, 90))
    players = team["players"]
    rows = formation_rows(team.get("formation"), team.get("name"))
    gk, outfield = players[0], players[1:11]

    def ypos(frac):
        return (y0 + frac * ph) if top_half else (y1 - frac * ph)

    n = len(rows)
    if n == 1:
        row_fracs = [0.30]
    else:
        row_fracs = [0.185 + (0.440 - 0.185) * i / (n - 1) for i in range(n)]
    lines_y = pitch_lines_y(y0, y1)

    def marker(cx, cy, num):
        draw.ellipse([cx - MARKER_R, cy - MARKER_R, cx + MARKER_R, cy + MARKER_R],
                     fill=colour, outline=WHITE, width=3)
        ltr(draw, (cx, cy), str(num), f_num(NUM_SIZE), WHITE)

    def plate(cx, cy, name):
        """Place a name plate clear of markings and other plates."""
        for size in PLATE_SIZES:
            fnt = f_ar_bold(size)
            tw = draw.textlength(name, font=fnt, direction="rtl", language="ar")
            hw = tw / 2 + PLATE_PAD_X
            hh = size * 0.72 + PLATE_PAD_Y
            for sign in (1, -1):          # below the marker first, then above
                for extra in (0, 9, 18, 27):
                    for dx in (0, -12, 12, -24, 24):
                        px = cx + dx
                        py = cy + sign * (MARKER_R + PLATE_GAP + hh + extra)
                        rect = [px - hw, py - hh, px + hw, py + hh]
                        if rect[0] < x0 + 6 or rect[2] > x1 - 6:
                            continue
                        if rect[1] < y0 + 6 or rect[3] > y1 - 6:
                            continue
                        if _rect_on_line(rect, lines_y):
                            continue
                        if _rect_hits(rect, taken, MIN_PLATE_GAP):
                            continue
                        ey = cy + sign * MARKER_R
                        py_edge = py - sign * hh
                        draw.line([cx, ey, cx, ey + sign * 6], fill=(0, 0, 0), width=2)
                        if dx:
                            draw.line([cx, ey + sign * 6, px, py_edge], fill=(0, 0, 0), width=2)
                        else:
                            draw.line([cx, ey + sign * 6, cx, py_edge], fill=(0, 0, 0), width=2)
                        draw.rounded_rectangle(rect, radius=7, fill=(0, 0, 0))
                        ar(draw, (px, py), name, fnt, WHITE)
                        taken.append(rect)
                        return True
        return False

    unplaced = []

    # goalkeeper
    num, name = gk
    gcx, gcy = W / 2, ypos(0.075)
    marker(gcx, gcy, num)
    if not plate(gcx, gcy, name):
        unplaced.append(name)

    idx = 0
    margin = 0.11
    span = 1 - 2 * margin
    for li, count in enumerate(rows):
        frac = row_fracs[min(li, len(row_fracs) - 1)]
        cy = ypos(frac)
        for k in range(count):
            if idx >= len(outfield):
                break
            num, name = outfield[idx]
            idx += 1
            fx = margin + span * (k + 0.5) / count if count > 1 else 0.5
            cx = x0 + fx * pw
            marker(cx, cy, num)
            if not plate(cx, cy, name):
                unplaced.append(name)
    return unplaced


def render(payload, out_path):
    validate(payload)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    comp = payload.get("competition", "")
    rnd = payload.get("round", "")
    kick = payload.get("kickoff", "")
    home = payload["home"]
    away = payload["away"]

    d.rectangle([0, 0, W, 96], fill=(18, 18, 20))
    d.rectangle([0, 96, W, 100], fill=ORANGE)
    head = " - ".join([x for x in [comp, rnd] if x])
    for a, b in (("\u0661", "1"), ("\u0662", "2"), ("\u0663", "3"), ("\u0664", "4"),
                 ("\u0665", "5"), ("\u0666", "6"), ("\u0667", "7"), ("\u0668", "8"),
                 ("\u0669", "9"), ("\u0660", "0")):
        head = head.replace(a, b)
    if any(ch.isdigit() for ch in head):
        head = "\u200e" + head
    ar(d, (W - 36, 48), head, f_ar_bold(34), WHITE, anchor="rm")
    if kick:
        ltr(d, (36, 48), kick, f_num(32), ORANGE, anchor="lm")

    ar(d, (W / 2, 152), "%s ضد %s" % (home.get("name", ""), away.get("name", "")),
       f_ar_bold(44), WHITE)

    pitch_box = (48, 190, W - 48, 1044)
    draw_pitch(d, pitch_box)
    taken = []
    unplaced = []
    unplaced += place_team(d, pitch_box, home, True, taken)
    unplaced += place_team(d, pitch_box, away, False, taken)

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

    d.rectangle([0, H - 96, W, H], fill=(16, 16, 18))
    d.rectangle([0, H - 96, W, H - 92], fill=ORANGE)
    ar(d, (W - 36, H - 48), "إيدج", f_ar_bold(40), WHITE, anchor="rm")
    ltr(d, (36, H - 48), "EDGE", f_num(34), ORANGE, anchor="lm")

    img.save(out_path, "PNG")
    if unplaced:
        print("WARNING: no clear space for plates: %s" % ", ".join(unplaced), file=sys.stderr)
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
