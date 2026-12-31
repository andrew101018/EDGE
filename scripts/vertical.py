#!/usr/bin/env python3
import os
import re
"""EDGE daily film, vertical cut, 1080x1920.

Not a crop. The wide cards are 1920x1080 with the tables across the full width and the caption band
along the bottom edge; the middle 1080 columns of that frame cut both ends of every result row and
leave the type at phone size. So every card is re-drawn for portrait:

    brand strip   y    0 -  150
    title         y  190 -  330
    body          y  360 - 1440
    caption band  y 1500 - 1810   (bottom-anchored, grown upward)
    safe margins  y  150 and 110  (Reels cover the bottom, Stories the top)

The tactical pitch is rotated, not squashed: length runs up the screen, so the attacking direction
is upward, and the same zones, dots and arrows are transposed into the portrait frame.
"""
import math

from PIL import Image, ImageDraw, ImageFilter

import render as R
from render import bare, check_layout, _box, _BOXES

VW, VH = 1080, 1920
BG, PANEL, ORANGE, WHITE, GREY, DIM, LINE = R.BG, R.PANEL, R.ORANGE, R.WHITE, R.GREY, R.DIM, R.LINE
F, ar, num, numstr, fit = R.F, R.ar, R.num, R.numstr, R.fit
F_XB, F_B, F_SB, F_M, F_R, F_LAT, F_CAP = R.F_XB, R.F_B, R.F_SB, R.F_M, R.F_R, R.F_LAT, R.F_CAP

MARGIN = 64
CAP_TOP, CAP_BOTTOM = 1500, 1812
BODY_TOP, BODY_BOTTOM = 360, 1440


def photo_bg(im, path, blur=1.2, scrim=200):
    if not os.path.exists(path):
        raise SystemExit("photo file missing: %s" % path)
    ph = Image.open(path).convert("RGB")
    s_ = max(VW / ph.width, VH / ph.height)
    ph = ph.resize((int(ph.width * s_ + 0.5), int(ph.height * s_ + 0.5)), Image.LANCZOS)
    x = (ph.width - VW) // 2
    y = (ph.height - VH) // 2
    ph = ph.crop((x, y, x + VW, y + VH))
    if blur:
        ph = ph.filter(ImageFilter.GaussianBlur(blur))
    im.paste(ph, (0, 0))
    lay = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    for i in range(VH):
        a = int(scrim * (1 - i / VH) ** 0.6 + 60)
        ld.rectangle([0, i, VW, i + 1], fill=(5, 6, 8, min(225, a)))
    return Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")


def base(caption=None, photo=None, credit=None, licence=None):
    im = Image.new("RGB", (VW, VH), BG)
    d = ImageDraw.Draw(im)
    for i in range(0, VH, 6):
        a = 1 - abs(i - VH * 0.42) / (VH * 0.95)
        if a > 0:
            d.rectangle([0, i, VW, i + 6], fill=(int(5 + 3 * a), int(6 + 3 * a), int(8 + 4 * a)))
    if photo:
        _guard_credit(photo, licence, credit)   # the same licence rule as the wide cut, not a second one
        im = photo_bg(im, photo)
        d = ImageDraw.Draw(im)
    _BOXES.clear()
    _box("mark", (MARGIN + 22, 76, MARGIN + 176, 108))
    d.rectangle([0, 0, VW, 8], fill=ORANGE)
    # no plate on a dark ground: the mark is letters and a dot, and the plate is for a photograph
    d.text((MARGIN + 22, 92), "EDGE", font=F(F_LAT, 34), fill=WHITE, anchor="lm")
    d.ellipse([MARGIN + 152, 84, MARGIN + 176, 108], fill=ORANGE)
    _topbar(im)
    if credit:
        cy = (CAP_TOP - 46) if caption else (VH - 70)
        d.text((MARGIN, cy), str(credit), font=F(F_LAT, 24), fill=GREY, anchor="lm")
        _box("credit", d.textbbox((MARGIN, cy), str(credit), font=F(F_LAT, 24), anchor="lm"), container="photo")
    if caption:
        cap(im, caption)
    return im


def wrap(d, text, font, width, maxlines=4):
    """Greedy wrap to `width`, right-to-left, keeping the words whole."""
    words, cur, lines = str(text).split(), "", []
    for w in words:
        t = (cur + " " + w).strip()
        if not cur or d.textlength(t, font=font, direction="rtl") <= width:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > maxlines:
        lines = lines[:maxlines]
    return lines


