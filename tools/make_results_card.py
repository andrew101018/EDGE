#!/usr/bin/env python3
"""Draw the EDGE full-time results card from the site's own fixture data.

Same card as make_fixtures_card.py, same type, same geometry, but the row is a
score instead of a kickoff: «أستون فيلا ٢-٠ ليدز».

Usage:
  python3 make_results_card.py --data site/data.json --slug eng.1 --date 2026-12-26 --out out/

Rules, and why they are here:
  - only finished matches are drawn. A row whose score is missing, or whose
    state is not final, is refused: a results card that shows a running match as
    a result is worse than no card.
  - --require-all refuses when any match of that day in that league is not
    final, so a card that says «نتائج السبت» cannot quietly leave out the match
    that had not finished when it was drawn. Without it the card draws the
    finals it has and says how many it left out.
  - the score is drawn in the same shaped run as the names, in western digits
    with an en dash between them: «2–0». Western digits are the rule on every
    EDGE card, and a dash between two western digits cannot be read as a third
    digit at any size. The colon stays for kickoff times only, so a score and a
    kickoff cannot be mistaken for each other.
  - past five results the day splits into «الجزء الأول» and «الجزء الثاني», the
    same as the fixtures card, and refuses past ten.
"""
import argparse, datetime as dt, json, os, re, subprocess, sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_fixtures_card as mf
import text_shape as ts
from text_shape import CardTextError, draw_line, line_width, missing_chars_mixed

W, H, FPS, DUR = mf.W, mf.H, mf.FPS, mf.DUR
BG, ROW_BG, ROW_BR = mf.BG, mf.ROW_BG, mf.ROW_BR
YEL, WHITE, GREY, GOLD = mf.YEL, mf.WHITE, mf.GREY, mf.GOLD
EDGE_TOP, EDGE_FOOT = mf.EDGE_TOP, mf.EDGE_FOOT
TOP, BOTTOM = mf.TOP, mf.BOTTOM
BOLD, REG, KUFI, LAT = mf.BOLD, mf.REG, mf.KUFI, mf.LAT
PART = mf.PART

NBSP = "\u00a0"
RESULT_WORD = "نتائج"


def _nb(s):
    """Keep a Latin digit run from welding onto the Arabic word beside it.

    The bidi run boundary swallows the plain space between a number and an
    Arabic word -- "26diسمبر", "5من 7" -- so the gap is written as a
    non-breaking space on both sides of the boundary instead of being typed
    and trusted. Fixed 26 Dec 2026 after both shapes came out on the results
    card at feed size.
    """
    s = re.sub(r"([0-9])(?=[\u0600-\u06FF])", r"\1" + NBSP, s)
    s = re.sub(r"([\u0600-\u06FF])(?=[0-9])", r"\1" + NBSP, s)
    return s



def is_final(it, when, now):
    """Whether the feed says this match has finished, in the order that matters.

    1. the feed's own `finished` flag, when it carries one: true is final,
       false is NOT final however long ago the kickoff was.
    2. without the flag, the feed's state: post/FT/AET/PEN is final, and a
       match that is in play -- in, live, 1h, 2h, ht -- is never final. That is
       the same reading make_fixtures_card.state_of() gives since 26 Dec 2026,
       when it stopped calling a live match "post" and drew a full-time card for
       a match still being played.
    3. with no state at all, the clock: a match is not final until 130 minutes
       after kickoff, which covers half time and a little stoppage.
    """
    fin = it.get("finished")
    if isinstance(fin, bool):
        return fin
    if isinstance(fin, str) and fin.strip():
        low = fin.strip().lower()
        if low in ("true", "1", "yes", "finished", "ft"):
            return True
        if low in ("false", "0", "no", "live", "in"):
            return False
    st = (it.get("state") or "").strip().lower()
    detail = (it.get("detail") or "").strip().upper()
    if st == "post" or detail in ("FT", "AET", "PEN"):
        return True
    if st in ("in", "live", "1h", "2h", "ht", "et", "pen"):
        return False
    if st == "pre":
        return False
    return now >= when + dt.timedelta(minutes=130)


