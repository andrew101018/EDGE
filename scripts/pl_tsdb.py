#!/usr/bin/env python3
"""EDGE - pl_tsdb.py
Premier League fixtures and scores from TheSportsDB's free API (official endpoints, paced, a handful of
requests per pass; terms: https://www.thesportsdb.com/docs_terms_of_use.php). Publishes pl-tsdb.json to the
`live` branch (not main, so no site rebuild). NOT live: GitHub scheduling and the source can lag by minutes.
Usage: python3 scripts/pl_tsdb.py <worktree_dir_on_live_branch> [run_seconds] [interval_seconds]"""
import json, os, subprocess, sys, time
import feed_gate, tsdb_http
from datetime import datetime, timedelta, timezone

KEY = (os.environ.get('TSDB_KEY') or '123').strip()
BASE = 'https://www.thesportsdb.com/api/v1/json/%s/' % KEY
LEAGUE = '4328'
NAMES = {'Manchester United': 'Man Utd', 'Manchester City': 'Man City', 'Tottenham Hotspur': 'Spurs',
         'Newcastle United': 'Newcastle', 'Nottingham Forest': "Nott'm Forest", 'Brighton and Hove Albion': 'Brighton',
         'Leeds United': 'Leeds', 'Wolverhampton Wanderers': 'Wolves', 'West Ham United': 'West Ham'}
DONE = {'FT', 'AET', 'PEN', 'Match Finished'}
NOT_PLAYING = DONE | {'NS', 'PST', 'CANC', 'ABD', 'TBD', 'Not Started', '', None}

# A match cannot still be in progress this long after kickoff, extra time and penalties included. The source
# sometimes leaves a status open for hours past kickoff. Past this cap a score is a final score, so stop
# calling it live: a stale flag keeps the feed gate open long after the match ended.
STALE_LIVE = timedelta(hours=4)

def get(path):
    # The bounded 429/5xx backoff lives in the shared request path, scripts/tsdb_http.py (see FEEDS.md).
    return tsdb_http.get_events(BASE, path)

def to_int(v):
    try: return int(v)
    except Exception: return None

def build():
    now = datetime.now(timezone.utc)
    lo, hi = now - timedelta(days=3), now + timedelta(days=8)
    evs = {}
    rounds, dated, upcoming = set(), [], []
    for path in ('eventspastleague.php?id=' + LEAGUE, 'eventsnextleague.php?id=' + LEAGUE):
        for e in get(path):
            evs[e['idEvent']] = e
        time.sleep(2)
    for e in list(evs.values()):
        try: k = datetime.fromisoformat(e['strTimestamp']).replace(tzinfo=timezone.utc)
        except Exception: continue
        r, season = to_int(e.get('intRound')), e.get('strSeason')
        if lo <= k <= hi and r and season:
            rounds.add((r, season))
            dated.append((k, r, season))
            if k >= now and e.get('strStatus') not in DONE | {'PST', 'CANC', 'ABD'}:
                upcoming.append((k, r, season))
    picks = []
    if dated:
        # The rolling list currently returns one match from round 17, not round 18.
        # Always ask for the next numbered round as well; keep the up-to-three-call budget.
        _, r, season = min(upcoming) if upcoming else max(dated)
        picks = [(r, season), (r + 1, season)]
        past = sorted((prev for prev in rounds if prev[1] == season and prev[0] < r), reverse=True)
        if past:
            picks.append(past[0])
        elif r > 1:
            picks.append((r - 1, season))
    for r, s in picks:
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
        stale = hs is not None and k < now - STALE_LIVE
        done = st in DONE or stale
        live = (st not in NOT_PLAYING) and hs is not None and not stale
        if live or (not done and timedelta(minutes=-50) <= now - k < timedelta(hours=3)):
            active = True
        if not (lo <= k <= hi): continue
        h, a = e.get('strHomeTeam'), e.get('strAwayTeam')
        out.append({'id': e.get('idEvent'), 'kickoff': k.strftime('%Y-%m-%dT%H:%M:%SZ'), 'gw': to_int(e.get('intRound')),
                    'home': NAMES.get(h, h), 'away': NAMES.get(a, a),
                    'hs': hs if (done or live) else None, 'as': as_ if (done or live) else None,
                    'finished': done, 'live': live})
    out.sort(key=lambda m: (m['kickoff'], m['home']))
    return out, active

def git(d, *a):
    return subprocess.run(['git', '-C', d, *a], capture_output=True, text=True)

def load_lag(d):
    """The lag log from the previous publish: when our own clock first saw each match in play,
    with a score, and final. Keyed by event id, pruned to the last 14 days. Never fatal."""
    try:
        prev = json.load(open(os.path.join(d, 'pl-tsdb.json'), encoding='utf-8'))
        lag = prev.get('lag') or {}
        cut = (datetime.now(timezone.utc) - timedelta(days=14)).strftime('%Y-%m-%dT%H:%M:%SZ')
        return {k: v for k, v in lag.items() if (v.get('kickoff') or '') >= cut}
    except Exception:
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
    data = {'source': 'TheSportsDB (free API)', 'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'matches': matches}
    if lag:
        data['lag'] = lag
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
    if not feed_gate.should_run(os.path.join(d, 'pl-tsdb.json')):
        out = os.environ.get('GITHUB_OUTPUT')
        if out:
            with open(out, 'a') as f: f.write('active=false\ngated=true\n')
        return
    run = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    interval = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    end = time.time() + run
    lag = load_lag(d)
    while True:
        matches, active = build()
        try:
            lag = update_lag(lag, matches)
        except Exception as ex:
            print('lag log skipped', str(ex)[:80], flush=True)
        publish(d, matches, lag)
        print('calls: %d peak10: %d' % (tsdb_http.calls(reset=True), tsdb_http.peak(reset=True)), flush=True)
        if not active or time.time() + interval > end: break
        time.sleep(interval)
    out = os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out, 'a') as f: f.write('active=%s\n' % ('true' if active else 'false'))
    print('match window active:', active, flush=True)

if __name__ == '__main__':
    main()
