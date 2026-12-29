#!/usr/bin/env python3
"""Draw the EDGE fixtures card from the site's own fixture data.

The card is generated, never stored: the same JSON that produces the post text
produces the card, so a lost file cannot lose the asset.

Usage:
  python3 make_fixtures_card.py --data site/data.json --slug egy.1 --date 2026-12-24 --out out/

Writes into --out:
  fixtures_card.png    1080x1920 still
  fixtures_card.mp4    10 s drifting cut of the same card (Instagram/Reels safe)
  fixtures_used.json   the exact fixtures the card was drawn from, and the caption
Prints a line per fixture and a warning list for any club with no Arabic name.

Rules, and why they are in here rather than in a per-day script:
  - every line is shaped and reordered as ONE string by libraqm, then drawn
    (text_shape.py). Nothing is drawn word by word and nothing is wrapped, so
    a name cannot split across two lines -- the «عبد الله السعيد» defect, where
    one player read as two. The kickoff is one string too: digits, colon and
    «م» in a single bidi pass, because splitting them into runs is what
    reordered the colon and printed «٥٠٠: م».
  - a line that cannot be drawn correctly refuses the card instead of guessing:
    a font that lacks a character (Noto Kufi Black has no colon, Noto Sans
    Arabic has no ç/ğ/ş), or a club name too wide for its row at the floor
    size. No wrapping, no truncation.
  - only unplayed fixtures are drawn. A card that lists a finished match as an
    upcoming one, with no score, is worse than no card. Rows whose state cannot
    be read are refused with a warning rather than guessed at.
  - the header is singular for one match and plural from two up, and takes the
    weekday from the date, never from a constant.
  - the league sits in the subtitle when the whole card is one league, and on
    each row only when the card covers more than one.
  - the order is (kickoff, home, away) on the feed's own names, so two runs of
    the same data cannot disagree and adding an Arabic name cannot reorder a
    card that has already gone out.

Needs Pillow built against libraqm (checked at start-up) and ffmpeg.
Text layer: text_shape.py. Fixed test list: text_shape_tests.py.
"""
import argparse, datetime as dt, json, os, subprocess, sys
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import text_shape as ts
from text_shape import (CardTextError, draw_line, draw_one, font, has_arabic,
                        line_width, measure, missing_chars, missing_chars_mixed,
                        require_raqm)

W, H, FPS, DUR = 1080, 1920, 30, 10.0
CAIRO = ZoneInfo("Africa/Cairo")
AR = json.load(open(os.path.join(HERE, "team_ar.json"), encoding="utf-8"))

KUFI = "/usr/share/fonts/truetype/noto/NotoKufiArabic-Black.ttf"
BOLD = "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"
REG = "/usr/share/fonts/truetype/noto/NotoSansArabic-SemiBold.ttf"
LAT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

BG = (11, 18, 32)
ROW_BG, ROW_BR = (20, 30, 50), (46, 62, 92)
YEL, WHITE, GREY, GOLD = (255, 212, 0), (255, 255, 255), (150, 165, 190), (255, 180, 60)
EDGE_TOP, EDGE_FOOT = (190, 205, 225), (90, 105, 130)

TOP, BOTTOM = 560, 1745          # the band the rows must fill
SINGULAR, PLURAL = "مباراة", "مباريات"
FLOOR = 30                       # smallest club size before the card refuses
WEEKDAYS = {0: "الاثنين", 1: "الثلاثاء", 2: "الأربعاء", 3: "الخميس",
            4: "الجمعة", 5: "السبت", 6: "الأحد"}
