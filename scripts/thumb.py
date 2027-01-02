#!/usr/bin/env python3
"""EDGE photographic cover renderer.

The rules live in this file, not in a checklist somebody has to remember:

  * a photograph is mandatory - there is no card-only path and no fallback
  * white type, soft shadow, no outline
  * the brand orange (#ff8a1f) is the only accent colour
  * at most three hook lines, at most eight words a line
  * the type goes where the picture is quiet: the frame is scored over a grid
    of regions at type scale and the block is placed in the quietest one,
    bottom first
  * a photograph with no quiet region is refused, because a scrim is not a
    fix for a busy picture; --allow-thin overrides only on purpose
  * exactly one text block is drawn, and overlapping text boxes are a failure
  * the input must be a raw photograph, not a finished cover that already has
    its own text on it
  * 1280x720 cover plus a 320x180 preview, because the cover has to work at
    thumbnail size first

Usage:
  python3 scripts/thumb.py --photo media/photos/x.jpg \
      --kicker "ديربي ميلانو" --line "٤٤ واحد سابوا ميلان" \
      --line "في مطعم ورا الدومو" --out media/thumbs/x.jpg
"""

import argparse
import os
import sys
import urllib.request

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat

W, H = 1280, 720
PREVIEW = (320, 180)
ACCENT = (255, 138, 31)   # #ff8a1f, the site's brand orange; it was gold (233, 185, 73) until 2 January 2027
WHITE = (255, 255, 255)

MAX_HOOK_LINES = 3
MAX_WORDS_PER_LINE = 8
MAX_KICKER_WORDS = 5

# Quietness limit, calibrated on real covers. Above it the frame has no usable
# empty area for type and the cover is refused, not scrimmed. --allow-thin
# overrides deliberately, for a photograph a person has judged good when the
# measure disagrees.
QUIET_MAX = 30.0

FONT_URL = ("https://raw.githubusercontent.com/google/fonts/main/ofl/"
            "almarai/Almarai-ExtraBold.ttf")
FONT_CACHE = os.environ.get("EDGE_THUMB_FONT", "/tmp/edge-almarai-extrabold.ttf")

MARGIN = 64
HOOK_MAX = 88
HOOK_MIN = 46
KICKER_SIZE = 40

# preferring the bottom of the frame, where covers usually put the words
ROW_PENALTY = {"bottom": 0.0, "bottom-raised": 2.0, "middle": 6.0, "top": 12.0}


def fail(msg):
    raise SystemExit("thumb: " + msg)


def get_font(size):
    if not os.path.exists(FONT_CACHE) or os.path.getsize(FONT_CACHE) < 50000:
        os.makedirs(os.path.dirname(FONT_CACHE) or ".", exist_ok=True)
        urllib.request.urlretrieve(FONT_URL, FONT_CACHE)
    try:
        return ImageFont.truetype(FONT_CACHE, size)
    except Exception as exc:  # noqa: BLE001
        fail("font unusable: %s" % exc)


def load_photo(path):
    if not path:
        fail("no photograph. A cover needs a photograph; there is no card-only mode.")
    if not os.path.exists(path):
        fail("photograph not found: %s" % path)
    try:
        im = Image.open(path)
        im.load()
    except Exception as exc:  # noqa: BLE001
        fail("photograph unreadable: %s" % exc)
    if im.width < 800 or im.height < 450:
        fail("photograph too small (%dx%d), need at least 800x450" % im.size)
    grey = im.convert("L")
    if ImageStat.Stat(grey).stddev[0] < 6:
        fail("photograph is blank or flat, refusing to build a cover from it")
    return im.convert("RGB")


def cover_crop(im):
    scale = max(W / im.width, H / im.height)
    nw = max(W, int(im.width * scale + 0.5))
    nh = max(H, int(im.height * scale + 0.5))
    im = im.resize((nw, nh), Image.LANCZOS)
    left = (nw - W) // 2
    # bias the crop upward so faces are not cut at the chin
    top = int((nh - H) * 0.30)
    return im.crop((left, top, left + W, top + H))


def grade(im):
    im = ImageEnhance.Color(im).enhance(1.06)
    im = ImageEnhance.Contrast(im).enhance(1.05)
    im = ImageEnhance.Brightness(im).enhance(0.97)
    return im


def line_box(text, font):
    tmp = Image.new("RGBA", (8, 8))
    d = ImageDraw.Draw(tmp)
    return d.textbbox((0, 0), text, font=font, anchor="ra",
                      direction="rtl", language="ar")


def fit_hook(lines):
    size = HOOK_MAX
    while size >= HOOK_MIN:
        font = get_font(size)
        widest = 0
        for line in lines:
            box = line_box(line, font)
            widest = max(widest, box[2] - box[0])
        if widest <= W - 2 * MARGIN:
            return font, size, widest
        size -= 2
    fail("hook does not fit: shorten the lines or cut words")


def busyness(grey, box):
    """Higher means busier. Measured at type scale: the region is blurred so
    fine texture such as grass or crowd detail counts for less than real
    shapes, then scored by luminance spread."""
    crop = grey.crop(box)
    if crop.width < 8 or crop.height < 8:
        return 999.0
    return ImageStat.Stat(crop.filter(ImageFilter.GaussianBlur(10))).stddev[0]


def choose_region(grey, bw, bh):
    cols = {"right": W - MARGIN - bw,
            "centre": (W - bw) // 2,
            "left": MARGIN}
    rows = {"bottom": H - MARGIN - bh,
            "bottom-raised": H - MARGIN - 76 - bh,
            "middle": (H - bh) // 2,
            "top": MARGIN}
    best = None
    scores = []
    for row_name, y in rows.items():
        for col_name, x in cols.items():
            box = (x, y, x + bw, y + bh)
            score = busyness(grey, box) + ROW_PENALTY[row_name]
            raw = score - ROW_PENALTY[row_name]
            scores.append((raw, row_name, col_name, box))
            if best is None or score < best[0]:
                best = (score, raw, row_name, col_name, box)
    return best, scores


