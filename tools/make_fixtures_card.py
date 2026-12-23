#!/usr/bin/env python3
"""Draw the EDGE fixtures card from the site's own fixture data.

The card is generated, never stored: the same JSON that produces the post text
produces the card, so a lost file cannot lose the asset.

Usage:
  python3 make_fixtures_card.py --data site/data.json --slug egy.1 --date 2026-12-24 --out out/

Writes into --out:
  fixtures_card.png    1080x1920 still
  fixtures_card.mp4    10 s drifting cut of the same card (Instagram/Reels safe)
  fixtures_used.json   the exact fixtures the card was drawn from
Prints a line per fixture and a warning list for any club with no Arabic name.

Layout rules, and why they are here rather than in a per-day script:
  - the header is singular for one match and plural from two up, and it takes
    the weekday from the date, never from a constant;
  - every club name is shrunk to fit its row, Arabic or English, so a longer
    name tomorrow cannot run off the edge;
  - a club with no Arabic name keeps its English name, still gets fitted, and
    prints a WARNING. Guessing a transliteration is worse than an honest
    warning: the warning is what tells us the name list is short.

Needs Pillow (PIL) and ffmpeg.
"""
import argparse, datetime as dt, json, os, subprocess, sys
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 10.0
CAIRO = ZoneInfo("Africa/Cairo")
HERE = os.path.dirname(os.path.abspath(__file__))
AR = json.load(open(os.path.join(HERE, "team_ar.json"), encoding="utf-8"))

KUFI = "/usr/share/fonts/truetype/noto/NotoKufiArabic-Black.ttf"
BOLD = "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"
REG = "/usr/share/fonts/truetype/noto/NotoSansArabic-SemiBold.ttf"
LAT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

BG = (11, 18, 32)
ROW_BG, ROW_BR = (20, 30, 50), (46, 62, 92)
YEL, WHITE, GREY, GOLD = (255, 212, 0), (255, 255, 255), (150, 165, 190), (255, 180, 60)
EDGE_TOP, EDGE_FOOT = (190, 205, 225), (90, 105, 130)

SINGULAR, PLURAL = "مباراة", "مباريات"
WEEKDAYS = {0: "الاثنين", 1: "الثلاثاء", 2: "الأربعاء", 3: "الخميس",
            4: "الجمعة", 5: "السبت", 6: "الأحد"}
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


def has_arabic(s):
    return any("\u0600" <= ch <= "\u06ff" for ch in s)


def font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


def measure(d, txt, f):
    """Advance width, not ink width: textbbox under-reports and let a single
    row run past the panel edge on the one-match layout."""
    kw = {"direction": "rtl"} if has_arabic(txt) else {}
    try:
        return int(round(f.getlength(txt, **kw)))
    except Exception:
        b = d.textbbox((0, 0), txt, font=f, **kw)
        return b[2] - b[0]


def draw_names(d, y, home, away, maxw, start, colour):
    """Home on the right, «ضد» in the middle, away on the left, each run in a
    font that can actually draw it. A Latin club name inside an Arabic line is
    what produced empty boxes on the Turkish card: Noto Sans Arabic has no
    ç/ğ/ş, so the runs are drawn separately and fitted together."""
    sep = "ضد"
    size, floor = start, 28
    while True:
        fh = font(BOLD if has_arabic(home) else LAT, size)
        fs = font(KUFI, size)
        fa = font(BOLD if has_arabic(away) else LAT, size)
        gap = int(size * 0.32)
        wh, ws, wa = measure(d, home, fh), measure(d, sep, fs), measure(d, away, fa)
        if wh + ws + wa + 2 * gap <= maxw or size <= floor:
            break
        size -= 2
    while wh + ws + wa + 2 * gap > maxw and (len(home) > 3 or len(away) > 3):
        if wh >= wa:
            home = home[:-1]
            wh = measure(d, home + "…", fh)
            home = home + "…"
        else:
            away = away[:-1]
            wa = measure(d, away + "…", fa)
            away = away + "…"
        fh = font(BOLD if has_arabic(home) else LAT, size)
        fa = font(BOLD if has_arabic(away) else LAT, size)
        wh, wa = measure(d, home, fh), measure(d, away, fa)
    total = wh + ws + wa + 2 * gap
    x = (W - total) // 2
    asc = max(fh.getmetrics()[0], fs.getmetrics()[0], fa.getmetrics()[0])
    for txt, f in ((away, fa), (sep, fs), (home, fh)):
        kw = {"direction": "rtl"} if has_arabic(txt) else {}
        d.text((x, y + asc), txt, font=f, fill=colour, anchor="ls", **kw)
        x += measure(d, txt, f) + gap


