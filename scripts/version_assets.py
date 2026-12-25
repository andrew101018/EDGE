#!/usr/bin/env python3
"""EDGE - version_assets.py

Pin every browser-cached script and stylesheet to a hash of its own content.

index.html and its siblings pinned each asset with a hand-maintained ?v=NN. On 25 Dec a change to
app-matches.js shipped with the pin still at 32, so a browser that had already loaded the old file
kept it: the change was live in the repository and invisible to the visitor. A pin that a person
has to remember is a pin that goes stale exactly when something has changed.

The pin is now the first eight characters of the file's own sha256. Change the file and the pin
changes with it; change nothing and this script writes nothing. It is idempotent, so the workflow
that runs it on every push to main cannot loop.

Usage: python3 scripts/version_assets.py [--check]
  --check  exit 1 if any pin is stale, without rewriting anything
"""
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ["index.html", "round.html", "egypt.html", "site/index.html"]
PIN = re.compile(r'([A-Za-z0-9_./-]+\.(?:js|css))\?v=[0-9A-Za-z]+')


def digest(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:8]


def repin(text, page):
    def repl(m):
        rel = m.group(1)
        target = os.path.join(ROOT, os.path.dirname(page), rel)
        if not os.path.exists(target):
            return m.group(0)
        return "%s?v=%s" % (rel, digest(target))
    return PIN.sub(repl, text)


def main():
    check = "--check" in sys.argv[1:]
    stale, written = [], []
    for page in PAGES:
        path = os.path.join(ROOT, page)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            before = f.read()
        after = repin(before, page)
        if after == before:
            continue
        stale.append(page)
        if not check:
            with open(path, "w", encoding="utf-8") as f:
                f.write(after)
            written.append(page)
    if check:
        if stale:
            print("stale pins: %s" % ", ".join(stale))
            return 1
        print("all pins current")
        return 0
    print("repinned: %s" % (", ".join(written) or "nothing to change"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
