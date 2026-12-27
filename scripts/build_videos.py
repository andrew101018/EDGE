#!/usr/bin/env python3
"""EDGE — build_videos.py
Regenerates videos/*.html (index + one page per video) from videos/videos.json.
Data is grounded manually: titles via YouTube oEmbed, dates/durations via watch-page meta.
Run:  python3 scripts/build_videos.py   (from repo root)
Manual inventory updates: add the new video to videos/videos.json, rerun, commit.
"""
import json, os
from html import escape as _esc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'videos', 'videos.json')
OUT = os.path.join(ROOT, 'videos')
BASE = 'https://andrew101018.github.io/EDGE/'

STYLE = """
body { background:#0b0d10; color:#f4f1ea; font-family:'Segoe UI',Tahoma,sans-serif; direction:rtl; margin:0; padding-bottom:40px; }
.wrap { max-width:760px; margin:0 auto; padding:0 14px; }
h1 { color:#ff8a1f; font-size:1.5em; margin:18px 0 4px; }
.sub { color:#a8a29a; font-size:.85em; margin-bottom:18px; }
.vd-back { display:inline-block; background:#111317; border:1px solid #2b2f36; border-radius:20px; padding:12px 18px; color:#a8a29a; text-decoration:none; margin:14px 14px 4px; font-weight:bold; }
@media (max-width: 520px) {
  nav { display:flex; gap:8px; overflow-x:auto; padding:10px 12px 2px; margin:0; -webkit-overflow-scrolling:touch; scrollbar-width:none; }
  nav::-webkit-scrollbar { display:none; }
  .vd-back { padding:8px 13px; font-size:.78em; margin:0; white-space:nowrap; flex:0 0 auto; }
}
.vd-card { background:#111317; border:1px solid #2b2f36; border-radius:12px; padding:14px; margin-bottom:12px; display:flex; gap:12px; align-items:center; text-decoration:none; color:#f4f1ea; min-width:0; }
.vd-card > div { min-width:0; flex:1 1 auto; }
.vd-card img { width:120px; height:68px; object-fit:cover; border-radius:8px; flex-shrink:0; }
.vd-title { font-weight:bold; font-size:.95em; line-height:1.6; overflow-wrap:anywhere; word-break:break-word; }
.vd-meta { color:#8a857c; font-size:.78em; margin-top:4px; }
.vd-embed { position:relative; width:100%; aspect-ratio:16/9; background:#000; border-radius:12px; overflow:hidden; margin:14px 0; }
.vd-embed.short { max-width:380px; margin:14px auto; aspect-ratio:9/16; }
.vd-embed iframe { position:absolute; inset:0; width:100%; height:100%; border:0; }
.vd-actions { display:flex; gap:10px; flex-wrap:wrap; margin:10px 0 20px; }
.vd-btn { background:#ff8a1f; color:#0b0d10; border-radius:8px; padding:10px 18px; font-weight:bold; text-decoration:none; }
.vd-btn.alt { background:#111317; color:#f4f1ea; border:1px solid #2b2f36; }
.vd-soc { display:flex; flex-wrap:wrap; gap:8px; margin:10px 0 4px; }
.vd-soc a { background:#111317; border:1px solid #2b2f36; border-radius:20px; padding:7px 14px; color:#f4f1ea; font-size:.82em; font-weight:bold; text-decoration:none; }
"""
SOCIAL_LINKS = [
    ('https://t.me/edgefootballplatform', '📲 تيليجرام'),
    ('https://www.youtube.com/channel/UCNLMhxo5HLbXt8lMdA3RBtg', '📺 يوتيوب'),
    ('https://www.facebook.com/share/1Gohnia7GU/', '📘 فيسبوك'),
    ('https://www.tiktok.com/@andr8w_10?_r=1&_t=ZS-99DBAk3ILae', '🎵 تيك توك'),
    ('https://www.instagram.com/edge_footballl?igsi=cHU5dGY0ZTZvdmN4', '📸 إنستجرام'),
    ('https://www.threads.com/@edge_footballl', '🧵 ثريدز'),
]

def socials():
    return '<div class="vd-soc">' + ''.join(f'<a href="{u}" target="_blank" rel="noopener">{t}</a>' for u, t in SOCIAL_LINKS) + '</div>'


