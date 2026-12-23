#!/usr/bin/env python3
"""Draw the EDGE fixtures card from the site's own fixture data.

The card is generated, never stored: the same JSON that produces the post text
produces the card, so a lost file cannot lose the asset.

Usage:
  python3 make_fixtures_card.py --data site/data.json --slug egy.1 --date 2026-12-23 --out out/

Writes into --out:
  fixtures_card.png    1080x1920 still
  fixtures_card.mp4    10 s drifting cut of the same card (Instagram/Reels safe)
  fixtures_used.json   the exact fixtures the card was drawn from
Prints a line per fixture and a warning list for any club with no Arabic name.
"""
import argparse, datetime as dt, json, os, subprocess, sys
from zoneinfo import ZoneInfo

W, H, FPS = 1080, 1920, 30
DUR = 10.0
FONT = "Noto Kufi Arabic"
CAIRO = ZoneInfo("Africa/Cairo")
HERE = os.path.dirname(os.path.abspath(__file__))
AR = json.load(open(os.path.join(HERE, "team_ar.json"), encoding="utf-8"))

HEAD = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Mark,DejaVu Serif,52,&H001F8AFF,&H001F8AFF,&00000000,&00000000,-1,0,0,0,100,100,4,0,1,0,0,5,60,60,0,1
Style: Head,{FONT},46,&00C8C8C8,&00C8C8C8,&00000000,&00000000,0,0,0,0,100,100,0,0,1,0,0,5,60,60,0,1
Style: Team,{FONT},74,&00FFFFFF,&00FFFFFF,&00000000,&00000000,-1,0,0,0,100,100,0,0,1,0,0,5,60,60,0,1
Style: Time,Noto Sans Arabic,84,&001F8AFF,&001F8AFF,&00000000,&00000000,-1,0,0,0,100,100,0,0,1,0,0,5,60,60,0,1
Style: Note,{FONT},34,&006E6E6E,&006E6E6E,&00000000,&00000000,0,0,0,0,100,100,0,0,1,0,0,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ts(t):
    return "0:%02d:%05.2f" % (int(t // 60), t % 60)


AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
MONTHS_AR = {1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل", 5: "مايو", 6: "يونيو",
             7: "يوليو", 8: "أغسطس", 9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر"}


def ar_digits(s):
    return str(s).translate(AR_DIGITS)


def clock_ar(when):
    h = when.strftime("%I").lstrip("0") or "12"
    return "%s:%s م" % (ar_digits(h), ar_digits(when.strftime("%M")))


def arabic(name):
    return AR.get(name) or AR.get(name.strip()) or None


def pick(data, slug, day):
    """Return the fixtures for `day` (a date) in the group whose slug matches."""
    out = []
    for group in data.get("matches", []):
        if slug and group.get("slug") != slug:
            continue
        for it in group.get("items", []):
            try:
                when = dt.datetime.fromisoformat(it["date"]).astimezone(CAIRO)
            except Exception:
                continue
            if when.date() == day:
                out.append((when, it, group.get("slug")))
    out.sort(key=lambda x: x[0])
    return out


def draw(rows, day, out_dir, title=None):
    end = ts(DUR)
    body = HEAD
    header = title or ("مباريات النهاردة — %s %s" % (ar_digits(day.day), MONTHS_AR[day.month]))
    body += "Dialogue: 0,0:00:00.00,%s,Mark,,0,0,0,,{\\c&H1F8AFF&\\pos(540,300)}EDGE\n" % end
    body += "Dialogue: 0,0:00:00.00,%s,Head,,0,0,0,,{\\c&H00C8C8C8&\\pos(540,470)}%s\n" % (end, header)
    body += ("Dialogue: 0,0:00:00.00,%s,Rule,,0,0,0,,{\\c&H3A3A3A&\\pos(540,545)\\p1}"
             "m 0 0 l 660 0 660 3 0 3{\\p0}\n" % end)
    n = min(len(rows), 5)
    top, bottom = 780, 1620
    ys = [top] if n == 1 else [top + i * (bottom - top) / (n - 1) for i in range(n)]
    for i, (when, it, _) in enumerate(rows[:n]):
        y = int(ys[i])
        home_ar = arabic(it.get("home", ""))
        away_ar = arabic(it.get("away", ""))
        home = home_ar or it.get("home", "")
        away = away_ar or it.get("away", "")
        clock = clock_ar(when)
        body += "Dialogue: 0,0:00:00.00,%s,Team,,0,0,0,,{\\c&HFFFFFF&\\pos(800,%d)}%s\n" % (end, y, home)
        body += "Dialogue: 0,0:00:00.00,%s,Time,,0,0,0,,{\\c&H1F8AFF&\\pos(540,%d)}%s\n" % (end, y, clock)
        body += "Dialogue: 0,0:00:00.00,%s,Team,,0,0,0,,{\\c&HFFFFFF&\\pos(280,%d)}%s\n" % (end, y, away)
    body += "Dialogue: 0,0:00:00.00,%s,Note,,0,0,0,,{\\c&H6E6E6E&\\pos(540,1800)}توقيت القاهرة\n" % end
    ass = os.path.join(out_dir, "fixtures_card.ass")
    open(ass, "w", encoding="utf-8").write(body)
    png = os.path.join(out_dir, "fixtures_card.png")
    mp4 = os.path.join(out_dir, "fixtures_card.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "color=c=0x0b0b0d:s=%dx%d:d=1:r=%d" % (W, H, FPS),
                    "-vf", "ass=%s" % ass, "-frames:v", "1", png], check=True)
    n = int(DUR * FPS)
    fc = ("[0:v]ass=%s,scale=1296:2304,zoompan=z='1.0+0.05*on/%d'"
          ":x='(iw-iw/zoom)/2':y='(ih-ih/zoom)*0.5':d=1:s=%dx%d:fps=%d,"
          "noise=alls=5:allf=t+u,format=yuv420p[v]" % (ass, n, W, H, FPS))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "color=c=0x0b0b0d:s=%dx%d:d=%.2f:r=%d" % (W, H, DUR, FPS),
                    "-filter_complex", fc, "-map", "[v]", "-t", "%.2f" % DUR,
                    "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                    "-pix_fmt", "yuv420p", mp4], check=True)
    return png, mp4, ass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="site/data.json (path or https URL)")
    ap.add_argument("--slug", default="egy.1", help="league slug inside data.json")
    ap.add_argument("--date", default=None, help="YYYY-MM-DD, default today in Cairo")
    ap.add_argument("--title", default=None, help="header line; default «مباريات dd/mm»")
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    if a.data.startswith("http"):
        import urllib.request
        data = json.loads(urllib.request.urlopen(a.data, timeout=30).read().decode())
    else:
        data = json.load(open(a.data, encoding="utf-8"))
    day = (dt.datetime.fromisoformat(a.date).date() if a.date
           else dt.datetime.now(CAIRO).date())
    rows = pick(data, a.slug, day)
    os.makedirs(a.out, exist_ok=True)
    used = [{"kickoff": w.isoformat(), "home": it.get("home"), "away": it.get("away"),
             "home_ar": arabic(it.get("home", "")), "away_ar": arabic(it.get("away", "")),
             "state": it.get("state"), "detail": it.get("detail")} for w, it, _ in rows]
    json.dump({"date": day.isoformat(), "slug": a.slug, "fixtures": used},
              open(os.path.join(a.out, "fixtures_used.json"), "w"), ensure_ascii=False, indent=1)
    if not rows:
        print("no fixtures for %s in %s" % (day, a.slug))
        return 2
    png, mp4, ass = draw(rows, day, a.out, a.title)
    missing = [u for u in used if not (u["home_ar"] and u["away_ar"])]
    for u in used:
        print("%s  %s (%s) - %s (%s)" % (u["kickoff"][11:16], u["home_ar"] or u["home"],
                                         u["home"], u["away_ar"] or u["away"], u["away"]))
    if missing:
        print("WARNING: no Arabic name for: %s" % ", ".join(
            sorted({x for u in missing for x in (u["home"], u["away"])
                    if not arabic(x)})))
    print("wrote", png, mp4)
    return 0


if __name__ == "__main__":
    sys.exit(main())
