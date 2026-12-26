#!/usr/bin/env python3
"""Refuse a feed whose stamp does not describe its content.

    python3 scripts/check_feed_stamps.py                     # checks the two feed branches
    python3 scripts/check_feed_stamps.py live:pl-tsdb.json   # or an explicit branch:file pair

generated_at is read as "how old is this data" by pl-home.js, pl-round.js and build_team_pages.py,
and they are right to read it that way: it is stamped when the producer builds the feed. Two ways it
can stop being true, and this checks both:

1. The file changed and the stamp did not. That is a hand edit, and it is what happened on 26 Dec 2026:
   a fixtures commit edited leagues-tsdb.json at 09:52 and left generated_at at 2026-12-25T07:44:31Z,
   so a file minutes old read as 33 hours old. Nothing failed, because nothing was looking.

2. The stamp is far older than the commit that carries it. A producer stamps when it starts building
   and pushes when it finishes, so a few minutes of lag is normal - the 17:05 push of a feed stamped
   16:59 is honest. Anything beyond a producer's longest run (twelve minutes) is not.

This runs from main on a schedule rather than from the feed branches, because a workflow triggered by
a push to a branch only runs if the workflow file exists on that branch, and live and live-leagues are
orphan branches carrying feed JSON and nothing else. A guard placed there would never fire, which is
the failure it exists to catch.

Exit 1 names the branch, the file, the stamp and the commit that broke it.
"""
import datetime
import json
import subprocess
import sys

DEFAULT = ['live:pl-tsdb.json', 'live-leagues:leagues-tsdb.json']
# A producer stamps when it starts building and pushes when it finishes. Twelve minutes is its
# timeout, so fifteen covers the worst honest case and still catches a stamp left a day behind.
SLACK_SECONDS = 900


def git(*args):
    return subprocess.run(['git'] + list(args), capture_output=True, text=True)


def stamp_of(rev):
    """(stamp, stamp_datetime) for the feed file at a revision, or (None, reason)."""
    blob = git('show', rev)
    if blob.returncode != 0:
        return None, 'cannot read %s' % rev
    try:
        stamp = (json.loads(blob.stdout) or {}).get('generated_at')
    except ValueError:
        return None, '%s is not JSON' % rev
    if not stamp:
        return None, '%s has no generated_at' % rev
    try:
        when = datetime.datetime.fromisoformat(str(stamp).replace('Z', '+00:00'))
    except ValueError:
        return None, '%s generated_at is not a timestamp: %r' % (rev, stamp)
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    return (stamp, when), None


def check(spec):
    branch, path = spec.split(':', 1)
    if git('fetch', '--depth', '3', 'origin', branch).returncode != 0:
        return None, 'cannot fetch origin/%s' % branch
    head = git('rev-parse', 'FETCH_HEAD').stdout.strip()
    parent = git('rev-parse', 'FETCH_HEAD^').stdout.strip()

    head_stamp, problem = stamp_of('%s:%s' % (head, path))
    if problem:
        return None, problem
    parent_stamp, problem = stamp_of('%s:%s' % (parent, path))
    if problem:
        parent_stamp = None  # first version of the file: nothing to compare against

    # 1. Did this commit touch the file, and if so did the stamp move with it?
    touched = git('diff', '--name-only', parent, head, '--', path).stdout.strip()
    if touched and parent_stamp and head_stamp[0] == parent_stamp[0]:
        return (branch, path, head_stamp[0], 'unchanged from the parent commit while the file changed'), None

    # 2. Is the stamp implausibly older than the commit carrying it?
    committed = git('log', '-1', '--format=%ct', head, '--', path).stdout.strip()
    if committed:
        when = datetime.datetime.fromtimestamp(int(committed), datetime.timezone.utc)
        lag = (when - head_stamp[1]).total_seconds()
        if lag > SLACK_SECONDS:
            return (branch, path, head_stamp[0],
                    'the commit carrying it is %d minutes newer' % (lag // 60)), None
        print('%s:%s ok - stamped %s, committed %s' % (
            branch, path, head_stamp[1].strftime('%d %b %H:%MZ'), when.strftime('%d %b %H:%MZ')))
    else:
        print('%s:%s ok - stamped %s' % (branch, path, head_stamp[1].strftime('%d %b %H:%MZ')))
    return None, None


def main(argv):
    failures = []
    for spec in (argv or DEFAULT):
        bad, problem = check(spec)
        if bad:
            failures.append(bad)
        elif problem:
            print('SKIP %s' % problem)
    if failures:
        for branch, path, stamp, why in failures:
            print('FAIL origin/%s:%s is stamped %s, but %s.' % (branch, path, stamp, why))
            print('     Every reader that asks this field for the age of the data is being told a lie.')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