TOPICS = {
    'ucl': 'دوري الأبطال',
    'egy': 'الدوري المصري',
    'epl': 'الدوري الإنجليزي',
    'united': 'مانشستر يونايتد',
    'barca': 'برشلونة',
    'madrid': 'ريال مدريد',
    'legends': 'أساطير وتاريخ',
    'nt': 'منتخبات وكأس العالم',
    'misc': 'متنوع',
}
TOPIC_ORDER = ['ucl', 'egy', 'epl', 'united', 'barca', 'madrid', 'legends', 'nt', 'misc']

HUB_CSS = """
.vd-topic { color:#ff8a1f; text-decoration:none; font-weight:bold; }
.vd-h2 { color:#ff8a1f; font-size:1.1em; margin:22px 0 8px; }
.vd-rels { display:flex; flex-direction:column; gap:8px; }
.vd-rel { background:#111317; border:1px solid #2b2f36; border-radius:10px; padding:10px 14px; color:#f4f1ea; text-decoration:none; font-size:.9em; line-height:1.6; }
"""

TOPIC_BLURB = {
    'ucl': 'مراجعات ونتائج وتوقعات دوري أبطال أوروبا من قناة EDGE.',
    'egy': 'ملخصات وتحليلات الدوري المصري من قناة EDGE.',
    'epl': 'توقعات ونتائج الدوري الإنجليزي من قناة EDGE.',
    'united': 'فيديوهات مانشستر يونايتد من قناة EDGE.',
    'barca': 'فيديوهات برشلونة من قناة EDGE.',
    'madrid': 'فيديوهات ريال مدريد من قناة EDGE.',
    'legends': 'فيديوهات الأساطير وتاريخ الكورة من قناة EDGE.',
    'nt': 'فيديوهات المنتخبات وكأس العالم وأمم أفريقيا من قناة EDGE.',
    'misc': 'فيديوهات متنوعة من قناة EDGE.',
}

def hub_page(t, items, reviewed):
    cards = ''.join(f'''<a class="vd-card" href="{v['id']}.html">
<img src="https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg" alt="{esc(v['title'])}" width="480" height="360" loading="lazy" onerror="if(!this.dataset.f){{this.dataset.f=1;this.src='https://i.ytimg.com/vi/{v['id']}/mqdefault.jpg'}}else{{this.style.display='none'}}">
<div><div class="vd-title">{esc(v['title'])}</div><div class="vd-meta">{v.get('published') or ('شورت' if v.get('_short') else 'فيديو')}</div></div>
</a>''' for v in items)
    desc = f"{TOPIC_BLURB[t]} {len(items)} فيديو في القسم."
    _ld = {"@context":"https://schema.org","@type":"CollectionPage",
           "name":f"فيديوهات {TOPICS[t]} | Edge Football","url":f"{BASE}videos/topic-{t}.html","inLanguage":"ar",
           "isPartOf":{"@type":"WebSite","name":"Edge Football","url":BASE},
           "mainEntity":{"@type":"ItemList","numberOfItems":len(items),
                         "itemListElement":[{"@type":"ListItem","position":i+1,"name":v['title'],
                                             "url":f"{BASE}videos/{v['id']}.html"} for i,v in enumerate(items)]}}
    ld = json.dumps(_ld, ensure_ascii=False, separators=(',',':'))
    return HEAD + f"""<title>فيديوهات {TOPICS[t]} | Edge Football</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{BASE}videos/topic-{t}.html">
<script type="application/ld+json">{ld}</script>
<meta property="og:site_name" content="Edge Football">
<meta property="og:type" content="website">
<meta property="og:title" content="فيديوهات {esc(TOPICS[t])} | Edge Football">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{BASE}videos/topic-{t}.html">
<meta property="og:image" content="https://i.ytimg.com/vi/{items[0]['id']}/hqdefault.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="فيديوهات {esc(TOPICS[t])} | Edge Football">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="https://i.ytimg.com/vi/{items[0]['id']}/hqdefault.jpg">
<style>{STYLE}{CHIP_CSS}{HUB_CSS}</style>
</head>
<body>
<nav><a class="vd-back" href="index.html">🎬 كل الفيديوهات</a><a class="vd-back" href="{BASE}">⚽ الصفحة الرئيسية</a><a class="vd-back" href="https://andrew101018.github.io/EDGE/store/">🛒 Edge Store</a><a class="vd-back" href="https://andrew101018.github.io/EDGE/links.html">🔗 كل قنواتنا</a></nav>
<div class="wrap">
<h1>🏷️ {TOPICS[t]}</h1>
<div class="sub">{TOPIC_BLURB[t]} ({len(items)})</div>
{cards}
<div class="sub" style="margin-top:16px;">المصدر: قناة EDGE - ايدج على يوتيوب · آخر مراجعة {reviewed}</div>
</div>
<script src="../share-bar.js" defer></script>\n<script src="https://andrew101018.github.io/EDGE/analytics.js" defer></script>
</body>
</html>
"""

