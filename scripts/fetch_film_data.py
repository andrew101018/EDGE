#!/usr/bin/env python3
"""Pull the numbers one EDGE daily film is allowed to say.

    python3 fetch.py 2026-12-23 data/20261223.json

Two sources, both free, both keyed by the same league list:
- ESPN scoreboards for the European leagues, which carry per-team match stats
- TheSportsDB for the Egyptian Premier League, which ESPN does not have at all

TheSportsDB: the old key "3" is permanently disabled and answers 403. The test key "123" works.
Read the Egyptian card from eventsround.php, never from next-events.php: next-events under-reports
fixtures (one match where the round call returned ten). Times in the payload are UTC; Cairo is UTC+2
in winter. lookuptable.php returns only the top five rows on the free key, so an Egyptian deep look can
carry rank, points, goals for, goals against and form, and nothing about possession or shots.
"""
import json, os, sys, time, urllib.request, urllib.error

UA = {"User-Agent": "EDGE daily film (free APIs, paced)"}
TSDB = "https://www.thesportsdb.com/api/v1/json/123"
EGY_LEAGUE = "4829"
EURO = ["eng.1", "esp.1", "ita.1", "ger.1", "fra.1", "por.1", "ksa.1", "tur.1",
        "uefa.champions", "uefa.europa", "ned.1", "bel.1", "sco.1"]


CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "tsdb_cache.json")
_cache = None
ROUND_TTL = 300      # the current round is refreshed every five minutes; finished rounds never change

WAITS = (10, 20, 30)     # TheSportsDB answers 429 when it is busy: wait it out, never retry in a tight loop


def get(url, tries=4, pace=1.5):
    """One request path for both sources. Paced, and a 429 is a wait, not a failure."""
    last = None
    for i in range(tries):
        try:
            out = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25))
            time.sleep(pace)
            return out
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(WAITS[min(i, len(WAITS) - 1)])
        except Exception as e:                     # noqa: BLE001 - one retry, then the caller decides
            last = e
    raise last


def _ymd(date):
    """ESPN answers 400 to a dashed date, and a swallowed 400 is how the European half of every
    data file came back empty for three nights without anyone noticing."""
    return date.replace("-", "")


def espn(date, failed=None):
    out = []
    for lg in EURO:
        try:
            d = get("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/scoreboard?dates=%s" % (lg, _ymd(date)))
        except Exception as e:
            if failed is not None:
                failed.append("%s:%s" % (lg, type(e).__name__))
            continue
        for e in d.get("events", []):
            c = e["competitions"][0]
            row = {"league": lg, "id": e["id"], "kickoff_utc": e["date"],
                   "status": e["status"]["type"]["state"],
                   "detail": e["status"]["type"].get("shortDetail"),
                   "home": c["competitors"][0]["team"]["displayName"],
                   "away": c["competitors"][1]["team"]["displayName"],
                   "home_score": c["competitors"][0].get("score"),
                   "away_score": c["competitors"][1].get("score"),
                   "stats": {}}
            out.append(row)
    return out


def espn_stats(event_id, league):
    """Per-team match stats, keyed by club. Only for a finished match."""
    d = get("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/summary?event=%s" % (league, event_id))
    stats = {}
    for t in d.get("boxscore", {}).get("teams", []):
        name = t["team"]["displayName"]
        stats[name] = {s.get("name"): s.get("displayValue") for s in t.get("statistics", [])}
    return stats


def _cache_load():
    global _cache
    if _cache is None:
        try:
            _cache = json.load(open(CACHE))
        except FileNotFoundError:
            _cache = {}
        except Exception as e:                 # a corrupt cache must not look like a cold one
            print("WARNING: tsdb_cache.json unreadable (%s), refetching every round" % type(e).__name__)
            _cache = {}
    return _cache


def round_events(r, season="2026-2027", current=None):
    """One call per round, cached: a finished round is fetched once and never again.

    A round that has no results yet is not finished, so it is cached only for ROUND_TTL - otherwise
    an empty future round would stay empty for ever.
    """
    c = _cache_load()
    key = "%s:%s:%s" % (EGY_LEAGUE, season, r)
    hit = c.get(key)
    has_results = bool(hit and any(e.get("intHomeScore") not in (None, "") for e in hit.get("events") or []))
    fresh_enough = hit and ((has_results and (current is None or r < current))
                            or time.time() - hit.get("at", 0) < ROUND_TTL)
    if fresh_enough:
        return hit["events"]
    d = get("%s/eventsround.php?id=%s&r=%d&s=%s" % (TSDB, EGY_LEAGUE, r, season))
    ev = d.get("events") or []
    c[key] = {"at": time.time(), "events": ev}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump(c, open(CACHE, "w"))
    return ev


def last_completed_round(season="2026-2027", hi=16):
    """The highest round that has results. Never hardcode the round again: the table guard reads it."""
    last = 0
    for r in range(1, hi + 1):
        if any(e.get("intHomeScore") not in (None, "") for e in round_events(r, season)):
            last = r
        elif last:
            break
    if not last:
        raise SystemExit("no completed Egyptian round found - nothing to build a film on")
    return last


