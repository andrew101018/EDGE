#!/usr/bin/env python3
"""Fill site/data.json's match blocks from the two feeds the site already publishes.

The ESPN/Kooora scraper that used to write these blocks is paused (their terms
forbid automated use), so `matches` and `results` froze at 2026-11-26. The site
already publishes fresh, permitted match data from TheSportsDB on two branches:

  live/pl-tsdb.json          -> Premier League
  live-leagues/leagues-tsdb.json -> La Liga, Serie A, Bundesliga, Ligue 1, UCL, Egypt

This script rewrites `matches` (one group per competition, same item shape the
front end already reads) and `results` from those files, and stamps
matches_updated_at. A competition with no feed is not carried at all: a group
wired to nothing is not coverage, it is a claim. An empty group used to be
flagged "unavailable": true, which nothing on the front end read, so it was a
note pretending to be a guard.

Run from the repo root: python3 scripts/build_matches_block.py
Writes only site/data.json; everything else in it is left untouched.
"""
import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

REPO = "andrew101018/EDGE"
RAW = "https://raw.githubusercontent.com/%s/%%s/%%s" % REPO
CAIRO = timezone(timedelta(hours=2))
DAYS_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]

# Competition order and the feed that carries each one. slug keeps the old
# ESPN-style key so the rest of the site keeps working unchanged.
GROUPS = [
    ("دوري أبطال أوروبا", "uefa.champions", "leagues", "ucl"),
    ("الدوري الإنجليزي", "eng.1", "pl", None),
    ("الدوري الإسباني", "esp.1", "leagues", "laliga"),
    ("الدوري الإيطالي", "ita.1", "leagues", "seriea"),
    ("الدوري الألماني", "ger.1", "leagues", "bundesliga"),
    ("الدوري الفرنسي", "fra.1", "leagues", "ligue1"),
    ("الدوري الأمريكي", "usa.1", "leagues", "mls"),
    ("الدوري المكسيكي", "mex.1", "leagues", "ligamx"),
    ("الدوري الهولندي", "ned.1", "leagues", "eredivisie"),
    ("الدوري التركي", "tur.1", "leagues", "superlig"),
    ("الدوري المصري", "egy.1", "leagues", "egypt"),
]


def sh(*args):
    return subprocess.run(args, capture_output=True, text=True, check=True).stdout.strip()


def fetch_branch(branch, path):
    """Read a published feed at its current commit, so no CDN cache is involved.

    One retry with a fresh commit id, because the publishers rewrite their branch: leagues_tsdb
    amends its commit and force-pushes every pass, so the id this function just read can stop
    existing between the read and the fetch. On 25 Dec that race published nine empty
    competitions, the Egyptian league among them, and the page lost twenty fixtures until the
    next build. A retry costs one call and closes it.
    """
    last = None
    for _ in range(2):
        sha = sh("git", "ls-remote", "origin", "refs/heads/" + branch).split()[0]
        try:
            with urllib.request.urlopen(RAW % (sha, path), timeout=30) as r:
                return json.load(r)
        except Exception as e:
            last = e
    raise last


