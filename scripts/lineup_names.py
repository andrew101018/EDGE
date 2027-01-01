#!/usr/bin/env python3
"""Build an EDGE lineup card from a sheet that carries names and nothing else.

Usage: python scripts/lineup_names.py match.json card.png
Input shape:
  {"competition":"دوري المحترفين المصري", "kickoff":"2:30 م",
   "note":"بحسب إعلان المدير الفني",
   "home":{"name":"ديروط","players":["...", 11 names]},
   "away":{"name":"الترسانة","players":["...", 11 names]}}

Why this exists (Main, 25 Dec 13:52): second-tier sheets arrive as eleven names
with no formation and no shirt numbers. lineup_no_crest.py refuses without a
formation, which turned a real sheet into a missing card every round. This draws
the same card system and the same header, two columns of names under the team
names and the kickoff, and carries no formation line and no numbers - a
formation nobody published is not ours to invent, and a number nobody printed is
not ours to guess.

Use lineup_no_crest.py instead whenever the sheet prints a formation.
"""
import argparse
import json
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
    # Every digit on a card is Western (Main, 25 Dec 11:35).
    return value.translate(WESTERN)


def team(data, label):
    if not isinstance(data, dict):
        fail(f"{label}: expected a team object")
    name = field(data.get("name"), f"{label}.name", 42)
    raw = data.get("players")
    if not isinstance(raw, list):
        fail(f"{label}: players must be a list")
    players = []
    for item in raw:
        if isinstance(item, dict):
            # A sheet that prints a position beside the name carries it; the card
            # shows it small and muted rather than dropping it (Main, 25 Dec 13:53).
            players.append((field(item.get("name"), f"{label}.player", 42),
                            field(item.get("position"), f"{label}.position", 24)
                            if item.get("position") else None))
        elif isinstance(item, str):
            players.append((field(item, f"{label}.player", 42), None))
        else:
            fail(f"{label}: each player is a name or a name with a position")
    if len(players) != 11:
        fail(f"{label}: 11 names required, got {len(players)}")
    if len({p[0].casefold() for p in players}) != 11:
        fail(f"{label}: 11 distinct names required")
    if any(ch.isdigit() for name, _ in players for ch in name):
        fail(f"{label}: a number is in a names-only card; use lineup_no_crest.py with the printed sheet")
    return name, players


def render(spec, font_path):
    if not isinstance(spec, dict):
        fail("expected a fixture object")
    if not features.check_feature("raqm"):
        fail("Pillow with RAQM is required for readable Arabic")
    home = team(spec.get("home"), "home")
    # ONE SIDE WHEN THE OTHER IS LATE (Main, 28 Dec 12:29): a sheet that exists on its own
    # still goes out, as one panel plus a foot line naming the side that has not announced.
    # The second eleven never shares a grid with an empty column, which reads as a broken card.
    away = team(spec.get("away"), "away") if spec.get("away") else None
    sides = [home] if away is None else [home, away]
    comp = field(spec.get("competition"), "competition", 72)
    ko = field(spec.get("kickoff"), "kickoff", 28)
    note = field(spec.get("note") or "بحسب إعلان النادي", "note", 40)

    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im)
    cache = {}

    def text(x, y, value, size, width, colour, anchor="mm", direction="rtl", ink_centre=False):
        for s in range(size, 19, -1):
            f = cache.get(s)
            if f is None:
                f = cache[s] = ImageFont.truetype(str(font_path), s)
            check_glyphs(value, f, label="names-only card text")
            kw = {"font": f, "anchor": anchor, "direction": direction,
                  "language": "ar" if direction == "rtl" else None}
            box = d.textbbox((x, y), value, **kw)
            if box[2] - box[0] <= width:
                draw_y = y
                if ink_centre:
                    # Centre the string's INK, not its font box. Two team names whose
                    # tallest letters differ otherwise sit at different heights even on a
                    # shared baseline, and side by side that reads as a slip
                    # (Main, 27 Dec 15:19: the two panels were not level).
                    draw_y = y - (((box[1] + box[3]) // 2) - y)
                    box = d.textbbox((x, draw_y), value, **kw)
                if not (0 <= box[0] <= box[2] <= W and 0 <= box[1] <= box[3] <= H):
                    fail("text falls outside card")
                d.text((x, draw_y), value, fill=colour, **kw)
                return
        fail(f"text does not fit at readable size: {value[:20]}")

    text(W // 2, 54, "EDGE", 35, 240, GOLD, direction="ltr")
    text(W // 2, 114, "التشكيل", 62, 940, INK)
    text(W // 2, 188, comp, 34, 960, SOFT)
    text(W // 2, 226, note, 28, 940, GOLD)
    d.line((48, 258, 1032, 258), fill=GOLD, width=3)

    # Both panels share one row grid, so a position on one side does not knock
    # that side out of line with the other.
    with_pos = any(pos for _, pl in sides for _, pos in pl)
    y0 = 424 if with_pos else 448
    step = 68 if with_pos else 64

    for idx, (name, players) in enumerate(sides):
        # Home is on the right on an Arabic card; a one-sided card is one wide panel.
        if away is None:
            left, right = 48, 1032
        else:
            left = 554 if idx == 0 else 48
            right = left + 478
        centre = (left + right) // 2
        d.rounded_rectangle((left, 290, right, 1180), radius=22, fill=PANEL)
        text(centre, 350, name, 49, 420, INK, anchor="mm", ink_centre=True)
        d.line((left + 32, 392, right - 32, 392), fill=LINE, width=2)
        y = y0
        for pname, pos in players:
            if away is None:
                # One wide panel: centre the names on the panel, not on its right edge,
                # so the card does not read as a two-column card missing a column.
                text(centre, y, pname, 39, 900, INK, anchor="mm")
            else:
                text(right - 34, y, pname, 39, 410, INK, anchor="rs")
            if pos:
                text(right - 34, y + 26, pos, 22, 410, SOFT, anchor="rs")
            y += step
        if y > 1176:
            fail("player rows overflow the panel")

    if away is None:
        other = field(spec.get("not_announced"), "not_announced", 42)
        text(W // 2, 1180, f"تشكيل {other} لم يُعلن حتى وقت النشر", 30, 940, SOFT)
    text(W // 2, 1245, f"{ko} بتوقيت القاهرة", 42, 890, INK)
    return im


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--font", type=Path, default=BUNDLED_FONT,
                        help="Override the bundled Almarai font; no download is performed")
    args = parser.parse_args()
    try:
        im = render(json.loads(args.fixture.read_text(encoding="utf-8")), args.font)
        if args.output.suffix.lower() != ".png":
            fail("output path must end with .png")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        im.save(args.output, format="PNG", optimize=True)
    except (ValueError, OSError) as e:
        parser.exit(2, f"lineup_names: {e}\n")


if __name__ == "__main__":
    main()