# --- the fixed frame, vertical -------------------------------------------------------------------
# Same bar as the wide cut, on this cut's own geometry: 1080 wide, margin 64, the mark's box ends at
# y=108, so the rule sits at 124 to clear it and the count at 86 to clear the rule.
_BAR = {"idx": 0, "total": 0, "label": None}


def set_bar(idx, total, label=None):
    _BAR["idx"], _BAR["total"], _BAR["label"] = idx, total, label


def _topbar(im):
    if not _BAR["idx"]:
        return
    d = ImageDraw.Draw(im)
    f = F(F_LAT, 30)
    txt = "%d/%d" % (_BAR["idx"], _BAR["total"])
    x = VW - 70
    d.text((x, 86), txt, font=f, fill=DIM, anchor="rm")
    _box("bar_count", d.textbbox((x, 86), txt, font=f, anchor="rm"))
    if _BAR["label"]:
        bad = re.findall(r"[\u0660-\u0669\u06f0-\u06f9]", _BAR["label"])
        if bad:
            raise SystemExit("bar label carries Arabic-Indic digits %r - every card surface is Western" % bad)
        ar(d, (x - 120, 86), _BAR["label"], F(F_M, 26), DIM, anchor="rm")
        _box("bar_label", d.textbbox((x - 120, 86), _BAR["label"], font=F(F_M, 26), anchor="rm",
                                     direction="rtl", language="ar"))
    d.line([MARGIN + 32, 124, VW - 96, 124], fill=LINE, width=2)
    _box("bar_rule", (MARGIN + 32, 122, VW - 96, 126))


