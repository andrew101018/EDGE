#!/usr/bin/env python3
"""Whole-line text shaping for the EDGE card renderers (Arabic + Latin).

The rule: a line is shaped and reordered as ONE string by libraqm, then drawn.
Nothing is drawn word by word and nothing is wrapped, so a name can never be
split across two lines -- the «عبد الله السعيد» defect, where one player read
as two on a lineup card.

Pillow only shapes Arabic when it was built against libraqm. Without it the
fonts fall back to per-glyph drawing: letters unjoined, the colon gone, a
number reordered. So every renderer calls require_raqm() before it draws and
fails loudly rather than put broken Arabic on an account.

Verified on Pillow 12.3.0 / raqm 0.10.5 / fribidi 1.0.8 / harfbuzz 14.2.1.
"""
from PIL import Image, ImageFont, features

AR0, AR1 = "\u0600", "\u06ff"


class CardTextError(Exception):
    """A line that cannot be drawn correctly. Refuse the card, do not guess."""


def have_raqm():
    try:
        return bool(features.check("raqm"))
    except Exception:
        return False


def require_raqm():
    if not have_raqm():
        raise CardTextError(
            "Pillow here has no libraqm, so Arabic cannot be shaped. Install a "
            "Pillow built against libraqm before drawing a card; do not fall "
            "back to per-glyph drawing.")
    return features.version("raqm")


def font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


def has_arabic(s):
    return any(AR0 <= ch <= AR1 for ch in s)


def dir_kw(s):
    """RTL for a line that is Arabic at heart, so fribidi resolves the whole
    line right-to-left instead of inferring a direction from the first
    character (a leading Arabic-Indic digit infers nothing useful)."""
    return {"direction": "rtl", "language": "ar"} if has_arabic(s) else {}


def measure(f, s):
    try:
        return int(round(f.getlength(s, **dir_kw(s))))
    except Exception:
        return int(round(f.getlength(s)))


def draw_text(d, xy, s, f, fill, anchor="ls"):
    d.text(xy, s, font=f, fill=fill, anchor=anchor, **dir_kw(s))


def script_runs(s):
    """Maximal same-script runs, in logical order.

    Runs break at a script change or between a word and surrounding
    punctuation, never inside a word, so shaping inside a word is never cut.
    This exists only because one font cannot carry both scripts: Noto Sans
    Arabic has no Latin letters and DejaVu has no Arabic shaping."""
    out = []
    last = True
    for ch in s:
        if ch.isspace():
            ar = last                      # a space belongs to the run it follows
        else:
            ar = has_arabic(ch)
            last = ar
        if out and out[-1][1] == ar:
            out[-1][0].append(ch)
        else:
            out.append([[ch], ar])
    return [("".join(chars), ar) for chars, ar in out]


def _mask(f, ch):
    m = f.getmask(ch)
    try:
        return (m.size, bytes(m))
    except Exception:
        return (m.size, Image.Image()._new(m).tobytes())


def missing_chars(s, size, path):
    """Characters this one font cannot draw."""
    f = font(path, size)
    ref = _mask(f, "\ue000")
    return [ch for ch in dict.fromkeys(s)
            if not ch.isspace() and _mask(f, ch) == ref]


def missing_chars_mixed(s, size, ar_path, lat_path):
    """Characters the chosen font cannot draw. Pillow draws the same .notdef
    box for every missing character, so each one is compared against a
    private-use character, which no font here has."""
    bad = []
    for txt, ar in script_runs(s):
        bad += missing_chars(txt, size, ar_path if ar else lat_path)
    return bad


def runs_of(s, size, ar_path, lat_path):
    out = []
    for txt, ar in script_runs(s):
        f = font(ar_path if ar else lat_path, size)
        out.append((txt, f, measure(f, txt)))
    return out


def line_width(s, size, ar_path, lat_path):
    return sum(w for _, _, w in runs_of(s, size, ar_path, lat_path))


def draw_line(d, W, y, s, size, fill, ar_path, lat_path, centre=True, x_left=0):
    """Draw one logical line. Runs are placed in visual order: for a line whose
    base direction is RTL the first logical run lands rightmost, so a reader
    starting on the right reads the line in the order it was written."""
    runs = runs_of(s, size, ar_path, lat_path)
    total = sum(w for _, _, w in runs)
    x = (W - total) // 2 if centre else x_left
    asc = max(f.getmetrics()[0] for _, f, _ in runs)
    for txt, f, w in (list(reversed(runs)) if has_arabic(s) else runs):
        draw_text(d, (x, y + asc), txt, f, fill)
        x += w
    return total


def draw_one(d, W, y, s, size, fill, path, centre=True):
    """One string, one font, one shaped run, one bidi pass.

    Used where the whole line must be resolved together: a clock is digits, a
    colon and «م», and splitting it into runs is what reordered the colon.
    The font must carry every glyph; missing_chars() checks that first."""
    f = font(path, size)
    w = measure(f, s)
    x = (W - w) // 2 if centre else 0
    draw_text(d, (x, y + f.getmetrics()[0]), s, f, fill)
    return w


def draw_clock(d, W, y, size, fill, hour, minute, suffix, path, side=None):
    """The kickoff: hour, colon, minutes, and «م» to their left.

    The number is placed explicitly, left to right, rather than left to raqm,
    for one reason: the Arabic colon's ink sits at the left of its advance box,
    so in a single run it hugs the hour and leaves a wide gap before the
    minutes (107 px against 166 px at 4x the card size). At 38 px that gap read
    as a colon in the wrong place to three people on the same evening. Placing
    it makes the two gaps equal by construction.

    The digit runs are drawn with direction="ltr" so a two-digit hour cannot
    reverse, and «م» is drawn as its own run to their left, where it belongs in
    an RTL sentence. Returns (colon_x_centre, left_gap, right_gap) for callers
    that want to assert on it."""
    f = font(path, size)
    side = max(2, int(round(size * 0.07))) if side is None else side
    suffix_gap = max(4, int(round(size * 0.18)))
    base = y + f.getmetrics()[0]

    def box(txt):
        return d.textbbox((0, base), txt, font=f, anchor="ls", direction="ltr")

    hb, cb, mb = box(hour), box(":"), box(minute)
    sb = d.textbbox((0, base), suffix, font=f, anchor="ls", direction="rtl")
    hw, cw, mw, sw = hb[2] - hb[0], cb[2] - cb[0], mb[2] - mb[0], sb[2] - sb[0]
    gap = cw + 2 * side                       # room the colon needs, both sides
    total = sw + suffix_gap + hw + gap + mw
    x = (W - total) // 2
    # Left to right: «م», the hour, the colon, the minutes. «م» is leftmost
    # because it follows the time in the sentence and the line runs RTL.
    d.text((x - sb[0], base), suffix, font=f, fill=fill, anchor="ls", direction="rtl")
    hour_ink_left = x + sw + suffix_gap
    d.text((hour_ink_left - hb[0], base), hour, font=f, fill=fill, anchor="ls",
           direction="ltr")
    colon_ink_left = hour_ink_left + hw + side
    d.text((colon_ink_left - cb[0], base), ":", font=f, fill=fill, anchor="ls",
           direction="ltr")
    minute_ink_left = colon_ink_left + cw + side
    d.text((minute_ink_left - mb[0], base), minute, font=f, fill=fill, anchor="ls",
           direction="ltr")
    left_gap = colon_ink_left - (hour_ink_left + hw)
    right_gap = minute_ink_left - (colon_ink_left + cw)
    return colon_ink_left + cw / 2, left_gap, right_gap
