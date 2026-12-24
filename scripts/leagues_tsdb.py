#!/usr/bin/env python3
"""EDGE - leagues_tsdb.py
Fixtures and scores for La Liga, Serie A, Bundesliga, Ligue 1, Champions League, the Egyptian league,
Eredivisie, the Turkish Super Lig, MLS and Liga MX from
TheSportsDB's free API (official endpoints; terms: https://www.thesportsdb.com/docs_terms_of_use.php).
One paced pass per run (about 4 s between calls, well under the free rate limit). Publishes leagues-tsdb.json to the
`live-leagues` branch (not main, so no site rebuild). NOT live: GitHub scheduling and the source's community-fed scores lag.
Usage: python3 scripts/leagues_tsdb.py <worktree_dir_on_live-leagues_branch>"""
import json, os, subprocess, sys, time
import feed_gate, tsdb_http
from datetime import datetime, timedelta, timezone

KEY = (os.environ.get('TSDB_KEY') or '123').strip()
BASE = 'https://www.thesportsdb.com/api/v1/json/%s/' % KEY
LEAGUES = [('laliga', '4335'), ('seriea', '4332'), ('bundesliga', '4331'), ('ligue1', '4334'),
           ('ucl', '4480'), ('egypt', '4829'), ('eredivisie', '4337'), ('superlig', '4339'),
           ('mls', '4346'), ('ligamx', '4350')]
DONE = {'FT', 'AET', 'PEN', 'Match Finished'}
NOT_PLAYING = DONE | {'NS', 'PST', 'CANC', 'ABD', 'TBD', 'Not Started', '', None}
# Eight seconds between calls, not four. The 429s on this chain appear at a rate, not a total: slowing the pace
# tests that without changing how many calls a pass makes (see FEEDS.md).
PAUSE = 8
# The round call is made for every round the past/next lists reveal, not only while a match is near.
# It used to be gated on "a match is on or about to start", to save calls: that was wrong, because the
# round call is not per-round detail, it is the only complete list of a round's fixtures. Measured on
# 22 Dec 2026: next-events returned one Egyptian fixture for round 12 while round returned all ten, so a
# gated pass published a one-match round (see FEEDS.md). pl_tsdb.py and seriea_live.py already call round
# unconditionally; this script was the only one that did not.

# A match cannot still be in progress this long after kickoff, extra time and penalties included. The source
# sometimes leaves a status open for hours (Liga MX, 14 Dec: still "live" 14 hours after kickoff). Past this
# cap a score is a final score, so stop calling it live: a stale flag keeps the feed gate open all night and
# draws a live badge for a match that ended hours ago.
STALE_LIVE = timedelta(hours=4)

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

def league(lid, now, lo, hi):
    evs, rounds, ok = {}, set(), False
    for path in ('eventspastleague.php?id=' + lid, 'eventsnextleague.php?id=' + lid):
        r = get(path)
        time.sleep(PAUSE)
        if r is None: continue
        ok = True
        for e in r: evs[e['idEvent']] = e
    for e in list(evs.values()):
        k = ts(e)
        if k and e.get('intRound') and e.get('strSeason'):
            rounds.add((int(e['intRound']), e['strSeason']))
    if rounds:
        # Fetch the current round and the next one, not the two lowest round numbers.
        # On 24 Dec 2026 the Egyptian feed stopped at round 12: eventsnextleague.php for 4829
        # returned a single stale round-6 fixture from 11 October, so the next round was never
        # in `rounds`, and sorted(rounds)[:2] spent both round calls on old rounds. Round 13
        # (27-29 December, Pyramids v Zamalek among them) was on the source all along at
        # eventsround.php. The highest round seen is the current one; its successor is the next.
        top_r, top_s = max(rounds)
        for r in (top_r, top_r + 1):
            rr = get('eventsround.php?id=%s&r=%s&s=%s' % (lid, r, top_s))
            time.sleep(PAUSE)
            if rr is None: continue
            for e in rr: evs[e['idEvent']] = e
    out = []
    for e in evs.values():
        k = ts(e)
        if not k or not (lo <= k <= hi) or e.get('strStatus') == 'PST': continue
        st = e.get('strStatus')
        hs, as_ = to_int(e.get('intHomeScore')), to_int(e.get('intAwayScore'))
        stale = hs is not None and k < now - STALE_LIVE
        done = st in DONE or stale
        live = (st not in NOT_PLAYING) and hs is not None and not stale
        out.append({'kickoff': k.strftime('%Y-%m-%dT%H:%M:%SZ'), 'round': to_int(e.get('intRound')),
                    'home': e.get('strHomeTeam'), 'away': e.get('strAwayTeam'),
                    'hs': hs if (done or live) else None, 'as': as_ if (done or live) else None,
                    'finished': done, 'live': live})
    out.sort(key=lambda m: (m['kickoff'], m['home'] or ''))
    return out, ok


