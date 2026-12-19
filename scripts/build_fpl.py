#!/usr/bin/env python3
"""EDGE — build_fpl.py
Generates fpl/gw<N>.html (one static page per Premier League Fantasy gameweek)
plus fpl/index.html, from the official FPL API (fantasy.premierleague.com).
Run before each gameweek:  python3 scripts/build_fpl.py   (from repo root)
Manual refresh: rerun and commit when a new gameweek approaches.
"""
import json, os, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_videos import socials
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'fpl')
BASE = 'https://andrew101018.github.io/EDGE/'
CAIRO = ZoneInfo('Africa/Cairo')
API = 'https://fantasy.premierleague.com/api'

DAYS_AR = ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد']
MONTHS_AR = {'01': 'يناير', '02': 'فبراير', '03': 'مارس', '04': 'أبريل', '05': 'مايو', '06': 'يونيو',
             '07': 'يوليو', '08': 'أغسطس', '09': 'سبتمبر', '10': 'أكتوبر', '11': 'نوفمبر', '12': 'ديسمبر'}

STYLE = """
body { background:#0b0d10; color:#f4f1ea; font-family:'Segoe UI',Tahoma,sans-serif; direction:rtl; margin:0; padding-bottom:40px; }
.wrap { max-width:760px; margin:0 auto; padding:0 14px; }
h1 { color:#ff8a1f; font-size:1.5em; margin:18px 0 4px; }
.sub { color:#a8a29a; font-size:.85em; margin-bottom:18px; }
.vd-soc { display:flex; flex-wrap:wrap; gap:8px; margin:10px 0 4px; }
.vd-soc a { background:#111317; border:1px solid #2b2f36; border-radius:20px; padding:7px 14px; color:#f4f1ea; font-size:.82em; font-weight:bold; text-decoration:none; }
.vd-back { display:inline-block; background:#111317; border:1px solid #2b2f36; border-radius:20px; padding:8px 18px; color:#a8a29a; text-decoration:none; margin:14px 14px 4px; font-weight:bold; }
.fpl-deadline { background:#3b2f0b; border:1px solid #ff8a1f; border-radius:12px; padding:14px 16px; margin:16px 0; }
.fpl-deadline .t { color:#ff8a1f; font-weight:bold; font-size:1.05em; }
.fpl-deadline .d { color:#fde68a; font-size:.9em; margin-top:4px; }
.fpl-match { background:#111317; border:1px solid #2b2f36; border-radius:12px; padding:12px 14px; margin-bottom:10px; }
.fpl-when { color:#ff8a1f; font-size:.8em; font-weight:bold; margin-bottom:4px; }
.fpl-teams { font-weight:bold; font-size:.98em; line-height:1.6; }
.fpl-gw { background:#111317; border:1px solid #2b2f36; border-radius:12px; padding:14px; margin-bottom:12px; display:block; text-decoration:none; color:#f4f1ea; }
.fpl-gw .t { font-weight:bold; }
.fpl-gw .m { color:#8a857c; font-size:.8em; margin-top:4px; }
"""

HEAD = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta property="og:site_name" content="Edge Football">
<meta property="og:locale" content="ar_AR">
<meta property="og:type" content="website">
<meta property="og:title" content="فانتازي الدوري الإنجليزي | Edge Football">
<meta property="og:description" content="مواعيد غلق التعديلات وماتشات كل جولة بتوقيت القاهرة">
<meta property="og:image" content="https://cdn.jsdelivr.net/gh/andrew101018/EDGE@main/photo_2024-09-05_19-57-28.jpg">
<meta name="twitter:card" content="summary">
"""

def fetch(path):
    with urllib.request.urlopen(API + path, timeout=30) as r:
        return json.load(r)

def fmt(dt):
    h = dt.hour
    suffix = 'ص' if h < 12 else 'م'
    h12 = h % 12 or 12
    return f"{DAYS_AR[dt.weekday()]} {dt.day} {MONTHS_AR[f'{dt.month:02d}']} · {h12}:{dt.minute:02d} {suffix}"

def gw_page(gw, deadline, fixtures, updated, locked=False):
    rows = '\n'.join(
        f"""<div class="fpl-match"><div class="fpl-when">{fmt(k)}</div><div class="fpl-teams">{h} × {a}</div></div>"""
        for k, h, a in fixtures)
    return HEAD + f"""<title>فانتازي الدوري الإنجليزي — الجولة {gw} | Edge Football</title>
