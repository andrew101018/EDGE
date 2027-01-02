#!/usr/bin/env python3
"""EDGE daily film renderer, 1920x1080, black + brand orange #ff8a1f.

Recovered from the shipped film QL1McPfxhZg (21 Dec 2026) so every episode looks like
the one that went out. Seven card types, one caption bar, one bug.
"""
import os
import re
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1920, 1080
BG      = (5, 6, 8)
PANEL   = (11, 12, 15)

# The voice script is fully vocalised; the card is read, not recited. Tashkeel on screen slows a
# viewer down, so every card draws the bare line and the episode keeps the vocalised one for the engine.
_TASHKEEL = dict.fromkeys([c for c in range(0x0610, 0x061B)] + [c for c in range(0x064B, 0x0660)]
                          + [0x0670] + [c for c in range(0x06D6, 0x06EE)])


_BOXES = []

# Box-to-box clearance a pair of caption lines has to keep. Line height is 1.50 of the type size for
# this reason (1.34 touched on 28 December); this is the number the check enforces on the drawn boxes.
CAPTION_MIN_GAP = 1.0


def _box(name, bb, container=None):
    """Record one drawn element's bounding box. `container` names the element it may sit inside, and
    that is the only intersection the check forgives: a caption line inside its band, a credit inside
    a photograph. Everything else must be disjoint."""
    _BOXES.append((name, (float(bb[0]), float(bb[1]), float(bb[2]), float(bb[3])), container))


def check_layout(where=""):
    bad = []
    tight = []
    for i in range(len(_BOXES)):
        for j in range(i + 1, len(_BOXES)):
            n1, b1, c1 = _BOXES[i]
            n2, b2, c2 = _BOXES[j]
            if c1 == n2 or c2 == n1:
                continue
            if c1 is not None and c1 == c2:
                # Siblings may share a container, but two caption lines in the same band may not touch.
                # On 28 December four frames were approved by eye and every one of them was a caption
                # that happened to draw on one line; the band drew two lines on every beat and two of
                # those overlapped by 3 px with five more touching. A single-line frame cannot show it,
                # so the pair is measured box to box here and the gap is what has to hold.
                if n1.startswith("caption") and n2.startswith("caption"):
                    gap = b2[1] - b1[3] if b2[1] >= b1[1] else b1[1] - b2[3]
                    if gap < CAPTION_MIN_GAP:
                        tight.append((n1, b1, n2, b2, gap))
                continue
            if b1[2] <= b2[0] or b2[2] <= b1[0] or b1[3] <= b2[1] or b2[3] <= b1[1]:
                continue
            bad.append((n1, b1, n2, b2))
    # A box that names a container has to sit inside it. The band is the one that shipped broken:
    # a caption line can be inside the frame and still sit on the band's edge or above it, which is
    # what a viewer saw on 28 December while every frame-level check passed.
    inside = {n: b for (n, b, c) in _BOXES if c is None}
    out = []
    for (n, b, c) in _BOXES:
        if c is None or c not in inside:
            continue
        cb = inside[c]
        if b[0] < cb[0] - 0.5 or b[1] < cb[1] - 0.5 or b[2] > cb[2] + 0.5 or b[3] > cb[3] + 0.5:
            out.append((n, b, c, cb))
    if bad or tight or out:
        lines = ["%s %s intersects %s %s" % (a, tuple(round(v) for v in b), c, tuple(round(v) for v in d))
                 for a, b, c, d in bad]
        lines += ["%s %s touches %s %s (gap %.1f px, floor %.1f)"
                  % (a, tuple(round(v) for v in b), c, tuple(round(v) for v in d), g, CAPTION_MIN_GAP)
                  for a, b, c, d, g in tight]
        lines += ["%s %s is not inside its %s %s"
                  % (n, tuple(round(v) for v in b), c, tuple(round(v) for v in cb)) for n, b, c, cb in out]
        raise SystemExit("layout failure on %s:\n  %s" % (where or "card", "\n  ".join(lines)))


def bare(text):
    return str(text).translate(_TASHKEEL)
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

# What the renderer actually did to the last photograph, so the build can record a decision instead of
# typing one in. The UCL build fell back to `wide` in silence twice; nothing in the marks could show it
# because the field was written as a constant. This dict is the measurement the build reads.
_CROP = None
CROP_UPSCALE_LIMIT = 2.0     # a photograph blown up past this to cover the frame has no subject left


