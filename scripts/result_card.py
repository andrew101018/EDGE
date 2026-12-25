#!/usr/bin/env python3
"""Build an original EDGE result card, with no photos, crests or fetched assets.

Usage: python scripts/result_card.py result.json card.png
Pass --font to use a different local Arabic OpenType/TrueType font.
Input shape: {"competition":"كأس السوبر الإيطالي", "date":"٢٢ ديسمبر ٢٠٢٦، سان سيرو",
"status":"انتهت", "home":{"name":"إنتر","score":"١","scorers":["سبنس ٧٦ د"]},
"away":{"name":"لاتسيو","score":"٢","scorers":["إيساكسن ٢٩ د، ٥٦ د"]}}
Home is on the right, as on an Arabic card. Scores are strings so either digit
script can be passed; every digit is drawn Western. Use verified final scores only.
"""
import argparse
import json
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

from glyph_guard import check as check_glyphs

W, H = 1080, 1200
BUNDLED_FONT = Path(__file__).resolve().parent.parent / "fonts" / "Almarai-ExtraBold.ttf"
LATIN_FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
HEAVY_FONT = Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Black.ttf")
NAVY = "#091628"
PANEL = "#102238"
LINE = "#294157"
GOLD = "#e9b949"
INK = "#f7fafc"
SOFT = "#c5d3e0"


WESTERN = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")


def fail(message):
    raise ValueError(message)


def field(value, label, maximum):
    if not isinstance(value, str) or not value.strip():
        fail(f"{label} is required")
    value = unicodedata.normalize("NFC", value.strip())
    if len(value) > maximum or any(unicodedata.category(ch).startswith("C") for ch in value):
        fail(f"{label} contains unsupported text")
    # Every digit on a result card is Western (Main, 25 Dec 11:35): Arabic-Indic in a
    # score or a kickoff is slower to read at a glance. Either script is
    # accepted on input, so callers that still send ٩:٣٠ keep working.
    return value.translate(WESTERN)


def side(data, label):
    if not isinstance(data, dict):
        fail(f"{label}: expected a team object")
    name = field(data.get("name"), f"{label}.name", 26)
    score = field(data.get("score"), f"{label}.score", 4)
    scorers = data.get("scorers", [])
    if not isinstance(scorers, list):
        fail(f"{label}.scorers must be a list")
    scorers = [field(s, f"{label}.scorer", 34) for s in scorers]
    return name, score, scorers


def render(spec, font_path):
    if not isinstance(spec, dict):
        fail("expected a result object")
    if not features.check_feature("raqm"):
        fail("Pillow with RAQM is required for readable Arabic")
    comp = field(spec.get("competition"), "competition", 44)
    date = field(spec.get("date"), "date", 34)
    status = field(spec.get("status"), "status", 14)
    home = side(spec.get("home"), "home")
    away = side(spec.get("away"), "away")

    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    cache = {}

    def text(x, y, value, size, width, color, anchor="mm", direction="rtl", heavy=False):
        if direction != "rtl":
            face = str(LATIN_FONT)
        elif heavy and HEAVY_FONT.exists():
            face = str(HEAVY_FONT)
        else:
            face = str(font_path)
        check_glyphs(value, ImageFont.truetype(face, size), label="result card text")
        for s in range(size, 15, -1):
            f = cache.get((face, s))
            if f is None:
                f = cache[(face, s)] = ImageFont.truetype(face, s)
            kw = {"font": f, "anchor": anchor, "direction": direction,
                  "language": "ar" if direction == "rtl" else None}
            box = d.textbbox((x, y), value, **kw)
            if box[2] - box[0] <= width:
                if not (0 <= box[0] <= box[2] <= W and 0 <= box[1] <= box[3] <= H):
                    fail("text falls outside card")
                d.text((x, y), value, fill=color, **kw)
                return
        fail(f"text does not fit at readable size: {value[:20]}")

    text(W // 2, 54, "EDGE", 35, 240, GOLD, direction="ltr")
    text(W // 2, 120, comp, 40, 940, SOFT)
    d.line((48, 176, 1032, 176), fill=GOLD, width=3)

    # Score panel
    d.rounded_rectangle((48, 232, 1032, 892), radius=24, fill=PANEL)
    d.line((48, 232, 1032, 232), fill=LINE, width=2)

    # Team names either side of the score.
    text(812, 330, home[0], 56, 430, INK)
    text(268, 330, away[0], 56, 430, INK)

    # Score: home score on the right, away score on the left.
    text(812, 512, home[1], 196, 330, GOLD, heavy=True)
    text(268, 512, away[1], 196, 330, GOLD, heavy=True)
    d.line((W // 2 - 42, 512, W // 2 + 42, 512), fill=SOFT, width=10)

    # Scorers under each side.
    y = 712
    for scorers, cx in ((home[2], 812), (away[2], 268)):
        for line in scorers:
            text(cx, y, line, 38, 440, SOFT)
            y += 58
        y += 20

    # Bottom strip: status, then the date.
    d.rounded_rectangle((48, 962, 1032, 1148), radius=20, fill=PANEL)
    d.line((48, 962, 1032, 962), fill=LINE, width=2)
    text(W // 2, 1018, status, 44, 500, GOLD)
    text(W // 2, 1090, date, 34, 900, SOFT)
    return im


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--font", type=Path, default=BUNDLED_FONT,
                        help="Override the bundled Almarai font; no download is performed")
    args = parser.parse_args()
    try:
        font = args.font
        if not font.exists():
            font = Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf")
        im = render(json.loads(args.result.read_text(encoding="utf-8")), font)
        if args.output.suffix.lower() != ".png":
            fail("output path must end with .png")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        im.save(args.output, format="PNG", optimize=True)
    except (ValueError, OSError) as e:
        parser.exit(2, f"result_card: {e}\n")


if __name__ == "__main__":
    main()
