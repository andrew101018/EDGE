#!/usr/bin/env python3
"""EDGE - leagues_tsdb.py
Fixtures and scores for La Liga, Serie A, Bundesliga, Ligue 1, Champions League, the Egyptian league,
Eredivisie, the Turkish Super Lig, MLS and Liga MX from
TheSportsDB's free API (official endpoints; terms: https://www.thesportsdb.com/docs_terms_of_use.php).
One paced pass per run (about 4 s between calls, well under the free rate limit). Publishes leagues-tsdb.json to the
`live-leagues` branch (not main, so no site rebuild). NOT live: GitHub scheduling and the source's community-fed scores lag.
Usage: python3 scripts/leagues_tsdb.py <worktree_dir_on_live-leagues_branch>"""
import json, os, subprocess, sys, time, urllib.request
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

# --- The Egyptian league's own match list is the source of record for days and kick-offs ---
# egyptianproleague.com/league/matches is an Angular app that reads this endpoint, one call per day.
# The `date` field it returns is UTC: round 13 read 15:00/18:00 there for the 17:00/20:00 Cairo
# kick-offs the league published, and yallakora renders the same list in Cairo time. Checked
# 25 Dec 2026 against rounds 13-16: TheSportsDB was wrong on 8 of round 13's 10 fixtures (6 days,
# 2 kick-offs) because it carries provisional slots, right on all of rounds 14 and 16, and wrong
# on one round-15 kick-off. So dates and times come from here, and TheSportsDB is kept for team
# identity, crests, scores and status.
EGY_API = 'https://egypl-api.azurewebsites.net/Auth/1667/matches/%s'
EGY_TEAMS = {
    'بيراميدز': 'Pyramids', 'المقاولون العرب': 'Al-Mokawloon al-Arab', 'سموحة': 'Smouha',
    'مودرن سبورت': 'Modern Sport', 'الزمالك': 'Zamalek', 'وادي دجلة': 'Wadi Degla',
    'الجونة': 'El Gouna', 'الأهلي': 'Al Ahly', 'غزل المحلة': 'Ghazl El Mahalla', 'زد': 'ZED',
    'بتروجت': 'Petrojet', 'م.السويس بتروجت': 'Petrojet', 'م. السويس بتروجت': 'Petrojet',
    'الشرقية إنبي': 'ENPPI', 'إنبي': 'ENPPI', 'بترول أسيوط': 'Asyut Petroleum',
    'طلائع الجيش': "Tala'ea El Gaish", 'أبو قير للأسمدة': 'Abou Qir Fertilizers',
    'أبو قير للاسمدة': 'Abou Qir Fertilizers', 'القناة': 'El Qanah',
    'سيراميكا كليوباترا': 'Ceramica Cleopatra', 'البنك الأهلي': 'National Bank of Egypt',
    'الاتحاد السكندري': 'Al Ittihad Alexandria', 'المصري': 'Al Masry',
}


def _egy_name(raw):
    """The league feed's Arabic team name -> the name TheSportsDB uses for the same club."""
    n = (raw or '').strip().replace('\u200f', '').replace('\u0640', '')
    if n in EGY_TEAMS:
        return EGY_TEAMS[n]
    flat = n.replace(' ', '')
    for k, v in EGY_TEAMS.items():
        if k.replace(' ', '') == flat:
            return v
    return None


