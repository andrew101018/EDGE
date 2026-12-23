#!/usr/bin/env python3
"""Fixed test list for the Arabic/Latin text layer. Keep this list in the repo.

Every entry carries the drawing function it MUST go through, not just the
string, because the call is part of the case:

  - a clock is never a plain line call. «٥:٠٠ م» through draw_line comes out
    reordered, which is the whole reason draw_clock exists. If you add a clock
    here, give it draw_clock_line;
  - an Arabic line goes through draw_line with an Arabic face;
  - a line mixing scripts goes through draw_line as well, which splits it
    between words so each run gets a font that has its glyphs.

These are the cases that broke on an account or would have: a name split across
two lines, a font with no colon, a Latin club name inside an Arabic line, and
two number formats that a native reader reads right to left and so misreads even
when the card is drawn correctly.

Run:  python3 text_shape_tests.py [--out DIR]
Writes text_shape_sheet.png into --out (default: the current directory) and
exits non-zero on a failure.
"""
import argparse, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import text_shape as ts
from PIL import Image, ImageChops, ImageDraw, ImageFont

BOLD = "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"
REG = "/usr/share/fonts/truetype/noto/NotoSansArabic-SemiBold.ttf"
LAT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def clock_parts(s):
    """«٥:٠٠ م» -> ("٥", "٠٠")."""
    return s.split()[0].split(":")


def draw_arabic(d, W, y, s, size, fill, centre=True):
    return ts.draw_line(d, W, y, s, size, fill, BOLD, LAT, centre=centre, x_left=40)


def draw_soft_arabic(d, W, y, s, size, fill, centre=True):
    return ts.draw_line(d, W, y, s, size, fill, REG, LAT, centre=centre, x_left=40)


def draw_clock_line(d, W, y, s, size, fill, centre=True):
    """A clock goes through draw_clock, never through draw_line: the digits, the
    colon and the «م» are placed, not left to one shaped run."""
    hour, minute = clock_parts(s)
    return ts.draw_clock(d, W, y, size, fill, hour, minute, "م", BOLD,
                         side=None if centre else 40)


# label, string, the call it must go through, the Arabic face that draws it.
# punct= marks a string whose punctuation has to prove it drew; why= says what
# the case is for, in the words of whoever it broke on.
FIXED = [
    dict(label="player name", text="عبد الله السعيد", draw=draw_arabic, ar=BOLD),
    dict(label="player name", text="محمد فتح الله", draw=draw_arabic, ar=BOLD),
    dict(label="clock", text="٥:٠٠ م", draw=draw_clock_line, ar=BOLD, clock=True),
    dict(label="clock", text="١٢:٣٠ م", draw=draw_clock_line, ar=BOLD, clock=True),
    dict(label="clock", text="٩:٠٥ م", draw=draw_clock_line, ar=BOLD, clock=True),
    dict(label="lam-alef club", text="الاتحاد السكندري", draw=draw_arabic, ar=BOLD),
    dict(label="lam-alef club", text="الأهلي", draw=draw_arabic, ar=BOLD),
    dict(label="latin club in Arabic line", text="الأهلي ضد Pyramids FC",
         draw=draw_soft_arabic, ar=REG),
    dict(label="subtitle", text="الدوري المصري · ٢٤ ديسمبر بتوقيت القاهرة",
         draw=draw_soft_arabic, ar=REG),
    dict(label="header", text="مباريات الخميس", draw=draw_arabic, ar=BOLD),
    dict(label="minute mark", text="٦٤'", draw=draw_arabic, ar=BOLD, punct="'",
         why="a two-digit Arabic-Indic number with an apostrophe: read as 46 by "
             "three people on a card that was drawn correctly"),
    dict(label="score in words", text="تلاتة-اتنين", draw=draw_arabic, ar=BOLD,
         punct="-",
         why="a score written in words around a hyphen: read right to left at "
             "phone size, which is why it is a case and not a comment"),
]

BG = (11, 18, 32)
YEL, WHITE, GREY = (255, 212, 0), (255, 255, 255), (150, 165, 190)


def clock_parts(s):
    """«٥:٠٠ م» -> ("٥", "٠٠")."""
    return s.split()[0].split(":")


def ink(img):
    """Bounding box of the drawn ink, measured against the card background."""
    bg = Image.new("RGB", img.size, BG)
    diff = ImageChops.difference(img, bg).convert("L").point(lambda v: 255 if v > 8 else 0)
    return diff.getbbox()


def render_line(entry, size, centre=True, W=1080):
    img = Image.new("RGB", (W, int(size * 3)), BG)
    d = ImageDraw.Draw(img)
    entry["draw"](d, W, int(size * 0.6), entry["text"], size, WHITE, centre=centre)
    return img


