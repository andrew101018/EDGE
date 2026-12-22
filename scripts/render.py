#!/usr/bin/env python3
"""EDGE daily film renderer, 1920x1080, black + brand orange #ff8a1f.

Recovered from the shipped film QL1McPfxhZg (21 Dec 2026) so every episode looks like
the one that went out. Seven card types, one caption bar, one bug.
"""
import os
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
BG      = (5, 6, 8)
PANEL   = (11, 12, 15)
ORANGE  = (255, 138, 31)
WHITE   = (240, 241, 243)
GREY    = (154, 162, 172)
DIM     = (95, 104, 115)
LINE    = (34, 37, 42)

FD = "/usr/share/fonts/truetype/noto"
F_XB = os.path.join(FD, "NotoKufiArabic-ExtraBold.ttf")
F_B  = os.path.join(FD, "NotoKufiArabic-Bold.ttf")
F_SB = os.path.join(FD, "NotoKufiArabic-SemiBold.ttf")
F_M  = os.path.join(FD, "NotoKufiArabic-Medium.ttf")
F_R  = os.path.join(FD, "NotoKufiArabic-Regular.ttf")
F_LAT= "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
F_CAP= os.path.join(FD, "NotoSansArabic-SemiBold.ttf")

_cache = {}
def F(path, size):
    k = (path, size)
    if k not in _cache:
        _cache[k] = ImageFont.truetype(path, size)
    return _cache[k]

def ar(d, xy, text, font, fill, anchor="mm"):
    d.text(xy, text, font=font, fill=fill, anchor=anchor,
           direction="rtl", language="ar")

def num(d, xy, text, font, fill, anchor="mm"):
    d.text(xy, text, font=font, fill=fill, anchor=anchor, direction="ltr")

def numstr(d, xy, text, size, fill, anchor="mm"):
    """A number that carries a dash or a colon needs a face that has those glyphs."""
    if any(ch in str(text) for ch in "-:"):
        d.text(xy, str(text), font=F(F_LAT, size), fill=fill, anchor=anchor, direction="ltr")
    else:
        d.text(xy, str(text), font=F(F_B, size), fill=fill, anchor=anchor, direction="ltr")

def fit(text, path, size, maxw, rtl=True):
    """Shrink a name until it fits its column, so no name can land on a number."""
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    while size > 22:
        f = F(path, size)
        if probe.textlength(text, font=f, direction="rtl" if rtl else "ltr") <= maxw:
            return f
        size -= 2
    return F(path, size)

def base(caption=None):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for i in range(0, H, 6):
        a = 1 - abs(i - H * 0.45) / (H * 0.9)
        if a > 0:
            d.rectangle([0, i, W, i + 6], fill=(int(5 + 3 * a), int(6 + 3 * a), int(8 + 4 * a)))
    d.rectangle([0, 0, W, 7], fill=ORANGE)
    bug = Image.new("RGBA", (230, 76), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bug)
    bd.rounded_rectangle([0, 0, 229, 75], radius=16, fill=(18, 19, 23, 235))
    bd.text((22, 36), "EDGE", font=F(F_LAT, 34), fill=WHITE, anchor="lm")
    bd.ellipse([152, 28, 176, 52], fill=ORANGE)
    im.paste(bug, (48, 34), bug)
    if caption:
        cap(im, caption)
    return im