def centred_runs(d, y, parts, size, colour):
    """Draw a line made of runs, each in a font that has its glyphs. parts are
    given in visual order, left to right. The middot that separates league from
    date is one of the characters Noto Sans Arabic does not carry, so it is
    drawn from DejaVu rather than left to render as an empty box."""
    runs = []
    for txt in parts:
        f = font(BOLD if has_arabic(txt) else LAT, size)
        runs.append((txt, f, measure(d, txt, f)))
    total = sum(w for _, _, w in runs)
    x = (W - total) // 2
    asc = max(f.getmetrics()[0] for _, f, _ in runs)
    for txt, f, w in runs:
        kw = {"direction": "rtl"} if has_arabic(txt) else {}
        d.text((x, y + asc), txt, font=f, fill=colour, anchor="ls", **kw)
        x += w


def fit_text(d, txt, path, maxw, start, floor=30):
    """Shrink until it fits, then ellipsize. Never returns something too wide."""
    size = start
    while size > floor:
        f = font(path, size)
        if measure(d, txt, f) <= maxw:
            return f, txt
        size -= 2
    f = font(path, floor)
    out = txt
    while out and measure(d, out + "…", f) > maxw:
        out = out[:-1]
    return f, (out + "…" if out else txt)


def pick(data, slug, day):
    """Fixtures for `day` in the group whose slug matches, with its league name."""
    out = []
    for group in data.get("matches", []):
        if slug and group.get("slug") != slug:
            continue
        league = group.get("league") or slug
        for it in group.get("items", []):
            try:
                when = dt.datetime.fromisoformat(it["date"]).astimezone(CAIRO)
            except Exception:
                continue
            if when.date() == day:
                out.append((when, it, league))
    # Deterministic order: kickoff, then the club names as the feed spells them.
    # Sorting on the feed's own names (not the Arabic ones) keeps the order
    # stable even when a name is added to team_ar.json later, and gives the two
    # simultaneous kickoffs a tiebreak instead of whatever the feed handed over.
    out.sort(key=lambda x: (x[0], x[1].get("home", "").lower(), x[1].get("away", "").lower()))
    return out


def caption(rows, day):
    """The post text, in the same order as the card, from the same rows."""
    if not rows:
        return ""
    n = min(len(rows), 5)
    head = "%s %s %s %s" % (SINGULAR if n == 1 else PLURAL, WEEKDAYS[day.weekday()],
                            ar_digits(day.day), MONTHS_AR[day.month])
    leagues = {lg for _, _, lg in rows[:n]}
    if len(leagues) == 1:
        head += " في " + leagues.pop()
    parts = []
    for when, it, _ in rows[:n]:
        home = arabic(it.get("home", "")) or it.get("home", "")
        away = arabic(it.get("away", "")) or it.get("away", "")
        parts.append("%s ضد %s %s" % (home, away, clock_ar(when)))
    return head + ": " + "، و".join(parts) + ". بتوقيت القاهرة."


def layout(n):
    """Row geometry by count: one match gets a tall panel, five get short rows."""
    if n == 1:
        return dict(row_h=360, gap=0, start=760, lg=42, tm=88, club=76,
                    lg_dy=44, tm_dy=110, club_dy=225)
    if n <= 3:
        return dict(row_h=290, gap=30, start=600, lg=36, tm=56, club=56,
                    lg_dy=20, tm_dy=62, club_dy=152)
    return dict(row_h=236, gap=10, start=520, lg=34, tm=50, club=50,
                lg_dy=14, tm_dy=46, club_dy=118)


