#!/usr/bin/env python3
"""EDGE - tables.py
League tables for the Premier League and Serie A, computed from the season's results published by
football-data.co.uk (two CSV downloads per run, no key, no per-match calls).
TheSportsDB's free table endpoint caps at five rows and its round endpoints rate-limit a full-season
backfill, so neither can build a real table without starving the live feeds.
If a download fails, the last good table for that league stays, stamped with when it was actually fetched.
Usage: python3 scripts/tables.py <worktree_dir_on_live-tables_branch>"""
import csv, io, json, os, subprocess, sys, time, urllib.request
from datetime import datetime, timezone

SEASON = '2627'
BASE = 'https://www.football-data.co.uk/mmz4281/%s/%s.csv'
LEAGUES = [('pl', 'E0', 'الدوري الإنجليزي'), ('seriea', 'I1', 'الدوري الإيطالي')]
TEAM_AR = {
    'Arsenal': 'أرسنال', 'Aston Villa': 'أستون فيلا', 'Bournemouth': 'بورنموث', 'Brentford': 'برينتفورد',
    'Brighton': 'برايتون', 'Burnley': 'بيرنلي', 'Chelsea': 'تشيلسي', 'Crystal Palace': 'كريستال بالاس',
    'Everton': 'إيفرتون', 'Fulham': 'فولهام', 'Leeds': 'ليدز', 'Liverpool': 'ليفربول',
    'Man City': 'مانشستر سيتي', 'Man United': 'مانشستر يونايتد', 'Newcastle': 'نيوكاسل',
    "Nott'm Forest": 'نوتنغهام فورست', 'Sunderland': 'سندرلاند', 'Tottenham': 'توتنهام',
    'West Ham': 'وست هام', 'Wolves': 'وولفرهامبتون', 'Hull': 'هال', 'Coventry': 'كوفنتري',
    'Sheffield Utd': 'شيفيلد يونايتد', 'Sheffield Wednesday': 'شيفيلد وينزداي', 'Ipswich': 'إبسويتش',
    'Norwich': 'نوريتش', 'Watford': 'واتفورد', 'Southampton': 'ساوثهامبتون', 'Leicester': 'ليستر سيتي',
    'Atalanta': 'أتالانتا', 'Bologna': 'بولونيا', 'Cagliari': 'كالياري', 'Como': 'كومو',
    'Cremonese': 'كريمونيزي', 'Fiorentina': 'فيورنتينا', 'Genoa': 'جنوى', 'Hellas Verona': 'هيلاس فيرونا',
    'Inter': 'إنتر ميلان', 'Juventus': 'يوفنتوس', 'Lazio': 'لاتسيو', 'Lecce': 'ليتشي', 'Milan': 'ميلان',
    'Napoli': 'نابولي', 'Parma': 'بارما', 'Pisa': 'بيزا', 'Roma': 'روما', 'Sassuolo': 'ساسولو',
    'Torino': 'تورينو', 'Udinese': 'أودينيزي', 'Frosinone': 'فروزينوني', 'Monza': 'مونزا', 'Venezia': 'فينيسيا',
}

def fetch(code):
    for attempt in range(2):
        try:
            req = urllib.request.Request(BASE % (SEASON, code), headers={'User-Agent': 'EDGE site (tables)'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode('utf-8-sig', 'replace')
        except Exception as ex:
            print('download failed', code, str(ex)[:80], flush=True)
            time.sleep(8)
    return None

def to_int(v):
    try:
        return int(float(v))
    except Exception:
        return None

def build(text):
    teams, played = {}, 0
    for row in csv.DictReader(io.StringIO(text)):
        h, a = (row.get('HomeTeam') or '').strip(), (row.get('AwayTeam') or '').strip()
        hg, ag = to_int(row.get('FTHG')), to_int(row.get('FTAG'))
        if not h or not a or hg is None or ag is None:
            continue
        played += 1
        for t in (h, a):
            teams.setdefault(t, {'team': t, 'played': 0, 'win': 0, 'draw': 0, 'loss': 0, 'gf': 0, 'ga': 0})
        H, A = teams[h], teams[a]
        H['played'] += 1; A['played'] += 1
        H['gf'] += hg; H['ga'] += ag; A['gf'] += ag; A['ga'] += hg
        if hg > ag:
            H['win'] += 1; A['loss'] += 1
        elif hg < ag:
            A['win'] += 1; H['loss'] += 1
        else:
            H['draw'] += 1; A['draw'] += 1
    rows = []
    for t in teams.values():
        rows.append({'team': t['team'], 'name_ar': TEAM_AR.get(t['team'], t['team']),
                     'played': t['played'], 'win': t['win'], 'draw': t['draw'], 'loss': t['loss'],
                     'gf': t['gf'], 'ga': t['ga'], 'gd': t['gf'] - t['ga'],
                     'points': t['win'] * 3 + t['draw']})
    rows.sort(key=lambda x: (-x['points'], -x['gd'], -x['gf'], x['team']))
    for i, r in enumerate(rows, 1):
        r['rank'] = i
    return rows, played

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
    for key, code, name in LEAGUES:
        text = fetch(code)
        rows, played = ([], 0) if text is None else build(text)
        if rows:
            leagues.append({'key': key, 'name': name, 'season': '2026-2027', 'rows': rows,
                            'matches': played, 'fetched_at': now, 'stale': False})
            print(key, len(rows), 'teams from', played, 'matches', flush=True)
        elif key in prev:
            old = dict(prev[key]); old['stale'] = True
            leagues.append(old)
            print('kept the last good table for', key, 'from', old.get('fetched_at'), flush=True)
        else:
            leagues.append({'key': key, 'name': name, 'season': '2026-2027', 'rows': [],
                            'matches': 0, 'fetched_at': None, 'stale': True})
    data = {'source': 'football-data.co.uk results, table computed here', 'generated_at': now, 'leagues': leagues}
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
