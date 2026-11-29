#!/usr/bin/env python3
"""EDGE - build_pl_fixtures.py
Writes pl-fixtures.json (Premier League fixtures and final scores, from the official public
FPL API, no key). Window: 3 days back to 8 days ahead. Not live: refreshed by the videos-sync
workflow (about every 6 hours, GitHub may delay it). Run from repo root."""
import json, os, urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = 'https://fantasy.premierleague.com/api'

def fetch(path):
    req = urllib.request.Request(API + path, headers={'User-Agent': 'Mozilla/5.0 (EDGE site build)'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def main():
    teams = {t['id']: t['name'] for t in fetch('/bootstrap-static/')['teams']}
    fixtures = fetch('/fixtures/')
    now = datetime.now(timezone.utc)
    lo, hi = now - timedelta(days=3), now + timedelta(days=8)
    out = []
    for f in fixtures:
        if not f.get('kickoff_time'):
            continue
        k = datetime.fromisoformat(f['kickoff_time'].replace('Z', '+00:00'))
        if not (lo <= k <= hi):
            continue
        done = bool(f.get('finished') or f.get('finished_provisional'))
        out.append({
            'kickoff': f['kickoff_time'], 'gw': f.get('event'),
            'home': teams.get(f['team_h'], '?'), 'away': teams.get(f['team_a'], '?'),
            'hs': f.get('team_h_score') if done else None,
            'as': f.get('team_a_score') if done else None,
            'finished': done,
        })
    out.sort(key=lambda m: m['kickoff'])
    data = {'source': 'Fantasy Premier League (official public API)',
            'generated_at': now.strftime('%Y-%m-%dT%H:%M:%SZ'), 'matches': out}
    new = json.dumps(data, ensure_ascii=False, indent=1) + '\n'
    path = os.path.join(ROOT, 'pl-fixtures.json')
    old = open(path, encoding='utf-8').read() if os.path.exists(path) else ''
    # only rewrite when the fixtures changed, so the workflow does not commit every run for a timestamp
    try:
        same = json.loads(old).get('matches') == out
    except Exception:
        same = False
    if same:
        print('pl-fixtures.json unchanged'); return
    open(path, 'w', encoding='utf-8').write(new)
    print('wrote pl-fixtures.json', len(out), 'matches')

if __name__ == '__main__':
    main()