def egypt(season="2026-2027", rnd=None):
    rnd = rnd or last_completed_round(season)
    d = {"events": round_events(rnd, season)}
    out = []
    for e in d["events"]:
        out.append({"league": "egy.1", "id": e["idEvent"], "kickoff_utc": e.get("strTimestamp"),
                    "status": "post" if e.get("intHomeScore") not in (None, "") else "pre",
                    "home": e.get("strHomeTeam"), "away": e.get("strAwayTeam"),
                    "home_score": e.get("intHomeScore"), "away_score": e.get("intAwayScore"),
                    "venue": e.get("strVenue"), "stats": {}})
    return out


def egypt_table(season="2026-2027"):
    d = get("%s/lookuptable.php?l=%s&s=%s" % (TSDB, EGY_LEAGUE, season))
    return [{"rank": r.get("intRank"), "team": r.get("strTeam"), "played": r.get("intPlayed"),
             "gf": r.get("intGoalsFor"), "ga": r.get("intGoalsAgainst"),
             "points": r.get("intPoints"), "form": r.get("strForm")}
            for r in (d.get("table") or [])]



def egypt_table_full(rounds=None, season="2026-2027"):
    """The whole Egyptian table, computed from the round results, then checked against the official one.

    lookuptable.php gives five rows on the free key. The rounds give every result, so the other teams can
    be counted honestly - but only if the count reproduces the five rows that are official. A mismatch is a
    hard error: it means a round is missing results and no number from this table may be spoken that night.
    """
    rounds = rounds or last_completed_round(season)
    played = []
    for r in range(1, rounds + 1):
        for e in round_events(r, season):
            if e.get("intHomeScore") not in (None, ""):
                played.append(e)
    t = {}
    for e in played:
        h, a = e["strHomeTeam"], e["strAwayTeam"]
        hs, as_ = int(e["intHomeScore"]), int(e["intAwayScore"])
        for team, gf, ga in ((h, hs, as_), (a, as_, hs)):
            s = t.setdefault(team, {"played": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0})
            s["played"] += 1; s["gf"] += gf; s["ga"] += ga
            s["w" if gf > ga else ("d" if gf == ga else "l")] += 1
    for s in t.values():
        s["points"] = s["w"] * 3 + s["d"]
        s["gd"] = s["gf"] - s["ga"]
    table = sorted(t.items(), key=lambda kv: (-kv[1]["points"], -kv[1]["gd"], -kv[1]["gf"]))
    computed = [dict(rank=i, team=k, **v) for i, (k, v) in enumerate(table, 1)]
    official = egypt_table(season)
    bad = []
    for o in official:
        mine = next((c for c in computed if c["team"] == o["team"]), None)
        if not mine:
            bad.append("%s missing" % o["team"]); continue
        for f in ("points", "gf", "ga"):
            if int(mine[f]) != int(o[f] or 0):
                bad.append("%s %s computed %s official %s" % (o["team"], f, mine[f], o[f]))
    return {"table": computed, "played_matches": len(played), "official_rows": len(official), "mismatch": bad}


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else ""
    out = sys.argv[2] if len(sys.argv) > 2 else "episode-data.json"
    failed = []
    matches = espn(date, failed) + egypt()
    matches.sort(key=lambda m: m.get("kickoff_utc") or "")
    for m in matches:                       # a script reads today's results, not a three-day-old round
        m["on_date"] = (m.get("kickoff_utc") or "")[:10] == date
    for m in matches:
        if m["status"] == "post" and m["league"] != "egy.1" and m.get("home_score") is not None:
            try:
                m["stats"] = espn_stats(m["id"], m["league"])
            except Exception as e:
                m["stats_error"] = str(e)[:120]
    full = egypt_table_full()
    last = last_completed_round()
    nxt = [{"league": "egy.1", "kickoff_utc": e.get("strTimestamp"), "status": "pre",
            "home": e.get("strHomeTeam"), "away": e.get("strAwayTeam"),
            "home_score": None, "away_score": None, "venue": e.get("strVenue"), "stats": {}}
           for e in round_events(last + 1) if e.get("intHomeScore") in (None, "")]
    doc = {"date": date, "matches": matches, "egypt_round": last, "egypt_next_round": last + 1,
           "egypt_fixtures": nxt, "espn_failed": failed, "egypt_table": egypt_table(),
           "egypt_table_full": full["table"], "egypt_check": {k: full[k] for k in ("played_matches", "official_rows", "mismatch")},
           "note": "Every number a film says comes from this file. No number outside it is spoken."}
    import os
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    json.dump(doc, open(out, "w"), ensure_ascii=False, indent=1)
    print("%d matches, %d with stats -> %s" % (len(matches),
          sum(1 for m in matches if m["stats"]), out))
    if failed:
        print("WARNING: %d European leagues failed, this film is Egyptian-only: %s" % (len(failed), ", ".join(failed)))
    print("egypt: round %d done, round %d fixtures (%d), table from %d results"
          % (last, last + 1, len(nxt), full["played_matches"]))
    print("egypt table: %d teams from %d results, official rows %d, mismatch %s"
          % (len(full["table"]), full["played_matches"], full["official_rows"], full["mismatch"] or "none"))
    if full["mismatch"]:
        raise SystemExit("Egyptian table does not reproduce the official rows - do not speak its numbers")


if __name__ == "__main__":
    main()
