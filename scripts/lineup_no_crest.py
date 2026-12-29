#!/usr/bin/env python3
"""Build an original EDGE lineup card, with no photos, crests or fetched assets.

Usage: python scripts/lineup_no_crest.py match.json card.png
Pass --font to use a different local Arabic OpenType/TrueType font.
Input shape: {"competition":"...", "kickoff":"9:30 م", "home":{"name":"...",
"formation":"3-4-2-1", "rows":[["GK"],["D1","D2","D3"], ...]}, "away":{...}}.
Rows run keeper to forwards. Use checked team sheets and verified formations only.
"""
import argparse
import json
import re
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

from glyph_guard import check as check_glyphs

W, H = 1080, 1350
BUNDLED_FONT = Path(__file__).resolve().parent.parent / "fonts" / "Almarai-ExtraBold.ttf"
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
    # Every digit on a lineup card is Western (Main, 25 Dec 11:35): Arabic-Indic in a
    # score or a kickoff is slower to read at a glance. Either script is
    # accepted on input, so callers that still send ٩:٣٠ keep working.
    return value.translate(WESTERN)


def team(data, label):
    if not isinstance(data, dict):
        fail(f"{label}: expected a team object")
    name = field(data.get("name"), f"{label}.name", 42)
    if data.get("pending") is True:
        # A one-team card is enough to publish (Main, 29 Dec 16:20). The other team's sheet has
        # not dropped, so the card carries its name and «لسه» - never eleven invented names.
        return name, None, None
    shape = field(data.get("formation"), f"{label}.formation", 11)
    if not re.fullmatch(r"[1-6](?:-[1-6]){1,4}", shape):
        fail(f"{label}: formation must look like 4-2-3-1")
    counts = [int(x) for x in shape.split("-")]
    if sum(counts) != 10:
        fail(f"{label}: formation must account for 10 outfield players")
    rows = data.get("rows")
    if not isinstance(rows, list) or not all(isinstance(row, list) for row in rows) or [len(row) for row in rows] != [1] + counts:
        fail(f"{label}: team rows must match keeper plus formation {shape}")
    rows = [[field(p, f"{label}.player", 42) for p in row] for row in rows]
    names = [p.casefold() for row in rows for p in row]
    if len(set(names)) != 11:
        fail(f"{label}: 11 distinct players required")
    return name, shape, rows


def render(spec, font_path):
    if not isinstance(spec, dict):
        fail("expected a fixture object")
    if not features.check_feature("raqm"):
        fail("Pillow with RAQM is required for readable Arabic")
    home = team(spec.get("home"), "home")
    away = team(spec.get("away"), "away")
    pending = [t for t in (home, away) if t[1] is None]
    if len(pending) == 2:
        fail("at least one team needs a confirmed XI")
    comp = field(spec.get("competition"), "competition", 72)
    ko = field(spec.get("kickoff"), "kickoff", 28)
    if not re.fullmatch(r"[0-9٠-٩]{1,2}:[0-9٠-٩]{2}\s+[صم]", ko):
        fail("kickoff must carry ص or م")
    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    font_cache = {}

    def text(x, y, value, size, width, color, anchor="mm", direction="rtl"):
        check_glyphs(value, ImageFont.truetype(str(font_path), size), label="lineup card text")
        for s in range(size, 19, -1):
            f = font_cache.get(s)
            if f is None:
                f = font_cache[s] = ImageFont.truetype(str(font_path), s)
            kw = {"font": f, "anchor": anchor, "direction": direction, "language": "ar" if direction == "rtl" else None}
            box = d.textbbox((x, y), value, **kw)
            if box[2] - box[0] <= width:
                if not (0 <= box[0] <= box[2] <= W and 0 <= box[1] <= box[3] <= H):
                    fail("text falls outside card")
                d.text((x, y), value, fill=color, **kw)
                return
        fail("text does not fit at readable size")

    text(W // 2, 54, "EDGE", 35, 240, GOLD, direction="ltr")
    text(W // 2, 114, "التشكيل الرسمي", 62, 940, INK)
    text(W // 2, 188, comp, 34, 960, SOFT)
    d.line((48, 231, 1032, 231), fill=GOLD, width=3)

    if pending:
        # ONE TEAM ONLY (Main, 29 Dec 16:20): the sheet that dropped goes out on its own card,
        # and the other team is named with «لسه» instead of being waited for or guessed.
        name, shape, rows = home if home[1] is not None else away
        missing = pending[0][0]
        left, right = 48, 1032
        center = (left + right) // 2
        d.rounded_rectangle((left, 267, right, 1177), radius=22, fill=PANEL)
        text(center, 329, name, 52, 900, INK, anchor="ms")
        text(center, 392, shape, 37, 410, GOLD, direction="ltr")
        y = 469
        for j, row in enumerate(rows):
            if j:
                d.line((left + 32, y - 18, right - 32, y - 18), fill=LINE, width=2)
                y += 11
            for p in row:
                text(right - 34, y, p, 40, 900, INK, anchor="rs")
                y += 52
        if y > 1120:
            fail("player rows overflow the panel")
        text(center, 1136, f"تشكيل {missing} لسه", 32, 900, SOFT)
    else:
        for idx, (name, shape, rows) in enumerate((home, away)):
            # Home is on the right on an Arabic card.
            left = 554 if idx == 0 else 48
            right = left + 478
            center = (left + right) // 2
            d.rounded_rectangle((left, 267, right, 1177), radius=22, fill=PANEL)
            text(center, 329, name, 49, 420, INK, anchor="ms")
            text(center, 389, shape, 37, 410, GOLD, direction="ltr")
            y = 469
            for j, row in enumerate(rows):
                if j:
                    d.line((left + 32, y - 18, right - 32, y - 18), fill=LINE, width=2)
                    y += 11
                for p in row:
                    text(right - 34, y, p, 39, 410, INK, anchor="rs")
                    y += 51
            if y > 1155:
                fail("player rows overflow the panel")
    text(W // 2, 1245, f"{ko} بتوقيت القاهرة", 42, 890, INK)
    return im


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--font", type=Path, default=BUNDLED_FONT, help="Override the bundled Almarai font; no download is performed")
    args = parser.parse_args()
    try:
        im = render(json.loads(args.fixture.read_text(encoding="utf-8")), args.font)
        if args.output.suffix.lower() != ".png":
            fail("output path must end with .png")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        im.save(args.output, format="PNG", optimize=True)
    except (ValueError, OSError) as e:
        parser.exit(2, f"lineup_no_crest: {e}\n")


if __name__ == "__main__":
    main()