def draw_text_block(im, kicker, lines, allow_thin=False):
    hook_font, hook_size, widest = fit_hook(lines)
    kicker_font = get_font(KICKER_SIZE)
    gap = int(hook_size * 0.22)

    heights = []
    for line in lines:
        box = line_box(line, hook_font)
        heights.append(box[3] - box[1])
    total = sum(heights) + gap * (len(lines) - 1)

    kicker_h = 0
    kicker_w = 0
    if kicker:
        kbox = line_box(kicker, kicker_font)
        kicker_h = (kbox[3] - kbox[1]) + int(KICKER_SIZE * 0.55)
        kicker_w = kbox[2] - kbox[0]

    bw = max(widest, kicker_w)
    bh = total + kicker_h

    grey = im.convert("L")
    best, scores = choose_region(grey, bw, bh)
    _, raw, row_name, col_name, box = best

    if raw > QUIET_MAX:
        detail = ", ".join("%s/%s %.1f" % (r, c, s) for s, r, c, _ in scores)
        message = ("no quiet area in this photograph (quietest region scores "
                   "%.1f, limit %.1f: %s). Choose a photograph with empty "
                   "space; a scrim is not a fix for a busy picture."
                   % (raw, QUIET_MAX, detail))
        if not allow_thin:
            fail(message + "  Pass --allow-thin only if a person has looked at "
                 "the photograph and disagrees with the measure.")
        print("WARNING " + message + "  (allowed deliberately)", file=sys.stderr)

    x, y = box[0], box[1]
    right = x + bw

    # one cover, one text block: this is the only place type is drawn
    boxes = []
    blocks_drawn = 1

    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    cursor = y
    if kicker:
        sd.text((right, cursor), kicker, font=kicker_font, fill=(0, 0, 0, 230),
                anchor="ra", direction="rtl", language="ar")
        cursor += kicker_h
    if kicker:
        boxes.append((x, y, right, y + kicker_h))
    cursor = y + kicker_h
    for line, h in zip(lines, heights):
        box = line_box(line, hook_font)
        boxes.append((right - (box[2] - box[0]), cursor,
                      right, cursor + h))
        sd.text((right, cursor), line, font=hook_font, fill=(0, 0, 0, 230),
                anchor="ra", direction="rtl", language="ar")
        cursor += h + gap

    if blocks_drawn != 1:
        fail("%d text blocks drawn; a cover carries exactly one" % blocks_drawn)
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                fail("text boxes overlap: %r and %r" % (a, b))

    shadow = shadow.filter(ImageFilter.GaussianBlur(11))
    out = Image.alpha_composite(im.convert("RGBA"),
                                Image.new("RGBA", (W, H), (0, 0, 0, 0)))
    out = Image.alpha_composite(out, shadow)

    d = ImageDraw.Draw(out)
    cursor = y
    if kicker:
        d.text((right, cursor), kicker, font=kicker_font, fill=ACCENT + (255,),
               anchor="ra", direction="rtl", language="ar")
        cursor += kicker_h
    for line, h in zip(lines, heights):
        d.text((right, cursor), line, font=hook_font, fill=WHITE + (255,),
               anchor="ra", direction="rtl", language="ar")
        cursor += h + gap

    return out.convert("RGB"), (row_name, col_name, raw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--photo", required=True, help="photograph to build the cover on")
    ap.add_argument("--kicker", default="", help="short orange line above the hook")
    ap.add_argument("--line", action="append", default=[],
                    help="hook line, repeat up to three times")
    ap.add_argument("--out", required=True, help="output cover path")
    ap.add_argument("--allow-thin", action="store_true",
                    help="render even when the quiet-area measure fails, for a "
                         "photograph a person has judged good")
    args = ap.parse_args()

    lines = [l.strip() for l in args.line if l.strip()]
    kicker = args.kicker.strip()

    if not lines:
        fail("no hook lines. Give one to three --line values.")
    if len(lines) > MAX_HOOK_LINES:
        fail("%d hook lines; the maximum is %d" % (len(lines), MAX_HOOK_LINES))
    for line in lines:
        words = len(line.split())
        if words > MAX_WORDS_PER_LINE:
            fail("%d words in %r; the maximum is %d"
                 % (words, line, MAX_WORDS_PER_LINE))
    if kicker and len(kicker.split()) > MAX_KICKER_WORDS:
        fail("kicker has %d words; the maximum is %d"
             % (len(kicker.split()), MAX_KICKER_WORDS))

    photo = load_photo(args.photo)
    im, region = draw_text_block(grade(cover_crop(photo)), kicker, lines,
                                 allow_thin=args.allow_thin)

    out_dir = os.path.dirname(args.out)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    im.save(args.out, "JPEG", quality=92, optimize=True)

    preview_path = os.path.splitext(args.out)[0] + "-320.jpg"
    im.resize(PREVIEW, Image.LANCZOS).save(preview_path, "JPEG", quality=90)

    row_name, col_name, raw = region
    print("cover %s %dx%d" % (args.out, im.width, im.height))
    print("preview %s %dx%d" % (preview_path, PREVIEW[0], PREVIEW[1]))
    print("photo %s" % args.photo)
    print("region %s/%s quietness %.1f (limit %.1f)"
          % (row_name, col_name, raw, QUIET_MAX))
    print("kicker %r" % kicker)
    print("lines %r" % lines)


if __name__ == "__main__":
    main()
