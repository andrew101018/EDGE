#!/usr/bin/env python3
"""Compare the club each player carries in site/data.json's leaders with the club
TheSportsDB reports for that player. Read-only: writes docs/club-audit.json and
changes nothing else. Paced for the shared free key.

Run: python3 scripts/club_audit.py
"""
import json
import datetime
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
    # Saudi and other Arabic values that appear in the leaders feed
    "النصر": ["Al-Nassr", "Al Nassr"],
    "الهلال": ["Al-Hilal", "Al Hilal"],
    "الأهلي السعودي": ["Al-Ahli", "Al Ahli", "Al-Ahli Saudi"],
    "الاتحاد": ["Al-Ittihad", "Al Ittihad"],
    "التعاون": ["Al-Taawoun", "Al Taawoun"],
    "الخليج": ["Al-Khaleej", "Al Khaleej"],
    "الشباب": ["Al-Shabab", "Al Shabab"],
    "الفتح": ["Al-Fateh", "Al Fateh"],
    "الفيحاء": ["Al-Fayha", "Al Fayha"],
}


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()

# Club names arrive with every kind of dressing: "FC Porto" vs "Porto",
# "Kasimpasa" vs "Kasımpaşa", "1. FC Union Berlin" vs "Union Berlin". Comparing
# the raw strings counted those as mismatches, which buried the real ones. A
# comparison has to see through the dressing without merging two different clubs.
CLUB_FOLD = [("ı", "i"), ("ş", "s"), ("ğ", "g"), ("ö", "o"), ("ü", "u"),
             ("ç", "c"), ("ø", "o"), ("æ", "ae"), ("å", "a"), ("ß", "ss"),
             ("ł", "l"), ("đ", "d"), ("ð", "d")]
CLUB_NOISE = {"fc", "cf", "sc", "ac", "afc", "as", "cd", "sk", "sv", "vfb",
              "fk", "bk", "if", "ff", "ca", "club", "de", "do", "da", "the",
              "team", "praia", "aif", "sfk", "bb"}


def club_key(name):
    """Fold a club name to a comparable form: lowercase, no accents, no
    generic club words, no single letters, no numbers."""
    k = str(name or "").lower()
    for a, b in CLUB_FOLD:
        k = k.replace(a, b)
    k = unicodedata.normalize("NFKD", k)
    k = "".join(ch for ch in k if not unicodedata.combining(ch))
    k = re.sub(r"[^a-z0-9]+", " ", k).strip()
    k = CLUB_ALIAS.get(k, k)
    return {t for t in k.split() if len(t) > 1 and t not in CLUB_NOISE and not t.isdigit()}


def arabic_value(name):
    """The Arabic label a name maps to, if the shared map knows it."""
    key = norm(name)
    for en, ar in AR2EN.items():
        if norm(en) == key:
            return en
    return None


CLUB_AR_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              "site", "club-ar.json")