CHIP_CSS = """
.vd-chips { display:flex; flex-wrap:wrap; gap:8px; margin:14px 0 18px; }
.vd-chip { background:#111317; border:1px solid #2b2f36; border-radius:20px; padding:7px 15px; color:#a8a29a; font-size:.82em; font-weight:bold; cursor:pointer; font-family:inherit; }
.vd-chip.on { background:#ff8a1f; color:#0b0d10; border-color:#ff8a1f; }
.vd-chip .n { opacity:.65; font-weight:normal; }
.vd-search { margin:0 0 16px; }
.vd-search input { width:100%; box-sizing:border-box; background:#111317; border:1px solid #2b2f36; border-radius:12px; padding:12px 16px; color:#f4f1ea; font-family:inherit; font-size:.95em; }
.vd-search input:focus { outline:none; border-color:#ff8a1f; box-shadow:0 0 0 3px rgba(255,138,31,.15); }
.vd-empty { color:#a8a29a; text-align:center; padding:26px 10px; display:none; }
"""

HEAD = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
"""

def dur_ar(d):
    m = d.replace('PT', '').replace('S', '')
    parts = m.split('M')
    return parts[0] + ':' + parts[1].zfill(2) if len(parts) == 2 else m

def is_short(d):
    return int(d.replace('PT', '').replace('M', ' ').replace('S', '').split()[0]) == 0

def esc(x):
    return _esc(str(x), quote=True)

def topic_of(v):
    return (v.get('topics') or ['misc'])[0]

def kind_ar(v, vertical):
    return 'شورت' if vertical else 'فيديو'

def describe(v, vertical):
    """Unique description: own title + kind + primary topic + date/duration when verified + companion article."""
    t = topic_of(v)
    parts = [f"{kind_ar(v, vertical)} من قناة EDGE في قسم {TOPICS[t]}: {v['title']}."]
    if v.get('published'):
        parts.append(f"نُشر في {ar_date(v['published'])}.")
    if v.get('duration') and not vertical:
        parts.append(f"المدة {dur_ar(v['duration'])} دقيقة.")
    if v.get('article'):
        parts.append('معاه مقال مكتوب على الموقع.')
    return ' '.join(parts)

def related_block(v, allv):
    t = topic_of(v)
    same = [x for x in allv if t in x.get('topics', []) and x['id'] != v['id']]
    if not same:
        return ''
    # rotate so each page links to its own neighbours (not the same 4 everywhere)
    ids = [x['id'] for x in allv]
    i = ids.index(v['id'])
    same.sort(key=lambda x: (ids.index(x['id']) - i) % len(ids))
    links = ''.join(f'<a class="vd-rel" href="{x["id"]}.html">{esc(x["title"])}</a>' for x in same[:4])
    return f'<h2 class="vd-h2">كمان في {TOPICS[t]}</h2><div class="vd-rels">{links}</div>'

def video_page(v, reviewed, vertical=False, allv=None):
    if v.get('published') and v.get('duration'):
        meta = f"نُشر {v['published']} · المدة {dur_ar(v['duration'])} · قناة EDGE - ايدج على يوتيوب"
    elif v.get('_kind') == 'video':
        meta = 'فيديو من قناة EDGE - ايدج على يوتيوب'
    else:
        meta = 'شورت من قناة EDGE - ايدج على يوتيوب'
    article_btn = (f'<a class="vd-btn alt" href="../articles/{v["article"]}">📄 المقال المصاحب</a>' if v.get('article') else '')
    _vd = {
        "@context": "https://schema.org",
        "@type": "VideoObject",
        "name": v['title'],
        "description": describe(v, vertical),
        "thumbnailUrl": [f"https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg"],
        "embedUrl": f"https://www.youtube-nocookie.com/embed/{v['id']}",
        "contentUrl": f"https://www.youtube.com/watch?v={v['id']}",
    }
    if v.get('published'):
        _vd["uploadDate"] = v['published']
    if isinstance(v.get('duration'), (int, float)) and v.get('duration'):
        _s = int(v['duration'])
        _vd["duration"] = f"PT{_s // 60}M{_s % 60}S"
    _vd_json = json.dumps(_vd, ensure_ascii=False, separators=(",", ":"))
    _bc = {"@context": "https://schema.org", "@type": "BreadcrumbList",
           "itemListElement": [
               {"@type": "ListItem", "position": 1, "name": "الرئيسية", "item": BASE},
               {"@type": "ListItem", "position": 2, "name": "فيديوهات EDGE", "item": f"{BASE}videos/"},
               {"@type": "ListItem", "position": 3, "name": v['title'], "item": f"{BASE}videos/{v['id']}.html"},
           ]}
    _bc_json = json.dumps(_bc, ensure_ascii=False, separators=(",", ":"))
    return HEAD + f"""<title>{esc(v['title'])} | Edge Football</title>
