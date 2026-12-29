#!/usr/bin/env python3
"""One-team EDGE lineup card, drawn with the same palette and fonts as lineup_no_crest.py.

The two-team renderer refuses a fixture unless both teams carry a full XI, which turned a
confirmed one-team sheet into no card at all on 29 Dec. Main's call that day: a one-team sheet
is enough to publish. This draws that card and never invents the other team's eleven.

Input:
{"competition":"...", "kickoff":"5:00 م", "note":"...",
 "team":{"name":"...","formation":"4-5-1","rows":[["GK"],["D1","D2","D3","D4"],["M1"..."M5"],["F1"]]}}
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "/workspace/EDGE/scripts")
import lineup_no_crest as lc  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

W, H = lc.W, lc.H


def render(spec, font_path):
    name, shape, rows = lc.team(spec.get("team"), "team")
    comp = lc.field(spec.get("competition"), "competition", 72)
    ko = lc.field(spec.get("kickoff"), "kickoff", 28)
    if not re.fullmatch(r"[0-9٠-٩]{1,2}:[0-9٠-٩]{2}\s+[صم]", ko):
        raise ValueError("kickoff must carry ص or م")
    note = spec.get("note") or ""
    if note:
        note = lc.field(note, "note", 60)

    im = Image.new("RGB", (W, H), lc.NAVY)
    d = ImageDraw.Draw(im)
    cache = {}

    def text(x, y, value, size, width, color, anchor="mm", direction="rtl"):
        lc.check_glyphs(value, ImageFont.truetype(str(font_path), size), label="lineup card text")
        for s in range(size, 19, -1):
            f = cache.get(s)
            if f is None:
                f = cache[s] = ImageFont.truetype(str(font_path), s)
            kw = {"font": f, "anchor": anchor, "direction": direction,
                  "language": "ar" if direction == "rtl" else None}
            box = d.textbbox((x, y), value, **kw)
            if box[2] - box[0] <= width:
                d.text((x, y), value, fill=color, **kw)
                return
        raise ValueError("text does not fit at readable size")

    text(W // 2, 54, "EDGE", 35, 240, lc.GOLD, direction="ltr")
    text(W // 2, 114, "التشكيل الرسمي", 62, 940, lc.INK)
    text(W // 2, 188, comp, 34, 960, lc.SOFT)
    d.line((48, 231, 1032, 231), fill=lc.GOLD, width=3)

    left, right = 48, 1032
    center = (left + right) // 2
    d.rounded_rectangle((left, 267, right, 1177), radius=22, fill=lc.PANEL)
    text(center, 329, name, 52, 900, lc.INK, anchor="ms")
    text(center, 392, shape, 37, 410, lc.GOLD, direction="ltr")
    y = 469
    for j, row in enumerate(rows):
        if j:
            d.line((left + 32, y - 18, right - 32, y - 18), fill=lc.LINE, width=2)
            y += 11
        for p in row:
            text(right - 34, y, p, 40, 900, lc.INK, anchor="rs")
            y += 52
    if y > 1120:
        raise ValueError("player rows overflow the panel")
    if note:
        text(center, 1136, note, 32, 900, lc.SOFT)
    text(W // 2, 1245, f"{ko} بتوقيت القاهرة", 42, 890, lc.INK)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fixture", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--font", type=Path, default=lc.BUNDLED_FONT)
    a = ap.parse_args()
    try:
        im = render(json.loads(a.fixture.read_text(encoding="utf-8")), a.font)
        a.output.parent.mkdir(parents=True, exist_ok=True)
        im.save(a.output, format="PNG", optimize=True)
        print("wrote", a.output, im.size)
    except (ValueError, OSError) as e:
        sys.exit(f"one_team_card: {e}")


if __name__ == "__main__":
    main()
