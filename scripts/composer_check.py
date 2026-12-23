#!/usr/bin/env python3
"""Compare a composer field's text against the caption it was filled from.

Browser composers (TikTok Studio, Threads) can insert the caption twice: the
value fill sets it, then a keystroke fallback types it again. On 23 Dec that
published an FPL TikTok caption with its tag tail doubled, and the same fault
was caught in the Threads composer only because the field length was read back.

Use it after filling a field and before pressing Post:

  python3 scripts/composer_check.py --expect-file cap.txt --actual-file field.txt
  python3 scripts/composer_check.py --expect-file cap.txt <<< "$FIELD_TEXT"

Exit 0 = the field holds exactly the caption. Exit 1 = it does not; do not post,
clear the field and fill it again in keystrokes mode.
"""
import argparse
import sys
from pathlib import Path


def normalise(text):
    return " ".join(text.replace("\\n", "\n").split())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expect-file", type=Path, required=True)
    p.add_argument("--actual-file", type=Path)
    a = p.parse_args()

    expected = normalise(a.expect_file.read_text(encoding="utf-8"))
    actual = normalise(
        a.actual_file.read_text(encoding="utf-8") if a.actual_file else sys.stdin.read()
    )

    if actual == expected:
        print("composer-check: ok — %d characters, one copy" % len(expected))
        return

    if actual == expected * 2 or actual.replace(" ", "") == (expected * 2).replace(" ", ""):
        print(
            "composer-check: FAIL — the caption is in the field twice "
            "(%d characters against %d). Do not post; clear the field and retype."
            % (len(actual), len(expected)),
            file=sys.stderr,
        )
        raise SystemExit(1)

    print(
        "composer-check: FAIL — the field does not match the caption "
        "(%d characters against %d)." % (len(actual), len(expected)),
        file=sys.stderr,
    )
    for i, (x, y) in enumerate(zip(expected, actual)):
        if x != y:
            print("  first difference at character %d: expected %r, found %r" % (i, x, y), file=sys.stderr)
            break
    raise SystemExit(1)


if __name__ == "__main__":
    main()