def check(size=72):
    fails, notes = [], []
    if not ts.have_raqm():
        fails.append("Pillow has no libraqm: Arabic would be drawn unshaped")
        return fails, notes
    notes.append("raqm %s, Pillow %s" % (ts.require_raqm(), Image.__version__))

    for e in FIXED:
        label, txt = e["label"], e["text"]
        bad = (ts.missing_chars(txt, size, e["ar"]) if e.get("clock")
               else ts.missing_chars_mixed(txt, size, e["ar"], LAT))
        if bad:
            fails.append("%s %r: no glyph for %r in the font that draws it"
                         % (label, txt, "".join(bad)))

        img = render_line(e, size)
        box = ink(img)
        if box is None:
            fails.append("%s %r: drew nothing" % (label, txt))
            continue
        h = box[3] - box[1]
        # One line of text is at most ~1.6x the size tall. Anything taller has
        # been split, which is the «عبد الله السعيد» defect.
        if h > size * 1.6:
            fails.append("%s %r: ink is %dpx tall at %dpx type, so it wrapped"
                         % (label, txt, h, size))

        # A character no Arabic face here carries (an apostrophe, a middot) has
        # to prove it drew rather than leaving a box or vanishing.
        punct = e.get("punct")
        if punct:
            bare = dict(e, text=txt.replace(punct, ""))
            w_with, w_without = box[2] - box[0], ink(render_line(bare, size))
            if w_without is None or w_with <= w_without[2] - w_without[0]:
                fails.append("%s %r: %r added no width, so it did not draw"
                             % (label, txt, punct))
            else:
                notes.append("%s %r: %r adds %dpx" % (label, txt, punct,
                            w_with - (w_without[2] - w_without[0])))

    # The colon must be drawn, not dropped by a font that has none.
    with_colon = ink(render_line(dict(text="٥:٠٠", draw=draw_arabic, ar=BOLD), size))
    without = ink(render_line(dict(text="٥٠٠", draw=draw_arabic, ar=BOLD), size))
    if with_colon[2] - with_colon[0] <= without[2] - without[0]:
        fails.append("clock: «٥:٠٠» is no wider than «٥٠٠», so the colon was dropped")
    else:
        notes.append("colon adds %dpx at %dpx type"
                     % ((with_colon[2] - with_colon[0]) - (without[2] - without[0]), size))

    # The colon's position, read off the pixels at the card's real sizes and at 4x.
    for sz in (38, 63, 76, 63 * 4):
        f2, n2 = check_clock_glyph_order(sz)
        fails += f2
        notes += n2

    # A font with no colon must be caught rather than shipped.
    kufi = "/usr/share/fonts/truetype/noto/NotoKufiArabic-Black.ttf"
    if ":" not in ts.missing_chars("٥:٠٠ م", size, kufi):
        fails.append("glyph check: Kufi is reported as having a colon, so the "
                     "check is not looking at the right thing")
    else:
        notes.append("Kufi Black is correctly flagged for a missing colon")
    return fails, notes


# --- where each glyph actually landed -------------------------------------
# A look at the card is not a measurement: two people read the colon as sitting
# after both zeros on the same render. So the clock's glyph positions are read
# off the pixels and asserted, at the card's real sizes and at 4x.

def _ink_np(s, size, path=BOLD, W=1400):
    img = Image.new("L", (W, int(size * 2.2)), 0)
    d = ImageDraw.Draw(img)
    ts.draw_one(d, W, int(size * 0.4), s, size, 255, path)
    return np.array(img) > 40


def _components(mask):
    h, w = mask.shape
    seen = np.zeros_like(mask, bool)
    out = []
    for y in range(h):
        for x in range(w):
            if not mask[y, x] or seen[y, x]:
                continue
            stack, pts = [(y, x)], []
            seen[y, x] = True
            while stack:
                cy, cx = stack.pop()
                pts.append((cy, cx))
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            stack.append((ny, nx))
            ys = [p[0] for p in pts]
            xs = [p[1] for p in pts]
            out.append(dict(x0=min(xs), x1=max(xs), y0=min(ys), y1=max(ys), area=len(pts)))
    return out


def glyph_clusters(s, size):
    """Glyph-sized clusters, left to right. Two blobs stacked at the same x are
    one cluster: that is the colon, and its dots are the only marks in a clock
    that stack without touching."""
    cs = sorted(_components(_ink_np(s, size)), key=lambda c: c["x0"])
    groups = []
    for c in cs:
        for g in groups:
            if not (c["x1"] < g["x0"] - 2 or c["x0"] > g["x1"] + 2):
                g["parts"].append(c)
                g["x0"], g["x1"] = min(g["x0"], c["x0"]), max(g["x1"], c["x1"])
                g["y0"], g["y1"] = min(g["y0"], c["y0"]), max(g["y1"], c["y1"])
                break
        else:
            groups.append(dict(x0=c["x0"], x1=c["x1"], y0=c["y0"], y1=c["y1"], parts=[c]))
    groups.sort(key=lambda g: g["x0"])
    return groups


