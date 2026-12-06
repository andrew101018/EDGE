#!/usr/bin/env python3
"""Build static big-team pages (idea #2) under teams/.

Each page is a fixed URL per team, client-rendered from the TheSportsDB feeds
(live/pl-tsdb.json and live-leagues/leagues-tsdb.json, same sources as the homepage). No hardcoded results. Run from the repo root:

    python3 scripts/build_team_pages.py
"""
import os

SITE = "https://andrew101018.github.io/EDGE"

# slug, Arabic display name, aliases exactly as they may appear in data.json
# (ESPN English names, kooora Arabic names, NAME_FIX-normalized forms).
TEAMS = [
    ("al-ahly", "الأهلي", ["الأهلي", "الاهلي", "Al Ahly", "Al-Ahly", "Al Ahly SC"], "eg"),
    ("zamalek", "الزمالك", ["الزمالك", "Zamalek", "El Zamalek", "Zamalek SC"], "eg"),
    ("pyramids", "بيراميدز", ["بيراميدز", "Pyramids", "Pyramids FC"], "eg"),
    ("arsenal", "أرسنال", ["أرسنال", "ارسنال", "Arsenal", "Arsenal FC"], "eu"),
    ("man-city", "مانشستر سيتي", ["مانشستر سيتي", "Manchester City", "Man City", "Man. City"], "eu"),
    ("man-united", "مانشستر يونايتد", ["مانشستر يونايتد", "Manchester United", "Man Utd", "Man United", "Manchester Utd"], "eu"),
    ("liverpool", "ليفربول", ["ليفربول", "Liverpool", "Liverpool FC"], "eu"),
    ("chelsea", "تشيلسي", ["تشيلسي", "Chelsea", "Chelsea FC"], "eu"),
    ("tottenham", "توتنهام", ["توتنهام", "Tottenham", "Tottenham Hotspur", "Spurs"], "eu"),
    ("real-madrid", "ريال مدريد", ["ريال مدريد", "Real Madrid", "Real Madrid CF"], "eu"),
    ("barcelona", "برشلونة", ["برشلونة", "Barcelona", "FC Barcelona"], "eu"),
    ("atletico-madrid", "أتلتيكو مدريد", ["أتلتيكو مدريد", "اتلتيكو مدريد", "Atlético", "Atlético Madrid", "Atletico Madrid", "Atlético de Madrid"], "eu"),
    ("bayern", "بايرن ميونخ", ["بايرن ميونخ", "بايرن ميونيخ", "بايرن", "Bayern", "Bayern Munich", "FC Bayern", "Bayern München"], "eu"),
    ("dortmund", "بوروسيا دورتموند", ["بوروسيا دورتموند", "دورتموند", "Borussia Dortmund", "Dortmund", "BVB"], "eu"),
    ("juventus", "يوفنتوس", ["يوفنتوس", "Juventus", "Juve"], "eu"),
    ("inter", "إنتر ميلان", ["إنتر", "إنتر ميلان", "انتر ميلان", "Inter", "Inter Milan", "Internazionale", "Inter Milano"], "eu"),
    ("milan", "ميلان", ["ميلان", "ميلانو", "Milan", "AC Milan", "A.C. Milan"], "eu"),
    ("napoli", "نابولي", ["نابولي", "Napoli", "SSC Napoli"], "eu"),
    ("psg", "باريس سان جيرمان", ["باريس سان جيرمان", "PSG", "Paris Saint-Germain", "Paris SG", "Paris Saint Germain"], "eu"),
]

