#!/usr/bin/env python3
"""Build static player pages (idea #3) under players/.

One fixed URL per player found in data.json leaders (the site's existing
players guide). Pages are client-rendered from site/data.json, same
architecture as the homepage and team pages, so stats stay fresh with the
refresh job. No hardcoded stats. Run from the repo root:

    python3 scripts/build_player_pages.py [path/to/data.json]
"""
import json
import os
import re
import sys
import unicodedata

SITE = "https://andrew101018.github.io/EDGE"

# The 19 big-team pages (idea #2): slug + aliases, kept in sync with
# scripts/build_team_pages.py so player pages can link to team pages.
BIG_TEAMS = [
    ("al-ahly", "الأهلي", ["الأهلي", "الاهلي", "Al Ahly", "Al-Ahly", "Al Ahly SC"]),
    ("zamalek", "الزمالك", ["الزمالك", "Zamalek", "El Zamalek", "Zamalek SC"]),
    ("pyramids", "بيراميدز", ["بيراميدز", "Pyramids", "Pyramids FC"]),
    ("arsenal", "أرسنال", ["أرسنال", "ارسنال", "Arsenal", "Arsenal FC"]),
    ("man-city", "مانشستر سيتي", ["مانشستر سيتي", "Manchester City", "Man City", "Man. City"]),
    ("man-united", "مانشستر يونايتد", ["مانشستر يونايتد", "Manchester United", "Man Utd", "Man United", "Manchester Utd"]),
    ("liverpool", "ليفربول", ["ليفربول", "Liverpool", "Liverpool FC"]),
    ("chelsea", "تشيلسي", ["تشيلسي", "Chelsea", "Chelsea FC"]),
    ("tottenham", "توتنهام", ["توتنهام", "Tottenham", "Tottenham Hotspur", "Spurs"]),
    ("real-madrid", "ريال مدريد", ["ريال مدريد", "Real Madrid", "Real Madrid CF"]),
    ("barcelona", "برشلونة", ["برشلونة", "Barcelona", "FC Barcelona"]),
    ("atletico-madrid", "أتلتيكو مدريد", ["أتلتيكو مدريد", "اتلتيكو مدريد", "Atlético", "Atlético Madrid", "Atletico Madrid", "Atlético de Madrid"]),
    ("bayern", "بايرن ميونخ", ["بايرن ميونخ", "بايرن ميونيخ", "بايرن", "Bayern", "Bayern Munich", "FC Bayern", "Bayern München"]),
    ("dortmund", "بوروسيا دورتموند", ["بوروسيا دورتموند", "دورتموند", "Borussia Dortmund", "Dortmund", "BVB"]),
    ("juventus", "يوفنتوس", ["يوفنتوس", "Juventus", "Juve"]),
    ("inter", "إنتر ميلان", ["إنتر", "إنتر ميلان", "انتر ميلان", "Inter", "Inter Milan", "Internazionale", "Inter Milano"]),
    ("milan", "ميلان", ["ميلان", "ميلانو", "Milan", "AC Milan", "A.C. Milan"]),
    ("napoli", "نابولي", ["نابولي", "Napoli", "SSC Napoli"]),
    ("psg", "باريس سان جيرمان", ["باريس سان جيرمان", "PSG", "Paris Saint-Germain", "Paris SG", "Paris Saint Germain"]),
]


CLUB_AR = {'manchester city': 'مانشستر سيتي', 'man city': 'مانشستر سيتي', 'man. city': 'مانشستر سيتي', 'manchester united': 'مانشستر يونايتد', 'man utd': 'مانشستر يونايتد', 'man united': 'مانشستر يونايتد', 'manchester utd': 'مانشستر يونايتد', 'liverpool': 'ليفربول', 'liverpool fc': 'ليفربول', 'chelsea': 'تشيلسي', 'chelsea fc': 'تشيلسي', 'arsenal': 'أرسنال', 'arsenal fc': 'أرسنال', 'tottenham': 'توتنهام', 'tottenham hotspur': 'توتنهام', 'spurs': 'توتنهام', 'real madrid': 'ريال مدريد', 'real madrid cf': 'ريال مدريد', 'barcelona': 'برشلونة', 'fc barcelona': 'برشلونة', 'atletico': 'أتلتيكو مدريد', 'atletico madrid': 'أتلتيكو مدريد', 'atletico de madrid': 'أتلتيكو مدريد', 'bayern': 'بايرن ميونخ', 'bayern munich': 'بايرن ميونخ', 'fc bayern': 'بايرن ميونخ', 'bayern munchen': 'بايرن ميونخ', 'borussia dortmund': 'بوروسيا دورتموند', 'dortmund': 'بوروسيا دورتموند', 'bvb': 'بوروسيا دورتموند', 'juventus': 'يوفنتوس', 'juve': 'يوفنتوس', 'inter': 'إنتر ميلان', 'inter milan': 'إنتر ميلان', 'internazionale': 'إنتر ميلان', 'inter milano': 'إنتر ميلان', 'milan': 'ميلان', 'ac milan': 'ميلان', 'napoli': 'نابولي', 'ssc napoli': 'نابولي', 'psg': 'باريس سان جيرمان', 'paris saint germain': 'باريس سان جيرمان', 'paris saint-germain': 'باريس سان جيرمان', 'al ahly': 'الأهلي', 'al-ahly': 'الأهلي', 'zamalek': 'الزمالك', 'pyramids': 'بيراميدز', 'pyramids fc': 'بيراميدز'}


