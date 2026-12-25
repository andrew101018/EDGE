#!/usr/bin/env python3
"""Check every drawn string before anything is assembled.

    python3 preflight.py episode_20261225A.json          # draws every card, reports the beat that fails
    python3 preflight.py --batch out/voice_batch_20261225A.txt

Captions now draw through ar(), so a character the caption face lacks stops the render instead of
printing a box. That is right, and it moves the failure to the last step - a film built around a
caption that cannot be drawn. This runs the same card functions the build runs, and the caption face
over every spoken line, in about a second. A caption that will fail should fail while there is time
to rewrite it, not at 19:20.

The spoken line and the caption are the same string, so the batch check is the caption check.
"""
import json
import os
import sys
import tempfile

import render as R


def check_batch(path):
    bad = []
    lines = 0
    with open(path, encoding="utf-8") as f:
        for n, raw in enumerate(f, 1):
            if not raw.strip():
                continue
            parts = raw.rstrip("\n").split("\t")
            text = parts[1] if len(parts) > 1 else parts[0]
            lines += 1
            miss = R.missing_glyphs(text, R.F_CAP)
            if miss:
                bad.append((parts[0].strip(), miss, text))
    return lines, bad


def check_episode(path):
    ep = json.load(open(path, encoding="utf-8"))
    bad = []
    work = tempfile.mkdtemp(prefix="edgepreflight-")
    for i, b in enumerate(ep.get("beats") or [], 1):
        fn = R.CARDS.get(b.get("card"))
        if fn is None:
            bad.append((i, b.get("card"), ["no such card"], ""))
            continue
        try:
            fn(**dict(b.get("args") or {})).save(os.path.join(work, "%02d.png" % i))
        except SystemExit as e:
            bad.append((i, b.get("card"), ["see message"], str(e)))
        except TypeError as e:
            bad.append((i, b.get("card"), ["bad args"], str(e)))
    return len(ep.get("beats") or []), bad


def main():
    args = sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    if args[0] == "--batch":
        n, bad = check_batch(args[1])
        what = "spoken lines"
    else:
        n, bad = check_episode(args[0])
        what = "beats drawn"
    for item in bad:
        print("FAIL %s: cannot draw %s  %s" % (item[0], ", ".join(map(repr, item[1])), item[2][:160]))
    print("%d %s checked, %d failed" % (n, what, len(bad)))
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