PAGE = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>نتائج وماتشات {name} | Edge Football</title>
<meta name="description" content="نتائج {name} وماتشاته الجاية على Edge Football، مع تنبيه واضح على الصفحة لو البيانات متأخرة.">
<meta name="robots" content="index, follow">
<link rel="canonical" href="{site}/teams/{slug}.html">
<meta property="og:site_name" content="Edge Football">
<meta property="og:locale" content="ar_AR">
<meta property="og:type" content="website">
<meta property="og:title" content="{name}: النتائج والمباريات القادمة">
<meta property="og:description" content="نتائج وماتشات {name} في مكان واحد.">
<meta property="og:url" content="{site}/teams/{slug}.html">
<meta property="og:image" content="https://cdn.jsdelivr.net/gh/andrew101018/EDGE@main/photo_2024-09-05_19-57-28.jpg">
<meta name="twitter:card" content="summary">
<meta name="theme-color" content="#ff8a1f">
<link rel="icon" href="https://cdn.jsdelivr.net/gh/andrew101018/EDGE@main/photo_2024-09-05_19-57-28.jpg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cairo:wght@400;700;800;900&family=Bebas+Neue&display=swap" rel="stylesheet">
<style>
body{{margin:0;background:#0b0d10;color:#f4f1ea;font-family:'Cairo','Segoe UI',Tahoma,sans-serif;line-height:1.8}}
main{{max-width:760px;margin:0 auto;padding:20px 16px 48px}}
a{{color:#ff8a1f}}
nav{{padding:14px 16px;background:#111317;border-bottom:1px solid #2b2f36;text-align:center}}
nav a{{font-weight:bold;text-decoration:none;display:inline-block;padding:12px 6px;min-height:44px;box-sizing:border-box}}
.team-head{{display:flex;align-items:center;gap:14px;margin-bottom:18px}}
.team-head img{{width:56px;height:56px;object-fit:contain;background:#fff;border-radius:12px;padding:4px}}
.team-head h1{{font-size:1.5em;margin:0;color:#ff8a1f}}
.team-head p{{margin:2px 0 0;opacity:.7;font-size:.85em}}
.card{{background:#111317;border:1px solid #2b2f36;border-radius:12px;padding:14px 16px;margin-bottom:12px}}
.card h2{{color:#ff8a1f;font-size:1.05em;margin:0 0 8px}}
.row{{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid #2b2f36;font-size:.92em}}
.row:last-child{{border-bottom:none}}
.row .mt{{flex:1;min-width:0}}
.row .sc{{font-weight:800;color:#ff8a1f;white-space:nowrap;direction:ltr;unicode-bidi:isolate}}
.row .meta{{opacity:.65;font-size:.82em;white-space:nowrap}}
.us{{font-weight:800;color:#ff8a1f}}
.badge{{display:inline-block;background:#dc2626;color:#fff;border-radius:6px;padding:0 8px;font-size:.78em;font-weight:700}}
.empty{{opacity:.6;font-size:.88em;padding:6px 0}}
.note{{opacity:.65;font-size:.8em;margin-top:16px}}
</style>
</head>
<body>
<nav><a href="{site}/">Edge Football ⚽ الصفحة الرئيسية</a> · <a href="{site}/teams/">كل الفرق</a> · <a href="https://andrew101018.github.io/EDGE/store/">🛒 Edge Store</a> · <a href="https://andrew101018.github.io/EDGE/links.html">🔗 كل قنواتنا</a></nav>
<main>
<div class="team-head">
  <img id="teamLogo" alt="شعار {name}" style="display:none">
  <div>
    <h1>{name}</h1>
    <p>النتائج والماتشات الجاية، مع تنبيه واضح لو البيانات متأخرة</p>
  </div>
</div>

<div class="card" id="staleCard" style="display:none;border-color:#b45309">
  <p style="margin:0;color:#ff8a1f;font-size:.9em;">⚠️ البيانات دي مش محدثة دلوقتي — آخر تحديث وصل للموقع: <span id="staleTs"></span> بتوقيت القاهرة. النتايج والماتشات ممكن تكون اتغيرت من ساعتها.</p>
</div>

<div class="card" id="liveCard" style="display:none">
  <h2 id="liveTitle">🔴 جارية دلوقتي</h2>
  <div id="liveList"></div>
</div>

<div class="card">
  <h2>الماتشات الجاية</h2>
  <div id="upcoming"><p class="empty">بنحمّل البيانات...</p></div>
</div>

<div class="card">
  <h2>آخر النتائج</h2>
  <div id="results"><p class="empty">بنحمّل البيانات...</p></div>
</div>

<p class="note">آخر تحديث للماتشات: <span id="mu">...</span> (بتوقيت القاهرة)</p>
<p class="note">المواعيد والنتائج من TheSportsDB. مش لحظية: بتتحدث كل شوية وممكن تتأخر عن الماتش بدقايق أو أكتر، وبتظهر تنبيه لو التحديث واقف.</p>
</main>
<script>
const TEAM = {team_json};
const norm = s => (s || '').trim().replace(/[أإآ]/g, 'ا').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const ALIASES = new Set(TEAM.aliases.map(norm));
const isUs = n => ALIASES.has(norm(n));
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));

const fmtD = new Intl.DateTimeFormat('ar-EG', {{ timeZone: 'Africa/Cairo', weekday: 'long', day: 'numeric', month: 'long' }});
const fmtT = new Intl.DateTimeFormat('en-GB', {{ timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false }});
const fmtS = new Intl.DateTimeFormat('ar-EG', {{ timeZone: 'Africa/Cairo', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }});

function matchRow(m) {{
  const homeUs = isUs(m.home), awayUs = isUs(m.away);
  const h = homeUs ? `<span class="us">${{esc(m.home)}}</span>` : esc(m.home);
  const a = awayUs ? `<span class="us">${{esc(m.away)}}</span>` : esc(m.away);
  const k = new Date(m.kickoff), ok = !isNaN(k.getTime());
  const when = ok ? `${{fmtD.format(k)}} · ${{fmtT.format(k)}}` : '';
  const score = `<span class="sc" dir="ltr">${{esc(m.hs ?? '-')}} - ${{esc(m.as ?? '-')}}</span>`;
  let mid, meta;
  if (m.finished) {{
    mid = `${{h}} ${{score}} ${{a}}`;
    meta = `انتهت · ${{esc(when)}}`;
  }} else if (m.live) {{
    mid = `${{h}} ${{score}} ${{a}}`;
    meta = m.__stale ? `آخر نتيجة مسجلة · ${{esc(when)}}` : `<span class="badge">جارية</span> ${{esc(when)}}`;
  }} else {{
    mid = `${{h}} × ${{a}}`;
    meta = esc(when);
  }}
  return `<div class="row"><span class="mt">${{mid}}<br><span class="meta">${{esc(m.league || '')}}</span></span><span class="meta">${{meta}}</span></div>`;
}}

const LG_NAMES = {{ laliga: 'الدوري الإسباني', seriea: 'الدوري الإيطالي', bundesliga: 'الدوري الألماني', ligue1: 'الدوري الفرنسي', ucl: 'دوري أبطال أوروبا', egypt: 'الدوري المصري' }};
const RAW = 'https://raw.githubusercontent.com/andrew101018/EDGE/';
const getJ = async u => {{ try {{ const r = await fetch(u + '?t=' + Date.now(), {{ cache: 'no-store' }}); return r.ok ? await r.json() : null; }} catch (e) {{ return null; }} }};

(async () => {{
  const [pl, lg] = await Promise.all([getJ(RAW + 'live/pl-tsdb.json'), getJ(RAW + 'live-leagues/leagues-tsdb.json')]);
  if (!pl && !lg) {{
    for (const id of ['upcoming', 'results'])
      document.getElementById(id).innerHTML = '<p class="empty">مقدرناش نحمّل البيانات دلوقتي، جرّب تاني بعد شوية.</p>';
    return;
  }}
  const PL_STALE = 40 * 60 * 1000, LG_STALE = 12 * 3600 * 1000;
  const age = f => f && f.generated_at ? Date.now() - new Date(f.generated_at).getTime() : Infinity;
  const all = [];
  let usedPl = false, usedLg = false, stale = false, oldest = null;
  for (const m of ((pl && pl.matches) || []))
    if (isUs(m.home) || isUs(m.away)) {{ all.push({{ ...m, league: 'الدوري الإنجليزي', __stale: age(pl) > PL_STALE }}); usedPl = true; }}
  for (const L of ((lg && lg.leagues) || []))
    for (const m of (L.matches || []))
      if (isUs(m.home) || isUs(m.away)) {{ all.push({{ ...m, league: LG_NAMES[L.key] || L.key, __stale: age(lg) > LG_STALE }}); usedLg = true; }}
  if (usedPl && age(pl) > PL_STALE) {{ stale = true; oldest = pl.generated_at; }}
  if (usedLg && age(lg) > LG_STALE) {{ stale = true; oldest = oldest || lg.generated_at; }}
  if (stale) {{
    document.getElementById('staleCard').style.display = '';
    document.getElementById('staleTs').textContent = fmtS.format(new Date(oldest));
    document.getElementById('liveTitle').textContent = '⏸️ آخر حالة مسجلة (التحديث متوقف حاليًا)';
  }}

  const ts = m => new Date(m.kickoff).getTime() || 0;
  const live = all.filter(m => m.live && !m.finished && !m.__stale);
  const staleLive = all.filter(m => m.live && !m.finished && m.__stale);
  const up = all.filter(m => !m.live && !m.finished).sort((a, b) => ts(a) - ts(b));
  const post = all.filter(m => m.finished).sort((a, b) => ts(b) - ts(a));
  if (live.length || staleLive.length) {{
    document.getElementById('liveCard').style.display = '';
    document.getElementById('liveList').innerHTML = live.concat(staleLive).map(matchRow).join('');
  }}
  document.getElementById('upcoming').innerHTML = up.length
    ? up.map(matchRow).join('')
    : '<p class="empty">مفيش ماتشات قادمة مسجلة في البيانات الحالية.</p>';
  document.getElementById('results').innerHTML = post.length
    ? post.map(matchRow).join('')
    : '<p class="empty">مفيش نتائج حديثة في البيانات الحالية.</p>';

  const evs = all.filter(m => !isNaN(ts(m)) && ts(m)).map(m => {{
    const e = {{
      '@type': 'SportsEvent',
      name: m.home + ' × ' + m.away,
      sport: 'Soccer',
      startDate: m.kickoff,
      homeTeam: {{ '@type': 'SportsTeam', name: m.home }},
      awayTeam: {{ '@type': 'SportsTeam', name: m.away }}
    }};
    if (!m.finished && !m.live && ts(m) > Date.now()) e.eventStatus = 'https://schema.org/EventScheduled';
    if (m.league) e.isPartOf = {{ '@type': 'SportsLeague', name: m.league }};
    return e;
  }});
  if (evs.length) {{
    const sj = document.createElement('script');
    sj.type = 'application/ld+json';
    sj.textContent = JSON.stringify({{ '@context': 'https://schema.org', '@graph': evs }});
    document.head.appendChild(sj);
  }}

  const parts = [];
  if (usedPl) parts.push('الدوري الإنجليزي: ' + fmtS.format(new Date(pl.generated_at)));
  if (usedLg) parts.push('باقي البطولات: ' + fmtS.format(new Date(lg.generated_at)));
  document.getElementById('mu').textContent = parts.join(' · ') || '—';
}})();
</script>
<script src="../share-bar.js" defer></script>\n<script src="https://andrew101018.github.io/EDGE/analytics.js" defer></script>
</body>
</html>
"""

INDEX = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>صفحات الفرق: نتائج وماتشات الفرق الكبيرة | Edge Football</title>
<meta name="description" content="صفحة ثابتة لكل فريق كبير: الأهلي والزمالك وبيراميدز وأرسنال وريال مدريد ومانشستر سيتي وغيرهم — نتائج وماتشات جاية.">
<meta name="robots" content="index, follow">
<link rel="canonical" href="{site}/teams/">
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"CollectionPage","name":"صفحات الفرق: نتائج وماتشات الفرق الكبيرة | Edge Football","url":"{site}/teams/","inLanguage":"ar","isPartOf":{{"@type":"WebSite","name":"Edge Football","url":"{site}/"}}}}</script>
<meta property="og:site_name" content="Edge Football">
<meta property="og:locale" content="ar_AR">
<meta property="og:type" content="website">
<meta property="og:title" content="صفحات الفرق الكبيرة على Edge Football">
<meta property="og:description" content="نتائج وماتشات كل فريق كبير في صفحة واحدة.">
<meta property="og:url" content="{site}/teams/">
<meta property="og:image" content="https://cdn.jsdelivr.net/gh/andrew101018/EDGE@main/photo_2024-09-05_19-57-28.jpg">
<meta name="theme-color" content="#ff8a1f">
<link rel="icon" href="https://cdn.jsdelivr.net/gh/andrew101018/EDGE@main/photo_2024-09-05_19-57-28.jpg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cairo:wght@400;700;800;900&family=Bebas+Neue&display=swap" rel="stylesheet">
<style>
body{{margin:0;background:#0b0d10;color:#f4f1ea;font-family:'Cairo','Segoe UI',Tahoma,sans-serif;line-height:1.8}}
main{{max-width:760px;margin:0 auto;padding:20px 16px 48px}}
a{{color:#ff8a1f;text-decoration:none}}
nav{{padding:14px 16px;background:#111317;border-bottom:1px solid #2b2f36;text-align:center}}
nav a{{font-weight:bold;display:inline-block;padding:12px 6px;min-height:44px;box-sizing:border-box}}
h1{{font-size:1.4em;color:#ff8a1f}}
h2{{font-size:1.05em;color:#ff8a1f;margin:18px 0 8px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}}
.grid a{{display:block;background:#111317;border:1px solid #2b2f36;border-radius:12px;padding:14px 10px;text-align:center;font-weight:700}}
.grid a:hover{{border-color:#ff8a1f}}
</style>
</head>
<body>
<nav><a href="{site}/">Edge Football ⚽ الصفحة الرئيسية</a> · <a href="https://andrew101018.github.io/EDGE/store/">🛒 Edge Store</a> · <a href="https://andrew101018.github.io/EDGE/links.html">🔗 كل قنواتنا</a></nav>
<main>
<h1>صفحات الفرق</h1>
<p style="opacity:.75;font-size:.9em;">كل فريق ليه صفحة ثابتة فيها نتائجه وماتشاته الجاية، بتتحدث كل شوية مع التنبيه لو التحديث واقف.</p>
<h2>الفرق المصرية</h2>
<div class="grid">
{eg_links}
</div>
<h2>الفرق الأوروبية</h2>
<div class="grid">
{eu_links}
</div>
</main>
<script src="../share-bar.js" defer></script>\n<script src="https://andrew101018.github.io/EDGE/analytics.js" defer></script>
</body>
</html>
"""


def main():
    os.makedirs("teams", exist_ok=True)
    for slug, name, aliases, _grp in TEAMS:
        team_json = '{"name": %s, "slug": %s, "aliases": [%s]}' % (
            json_str(name), json_str(slug), ", ".join(json_str(a) for a in aliases))
        html = PAGE.format(name=name, slug=slug, site=SITE, team_json=team_json)
        with open(os.path.join("teams", slug + ".html"), "w", encoding="utf-8") as f:
            f.write(html)
    eg = "\n".join(f'  <a href="{s}.html">{n}</a>' for s, n, _a, g in TEAMS if g == "eg")
    eu = "\n".join(f'  <a href="{s}.html">{n}</a>' for s, n, _a, g in TEAMS if g == "eu")
    with open(os.path.join("teams", "index.html"), "w", encoding="utf-8") as f:
        f.write(INDEX.format(site=SITE, eg_links=eg, eu_links=eu))
    print(f"wrote {len(TEAMS)} team pages + teams/index.html")


def json_str(s):
    import json
    return json.dumps(s, ensure_ascii=False)


if __name__ == "__main__":
    main()
