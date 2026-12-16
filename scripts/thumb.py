#!/usr/bin/env python3
"""EDGE photographic thumbnail renderer.

The rules live in this file, not in a checklist somebody has to remember:

  * a photograph is mandatory - there is no card-only path and no fallback
  * white type, soft shadow, no outline
  * gold is the only accent colour
  * at most three hook lines, at most eight words a line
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
GOLD = (233, 185, 73)
WHITE = (255, 255, 255)

MAX_HOOK_LINES = 3
MAX_WORDS_PER_LINE = 8
MAX_KICKER_WORDS = 5

FONT_URL = ("https://raw.githubusercontent.com/google/fonts/main/ofl/"
            "almarai/Almarai-ExtraBold.ttf")
FONT_CACHE = os.environ.get("EDGE_THUMB_FONT", "/tmp/edge-almarai-extrabold.ttf")

MARGIN = 64
HOOK_MAX = 88
HOOK_MIN = 46
KICKER_SIZE = 40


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

    # scrim: transparent at the top, solid enough at the bottom for white type
    scrim = Image.new("L", (1, H), 0)
    for y in range(H):
        t = max(0.0, (y - H * 0.30) / (H * 0.70))
        scrim.putpixel((0, y), int(246 * (t ** 1.30)))
    scrim = scrim.resize((W, H))
    dark = Image.new("RGB", (W, H), (6, 9, 16))
    im = Image.composite(dark, im, scrim)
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
            return font, size
        size -= 2
    fail("hook does not fit: shorten the lines or cut words")


def draw_text_block(im, kicker, lines):
    hook_font, hook_size = fit_hook(lines)
    kicker_font = get_font(KICKER_SIZE)
    gap = int(hook_size * 0.22)

    heights = []
    for line in lines:
        box = line_box(line, hook_font)
        heights.append(box[3] - box[1])
    total = sum(heights) + gap * (len(lines) - 1)
    kicker_h = 0
    if kicker:
        kbox = line_box(kicker, kicker_font)
        kicker_h = (kbox[3] - kbox[1]) + int(KICKER_SIZE * 0.55)

    right = W - MARGIN
    y = H - MARGIN - total - kicker_h

    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)

    if kicker:
        sd.text((right, y), kicker, font=kicker_font, fill=(0, 0, 0, 220),
                anchor="ra", direction="rtl", language="ar")
        y += kicker_h

    for line, h in zip(lines, heights):
        sd.text((right, y), line, font=hook_font, fill=(0, 0, 0, 220),
                anchor="ra", direction="rtl", language="ar")
        y += h + gap

    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    im = Image.alpha_composite(im.convert("RGBA"),
                               Image.new("RGBA", (W, H), (0, 0, 0, 0)))
    im = Image.alpha_composite(im, shadow)

    d = ImageDraw.Draw(im)
    y = H - MARGIN - total - kicker_h
    if kicker:
        d.text((right, y), kicker, font=kicker_font, fill=GOLD + (255,),
               anchor="ra", direction="rtl", language="ar")
        y += kicker_h
    for line, h in zip(lines, heights):
        d.text((right, y), line, font=hook_font, fill=WHITE + (255,),
               anchor="ra", direction="rtl", language="ar")
        y += h + gap
    return im.convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--photo", required=True, help="photograph to build the cover on")
    ap.add_argument("--kicker", default="", help="short gold line above the hook")
    ap.add_argument("--line", action="append", default=[],
                    help="hook line, repeat up to three times")
    ap.add_argument("--out", required=True, help="output cover path")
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
    im = draw_text_block(grade(cover_crop(photo)), kicker, lines)

    out_dir = os.path.dirname(args.out)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    im.save(args.out, "JPEG", quality=92, optimize=True)

    preview_path = os.path.splitext(args.out)[0] + "-320.jpg"
    im.resize(PREVIEW, Image.LANCZOS).save(preview_path, "JPEG", quality=90)

    print("cover %s %dx%d" % (args.out, im.width, im.height))
    print("preview %s %dx%d" % (preview_path, PREVIEW[0], PREVIEW[1]))
    print("photo %s" % args.photo)
    print("kicker %r" % kicker)
    print("lines %r" % lines)


if __name__ == "__main__":
    main()
