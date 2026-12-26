#!/usr/bin/env python3
"""EDGE daily film renderer, 1920x1080, black + brand orange #ff8a1f.

Recovered from the shipped film QL1McPfxhZg (21 Dec 2026) so every episode looks like
the one that went out. Seven card types, one caption bar, one bug.
"""
import os
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "assets", "tools"))
import assets  # noqa: E402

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

_TOFU = {}

def _tofu_mask(path, size=40):
    key = (path, size)
    if key not in _TOFU:
        f = F(path, size)
        _TOFU[key] = bytes(f.getmask("\ue000"))
    return _TOFU[key]

def missing_glyphs(text, path=None):
    """Characters this font cannot draw, detected by matching its .notdef bitmap.

    Kufi keeps meeting punctuation it does not have (em dash, slash, middot) and draws a
    tofu box instead. That box is a sentence the viewer never finishes, so it is an error
    here rather than a surprise in the master.
    """
    path = path or F_B
    ref = _tofu_mask(path)
    f = F(path, 40)
    bad = []
    for ch in dict.fromkeys(str(text)):
        if ch.isspace():
            continue
        try:
            if bytes(f.getmask(ch)) == ref:
                bad.append(ch)
        except Exception:
            bad.append(ch)
    return bad

def assert_glyphs(text, where="", path=None):
    bad = missing_glyphs(text, path)
    if bad:
        import unicodedata
        named = ", ".join("%r (%s)" % (c, unicodedata.name(c, "unnamed")) for c in bad)
        raise SystemExit("font cannot draw %s%s: %s" % (named, (" in " + where) if where else "", str(text)[:80]))

def ar(d, xy, text, font, fill, anchor="mm"):
    assert_glyphs(text, "an Arabic text run", getattr(font, "path", None))
    d.text(xy, text, font=font, fill=fill, anchor=anchor,
           direction="rtl", language="ar")

def num(d, xy, text, font, fill, anchor="mm"):
    d.text(xy, text, font=font, fill=fill, anchor=anchor, direction="ltr")

def numstr(d, xy, text, size, fill, anchor="mm"):
    """A number that carries a dash or a colon needs a face that has those glyphs."""
    if any(ch in str(text) for ch in "-:/.,"):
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

_MARK = {}

