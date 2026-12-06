#!/usr/bin/env python3
"""Check whether TheSportsDB carries the competitions our match block is missing.

Read-only. Uses the site's own API key (TSDB_KEY), because the public test key is
rate-limited to the point of being unusable. Writes docs/tsdb-coverage.json so the
answer survives after the run.

Run: TSDB_KEY=... python3 scripts/tsdb_coverage_test.py
"""
import json
import os
import time
import urllib.parse
import urllib.request

KEY = (os.environ.get("TSDB_KEY") or "123").strip()  # same fallback the feed scripts use
BASE = "https://www.thesportsdb.com/api/v1/json/%s/" % KEY

# what we are missing, and how to recognise it in the league list
WANTED = [
    ("CAF Confederation Cup", ("confederation",), ("5071",)),
    ("MLS", ("major league soccer", "mls"), ("4346",)),
    ("Liga MX", ("liga mx", "primera"), ("4350",)),
    ("Eredivisie", ("eredivisie",), ("4337",)),
    ("Super Lig", ("super lig", "s\u00fcper lig", "turkish"), ("4339",)),
]


def get(path, **params):
    """One call, paced. The shared free key answers 429 when calls bunch up, so
    back off and retry instead of failing the whole check."""
    url = BASE + path
    if params:
        url += "?" + "&".join("%s=%s" % (k, urllib.parse.quote(str(v))) for k, v in params.items())
    last = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(15 + attempt * 10)
    raise last


def main():
    out = {"checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "key_present": bool(KEY), "results": []}
    if not KEY:
        print("no TSDB_KEY in the environment")
        return 1
    all_lg = get("all_leagues.php").get("leagues") or []
    print("league list: %d entries" % len(all_lg))
    for name, needles, ids in WANTED:
        hit = None
        for L in all_lg:
            title = (L.get("strLeague") or "").lower()
            if any(n in title for n in needles):
                hit = L
                break
        row = {"wanted": name, "found": bool(hit), "search_id": hit.get("idLeague") if hit else None}
        if not hit:
            # fall back to the known id, so a name miss is not read as absence
            for cand in ids:
                try:
                    probe = get("eventspastleague.php", id=cand).get("events") or []
                    time.sleep(6)
                    if probe:
                        row["id_probe"] = cand
                        row["id_probe_last"] = "%s %s %s-%s %s" % (
                            probe[-1].get("dateEvent"), probe[-1].get("strHomeTeam"),
                            probe[-1].get("intHomeScore"), probe[-1].get("intAwayScore"), probe[-1].get("strAwayTeam"))
                        row["id_probe_league"] = probe[-1].get("strLeague")
                        hit = {"idLeague": cand, "strLeague": probe[-1].get("strLeague")}
                        break
                except Exception as e:
                    row.setdefault("id_probe_errors", []).append("%s: %s" % (cand, str(e)[:60]))
                    continue
        if hit:
            row.update({"id": hit.get("idLeague"), "league": hit.get("strLeague"), "country": hit.get("strCountry")})
            try:
                past = (get("eventspastleague.php", id=hit["idLeague"]).get("events") or [])
                time.sleep(6)
                nxt = (get("eventsnextleague.php", id=hit["idLeague"]).get("events") or [])
                row["past"] = len(past)
                row["next"] = len(nxt)
                if past:
                    e = past[-1]
                    row["last_event"] = "%s %s %s-%s %s" % (e.get("dateEvent"), e.get("strHomeTeam"),
                                                            e.get("intHomeScore"), e.get("intAwayScore"), e.get("strAwayTeam"))
                if nxt:
                    e = nxt[0]
                    row["next_event"] = "%s %s v %s" % (e.get("dateEvent"), e.get("strHomeTeam"), e.get("strAwayTeam"))
            except Exception as e:
                row["error"] = str(e)[:120]
            time.sleep(6)
        out["results"].append(row)
        print(json.dumps(row, ensure_ascii=False))
    with open("docs/tsdb-coverage.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