def egy_league_kickoffs(now, lo, hi):
    """The league's own list: {(home, away): kickoff}, the played ones with scores, and whether the read was clean.

    The second dict is what the page is reconciled against: any fixture the league says is finished,
    with both scores, is a match that happened, whatever a third-party list says about it.
    """
    got, played, days, fails, unknown = {}, {}, 0, 0, set()
    last_error = [None]
    d = (lo - timedelta(days=1)).date()
    end = (hi + timedelta(days=1)).date()
    while d <= end:
        rows = []
        try:
            with urllib.request.urlopen(EGY_API % d.isoformat(), timeout=20) as r:
                rows = json.load(r) or []
            days += 1
        except Exception as ex:
            fails += 1
            last_error[0] = '%s on %s' % (str(ex)[:70], d.isoformat())
            print('egy league feed: %s unreadable (%s)' % (d.isoformat(), str(ex)[:70]), flush=True)
        for m in rows:
            h, a = _egy_name(m.get('homeTeamName')), _egy_name(m.get('awayTeamName'))
            if not h or not a:
                unknown.add((m.get('homeTeamName'), m.get('awayTeamName')))
                continue
            stamp = str(m.get('date') or '')
            if len(stamp) == 19:
                got[(h, a)] = stamp + 'Z'
                hs, as_ = m.get('homeScore'), m.get('awayScore')
                if hs is not None and as_ is not None:
                    played[(h, a)] = {'kickoff': stamp + 'Z', 'hs': hs, 'as': as_,
                                      'round': m.get('week'), 'stadium': m.get('stadiumName')}
        d += timedelta(days=1)
        time.sleep(0.3)
    for u in sorted(unknown):
        print('egy league feed: unmapped team name, fixture skipped: %r v %r' % u, flush=True)
    return got, played, (fails == 0 and days > 0 and bool(got)), last_error[0]