def cap(im, text):
    d = ImageDraw.Draw(im)
    y0, y1 = H - 62, H - 6
    d.rounded_rectangle([120, y0, W - 120, y1], radius=10, fill=PANEL)
    d.rectangle([120, y0, 130, y1], fill=ORANGE)
    size = 34
    while size > 22:
        f = F(F_CAP, size)
        if d.textlength(text, font=f, direction="rtl") <= W - 340:
            break
        size -= 2
    ar(d, (W // 2, (y0 + y1) // 2 + 1), text, F(F_CAP, size), WHITE)

def _title(im, text, y=196, size=54, color=ORANGE):
    d = ImageDraw.Draw(im)
    ar(d, (W // 2, y), text, F(F_B, size), color)

def stat(number, label, context, caption=None):
    im = base(caption)
    _title(im, label, 200, 50)
    d = ImageDraw.Draw(im)
    num(d, (W // 2, 400), str(number), F(F_XB, 250), WHITE)
    d.rectangle([W // 2 - 90, 552, W // 2 + 90, 558], fill=ORANGE)
    if context:
        ar(d, (W // 2, 640), context, F(F_M, 42), WHITE)
    return im

def results(rows, title="النتايج", subtitle=None, caption=None):
    """rows: [(competition, home, home_score, away_score, away)] read right to left."""
    im = base(caption)
    d = ImageDraw.Draw(im)
    ar(d, (W - 130, 150), title, F(F_B, 50), ORANGE, anchor="rm")
    if subtitle:
        ar(d, (130, 150), subtitle, F(F_M, 32), GREY, anchor="lm")
    y = 258
    step = min(104, int(620 / max(len(rows), 1)))
    for comp, home, sh, sa, away in rows:
        d.line([180, y - 46, W - 180, y - 46], fill=LINE, width=2)
        ar(d, (W - 150, y), comp, F(F_R, 28), DIM, anchor="rm")
        ar(d, (W - 430, y), home, fit(home, F_SB, 44, 240), WHITE, anchor="rm")
        numstr(d, (W - 800, y), "%s - %s" % (sh, sa), 44, ORANGE)
        ar(d, (W - 920, y), away, fit(away, F_SB, 44, 430), WHITE, anchor="rm")
        y += step
    d.line([180, y - 46, W - 180, y - 46], fill=LINE, width=2)
    return im

def versus(teamA, teamB, rows, title, caption=None, note=None):
    """teamA on the right in orange, teamB on the left in grey. rows: [(label, a, b)]."""
    im = base(caption)
    _title(im, title, 176, 52)
    d = ImageDraw.Draw(im)
    ar(d, (W - 430, 300), teamA, F(F_XB, 60), ORANGE, anchor="rm")
    ar(d, (430, 300), teamB, F(F_XB, 60), GREY, anchor="lm")
    y = 420
    for label, va, vb in rows:
        num(d, (W - 490, y), str(va), F(F_B, 62), WHITE, anchor="rm")
        ar(d, (W // 2, y), label, F(F_M, 34), GREY)
        num(d, (490, y), str(vb), F(F_B, 62), WHITE, anchor="lm")
        y += 118
        d.line([180, y - 58, W - 180, y - 58], fill=LINE, width=2)
    if note:
        ar(d, (W // 2, y + 40), note, F(F_M, 36), ORANGE)
    return im

def pattern(title, lines, caption=None):
    im = base(caption)
    _title(im, title, 200, 52)
    d = ImageDraw.Draw(im)
    y = 400 if len(lines) <= 2 else 340
    for ln in lines:
        ar(d, (W // 2, y), ln, F(F_SB, 54), WHITE)
        y += 110
    return im

def fixtures(title, rows, caption=None):
    """rows: [(cairo_time, home, away)] — home sits on the right."""
    im = base(caption)
    _title(im, title, 176, 52)
    d = ImageDraw.Draw(im)
    y = 290
    step = min(98, int(560 / max(len(rows), 1)))
    for t, home, away in rows:
        numstr(d, (300, y), t, 34, DIM, anchor="lm")
        ar(d, (1360, y), away, F(F_SB, 42), WHITE, anchor="rm")
        ar(d, (1420, y), home, F(F_SB, 42), WHITE, anchor="lm")
        y += step
    return im


def hline(im, parts, y, gap=18, fill=WHITE):
    """Lay mixed Arabic/Latin parts left to right (visual order), centred on the frame."""
    d0 = ImageDraw.Draw(im)
    widths = []
    for text, font, rtl in parts:
        widths.append(d0.textlength(text, font=font, direction="rtl" if rtl else "ltr"))
    total = sum(widths) + gap * (len(parts) - 1)
    layer = Image.new("RGBA", (int(total) + 40, 200), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    x = 20.0
    for (text, font, rtl), w in zip(parts, widths):
        if rtl:
            ld.text((x + w, 100), text, font=font, fill=fill, anchor="rm", direction="rtl", language="ar")
        else:
            ld.text((x, 100), text, font=font, fill=fill, anchor="lm", direction="ltr")
        x += w + gap
    im.paste(layer, (int(W / 2 - layer.width / 2), int(y - 100)), layer)

def end(line="تابع EDGE", channels=("t.me/edgefootballplatform", "instagram.com/edge_footballl"), caption=None):
    im = base(caption)
    d = ImageDraw.Draw(im)
    d.text((W // 2 - 40, 330), "EDGE", font=F(F_LAT, 132), fill=WHITE, anchor="mm", direction="ltr")
    d.ellipse([W // 2 + 120, 292, W // 2 + 152, 324], fill=ORANGE)
    hline(im, [("EDGE", F(F_LAT, 64), False), ("تابع", F(F_XB, 64), True)], 500, gap=24)
    d.rectangle([W // 2 - 80, 572, W // 2 + 80, 578], fill=ORANGE)
    y = 690
    for c in channels:
        d.text((W // 2, y), c, font=F(F_LAT, 38), fill=GREY, anchor="mm", direction="ltr")
        y += 74
    return im

CARDS = {"stat": stat, "results": results, "versus": versus, "pattern": pattern,
         "fixtures": fixtures, "end": end}
