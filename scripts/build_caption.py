#!/usr/bin/env python3
"""Build the caption for one piece, per platform, and refuse it if the tags are wrong.

This is the step immediately before a dispatch. Nothing gets dispatched from a
hand-typed caption any more:

  python3 scripts/build_caption.py --body-file body.txt --competition egyptian-league \
      --platform telegram --out /tmp/cap.txt

  exit 0 -> /tmp/cap.txt holds exactly what goes into the workflow field
  exit 1 -> do not dispatch; the reason is on stderr

Platform shapes:
  telegram, facebook : one line, line breaks as the literal ' || ' (the workflows
                       turn that back into newlines)
  threads, instagram : real newlines, no ' || '
  youtube            : real newlines (description field)

Main, 23 Dec 2026: the gate belongs in the step immediately before the dispatch.
A run that would have failed in CI never leaves our side.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tags import tag_line, strip_trailing_tags  # noqa: E402
from caption_gate import check  # noqa: E402

PLATFORMS = ("telegram", "facebook", "threads", "instagram", "youtube")
PIPE_STYLE = ("telegram", "facebook")


def build(body, competition, extra, platform):
    body = strip_trailing_tags(body).strip()
    line = tag_line(competition, tuple(extra))
    sep = " || " if platform in PIPE_STYLE else "\n"
    return sep.join([body.replace("\n", sep), line])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--body-file", type=Path, required=True)
    p.add_argument("--platform", required=True, choices=PLATFORMS)
    p.add_argument("--competition")
    p.add_argument("--brand-only", action="store_true")
    p.add_argument("--extra", nargs="*", default=[])
    p.add_argument("--out", type=Path)
    a = p.parse_args()

    body = a.body_file.read_text(encoding="utf-8")
    competition = None if a.brand_only else a.competition
    try:
        caption = build(body, competition, a.extra, a.platform)
        expected = tag_line(competition, tuple(a.extra))
    except KeyError as e:
        print("caption-gate: " + str(e).strip('"'), file=sys.stderr)
        raise SystemExit(1)
    check(caption, expected)

    if a.out:
        a.out.write_text(caption, encoding="utf-8")
    print("caption-gate: ok — %s; %d characters for %s" % (expected, len(caption), a.platform))
    if not a.out:
        print(caption)


if __name__ == "__main__":
    main()