def feed_matches():
    out = {"pl": [], "leagues": {}, "ok": {"pl": False, "leagues": False}}
    try:
        pl = fetch_branch("live", "pl-tsdb.json")
        out["pl"] = pl.get("matches") or []
        out["ok"]["pl"] = True
        print("pl feed: %d matches, generated %s" % (len(out["pl"]), pl.get("generated_at")))
    except Exception as e:
        print("pl feed unavailable: %s" % e)
    try:
        lg = fetch_branch("live-leagues", "leagues-tsdb.json")
        out["ok"]["leagues"] = True
        for L in lg.get("leagues") or []:
            out["leagues"][L.get("key")] = L.get("matches") or []
            if L.get("key") == "egypt":
                out["egy_status"] = L.get("egy_league_status") or {}
        print("leagues feed: %s, generated %s" % (
            ", ".join("%s=%d" % (k, len(v)) for k, v in out["leagues"].items()), lg.get("generated_at")))
        # The Egyptian league's days and kick-offs come from the league's own list, read by
        # scripts/leagues_tsdb.py. Say in this log where they came from, and say it loudly when the
        # league list could not be read and a fixture is carrying a date nobody verified: the round-13
        # wrong days reached the page because a provisional slot looked exactly like a checked date.
        egy = out["leagues"].get("egypt") or []
        if egy:
            src = {}
            for m in egy:
                src[m.get("date_source") or "thesportsdb"] = src.get(m.get("date_source") or "thesportsdb", 0) + 1
            print("egypt dates: %s" % ", ".join("%s=%d" % kv for kv in sorted(src.items())))
            bad = [m for m in egy if m.get("date_unverified")]
            if bad:
                print("EGYPTIAN LEAGUE DATES UNVERIFIED in the feed (%d): %s" % (
                    len(bad), ", ".join("%s v %s" % (m.get("home"), m.get("away")) for m in bad)))
            # A read that keeps failing leaves the page on cached dates and every pass green. Say how
            # long it has been failing here too, and shout once it has been a day: at that point the
            # source of record is not reachable from where the site is built, which is a decision, not
            # a log line.
            st = out.get("egy_status") or {}
            if st.get("unreadable_since"):
                try:
                    since = datetime.fromisoformat(str(st["unreadable_since"]).replace("Z", "+00:00"))
                    age = (datetime.now(timezone.utc) - since).total_seconds() / 3600.0
                except Exception:
                    age = 0.0
                print("egypt league feed unreadable since %s (%.1f h), serving cached dates%s" % (
                    st.get("unreadable_since"), age, (": " + str(st.get("last_error"))) if st.get("last_error") else ""))
                if age >= 24:
                    print("EGYPTIAN LEAGUE FEED UNREADABLE FOR OVER A DAY: the Egyptian dates on this page "
                          "are cached. The source of record is not reachable from where the site is built.")
    except Exception as e:
        print("leagues feed unavailable: %s" % e)
    return out


OVERRIDES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "site", "fixture-overrides.json")


def apply_overrides(feeds):
    """Hand-checked corrections, applied to the feed rows before the site is built.

    A source that is wrong about one fixture is not a reason to stop using the feed, and
    editing site/data.json by hand is not an option because this script rewrites it every
    few minutes. So the correction lives in site/fixture-overrides.json with its reason and
    its sources, is applied here, and is printed in the run log every time it fires.
    """
    try:
        with open(OVERRIDES, encoding="utf-8") as f:
            doc = json.load(f)
    except FileNotFoundError:
        return
    except Exception as e:
        print("fixture overrides unreadable: %s" % e)
        return
    entries = doc.get("overrides") or []
    if not entries:
        return
    pools = [feeds["pl"]] + [v for v in feeds["leagues"].values()]
    for ov in entries:
        want_h = (ov.get("home") or "").strip().lower()
        want_a = (ov.get("away") or "").strip().lower()
        new_kick = ov.get("kickoff")
        hit = 0
        for pool in pools:
            for m in pool:
                if (m.get("home") or "").strip().lower() == want_h and (m.get("away") or "").strip().lower() == want_a:
                    if m.get("kickoff") != new_kick:
                        print("override: %s v %s %s -> %s (%s)" % (m.get("home"), m.get("away"), m.get("kickoff"), new_kick, ov.get("reason", "")[:120]))
                        m["kickoff"] = new_kick
                        m["overridden"] = ov.get("reason", "")
                    hit += 1
        if not hit:
            print("override not applied, no such fixture in the feeds: %s v %s" % (ov.get("home"), ov.get("away")))


