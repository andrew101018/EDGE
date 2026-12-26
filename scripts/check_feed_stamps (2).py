#!/usr/bin/env python3
"""Refuse a feed whose committed content is newer than the stamp that describes it.

    python3 scripts/check_feed_stamps.py                     # checks the two feed branches
    python3 scripts/check_feed_stamps.py live:pl-tsdb.json   # or an explicit branch:file pair

generated_at is read as "how old is this data" by pl-home.js, pl-round.js and build_team_pages.py,
and they are right to read it that way: it is stamped when the producer writes the feed. So the stamp
must be at least as new as the last commit that touched the file. When it is not, the file is older
than it claims, and every reader is given a confident number that is wrong.

That happened on 26 Dec 2026: a fixtures commit edited leagues-tsdb.json at 09:52 and left
generated_at at 2026-12-25T07:44:31Z, so a file minutes old read as 33 hours old. Nothing failed,
because nothing was looking. This is the same shape as a shallow clone where `git log -1 -- index.html`
names the newest commit of any kind instead of the file's last writer: the check answers confidently
whether or not it can see its input.

This runs from main on a schedule, not from the feed branches: a workflow triggered by a push to a
branch only runs if that workflow file exists on the branch, and live and live-leagues are orphan
branches that carry feed JSON and nothing else. A guard placed there would never fire.

Exit 1 names the branch, the file, the stamp and the commit that broke it.
"""
import datetime
import json
import re
import subprocess
import sys

DEFAULT = ['live:pl-tsdb.json', 'live-leagues:leagues-tsdb.json']
# A publish commits its file within seconds of stamping it; a minute of slack absorbs runner skew.
SLACK_SECONDS = 300


def git(*args, **kw):
    return subprocess.run(['git'] + list(args), capture_output=True, text=True, **kw)


def fetch(branch):
    if git('fetch', '--depth', '2', 'origin', branch).returncode != 0:
        raise SystemExit('cannot fetch origin/%s' % branch)
    return git('rev-parse', 'FETCH_HEAD').stdout.strip()


def check(spec):
    branch, path = spec.split(':', 1)
    sha = fetch(branch)
    blob = git('show', '%s:%s' % (sha, path))
    if blob.returncode != 0:
        return None, 'origin/%s has no %s' % (branch, path)
    try:
        stamp = (json.loads(blob.stdout) or {}).get('generated_at')
    except ValueError:
        return None, 'origin/%s:%s is not JSON' % (branch, path)
    if not stamp:
        return None, 'origin/%s:%s has no generated_at' % (branch, path)

    # The commit that last touched this file on that branch, not the branch tip.
    touched = git('log', '-1', '--format=%ct', sha, '--', path).stdout.strip()
    if not touched:
        return None, 'no commit touching %s on origin/%s' % (path, branch)
    when = datetime.datetime.fromtimestamp(int(touched), datetime.timezone.utc)
    try:
        stamped = datetime.datetime.fromisoformat(str(stamp).replace('Z', '+00:00'))
        if stamped.tzinfo is None:
            stamped = stamped.replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None, 'origin/%s:%s generated_at is not a timestamp: %r' % (branch, path, stamp)

    lag = (when - stamped).total_seconds()
    if lag > SLACK_SECONDS:
        return (branch, path, stamp, when, int(lag)), None
    print('%s:%s ok - stamped %s, last changed %s' % (
        branch, path, stamped.strftime('%d %b %H:%MZ'), when.strftime('%d %b %H:%MZ')))
    return None, None


def main(argv):
    specs = argv or DEFAULT
    failures = []
    for spec in specs:
        bad, problem = check(spec)
        if bad:
            failures.append(bad)
        elif problem:
            print('SKIP %s' % problem)
    if failures:
        for branch, path, stamp, when, lag in failures:
            print('FAIL origin/%s:%s is stamped %s but its content changed %s (%d minutes newer).'
                  % (branch, path, stamp, when.strftime('%d %b %H:%MZ'), lag // 60))
            print('     Every reader that asks this field for the age of the data is being told a lie.')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
