#!/usr/bin/env python3
"""EDGE - pl_tsdb.py
Premier League fixtures and scores from TheSportsDB's free API (official endpoints, paced, a handful of
requests per pass; terms: https://www.thesportsdb.com/docs_terms_of_use.php). Publishes pl-tsdb.json to the
`live` branch (not main, so no site rebuild). NOT live: GitHub scheduling and the source can lag by minutes.
Usage: python3 scripts/pl_tsdb.py <worktree_dir_on_live_branch> [run_seconds] [interval_seconds]"""
import json, os, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

KEY = (os.environ.get('TSDB_KEY') or '123').strip()
BASE = 'https://www.thesportsdb.com/api/v1/json/%s/' % KEY
LEAGUE = '4328'
NAMES = {'Manchester United': 'Man Utd', 'Manchester City': 'Man City', 'Tottenham Hotspur': 'Spurs',
         'Newcastle United': 'Newcastle', 'Nottingham Forest': "Nott'm Forest", 'Brighton and Hove Albion': 'Brighton',
         'Leeds United': 'Leeds', 'Wolverhampton Wanderers': 'Wolves', 'West Ham United': 'West Ham'}
DONE = {'FT', 'AET', 'PEN', 'Match Finished'}
NOT_PLAYING = DONE | {'NS', 'PST', 'CANC', 'ABD', 'TBD', 'Not Started', '', None}

def get(path):
    req = urllib.request.Request(BASE + path, headers={'User-Agent': 'EDGE site (free API, paced)'})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r).get('events') or []

def to_int(v):
    try: return int(v)
    except Exception: return None

def build():
    now = datetime.now(timezone.utc)
    lo, hi = now - timedelta(days=3), now + timedelta(days=8)
    evs = {}
    rounds = set()
    for path in ('eventspastleague.php?id=' + LEAGUE, 'eventsnextleague.php?id=' + LEAGUE):
        for e in get(path):
            evs[e['idEvent']] = e
        time.sleep(2)
    for e in list(evs.values()):
        try: k = datetime.fromisoformat(e['strTimestamp']).replace(tzinfo=timezone.utc)
        except Exception: continue
        if lo <= k <= hi and e.get('intRound') and e.get('strSeason'):
            rounds.add((e['intRound'], e['strSeason']))
    for r, s in sorted(rounds)[:3]:
        for e in get('eventsround.php?id=%s&r=%s&s=%s' % (LEAGUE, r, s)):
            evs[e['idEvent']] = e
        time.sleep(2)
    out, active = [], False
    for e in evs.values():
        try: k = datetime.fromisoformat(e['strTimestamp']).replace(tzinfo=timezone.utc)
        except Exception: continue
        st = e.get('strStatus')
        if st == 'PST': continue
        hs, as_ = to_int(e.get('intHomeScore')), to_int(e.get('intAwayScore'))
        done = st in DONE
        live = (st not in NOT_PLAYING) and hs is not None
        if live or (not done and timedelta(minutes=-25) <= k - now <= timedelta(0)) or (not done and timedelta(0) < now - k < timedelta(hours=3)):
            active = True
        if not (lo <= k <= hi): continue
        h, a = e.get('strHomeTeam'), e.get('strAwayTeam')
        out.append({'kickoff': k.strftime('%Y-%m-%dT%H:%M:%SZ'), 'gw': to_int(e.get('intRound')),
                    'home': NAMES.get(h, h), 'away': NAMES.get(a, a),
                    'hs': hs if (done or live) else None, 'as': as_ if (done or live) else None,
                    'finished': done, 'live': live})
    out.sort(key=lambda m: (m['kickoff'], m['home']))
    return out, active

def git(d, *a):
    return subprocess.run(['git', '-C', d, *a], capture_output=True, text=True)

def publish(d, matches):
    data = {'source': 'TheSportsDB (free API)', 'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'matches': matches}
    for old in ('pl-live.json',):
        p = os.path.join(d, old)
        if os.path.exists(p): git(d, 'rm', '-q', '-f', old)
    open(os.path.join(d, 'pl-tsdb.json'), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')
    git(d, 'add', 'pl-tsdb.json')
    has_head = git(d, 'rev-parse', '--verify', 'HEAD').returncode == 0
    if has_head: git(d, 'commit', '--amend', '-m', 'live', '--quiet')
    else: git(d, 'commit', '-m', 'live', '--quiet')
    p = git(d, 'push', '--force', 'origin', 'HEAD:refs/heads/live')
    print('published', len(matches), 'matches, push rc', p.returncode, p.stderr.strip()[:200], flush=True)

def main():
    d = sys.argv[1]
    run = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    interval = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    end = time.time() + run
    while True:
        matches, active = build()
        publish(d, matches)
        if not active or time.time() + interval > end: break
        time.sleep(interval)
    out = os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out, 'a') as f: f.write('active=%s\n' % ('true' if active else 'false'))
    print('match window active:', active, flush=True)

if __name__ == '__main__':
    main()