# Western digits on every card (Main, 25 Dec 11:35): Arabic-Indic in a score or a
# kickoff is slower to read at a glance. Either script is accepted on input.
MONTHS_AR = {1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل", 5: "مايو", 6: "يونيو",
             7: "يوليو", 8: "أغسطس", 9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر"}


def western(s):
    return str(s)


def clock_parts(when):
    """Hour and minutes, Western, and the «م» that follows them."""
    h = when.strftime("%I").lstrip("0") or "12"
    return western(h), western(when.strftime("%M"))


def clock_str(when):
    """The kickoff as text, for the caption: «5:00 م»."""
    return "%s:%s م" % clock_parts(when)


def arabic(name):
    return AR.get(name) or AR.get(name.strip()) or None


def draw_clock(d, y, when, size, colour):
    """Hour, colon, minutes and «م», with the colon centred between the digit
    groups -- see text_shape.draw_clock for why it is placed rather than left
    to one shaped run."""
    hour, minute = clock_parts(when)
    bad = missing_chars("%s:%s م" % (hour, minute), size, BOLD)
    if bad:
        raise CardTextError("kickoff %s:%s: no glyph for %r" % (hour, minute, "".join(bad)))
    return ts.draw_clock(d, W, y, size, colour, hour, minute, "م", BOLD)


def draw_names(d, y, home, away, maxw, start, colour):
    """Home on the right, «ضد» in the middle, away on the left, as one logical
    line. Each script run gets a font that has its glyphs (a Latin club inside
    an Arabic line is what produced empty boxes on the Turkish card). The line
    shrinks to fit; if it still does not fit at the floor, the card refuses --
    a name is never wrapped and never cut."""
    line = "%s ضد %s" % (home, away)
    size = start
    while size > FLOOR and line_width(line, size, BOLD, LAT) > maxw:
        size -= 2
    w = line_width(line, size, BOLD, LAT)
    if w > maxw:
        raise CardTextError(
            "club line %r needs %dpx at the %dpx floor and the row gives %dpx. "
            "Shorten the name in team_ar.json or give the row more width; "
            "wrapping or truncating a name makes one club read as two."
            % (line, w, size, maxw))
    bad = missing_chars_mixed(line, size, BOLD, LAT)
    if bad:
        raise CardTextError("club line %r: no glyph for %r in the font that "
                            "draws it" % (line, "".join(bad)))
    return draw_line(d, W, y, line, size, colour, BOLD, LAT)


def state_of(it, when, now):
    """pre / live / post / unknown: what the feed says about this match's state.

    One function, one meaning. This answers a question about state, never about
    whether something should be published: "should this go on the card" is the
    caller's decision, made explicitly at the call site.

    It used to answer "post" for a match in play -- in, live, 1h, 2h, ht -- which
    made a live match look finished to every caller at once. On 26 Dec 2026 that
    drew a full-time results card for Aston Villa-Leeds while the match was still
    being played, and would have dropped the same match off the fixtures card as
    "already played". "live" is its own answer now, and a caller with no branch
    for it is a caller that has not decided.
    """
    st = (it.get("state") or "").strip().lower()
    detail = (it.get("detail") or "").strip().upper()
    if st == "post" or detail in ("FT", "AET", "PEN"):
        return "post"
    if st == "pre":
        return "pre"
    if st in ("in", "live", "1h", "2h", "ht"):
        return "live"
    if st:
        return "unknown"
    return "pre" if when > now else "unknown"


def pick(data, slug, day, include_played=False, now=None):
    """Fixtures for `day` in the group whose slug matches, with its league name.

    Returns (rows, skipped) where skipped lists (fixture, why) for anything the
    card refuses to draw."""
    now = now or dt.datetime.now(CAIRO)
    rows, skipped = [], []
    for group in data.get("matches", []):
        if slug and group.get("slug") != slug:
            continue
        league = group.get("league") or slug
        for it in group.get("items", []):
            try:
                when = dt.datetime.fromisoformat(it["date"]).astimezone(CAIRO)
            except Exception:
                continue
            if when.date() != day:
                continue
            st = state_of(it, when, now)
            if st == "post" and not include_played:
                skipped.append((it, "already played"))
                continue
            if st == "unknown":
                skipped.append((it, "state could not be read"))
                continue
            # A match in play stays on the card and draw() marks it in play. It is
            # never skipped: a fixtures card that omits the match being played, and
            # records it as "already played", is wrong twice over.
            rows.append((when, it, league))
    # Deterministic order: kickoff, then the club names as the feed spells them.
    # Sorting on the feed's own names (not the Arabic ones) keeps the order
    # stable even when a name is added to team_ar.json later, and gives the two
    # simultaneous kickoffs a tiebreak instead of whatever the feed handed over.
    rows.sort(key=lambda x: (x[0], x[1].get("home", "").lower(), x[1].get("away", "").lower()))
    return rows, skipped


LIVE_MARK = "مباشر"

PART = {1: "الجزء الأول", 2: "الجزء الثاني"}


def pages(rows):
    """A card carries at most five fixtures. A day with more is split into two
    cards, each labelled with its part and posted together, because
    «مباريات السبت» printed over five of seven is a claim about the slate that
    is not true, and a card that has to explain what it left out is worse than
    two cards. Past ten, refuse and say so: a third card is a decision, not a
    default."""
    if len(rows) <= 5:
        return [rows]
    if len(rows) > 10:
        raise CardTextError(
            "%d fixtures on this day: two cards carry ten. Split the day by hand "
            "or ask before inventing a third card." % len(rows))
    return [rows[:5], rows[5:]]


def caption(rows, day, part=None, parts=1):
    """The post text, in the same order as the card, from the same rows.

    Two cards are one post, so a split day gets one caption listing every
    fixture on both cards rather than two captions the publisher would have to
    choose between."""
    if not rows:
        return ""
    n = len(rows) if parts > 1 else min(len(rows), 5)
    head = "%s %s %s %s" % (SINGULAR if n == 1 else PLURAL, WEEKDAYS[day.weekday()],
                            western(day.day), MONTHS_AR[day.month])
    leagues = {lg for _, _, lg in rows[:n]}
    if len(leagues) == 1:
        head += " في " + leagues.pop()
    if parts > 1 and part:
        head += " (%s)" % PART[part]
    parts = []
    for when, it, _ in rows[:n]:
        home = arabic(it.get("home", "")) or it.get("home", "")
        away = arabic(it.get("away", "")) or it.get("away", "")
        parts.append("%s ضد %s %s" % (home, away, clock_str(when)))
    return head + ": " + "، و".join(parts) + ". بتوقيت القاهرة."


def row_geometry(n):
    """Rows fill the band between TOP and BOTTOM whatever their number, so a
    three-match card does not stop at sixty percent and leave the footer alone."""
    gap = 30 if n <= 3 else 20
    h = int((BOTTOM - TOP - (n - 1) * gap) / n)
    if n == 1:
        h = min(h, 620)
    sizes = dict(lg=max(26, min(42, int(h * 0.10))),
                 tm=max(38, min(76, int(h * 0.17))),
                 club=max(38, min(72, int(h * 0.16))))
    return h, gap, sizes


def draw(rows, day, out_dir, title=None, stills_only=False, part=None, parts=1):
    require_raqm()
    n = min(len(rows), 5)
    # A row is the same size on every card of a day: the geometry comes from
    # the largest page, not from this page's row count. Otherwise a two-fixture
    # second card draws enormous boxes beside a five-fixture first card and the
    # pair reads as two designs rather than two parts of one post.
    ref = 5 if parts > 1 else n
    row_h, gap, sz = row_geometry(ref)
    if n < ref:
        # A short second card used to keep the five-row box and sit centred in the
        # band, which reads as a card with a hole in it rather than a part of a
        # pair (Main, 29 Dec). Let the boxes grow toward filling the band, capped
        # so the pair still reads as one design: same shapes, same formulas,
        # more room. Five-row cards are untouched.
        h_fill, gap_fill, _ = row_geometry(n)
        if h_fill > row_h:
            row_h = min(h_fill, int(row_h * 1.5))
            gap = gap_fill
            sz = dict(lg=max(26, min(42, int(row_h * 0.10))),
                      tm=max(38, min(76, int(row_h * 0.17))),
                      club=max(38, min(72, int(row_h * 0.16))))
    block = n * row_h + (n - 1) * gap
    y0 = TOP + max(0, (BOTTOM - TOP - block) // 2)

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    def latin_centred(y, txt, size, fill):
        f = ImageFont.truetype(LAT, size)
        b = d.textbbox((0, 0), txt, font=f)
        d.text(((W - (b[2] - b[0])) // 2 - b[0], y - b[1]), txt, font=f, fill=fill)

    def ar_centred(y, txt, size, fill, path=BOLD):
        bad = missing_chars_mixed(txt, size, path, LAT)
        if bad:
            raise CardTextError("%r: no glyph for %r" % (txt, "".join(bad)))
        return draw_line(d, W, y, txt, size, fill, path, LAT)

    header = title or ("%s %s" % (SINGULAR if n == 1 else PLURAL, WEEKDAYS[day.weekday()]))
    date_bit = "%s %s بتوقيت القاهرة" % (western(day.day), MONTHS_AR[day.month])
    # The header is the day and stays the day. The league belongs in the
    # subtitle when every match on the card is from one league, so the card
    # cannot look like the whole of Thursday when it is one competition.
    leagues = {lg for _, _, lg in rows[:n]}
    single_league = leagues.pop() if len(leagues) == 1 else None

    latin_centred(170, "EDGE", 64, EDGE_TOP)
    ar_centred(262, header, 104, YEL, KUFI)
    # The separator is the house bar, not a middle dot: the dot is a neutral glyph
    # drawn from the Latin font and reads as a stray bullet between the league and
    # the date (Main, 25 Dec 11:42).
    sub = "%s  |  %s" % (single_league, date_bit) if single_league else date_bit
    if parts > 1:
        sub = "%s  |  %s" % (sub, PART[part])
    # The subtitle shrinks to fit rather than running off the card: adding the
    # part label pushed it past the margins at the old fixed 50 px.
    sub_size = 50
    while sub_size > 34 and line_width(sub, sub_size, REG, LAT) > W - 140:
        sub_size -= 2
    ar_centred(424, sub, sub_size, GREY, REG)

    y = y0
    now = dt.datetime.now(CAIRO)
    for when, it, league in rows[:n]:
        d.rounded_rectangle([70, y, W - 70, y + row_h], radius=30,
                            fill=ROW_BG, outline=ROW_BR, width=3)
        # the per-row league earns its place only on a mixed card
        if not single_league:
            ar_centred(y + int(row_h * 0.10), league, sz["lg"], GOLD)
        clock_y = y + int(row_h * (0.10 if single_league else 0.26))
        if state_of(it, when, now) == "live":
            # the kickoff has passed; in play is what a viewer needs in its place
            ar_centred(clock_y, LIVE_MARK, sz["tm"], YEL)
        else:
            draw_clock(d, clock_y, when, sz["tm"], YEL)
        home = arabic(it.get("home", "")) or it.get("home", "")
        away = arabic(it.get("away", "")) or it.get("away", "")
        draw_names(d, y + int(row_h * (0.52 if single_league else 0.60)),
                   home, away, W - 200, sz["club"], WHITE)
        y += row_h + gap

    latin_centred(H - 165, "EDGE", 44, EDGE_FOOT)
    latin_centred(H - 112, "SEE THE GAME DIFFERENTLY", 26, EDGE_FOOT)

    stem = "fixtures_card" if not part or part == 1 else "fixtures_card_%d" % part
    png = os.path.join(out_dir, stem + ".png")
    mp4 = os.path.join(out_dir, stem + ".mp4")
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
    ap.add_argument("--include-played", action="store_true",
                    help="also draw finished fixtures (not for posting)")
    a = ap.parse_args()
    require_raqm()
    if a.data.startswith("http"):
        import urllib.request
        data = json.loads(urllib.request.urlopen(a.data, timeout=30).read().decode())
    else:
        data = json.load(open(a.data, encoding="utf-8"))
    day = (dt.datetime.fromisoformat(a.date).date() if a.date
           else dt.datetime.now(CAIRO).date())
    rows, skipped = pick(data, a.slug, day, a.include_played)
    os.makedirs(a.out, exist_ok=True)
    used = [{"kickoff": w.isoformat(), "home": it.get("home"), "away": it.get("away"),
             "home_ar": arabic(it.get("home", "")), "away_ar": arabic(it.get("away", "")),
             "league": lg, "state": it.get("state"), "detail": it.get("detail")}
            for w, it, lg in rows]
    try:
        pg = pages(rows)
    except CardTextError as e:
        print("REFUSED: %s" % e)
        return 3
    json.dump({"date": day.isoformat(), "slug": a.slug, "cards": len(pg),
               "caption": caption(rows, day, None, len(pg)),
               "fixtures": used},
              open(os.path.join(a.out, "fixtures_used.json"), "w"), ensure_ascii=False, indent=1)
    for it, why in skipped:
        print("SKIPPED %s - %s (%s)" % (it.get("home"), it.get("away"), why))
    if not rows:
        print("no fixtures to draw for %s in %s" % (day, a.slug))
        return 2
    written = []
    try:
        for i, page in enumerate(pg):
            written.append(draw(page, day, a.out, a.title, a.stills_only,
                                part=i + 1, parts=len(pg)))
    except CardTextError as e:
        print("REFUSED: %s" % e)
        return 3
    missing = [u for u in used if not (u["home_ar"] and u["away_ar"])]
    for u in used:
        print("%s  %s (%s) - %s (%s)" % (u["kickoff"][11:16], u["home_ar"] or u["home"],
                                         u["home"], u["away_ar"] or u["away"], u["away"]))
    if missing:
        print("WARNING: no Arabic name for: %s" % ", ".join(
            sorted({x for u in missing for x in (u["home"], u["away"])
                    if not arabic(x)})))
    if a.caption:
        print(caption(rows, day, None, len(pg)))
    for png, mp4 in written:
        print("wrote", png, mp4 or "(stills only)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
