#!/usr/bin/env python3
"""Build one share image (1200x630 JPEG) per design into store/og/.

The design photos live in store/c/<id>.json as base64 webp keyed by hash; this
takes the first photo of each design from store/_designs.html and writes
store/og/<slug>.jpg. Slugs come from build_product_pages so a design's page and
its share image always match. Idempotent: existing files are left alone unless
--force is passed.
"""
import base64
import io
import json
import os
import re
import sys

from PIL import Image

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))

from build_product_pages import SLUG_FIX, slugify  # noqa: E402

SRC = os.path.join(BASE, "store/_designs.html")
BUNDLES = os.path.join(BASE, "store/c")
OUT = os.path.join(BASE, "store/og")
W, H = 1200, 630


def cover(img):
    img = img.convert("RGB")
    ratio = max(W / img.width, H / img.height)
    nw, nh = int(img.width * ratio + 0.5), int(img.height * ratio + 0.5)
    img = img.resize((nw, nh), Image.LANCZOS)
    left = (nw - W) // 2
    top = (nh - H) // 2
    return img.crop((left, top, left + W, top + H))


def main():
    force = "--force" in sys.argv
    with open(SRC, encoding="utf-8") as fh:
        src = fh.read()
    starts = [(m.start(), m.group(1), m.group(2)) for m in
              re.finditer(r'<section class="ds" id="(d\d+)" data-design="([^"]*)"', src)]
    last = starts[-1][0]
    close = src.index("</section>", last) + len("</section>")
    bounds = [s[0] for s in starts] + [close]

    os.makedirs(OUT, exist_ok=True)
    used = set()
    made = 0
    for i, (pos, sid, name) in enumerate(starts):
        block = src[pos:bounds[i + 1]]
        sl = slugify(name, sid, used)
        out = os.path.join(OUT, sl + ".jpg")
        if os.path.exists(out) and not force:
            continue
        m = re.search(r'<img data-k="([0-9a-f]+)"', block)
        if not m:
            print(f"{sid} {sl}: no image hash, skipped")
            continue
        bundle_path = os.path.join(BUNDLES, sid + ".json")
        if not os.path.exists(bundle_path):
            print(f"{sid} {sl}: no bundle, skipped")
            continue
        with open(bundle_path, encoding="utf-8") as fh:
            bundle = json.load(fh)
        data = bundle.get(m.group(1))
        if not data:
            print(f"{sid} {sl}: hash missing from bundle, skipped")
            continue
        b64 = data.split(",", 1)[1] if data.startswith("data:") else data
        img = Image.open(io.BytesIO(base64.b64decode(b64)))
        cover(img).save(out, "JPEG", quality=82, optimize=True, progressive=True)
        made += 1
    print(f"{len(starts)} designs, {made} share images written")


if __name__ == "__main__":
    main()
