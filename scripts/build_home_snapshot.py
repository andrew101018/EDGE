"""Write a snapshot of the two live feeds into index.html.

The home strip used to be empty at first paint and filled in when the feed fetch
landed, which moved everything under it. The page now carries the last known strip
and its own timestamp; the page still fetches and replaces it.
"""
import datetime
import json
import os
import re
import urllib.request
import zoneinfo

ROOT = '.'
PAGE = 'index.html'
CAIRO = zoneinfo.ZoneInfo('Africa/Cairo')
PL_URL = 'https://raw.githubusercontent.com/andrew101018/EDGE/live/pl-tsdb.json'
LG_URL = 'https://raw.githubusercontent.com/andrew101018/EDGE/live-leagues/leagues-tsdb.json'
MARK = re.compile(r'(<script type="application/json" id="homeSnap">).*?(</script>)', re.S)


def get(url, local=None):
    # A feed workflow has just written the file it published, so prefer that copy: raw
    # serves through a CDN that can lag a few seconds behind the push.
    if local and os.path.exists(local):
        try:
            return json.load(open(local, encoding='utf-8'))
        except Exception:
            pass
    req = urllib.request.Request(url, headers={'User-Agent': 'edge-site-build'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode('utf-8'))


def keep(m, lo, hi):
    try:
        d = datetime.datetime.fromisoformat(str(m.get('kickoff')).replace('Z', '+00:00')).astimezone(CAIRO).date()
    except Exception:
        return False
    return lo <= d <= hi


def main():
    now = datetime.datetime.now(CAIRO)
    lo, hi = (now - datetime.timedelta(days=2)).date(), (now + datetime.timedelta(days=5)).date()
    snap = {}
    try:
        pl = get(PL_URL, '/tmp/live/pl-tsdb.json')
        pl['matches'] = [m for m in (pl.get('matches') or []) if keep(m, lo, hi)]
        snap['pl'] = pl
    except Exception as e:
        print('pl feed:', e)
    try:
        lg = get(LG_URL, '/tmp/live/leagues-tsdb.json')
        for L in lg.get('leagues') or []:
            L['matches'] = [m for m in (L.get('matches') or []) if keep(m, lo, hi)]
        snap['lg'] = lg
    except Exception as e:
        print('leagues feed:', e)
    if not snap:
        raise SystemExit('both feeds failed, leaving the page alone')
    js = json.dumps(snap, ensure_ascii=False, separators=(',', ':'))
    page = open(PAGE, encoding='utf-8').read()
    if not MARK.search(page):
        raise SystemExit('index.html: homeSnap marker not found')
    page = MARK.sub(lambda m: m.group(1) + js + m.group(2), page, count=1)
    open(PAGE, 'w', encoding='utf-8').write(page)
    print('home snapshot: %d bytes, pl %s, leagues %d' % (
        len(js), (snap.get('pl') or {}).get('generated_at'), len((snap.get('lg') or {}).get('leagues') or [])))


if __name__ == '__main__':
    main()
