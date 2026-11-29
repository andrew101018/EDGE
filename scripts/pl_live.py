#!/usr/bin/env python3
"""EDGE - pl_live.py
Polls the official public FPL fixtures endpoint (no key) every INTERVAL seconds for up to RUN seconds and
publishes pl-live.json to the `live` branch (not main, so no site rebuild) whenever a score or state changes.
Usage: python3 scripts/pl_live.py <worktree_dir_on_live_branch> <run_seconds> [interval_seconds]
Not guaranteed live: the source and GitHub scheduling can lag by minutes."""
import json, os, subprocess, sys, time, random, urllib.request
from datetime import datetime, timedelta, timezone

API = 'https://fantasy.premierleague.com/api'

def fetch(path):
    sep = '&' if '?' in path else '?'
    req = urllib.request.Request(f"{API}{path}{sep}cb={random.randint(10**6, 10**9)}",
                                 headers={'User-Agent': 'Mozilla/5.0 (EDGE live scores)', 'Cache-Control': 'no-cache'})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)

def build(teams):
    fx = fetch('/fixtures/')
    now = datetime.now(timezone.utc)
    lo, hi = now - timedelta(days=3), now + timedelta(days=8)
    out, active = [], False
    for f in fx:
        if not f.get('kickoff_time'):
            continue
        k = datetime.fromisoformat(f['kickoff_time'].replace('Z', '+00:00'))
        done = bool(f.get('finished') or f.get('finished_provisional'))
        started = bool(f.get('started'))
        if started and not done or (not started and timedelta(0) <= k - now <= timedelta(minutes=15)):
            active = True
        if not (lo <= k <= hi):
            continue
        show = done or started
        out.append({'kickoff': f['kickoff_time'], 'gw': f.get('event'),
                    'home': teams.get(f['team_h'], '?'), 'away': teams.get(f['team_a'], '?'),
                    'hs': f.get('team_h_score') if show else None, 'as': f.get('team_a_score') if show else None,
                    'finished': done, 'live': started and not done})
    out.sort(key=lambda m: (m['kickoff'], m['home']))
    return out, active

def git(d, *a):
    return subprocess.run(['git', '-C', d, *a], capture_output=True, text=True)

def publish(d, matches):
    data = {'source': 'Fantasy Premier League (official public API)',
            'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'matches': matches}
    open(os.path.join(d, 'pl-live.json'), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')
    git(d, 'add', 'pl-live.json')
    has_head = git(d, 'rev-parse', '--verify', 'HEAD').returncode == 0
    r = git(d, 'commit', '--amend', '-m', 'live', '--quiet') if has_head else git(d, 'commit', '-m', 'live', '--quiet')
    p = git(d, 'push', '--force', 'origin', 'HEAD:refs/heads/live')
    print('published', len(matches), 'matches', 'push rc', p.returncode, p.stderr.strip()[:200], flush=True)

def main():
    d, run = sys.argv[1], int(sys.argv[2])
    interval = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    teams = {t['id']: t['name'] for t in fetch('/bootstrap-static/')['teams']}
    end = time.time() + run
    last = None
    last_pub = 0
    while True:
        try:
            matches, active = build(teams)
            if matches != last or time.time() - last_pub >= 110:
                publish(d, matches); last = matches; last_pub = time.time()
            else:
                print('no change', flush=True)
        except Exception as e:
            print('error', repr(e)[:200], flush=True); active = True
        if not active or time.time() + interval > end:
            break
        time.sleep(interval)

if __name__ == '__main__':
    main()
