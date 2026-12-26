#!/usr/bin/env python3
"""Pre-fill caption gate for EDGE.

Run this on the EXACT caption string that is about to be written to a platform,
before the fill or the dispatch. It blocks (exit 1) instead of letting the
caption through when:

  1. a hashtag appears more than once in the caption;
  2. a hashtag is not separated from the text before it by a space, which is
     the glued "#إيدج#كأس" shape the TikTok editor produced on 24 and 25 Dec;
  3. an Arabic-Indic or Eastern Arabic digit appears (EDGE uses Western digits
     only; بالمصدر is not covered by this gate).

Usage:
  python3 scripts/caption_gate.py --text "the caption"
  printf '%s' "$CAPTION" | python3 scripts/caption_gate.py
  python3 scripts/caption_gate.py --file caption.txt
Exit 0 clean, exit 1 blocked with the reason printed.
"""
import argparse
import re
import sys

HASHTAG = re.compile(r"#([^\s#]+)")
GLUED = re.compile(r"\S#")
ARABIC_INDIC = re.compile("[\u0660-\u0669\u06F0-\u06F9]")


def check(text):
    problems = []
    # Captions travel as single-line fields with the two characters backslash-n
    # standing for a newline; the platform turns them into real line breaks, so
    # they count as whitespace for the glue check too.
    text = text.replace("\\n", "\n")
    tags = HASHTAG.findall(text)
    seen = {}
    for tag in tags:
        seen[tag] = seen.get(tag, 0) + 1
    dupes = sorted(t for t, n in seen.items() if n > 1)
    if dupes:
        problems.append(
            "duplicated hashtag (%d occurrences): %s"
            % (max(seen[t] for t in dupes), " ".join(dupes))
        )
    glued = GLUED.search(text)
    if glued:
        start = max(0, glued.start() - 15)
        problems.append(
            "hashtag glued to what precedes it, no space: ...%s..."
            % text[start:glued.start() + 2].replace("\n", " ")
        )
    digits = ARABIC_INDIC.findall(text)
    if digits:
        problems.append(
            "Arabic-Indic digits present (%d): %s" % (len(digits), "".join(digits))
        )
    return problems, len(tags)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text")
    ap.add_argument("--file")
    ap.add_argument(
        "--allow-tags",
        type=int,
        default=None,
        help="expected number of hashtags; any other count blocks the caption",
    )
    args = ap.parse_args()

    if args.text is not None:
        text = args.text
    elif args.file:
        with open(args.file, encoding="utf-8") as fh:
            text = fh.read()
    else:
        text = sys.stdin.read()

    problems, count = check(text)
    if args.allow_tags is not None and count != args.allow_tags:
        problems.append("hashtag count %d, expected %d" % (count, args.allow_tags))

    if problems:
        print("BLOCKED: this caption does not go to the fill.")
        for p in problems:
            print(" - " + p)
        return 1
    print("OK: %d hashtag(s), none duplicated, none glued, Western digits only." % count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
