#!/usr/bin/env python3
"""EDGE — build_fpl_cards.py
Renders the five GW16 fantasy cards (1080x1350) from the official FPL API read.

Usage: python3 scripts/build_fpl_cards.py   (from repo root, writes media/fpl/)

Identity comes from scripts/brand.py so the cards stay on-brand.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
import brand

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'media', 'fpl')
CAIRO = ZoneInfo('Africa/Cairo')
API = 'https://fantasy.premierleague.com/api'
W, H = 1080, 1350
if not os.path.exists(brand.FONT_PATH):
    brand.FONT_PATH = os.path.join(ROOT, 'fonts', 'Almarai-ExtraBold.ttf')

AR_TEAM = {
    'Arsenal': 'أرسنال', 'Aston Villa': 'أستون فيلا', 'Bournemouth': 'بورنموث',
    'Brentford': 'برينتفورد', 'Brighton': 'برايتون', 'Chelsea': 'تشيلسي',
    'Coventry City': 'كوفنتري', 'Crystal Palace': 'كريستال بالاس', 'Everton': 'إيفرتون',
    'Fulham': 'فولهام', 'Hull City': 'هال سيتي', 'Ipswich Town': 'إبسويتش',
    'Leeds': 'ليدز', 'Liverpool': 'ليفربول', 'Man City': 'مانشستر سيتي',
    'Man Utd': 'مانشستر يونايتد', 'Newcastle': 'نيوكاسل', 'Nott\'m Forest': 'نوتنغهام',
    'Spurs': 'توتنهام', 'Sunderland': 'سندرلاند',
}
AR_PLAYER = {
    'Wirtz': 'فيرتز', 'Barnes': 'بارنز', 'Hill': 'هيل', 'O.Dango': 'أودانغو',
    'McBurnie': 'مكبرني', 'Tzolakis': 'تسولاكيس', 'Mateta': 'ماتيتا',
    'Calvert-Lewin': 'كالفيرت-لوين', 'Van Hecke': 'فان هيكه', 'João Pedro': 'جواو بيدرو',
    'Virgil': 'فيرجيل', 'Cunha': 'كونا', 'Ajer': 'أير',
}
AR_DAY = {0: 'الاثنين', 1: 'الثلاثاء', 2: 'الأربعاء', 3: 'الخميس', 4: 'الجمعة', 5: 'السبت', 6: 'الأحد'}
AR_MONTH = {12: 'ديسمبر'}
AR_DIGITS = str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩')


def ar_num(n):
    return str(n).translate(AR_DIGITS)


def clock(dt):
    """Cairo clock in Arabic, always with ص or م."""
    h, m = dt.hour, dt.minute
    suffix = 'ص' if h < 12 else 'م'
    h12 = h % 12 or 12
    return f"{ar_num(h12)}:{ar_num(m):0>2} {suffix}"


def fetch(path):
    with urllib.request.urlopen(API + path, timeout=30) as r:
        return json.load(r)


def base():
    img = Image.new('RGB', (W, H), brand.BG_TOP)
    brand.gradient(img)
    d = ImageDraw.Draw(img)
    brand.brand_row(img, d)
    return img, d


def title_block(d, kicker, headline):
    d.text((W - 64, 150), kicker, font=brand.font(46), fill=brand.GOLD, anchor='ra', **brand.RTL)
    d.text((W - 64, 205), headline, font=brand.font(76), fill=brand.TEXT, anchor='ra', **brand.RTL)


def footer(d, note):
    brand.check_footer(note)  # an internal note must never reach a viewer (Main, 28 Dec 14:22)
    brand.bottom_bar(d, W, H)
    d.text((W - 64, H - 78), note, font=brand.font(34), fill=brand.SUB, anchor='ra', **brand.RTL)


def card_deadline(ev, first_fx):
    img, d = base()
    title_block(d, 'فانتازي الدوري الإنجليزي', f"الجولة {ar_num(ev['id'])}")
    dl = datetime.fromisoformat(ev['deadline_time'].replace('Z', '+00:00')).astimezone(CAIRO)
    ko = datetime.fromisoformat(first_fx['kickoff_time'].replace('Z', '+00:00')).astimezone(CAIRO)
    d.rounded_rectangle([64, 380, W - 64, 780], radius=28, fill=(17, 19, 23), outline=brand.GOLD, width=3)
    d.text((W - 100, 420), 'قفل التعديلات', font=brand.font(52), fill=brand.GOLD, anchor='ra', **brand.RTL)
    d.text((W - 100, 500), f"{AR_DAY[dl.weekday()]} {ar_num(dl.day)} {AR_MONTH[dl.month]}", font=brand.font(64), fill=brand.TEXT, anchor='ra', **brand.RTL)
    d.text((W - 100, 600), clock(dl), font=brand.font(96), fill=brand.GOLD, anchor='ra', **brand.RTL)
    d.text((W - 100, 735), 'بتوقيت القاهرة', font=brand.font(34), fill=brand.SUB, anchor='ra', **brand.RTL)
    d.text((W - 64, 830), "قبل أول ماتش في الجولة بتسعين دقيقة", font=brand.font(40), fill=brand.TEXT, anchor='ra', **brand.RTL)
    d.text((W - 64, 890), f"{AR_TEAM.get(first_fx['_h'], first_fx['_h'])} × {AR_TEAM.get(first_fx['_a'], first_fx['_a'])} — {clock(ko)}", font=brand.font(40), fill=brand.SUB, anchor='ra', **brand.RTL)
    footer(d, 'edgefootball · فانتازي الجولة ١٦')
    img.save(os.path.join(OUT, 'gw16-1-deadline.png'))


def card_fixtures(fxs):
    img, d = base()
    title_block(d, 'فانتازي الدوري الإنجليزي', 'ماتشات الجولة')
    y = 300
    for f in fxs:
        ko = datetime.fromisoformat(f['kickoff_time'].replace('Z', '+00:00')).astimezone(CAIRO)
        d.text((W - 64, y), f"{AR_DAY[ko.weekday()]} {ar_num(ko.day)} · {clock(ko)}", font=brand.font(30), fill=brand.GOLD, anchor='ra', **brand.RTL)
        d.text((W - 64, y + 38), f"{AR_TEAM.get(f['_h'], f['_h'])} × {AR_TEAM.get(f['_a'], f['_a'])}", font=brand.font(42), fill=brand.TEXT, anchor='ra', **brand.RTL)
        y += 92
    footer(d, 'edgefootball · كل الأوقات بتوقيت القاهرة')
    img.save(os.path.join(OUT, 'gw16-2-fixtures.png'))


def card_form(rows):
    img, d = base()
    title_block(d, 'فانتازي الدوري الإنجليزي', 'أعلى فورم')
    y = 330
    for name, team, form, extra in rows:
        d.text((W - 64, y), name, font=brand.font(50), fill=brand.TEXT, anchor='ra', **brand.RTL)
        d.text((64, y + 8), f"{form}", font=brand.font(46), fill=brand.GOLD, anchor='la')
        d.text((W - 64, y + 58), f"{team}{extra}", font=brand.font(32), fill=brand.SUB, anchor='ra', **brand.RTL)
        y += 130
    footer(d, 'edgefootball · الفورم آخر ٥ ماتشات')
    img.save(os.path.join(OUT, 'gw16-3-form.png'))


def card_flags(rows):
    img, d = base()
    title_block(d, 'فانتازي الدوري الإنجليزي', 'قبل ما تأكد')
    y = 330
    for name, team, status in rows:
        d.text((W - 64, y), name, font=brand.font(50), fill=brand.TEXT, anchor='ra', **brand.RTL)
        d.text((W - 64, y + 58), f"{team} · {status}", font=brand.font(34), fill=brand.RED if 'خروج' in status else brand.GOLD, anchor='ra', **brand.RTL)
        y += 130
    footer(d, 'edgefootball · الإصابات والموقوفين قبل القفل')
    img.save(os.path.join(OUT, 'gw16-4-flags.png'))


def card_decisions(rows):
    img, d = base()
    title_block(d, 'فانتازي الدوري الإنجليزي', 'تلات قرارات')
    y = 340
    body_font = brand.font(36)
    for i, (head, body) in enumerate(rows, 1):
        d.text((W - 64, y), f"{ar_num(i)}. {head}", font=brand.font(48), fill=brand.GOLD, anchor='ra', **brand.RTL)
        lines = brand.wrap(d, body, body_font, W - 140)
        yy = y + 64
        for ln in lines:
            d.text((W - 64, yy), ln, font=body_font, fill=brand.TEXT, anchor='ra', **brand.RTL)
            yy += 50
        y += 150 + 50 * len(lines)
    footer(d, 'edgefootball · الجولة ١٦')
    img.save(os.path.join(OUT, 'gw16-5-decisions.png'))


def main():
    os.makedirs(OUT, exist_ok=True)
    bs = fetch('/bootstrap-static/')
    ev = next(e for e in bs['events'] if e['is_next'])
    teams = {t['id']: t['name'] for t in bs['teams']}
    fx = fetch(f"/fixtures/?event={ev['id']}")
    for f in fx:
        f['_h'] = teams[f['team_h']]
        f['_a'] = teams[f['team_a']]
    fx.sort(key=lambda f: f['kickoff_time'] or '')

    els = [e for e in bs['elements'] if e.get('minutes', 0) > 0]
    def form(e):
        try:
            return float(e['form'])
        except Exception:
            return 0.0
    top = sorted(els, key=lambda e: -form(e))[:6]
    rows = []
    for e in top:
        extra = f" · {e['total_points']} pts" if e['element_type'] == 1 else ""
        dec = f"{form(e):.1f}"
        rows.append((AR_PLAYER.get(e['web_name'], e['web_name']), AR_TEAM.get(teams[e['team']], teams[e['team']]), dec, extra))

    flag_rows = []
    for e in sorted(els, key=lambda x: -float(x['selected_by_percent'] or 0)):
        if e['status'] == 'a':
            continue
        try:
            owned = float(e['selected_by_percent'])
        except Exception:
            owned = 0
        if owned < 5:
            continue
        news = e['news'] or ''
        if e['status'] == 'i':
            status = 'خروج'
        else:
            pct = ''.join(ch for ch in news if ch.isdigit())
            status = f"{pct}% جاهزية" if pct else 'عليه علامة'
        flag_rows.append((AR_PLAYER.get(e['web_name'], e['web_name']), AR_TEAM.get(teams[e['team']], teams[e['team']]), status))
        if len(flag_rows) == 5:
            break

    card_deadline(ev, fx[0])
    card_fixtures(fx)
    card_form(rows)
    card_flags(flag_rows)
    card_decisions([
        ('الكابتن', 'فيرتز في البيت مع توتنهام، وبارنز بره البيت. الفورم واحد، والفرق في المكان.'),
        ('سيتي', 'مانشستر سيتي في البيت مع هال، أصعب ماتش على الضيف في الجولة.'),
        ('دفاع ليفربول', 'فيرجيل خمسين في المية، فمتبنيش عليه قرارك.'),
    ])
    print('cards written to', OUT)


if __name__ == '__main__':
    main()