<meta name="description" content="{esc(describe(v, vertical))}">
<link rel="canonical" href="{BASE}videos/{v['id']}.html">
<meta property="og:site_name" content="Edge Football">
<meta property="og:type" content="video.other">
<meta property="og:title" content="{esc(v['title'])}">
<meta property="og:description" content="{esc(describe(v, vertical))}">
<meta property="og:url" content="{BASE}videos/{v['id']}.html">
<meta property="og:image" content="https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg">
<script type="application/ld+json">{_vd_json}</script>
<script type="application/ld+json">{_bc_json}</script>
<style>{STYLE}{HUB_CSS}</style>
</head>
<body>
<nav><a class="vd-back" href="index.html">🎬 كل الفيديوهات</a><a class="vd-back" href="{BASE}">⚽ الصفحة الرئيسية</a><a class="vd-back" href="https://andrew101018.github.io/EDGE/store/">🛒 Edge Store</a><a class="vd-back" href="https://andrew101018.github.io/EDGE/links.html">🔗 كل قنواتنا</a></nav>
<div class="wrap">
<h1>{v['title']}</h1>
<div class="sub">{meta}</div>
<div class="sub"><a class="vd-topic" href="topic-{topic_of(v)}.html">🏷️ {TOPICS[topic_of(v)]}</a></div>
{socials()}
<div class="vd-embed{' short' if vertical else ''}"><iframe src="https://www.youtube-nocookie.com/embed/{v['id']}" title="{v['title']}" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen loading="lazy"></iframe></div>
<div class="vd-actions">
<a class="vd-btn" href="https://www.youtube.com/watch?v={v['id']}" target="_blank" rel="noopener">▶️ شاهد على يوتيوب</a>
<a class="vd-btn alt" href="index.html">🎬 باقي الفيديوهات</a>{article_btn}
</div>
{related_block(v, allv or [])}
<div class="sub">المصدر: قناة EDGE - ايدج على يوتيوب · من مكتبة القناة · آخر مراجعة {reviewed}</div>
</div>
<script src="../share-bar.js" defer></script>\n<script src="https://andrew101018.github.io/EDGE/analytics.js" defer></script>
</body>
</html>
"""

def index_page(videos, shorts, reviewed):
    def card(v, short=False):
        meta = 'شورت' if short else (f"{v['published']} · {dur_ar(v['duration'])}" if v.get('published') and v.get('duration') else 'فيديو')
        topics = ' '.join(v.get('topics', []))
        return f"""<a class="vd-card" data-topics="{topics}" href="{v['id']}.html">
<img src="https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg" alt="{esc(v['title'])}" width="480" height="360" loading="lazy" onerror="if(!this.dataset.f){{this.dataset.f=1;this.src='https://i.ytimg.com/vi/{v['id']}/mqdefault.jpg'}}else{{this.style.display='none'}}">
<div><div class="vd-title">{v['title']}</div><div class="vd-meta">{meta}</div></div>
</a>"""
    sub = f"كل فيديوهات قناة EDGE - ايدج على يوتيوب ({len(videos)} فيديو)"
    sub += ' · الشورتس لسه جاية' if not shorts else f' + {len(shorts)} شورت'
    allv = videos + shorts
    counts = {t: sum(1 for v in allv if t in v.get('topics', [])) for t in TOPIC_ORDER}
    chips = [f'<button class="vd-chip on" data-t="">الكل <span class="n">{len(allv)}</span></button>']
    chips += [f'<a class="vd-chip" style="text-decoration:none;" href="topic-{t}.html">{TOPICS[t]} <span class="n">{counts[t]}</span></a>' for t in TOPIC_ORDER if counts[t]]
    chips_html = '<div class="vd-chips">' + ''.join(chips) + '</div>'
    search_html = '<div class="vd-search"><input id="vdq" type="search" placeholder="دوّر على فيديو بالاسم…" aria-label="ابحث في الفيديوهات"></div>'
    body = [f'<div class="sub">{sub}</div>', socials(), chips_html, search_html] + [card(v) for v in videos]
    _ld = {"@context":"https://schema.org","@type":"CollectionPage",
           "name":"فيديوهات EDGE | Edge Football","url":BASE+"videos/","inLanguage":"ar",
           "isPartOf":{"@type":"WebSite","name":"Edge Football","url":BASE},
           "mainEntity":{"@type":"ItemList","numberOfItems":len(allv),
                         "itemListElement":[{"@type":"ListItem","position":i+1,"name":v['title'],
                                             "url":BASE+"videos/"+v['id']+".html"} for i,v in enumerate(allv)]}}
    ld = json.dumps(_ld, ensure_ascii=False, separators=(',',':'))
    if shorts:
        body.append('<h2 style="margin-top:22px;">📱 الشورتس</h2>')
        body += [card(v, short=True) for v in shorts]
    return HEAD + """<title>فيديوهات EDGE | Edge Football</title>