def finished(data, slug, day, now):
    """The league's finished matches on that Cairo date, with their scores."""
    league = next((m for m in data.get("matches", []) if m.get("slug") == slug), None)
    if league is None:
        raise SystemExit("%s is not in the data" % slug)
    rows, not_final = [], []
    for it in league.get("items", []):
        when = dt.datetime.fromisoformat(it["date"])
        if when.date() != day:
            continue
        hs, as_ = (it.get("hs") or "").strip(), (it.get("as") or "").strip()
        if is_final(it, when, now) and hs and as_:
            rows.append((when, it, hs, as_))
        else:
            not_final.append(it)
    rows.sort(key=lambda r: (r[0], r[1].get("home", ""), r[1].get("away", "")))
    return league.get("league", ""), rows, not_final


def caption(rows, day, part=None, parts=1, league=""):
    bits = []
    for _, it, hs, as_ in rows:
        bits.append("%s %s–%s %s" % (mf.arabic(it.get("home", "")) or it["home"],
                                     mf.western(hs), mf.western(as_),
                                     mf.arabic(it.get("away", "")) or it["away"]))
    head = "نتائج %s %s %s" % (mf.WEEKDAYS[day.weekday()], mf.western(day.day),
                               mf.MONTHS_AR[day.month])
    if league:
        head += " في %s" % league
    if parts > 1:
        head += " — %s" % PART[part]
    if parts == 1 and league:
        pass
    return "%s: %s." % (_nb(head), "، و".join(bits))


