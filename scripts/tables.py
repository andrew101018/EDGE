#!/usr/bin/env python3
"""EDGE - tables.py
League tables for the Premier League and Serie A, computed from TheSportsDB's own finished results.
The free API caps lookuptable.php at five rows, so the table is built round by round instead: each round's
results are cached in tables.json and only rounds not yet cached are fetched, at most MAX_NEW_ROUNDS per run,
so a run costs a handful of requests instead of forty.
Publishes tables.json to the `live-tables` branch (its own branch: pl-tsdb rewrites `live` on every run).
If a round fetch fails, the cached results stay and the table is stamped with when it was last built.
Usage: python3 scripts/tables.py <worktree_dir_on_live-tables_branch>"""
import json, os, subprocess, sys, time, urllib.request
from datetime import datetime, timezone

KEY = (os.environ.get('TSDB_KEY') or '123').strip()
BASE = 'https://www.thesportsdb.com/api/v1/json/%s/' % KEY
LEAGUES = [('pl', '4328', 'الدوري الإنجليزي'), ('seriea', '4332', 'الدوري الإيطالي')]
SEASON = '2026-2027'
DONE = {'FT', 'AET', 'PEN', 'Match Finished'}
PAUSE = 4
MAX_NEW_ROUNDS = 20

def get(path):
    for attempt in range(2):
        try:
            req = urllib.request.Request(BASE + path, headers={'User-Agent': 'EDGE site (free API, paced)'})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.load(r).get('events')
        except Exception as ex:
            print('request failed', path, str(ex)[:80], flush=True)
            time.sleep(12)
    return None

def to_int(v):
    try:
        return int(v)
    except Exception:
        return None

def git(d, *a):
    return subprocess.run(['git', '-C', d, *a], capture_output=True, text=True)

def build_rows(rounds):
    teams = {}
    for rnd in rounds.values():
        for m in rnd:
            for t in (m['home'], m['away']):
                teams.setdefault(t, {'team': t, 'played': 0, 'win': 0, 'draw': 0, 'loss': 0, 'gf': 0, 'ga': 0})
    for rnd in rounds.values():
        for m in rnd:
            h, a = m['hs'], m['as']
            if h is None or a is None:
                continue
            H, A = teams[m['home']], teams[m['away']]
            H['played'] += 1; A['played'] += 1
            H['gf'] += h; H['ga'] += a; A['gf'] += a; A['ga'] += h
            if h > a:
                H['win'] += 1; A['loss'] += 1
            elif h < a:
                A['win'] += 1; H['loss'] += 1
            else:
                H['draw'] += 1; A['draw'] += 1
    rows = []
    for t in teams.values():
        pts = t['win'] * 3 + t['draw']
        rows.append({'team': t['team'], 'played': t['played'], 'win': t['win'], 'draw': t['draw'],
                     'loss': t['loss'], 'gf': t['gf'], 'ga': t['ga'], 'gd': t['gf'] - t['ga'],
                     'points': pts, 'form': ''})
    rows.sort(key=lambda x: (-x['points'], -x['gd'], -x['gf'], x['team'] or ''))
    for i, r in enumerate(rows, 1):
        r['rank'] = i
    return rows

def league(key, lid, name, prev, now):
    cache = dict(prev.get('rounds') or {})
    evs = None
    for path in ('eventspastleague.php?id=' + lid, 'eventsnextleague.php?id=' + lid):
        r = get(path)
        time.sleep(PAUSE)
        if r:
            evs = (evs or []) + r
    latest = prev.get('latest_round') or 0
    if evs:
        for e in evs:
            n = to_int(e.get('intRound'))
            if n and n > latest:
                latest = n
    todo = [r for r in range(1, latest + 1) if str(r) not in cache][:MAX_NEW_ROUNDS]
    for r in todo:
        rr = get('eventsround.php?id=%s&r=%s&s=%s' % (lid, r, SEASON))
        time.sleep(PAUSE)
        if rr is None:
            continue
        games = []
        for e in rr:
            if e.get('strStatus') not in DONE:
                continue
            hs, as_ = to_int(e.get('intHomeScore')), to_int(e.get('intAwayScore'))
            if hs is None or as_ is None:
                continue
            games.append({'home': e.get('strHomeTeam'), 'away': e.get('strAwayTeam'), 'hs': hs, 'as': as_})
        if games:
            cache[str(r)] = games
    print(key, 'rounds cached', len(cache), 'latest', latest, 'fetched now', len(todo), flush=True)
    missing = [r for r in range(1, latest + 1) if str(r) not in cache]
    if missing:
        # Never publish a table built from part of the season: it would read as a real table and be wrong.
        print(key, 'still missing rounds', missing[:6], flush=True)
        old = dict(prev)
        old.update({'key': key, 'name': name, 'season': SEASON, 'rounds': cache,
                    'latest_round': latest, 'stale': True})
        old.setdefault('rows', [])
        return old
    rows = build_rows(cache)
    return {'key': key, 'name': name, 'season': SEASON, 'rows': rows,
            'fetched_at': now, 'stale': not rows, 'rounds': cache, 'latest_round': latest}

def main():
    d = sys.argv[1]
    p = os.path.join(d, 'tables.json')
    prev = {}
    try:
        for L in json.load(open(p, encoding='utf-8')).get('leagues', []):
            prev[L.get('key')] = L
    except Exception:
        pass
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    leagues = []
    for key, lid, name in LEAGUES:
        try:
            leagues.append(league(key, lid, name, prev.get(key) or {}, now))
        except Exception as ex:
            print('league failed', key, str(ex)[:120], flush=True)
            if key in prev:
                old = dict(prev[key]); old['stale'] = True; leagues.append(old)
    data = {'source': 'TheSportsDB (free API), table computed from finished results',
            'generated_at': now, 'leagues': leagues}
    open(p, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')
    git(d, 'add', 'tables.json')
    if git(d, 'diff', '--cached', '--quiet').returncode == 0:
        print('no change', flush=True)
    else:
        git(d, 'commit', '-q', '-m', 'tables')
    if git(d, 'rev-parse', '--verify', 'HEAD').returncode == 0:
        git(d, 'commit', '--amend', '-m', 'tables', '--quiet')
    else:
        git(d, 'commit', '-m', 'tables', '--quiet')
    r = git(d, 'push', '--force', 'origin', 'HEAD:refs/heads/live-tables')
    print('published tables, push rc', r.returncode, r.stderr.strip()[:200], flush=True)

if __name__ == '__main__':
    main()
