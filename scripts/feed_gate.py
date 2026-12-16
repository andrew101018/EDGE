#!/usr/bin/env python3
"""EDGE - feed_gate.py
Decide whether a feed run is worth making at all, from the file already committed on its branch.

The free TheSportsDB key answers 429 when the total volume is too high, and at two in the morning there is
nothing to fetch: no match is live and none starts soon. A fire that calls the API outside a match window
spends the quota it is trying to protect (see FEEDS.md). So each chain reads its own committed feed first
and exits in seconds when nothing is live or starting soon.

Fail-open on purpose: a missing or unparseable feed lets the run proceed, because a broken gate must never
silence a feed.

Usage, as a library: should_run(path, league_key=None)
Usage, as a check in bash: python3 scripts/feed_gate.py --file PATH [--league KEY]
  exit 0 = a window is open, run
  exit 3 = nothing in the window, skip
"""
import json, os, sys
from datetime import datetime, timedelta, timezone

BEFORE = timedelta(minutes=180)   # a match that started up to three hours ago can still be on
AFTER = timedelta(minutes=50)     # the chains start this long before kickoff


def _parse_kickoff(value):
    try:
        return datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except Exception:
        return None


def _matches(data, league_key=None):
    if league_key is None:
        if isinstance(data.get('matches'), list):
            return data['matches']
        out = []
        for lg in data.get('leagues') or []:
            out.extend(lg.get('matches') or [])
        return out
    for lg in data.get('leagues') or []:
        if lg.get('key') == league_key:
            return lg.get('matches') or []
    return []


def should_run(path, league_key=None, now=None):
    """True when the committed feed shows a match live, or starting within the window."""
    now = now or datetime.now(timezone.utc)
    # The gate decides from the committed feed, so a feed that lost a live fixture closes the gate on
    # itself and every later run does nothing: the chain deadlocks and cannot recover without a person.
    # On 16 Dec the publisher dropped Al-Mokawloon v Modern Sport at 14:59 and no run after it published
    # again. EDGE_FORCE=1 is the lever for that case: one run past the gate, which republishes the feed
    # and lets the chain carry on by itself.
    if (os.environ.get('EDGE_FORCE') or '').strip().lower() in ('1', 'yes', 'true', 'on'):
        print('gate: forced open by EDGE_FORCE', flush=True)
        return True
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except Exception as ex:
        print('gate: cannot read %s (%s); letting the run proceed' % (path, str(ex)[:80]), flush=True)
        return True
    ms = _matches(data, league_key)
    if not ms:
        print('gate: %s holds no matches; letting the run proceed' % path, flush=True)
        return True
    for m in ms:
        if m.get('finished'):
            continue
        if m.get('live'):
            return True
        k = _parse_kickoff(m.get('kickoff'))
        if k and now - BEFORE <= k <= now + AFTER:
            return True
    return False


def next_kickoff(path, league_key=None, now=None):
    """Earliest kickoff still in the future, or None."""
    now = now or datetime.now(timezone.utc)
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return None
    soon = None
    for m in _matches(data, league_key):
        if m.get('finished'):
            continue
        k = _parse_kickoff(m.get('kickoff'))
        if k and k > now and (soon is None or k < soon):
            soon = k
    return soon


def heartbeat_wait(path, league_key=None, lead_minutes=180, open_minutes=50, max_wait=600, now=None):
    """Seconds to sleep before the heartbeat dispatches the next run, or 0 for no heartbeat.

    The heartbeat exists because GitHub's cron skipped 98.8 percent of this repo's scheduled fires in
    the 24 hours to 14 December 2026, so a chain that stops cannot rely on the cron to restart it. It
    only runs in the run-up to a fixture, because a heartbeat that runs all night costs runner minutes
    for nothing.
    """
    now = now or datetime.now(timezone.utc)
    lead = int(os.environ.get('EDGE_HEARTBEAT_LEAD') or lead_minutes)
    k = next_kickoff(path, league_key, now)
    if not k:
        return 0
    if (k - now) > timedelta(minutes=lead):
        return 0
    target = k - timedelta(minutes=open_minutes)
    secs = (target - now).total_seconds()
    if secs <= 0:
        return 0
    return int(min(secs, max_wait))


def main():
    path = None
    league = None
    heartbeat = False
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == '--file' and i + 1 < len(args):
            path = args[i + 1]; i += 2
        elif args[i] == '--league' and i + 1 < len(args):
            league = args[i + 1]; i += 2
        elif args[i] == '--heartbeat':
            heartbeat = True; i += 1
        else:
            print('gate: unknown argument %s' % args[i]); return 3
    if not path:
        print('gate: need --file'); return 3
    if heartbeat:
        print(heartbeat_wait(path, league))
        return 0
    if should_run(path, league):
        print('gate: window open for %s; running' % os.path.basename(path))
        return 0
    print('gate: nothing live or starting soon in %s; skipping this fire without calling the API'
          % os.path.basename(path))
    return 3


if __name__ == '__main__':
    sys.exit(main())
