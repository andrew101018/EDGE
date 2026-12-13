#!/usr/bin/env python3
"""EDGE - tables.py
League tables for the Premier League and Serie A from TheSportsDB's free API (official endpoint, two calls).
Publishes tables.json to the `live-tables` branch (its own branch: the `live` branch is rewritten by pl-tsdb
on every run, so anything else stored there would be dropped).
If a league's fetch fails, the last good table for that league is kept with its own fetched_at and marked
stale, so the page shows an old stamp instead of an empty table.
Usage: python3 scripts/tables.py <worktree_dir_on_live-tables_branch>"""
import json, os, subprocess, sys, time, urllib.request
from datetime import datetime, timezone

KEY = (os.environ.get('TSDB_KEY') or '123').strip()
BASE = 'https://www.thesportsdb.com/api/v1/json/%s/' % KEY
LEAGUES = [('pl', '4328', 'الدوري الإنجليزي'), ('seriea', '4332', 'الدوري الإيطالي')]
SEASON = '2026-2027'

def get(path):
    for attempt in range(2):
        try:
            req = urllib.request.Request(BASE + path, headers={'User-Agent': 'EDGE site (free API, paced)'})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.load(r).get('table') or []
        except Exception as ex:
            print('request failed', path, str(ex)[:80], flush=True)
            time.sleep(12)
    return None

def to_int(v):
    try:
        return int(v)
    except Exception:
        return None

def rows(table):
    out = []
    for r in table:
        out.append({'rank': to_int(r.get('intRank')), 'team': r.get('strTeam'),
                    'played': to_int(r.get('intPlayed')), 'win': to_int(r.get('intWin')),
                    'draw': to_int(r.get('intDraw')), 'loss': to_int(r.get('intLoss')),
                    'gf': to_int(r.get('intGoalsFor')), 'ga': to_int(r.get('intGoalsAgainst')),
                    'gd': to_int(r.get('intGoalDifference')), 'points': to_int(r.get('intPoints')),
                    'form': (r.get('strForm') or '')[:5]})
    out.sort(key=lambda x: (x['rank'] if x['rank'] is not None else 99))
    return out

def git(d, *a):
    return subprocess.run(['git', '-C', d, *a], capture_output=True, text=True)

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
        t = get('lookuptable.php?l=%s&s=%s' % (lid, SEASON))
        time.sleep(4)
        if t:
            leagues.append({'key': key, 'name': name, 'season': SEASON, 'rows': rows(t),
                            'fetched_at': now, 'stale': False})
        elif key in prev:
            old = dict(prev[key])
            old['stale'] = True
            leagues.append(old)
            print('kept the last good table for', key, 'from', old.get('fetched_at'), flush=True)
        else:
            leagues.append({'key': key, 'name': name, 'season': SEASON, 'rows': [],
                            'fetched_at': None, 'stale': True})
    data = {'source': 'TheSportsDB (free API)', 'generated_at': now, 'leagues': leagues}
    open(p, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')
    git(d, 'add', 'tables.json')
    if git(d, 'diff', '--cached', '--quiet').returncode == 0:
        print('no change', flush=True)
    else:
        git(d, 'commit', '-q', '-m', 'tables')
    has_head = git(d, 'rev-parse', '--verify', 'HEAD').returncode == 0
    if has_head:
        git(d, 'commit', '--amend', '-m', 'tables', '--quiet')
    else:
        git(d, 'commit', '-m', 'tables', '--quiet')
    r = git(d, 'push', '--force', 'origin', 'HEAD:refs/heads/live-tables')
    print('published tables, push rc', r.returncode, r.stderr.strip()[:200], flush=True)

if __name__ == '__main__':
    main()