<link rel="canonical" href="{BASE}fpl/gw{gw}.html">
<meta name="description" content="موعد غلق التعديلات وماتشات الجولة {gw} في فانتازي الدوري الإنجليزي بتوقيت القاهرة">
<style>{STYLE}</style>
</head>
<body>
<nav><a class="vd-back" href="index.html">🔮 كل الجولات</a><a class="vd-back" href="{BASE}">⚽ الصفحة الرئيسية</a><a class="vd-back" href="{BASE}#fantasy">🎮 فانتازي على الموقع</a><a class="vd-back" href="{BASE}store/">🛒 Edge Store</a><a class="vd-back" href="https://andrew101018.github.io/EDGE/store/">🛒 Edge Store</a><a class="vd-back" href="https://andrew101018.github.io/EDGE/links.html">🔗 كل قنواتنا</a></nav>
<div class="wrap">
<h1>🔮 الجولة {gw}</h1>
<div class="sub">فانتازي الدوري الإنجليزي · المواعيد بتوقيت القاهرة</div>
{socials()}
<div class="fpl-deadline"><div class="t">{'🔒 اتقفلت' if locked else '⏰ قفل التعديلات'}: {fmt(deadline)}</div><div class="d">{'التشكيلة والتبديلات اتقفلت للجولة دي' if locked else 'بعد المعاد ده التشكيلة والتبديلات بتتقفل للجولة دي'}</div></div>
<h1 style="font-size:1.15em;">📅 ماتشات الجولة</h1>
{rows}
<div class="sub" style="margin-top:16px;">المصدر: الموقع الرسمي لفانتازي الدوري الإنجليزي · آخر تحديث {updated}</div>
</div>
<script src="../share-bar.js" defer></script>\n<script src="https://andrew101018.github.io/EDGE/analytics.js" defer></script>\n</body>
</html>
"""

def index_page(gws, updated):
    cards = '\n'.join(
        f"""<a class="fpl-gw" href="gw{n}.html"><div class="t">🔮 الجولة {n}</div><div class="m">قفل التعديلات: {d}</div></a>"""
        for n, d in gws)
    return HEAD + """<title>فانتازي الدوري الإنجليزي — الجولات | Edge Football</title>
<link rel="canonical" href=\"""" + BASE + """fpl/">
<meta name="description" content="صفحة ثابتة لكل جولة من فانتازي الدوري الإنجليزي: موعد القفل والماتشات بتوقيت القاهرة">
<style>""" + STYLE + """</style>
</head>
<body>
<nav><a class="vd-back" href=\"""" + BASE + """">⚽ الصفحة الرئيسية</a><a class="vd-back" href=\"""" + BASE + """#fantasy">🎮 فانتازي على الموقع</a><a class="vd-back" href="https://andrew101018.github.io/EDGE/store/">🛒 Edge Store</a><a class="vd-back" href="https://andrew101018.github.io/EDGE/links.html">🔗 كل قنواتنا</a></nav>
<div class="wrap">
<h1>🔮 فانتازي الدوري الإنجليزي</h1>
<div class="sub">صفحة ثابتة لكل جولة · المواعيد بتوقيت القاهرة</div>
""" + socials() + """
""" + cards + f"""
<div class="sub" style="margin-top:16px;">المصدر: الموقع الرسمي لفانتازي الدوري الإنجليزي · آخر تحديث {updated}</div>
</div>
<script src="../share-bar.js" defer></script>\n<script src="https://andrew101018.github.io/EDGE/analytics.js" defer></script>\n</body>
</html>
"""

def main():
    boot = fetch('/bootstrap-static/')
    teams = {t['id']: t['name'] for t in boot['teams']}
    now_utc = datetime.now(timezone.utc)
    def dl(e):
        return datetime.fromisoformat(e['deadline_time'].replace('Z', '+00:00'))
    # Pages for: every unfinished gameweek whose deadline has passed (locked, still being played),
    # plus the next open gameweek, so the next page is live before its deadline.
    open_gws = sorted((e for e in boot['events'] if not e['finished'] and dl(e) > now_utc), key=lambda e: e['id'])
    locked = [e['id'] for e in boot['events'] if not e['finished'] and dl(e) <= now_utc]
    targets = sorted(set(locked) | {e['id'] for e in open_gws[:1]})
    events = {e['id']: e for e in boot['events']}
    updated = fmt(datetime.now(timezone.utc).astimezone(CAIRO))
    os.makedirs(OUT, exist_ok=True)
    gws = []
    for n in targets:
        e = events[n]
        deadline = datetime.fromisoformat(e['deadline_time'].replace('Z', '+00:00')).astimezone(CAIRO)
        fixtures = sorted(
            ((datetime.fromisoformat(x['kickoff_time'].replace('Z', '+00:00')).astimezone(CAIRO),
              teams[x['team_h']], teams[x['team_a']])
             for x in fetch(f'/fixtures/?event={n}') if x['kickoff_time']),
            key=lambda t: t[0])
        open(os.path.join(OUT, f'gw{n}.html'), 'w', encoding='utf-8').write(
            gw_page(n, deadline, fixtures, updated, locked=deadline <= now_utc))
        gws.append((n, fmt(deadline)))
    # keep archive links: older pages already on disk stay listed (newest first)
    import re
    built = {n for n, _ in gws}
    old = []
    for fn in os.listdir(OUT):
        m = re.fullmatch(r'gw(\d+)\.html', fn)
        if m and int(m.group(1)) not in built:
            n = int(m.group(1))
            d = events[n]['deadline_time'] if n in events else None
            label = fmt(datetime.fromisoformat(d.replace('Z', '+00:00')).astimezone(CAIRO)) if d else ''
            old.append((n, label))
    allg = sorted(gws + old, key=lambda t: -t[0])
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(index_page(allg, updated))
    print(f"built fpl pages for gameweeks {[n for n, _ in gws]} (updated {updated})")

if __name__ == '__main__':
    main()