def load_club_ar():
    """The shared English -> Arabic club map the site ships. When both names map
    to the same Arabic label they are the same club, whatever the spelling."""
    try:
        with open(CLUB_AR_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


# Same club, different language or short form. Each entry is explicit: nothing
# is merged unless the two names really are one club.
CLUB_ALIAS = {
    "rennes": "stade rennais",
    "erzurumspor": "erzurum",
    "universitatea craiova": "csu craiova",
    "paris sg": "paris saint germain",
    "koln": "fc cologne",
    "fc copenhagen": "f c kobenhavn",
    "inter milan": "internazionale",
 "union st gilloise": "union saint gilloise",
}

# A national team is not a club. The leaders feed carries a country in the team
# field for Nations League rows, so those rows are counted apart from a real
# disagreement about which club a player is at.
NATIONAL_TEAMS = {c.lower() for c in [
    "Albania", "Algeria", "Argentina", "Armenia", "Australia", "Austria", "Azerbaijan",
    "Belarus", "Belgium", "Bolivia", "Bosnia-Herzegovina", "Brazil", "Bulgaria", "Cameroon",
    "Canada", "Chile", "Colombia", "Croatia", "Cyprus", "Czechia", "Denmark", "Ecuador",
    "Egypt", "England", "Estonia", "Faroe Islands", "Finland", "France", "Georgia", "Germany",
    "Ghana", "Greece", "Hungary", "Iceland", "Iran", "Iraq", "Ireland", "Israel", "Italy",
    "Ivory Coast", "Japan", "Kazakhstan", "Kenya", "Kosovo", "Latvia", "Lithuania",
    "Luxembourg", "Mali", "Malta", "Mexico", "Moldova", "Montenegro", "Morocco", "Netherlands",
    "New Zealand", "Nigeria", "North Macedonia", "Norway", "Panama", "Paraguay", "Peru",
    "Poland", "Portugal", "Qatar", "Republic of Ireland", "Romania", "Russia", "Saudi Arabia",
    "Scotland", "Senegal", "Serbia", "Slovakia", "Slovenia", "South Africa", "South Korea",
    "Spain", "Sweden", "Switzerland", "Tunisia", "Turkey", "Ukraine", "United States",
    "Uruguay", "Venezuela", "Wales",
]}


def is_national_team(name):
    t = (name or "").strip().lower()
    return bool(t) and (t in NATIONAL_TEAMS or "national" in t)


def classify(site_clubs, source, club_ar=None):
    """match | variant | national_team | no_club | mismatch"""
    src = (source or "").strip()
    if not src or src.startswith("_"):
        return "no_club"
    if is_national_team(src) or any(is_national_team(c) for c in site_clubs):
        return "national_team"
    if same_club(site_clubs, src, club_ar):
        return "variant"
    return "mismatch"


def same_club(site_clubs, source, club_ar=None):
    """True when the site value and the source value name the same club."""
    src = club_key(source)
    club_ar = club_ar if club_ar is not None else load_club_ar()
    src_ar = club_ar.get(norm(source))
    if src_ar:
        for c in site_clubs:
            for en in [c] + AR2EN.get(c, []):
                if club_ar.get(norm(en)) == src_ar:
                    return True
    for c in site_clubs:
        site = club_key(c)
        for en in AR2EN.get(c, []):
            site |= club_key(en)
        if site and src and (site <= src or src <= site):
            return True
    return False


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


def decide(site_clubs, found, club_ar=None, entries=1):
    """Decide using the player records, not just the name.

    A common name can belong to two men. The old path compared the site's club
    with one source record and called any difference a mismatch, which turned
    "the source found the other Luis Suarez" into "the site has the wrong club".
    Here the site's club is tested against every record returned for that name;
    if none of them match and the name returns more than one record, the honest
    answer is ambiguous, not a disagreement.
    """
    teams = [(p.get("strTeam") or "").strip() for p in found]
    wanted = set()
    for c in site_clubs:
        wanted.add(norm(c))
        for en in AR2EN.get(c, []):
            wanted.add(norm(en))
    for t in teams:
        if norm(t) in wanted:
            return ("match", t)
        # The site writes "VfB Stuttgart" where the source writes "Stuttgart".
        # Those are the same club, and the folding that knows it lives in
        # same_club(); without this the identity guard turned a plain spelling
        # difference into "cannot tell".
        if same_club(site_clubs, t, club_ar):
            return ("variant", t)
    if len(found) > 1:
        return ("ambiguous", sorted({t for t in teams if t}))
    # One record and it does not play where the site says. That is only a
    # disagreement if we know the record is the same man. When the site itself
    # carries the same name more than once, we do not: the source may have
    # answered for the other entry. Two men can share a name; a row cannot.
    if entries > 1:
        return ("ambiguous", [teams[0]])
    return (classify(site_clubs, teams[0], club_ar), teams[0])


# ---------------------------------------------------------------------------
# Rows checked by hand against a dated source.
#
# The source this audit reads is not always right: on 2026-12-16 five rows it
# flagged were all correct on the site and stale in the source. A hand check is
# worth more than the source, but only while it is recent, so every entry here
# carries the date it was checked and the source it was checked against, and it
# expires VERIFIED_TTL_DAYS later. An expired entry is ignored and the row goes
# back to being flagged, because a fact verified in December is not a fact in
# March. Reported as verified_by_hand, never as match, so a hand check and a
# database agreement never look like the same thing.
# ---------------------------------------------------------------------------
VERIFIED_TTL_DAYS = 90

VERIFIED_BY_HAND = {
    "Albian Ajeti": {"club": "FC Lugano", "checked": "2026-12-16",
                     "source": "fclugano.com 2026-09-01: on loan from Basel to the end of the season"},
    "Hector Hernández": {"club": "Gil Vicente", "checked": "2026-12-16",
                         "source": "gilvicentefc.pt 2026-01-27: signed to 2027"},
    "Reinaldo": {"club": "Levski Sofia", "checked": "2026-12-16",
                 "source": "record.pt 2026-05-25: from Santa Clara, 1.5m"},
    "Roberto Fernández": {"club": "Espanyol", "checked": "2026-12-16",
                          "source": "Mundo Deportivo 2026-12-05, COPE 2026-12-11: their top scorer"},
    "Rômulo": {"club": "RB Leipzig", "checked": "2026-12-16",
               "source": "bundesliga.com player profile, read 2026-12-16 (undated page)"},
}


def verified_entry(name, today=None):
    """The live hand-check for this name, or (None, reason)."""
    key = name if name in VERIFIED_BY_HAND else None
    if key is None:
        folded = {norm(k): k for k in VERIFIED_BY_HAND}
        key = folded.get(norm(name))
    if key is None:
        return None, None
    entry = dict(VERIFIED_BY_HAND[key])
    checked = datetime.date.fromisoformat(entry["checked"])
    expires = checked + datetime.timedelta(days=VERIFIED_TTL_DAYS)
    entry["expires"] = expires.isoformat()
    today = today or datetime.date.today()
    if today > expires:
        return None, entry
    return entry, None


def main():
    data = json.load(open("site/data.json", encoding="utf-8"))
    players = {}
    entries = {}
    for league, cats in (data.get("leaders") or {}).items():
        for label, items in (cats or {}).items():
            for p in items or []:
                nm = (p.get("name") or "").strip()
                club = (p.get("team") or "").strip()
                if nm and club:
                    players.setdefault(nm, set()).add(club)
                    entries[nm] = entries.get(nm, 0) + 1

    club_ar = load_club_ar()
    out = {"checked": 0, "match": 0, "variant": [], "national_team": [], "no_club": [],
           "mismatch": [], "not_found": [], "ambiguous": [], "verified_by_hand": [],
           "verified_conflict": [], "verified_expired": []}
    for name in sorted(players):
        site_clubs = sorted(players[name])
        entry, expired = verified_entry(name)
        if expired:
            out["verified_expired"].append({"player": name, "site_club": site_clubs,
                                            "checked": expired["checked"],
                                            "expired": expired["expires"],
                                            "source": expired["source"]})
        if entry:
            wanted = set()
            for c in site_clubs:
                wanted.add(norm(c))
                for en in AR2EN.get(c, []):
                    wanted.add(norm(en))
            if norm(entry["club"]) in wanted:
                out["verified_by_hand"].append({"player": name, "site_club": site_clubs,
                                                "verified_club": entry["club"],
                                                "checked": entry["checked"],
                                                "expires": entry["expires"],
                                                "source": entry["source"]})
            else:
                # The site no longer says what a person checked. That is worth
                # a look, so it is its own bucket and never a quiet match.
                out["verified_conflict"].append({"player": name, "site_club": site_clubs,
                                                 "verified_club": entry["club"],
                                                 "checked": entry["checked"],
                                                 "expires": entry["expires"],
                                                 "source": entry["source"]})
            continue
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
        else:
            kind, src = decide(site_clubs, found, club_ar, entries=entries.get(name, 1))
            if kind == "match":
                out["match"] += 1
            elif kind == "ambiguous":
                out["ambiguous"].append({"player": name, "site_club": site_clubs,
                                         "source": src if isinstance(src, list) else [src]})
            elif kind == "mismatch":
                out["mismatch"].append({"player": name, "site_club": site_clubs, "source_club": src})
            else:
                out.setdefault(kind, []).append({"player": name, "site_club": site_clubs,
                                                 "source_club": src})
        time.sleep(PAUSE)
        if out["checked"] % 20 == 0:
            print("checked", out["checked"], "mismatch", len(out["mismatch"]), flush=True)

    out["summary"] = {"players": len(players), "checked": out["checked"], "match": out["match"],
                      "variant": len(out["variant"]), "national_team": len(out["national_team"]),
                      "no_club": len(out["no_club"]), "mismatch": len(out["mismatch"]),
                      "not_found": len(out["not_found"]), "ambiguous": len(out["ambiguous"]),
                      "verified_by_hand": len(out["verified_by_hand"]),
                      "verified_conflict": len(out["verified_conflict"]),
                      "verified_expired": len(out["verified_expired"]),
                      "verified_ttl_days": VERIFIED_TTL_DAYS}
    os.makedirs("docs", exist_ok=True)
    json.dump(out, open("docs/club-audit.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
