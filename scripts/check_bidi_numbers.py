#!/usr/bin/env python3
"""Fail when a number shape that flips in Arabic is left unwrapped on a built page.

Set by main on 30 December 2026, after the third time the same family of bug reached a reader:

  1. the cover generator reversed the word order (no direction mark),
  2. libass drew left-to-right with no RLM,
  3. the article builder wrapped scorelines and stoppage minutes but not season ranges, so
     89 pages showed «96-1995» to anyone reading a season.

The rule that came out of it is a rule about the page, not about the code: any tool that puts
a number or a range into Arabic text has to enumerate every shape that flips — scores,
minutes, seasons, dates, percentages, ratios — not the two shapes somebody measured. So this
check reads the built HTML and looks for those shapes in running text that is not inside a
`<bdi dir="ltr">` run.

Run from the repo root:

    python3 scripts/check_bidi_numbers.py                 # articles/*.html
    python3 scripts/check_bidi_numbers.py path [path...]   # any pages
    python3 scripts/check_bidi_numbers.py --list           # report, exit 0
"""
import glob
import os
import re
import sys

WRAPPED = '<bdi dir="ltr" style="white-space:nowrap">'

# Each shape that reads backwards inside an Arabic paragraph when it is not an LTR run.
# The lookarounds are the part that took the longest: without them 2026-12-23 is read as a
# season at its first hyphen, and 4-4-2 as a score at its first pair.
PATTERNS = (
    ("date", re.compile(r"(?<![\d-])\d{4}-\d{2}-\d{2}(?![\d-])")),
    ("season", re.compile(r"(?<![\d\u2013/-])\d{4}\s*[-\u2013]\s*\d{2,4}(?![\d\u2013/-])")),
    ("minute", re.compile(r"\d+\+\d+")),
    ("score", re.compile(r"(?<![\d\u2013-])\d{1,2}\s*[-\u2013]\s*\d{1,2}(?![\d\u2013-])")),
    ("percent", re.compile(r"\d+(?:[.,]\d+)?\s*%")),
    # a ratio or a kickoff time is digits against digits with no space: 21:30, 1:0. A colon with a
    # space after it is prose punctuation — "2003/04: 38 ماتش" is a title, not a ratio.
    ("ratio", re.compile(r"(?<![\d:])\d{1,3}:\d{1,3}(?![\d:])")),
)

# <title> is plain text: no element can go inside it, so a score there cannot be wrapped and
# is not a fault this check can fix. It is skipped with the script and style blocks.
SKIP_BLOCK = re.compile(r"<(script|style|title)\b[^>]*>.*?</\1>", re.S | re.I)
# A meta description can carry a bdi run inside its content attribute, and a ">" inside that
# value ends a tag early, leaving the markup looking like running text. Attributes are never
# read as a paragraph, so they go first.
ATTR_VALUE = re.compile(r'=\s*"[^"]*"|=\s*\'[^\']*\'')
TAG = re.compile(r"<[^>]+>")
ARABIC = re.compile(r"[\u0600-\u06FF]")
# A page can already have forced a run left-to-right without a bdi: the score cells in a
# results block carry dir="ltr" on their own span. Both spellings count as wrapped.
LTR_ATTR = re.compile(r'dir\s*=\s*["\']ltr["\']|direction\s*:\s*ltr|unicode-bidi\s*:\s*(?:isolate|embed)', re.I)
VOID = {"br", "img", "hr", "meta", "link", "input", "source"}


def text_runs(html):
    """Every stretch of running text that is not inside a bdi run.

    Yields (offset, text). <script> and <style> are dropped whole: their contents are JSON-LD,
    CSS and javascript, none of it read as a paragraph, and 2026-12-23 in a stylesheet is not a
    date the reader meets.
    """
    html = SKIP_BLOCK.sub(lambda m: " " * len(m.group(0)), html)
    stack = []          # names of open elements that force left-to-right
    pos = 0
    for m in TAG.finditer(html):
        chunk = ATTR_VALUE.sub(lambda x: " " * len(x.group(0)), html[pos:m.start()])
        if chunk and not stack and ARABIC.search(chunk):
            yield m.start() - len(chunk), chunk
        tag = m.group(0)
        low = tag.lower()
        if low.startswith("</"):
            name = low[2:].split()[0].rstrip(">") if len(low) > 2 else ""
            while stack:
                if stack.pop() == name:
                    break
        elif not low.endswith("/>") and LTR_ATTR.search(tag):
            name = low[1:].split()[0].rstrip(">")
            if name not in VOID:
                stack.append(name)
        pos = m.end()
    tail = ATTR_VALUE.sub(lambda x: " " * len(x.group(0)), html[pos:])
    if tail and not stack and ARABIC.search(tail):
        yield pos, tail


def findings(html):
    for offset, chunk in text_runs(html):
        for name, rx in PATTERNS:
            for m in rx.finditer(chunk):
                start = offset + m.start()
                snippet = html[max(0, start - 45):start + len(m.group(0)) + 45]
                snippet = re.sub(r"\s+", " ", snippet).strip()
                yield name, m.group(0), snippet


def main(argv):
    listing = "--list" in argv
    paths = [a for a in argv if not a.startswith("--")]
    if not paths:
        paths = sorted(glob.glob("articles/*.html"))
    bad = 0
    for path in paths:
        try:
            html = open(path, encoding="utf-8").read()
        except OSError as exc:
            print("cannot read %s: %s" % (path, exc), file=sys.stderr)
            bad += 1
            continue
        hits = list(findings(html))
        for name, value, snippet in hits:
            print("%s: %s not in an LTR run: %r -- %s" % (path, name, value, snippet), file=sys.stderr)
        if hits:
            bad += 1
    if bad:
        print("%d page(s) carry a number shape that reads backwards in Arabic" % bad, file=sys.stderr)
        return 0 if listing else 1
    print("bidi numbers ok: %d page(s) checked, every score, minute, season, date, percentage and ratio sits in an LTR run" % len(paths))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