def colon_cluster(groups):
    for g in groups:
        if len(g["parts"]) < 2:
            continue
        ys = sorted((p["y0"], p["y1"]) for p in g["parts"])
        if all(ys[i][1] < ys[i + 1][0] for i in range(len(ys) - 1)):
            return g
    return None


def check_clock_glyph_order(size, strings=("٥:٠٠ م", "١٢:٣٠ م", "٩:٠٥ م")):
    """Two things about the kickoff, read off the pixels:

    - the colon sits strictly between the first and the last digit;
    - the gap from the hour to the colon equals the gap from the colon to the
      minutes, within 5% of the type size (antialiasing moves a thin ink edge
      by a pixel or two; the imbalance this guards against was 30%). The Arabic colon's ink sits at the
      left of its advance box, so a single shaped run hugs the hour: 107 px
      against 166 px at 4x, which is what three people read as a colon in the
      wrong place. Centring it is only half the job; asserting it is the half
      that survives the next font swap.

    «م» is the leftmost cluster (written last, so furthest left in an RTL
    line); every other cluster in these strings is a digit."""
    fails, notes = [], []
    tol = max(2.0, size * 0.05)
    for s in strings:
        groups = glyph_clusters(s, size)
        colon = colon_cluster(groups)
        if colon is None:
            fails.append("%r at %dpx: no colon found at all" % (s, size))
            continue
        suffix = groups[0]
        digits = [g for g in groups if g is not colon and g is not suffix]
        if len(digits) < 2:
            fails.append("%r at %dpx: fewer than two digit clusters" % (s, size))
            continue
        sc = (suffix["x0"] + suffix["x1"]) / 2
        cx = (colon["x0"] + colon["x1"]) / 2
        lo = min((g["x0"] + g["x1"]) / 2 for g in digits)
        hi = max((g["x0"] + g["x1"]) / 2 for g in digits)
        if sc >= lo:
            fails.append("%r at %dpx: «م» at %.1f is not left of the digits (first %.1f)"
                         % (s, size, sc, lo))
            continue
        left = [g for g in digits if (g["x0"] + g["x1"]) / 2 < cx]
        right = [g for g in digits if (g["x0"] + g["x1"]) / 2 > cx]
        if not (lo < cx < hi) or not left or not right:
            fails.append("%r at %dpx: the colon is not between the digits "
                         "(first %.1f, colon %.1f, last %.1f)" % (s, size, lo, cx, hi))
            continue
        gl = colon["x0"] - max(g["x1"] for g in left)
        gr = min(g["x0"] for g in right) - colon["x1"]
        row = ("%r at %dpx: «م» %.1f | first digit %.1f | colon %.1f | last digit %.1f"
               " | gap %d/%d" % (s, size, sc, lo, cx, hi, gl, gr))
        if abs(gl - gr) > tol:
            fails.append(row + "  -> the colon is not centred (tolerance %.1f)" % tol)
        else:
            notes.append(row)
    return fails, notes


def _wrap(d, text, font, max_w):
    """Greedy word wrap, so an annotation is shown whole instead of clipped."""
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if not cur or d.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def sheet(path, size=72):
    """The list, drawn. The canvas is sized to the widest line and the reasons
    are wrapped, because a reference sheet that crops its own evidence, or its
    own annotations, is worse than none."""
    lab = ImageFont.truetype(LAT, 24)
    why_f = ImageFont.truetype(LAT, 18)
    widest = 0
    for e in FIXED:
        widest = max(widest, int(ts.line_width(e["text"], size, e["ar"], LAT)) + 160)
    W = max(1080, widest)
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))

    blocks = []
    for e in FIXED:
        why = _wrap(probe, e["why"], why_f, W - 80) if e.get("why") else []
        blocks.append((e, why))

    line_h = int(size * 1.9) + 46
    height = 90 + sum(line_h + 22 * max(0, len(why) - 1) for _, why in blocks)
    img = Image.new("RGB", (W, height), BG)
    d = ImageDraw.Draw(img)
    d.text((40, 30), "EDGE text shaping: fixed list", font=ImageFont.truetype(LAT, 34),
           fill=YEL)
    y = 90
    for e, why in blocks:
        d.text((40, y), e["label"], font=lab, fill=GREY)
        for i, ln in enumerate(why):
            d.text((40, y + 26 + i * 22), ln, font=why_f, fill=GREY)
        e["draw"](d, W, y + 26 + 22 * max(0, len(why) - 1), e["text"], size,
                  YEL if e.get("clock") else WHITE)
        y += line_h + 22 * max(0, len(why) - 1)
    img.save(path, "PNG")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    fails, notes = check()
    p = sheet(os.path.join(a.out, "text_shape_sheet.png"))
    for n in notes:
        print("note:", n)
    for f in fails:
        print("FAIL:", f)
    print("sheet:", p)
    if fails:
        print("%d failure(s)" % len(fails))
        return 1
    print("all %d strings pass" % len(FIXED))
    return 0


if __name__ == "__main__":
    sys.exit(main())
