# -*- coding: utf-8 -*-
"""Every club the feeds can put on the page must have an Arabic name in site/club-ar.json.

The site never shows an empty club: club-names.js returns the English name when its
map has no entry, so a missing name is not a blank, it is an English word sitting in
an Arabic sentence. This test is the guard for that hole, and its failure is the
useful state: a red line here names the club that needs a name, and nobody invents
one to make it green.

Offline on purpose. Club names come from the two feed branches as they sit in this
clone (`git show <branch>:<file>`), or from JSON files passed on the command line:

    git fetch --depth 1 origin live live-leagues
    python3 test_club_names.py                      # both branches
    python3 test_club_names.py pl-tsdb.json lg.json # explicit files

The lookup mirrors arClub() in club-names.js exactly: fold the Turkish letters,
decompose, drop combining marks, turn anything that is not a letter or digit into a
space, lowercase, then look the key up in the base map inside club-names.js merged
with site/club-ar.json (the JSON file wins, as it does in the browser).
"""
import json
import os
import re
import subprocess
import sys
import unicodedata

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE_MAP = os.path.join(ROOT, "site", "club-ar.json")
BASE_MAP = os.path.join(ROOT, "club-names.js")
CARD_NAMES = os.path.join(ROOT, "tools", "team_ar.json")

# branch:file pairs, in the order the page meets them
BRANCH_SOURCES = [
    ("live-leagues", "leagues-tsdb.json"),
    ("live", "pl-tsdb.json"),
]

FOLD = (("ı", "i"), ("ş", "s"), ("ğ", "g"), ("ö", "o"), ("ü", "u"), ("ç", "c"))


def site_key(name):
    """The key arClub() in club-names.js builds for a club name."""
    s = str(name or "").lower()
    for a, b in FOLD:
        s = s.replace(a, b)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def base_map():
    """CLUB_AR as written in club-names.js, so the test and the browser cannot drift."""
    with open(BASE_MAP, encoding="utf-8") as f:
        js = f.read()
    m = re.search(r"const\s+CLUB_AR\s*=\s*(\{.*?\});", js, re.S)
    if not m:
        raise SystemExit("FAIL: could not find `const CLUB_AR = {...};` in club-names.js")
    return json.loads(m.group(1))


def site_map():
    merged = base_map()
    with open(SITE_MAP, encoding="utf-8") as f:
        merged.update(json.load(f))
    return merged


def card_names():
    try:
        with open(CARD_NAMES, encoding="utf-8") as f:
            return {k: v for k, v in json.load(f).items() if not k.startswith("_")}
    except (OSError, ValueError):
        return {}


def clubs_from(obj):
    """Every home/away a feed file carries."""
    names = set()

    def walk(o):
        if isinstance(o, dict):
            for k in ("home", "away"):
                if isinstance(o.get(k), str) and o[k].strip():
                    names.add(o[k].strip())
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(obj)
    return names


def from_branch(branch, path):
    """The feed file as this clone has it: local branch first, then the remote-tracking one."""
    for ref in (branch, "origin/" + branch):
        try:
            raw = subprocess.run(
                ["git", "-C", ROOT, "show", "%s:%s" % (ref, path)],
                check=True, capture_output=True, timeout=30,
            ).stdout
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
            continue
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError:
            continue
    return None


def main(argv):
    maps = site_map()
    known_ar = card_names()
    problems = []
    total = 0
    sources = 0

    for path in argv:
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            print("FAIL: cannot read %s (%s)" % (path, e))
            return 2
        names = clubs_from(data)
        sources += 1
        total += len(names)
        for n in sorted(names):
            if site_key(n) not in maps:
                problems.append((n, os.path.basename(path)))

    if not argv:
        for branch, path in BRANCH_SOURCES:
            data = from_branch(branch, path)
            if data is None:
                print("note: %s:%s not in this clone (git fetch --depth 1 origin %s)" % (branch, path, branch))
                continue
            names = clubs_from(data)
            sources += 1
            total += len(names)
            for n in sorted(names):
                if site_key(n) not in maps:
                    problems.append((n, "%s:%s" % (branch, path)))

    if sources == 0:
        print("FAIL: no feed data read, so nothing was checked. Fetch the branches first:")
        print("      git fetch --depth 1 origin live live-leagues")
        return 2

    if problems:
        print("%d club name(s) missing from site/club-ar.json:" % len(problems))
        for name, where in problems:
            ar = known_ar.get(name)
            if ar:
                print("  MISSING  %s  [%s]  — Arabic name known in tools/team_ar.json: %s" % (name, where, ar))
            else:
                print("  MISSING  %s  [%s]  — no Arabic name known anywhere" % (name, where))
        print()
        print("Add each name to site/club-ar.json, keyed by its English spelling lowercased.")
        print("Do not invent a name to get a green run: leave it red and confirm the Arabic first.")
        return 1

    print("ok: %d club names from %d source(s) all resolve in site/club-ar.json" % (total, sources))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
