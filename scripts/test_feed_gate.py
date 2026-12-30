#!/usr/bin/env python3
"""EDGE - test_feed_gate.py
The feed gate has two layers, and this checks both directions of each: a case that must open it and a
case that must close it. Run: python3 scripts/test_feed_gate.py
"""
import json, os, sys, tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feed_gate

NOW = datetime(2026, 12, 28, 20, 0, tzinfo=timezone.utc)
fails = []


def stamp(delta_minutes):
    return (NOW + timedelta(minutes=delta_minutes)).strftime('%Y-%m-%dT%H:%M:%SZ')


def feed(age_minutes, matches=(), per_league=False):
    if per_league:
        data = {'leagues': [{'key': 'egypt', 'updated_at': stamp(-age_minutes), 'matches': list(matches)}]}
    else:
        data = {'generated_at': stamp(-age_minutes), 'matches': list(matches)}
    fh = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8')
    json.dump(data, fh)
    fh.close()
    return fh.name


def check(name, path, want_run, want_alarm=None):
    got = feed_gate.should_run(path, now=NOW)
    ok = got == want_run
    line = '%-58s run=%-5s want=%-5s %s' % (name, got, want_run, 'ok' if ok else 'FAIL')
    if want_alarm is not None:
        alarm, age = feed_gate.alarm_state(path, now=NOW)
        ok = ok and alarm == want_alarm
        line += ' | alarm=%s want=%s %s' % (alarm, want_alarm, '' if alarm == want_alarm else 'FAIL')
    print(line)
    if not ok:
        fails.append(name)
    os.unlink(path)


def m(kickoff_min, live=False, finished=False):
    return {'kickoff': stamp(kickoff_min), 'live': live, 'finished': finished, 'hs': 0 if live or finished else None,
            'as': 0 if live or finished else None}


# --- content layer (the rule that already existed) ---
check('fresh feed, every match finished -> closed', feed(10, [m(-200, finished=True)]), False, False)
check('fresh feed, a match live -> open', feed(10, [m(-40, live=True)]), True, False)
check('fresh feed, a match starts in 30 min -> open', feed(10, [m(30)]), True, False)
check('fresh feed, next match is 4 hours away -> closed', feed(10, [m(240)]), False, False)

# --- time layer (main's rule, 28 December 2026) ---
check('feed 116 min old, nothing near -> open (the 115-minute rule)', feed(116, [m(240)]), True, False)
check('feed 114 min old, nothing near -> closed (under the rule)', feed(114, [m(240)]), False, False)
check('feed 130 min old via per-league stamps -> open', feed(130, [m(240)], per_league=True), True, False)
check('feed 181 min old -> open and the night alarm fires', feed(181, [m(240)]), True, True)
check('feed 179 min old -> open, no alarm yet', feed(179, [m(240)]), True, False)

# --- fail-open ---
missing = os.path.join(tempfile.gettempdir(), 'edge_gate_missing_%d.json' % os.getpid())
if os.path.exists(missing):
    os.unlink(missing)
print('%-58s run=%-5s want=%-5s %s' % ('missing feed -> open (fail-open)',
                                       feed_gate.should_run(missing, now=NOW), True,
                                       'ok' if feed_gate.should_run(missing, now=NOW) else 'FAIL'))

bad = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8')
bad.write('{not json')
bad.close()
r = feed_gate.should_run(bad.name, now=NOW)
print('%-58s run=%-5s want=%-5s %s' % ('unparseable feed -> open (fail-open)', r, True, 'ok' if r else 'FAIL'))
if not r:
    fails.append('unparseable feed')
os.unlink(bad.name)

# --- a feed with no stamp at all keeps the old content-only behaviour ---
nostamp = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8')
json.dump({'matches': [m(240)]}, nostamp)
nostamp.close()
r = feed_gate.should_run(nostamp.name, now=NOW)
print('%-58s run=%-5s want=%-5s %s' % ('no stamp, nothing near -> closed', r, False, 'ok' if not r else 'FAIL'))
if r:
    fails.append('no stamp')
os.unlink(nostamp.name)

# --- the heartbeat: it must re-arm itself for the 115-minute rule, not only for a fixture.
#     On the night of 28 December 2026 the cron fired twice in nine hours and the feed sat at
#     03:36Z until 09:15Z, because the heartbeat only armed for a kickoff and the quiet hours
#     were left to a scheduler that did not fire.
def hb(age_minutes, hours_to_match):
    ms = [{'kickoff': stamp(hours_to_match * 60)}] if hours_to_match is not None else []
    return feed_gate.heartbeat_wait(feed(age_minutes, ms), now=NOW)


for name, got, want in (
        ('heartbeat: quiet, feed 10 min old -> 30 min hop (cap)', hb(10, 20), 1800),
        ('heartbeat: quiet, feed 100 min old -> 15 min hop', hb(100, 20), 900),
        ('heartbeat: quiet, feed 114 min old -> 1 min hop', hb(114, 20), 60),
        ('heartbeat: quiet, feed already past the rule -> no hop', hb(125, 20), 0),
        ('heartbeat: run-up to a fixture -> 10 min hop', hb(10, 2), 600),
        # the window itself: kickoff 20 minutes away, so the gate is open and the feed is fresh.
        # Before 29 December 2026 this returned 0 and the chain stopped polling 35 minutes before
        # kickoff, exactly when the score starts mattering.
        ('heartbeat: window open, kickoff in 20 min -> 5 min hop', hb(10, 0.333), 300)):
    ok = got == want
    print('%-58s got=%-5s want=%-5s %s' % (name, got, want, 'ok' if ok else 'FAIL'))
    if not ok:
        fails.append(name)

# --- the command line, not just the library: the closed path crashed on 28 December 2026
#     because the message it printed read a variable that only exists inside should_run.
import subprocess
GATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'feed_gate.py')
# the command line reads the real clock, so these cases are stamped against it, not against NOW
def feed_real(age_minutes, kickoff_minutes=240):
    real = datetime.now(timezone.utc)
    data = {'generated_at': (real - timedelta(minutes=age_minutes)).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'matches': [{'kickoff': (real + timedelta(minutes=kickoff_minutes)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                         'live': False, 'finished': False, 'hs': None, 'as': None}]}
    fh = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8')
    json.dump(data, fh); fh.close()
    return fh.name


for name, age, want_code in (('cli: fresh feed, nothing near -> exit 3', 10, 3),
                             ('cli: feed past the rule -> exit 0', 150, 0)):
    path = feed_real(age)
    r = subprocess.run([sys.executable, GATE, '--file', path], capture_output=True, text=True)
    ok = r.returncode == want_code and 'Traceback' not in r.stderr
    print('%-58s exit=%-3s want=%-3s %s' % (name, r.returncode, want_code, 'ok' if ok else 'FAIL'))
    if not ok:
        fails.append(name)
        print(r.stderr[-300:])
    os.unlink(path)

r = subprocess.run([sys.executable, GATE, '--file', '/nonexistent-feed.json', '--alarm'], capture_output=True, text=True)
ok = r.returncode == 0 and 'Traceback' not in r.stderr
print('%-58s exit=%-3s want=%-3s %s' % ('cli: --alarm on a missing feed', r.returncode, 0, 'ok' if ok else 'FAIL'))
if not ok:
    fails.append('cli alarm')

print()
if fails:
    print('FAILED: %d case(s): %s' % (len(fails), ', '.join(fails)))
    sys.exit(1)
print('all gate cases pass')
