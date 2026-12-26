#!/usr/bin/env python3
"""Build the fixtures reels from site/data.json, so no reel is ever hand-made.

Draws today and the next N days for one league, one directory per Cairo date
(media/fixtures_reels/YYYY-MM-DD/), by calling tools/make_fixtures_card.py. A
date with no fixtures is skipped; a generator refusal stops the build, because
the generator refuses only when it cannot draw the card correctly.

Usage:
  python3 scripts/build_fixture_reels.py --data site/data.json --days 3
"""
import argparse, datetime as dt, json, os, subprocess, sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CARD = os.path.join(ROOT, "tools", "make_fixtures_card.py")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="site/data.json")
    ap.add_argument("--slug", default="egy.1")
    ap.add_argument("--days", type=int, default=3, help="days ahead, today included")
    ap.add_argument("--out-root", default=os.path.join("media", "fixtures_reels"))
    a = ap.parse_args()

    with open(a.data, encoding="utf-8") as f:
        data = json.load(f)
    league = next((m for m in data.get("matches", []) if m.get("slug") == a.slug), None)
    if league is None:
        sys.exit(f"{a.slug} is not in {a.data}")

    today = dt.datetime.now(ZoneInfo("Africa/Cairo")).date()
    built = skipped = 0
    for n in range(a.days + 1):
        date = (today + dt.timedelta(days=n)).isoformat()
        rows = [i for i in league.get("items", []) if (i.get("date") or "")[:10] == date]
        if not rows:
            print(f"{date}: no fixtures, nothing to draw")
            skipped += 1
            continue
        out = os.path.join(a.out_root, date)
        os.makedirs(out, exist_ok=True)
        print(f"{date}: {len(rows)} fixtures -> {out}")
        r = subprocess.run([sys.executable, CARD, "--data", a.data, "--slug", a.slug,
                            "--date", date, "--out", out])
        if r.returncode != 0:
            sys.exit(f"{date}: the generator refused to draw (see its output above)")
        built += 1
    print(f"built {built}, skipped {skipped} (no fixtures)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