def photo_bg(im, path, blur=1.2, scrim=200):
    """A real photograph, cover-cropped, blurred a touch, with a scrim so the type still reads."""
    global _CROP
    if not os.path.exists(path):
        raise SystemExit("photo file missing: %s" % path)
    ph = Image.open(path).convert("RGB")
    pw, phh = ph.size
    s_ = max(W / pw, H / phh)
    _CROP = {"mode": "cover" if s_ <= CROP_UPSCALE_LIMIT else "fit",
             "photo": [pw, phh], "frame": [W, H], "upscale": round(s_, 3),
             "defaulted": s_ > CROP_UPSCALE_LIMIT}
    ph = ph.resize((int(ph.width * s_ + 0.5), int(ph.height * s_ + 0.5)), Image.LANCZOS)
    x = (ph.width - W) // 2
    y = (ph.height - H) // 2
    ph = ph.crop((x, y, x + W, y + H))
    if blur:
        ph = ph.filter(ImageFilter.GaussianBlur(blur))
    im.paste(ph, (0, 0))
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    for i in range(H):
        a = int(scrim * (1 - i / H) ** 0.6 + 60)
        ld.rectangle([0, i, W, i + 1], fill=(5, 6, 8, min(225, a)))
    return Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")


_BAR = {"idx": None, "total": None, "label": None}


def set_bar(idx, total, label=None):
    """The fixed frame's top bar: the same strip, the same place, on every card of the film.

    One layout across every card is what makes a series recognisable from a distance and what lets a
    viewer follow a fast cut without losing the thread. Only the card's interior changes.
    """
    _BAR["idx"], _BAR["total"], _BAR["label"] = idx, total, label


def _topbar(im):
    if not _BAR["idx"]:
        return
    d = ImageDraw.Draw(im)
    f = F(F_LAT, 30)
    txt = "%d/%d" % (_BAR["idx"], _BAR["total"])
    x = W - 70
    d.text((x, 70), txt, font=f, fill=DIM, anchor="rm")
    _box("bar_count", d.textbbox((x, 70), txt, font=f, anchor="rm"))
    if _BAR["label"]:
        # Western digits on every card surface, the bar included: one numeral system across the film,
        # the title and the social copy. Arabic-Indic digits here are a build failure, not a style choice.
        bad = re.findall(r"[\u0660-\u0669\u06f0-\u06f9]", _BAR["label"])
        if bad:
            raise SystemExit("bar label carries Arabic-Indic digits %r - every card surface is Western" % bad)
        ar(d, (x - 120, 70), _BAR["label"], F(F_M, 26), DIM, anchor="rm")
        _box("bar_label", d.textbbox((x - 120, 70), _BAR["label"], font=F(F_M, 26), anchor="rm",
                                     direction="rtl", language="ar"))
    d.line([96, 108, W - 96, 108], fill=LINE, width=2)
    _box("bar_rule", (96, 106, W - 96, 110))


def base(caption=None, photo=None, credit=None, licence=None):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for i in range(0, H, 6):
        a = 1 - abs(i - H * 0.45) / (H * 0.9)
        if a > 0:
            d.rectangle([0, i, W, i + 6], fill=(int(5 + 3 * a), int(6 + 3 * a), int(8 + 4 * a)))
    if photo:
        # the licence decides, on every card and not only on the opening one: CC BY must carry a credit,
        # CC0 and PD must carry none, share-alike is out, and an unrecorded licence is not cleared.
        _guard_credit(photo, licence, credit)
        im = photo_bg(im, photo)
        d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 7], fill=ORANGE)
    # the mark is conditional on what is behind it: a dark ground gets the letters and the dot with no
    # plate, a photograph gets the plate. Every card in this film is a dark ground, so there is no plate.
    d.text((96, 70), "EDGE", font=F(F_LAT, 34), fill=WHITE, anchor="lm")
    d.ellipse([200, 62, 224, 86], fill=ORANGE)
    _BOXES.clear()
    _box("mark", (70, 52, 224, 92))
    _topbar(im)
    if caption:
        cap(im, caption)
        if credit:
            cy = _LAST_BAND - 26
            f_cr = F(F_LAT, 24)
            bb = d.textbbox((70, cy), str(credit), font=f_cr, anchor="lm")
            # over a photograph the ground under the credit is whatever the picture happens to be, so
            # it gets a plate: a credit nobody can read is the appearance of attribution, not the thing
            d.rounded_rectangle([bb[0] - 14, bb[1] - 7, bb[2] + 14, bb[3] + 7], radius=6,
                                fill=(8, 9, 11))
            d.text((70, cy), str(credit), font=f_cr, fill=(214, 216, 220), anchor="lm")
            _box("credit", d.textbbox((70, cy), str(credit), font=f_cr, anchor="lm"), container="photo")
    elif credit:
        d.text((70, H - 60), str(credit), font=F(F_LAT, 22), fill=GREY, anchor="lm")
        _box("credit", d.textbbox((70, H - 60), str(credit), font=F(F_LAT, 22), anchor="lm"), container="photo")
    return im