def apply_egy_dates(matches, prev_entry, now, lo, hi):
    """Put the league's day and kick-off on every Egyptian fixture; never fall back to provisional slots.

    If the league feed cannot be read on this pass, the dates already published for the same
    fixtures are kept, and a fixture with no published date is marked date_unverified instead of
    being given TheSportsDB's provisional slot. That fallback is what put the wrong days on the
    page for round 13.

    Returns (matches, status). The status is published with the feed so that a read that has been
    failing for a long time stops being a line in a log: one bad pass is weather, a day of them
    means the source of record is not reachable from where the site is built, and a page serving
    cached dates forever is stale even when the log says why.
    """
    prev_matches = (prev_entry or {}).get('matches') or []
    prev_status = (prev_entry or {}).get('egy_league_status') or {}
    got, league_played, ok, err = egy_league_kickoffs(now, lo, hi)
    prev = {(p.get('home'), p.get('away')): p.get('kickoff') for p in (prev_matches or [])}
    used = missed = kept = unverified = 0
    for m in matches:
        key = (m.get('home'), m.get('away'))
        if ok and key in got:
            m['kickoff'] = got[key]
            m['date_source'] = 'egy-league'
            used += 1
        elif key in prev and prev[key]:
            m['kickoff'] = prev[key]
            m['date_source'] = 'egy-league-cached'
            kept += 1
        else:
            m['date_unverified'] = True
            unverified += 1
        if ok and key not in got:
            missed += 1
    if not ok:
        print('EGYPTIAN LEAGUE FEED UNREADABLE: keeping the last published dates for %d fixture(s), '
              '%d left unverified. Not using TheSportsDB provisional slots.' % (kept, unverified), flush=True)
    elif missed:
        print('egy league feed: %d fixture(s) not in the league list, date left as it was' % missed, flush=True)
    # --- reconcile the published set against the league's played set, every pass ---
    # carry_played below only compares a pass with the pass before it, so it is blind to the day it
    # was introduced: the page had already lost nine played Egyptian matches between 22 and 24
    # December before anyone looked. This compares the page against the source of record itself, so
    # drift is corrected in the pass that notices it, in either direction, without a person.
    if ok:
        have = {(m.get('home'), m.get('away')): m for m in matches}
        for key in sorted(have):
            lp = league_played.get(key)
            if not lp:
                continue
            m = have[key]
            if m.get('hs') is not None and (m.get('hs'), m.get('as')) != (lp['hs'], lp['as']):
                print('EGYPT SCORE DISAGREES %s v %s: page %s-%s, league %s-%s. Left as published, not overwritten.'
                      % (key[0], key[1], m.get('hs'), m.get('as'), lp['hs'], lp['as']), flush=True)
        restored = []
        for key, lp in sorted(league_played.items()):
            if key in have:
                continue
            k = _k(lp['kickoff'])
            if not k or not (lo <= k <= now):
                continue
            matches.append({'kickoff': lp['kickoff'], 'round': lp.get('round'), 'home': key[0], 'away': key[1],
                            'hs': lp['hs'], 'as': lp['as'], 'finished': True, 'live': False,
                            'restored_from': 'egy-league'})
            restored.append(key)
        if restored:
            matches.sort(key=lambda x: (x.get('kickoff') or '', x.get('home') or ''))
            print('EGYPT RESTORED %d played fixture(s) the page was missing, from the league: %s' % (
                len(restored), ', '.join('%s v %s' % r for r in restored)), flush=True)
        page_days, league_days = {}, {}
        for m in matches:
            d = _cairo_day(m.get('kickoff'))
            if d and m.get('hs') is not None and m.get('as') is not None:
                page_days[d] = page_days.get(d, 0) + 1
        for lp in league_played.values():
            d = _cairo_day(lp['kickoff'])
            if d:
                league_days[d] = league_days.get(d, 0) + 1
        today = now.astimezone(CAIRO).date()
        for d in sorted(set(page_days) | set(league_days)):
            if d > today:
                continue
            p_, l_ = page_days.get(d, 0), league_days.get(d, 0)
            print('egy played %s: league %d, page %d' % (d.isoformat(), l_, p_), flush=True)
            if p_ != l_:
                print('EGYPT PLAYED-COUNT MISMATCH %s: the league lists %d finished match(es), the page shows %d. '
                      'The league is the source of record.' % (d.isoformat(), l_, p_), flush=True)

    stamp = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    if ok:
        status = {'last_ok_at': stamp, 'unreadable_since': None, 'last_error': None}
    else:
        status = {'last_ok_at': prev_status.get('last_ok_at'),
                  'unreadable_since': prev_status.get('unreadable_since') or stamp,
                  'last_error': err}
        since = _k(status['unreadable_since'])
        age = (now - since).total_seconds() / 3600.0 if since else 0.0
        print('egy league feed has been unreadable for %.1f h since %s' % (age, status['unreadable_since']), flush=True)
        if age >= 24:
            print('EGYPTIAN LEAGUE FEED UNREADABLE FOR OVER A DAY: the source of record is not reachable '
                  'from this runner. Cached dates are still being served. Tell the parent agent.', flush=True)
    print('egy league dates: %d from the league, %d cached, %d unverified' % (used, kept, unverified), flush=True)
    matches.sort(key=lambda x: (x.get('kickoff') or '', x.get('home') or ''))
    return matches, status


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
    evs, rounds, eligible_mx, ok = {}, set(), [], False
    for path in ('eventspastleague.php?id=' + lid, 'eventsnextleague.php?id=' + lid):
        r = get(path)
        time.sleep(PAUSE)
        if r is None: continue
        ok = True
        for e in r: evs[e['idEvent']] = e
    for e in list(evs.values()):
        k = ts(e)
        r, season = to_int(e.get('intRound')), e.get('strSeason')
        if k and r and season:
            rounds.add((r, season))
            if lid == '4350' and lo <= k <= hi and 1 <= r <= 17:
                eligible_mx.append((k, r, season))
    if rounds:
        # Fetch the current round and the next one, not the two lowest round numbers.
        # On 24 Dec 2026 the Egyptian feed stopped at round 12: eventsnextleague.php for 4829
        # returned a single stale round-6 fixture from 11 October, so the next round was never
        # in `rounds`, and sorted(rounds)[:2] spent both round calls on old rounds. Round 13
        # (27-29 December, Pyramids v Zamalek among them) was on the source all along at
        # eventsround.php. The highest round seen is the current one; its successor is the next.
        top_r, top_s = max(rounds)
        if eligible_mx:
            # The Apertura and Clausura reuse round numbers in the same season. A December
            # playoff was numbered 200; that must not outrank the dated January opener.
            ahead = [entry for entry in eligible_mx if entry[0] >= now]
            _, top_r, top_s = min(ahead) if ahead else max(eligible_mx)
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