def to_item(m, slug):
    kick = m.get("kickoff") or ""
    try:
        k = datetime.fromisoformat(kick.replace("Z", "+00:00")).astimezone(CAIRO)
    except Exception:
        return None
    hs, as_ = m.get("hs"), m.get("as")
    if m.get("finished"):
        state, detail = "post", "FT"
    elif m.get("live"):
        state, detail = "in", "مباشر"
    else:
        state, detail = "pre", ""
    return {
        "home": m.get("home"), "away": m.get("away"),
        "hs": None if hs is None else str(hs), "as": None if as_ is None else str(as_),
        "time": k.strftime("%H:%M"), "day": DAYS_AR[k.weekday()], "dateAr": k.strftime("%d/%m"),
        "date": k.isoformat(), "detail": detail, "state": state, "slug": slug,
    }


def build_groups(feeds):
    groups, results = [], []
    for name, slug, src, key in GROUPS:
        raw = []
        if src == "pl":
            raw = feeds["pl"]
        elif src == "leagues":
            raw = feeds["leagues"].get(key) or []
        items = [i for i in (to_item(m, slug) for m in raw) if i]
        # newest results first, then what is coming up
        items.sort(key=lambda i: (i["state"] != "post", i["date"]))
        groups.append({"league": name, "slug": slug, "big": True, "items": items})
        for i in items:
            if i["state"] == "post" and i["hs"] is not None:
                results.append((i["date"], "%s %s - %s %s" % (i["home"], i["hs"], i["as"], i["away"])))
    results.sort(reverse=True)
    return groups, [r[1] for r in results[:10]]


def main():
    path = "site/data.json"
    for arg in sys.argv[1:]:
        if not arg.startswith("-"):
            path = arg
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if "--force" not in sys.argv:
        try:
            age = datetime.now(CAIRO) - datetime.strptime(data.get("matches_updated_at", ""), "%Y-%m-%d %I:%M %p").replace(tzinfo=CAIRO)
            if age < timedelta(minutes=15):
                print("match blocks refreshed %d min ago; skipping this cycle" % (age.total_seconds() // 60))
                return 0
        except Exception:
            pass
    feeds = feed_matches()
    apply_overrides(feeds)
    groups, results = build_groups(feeds)
    # A feed that could not be read this cycle must not empty the competitions it carries. On 25 Dec a
    # single failed read of the leagues feed published nine empty competitions, the Egyptian league
    # among them, with its twenty fixtures gone from the page until the next build. Keep what the last
    # build published for a competition whose feed failed, and say so; a stale block that is named is
    # recoverable, an empty one is a claim that nothing happened.
    if not all(feeds["ok"].values()):
        prev = {g.get("slug"): g for g in data.get("matches") or []}
        kept = []
        for g in groups:
            ok = feeds["ok"]["pl"] if g["slug"] == "eng.1" else feeds["ok"]["leagues"]
            if ok or g["items"]:
                continue
            old_items = (prev.get(g["slug"]) or {}).get("items") or []
            if old_items:
                g["items"] = old_items
                kept.append("%s (%d)" % (g["league"], len(old_items)))
        if kept:
            print("kept the last published fixtures for competitions whose feed could not be read: %s" % ", ".join(kept))
            res = []
            for g in groups:
                for i in g["items"]:
                    if i.get("state") == "post" and i.get("hs") is not None:
                        res.append((i["date"], "%s %s - %s %s" % (i["home"], i["hs"], i["as"], i["away"])))
            res.sort(reverse=True)
            results = [r[1] for r in res[:10]]
    live = sum(len(g["items"]) for g in groups)
    empty = [g["league"] for g in groups if not g["items"]]
    if not live:
        print("no match data from either feed; leaving site/data.json untouched")
        return 1
    data["matches"] = groups
    data["results"] = results
    data["matches_updated_at"] = datetime.now(CAIRO).strftime("%Y-%m-%d %I:%M %p")
    data["matches_checked_by_source"] = {}
    data["matches_checked_at"] = data["matches_updated_at"]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print("wrote %d matches across %d competitions; %d with no fixtures today: %s" % (
        live, len(groups), len(empty), ", ".join(empty) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