def cap(im, text):
    """The spoken line, at the size a phone reads. Grown upward from the bottom, never shortened."""
    text = bare(text)
    d = ImageDraw.Draw(im)
    avail = VW - 2 * MARGIN - 44
    size = 46
    f = F(F_CAP, size)
    lines = [str(text)]
    if d.textlength(text, font=f, direction="rtl") > avail:
        for size in (46, 44, 42, 40, 38, 36):
            f = F(F_CAP, size)
            lines = wrap(d, text, f, avail, 4)
            if len(lines) <= 4:
                break
    n = len(lines)
    lh = int(size * 1.52)
    h = max(110, lh * n + 40)
    y1 = CAP_BOTTOM - 40
    global _LAST_BAND
    y0 = max(CAP_TOP, y1 - h)
    d.rounded_rectangle([MARGIN, y0, VW - MARGIN, y1], radius=12, fill=PANEL)
    # leading edge of Arabic text is the right side; same rule as the wide cut
    d.rectangle([VW - MARGIN - 12, y0, VW - MARGIN, y1], fill=ORANGE)
    cy = (y0 + y1) // 2
    if n == 1:
        ar(d, (VW // 2, cy + 1), lines[0], f, WHITE)
    else:
        top = cy - (n - 1) * lh // 2
        for i, ln in enumerate(lines):
            ar(d, (VW // 2, top + i * lh), ln, f, WHITE)
    _LAST_BAND = y0
    _box("band", (MARGIN, y0, VW - MARGIN, y1))
    for i, ln in enumerate(lines):
        yy = cy + 1 if n == 1 else top + i * lh
        _box("caption%d" % (i + 1), d.textbbox((VW // 2, yy), ln, font=f, anchor="mm", direction="rtl", language="ar"), container="band")
        bb = d.textbbox((VW // 2, yy), ln, font=f, anchor="mm", direction="rtl", language="ar")
        if bb[3] > VH - 34 or bb[1] < 200:
            raise SystemExit("vertical caption line %d leaves the safe area: bbox %s" % (i + 1, bb))


def _title(im, text, y=250, size=64, color=ORANGE):
    d = ImageDraw.Draw(im)
    ar(d, (VW // 2, y), text, F(F_B, size), color)


def rule(im, y, half=90):
    d = ImageDraw.Draw(im)
    d.rectangle([VW // 2 - half, y, VW // 2 + half, y + 7], fill=ORANGE)


def stat(number, label, context, caption=None, scale=1.0, title_alpha=1.0, photo=None, credit=None, licence=None):
    im = base(caption, photo=photo, credit=credit, licence=licence)
    if title_alpha >= 1.0:
        _title(im, label, 250, 60)
    else:
        d0 = ImageDraw.Draw(im)
        mix = tuple(int(BG[i] + (ORANGE[i] - BG[i]) * max(0.0, min(1.0, title_alpha))) for i in range(3))
        ar(d0, (VW // 2, 250), label, F(F_B, 60), mix)
    d = ImageDraw.Draw(im)
    num(d, (VW // 2, 830), str(number), F(F_XB, max(20, int(360 * scale))), WHITE)
    rule(im, 1010, 110)
    if context:
        f = F(F_M, 52)
        for i, ln in enumerate(wrap(d, context, f, VW - 2 * MARGIN - 40, 3)):
            ar(d, (VW // 2, 1120 + i * 72), ln, f, WHITE)
    return im


def results(rows, title="النتايج", subtitle=None, caption=None, photo=None, credit=None, licence=None):
    """One match per block, not one row per match: the width is 1080, not 1920."""
    im = base(caption, photo=photo, credit=credit, licence=licence)
    t = ImageDraw.Draw(im)
    ar(t, (VW - MARGIN, 250), title, F(F_B, 56), ORANGE, anchor="rm")
    if subtitle:
        ar(t, (MARGIN, 250), subtitle, F(F_M, 34), GREY, anchor="lm")
    d = ImageDraw.Draw(im)
    n = max(len(rows), 1)
    top = 430
    span = BODY_BOTTOM - top - 40
    step = min(310, span // n)
    for i, (comp, home, sh, sa, away) in enumerate(rows):
        y = top + i * step
        d.line([MARGIN, y, VW - MARGIN, y], fill=LINE, width=2)
        if comp:
            ar(d, (VW - MARGIN, y + 26), comp, F(F_R, 30), DIM, anchor="rm")
        yy = y + 88
        R.score_row(d, yy, home, sh, away, sa, VW - MARGIN, MARGIN, fit(home, F_SB, 46, 420), 50, away_lm=True)
    d.line([MARGIN, top + n * step, VW - MARGIN, top + n * step], fill=LINE, width=2)
    return im


def versus(teamA, teamB, rows, title, caption=None, note=None, photo=None, credit=None, licence=None):
    """Teams stacked, then the numbers: label above, the two values below it."""
    im = base(caption, photo=photo, credit=credit, licence=licence)
    _title(im, title, 230, 58)
    d = ImageDraw.Draw(im)
    ar(d, (VW - MARGIN, 380), teamA, fit(teamA, F_XB, 66, 470), ORANGE, anchor="rm")
    ar(d, (MARGIN, 380), teamB, fit(teamB, F_XB, 66, 470), GREY, anchor="lm")
    d.line([MARGIN, 440, VW - MARGIN, 440], fill=LINE, width=2)
    n = max(len(rows), 1)
    step = min(220, (BODY_BOTTOM - 520 - (90 if note else 0)) // n)
    for i, (label, va, vb) in enumerate(rows):
        y = 520 + i * step
        ar(d, (VW // 2, y), label, F(F_M, 34), GREY)
        numstr(d, (VW - MARGIN - 20, y + 62), str(va), 62, WHITE, anchor="rm")
        numstr(d, (MARGIN + 20, y + 62), str(vb), 62, WHITE, anchor="lm")
    if note:
        ar(d, (VW // 2, BODY_BOTTOM - 40), note, F(F_M, 38), ORANGE)
    return im


def pattern(title=None, lines=(), caption=None, photo=None, credit=None, licence=None):
    im = base(caption, photo=photo, credit=credit, licence=licence)
    _title(im, title or "", 240, 58)
    d = ImageDraw.Draw(im)
    f = F(F_SB, 54)
    y = 400
    for ln in lines:
        for part in wrap(d, ln, f, VW - 2 * MARGIN - 30, 3):
            ar(d, (VW // 2, y), part, f, WHITE)
            y += 96
        y += 26
        if y > BODY_BOTTOM - 40:
            break
    return im


def fixtures(title=None, rows=(), caption=None, photo=None, credit=None, licence=None):
    im = base(caption, photo=photo, credit=credit, licence=licence)
    _title(im, title or "", 240, 58)
    d = ImageDraw.Draw(im)
    n = max(len(rows), 1)
    step = min(260, (BODY_BOTTOM - 400) // n)
    for i, row in enumerate(rows):
        r = list(row) + ["", "", ""] if isinstance(row, (list, tuple)) else [row, "", ""]
        tm, home, away = r[:3]
        y = 400 + i * step
        d.line([MARGIN, y - 40, VW - MARGIN, y - 40], fill=LINE, width=2)
        if tm:
            numstr(d, (MARGIN, y + 20), str(tm), 40, ORANGE, anchor="lm")
        pair = "%s ضد %s" % (home, away)      # Kufi has no multiplication sign; the guard says so
        ar(d, (VW - MARGIN, y + 20), pair, fit(pair, F_SB, 44, VW - 2 * MARGIN - 130),
           WHITE, anchor="rm")
    return im


def end(line="تابع EDGE", channels=("t.me/edgefootballplatform", "instagram.com/edge_footballl"),
        caption=None, photo=None, credit=None, licence=None):
    im = base(caption, photo=photo, credit=credit, licence=licence)
    d = ImageDraw.Draw(im)
    d.text((VW // 2, 700), "EDGE", font=F(F_LAT, 210), fill=WHITE, anchor="mm", direction="ltr")
    rule(im, 830, 120)
    # the line is mixed script: Kufi has no Latin letters, so each run is drawn in the face that has it
    ar_txt = "".join(ch for ch in line if ch.isalpha() and ord(ch) > 0x0590) or "تابع"
    lat_txt = "".join(ch for ch in line if ch.isascii() and ch.isalpha()) or "EDGE"
    fa, fl = F(F_XB, 76), F(F_LAT, 76)
    wa = d.textlength(ar_txt, font=fa, direction="rtl")
    wl = d.textlength(lat_txt, font=fl, direction="ltr")
    gap = 26
    total = wa + wl + gap
    left = VW / 2 - total / 2
    d.text((left + total - wa / 2, 940), ar_txt, font=fa, fill=WHITE, anchor="mm", direction="rtl")
    d.text((left + wl / 2, 940), lat_txt, font=fl, fill=WHITE, anchor="mm", direction="ltr")
    for i, c in enumerate(channels):
        d.text((VW // 2, 1090 + i * 74), c, font=F(F_LAT, 42), fill=GREY, anchor="mm", direction="ltr")
    return im


# --- the pitch, rotated: length runs up the screen, attack upward -------------------------------

_PL, _PW = 1040, 676                     # 105 x 68 at this scale, length up the screen
PITCH_V = (VW // 2 - _PW // 2, 400, VW // 2 + _PW // 2, 400 + _PL)


def _pxv(x, y):
    """Wide (x along the length, y across the width) -> portrait (y across, x up the screen)."""
    x0, y0, x1, y1 = PITCH_V
    return (x0 + (x1 - x0) * y, y1 - (y1 - y0) * x)


def _pitch_v(d):
    x0, y0, x1, y1 = PITCH_V
    d.rounded_rectangle([x0 - 6, y0 - 6, x1 + 6, y1 + 6], radius=8, outline=LINE, width=3)
    d.rectangle([x0, y0, x1, y1], outline=LINE, width=3)
    d.line([x0, (y0 + y1) // 2, x1, (y0 + y1) // 2], fill=LINE, width=3)
    r = int((x1 - x0) * 0.13)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=LINE, width=3)
    bw = int((x1 - x0) * 0.59)      # the box is 59% of the pitch's width
    bh = int((y1 - y0) * 0.16)      # and 16% of its length
    d.rectangle([cx - bw // 2, y0, cx + bw // 2, y0 + bh], outline=LINE, width=3)
    d.rectangle([cx - bw // 2, y1 - bh, cx + bw // 2, y1], outline=LINE, width=3)


def _zone_v(im, box, alpha=48):
    lay = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    a, b = _pxv(box[0], box[1]), _pxv(box[2], box[3])
    x0, x1 = sorted((a[0], b[0]))
    y0, y1 = sorted((a[1], b[1]))
    ld.rounded_rectangle([x0, y0, x1, y1], radius=14,
                         fill=(255, 138, 31, alpha), outline=(255, 138, 31, 110), width=2)
    im.paste(lay, (0, 0), lay)


def _arrow_v(d, a, b, color=ORANGE, width=5, head=20):
    p, q = _pxv(*a), _pxv(*b)
    d.line([p, q], fill=color, width=width)
    ang = math.atan2(q[1] - p[1], q[0] - p[0])
    for s in (+1, -1):
        d.polygon([q,
                   (q[0] - head * math.cos(ang - s * 0.42), q[1] - head * math.sin(ang - s * 0.42)),
                   (q[0] - head * math.cos(ang - s * 0.42) * 0.55,
                    q[1] - head * math.sin(ang - s * 0.42) * 0.55)],
                  fill=color)


def _dot_v(d, xy, team):
    p = _pxv(*xy)
    r = 19
    fill = ORANGE if team == "atk" else (70, 78, 88)
    d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=fill)
    d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], outline=BG, width=3)


def diagram(kind, title=None, note=None, caption=None, photo=None, credit=None, licence=None):
    if kind not in R.PRESETS:
        raise SystemExit("unknown diagram %r; have %s" % (kind, sorted(R.PRESETS)))
    p = R.PRESETS[kind]
    im = base(caption, photo=photo, credit=credit, licence=licence)
    _title(im, title or p["title"], 300, 56)
    d = ImageDraw.Draw(im)
    _pitch_v(d)
    _zone_v(im, p["zone"])
    for a, b in p["arrows"]:
        _arrow_v(d, a, b)
    for team, x, y in p["dots"]:
        _dot_v(d, (x, y), team)
    if (note or p.get("note")) and not caption:
        f = F(F_M, 38)
        for i, ln in enumerate(wrap(d, note or p["note"], f, VW - 2 * MARGIN - 30, 2)):
            ar(d, (VW // 2, PITCH_V[3] + 60 + i * 52), ln, f, WHITE)
    return im



def _guard_credit(path, licence, credit):
    """The licence decides whether the credit is drawn, in both directions. Same rule as the wide cut."""
    lic = (licence or "").strip().upper()
    if not lic:
        raise SystemExit("photo %s: no licence recorded, and an unrecorded licence is not a licence" % path)
    if "-SA" in lic or " SA " in lic or lic.endswith("SA"):
        raise SystemExit("photo %s: %s is share-alike, and these films do not use share-alike" % (path, licence))
    needs = lic.startswith("CC BY") or lic.startswith("CC-BY")
    free = lic.startswith("CC0") or "PUBLIC DOMAIN" in lic or lic in ("PD", "PD-OLD")
    if needs and not credit:
        raise SystemExit("photo %s: %s requires attribution and the card carries no credit" % (path, licence))
    if free and credit:
        raise SystemExit("photo %s: %s needs no credit and nothing is written on the image for it" % (path, licence))
    if not (needs or free):
        raise SystemExit("photo %s: licence %r is not one this film may use" % (path, licence))


def photo(path, licence=None, label=None, credit=None, caption=None):
    """A photograph carrying a beat on its own, in portrait."""
    _guard_credit(path, licence, credit)
    im = base(caption, photo=path, credit=credit)
    if label:
        d = ImageDraw.Draw(im)
        ar(d, (VW - MARGIN, 300), label, F(F_B, 44), WHITE, anchor="rm")
    return im


def opening(question, sub=None, photo=None, credit=None, caption=None, licence=None):
    """The first frame in portrait: the question over a real photograph."""
    if photo:
        _guard_credit(photo, licence, credit)
    im = base(caption, photo=photo, credit=credit, licence=licence)
    d = ImageDraw.Draw(im)
    f = F(F_XB, 92)
    lines = wrap(d, question, f, VW - 2 * MARGIN, 4)
    top = 620 - (len(lines) - 1) * 58
    for i, ln in enumerate(lines):
        ar(d, (VW // 2, top + i * 116), ln, f, WHITE)
    y = top + (len(lines) - 1) * 116 + 86
    d.rectangle([VW // 2 - 100, y, VW // 2 + 100, y + 7], fill=ORANGE)
    if sub:
        sf = F(F_M, 52)
        for i, ln in enumerate(wrap(d, sub, sf, VW - 2 * MARGIN, 3)):
            ar(d, (VW // 2, y + 80 + i * 66), ln, sf, WHITE)
    return im


CARDS = {"opening": opening, "photo": photo, "stat": stat, "results": results, "versus": versus, "pattern": pattern,
         "fixtures": fixtures, "end": end, "diagram": diagram}
