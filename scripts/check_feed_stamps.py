#!/usr/bin/env python3
"""Refuse a feed commit that changes the data without advancing generated_at.

    python3 scripts/check_feed_stamps.py <feed.json> [<feed.json> ...]

Run on a push to the live or live-leagues branch. For each feed file the push modified, compare its
generated_at with the version in the parent commit: if the file changed and the stamp did not, the
stamp now describes an older file than the one on disk, and every reader that treats generated_at as
"how old is this data" is being told a lie that looks like a fact.

That is exactly what happened on 26 Dec 2026: a fixtures commit edited leagues-tsdb.json at 09:52 and
left generated_at at 2026-12-25T07:44:31Z, so the file read as 33 hours old while it was minutes old.
It is the same shape as the shallow-clone check that could not see its input: the field answers
confidently either way.

Exit 1 names the file and both stamps. Nothing here rewrites anything.
"""
import json
import subprocess
import sys


def read_stamp(text):
    try:
        return (json.loads(text) or {}).get('generated_at')
    except ValueError:
        return None


def previous_version(path):
    """The file as it was in the parent commit, or None when there is no parent (a first push)."""
    try:
        return subprocess.run(['git', 'show', 'HEAD^:%s' % path],
                              capture_output=True, text=True, check=True).stdout
    except subprocess.CalledProcessError:
        return None


def changed_in_this_push(path):
    try:
        out = subprocess.run(['git', 'diff', '--name-only', 'HEAD^', 'HEAD'],
                             capture_output=True, text=True, check=True).stdout
    except subprocess.CalledProcessError:
        return False
    return path in out.splitlines()


def main(paths):
    bad = []
    for path in paths:
        if not changed_in_this_push(path):
            print('%s: unchanged in this push' % path)
            continue
        before = previous_version(path)
        if before is None:
            print('%s: no parent commit to compare against; skipping' % path)
            continue
        old = read_stamp(before)
        try:
            with open(path, encoding='utf-8') as f:
                new = read_stamp(f.read())
        except OSError as e:
            bad.append((path, old, 'unreadable: %s' % e))
            continue
        if new == old:
            bad.append((path, old, new))
            continue
        print('%s: generated_at %s -> %s' % (path, old, new))
    if bad:
        for path, old, new in bad:
            print('FAIL %s changed but generated_at did not advance (was %r, still %r)' % (path, old, new))
        print('A reader that treats generated_at as the age of the data is being given a number that is not this file\'s age.')
        return 1
    return 0


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
