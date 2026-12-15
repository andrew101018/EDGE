#!/usr/bin/env python3
"""EDGE - seriea_live.py
Serie A fixtures and in-play scores from TheSportsDB's free API (official endpoints, paced).
Rewrites only the `seriea` entry of leagues-tsdb.json on the `live-leagues` branch, so the other
leagues stay exactly as the leagues-tsdb job left them.
NOT live: the source's in-play scores are community-fed and can lag, and GitHub scheduling can start late.
Usage: python3 scripts/seriea_live.py <worktree_dir_on_live-leagues_branch> [run_seconds] [interval_seconds]"""
import json, os, subprocess, sys, time
import feed_gate, tsdb_http
from datetime import datetime, timedelta, timezone

KEY = (os.environ.get('TSDB_KEY') or '123').strip()
BASE = 'https://www.thesportsdb.com/api/v1/json/%s/' % KEY
LID = '4332'
DONE = {'FT', 'AET', 'PEN', 'Match Finished'}
NOT_PLAYING = DONE | {'NS', 'PST', 'CANC', 'ABD', 'TBD', 'Not Started', '', None}
PAUSE = 4

def get(path):
    # Bounded 429/5xx backoff lives in the shared request path, scripts/tsdb_http.py (see FEEDS.md).
    try:
        return tsdb_http.get_events(BASE, path)
    except tsdb_http.TsdbError as ex:
        print('request failed', path, str(ex)[:80], flush=True)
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
        out.append({'id': e.get('idEvent'), 'kickoff': k.strftime('%Y-%m-%dT%H:%M:%SZ'), 'round': to_int(e.get('intRound')),
                    'home': e.get('strHomeTeam'), 'away': e.get('strAwayTeam'),
                    'hs': hs if (done or live) else None, 'as': as_ if (done or live) else None,
                    'finished': done, 'live': live})
    out.sort(key=lambda m: (m['kickoff'], m['home'] or ''))
    return out, ok, active

def git(d, *a):
    return subprocess.run(['git', '-C', d, *a], capture_output=True, text=True)

def load_lag(d):
    """When our own clock first saw each Serie A match in play, with a score, and final."""
    try:
        prev = json.load(open(os.path.join(d, 'leagues-tsdb.json'), encoding='utf-8'))
        for L in prev.get('leagues', []):
            if L.get('key') == 'seriea':
                cut = (datetime.now(timezone.utc) - timedelta(days=14)).strftime('%Y-%m-%dT%H:%M:%SZ')
                return {k: v for k, v in (L.get('lag') or {}).items() if (v.get('kickoff') or '') >= cut}
    except Exception:
        pass
    return {}

def update_lag(lag, matches):
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    for m in matches:
        mid = m.get('id')
        if not mid:
            continue
        rec = lag.setdefault(mid, {'kickoff': m['kickoff'], 'home': m['home'], 'away': m['away']})
        if m.get('live') and not rec.get('first_live'):
            rec['first_live'] = now
        if m.get('hs') is not None and not rec.get('first_score'):
            rec['first_score'] = now
            rec['first_score_value'] = '%s-%s' % (m.get('hs'), m.get('as'))
        if m.get('finished') and not rec.get('first_final'):
            rec['first_final'] = now
            rec['final_value'] = '%s-%s' % (m.get('hs'), m.get('as'))
    return lag

def publish(d, matches, lag=None):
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
    entry = {'key': 'seriea', 'matches': matches, 'updated_at': now}
    if lag:
        entry['lag'] = lag
    leagues.append(entry)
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
    if not feed_gate.should_run(os.path.join(d, 'leagues-tsdb.json'), 'seriea'):
        out = os.environ.get('GITHUB_OUTPUT')
        if out:
            with open(out, 'a') as f:
                f.write('active=false\ngated=true\n')
        return
    run = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    interval = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    end = time.time() + run
    active = False
    lag = load_lag(d)
    while True:
        matches, ok, active = build()
        if ok:
            try:
                lag = update_lag(lag, matches)
            except Exception as ex:
                print('lag log skipped', str(ex)[:80], flush=True)
            publish(d, matches, lag)
        else:
            print('source unreachable, keeping the published file', flush=True)
        print('calls: %d peak10: %d' % (tsdb_http.calls(reset=True), tsdb_http.peak(reset=True)), flush=True)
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
