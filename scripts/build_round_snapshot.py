"""Write a snapshot of site/data.json into round.html.

The point is that the first paint has real scores without waiting for a network
request, and the page's own timestamp says how old the snapshot is. The page
still fetches data.json and replaces the snapshot. Run after any match refresh.
"""
import datetime
import json
import os
import re
import zoneinfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'site', 'data.json')
PAGE = os.path.join(ROOT, 'round.html')
CAIRO = zoneinfo.ZoneInfo('Africa/Cairo')
MARK = re.compile(r'(<script type="application/json" id="roundSnap">).*?(</script>)', re.S)


def cairo_day(iso):
    try:
        return datetime.datetime.fromisoformat(iso).astimezone(CAIRO).date()
    except Exception:
        return None


def main():
    data = json.load(open(DATA, encoding='utf-8'))
    now = datetime.datetime.now(CAIRO)
    lo = (now - datetime.timedelta(days=2)).date()
    hi = (now + datetime.timedelta(days=5)).date()
    groups = []
    for g in data.get('matches', []):
        items = [m for m in (g.get('items') or [])
                 if (d := cairo_day(m.get('date') or '')) and lo <= d <= hi]
        if items:
            groups.append({'league': g.get('league'), 'items': items})
    snap = {'matches_updated_at': data.get('matches_updated_at'), 'matches': groups}
    js = json.dumps(snap, ensure_ascii=False, separators=(',', ':'))
    page = open(PAGE, encoding='utf-8').read()
    if not MARK.search(page):
        raise SystemExit('round.html: snapshot marker not found')
    page = MARK.sub(lambda m: m.group(1) + js + m.group(2), page, count=1)
    open(PAGE, 'w', encoding='utf-8').write(page)
    print(f"round snapshot: {len(groups)} leagues, "
          f"{sum(len(g['items']) for g in groups)} matches, {len(js)} bytes, "
          f"stamp {snap['matches_updated_at']}")


if __name__ == '__main__':
    main()