CARRY_BACK = timedelta(hours=6)   # a fixture this recent must not vanish from the feed
CARRY_FWD = timedelta(hours=1)    # nor one that is about to start


def carry_forward(new, old, now):
    """Keep a fixture the new fetch lost, while it is still relevant.

    On 16 Dec the source's own lists briefly stopped returning Al-Mokawloon v Modern Sport, so the
    publisher dropped a live fixture. The feed gate decides from the committed feed, so from that moment
    every run was told there was nothing on and the chain could not recover by itself. A match that was
    in the last published feed and is missing from this fetch, but kicked off within the last six hours or
    starts within the next one, is kept as it was rather than dropped.
    """
    if not old:
        return new, []
    have = {(m.get('home'), m.get('away'), m.get('kickoff')) for m in new}
    carried = []
    for m in old:
        k = _k(m.get('kickoff'))
        if not k or not (now - CARRY_BACK <= k <= now + CARRY_FWD):
            continue
        if (m.get('home'), m.get('away'), m.get('kickoff')) in have:
            continue
        carried.append(m)
        new.append(m)
    if carried:
        new.sort(key=lambda m: (m.get('kickoff') or '', m.get('home') or ''))
    return new, carried


def _k(value):
    try:
        return datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except Exception:
        return None

def git(d, *a):
    return subprocess.run(['git', '-C', d, *a], capture_output=True, text=True)

def main():
    d = sys.argv[1]
    if not feed_gate.should_run(os.path.join(d, 'leagues-tsdb.json')):
        out = os.environ.get('GITHUB_OUTPUT')
        if out:
            with open(out, 'a') as f:
                f.write('gated=true\n')
        return
    now = datetime.now(timezone.utc)
    lo, hi = now - timedelta(days=4), now + timedelta(days=8)
    prev = {}
    p = os.path.join(d, 'leagues-tsdb.json')
    if os.path.exists(p):
        try: prev = {x['key']: x for x in json.load(open(p, encoding='utf-8')).get('leagues', [])}
        except Exception: prev = {}
    leagues, any_ok = [], False
    for key, lid in LEAGUES:
        m, ok = league(lid, now, lo, hi)
        any_ok = any_ok or ok
        if not ok and key in prev:   # keep the last good data for a league whose requests failed
            leagues.append(prev[key]); continue
        m, carried = carry_forward(m, (prev.get(key) or {}).get('matches') or [], now)
        if carried:
            print('carried forward %d fixture(s) for %s: %s' % (
                len(carried), key, ', '.join('%s v %s' % (c.get('home'), c.get('away')) for c in carried)), flush=True)
        leagues.append({'key': key, 'matches': m, 'updated_at': now.strftime('%Y-%m-%dT%H:%M:%SZ')})
    if not any_ok:
        print('all requests failed; not publishing'); return
    print('calls: %d peak10: %d' % (tsdb_http.calls(reset=True), tsdb_http.peak(reset=True)), flush=True)
    data = {'source': 'TheSportsDB (free API)', 'generated_at': now.strftime('%Y-%m-%dT%H:%M:%SZ'),
            'window_start': lo.strftime('%Y-%m-%dT%H:%M:%SZ'), 'leagues': leagues}
    open(p, 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')
    git(d, 'add', 'leagues-tsdb.json')
    if git(d, 'rev-parse', '--verify', 'HEAD').returncode == 0: git(d, 'commit', '--amend', '-m', 'live', '--quiet')
    else: git(d, 'commit', '-m', 'live', '--quiet')
    r = git(d, 'push', '--force', 'origin', 'HEAD:refs/heads/live-leagues')
    print('published', sum(len(x['matches']) for x in leagues), 'matches, push rc', r.returncode, r.stderr.strip()[:200], flush=True)

if __name__ == '__main__':
    main()