_LAST_BAND = None


def cap(im, text):
    """Wrap to at most three lines at the largest size that fits, and never shrink to one tiny line.

    The caption carries the words the voice says, so it is never shortened to fit. What it may do is
    take two or three lines: a 273-character line squeezed onto one at 22 px is technically inside the
    bar and unreadable on a phone, which is the device most of this audience is holding.
    """
    text = bare(text)
    d = ImageDraw.Draw(im)
    avail = W - 340

    def wrap(size):
        f = F(F_CAP, size)
        cur, out = "", []
        for w in text.split():
            t = (cur + " " + w).strip()
            if not cur or d.textlength(t, font=f, direction="rtl") <= avail:
                cur = t
            else:
                out.append(cur); cur = w
        if cur:
            out.append(cur)
        return f, out

    size, lines = 26, None
    for s_ in (34, 32, 30, 28, 26):
        f, out = wrap(s_)
        if len(out) <= 3:
            size, lines = s_, out
            break
    if lines is None:
        f, lines = wrap(26)
        size = 26
    f = F(F_CAP, size)
    n = len(lines)
    lh = int(size * 1.50)   # box-to-box clearance, not just optical: the guard compares boxes
    h = max(56, lh * n + 20)
    y1 = H - 40
    y0 = y1 - h
    d.rounded_rectangle([120, y0, W - 120, y1], radius=10, fill=PANEL)
    # The accent sits on the leading edge of the text, and this text is Arabic: it starts on the
    # right. The wide cut drew it on the left while the vertical cut drew it on the right, so the
    # film and the short had their captions marked at opposite ends. One side, both renderers.
    d.rectangle([W - 130, y0, W - 120, y1], fill=ORANGE)
    cy = (y0 + y1) // 2
    boxes = []
    if n == 1:
        ar(d, (W // 2, cy + 1), lines[0], f, WHITE)
        boxes.append(d.textbbox((W // 2, cy + 1), lines[0], font=f, anchor="mm", direction="rtl", language="ar"))
    else:
        top = cy - (n - 1) * lh // 2
        for i, ln in enumerate(lines):
            ar(d, (W // 2, top + i * lh), ln, f, WHITE)
            boxes.append(d.textbbox((W // 2, top + i * lh), ln, font=f, anchor="mm", direction="rtl", language="ar"))
    # The guard, not the eye. Every card carries a push-in that crops the outer three per cent on each
    # side, so a band anchored at the frame edge loses its last line to the crop while the drawing code
    # is certain it fits. Measured here, on the rendered box, and it stops the build.
    global _LAST_BAND
    _LAST_BAND = y0
    _box("band", (120, y0, W - 120, y1))
    for i, bb in enumerate(boxes):
        _box("caption%d" % (i + 1), bb, container="band")
    for i, bb in enumerate(boxes):
        if bb[1] < 300 or bb[3] > H - 34 or bb[0] < 132 or bb[2] > W - 132:
            raise SystemExit("caption line %d of %d leaves the safe area: bbox %s" % (i + 1, n, bb))


def _title(im, text, y=196, size=54, color=ORANGE):
    d = ImageDraw.Draw(im)
    ar(d, (W // 2, y), text, F(F_B, size), color)
    _box("title", d.textbbox((W // 2, y), text, font=F(F_B, size), anchor="mm", direction="rtl", language="ar"))

def stat(number, label, context, caption=None, scale=1.0, title_alpha=1.0, photo=None, credit=None, licence=None):
    """scale/title_alpha exist for the entrance on the first beat: the number grows in, the title
    fades up. A still opening is the one second a phone viewer sees before deciding."""
    im = base(caption, photo=photo, credit=credit, licence=licence)
    if title_alpha >= 1.0:
        _title(im, label, 200, 50)
    else:
        d0 = ImageDraw.Draw(im)
        mix = tuple(int(BG[i] + (ORANGE[i] - BG[i]) * max(0.0, min(1.0, title_alpha))) for i in range(3))
        ar(d0, (W // 2, 200), label, F(F_B, 50), mix)
    d = ImageDraw.Draw(im)
    # a scoreline or a decimal in the big number: Kufi has no '-' and no '.', and the frame showed
    # a notdef box where the punctuation should be. numstr already routes those to a Latin face.
    numstr(d, (W // 2, 400), str(number), max(20, int(250 * scale)), WHITE)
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


def results(rows, title="النتايج", subtitle=None, caption=None, photo=None, credit=None, licence=None):
    """rows: [(competition, home, home_score, away_score, away)] read right to left."""
    im = base(caption, photo=photo, credit=credit, licence=licence)
    d = ImageDraw.Draw(im)
    ar(d, (W - 130, 150), title, F(F_B, 50), ORANGE, anchor="rm")
    if subtitle:
        ar(d, (130, 150), subtitle, F(F_M, 32), GREY, anchor="lm")
    step = min(104, int(620 / max(len(rows), 1)))
    # centred: the old start at 258 stacked the card in the top third and left sixty per cent black
    y = 620 - (step * len(rows)) // 2
    for comp, home, sh, sa, away in rows:
        d.line([180, y - 46, W - 180, y - 46], fill=LINE, width=2)
        ar(d, (W - 150, y), comp, F(F_R, 28), DIM, anchor="rm")
        score_row(d, y, home, sh, away, sa, W - 430, W - 920, fit(home, F_SB, 44, 240), 44)
        y += step
    d.line([180, y - 46, W - 180, y - 46], fill=LINE, width=2)
    return im

def versus(teamA, teamB, rows, title, caption=None, note=None, photo=None, credit=None, licence=None):
    """teamA on the right in orange, teamB on the left in grey. rows: [(label, a, b)]."""
    im = base(caption, photo=photo, credit=credit, licence=licence)
    _title(im, title, 176, 52)
    d = ImageDraw.Draw(im)
    ar(d, (W - 430, 300), teamA, F(F_XB, 60), ORANGE, anchor="rm")
    ar(d, (430, 300), teamB, F(F_XB, 60), GREY, anchor="lm")
    y = 420
    for label, va, vb in rows:
        numstr(d, (W - 490, y), str(va), 62, WHITE, anchor="rm")
        ar(d, (W // 2, y), label, F(F_M, 34), GREY)
        numstr(d, (490, y), str(vb), 62, WHITE, anchor="lm")
        y += 118
        d.line([180, y - 58, W - 180, y - 58], fill=LINE, width=2)
    if note:
        ar(d, (W // 2, y + 40), note, F(F_M, 36), ORANGE)
    return im

def pattern(title, lines=(), caption=None, photo=None, credit=None, licence=None):
    im = base(caption, photo=photo, credit=credit, licence=licence)
    _title(im, title, 200, 52)
    d = ImageDraw.Draw(im)
    y = 400 if len(lines) <= 2 else 340
    for i, ln in enumerate(lines):
        ar(d, (W // 2, y), ln, F(F_SB, 54), WHITE)
        _box("body%d" % (i + 1), d.textbbox((W // 2, y), ln, font=F(F_SB, 54), anchor="mm",
                                           direction="rtl", language="ar"))
        y += 110
    return im

def fixtures(title, rows, caption=None, photo=None, credit=None, licence=None):
    """rows: [(cairo_time, home, away)] — home sits on the right."""
    im = base(caption, photo=photo, credit=credit, licence=licence)
    _title(im, title, 176, 52)
    d = ImageDraw.Draw(im)
    step = min(98, int(560 / max(len(rows), 1)))
    y = 600 - (step * len(rows)) // 2
    fh = F(F_SB, 42)
    ft = F(F_LAT, 34)
    for t, home, away in rows:
        # measured and centred: home on the right, away to its left, the kick-off immediately left of
        # the away name. A time at one edge and names at the other is a row the eye cannot pair up.
        wh = d.textlength(home, font=fh, direction="rtl")
        wa = d.textlength(away, font=fh, direction="rtl")
        wt = d.textlength(t, font=ft, direction="ltr")
        gap = 44
        total = wh + wa + wt + gap * 2
        x = W / 2 + total / 2
        ar(d, (x, y), home, fh, WHITE, anchor="rm")
        x -= wh + gap
        ar(d, (x, y), away, fh, WHITE, anchor="rm")
        x -= wa + gap
        d.text((x, y), t, font=ft, fill=DIM, anchor="rm", direction="ltr")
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

def end(line="تابع EDGE", channels=("t.me/edgefootballplatform", "instagram.com/edge_footballl"), caption=None, photo=None, credit=None, licence=None):
    im = base(caption, photo=photo, credit=credit, licence=licence)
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

def diagram(kind, title=None, note=None, caption=None, photo=None, credit=None, licence=None):
    """One of the four reusable tactical drawings, titled and labelled."""
    if kind not in PRESETS:
        raise SystemExit("unknown diagram %r; have %s" % (kind, sorted(PRESETS)))
    p = PRESETS[kind]
    im = base(caption, photo=photo, credit=credit, licence=licence)
    d = ImageDraw.Draw(im)
    ttl = p["title"] if title is None else title
    if ttl:
        _title(im, ttl, 150, 50)
    _pitch(im, d)
    _box("pitch", PITCH)
    _zone(im, p["zone"])
    for a, b in p["arrows"]:
        _arrow(d, a, b)
    for team, x, y in p["dots"]:
        _dot(d, (x, y), team)
    note_text = p.get("note") if note is None else note
    if note_text:
        # the note goes where it cannot touch the drawing: above the pitch when the band has pushed it
        # down onto the pitch's bottom line, below it when there is room. Never on top of either.
        ny = (_LAST_BAND - 60) if _LAST_BAND else 940
        if PITCH[1] - 40 <= ny <= PITCH[3] + 40:
            ny = PITCH[1] - 36
        ar(d, (W // 2, ny), note_text, F(F_M, 34), WHITE)
        _box("note", d.textbbox((W // 2, ny), note_text, font=F(F_M, 34), anchor="mm",
                                direction="rtl", language="ar"))
    return im


def opening(question, sub=None, photo=None, credit=None, caption=None, licence=None):
    """The first frame: the question the day asks, written over a real photograph.

    A number on a dark card is what a viewer sees before deciding whether to stay. This puts a person,
    a ground or a crowd there instead, and the question over it.
    """
    if photo:
        _guard_credit(photo, licence, credit)
    im = base(caption, photo=photo, credit=credit, licence=licence)
    d = ImageDraw.Draw(im)
    f = F(F_XB, 96)
    lines, cur = [], ""
    for w in str(question).split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f, direction="rtl") <= W - 260 or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    top = 470 - (len(lines) - 1) * 60
    for i, ln in enumerate(lines):
        ar(d, (W // 2, top + i * 120), ln, f, WHITE)
    y = top + (len(lines) - 1) * 120 + 90
    d.rectangle([W // 2 - 110, y, W // 2 + 110, y + 7], fill=ORANGE)
    if sub:
        ar(d, (W // 2, y + 80), sub, F(F_M, 54), WHITE)
    return im


def guard_credit(path, licence, credit):
    """The one licence rule. Imported by the vertical cut and, when it has a licence field, the card.

    A copy of this function lost a clause inside a week (vertical.py's copy dropped "PD, CC0 or CC BY
    only" from its refusal message): two copies of a rule are two rules, and the weaker one is the one
    that runs where nobody is looking.
    """
    return _guard_credit(path, licence, credit)


def _guard_credit(path, licence, credit):
    """A photograph's licence decides whether the card carries a credit, in both directions.

    CC BY requires attribution on the work, so a CC BY photograph with no credit is a breach and the
    build stops. CC0 and public domain require nothing, and Andrew's standing rule is that nothing is
    written on an image for those: the credit belongs in the description. A photograph with no licence
    recorded is not cleared, whatever it looks like.
    """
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
        raise SystemExit("photo %s: licence %r is not one this film may use (PD, CC0 or CC BY only)" % (path, licence))


def photo(path, licence=None, label=None, credit=None, caption=None):
    """A photograph carrying a beat on its own, with the credit drawn from the card's own field.

    The card exists so a photograph can sit anywhere in a film and not only at the open. The rule is
    that no more than three consecutive cards go without a photograph, and a film whose only
    photograph is its opening breaks that rule by construction however good the opening is.
    `credit` is a field on the card rather than something added by hand per film, so a CC BY
    photograph cannot ship without its attribution by accident.
    """
    _guard_credit(path, licence, credit)
    # the licence has to reach base() too: base runs the same guard, and a card that checked the
    # licence here and then handed base() nothing was refused as unlicensed one line later.
    im = base(caption, photo=path, credit=credit, licence=licence)
    if label:
        d = ImageDraw.Draw(im)
        ar(d, (W - 90, 190), label, F(F_B, 46), WHITE, anchor="rm")
    return im


CARDS = {"opening": opening, "photo": photo, "stat": stat, "results": results, "versus": versus, "pattern": pattern,
         "fixtures": fixtures, "end": end, "diagram": diagram}