def mark_layer(im, canvas="16x9"):
    """العلامة، بأرقام assets/motion/moves.json، وبلاطة بس لو فيه حاجة وراها.

    عرض العلامة بيتقرا من مرساة الكانفاس. البلاطة والظل بيتحسبوا من اللي ورا المكان:
    على سواد مفيش بلاطة (المستطيل اللي كان بيتشاف)، وعلى صورة فيه بلاطة مفلطحة.
    """
    m = assets.load_moves()
    anchor = assets.motion(canvas)
    pl = m.get("plate")
    if not pl:
        raise assets.AssetMissing("moves: مفيش بلاطة في جدول الحركات")
    import math
    mw = int(anchor["mark_w"]); mh = int(mw * 0.33)
    pos = (int(anchor["x"]), int(anchor["y"]))
    px, py = int(mw * pl["pad_x"]), int(mh * pl["pad_y"])
    cw, ch = mw + 2 * px, mh + 2 * py
    x, y = pos
    behind = im.convert("L").crop((x, y, min(x + cw, im.width), min(y + ch, im.height)))
    lum = sum(behind.getdata()) / max(1, behind.width * behind.height)
    need_plate = lum > 42
    key = (canvas, need_plate, round(lum))
    if key in _MARK:
        return _MARK[key]
    layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    if need_plate:
        mask = Image.new("L", (cw, ch), 0)
        mp = mask.load()
        for yy in range(ch):
            dy = (yy - ch / 2) / (ch / 2)
            for xx in range(cw):
                dx = (xx - cw / 2) / (cw / 2)
                r = math.sqrt(dx * dx + dy * dy)
                mp[xx, yy] = int((max(0.0, min(1.0, 1.0 - r)) ** pl["falloff"]) * pl["max_alpha"])
        mask = mask.filter(ImageFilter.GaussianBlur(pl["blur"]))
        plate = Image.new("RGBA", (cw, ch), (0, 0, 0, 0)); plate.putalpha(mask)
        layer.alpha_composite(plate)
    fsize = max(18, int(34 * mw / 240))
    f = F(F_LAT, fsize)
    if need_plate:
        shadow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).text((px + 2, py + mh // 2), "EDGE", font=f, fill=(0, 0, 0, 255), anchor="lm")
        layer.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(7)))
    d = ImageDraw.Draw(layer)
    d.text((px + 2, py + mh // 2), "EDGE", font=f, fill=WHITE, anchor="lm")
    rr = max(6, int(mw * 0.045))
    d.ellipse([px + mw - 3 * rr, py + mh // 2 - rr, px + mw - rr, py + mh // 2 + rr], fill=ORANGE)
    _MARK[key] = layer
    return layer

def credit_line(d, xy, text, size=22, anchor="rm", colour=None):
    """سطر الحقوق: لاتيني بحرفه، وعربي بخطه. المؤلف ممكن يكون أي حاجة."""
    import re
    col = colour or DIM
    arabic = bool(re.search(r"[\u0600-\u06FF]", text))
    if arabic:
        ar(d, xy, text, F(F_M, size), col, anchor=anchor)
    else:
        d.text(xy, text, font=F(F_LAT, size), fill=col, anchor=anchor, direction="ltr")


CAP_RESERVE = 170   # مكان شريط الكابشن على كارت الصورة، تحته مش فوقه

def paste_mark(im, canvas):
    """مكان العلامة من المرساة، مرة واحدة، ومفيش ثابت في الكود."""
    a = assets.motion(canvas)
    ml = mark_layer(im, canvas)
    im.paste(ml, (int(a["x"]), int(a["y"])), ml)


def base(caption=None):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for i in range(0, H, 6):
        a = 1 - abs(i - H * 0.45) / (H * 0.9)
        if a > 0:
            d.rectangle([0, i, W, i + 6], fill=(int(5 + 3 * a), int(6 + 3 * a), int(8 + 4 * a)))
    d.rectangle([0, 0, W, 7], fill=ORANGE)
    paste_mark(im, "16x9")
    if caption:
        cap(im, caption)
    return im

def cap(im, text):
    """One line if it fits, otherwise wrap to two or three and grow the bar upward.

    The caption carries the words the voice says, so it is never shortened to fit.
    """
    d = ImageDraw.Draw(im)
    avail = W - 340
    size = 34
    while size > 22:
        if d.textlength(text, font=F(F_CAP, size), direction="rtl") <= avail:
            break
        size -= 2
    f = F(F_CAP, size)
    lines = [text]
    if d.textlength(text, font=f, direction="rtl") > avail:
        for size in (30, 28, 26, 24, 22):
            f = F(F_CAP, size)
            cur, lines = "", []
            for w in text.split():
                t = (cur + " " + w).strip()
                if not cur or d.textlength(t, font=f, direction="rtl") <= avail:
                    cur = t
                else:
                    lines.append(cur)
                    cur = w
            if cur:
                lines.append(cur)
            if len(lines) <= 3:
                break
    n = len(lines)
    lh = int(size * 1.34)
    h = max(56, lh * n + 20)
    y1 = H - 6
    y0 = y1 - h
    d.rounded_rectangle([120, y0, W - 120, y1], radius=10, fill=PANEL)
    d.rectangle([W - 130, y0, W - 120, y1], fill=ORANGE)   # بداية السطر العربي على اليمين
    cy = (y0 + y1) // 2
    if n == 1:
        ar(d, (W // 2, cy + 1), lines[0], f, WHITE)
    else:
        top = cy - (n - 1) * lh // 2
        for i, ln in enumerate(lines):
            ar(d, (W // 2, top + i * lh), ln, f, WHITE)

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

def score_sides(sh, sa):
    """Which score belongs to which side.

    In an Arabic frame the team on the right is the home side. One "%s - %s" run drawn left to right
    puts the away score beside the home team; a centred pair bound by adjacency is still read the
    other way round by a viewer trained on a Latin scoreline. So each score is drawn immediately
    beside its own team name: no shared run, no dash to misread.
    """
    return str(sh), str(sa)


def score_row(d, y, home, sh, away, sa, home_x, away_x, name_font, size=44, color=None,
              pad=24, away_lm=False):
    right, left = score_sides(sh, sa)
    col = color or ORANGE
    ar(d, (home_x, y), home, name_font, WHITE, anchor="rm")
    wh = d.textlength(str(home), font=name_font, direction="rtl")
    d.text((home_x - wh - pad, y), right, font=F(F_LAT, size), fill=col, anchor="rm", direction="ltr")
    ar(d, (away_x, y), away, name_font, WHITE, anchor=("lm" if away_lm else "rm"))
    wa = d.textlength(str(away), font=name_font, direction="rtl")
    if away_lm:
        d.text((away_x + wa + pad, y), left, font=F(F_LAT, size), fill=col, anchor="lm", direction="ltr")
    else:
        d.text((away_x + pad, y), left, font=F(F_LAT, size), fill=col, anchor="lm", direction="ltr")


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
        score_row(d, y, home, sh, away, sa, W - 430, W - 920, fit(home, F_SB, 44, 240), 44)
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


# ---------------------------------------------------------------- diagrams
# Four reusable tactical drawings. A film selects one and labels it; nobody redraws
# the tactic at the deadline. Coordinates are normalised: (0,0) is the top-left corner
# of the pitch, (1,1) the bottom-right. The attacking side always attacks left to right.

PITCH = (420, 250, 1500, 860)   # x0, y0, x1, y1 inside the 1920x1080 frame

def _px(x, y):
    x0, y0, x1, y1 = PITCH
    return (x0 + (x1 - x0) * x, y0 + (y1 - y0) * y)

def _pitch(im, d):
    x0, y0, x1, y1 = PITCH
    d.rounded_rectangle([x0 - 6, y0 - 6, x1 + 6, y1 + 6], radius=8, outline=LINE, width=3)
    d.rectangle([x0, y0, x1, y1], outline=LINE, width=3)
    d.line([(x0 + x1) // 2, y0, (x0 + x1) // 2, y1], fill=LINE, width=3)
    r = int((y1 - y0) * 0.13)
    cy = (y0 + y1) // 2
    d.ellipse([(x0 + x1) // 2 - r, cy - r, (x0 + x1) // 2 + r, cy + r], outline=LINE, width=3)
    bh = int((y1 - y0) * 0.59)   # true proportions: box is 59% of the pitch's width
    bw = int((x1 - x0) * 0.16)   # and 16% of its length
    d.rectangle([x0, cy - bh // 2, x0 + bw, cy + bh // 2], outline=LINE, width=3)
    d.rectangle([x1 - bw, cy - bh // 2, x1, cy + bh // 2], outline=LINE, width=3)

def _zone(im, box, alpha=48):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    p0 = _px(box[0], box[1]); p1 = _px(box[2], box[3])
    ld.rounded_rectangle([p0[0], p0[1], p1[0], p1[1]], radius=14,
                         fill=(255, 138, 31, alpha), outline=(255, 138, 31, 110), width=2)
    im.paste(lay, (0, 0), lay)

def _arrow(d, a, b, color=ORANGE, width=5, head=18):
    import math
    p, q = _px(*a), _px(*b)
    d.line([p, q], fill=color, width=width)
    ang = math.atan2(q[1] - p[1], q[0] - p[0])
    for s in (+1, -1):
        d.polygon([q,
                   (q[0] - head * math.cos(ang - s * 0.42), q[1] - head * math.sin(ang - s * 0.42)),
                   (q[0] - head * math.cos(ang - s * 0.42) * 0.55, q[1] - head * math.sin(ang - s * 0.42) * 0.55)],
                  fill=color)

def _dot(d, xy, team, label=None):
    p = _px(*xy)
    r = 17
    if team == "atk":
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=ORANGE)
        ring = BG
    else:
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=(70, 78, 88))
        ring = BG
    d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], outline=ring, width=3)
    if label:
        d.text((p[0], p[1]), str(label), font=F(F_LAT, 20), fill=BG if team == "atk" else WHITE,
               anchor="mm", direction="ltr")

PRESETS = {
 "pressing_trap": {
   "title": "مصيدة الضغط",
   "zone": (0.58, 0.10, 0.95, 0.72),
   "dots": [("atk", 0.62, 0.30), ("atk", 0.60, 0.62), ("atk", 0.74, 0.46), ("def", 0.84, 0.46)],
   "arrows": [((0.62, 0.30), (0.80, 0.44)), ((0.60, 0.62), (0.80, 0.50)), ((0.74, 0.46), (0.82, 0.46))],
   "note": "الضغط بيقفل التمريرة، والكرة بتروح للخط",
 },
 "low_block": {
   "title": "الكتلة المنخفضة",
   "zone": (0.34, 0.14, 0.70, 0.86),
   "dots": [("def", 0.74, 0.22), ("def", 0.74, 0.40), ("def", 0.74, 0.60), ("def", 0.74, 0.78),
            ("def", 0.86, 0.18), ("def", 0.86, 0.38), ("def", 0.86, 0.62), ("def", 0.86, 0.82),
            ("atk", 0.46, 0.50)],
   "arrows": [((0.46, 0.50), (0.30, 0.34))],
   "note": "المساحة قدامهم مفتوحة، والتمريرة للخلف هي الحل الوحيد",
 },
 "transition": {
   "title": "التحول",
   "zone": (0.38, 0.28, 0.92, 0.72),
   "dots": [("atk", 0.44, 0.50), ("atk", 0.58, 0.26), ("atk", 0.58, 0.74), ("def", 0.66, 0.40), ("def", 0.78, 0.58)],
   "arrows": [((0.44, 0.50), (0.90, 0.34)), ((0.44, 0.50), (0.90, 0.68)), ((0.58, 0.26), (0.86, 0.22))],
   "note": "الكرة اتقطعت، وتلات لاعبين طالعين في نفس اللحظة",
 },
 "set_piece": {
   "title": "الكرة الثابتة",
   "zone": (0.845, 0.215, 0.985, 0.785),
   "dots": [("atk", 0.995, 0.02), ("atk", 0.900, 0.300), ("atk", 0.888, 0.430),
            ("atk", 0.900, 0.560), ("atk", 0.888, 0.690), ("atk", 0.952, 0.480),
            ("def", 0.928, 0.360), ("def", 0.932, 0.500), ("def", 0.928, 0.630),
            ("def", 0.972, 0.400), ("def", 0.968, 0.580)],
   "arrows": [((0.993, 0.028), (0.898, 0.505))],
   "note": "خمسة في المنطقة، والكورة بتيجي من الكورنر اللي جانبها",
 },
}

def diagram(kind, title=None, note=None, caption=None):
    """One of the four reusable tactical drawings, titled and labelled."""
    if kind not in PRESETS:
        raise SystemExit("unknown diagram %r; have %s" % (kind, sorted(PRESETS)))
    p = PRESETS[kind]
    im = base(caption)
    d = ImageDraw.Draw(im)
    _title(im, title or p["title"], 150, 50)
    _pitch(im, d)
    _zone(im, p["zone"])
    for a, b in p["arrows"]:
        _arrow(d, a, b)
    for team, x, y in p["dots"]:
        _dot(d, (x, y), team)
    if note or p.get("note"):
        ar(d, (W // 2, 940), note or p["note"], F(F_M, 34), WHITE)
    return im

def photo(path, caption=None, kicker=None, credit=None):
    """صورة من المكتبة، والشريط تحتها مش فوقها، وسطر الحقوق معاها."""
    im = base(None)
    src = Image.open(path).convert("RGB")
    area_h = H - CAP_RESERVE
    sw, sh = src.size
    scale = max(W / sw, area_h / sh)
    src = src.resize((int(sw * scale) + 1, int(sh * scale) + 1), Image.LANCZOS)
    left = (src.size[0] - W) // 2
    top = (src.size[1] - area_h) // 2
    im.paste(src.crop((left, top, left + W, top + area_h)), (0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle([0, 0, W, 7], fill=ORANGE)
    paste_mark(im, "16x9")
    if kicker:
        ar(d, (W - 70, 96), assets.western(kicker), F(F_B, 40), WHITE, anchor="ra")
    if credit:
        scrim = Image.new("RGBA", (W, 150), (0, 0, 0, 0))
        sd = ImageDraw.Draw(scrim)
        for i in range(150):                      # تدرّج خفيف تحت الصورة عشان سطر الحقوق يتقري
            sd.rectangle([0, i, W, i + 1], fill=(0, 0, 0, int(190 * (i / 149.0) ** 1.6)))
        im.paste(scrim, (0, area_h - 150), scrim)
        d = ImageDraw.Draw(im, "RGBA")
        credit_line(d, (W - 70, area_h - 26), assets.western(credit), 24, colour=WHITE)
    if caption:
        cap(im, caption)
    return im

CARDS = {"stat": stat, "photo": photo, "results": results, "versus": versus, "pattern": pattern,
         "fixtures": fixtures, "end": end, "diagram": diagram}