def draw(rows, day, out_dir, league="", part=None, parts=1, stills_only=False,
         partial=None):
    ts.require_raqm()
    n = len(rows)
    ref = 5 if parts > 1 else n
    # The band a results card fills runs from under the subtitle to above the
    # footer, and the rows sit in the middle of it. The fixtures card fills
    # mf.BOTTOM because a row there carries a clock above the names; a results
    # row is one line, so the box hugs the line and the block is centred in the
    # space that is actually empty -- a one-row card must not sit high with a
    # dead band underneath it.
    band_top, band_bottom = TOP, H - 260
    gap = 30 if ref <= 3 else 20
    row_h = min(300, (band_bottom - band_top - (ref - 1) * gap) // ref)
    block = n * row_h + (n - 1) * gap
    y0 = band_top + max(0, (band_bottom - band_top - block) // 2)

    from PIL import Image, ImageDraw
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    def ar_centred(y, txt, size, fill, path=REG):
        bad = missing_chars_mixed(txt, size, path, LAT)
        if bad:
            raise CardTextError("%r: no glyph for %r" % (txt, "".join(bad)))
        return draw_line(d, W, y, txt, size, fill, path, LAT)

    header = _nb("نتائج %s %s %s" % (mf.WEEKDAYS[day.weekday()], mf.western(day.day),
                                      mf.MONTHS_AR[day.month]))
    ar_centred(170, "EDGE", 64, EDGE_TOP, LAT)
    # The header shrinks to fit rather than running past the margins: «نتائج
    # السبت ٢٦ ديسمبر» is far longer than the fixtures card's «مباريات الأحد»
    # and Kufi Black is a wide face.
    head_size = 92
    while head_size > 44 and line_width(header, head_size, KUFI, LAT) > W - 140:
        head_size -= 2
    # The header is drawn as three measured runs, not one string: a Latin digit
    # run beside an Arabic word loses the plain space between them in the
    # shaper, so «26» welded itself to the month at every separator a plain
    # string could carry (space, NBSP, thin, hair, narrow no-break). Measured
    # gaps cannot be swallowed. Fixed 26 Dec 2026.
    head_runs = [mf.MONTHS_AR[day.month], mf.western(day.day),
                 "%s %s" % (RESULT_WORD, mf.WEEKDAYS[day.weekday()])]
    while head_size > 44:
        widths = [line_width(t, head_size, KUFI, LAT) for t in head_runs]
        gap_px = max(10, int(head_size * 0.20))
        total = sum(widths) + gap_px * (len(head_runs) - 1)
        if total <= W - 140:
            break
        head_size -= 2
    head_asc = ts.font(KUFI, head_size).getmetrics()[0]
    baseline = 262 + head_asc
    x = (W - total) // 2
    for t, w in zip(head_runs, widths):
        asc = ts.font(KUFI if t != head_runs[1] else LAT, head_size).getmetrics()[0]
        draw_line(d, W, baseline - asc, t, head_size, YEL,
                  LAT if t == head_runs[1] else KUFI, LAT, centre=False, x_left=x)
        x += w + gap_px
    sub = league or ""
    # A card that leaves a match out says so on its face: «٦ من ٧» in the
    # subtitle. A results card must not claim the whole day when it shows part
    # of it -- the same rule as never printing «مباريات السبت» over a partial
    # slate.
    # Drawn as measured runs for the same reason as the header: «5 من 7» came
    # out as «5من 7» at feed size whenever the count sat in one shaped string.
    # Right to left the reading is league, then the shown count, then «من»,
    # then the day's total, so the runs are laid out in that order.
    sub_runs = []
    if partial:
        sub_runs = [mf.western(partial[1]), "من", mf.western(partial[0])]
    if sub:
        sub_runs.append(sub + "،" if partial else sub)
    if parts > 1:
        sub_runs.insert(0, PART[part] + "،")
    sub_size = 50
    while sub_size > 34:
        widths = [line_width(t, sub_size, REG, LAT) for t in sub_runs]
        sgap = max(8, int(sub_size * 0.18))
        stotal = sum(widths) + sgap * (len(sub_runs) - 1)
        if stotal <= W - 140:
            break
        sub_size -= 2
    # One baseline for the whole sub-line, and it is the baseline each run will
    # actually be drawn on: draw_line adds the run's own ascent, and an Arabic
    # run's ascent is larger than a Latin digit run's, so passing the same y to
    # every run puts the digits higher than the words beside them -- «5» read
    # larger and lifted against «7» at feed size (Main, 26 Dec 21:19). The y
    # handed to each run is the shared baseline minus that run's own ascent.
    sb = 424 + max(ts.font(REG, sub_size).getmetrics()[0],
                   ts.font(REG, sub_size).getmetrics()[0])
    sx = (W - stotal) // 2
    for t, w in zip(sub_runs, widths):
        run_asc = max(f.getmetrics()[0] for _, f, _ in ts.runs_of(t, sub_size, REG, LAT))
        draw_line(d, W, sb - run_asc, t, sub_size, GREY, REG, LAT, centre=False, x_left=sx)
        sx += w + sgap

    y = y0
    for when, it, hs, as_ in rows:
        d.rounded_rectangle([70, y, W - 70, y + row_h], radius=30,
                            fill=ROW_BG, outline=ROW_BR, width=3)
        home = mf.arabic(it.get("home", "")) or it.get("home", "")
        away = mf.arabic(it.get("away", "")) or it.get("away", "")
        # Placed piece by piece, not as one shaped run: a bidi paragraph puts
        # the first digit of «2–0» next to the away team, so the score reads as
        # if the away side scored. Here the home score sits against the home
        # name on the right and the away score against the away name on the
        # left, which is the only reading that cannot be misread.
        pieces = [(away, BOLD), (mf.western(as_), LAT), ("\u2013", LAT),
                  (mf.western(hs), LAT), (home, BOLD)]
        size = max(40, min(72, int(row_h * 0.30)))
        pad = max(8, int(size * 0.22))
        while size > mf.FLOOR:
            widths = [line_width(t, size, BOLD, LAT) for t, _ in pieces]
            if sum(widths) + pad * (len(pieces) - 1) <= W - 300:
                break
            size -= 2
        widths = [line_width(t, size, BOLD, LAT) for t, _ in pieces]
        total = sum(widths) + pad * (len(pieces) - 1)
        if total > W - 300:
            raise CardTextError("result line for %s x %s needs %dpx and the card "
                                "gives %dpx" % (it.get("home"), it.get("away"),
                                                total, W - 300))
        bad = []
        for t, path in pieces:
            bad += missing_chars_mixed(t, size, BOLD, LAT) if path is BOLD else ts.missing_chars(t, size, LAT)
        if bad:
            raise CardTextError("result line: no glyph for %r" % "".join(dict.fromkeys(bad)))
        # One shared baseline for every piece: draw_line places the baseline at
        # y + that run's own ascent, and DejaVu's ascent is not Noto's, so each
        # piece gets the y that puts it on the same baseline as the names.
        cap = int(size * 0.30)
        baseline = y + int(row_h * 0.5 + cap * 0.5)
        x = (W - total) // 2
        for (t, path), w in zip(pieces, widths):
            asc = ts.font(path, size).getmetrics()[0]
            draw_line(d, W, baseline - asc, t, size, WHITE, path, LAT,
                      centre=False, x_left=x)
            x += w + pad
        y += row_h + gap

    ar_centred(H - 215, "EDGE", 44, EDGE_FOOT, LAT)
    ar_centred(H - 160, "SEE THE GAME DIFFERENTLY", 26, EDGE_FOOT, LAT)

    stem = "results_card" if not part or part == 1 else "results_card_%d" % part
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
    ap.add_argument("--data", required=True)
    ap.add_argument("--slug", default="eng.1")
    ap.add_argument("--date", default=None)
    ap.add_argument("--out", default=".")
    ap.add_argument("--require-all", action="store_true",
                    help="refuse unless every match of the day is final")
    ap.add_argument("--stills-only", action="store_true")
    a = ap.parse_args()

    now = dt.datetime.now(ZoneInfo("Africa/Cairo"))
    day = dt.date.fromisoformat(a.date) if a.date else now.date()
    data = json.load(open(a.data, encoding="utf-8")) if not a.data.startswith("http") \
        else json.load(__import__("urllib.request").request.urlopen(a.data))

    league, rows, not_final = finished(data, a.slug, day, now)
    if not rows:
        raise SystemExit("%s %s: no finished matches" % (a.slug, day))
    if a.require_all and not_final:
        raise SystemExit("%s %s: %d match(es) not final, refusing a whole-day card: %s"
                         % (a.slug, day, len(not_final),
                            ", ".join("%s x %s" % (i["home"], i["away"]) for i in not_final)))
    if len(rows) > 10:
        raise SystemExit("%d results: split the day yourself" % len(rows))

    os.makedirs(a.out, exist_ok=True)
    pages = [rows[i:i + 5] for i in range(0, len(rows), 5)]
    out = []
    for i, page in enumerate(pages, 1):
        png, mp4 = draw(page, day, a.out, league=league,
                        part=i if len(pages) > 1 else None, parts=len(pages),
                        stills_only=a.stills_only,
                        partial=(len(rows), len(rows) + len(not_final)) if not_final else None)
        cap = caption(page, day, part=i if len(pages) > 1 else None, parts=len(pages),
                      league=league)
        out.append({"png": png, "mp4": mp4, "caption": cap,
                    "results": [{"home": it["home"], "away": it["away"],
                                 "hs": hs, "as": as_, "kickoff": when.isoformat()}
                                for when, it, hs, as_ in page]})
        print("%s %s" % (os.path.basename(png), cap))
    with open(os.path.join(a.out, "results_used.json"), "w", encoding="utf-8") as f:
        json.dump({"date": day.isoformat(), "slug": a.slug, "cards": out,
                   "left_out_not_final": [{"home": i["home"], "away": i["away"],
                                           "state": i.get("state"), "detail": i.get("detail")}
                                          for i in not_final]}, f, ensure_ascii=False, indent=1)
    if not_final:
        print("left out (not final): " + ", ".join("%s x %s" % (i["home"], i["away"])
                                                  for i in not_final))


if __name__ == "__main__":
    main()
