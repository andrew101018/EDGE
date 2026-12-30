#!/usr/bin/env python3
"""EDGE - feed_gate.py
Decide whether a feed run is worth making at all, from the file already committed on its branch.

The free TheSportsDB key answers 429 when the total volume is too high, and at two in the morning there is
nothing to fetch: no match is live and none starts soon. A fire that calls the API outside a match window
spends the quota it is trying to protect (see FEEDS.md). So each chain reads its own committed feed first
and exits in seconds when nothing is live or starting soon.

Two layers, and the gate opens when either one says so (main's rule, 28 December 2026):

  * the time rule: a feed whose own last update is older than two hours opens the gate by itself.
    Silence in the schedule is not evidence that there is nothing to fetch -- it is the moment the
    table most needs checking -- and a content-only gate deadlocks on a feed that lost its live
    fixture, which is what left the strip 58 minutes stale on 26 December.
  * the content rule, as the second layer: a match live or starting within the window opens the gate.

The gate closes only when the feed is fresh AND no match is near. Both, not one of them.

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
# Main's decision of 30 December 2026: the rule is 115 minutes, not 120, and the number is the
# rule's own name made true. The rule is called "the feed is never two hours old", so the gate has
# to open before two hours, not at them. It used to open at 120 while the heartbeat aimed at 115,
# which meant every hop woke five minutes early, found the gate closed, and hopped again: on the
# morning of 30 December the leagues feed sat at 125 minutes through about 25 green runs.
TIME_RULE = timedelta(minutes=115)    # a feed older than this opens the gate on its own
ALARM_AFTER = timedelta(hours=3)  # past this the night report carries an alarm, not a footnote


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


def _feed_time(data):
    """The feed's own last-update time: generated_at, else updated_at, else the newest per-league stamp."""
    if not isinstance(data, dict):
        return None
    for key in ('generated_at', 'updated_at'):
        t = _parse_kickoff(data.get(key))
        if t:
            return t
    stamps = []
    for lg in data.get('leagues') or []:
        t = _parse_kickoff((lg or {}).get('updated_at'))
        if t:
            stamps.append(t)
    return max(stamps) if stamps else None


def feed_age(path, now=None):
    """Age of the feed's own last update, or None when it carries no readable timestamp."""
    now = now or datetime.now(timezone.utc)
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return None
    t = _feed_time(data)
    return None if t is None else now - t


def alarm_state(path, now=None):
    """(alarm, age) for the night report: True when the feed is older than three hours."""
    age = feed_age(path, now)
    if age is None:
        return False, None
    return age > ALARM_AFTER, age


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
    age = None
    ft = _feed_time(data)
    if ft is not None:
        age = now - ft
        if age > TIME_RULE:
            print('gate: %s last updated %d minutes ago, past the 115-minute rule; running'
                  % (os.path.basename(path), int(age.total_seconds() // 60)), flush=True)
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


def heartbeat_wait(path, league_key=None, lead_minutes=180, open_minutes=50, max_wait=600,
                   now=None, quiet_max_wait=1800, window_hop=300):
    """Seconds to sleep before the heartbeat dispatches the next run, or 0 for no heartbeat.

    The heartbeat exists because GitHub's cron skipped 98.8 percent of this repo's scheduled fires in
    the 24 hours to 14 December 2026, so a chain that stops cannot rely on the cron to restart it. It
    only runs in the run-up to a fixture, because a heartbeat that runs all night costs runner minutes
    for nothing.

    But a heartbeat that only arms itself for a fixture hands the quiet hours back to the cron, and on
    the night of 28 December 2026 the cron fired twice in nine hours: the feed sat at 03:36Z and was
    still there at 09:15Z, past the two-hour rule that should have reopened the gate. So when no match
    is near, the heartbeat still arms itself for the moment the feed crosses the two-hour rule -- one
    hop, capped at half an hour because the job that holds it times out at forty minutes, so the chain
    reopens its own gate without a person and without polling.
    """
    now = now or datetime.now(timezone.utc)
    lead = int(os.environ.get('EDGE_HEARTBEAT_LEAD') or lead_minutes)
    k = next_kickoff(path, league_key, now)
    if k is None or (k - now) > timedelta(minutes=lead):
        # Quiet hours: no fixture inside the lead window, so the only reason to come back is the feed's
        # own age crossing the rule. The hop aims at the rule itself, because the gate opens at the same
        # number: aiming five minutes short of it (the 29 December 2026 version) woke the hop before the
        # gate could open, so the hop re-armed for a minute, and again, while the feed stayed older than
        # the rule. One number, used by both the gate and the hop, is the only version that cannot drift.
        age = feed_age(path, now)
        if age is None or age >= TIME_RULE:
            return 0
        target = TIME_RULE
        if age >= target:
            return 60
        return int(min(max((target - age).total_seconds(), 60), quiet_max_wait))
    target = k - timedelta(minutes=open_minutes)
    secs = (target - now).total_seconds()
    if secs <= 0:
        # The window is open and the kickoff is minutes away. Returning 0 here handed the
        # kickoff back to the cron: on 29 December 2026 the leagues run that opened the 17:00
        # window published at 14:10:19Z, its three passes ended around 14:25Z, and nothing was
        # armed to poll between then and the 15:00Z kickoff. A short hop keeps the chain on the
        # beat through the window, which is the one stretch the standing decision says must never
        # go stale.
        return min(window_hop, max_wait)
    return int(min(secs, max_wait))


def main():
    path = None
    league = None
    heartbeat = False
    alarm = False
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == '--file' and i + 1 < len(args):
            path = args[i + 1]; i += 2
        elif args[i] == '--league' and i + 1 < len(args):
            league = args[i + 1]; i += 2
        elif args[i] == '--heartbeat':
            heartbeat = True; i += 1
        elif args[i] == '--alarm':
            alarm = True; i += 1
        else:
            print('gate: unknown argument %s' % args[i]); return 3
    if not path:
        print('gate: need --file'); return 3
    if heartbeat:
        print(heartbeat_wait(path, league))
        return 0
    if alarm:
        on, age = alarm_state(path)
        mins = int(age.total_seconds() // 60) if age is not None else None
        if on:
            print('ALARM feed %s is %d minutes old (past three hours)' % (os.path.basename(path), mins))
        else:
            print('ok feed %s is %s' % (os.path.basename(path), ('%d minutes old' % mins) if mins is not None else 'unreadable'))
        return 0
    if should_run(path, league):
        print('gate: window open for %s; running' % os.path.basename(path))
        return 0
    age = feed_age(path)
    print('gate: %s is fresh (%s) and nothing is live or starting soon; skipping this fire without '
          'calling the API' % (os.path.basename(path),
                               ('%d min old' % int(age.total_seconds() // 60)) if age is not None else 'no stamp'))
    return 3


if __name__ == '__main__':
    sys.exit(main())