CAIRO = timezone(timedelta(hours=2))


def _cairo_day(value):
    k = _k(value)
    return k.astimezone(CAIRO).date() if k else None


def carry_played(new, old, now):
    """Keep a fixture the source has stopped listing for a day that is already over.

    carry_forward above covers the last six hours, which is about a match being on. This covers the
    other half: a published day must never lose a fixture because an upstream list got thinner
    between passes. On 25 Dec the Egyptian past-league list returned a single event, and two
    fixtures played on 24 December fell out of the feed: the page went from three matches that day
    to one. A source that can be read but has got thinner silently deletes matches that did happen,
    which is the same failure as a cached date, only inverted.

    A fixture is matched on home and away, not on kickoff, so a corrected kick-off is not mistaken
    for a lost fixture. Anything the previous feed published whose match has started is kept and
    logged; nothing is dropped quietly.
    """
    if not old:
        return new, []
    have = {(m.get('home'), m.get('away')) for m in new}
    kept = []
    for m in old:
        k = _k(m.get('kickoff'))
        if not k or k >= now:
            continue
        if (m.get('home'), m.get('away')) in have:
            continue
        kept.append(m)
        new.append(m)
    if kept:
        new.sort(key=lambda m: (m.get('kickoff') or '', m.get('home') or ''))
    return new, kept


def day_counts(matches):
    """{Cairo date: number of fixtures} for a feed's match list."""
    out = {}
    for m in matches or []:
        d = _cairo_day(m.get('kickoff'))
        if d:
            out[d] = out.get(d, 0) + 1
    return out


def report_day_shrink(new, old, kept, label):
    """Say it in the log when a published day would have come out smaller than it was."""
    before, after = day_counts(old), day_counts(new)
    for d in sorted(before):
        if after.get(d, 0) < before[d]:
            print('%s: %s would have gone from %d fixture(s) to %d; kept %d it dropped' % (
                label, d.isoformat(), before[d], after.get(d, 0),
                len([m for m in kept if _cairo_day(m.get('kickoff')) == d])), flush=True)
    if kept:
        print('%s: kept %d played fixture(s) the source no longer lists: %s' % (
            label, len(kept), ', '.join('%s v %s (%s)' % (m.get('home'), m.get('away'), (m.get('kickoff') or '')[:10]) for m in kept)), flush=True)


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
    # Three weeks forward, not eight days. A winter break pushes the next round of Serie A, Ligue 1,
    # the Bundesliga, the Eredivisie, Liga MX and the Champions League past an eight-day edge, so those
    # competitions sat with no fixtures at all while their source had the round. The round calls below
    # already fetch the next round whatever the window; this only stops the filter from throwing it away.
    lo, hi = now - timedelta(days=4), now + timedelta(days=21)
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
        egy_status = None
        if key == 'egypt':
            m, egy_status = apply_egy_dates(m, prev.get(key) or {}, now, lo, hi)
        old_m = (prev.get(key) or {}).get('matches') or []
        m, carried = carry_forward(m, old_m, now)
        m, played = carry_played(m, old_m, now)
        if played:
            report_day_shrink(m, old_m, played, 'leagues/' + key)
        if carried:
            print('carried forward %d fixture(s) for %s: %s' % (
                len(carried), key, ', '.join('%s v %s' % (c.get('home'), c.get('away')) for c in carried)), flush=True)
        entry = {'key': key, 'matches': m, 'updated_at': now.strftime('%Y-%m-%dT%H:%M:%SZ')}
        if egy_status is not None:
            entry['egy_league_status'] = egy_status
        leagues.append(entry)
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