def load_player_ar():
    """English player name -> Arabic, checked against the Arabic Wikipedia
    article's own langlink plus a Wikidata occupation check (footballer).
    A name missing here stays in Latin on purpose."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site", "player-ar.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def load_club_ar():
    """English club name -> Arabic, from the shared map the site ships."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site", "club-ar.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return CLUB_AR


def team_alias_map():
    """Arabic club name (and every alias) -> the English names the feeds use."""
    out = {}
    for slug, name, aliases in BIG_TEAMS:
        group = [name] + list(aliases)
        for a in group:
            out.setdefault(norm(a), group)
    return out


def norm(s):
    return (s or "").strip().replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").lower()


def slugify(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s or "player"


# A national team is never a player's club. The Nations League leaders block
# carries a country in its team field (correct for that competition, wrong the
# moment it is reused as a club), so the value stays available for the leaders
# display but is never shown as a club on a player page.
COUNTRY_TEAMS = {c.lower() for c in [
    "Albania","Algeria","Andorra","Angola","Argentina","Armenia","Australia","Austria","Azerbaijan",
    "Belarus","Belgium","Bolivia","Bosnia-Herzegovina","Bosnia and Herzegovina","Brazil","Bulgaria",
    "Burkina Faso","Cameroon","Canada","Cape Verde","Chile","China","Colombia","Congo","Costa Rica",
    "Croatia","Cyprus","Czech Republic","Czechia","Denmark","Ecuador","Egypt","England","Estonia",
    "Faroe Islands","Finland","France","Georgia","Germany","Ghana","Greece","Guinea","Honduras",
    "Hungary","Iceland","Iran","Iraq","Ireland","Republic of Ireland","Israel","Italy","Ivory Coast",
    "Jamaica","Japan","Kazakhstan","Kenya","Kosovo","Latvia","Lebanon","Lithuania","Luxembourg",
    "Mali","Malta","Mexico","Moldova","Montenegro","Morocco","Mozambique","Netherlands","New Zealand",
    "Nigeria","North Macedonia","Northern Ireland","Norway","Panama","Paraguay","Peru","Poland",
    "Portugal","Qatar","Romania","Russia","Saudi Arabia","Scotland","Senegal","Serbia","Slovakia",
    "Slovenia","South Africa","South Korea","Spain","Sweden","Switzerland","Tunisia","Turkey",
    "Ukraine","United States","USA","Uruguay","Uzbekistan","Venezuela","Wales","Zambia","Zimbabwe",
]}


def is_country_team(name):
    t = (name or "").strip().lower()
    if not t:
        return False
    if "national" in t:
        return True
    return t in COUNTRY_TEAMS


def display_club(teams):
    """The first real club in a player's team list, or '' when every value is a
    national team. Never invents a club."""
    for t in teams or []:
        if not is_country_team(t):
            return t
    return ""


# Clubs confirmed for a player against a second independent source (Wikidata,
# matched to his own English Wikipedia article). The leaders feed carries a
# national team for these players because their row comes from the Nations
# League block, so the confirmed club is used on the player page instead.
# Only players whose second source agrees are listed here; a disagreement
# leaves the player with no club rather than a guess.
VERIFIED_CLUB = {
    "Florian Wirtz": "Liverpool",
    "Rasmus Højlund": "Napoli",
    "Troy Parrott": "Real Betis",
    "Dor Peretz": "Maccabi Tel Aviv",
    "João Félix": "Al-Nassr",
    "Lamine Yamal": "Barcelona",
    "Danijel Sturm": "Slavia Prague",
    "Danijel Šturm": "Slavia Prague",
    "Áki Debes Samuelsen": "Mjällby",
    "Artem Kontsevoy": "Maxline Vitebsk",
}


def collect_players(data):
    """name -> {'teams': [...], 'first_league': str} preserving data order."""
    players = {}
    for league, cats in (data.get("leaders") or {}).items():
        for _label, items in (cats or {}).items():
            for p in items or []:
                nm = (p.get("name") or "").strip()
                if not nm:
                    continue
                e = players.setdefault(nm, {"teams": [], "first_league": league, "values": 0})
                t = (p.get("team") or "").strip()
                if t and t not in e["teams"]:
                    e["teams"].append(t)
                if p.get("value") not in (None, ""):
                    e["values"] += 1
    return players


def drop_thin(players):
    """Keep only players the site has real data for: a team and at least one
    leader value. A name with nothing behind it is not worth a URL."""
    thin = [n for n, e in players.items() if not e["teams"] or not e["values"]]
    for n in thin:
        players.pop(n)
    if thin:
        print("skipped thin (no team or no value): %d" % len(thin))
        for n in thin[:20]:
            print("  -", n)
    return players


# Entries whose numbers failed verification against current provider data
# (FBref 2026-2027) are withheld, not published. Haaland Nations League row:
# site lists 8 goals, FBref 2026-27 NL shows 6 in 6 (checked 25-11-2026).
WITHHOLD = {
    "Erling Haaland": ["دوري الأمم الأوروبية"],
}


PLAYER_AR = load_player_ar()


def render_page(name, slug, big_teams_json, team="", aliases=None):
    ar = PLAYER_AR.get(name, "")
    name_h1 = ar or name
    name_title = (ar + " (" + name + ")") if ar else name
    player_json = json.dumps(
        {"name": name, "nameAr": ar, "slug": slug, "hide": WITHHOLD.get(name, []),
         "club": team or "",
         "teamAliases": sorted({a for a in (aliases or []) if a})},
        ensure_ascii=False)
    esc_name = name.replace("{", "{{").replace("}", "}}")
    ld = {"@context": "https://schema.org", "@type": "Person", "name": name_h1,
          "alternateName": name,
          "url": "%s/players/%s.html" % (SITE, slug)}
    if team:
        ld["affiliation"] = {"@type": "SportsTeam", "name": team}
    player_ld = json.dumps(ld, ensure_ascii=False, separators=(",", ":"))
    return PAGE.format(
        name=esc_name,
        name_h1=name_h1.replace("{", "{{").replace("}", "}}"),
        name_title=name_title.replace("{", "{{").replace("}", "}}"),
        name_lat_block=('' if not ar else '<div class="name-lat" dir="ltr" style="font-size:.5em;font-weight:600;opacity:.62;margin-top:4px;text-align:right">' + esc_name + '</div>'),
        slug=slug,
        site=SITE,
        player_json=player_json,
        big_teams_json=big_teams_json,
        player_ld=player_ld,
        club_ar_json=json.dumps(load_club_ar(), ensure_ascii=False, separators=(",", ":")),
    )


def main():
    data_path = sys.argv[1] if len(sys.argv) > 1 else "site/data.json"
    with open(data_path, encoding="utf-8") as f:
        data = json.load(f)
    players = drop_thin(collect_players(data))

    slugs = {}
    used = set()
    for name in players:
        s = slugify(name)
        base, i = s, 2
        while s in used:
            s = f"{base}-{i}"
            i += 1
        used.add(s)
        slugs[name] = s

    ALIASES = team_alias_map()
    big = {norm(a): slug for slug, _n, aliases in BIG_TEAMS for a in aliases}
    big_json = json.dumps(big, ensure_ascii=False)

    os.makedirs("players", exist_ok=True)
    for name, slug in slugs.items():
        _teams = players[name]["teams"] or [""]
        _club = VERIFIED_CLUB.get(name) or display_club(_teams)
        _al = []
        for _t in _teams:
            if is_country_team(_t):
                continue
            _al.extend(ALIASES.get(norm(_t), [_t]))
        html = render_page(name, slug, big_json, _club, _al)
        with open(os.path.join("players", slug + ".html"), "w", encoding="utf-8") as f:
            f.write(html)

    known = {norm(name): slug for name, slug in slugs.items()}
    with open(os.path.join("players", "index.html"), "w", encoding="utf-8") as f:
        f.write(INDEX.format(site=SITE, known_json=json.dumps(known, ensure_ascii=False)))
    print(f"wrote {len(slugs)} player pages + players/index.html (published={len(slugs)})")
    for n in list(slugs)[:5]:
        print(" ", slugs[n], "<-", n)


# Templates live in sibling files to keep this script readable.
_HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(_HERE, "player_page_template.html"), encoding="utf-8") as _f:
    PAGE = _f.read()
with open(os.path.join(_HERE, "players_index_template.html"), encoding="utf-8") as _f:
    INDEX = _f.read()


if __name__ == "__main__":
    main()
