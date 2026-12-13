#!/usr/bin/env python3
"""EDGE - seriea_live.py
Serie A fixtures and in-play scores from TheSportsDB's free API (official endpoints, paced).
Rewrites only the `seriea` entry of leagues-tsdb.json on the `live-leagues` branch, so the other
leagues stay exactly as the leagues-tsdb job left them.
NOT live: the source's in-play scores are community-fed and can lag, and GitHub scheduling can start late.
Usage: python3 scripts/seriea_live.py <worktree_dir_on_live-leagues_branch> [run_seconds] [interval_seconds]"""
import json, os, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

KEY = (os.environ.get('TSDB_KEY') or '123').strip()
BASE = 'https://www.thesportsdb.com/api/v1/json/%s/' % KEY
LID = '4332'
DONE = {'FT', 'AET', 'PEN', 'Match Finished'}
NOT_PLAYING = DONE | {'NS', 'PST', 'CANC', 'ABD', 'TBD', 'Not Started', '', None}
PAUSE = 4

def get(path):
    for attempt in range(2):
        try:
            req = urllib.request.Request(BASE + path, headers={'User-Agent': 'EDGE site (free API, paced)'})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.load(r).get('events') or []
        except Exception as ex:
            print('request failed', path, str(ex)[:80], flush=True)
            time.sleep(15)
    return None

def to_int(v):
    try: return int(v)
    except Exception: return None

def ts(e):
    try: return datetime.fromisoformat(e['strTimestamp']).replace(tzinfo=timezone.utc)
    except Exception: return None

def build():
    now = datetime.now(timezone.utc)
    lo, hi = now - timedelta(days=1), now + timedelta(days=2)
    evs, rounds, ok = {}, set(), False
    for path in ('eventspastleague.php?id=' + LID, 'eventsnextleague.php?id=' + LID):
        r = get(path)
        time.sleep(PAUSE)
        if r is None:
            continue
        ok = True
        for e in r:
            evs[e['idEvent']] = e
    for e in list(evs.values()):
        k = ts(e)
        if k and e.get('intRound') and e.get('strSeason') and lo - timedelta(days=5) <= k <= hi + timedelta(days=5):
            rounds.add((int(e['intRound']), e['strSeason']))
    for r_, s_ in sorted(rounds)[-2:]:
        rr = get('eventsround.php?id=%s&r=%s&s=%s' % (LID, r_, s_))
        time.sleep(PAUSE)
        if rr is None:
            continue
        for e in rr:
            evs[e['idEvent']] = e
    out, active = [], False
    for e in evs.values():
        k = ts(e)
        if not k or e.get('strStatus') == 'PST':
            continue
        st = e.get('strStatus')
        hs, as_ = to_int(e.get('intHomeScore')), to_int(e.get('intAwayScore'))
        done = st in DONE
        live = (st not in NOT_PLAYING) and hs is not None
        if live or (not done and timedelta(minutes=-50) <= now - k < timedelta(hours=3)):
            active = True
        if not (lo <= k <= hi):
            continue
        out.append({'kickoff': k.strftime('%Y-%m-%dT%H:%M:%SZ'), 'round': to_int(e.get('intRound')),
                    'home': e.get('strHomeTeam'), 'away': e.get('strAwayTeam'),
                    'hs': hs if (done or live) else None, 'as': as_ if (done or live) else None,
                    'finished': done, 'live': live})
    out.sort(key=lambda m: (m['kickoff'], m['home'] or ''))
    return out, ok, active

def git(d, *a):
    return subprocess.run(['git', '-C', d, *a], capture_output=True, text=True)

def publish(d, matches):
    p = os.path.join(d, 'leagues-tsdb.json')
    # start from whatever landed last, so the other leagues are never rolled back
    if git(d, 'fetch', '-q', 'origin', 'live-leagues').returncode == 0:
        git(d, 'reset', '-q', '--hard', 'FETCH_HEAD')
    try:
        data = json.load(open(p, encoding='utf-8'))
    except Exception:
        data = {'source': 'TheSportsDB (free API)', 'generated_at': None, 'window_start': None, 'leagues': []}
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    leagues = [x for x in data.get('leagues', []) if x.get('key') != 'seriea']
    leagues.append({'key': 'seriea', 'matches': matches, 'updated_at': now})
    data['leagues'] = leagues
    data['generated_at'] = now
    open(p, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')
    git(d, 'add', 'leagues-tsdb.json')
    if git(d, 'diff', '--cached', '--quiet').returncode == 0:
        print('no change', flush=True)
        return
    git(d, 'commit', '-q', '-m', 'seriea live')
    r = git(d, 'push', '--force', 'origin', 'HEAD:refs/heads/live-leagues')
    print('published seriea', len(matches), 'matches, push rc', r.returncode, r.stderr.strip()[:200], flush=True)

def main():
    d = sys.argv[1]
    run = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    interval = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    end = time.time() + run
    active = False
    while True:
        matches, ok, active = build()
        if ok:
            publish(d, matches)
        else:
            print('source unreachable, keeping the published file', flush=True)
        if not active or time.time() + interval > end:
            break
        time.sleep(interval)
    out = os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out, 'a') as f:
            f.write('active=%s\n' % ('true' if active else 'false'))
    print('seriea window active:', active, flush=True)

if __name__ == '__main__':
    main()
