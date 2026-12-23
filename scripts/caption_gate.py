#!/usr/bin/env python3
"""Refuse a caption whose tag line is missing, doubled, or whose body is repeated.

Usage:
  python3 scripts/caption_gate.py --text-file cap.txt --competition egyptian-league
  python3 scripts/caption_gate.py --text "$CAPTION" --competition egyptian-league
  python3 scripts/caption_gate.py --text-file cap.txt --brand-only

Exit 0 = the caption may be published. Exit 1 = it may not, with the reason on stderr.
Wire it in front of every publish step; a run that skips it is the defect.

Checks, in order:
  1. the expected tag line is present;
  2. it appears exactly once (missing and doubled are the same defect, Main 23 Dec);
  3. no hashtag in the tag line appears more than once anywhere in the caption;
  4. the body is not the same text twice in a row (the composer double-insert).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tags import tag_line  # noqa: E402


def fail(message):
    print("caption-gate: " + message, file=sys.stderr)
    raise SystemExit(1)


def check(text, expected):
    if not text or not text.strip():
        fail("caption is empty")
    text = text.replace("\\n", "\n").strip()

    count = text.count(expected)
    if count == 0:
        fail("tag line is missing. expected exactly: %r" % expected)
    if count > 1:
        fail("tag line appears %d times; expected exactly once: %r" % (count, expected))

    for tag in expected.split(" "):
        n = text.count(tag)
        if n > 1:
            fail("hashtag %r appears %d times" % (tag, n))

    body = text[: text.index(expected)].strip()
    for sep in ("\n", " "):
        for cut in range(20, len(body) // 2 + 1):
            head, rest = body[:cut], body[cut:]
            if head.strip() and rest.strip().startswith(head.strip()[: min(40, cut)]):
                if rest.replace(sep, "").strip() == head.replace(sep, "").strip():
                    fail("body is the same text twice in a row (composer double-insert)")
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--text")
    p.add_argument("--text-file", type=Path)
    p.add_argument("--competition")
    p.add_argument("--brand-only", action="store_true")
    p.add_argument("--extra", nargs="*", default=[])
    a = p.parse_args()

    if a.text is not None:
        text = a.text
    elif a.text_file:
        text = a.text_file.read_text(encoding="utf-8")
    else:
        fail("pass --text or --text-file")

    expected = tag_line(None if a.brand_only else a.competition, tuple(a.extra))
    check(text, expected)
    print("caption-gate: ok — %s" % expected)


if __name__ == "__main__":
    main()
