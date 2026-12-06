#!/usr/bin/env python3
"""Compare the club each player carries in site/data.json's leaders with the club
TheSportsDB reports for that player. Read-only: writes docs/club-audit.json and
changes nothing else. Paced for the shared free key.

Run: python3 scripts/club_audit.py
"""
import json
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request

KEY = (os.environ.get("TSDB_KEY") or "123").strip()
BASE = "https://www.thesportsdb.com/api/v1/json/%s/" % KEY
PAUSE = 6

# Arabic club names the site uses -> the English names a source may return
AR2EN = {
    "مانشستر سيتي": ["Manchester City", "Man City"],
    "مانشستر يونايتد": ["Manchester United", "Man Utd"],
    "ليفربول": ["Liverpool"],
    "تشيلسي": ["Chelsea"],
    "أرسنال": ["Arsenal"],
    "توتنهام": ["Tottenham", "Tottenham Hotspur", "Spurs"],
    "نيوكاسل": ["Newcastle", "Newcastle United"],
    "أستون فيلا": ["Aston Villa"],
    "ريال مدريد": ["Real Madrid"],
    "برشلونة": ["Barcelona"],
    "أتلتيكو مدريد": ["Atletico Madrid", "Atlético Madrid"],
    "بايرن ميونخ": ["Bayern Munich", "FC Bayern"],
    "بوروسيا دورتموند": ["Borussia Dortmund", "Dortmund"],
    "يوفنتوس": ["Juventus"],
    "إنتر ميلان": ["Inter", "Inter Milan", "Internazionale"],
    "ميلان": ["Milan", "AC Milan"],
    "نابولي": ["Napoli"],
    "باريس سان جيرمان": ["Paris Saint-Germain", "PSG"],
    "سبورتينج لشبونة": ["Sporting CP", "Sporting Lisbon", "Sporting"],
    "جالاطا سراي": ["Galatasaray"],
    "الأهلي": ["Al Ahly"],
    "الزمالك": ["Zamalek"],
    "بيراميدز": ["Pyramids", "Pyramids FC"],
}


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def get(path, **params):
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(20 + attempt * 10)
    raise last


def main():
    data = json.load(open("site/data.json", encoding="utf-8"))
    players = {}
    for league, cats in (data.get("leaders") or {}).items():
        for label, items in (cats or {}).items():
            for p in items or []:
                nm = (p.get("name") or "").strip()
                club = (p.get("team") or "").strip()
                if nm and club:
                    players.setdefault(nm, set()).add(club)

    out = {"checked": 0, "match": 0, "mismatch": [], "not_found": [], "ambiguous": []}
    for name in sorted(players):
        site_clubs = sorted(players[name])
        try:
            res = get("searchplayers.php", p=name)
        except Exception as e:
            out["not_found"].append({"player": name, "site_club": site_clubs, "error": str(e)[:80]})
            time.sleep(PAUSE)
            continue
        found = [p for p in (res.get("player") or [])
                 if norm(p.get("strPlayer")) == norm(name) and (p.get("strSport") or "").lower() == "soccer"]
        out["checked"] += 1
        if not found:
            out["not_found"].append({"player": name, "site_club": site_clubs})
        elif len({(p.get("strTeam") or "").strip() for p in found}) > 1:
            out["ambiguous"].append({"player": name, "site_club": site_clubs,
                                     "source": sorted({(p.get("strTeam") or "").strip() for p in found})})
        else:
            src = (found[0].get("strTeam") or "").strip()
            wanted = set()
            for c in site_clubs:
                wanted.add(norm(c))
                for en in AR2EN.get(c, []):
                    wanted.add(norm(en))
            if norm(src) in wanted:
                out["match"] += 1
            else:
                out["mismatch"].append({"player": name, "site_club": site_clubs, "source_club": src})
        time.sleep(PAUSE)
        if out["checked"] % 20 == 0:
            print("checked", out["checked"], "mismatch", len(out["mismatch"]), flush=True)

    out["summary"] = {"players": len(players), "checked": out["checked"], "match": out["match"],
                      "mismatch": len(out["mismatch"]), "not_found": len(out["not_found"]),
                      "ambiguous": len(out["ambiguous"])}
    os.makedirs("docs", exist_ok=True)
    json.dump(out, open("docs/club-audit.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
