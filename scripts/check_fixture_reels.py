#!/usr/bin/env python3
"""Fail when a committed fixtures reel no longer matches site/data.json.

The reel build reads site/data.json, so a stale reel should be impossible. This
is the net under that: it compares each committed reel's own record of the
fixtures it was drawn from (fixtures_used.json, written by the generator) with
what data.json says now, and exits non-zero naming the days that drifted.

Usage:
  python3 scripts/check_fixture_reels.py --data site/data.json --reels media/fixtures_reels

Exit 0: every committed reel still matches the feed.
Exit 1: at least one reel is stale (or its record is missing).
Exit 2: the feed could not be read.

Why a record and not a hash: the card PNG is reproducible across machines, so
the same feed draws the same pixels; the mp4 is not, because ffmpeg versions
drift and re-encode differently. Never test reel identity on an mp4 hash. If
you want pixels, hash the PNG; if you want the fixtures, this file already
compares fixtures_used.json.
"""
import argparse, json, os, sys

FIELDS = ("kickoff", "home", "away", "state")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def feed_rows(data, slug, date):
    """The fixtures the generator would draw for this league and Cairo date."""
    league = next((m for m in data.get("matches", []) if m.get("slug") == slug), None)
    if league is None:
        return None
    rows = []
    for it in league.get("items", []):
        if (it.get("date") or "")[:10] != date:
            continue
        rows.append({"kickoff": it.get("date", ""), "home": it.get("home", ""),
                     "away": it.get("away", ""), "state": it.get("state", "")})
    rows.sort(key=lambda r: (r["kickoff"], r["home"], r["away"]))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--reels", required=True)
    ap.add_argument("--slug", default="egy.1")
    a = ap.parse_args()

    try:
        data = load(a.data)
    except Exception as e:                                   # noqa: BLE001
        print(f"cannot read feed {a.data}: {e}", file=sys.stderr)
        return 2

    if not os.path.isdir(a.reels):
        print(f"no reels directory at {a.reels}; nothing to compare")
        return 0

    stale, checked, total = [], 0, 0
    for day in sorted(os.listdir(a.reels)):
        total += 1
        used = os.path.join(a.reels, day, "fixtures_used.json")
        if not os.path.exists(used):
            stale.append((day, "no fixtures_used.json: cannot prove what it was drawn from"))
            continue
        try:
            recorded = load(used)
        except Exception as e:                               # noqa: BLE001
            stale.append((day, f"unreadable fixtures_used.json: {e}"))
            continue
        was = sorted(({k: r.get(k, "") for k in FIELDS} for r in recorded.get("fixtures", [])),
                     key=lambda r: (r["kickoff"], r["home"], r["away"]))
        now = feed_rows(data, recorded.get("slug", a.slug), recorded.get("date", day))
        checked += 1
        if now is None:
            stale.append((day, f"league {recorded.get('slug')} missing from the feed"))
            continue
        if was != now:
            key = lambda r: (r["home"], r["away"])                    # noqa: E731
            had = {key(r): r["kickoff"] for r in was}
            has = {key(r): r["kickoff"] for r in now}
            moved = []
            for k in sorted(set(had) - set(has)):
                moved.append(f"drawn but not in the feed now: {k[0]} x {k[1]} ({had[k]})")
            for k in sorted(set(has) - set(had)):
                moved.append(f"in the feed but not drawn: {k[0]} x {k[1]} ({has[k]})")
            for k in sorted(set(had) & set(has)):
                if had[k] != has[k]:
                    moved.append(f"{k[0]} x {k[1]}: drawn {had[k]}, feed {has[k]}")
            stale.append((day, "; ".join(moved[:4]) or "rows differ"))

    if stale:
        print(f"{len(stale)} of {total} committed reels no longer match {a.data}:")
        for day, why in stale:
            print(f"  {day}: {why}")
        print("Rebuild them from the feed before anything posts.")
        return 1
    print(f"{checked} committed reels match {a.data}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