def draw(rows, day, out_dir, title=None, stills_only=False):
    n = min(len(rows), 5)
    L = layout(n)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    def centred(y, txt, f, fill):
        kw = {"direction": "rtl"} if has_arabic(txt) else {}
        b = d.textbbox((0, 0), txt, font=f, **kw)
        d.text(((W - (b[2] - b[0])) // 2 - b[0], y - b[1]), txt, font=f, fill=fill, **kw)

    header = title or ("%s %s" % (SINGULAR if n == 1 else PLURAL, WEEKDAYS[day.weekday()]))
    date_bit = "%s %s بتوقيت القاهرة" % (ar_digits(day.day), MONTHS_AR[day.month])
    # The header is the day and stays the day. The league belongs in the
    # subtitle when every match on the card is from one league, so the card
    # cannot look like the whole of Thursday when it is one competition.
    leagues = {lg for _, _, lg in rows[:n]}
    single_league = leagues.pop() if len(leagues) == 1 else None

    centred(170, "EDGE", ImageFont.truetype(LAT, 64), EDGE_TOP)
    centred(262, header, font(KUFI, 104), YEL)
    if single_league:
        centred_runs(d, 424, [date_bit, " · ", single_league], 50, GREY)
    else:
        centred(424, date_bit, font(REG, 50), GREY)

    y = L["start"]
    for when, it, league in rows[:n]:
        d.rounded_rectangle([70, y, W - 70, y + L["row_h"]], radius=30,
                            fill=ROW_BG, outline=ROW_BR, width=3)
        centred(y + L["lg_dy"], league, font(BOLD, L["lg"]), GOLD)
        centred(y + L["tm_dy"], clock_ar(when), font(BOLD, L["tm"]), YEL)
        home = arabic(it.get("home", "")) or it.get("home", "")
        away = arabic(it.get("away", "")) or it.get("away", "")
        draw_names(d, y + L["club_dy"], home, away, W - 200, L["club"], WHITE)
        y += L["row_h"] + L["gap"]

    centred(H - 165, "EDGE", ImageFont.truetype(LAT, 44), EDGE_FOOT)
    centred(H - 112, "SEE THE GAME DIFFERENTLY", ImageFont.truetype(LAT, 26), EDGE_FOOT)

    png = os.path.join(out_dir, "fixtures_card.png")
    mp4 = os.path.join(out_dir, "fixtures_card.mp4")
    img.save(png, "PNG")
    if stills_only:
        return png, None

    n_frames = int(DUR * FPS)
    vf = ("scale=1296:2304,zoompan=z='1.0+0.06*on/%d'"
          ":x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s=%dx%d:fps=%d,format=yuv420p"
          % (n_frames, W, H, FPS))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", png,
                    "-t", "%.2f" % DUR, "-vf", vf, "-r", str(FPS),
                    "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4], check=True)
    return png, mp4


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="site/data.json (path or https URL)")
    ap.add_argument("--slug", default="egy.1", help="league slug inside data.json")
    ap.add_argument("--date", default=None, help="YYYY-MM-DD, default today in Cairo")
    ap.add_argument("--title", default=None, help="override the header line")
    ap.add_argument("--out", default=".")
    ap.add_argument("--stills-only", action="store_true", help="skip the mp4 (fast check)")
    ap.add_argument("--caption", action="store_true",
                    help="print the post text, in the card's own order")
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
             "league": lg, "state": it.get("state"), "detail": it.get("detail")}
            for w, it, lg in rows]
    json.dump({"date": day.isoformat(), "slug": a.slug, "caption": caption(rows, day),
               "fixtures": used},
              open(os.path.join(a.out, "fixtures_used.json"), "w"), ensure_ascii=False, indent=1)
    if not rows:
        print("no fixtures for %s in %s" % (day, a.slug))
        return 2
    png, mp4 = draw(rows, day, a.out, a.title, a.stills_only)
    missing = [u for u in used if not (u["home_ar"] and u["away_ar"])]
    for u in used:
        print("%s  %s (%s) - %s (%s)" % (u["kickoff"][11:16], u["home_ar"] or u["home"],
                                         u["home"], u["away_ar"] or u["away"], u["away"]))
    if missing:
        print("WARNING: no Arabic name for: %s" % ", ".join(
            sorted({x for u in missing for x in (u["home"], u["away"])
                    if not arabic(x)})))
    if a.caption:
        print(caption(rows, day))
    print("wrote", png, mp4 or "(stills only)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
