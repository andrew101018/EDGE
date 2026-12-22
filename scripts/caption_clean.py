#!/usr/bin/env python3
"""Collapse duplicated hashtags in a post caption before it is published.

Usage:
    python3 scripts/caption_clean.py "caption text"
    printf '%s' "$CAPTION" | python3 scripts/caption_clean.py

Keeps the first occurrence of each hashtag (case-insensitive), drops later
repeats wherever they sit, and collapses runs such as #EDGE#EDGE#EDGE#EDGE.
Prints the cleaned caption on stdout. Exits 2 when the input is empty.
"""
import re
import sys

TAG = re.compile(r"#[^\s#]+")


def clean(text: str) -> str:
    seen = set()
    out = []
    last = 0
    for m in TAG.finditer(text):
        out.append(text[last:m.start()])
        tag = m.group(0)
        key = tag.casefold()
        if key not in seen:
            seen.add(key)
            out.append(tag)
        last = m.end()
    out.append(text[last:])
    s = "".join(out)
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def main() -> int:
    data = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else sys.stdin.read()
    if not data.strip():
        print("empty caption", file=sys.stderr)
        return 2
    print(clean(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