<meta name="description" content="كل فيديوهات قناة EDGE - ايدج على يوتيوب في مكان واحد">
<link rel="canonical" href="https://andrew101018.github.io/EDGE/videos/">
""" + '<script type="application/ld+json">' + ld + '</script>\n' + """<meta property="og:site_name" content="Edge Football">
<meta property="og:locale" content="ar_AR">
<meta property="og:type" content="website">
<meta property="og:title" content="فيديوهات EDGE | Edge Football">
<meta property="og:description" content="كل فيديوهات قناة EDGE - ايدج على يوتيوب في مكان واحد">
<meta property="og:url" content="https://andrew101018.github.io/EDGE/videos/">
<meta property="og:image" content="https://cdn.jsdelivr.net/gh/andrew101018/EDGE@main/photo_2024-09-05_19-57-28.jpg">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="فيديوهات EDGE | Edge Football">
<meta name="twitter:image" content="https://cdn.jsdelivr.net/gh/andrew101018/EDGE@main/photo_2024-09-05_19-57-28.jpg">
<style>""" + STYLE + CHIP_CSS + """</style>
</head>
<body>
<nav><a class="vd-back" href=\"""" + BASE + """\">⚽ الصفحة الرئيسية</a><a class="vd-back" href="https://andrew101018.github.io/EDGE/store/">🛒 Edge Store</a><a class="vd-back" href="https://andrew101018.github.io/EDGE/links.html">🔗 كل قنواتنا</a></nav>
<div class="wrap">
<h1>🎬 فيديوهات EDGE</h1>
""" + '\n'.join(body) + f"""
<div class="vd-empty" id="vdEmpty">مفيش فيديو بالاسم ده — جرّب كلمة تانية.</div>
<div class="sub" style="margin-top:16px;">المصدر: <a style="color:#a8a29a;" href="https://www.youtube.com/channel/UCNLMhxo5HLbXt8lMdA3RBtg" target="_blank" rel="noopener">قناة EDGE - ايدج على يوتيوب</a> · آخر مراجعة {reviewed}</div>
</div>
<script>
var vdTopic='', vdQuery='';
function vdApply(){{
  var q=vdQuery.trim().toLowerCase(), shown=0;
  document.querySelectorAll('.vd-card').forEach(function(card){{
    var okT = !vdTopic || (card.getAttribute('data-topics')||'').split(' ').indexOf(vdTopic)>-1;
    var t = (card.querySelector('.vd-title')||card).textContent.toLowerCase();
    var okQ = !q || t.indexOf(q)>-1;
    var vis = okT && okQ;
    card.style.display = vis ? '' : 'none';
    if(vis) shown++;
  }});
  var em=document.getElementById('vdEmpty'); if(em) em.style.display = shown ? 'none' : 'block';
  document.querySelectorAll('h1,h2').forEach(function(h){{
    if(h.textContent.indexOf('الشورتس')>-1){{
      var anyVisible=false, el=h.nextElementSibling;
      while(el && el.classList && el.classList.contains('vd-card')){{ if(el.style.display!=='none') anyVisible=true; el=el.nextElementSibling; }}
      h.style.display = anyVisible ? '' : 'none';
    }}
  }});
}}
document.querySelectorAll('button.vd-chip').forEach(function(c){{
  c.addEventListener('click',function(){{
    document.querySelectorAll('.vd-chip').forEach(function(x){{x.classList.remove('on');}});
    c.classList.add('on');
    vdTopic=c.getAttribute('data-t')||'';
    vdApply();
  }});
}});
var vq=document.getElementById('vdq');
if(vq){{ vq.addEventListener('input',function(){{ vdQuery=vq.value; vdApply(); }}); }}
</script>
<script src="../share-bar.js" defer></script>\n<script src="https://andrew101018.github.io/EDGE/analytics.js" defer></script>
</body>
</html>
"""

MONTHS_AR = {'01': 'يناير', '02': 'فبراير', '03': 'مارس', '04': 'أبريل', '05': 'مايو', '06': 'يونيو',
             '07': 'يوليو', '08': 'أغسطس', '09': 'سبتمبر', '10': 'أكتوبر', '11': 'نوفمبر', '12': 'ديسمبر'}

def ar_date(iso):
    try:
        y, m, d = iso.split('-')
        return f"{int(d)} {MONTHS_AR[m]} {y}"
    except Exception:
        return iso

def redirect_page(old_id, new_id):
    """A page that sends an old video URL to the new one.

    YouTube ids are the page names here, so replacing an upload with a new id would otherwise leave the old
    address dead. The map lives in videos.json under "redirects" (old id to new id), so every rebuild regenerates
    these pages and the pruner keeps them.
    """
    new_url = BASE + 'videos/' + new_id + '.html'
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>الفيديو اتنقل | Edge Football</title>'
            '<meta name="robots" content="noindex">'
            '<link rel="canonical" href="' + _esc(new_url) + '">'
            '<meta http-equiv="refresh" content="0; url=' + _esc(new_id) + '.html">'
            '<style>body{background:#0b0d10;color:#f4f1ea;font-family:\'Segoe UI\',Tahoma,sans-serif;'
            'direction:rtl;text-align:center;padding:60px 18px}a{color:#ff8a1f;font-weight:bold}</style>'
            '</head><body><p>الفيديو ده اتنقل لصفحة تانية.</p>'
            '<p><a href="' + _esc(new_id) + '.html">اضغط هنا لو ما اتنقلتش لوحدك</a></p>'
            '</body></html>')


def vanished_rows(data):
    """Rows the channel listing no longer shows, for the build to report.

    --sync marks a row unseen or missing when the listing stops carrying it. The
    build never drops such a row by itself: it prints the row so the question gets
    asked, and the row leaves the file only when someone decides it should. The
    page goes with it, because a page whose row is gone would otherwise sit there
    forever with a dead video behind it.
    """
    out = []
    for bucket in ('videos', 'shorts'):
        for row in data.get(bucket, []):
            if row.get('state') in ('unseen', 'missing'):
                out.append((row.get('state'), row.get('id'), row.get('state_since') or '?', row.get('title') or ''))
    return out


def report_vanished(data):
    """Print every row that is not on the channel listing. Returns how many."""
    rows = vanished_rows(data)
    if not rows:
        return 0
    print(f"warning: {len(rows)} row(s) not on the channel listing")
    for state, vid, since, title in rows:
        print(f"  {state:8s} {vid} since {since}: {title[:70]}")
    return len(rows)


def main():
    data = json.load(open(DATA, encoding='utf-8'))
    reviewed = ar_date(data.get('reviewed', ''))
    videos = data.get('videos', [])
    report_vanished(data)
    shorts = data.get('shorts', [])
    os.makedirs(OUT, exist_ok=True)
    allv = videos + shorts
    for v in shorts:
        v['_short'] = True
    for v in videos:
        v['_kind'] = 'video'
        open(os.path.join(OUT, v['id'] + '.html'), 'w', encoding='utf-8').write(video_page(v, reviewed, vertical=bool(v.get('duration')) and is_short(v['duration']), allv=allv))
    for v in shorts:
        open(os.path.join(OUT, v['id'] + '.html'), 'w', encoding='utf-8').write(video_page(v, reviewed, vertical=True, allv=allv))
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(index_page(videos, shorts, reviewed))
    for t in TOPIC_ORDER:
        items = [v for v in allv if t in v.get('topics', [])]
        if items:
            open(os.path.join(OUT, f'topic-{t}.html'), 'w', encoding='utf-8').write(hub_page(t, items, reviewed))
    redirects = data.get('redirects') or {}
    for old_id, new_id in redirects.items():
        open(os.path.join(OUT, old_id + '.html'), 'w', encoding='utf-8').write(redirect_page(old_id, new_id))
    keep = ({v['id'] + '.html' for v in allv} | {'index.html'} | {f'topic-{t}.html' for t in TOPIC_ORDER}
            | {old_id + '.html' for old_id in redirects})
    for f in sorted(os.listdir(OUT)):
        if f.endswith('.html') and f not in keep:
            os.remove(os.path.join(OUT, f))
            print('pruned', f, '(no row in videos.json)')
    print(f"built {len(videos) + len(shorts)} video pages + index (reviewed {reviewed})")


AUTOTAG = [
    ('barca', ['برشلونة', 'برسا', 'barca', 'barça', 'لامين']),
    ('madrid', ['ريال مدريد', 'real madrid', 'مدريد']),
    ('united', ['يونايتد', 'manchester united', 'مانشستر يونايتد']),
    ('ucl', ['دوري الأبطال', 'أبطال أوروبا', 'champions league', 'الأبطال', 'أبطال']),
    ('egy', ['الأهلي', 'الزمالك', 'بيراميدز', 'الجونة', 'الإسماعيلي', 'الدوري المصري', 'سيراميكا', 'إنبي', 'سموحة', 'المقاولون', 'الاتحاد السكندري', 'غزل المحلة', 'حرس الحدود']),
    ('epl', ['الدوري الإنجليزي', 'الإنجليزي', 'ليفربول', 'أرسنال', 'ارسنال', 'مان سيتي', 'تشيلسي', 'توتنهام', 'نيوكاسل', 'برايتون', 'فانتازي', 'premier league']),
    ('nt', ['منتخب', 'كأس العالم', 'الفراعنة', 'المونديال']),
    ('legends', ['أسطورة', 'أساطير', 'مارادونا', 'رونالدينيو', 'زيدان', 'بيليه', 'الظاهرة', 'فان جال', 'رونالدو']),
]

def autotag(title):
    t = title.lower()
    tags = [k for k, words in AUTOTAG if any(w.lower() in t for w in words)]
    return tags or ['misc']

def _fetch_meta(vid, client):
    import subprocess
    args = ['yt-dlp', '--skip-download', '--no-warnings', '--print', '%(upload_date)s\t%(duration)s']
    if client and client != 'default':
        args += ['--extractor-args', 'youtube:player_client=' + client]
    args.append('https://www.youtube.com/watch?v=' + str(vid))
    try:
        out = subprocess.run(args, capture_output=True, text=True, timeout=90)
    except Exception as e:
        return None, 'timeout/exception: ' + str(e)[:80]
    if out.returncode != 0:
        err = (out.stderr or '').strip().splitlines()
        return None, (err[-1][:140] if err else 'exit ' + str(out.returncode))
    lines = (out.stdout or '').strip().splitlines()
    return (lines[-1] if lines else None), None

def enrich(data, limit=120):
    """Backfill upload date + duration from the channel's own videos for entries that lack them.
    Probes player clients once, then uses whichever answers; every lookup is guarded so a blocked
    or failed one skips that video and never aborts the sync."""
    pending = []
    for bucket in ('videos', 'shorts'):
        for v in data.get(bucket, []):
            if not (v.get('published') and v.get('duration')):
                pending.append(v)
    if not pending:
        return 0
    first = pending[0]
    client, line = None, None
    for cand in ('default', 'android', 'ios', 'tv', 'web_safari', 'mweb'):
        line, err = _fetch_meta(first.get('id'), cand)
        if line:
            client = cand
            print('enrich: using player client', cand)
            break
        print('enrich probe', cand, 'failed:', err)
    if not client:
        print('enrich: no player client could read video metadata; nothing filled')
        return 0
    filled = 0
    for v in pending:
        if filled >= limit:
            break
        row = line if v is first else None
        if row is None:
            row, _ = _fetch_meta(v.get('id'), client)
        if not row:
            continue
        parts = row.split('\t')
        if len(parts) != 2:
            continue
        up, dur = parts[0].strip(), parts[1].strip()
        if up and up != 'NA' and len(up) == 8:
            v['published'] = f"{up[0:4]}-{up[4:6]}-{up[6:8]}"
        if dur and dur != 'NA':
            v['duration'] = int(float(dur))
        if v.get('published') or v.get('duration'):
            filled += 1
    return filled

def probe_state(vid, runner=None):
    """Ask YouTube about one id and say whether it is private or gone.

    The channel listing cannot tell the two apart: a private video and a deleted
    video are both simply absent from it. Asking about the id directly can, because
    yt-dlp reports the reason. Anything we cannot classify is 'unseen' rather than
    'missing', since the safe error is to keep a row and look at it.

    Returns one of: 'seen', 'unseen', 'missing'.
    """
    import subprocess
    run = runner or (lambda cmd: subprocess.run(cmd, capture_output=True, text=True, timeout=90))
    try:
        out = run(['yt-dlp', '--no-warnings', '--skip-download', '--print', '%(id)s',
                   'https://www.youtube.com/watch?v=' + vid])
    except Exception:
        return 'unseen'
    text = ((getattr(out, 'stderr', '') or '') + ' ' + (getattr(out, 'stdout', '') or '')).lower()
    if getattr(out, 'returncode', 1) == 0 and vid.lower() in text:
        return 'seen'
    if 'private video' in text or 'sign in' in text or 'members-only' in text:
        return 'unseen'
    if ('video unavailable' in text or 'has been removed' in text
            or 'removed by the uploader' in text or 'does not exist' in text
            or 'account associated with this video has been terminated' in text):
        return 'missing'
    return 'unseen'


def apply_states(data, listing, today, prober=None):
    """Mark every row seen, unseen or missing. Never removes a row.

    A row that was in the file yesterday and cannot be seen today is the case this
    exists for: it stays, with the doubt written on it, so a private or pulled video
    shows up as something to look at instead of vanishing from the file.
    """
    changed = 0
    for bucket in ('videos', 'shorts'):
        for row in data.get(bucket, []):
            vid = row.get('id')
            if not vid:
                continue
            if vid in listing:
                want = 'seen'
            else:
                want = (prober or probe_state)(vid)
            if row.get('state') != want:
                row['state'] = want
                if want == 'seen':
                    row.pop('state_since', None)
                else:
                    row['state_since'] = row.get('state_since') or today
                changed += 1
    return changed


def sync():
    """Append new uploads from the channel's public videos/shorts tabs to videos.json."""
    import subprocess
    from datetime import datetime
    from zoneinfo import ZoneInfo
    def tab(url):
        out = subprocess.run(['yt-dlp', '--flat-playlist', '--no-warnings', '--print', '%(id)s\t%(title)s', url],
                             capture_output=True, text=True, timeout=300)
        if out.returncode != 0:
            raise SystemExit('sync aborted: yt-dlp failed for ' + url)
        rows = []
        for line in out.stdout.splitlines():
            parts = line.split('\t', 1)
            if len(parts) == 2 and parts[0].strip() and parts[0] != 'NA':
                rows.append((parts[0].strip(), parts[1].strip()))
        return rows
    vids = tab('https://www.youtube.com/channel/UCNLMhxo5HLbXt8lMdA3RBtg/videos')
    shos = tab('https://www.youtube.com/channel/UCNLMhxo5HLbXt8lMdA3RBtg/shorts')
    if not vids and not shos:
        raise SystemExit('sync aborted: empty channel enumeration')
    data = json.load(open(DATA, encoding='utf-8'))
    existing = {v['id'] for v in data.get('videos', [])} | {v['id'] for v in data.get('shorts', [])}
    new_v = [{'id': i, 'title': t, 'topics': autotag(t)} for i, t in vids if i not in existing]
    new_s = [{'id': i, 'title': t, 'topics': autotag(t)} for i, t in shos if i not in existing]
    if not new_v and not new_s:
        print('sync: no new uploads')
    else:
        data['videos'] = new_v + data.get('videos', [])
        data['shorts'] = new_s + data.get('shorts', [])
        print(f"sync: added {len(new_v)} videos + {len(new_s)} shorts")
    filled = enrich(data)
    if filled:
        print(f"sync: filled upload date/duration for {filled} videos")
    today = datetime.now(ZoneInfo('Africa/Cairo')).date().isoformat()
    listing = {i for i, _ in vids} | {i for i, _ in shos}
    marked = apply_states(data, listing, today)
    if marked:
        by_state = {}
        for bucket in ('videos', 'shorts'):
            for row in data.get(bucket, []):
                if row.get('state') in ('unseen', 'missing'):
                    by_state.setdefault(row['state'], []).append(row['id'])
        print(f"sync: state changed on {marked} row(s)")
        for state, ids in sorted(by_state.items()):
            print(f"sync: {state}: {' '.join(ids)}")
    data['reviewed'] = today
    json.dump(data, open(DATA, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

if __name__ == '__main__':
    import sys
    if '--sync' in sys.argv:
        sync()
    main()
