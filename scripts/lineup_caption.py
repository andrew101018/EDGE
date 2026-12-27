#!/usr/bin/env python3
"""Build a lineup-card caption that always carries the league and both clubs.

Usage:
  python3 scripts/lineup_caption.py card.json --league '#البريميرليج' [--breaks newline|pipe]

Why this exists (Main, 27 Dec 16:43): Andrew's rule of 28 November is
«لما تنزل التشكيل تعمل هاشتاج للدوري وللناديين» — every lineup post carries a
hashtag for the competition and one for each club. A rule kept in a brief is a
rule an afternoon can lose; a rule kept here cannot, because the caption is
generated and the tags are appended from the fixture's own names.

The card JSON is the same file the renderer takes: competition, kickoff, note,
home.name, away.name. The club tags come from those names, never typed by hand.
--breaks pipe emits ' || ' between lines, which is what tg-post.yml and
tg-lineup.yml turn into line breaks; newline (the default) is for the platforms
that take real newlines.
"""
import argparse
import json
import re
import sys
import unicodedata

ARABIC_INDIC = re.compile("[\u0660-\u0669\u06F0-\u06F9]")


def fail(message):
    raise SystemExit(message)


def clean(value, label):
    if not isinstance(value, str) or not value.strip():
        fail(f"{label} is required in the card json")
    return unicodedata.normalize("NFC", value.strip())


def club_tag(name):
    # «كوفنتري سيتي» -> #كوفنتري_سيتي, «البنك الأهلي» -> #البنك_الأهلي
    return "#" + "_".join(part for part in name.split() if part)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("fixture")
    ap.add_argument("--league", required=True, help="the competition hashtag, e.g. '#البريميرليج'")
    ap.add_argument("--breaks", default="newline", choices=("newline", "pipe"))
    ap.add_argument("--title", default="تشكيل", help="first line's lead word")
    args = ap.parse_args()

    spec = json.load(open(args.fixture, encoding="utf-8"))
    home = clean((spec.get("home") or {}).get("name"), "home.name")
    away = clean((spec.get("away") or {}).get("name"), "away.name")
    comp = clean(spec.get("competition"), "competition")
    kickoff = clean(spec.get("kickoff"), "kickoff")
    note = clean(spec.get("note") or "بحسب إعلان النادي", "note")

    league = args.league.strip()
    if not league.startswith("#") or " " in league:
        fail("--league must be a single hashtag, e.g. '#الدوري_المصري'")

    tags = [league, club_tag(home), club_tag(away)]
    if len(set(tags)) != 3:
        fail("the league tag and the two club tags must be three different tags")

    lines = [
        f"{args.title} {home} و{away}",
        comp,
        f"{kickoff} بتوقيت القاهرة",
        note,
        " ".join(tags),
    ]
    text = "\n".join(lines)

    # The check is a step, not a resolution: scan the exact string that is about to
    # be sent, never the draft in memory.
    if ARABIC_INDIC.search(text):
        fail("Arabic-Indic digits in the caption; rewrite with Western digits")
    if "#" not in lines[-1] or lines[-1].count("#") != 3:
        fail("the hashtag line must carry exactly three tags")

    sep = " || " if args.breaks == "pipe" else "\n"
    sys.stdout.write(sep.join(lines))


if __name__ == "__main__":
    main()
