"""Build library.html: every video and short on the site, grouped by the topics in videos.json.

The topics are already in the data (109 entries, nine topics). The order inside a group is the
order of the file, and the page says so, because only four entries carry a publish date.
"""
import html
import json

TOPICS = [
    ('epl', 'الدوري الإنجليزي'),
    ('barca', 'برشلونة'),
    ('ucl', 'دوري أبطال أوروبا'),
    ('nt', 'المنتخبات'),
    ('egy', 'الكورة المصرية'),
    ('united', 'مانشستر يونايتد'),
    ('legends', 'أساطير'),
    ('madrid', 'ريال مدريد'),
    ('misc', 'منوّع'),
]
LABEL = dict(TOPICS)

HEAD = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>مكتبة الفيديوهات | Edge Football</title>
<meta name="description" content="كل فيديوهات وشورتس إيدج مرتبة بالموضوع: الدوري الإنجليزي، برشلونة، أبطال أوروبا، الكورة المصرية وغيرها.">
<link rel="canonical" href="https://andrew101018.github.io/EDGE/library.html">
<meta property="og:title" content="مكتبة الفيديوهات | Edge Football">
<meta property="og:type" content="website">
<meta name="theme-color" content="#ff8a1f">
<link rel="stylesheet" href="fonts/fonts.css">
<link rel="preload" href="fonts/cairo-arabic.woff2" as="font" type="font/woff2" crossorigin>
<style>
body{margin:0;background:#0b0d10;color:#f4f1ea;font-family:'Cairo','Cairo Fallback','Segoe UI',Tahoma,sans-serif;line-height:1.7}
main{max-width:900px;margin:0 auto;padding:20px 16px 56px}
a{color:#ff8a1f}
nav{padding:14px 16px;background:#111317;border-bottom:1px solid #2b2f36;text-align:center}
nav a{font-weight:bold;text-decoration:none;display:inline-block;padding:12px 6px;min-height:44px;box-sizing:border-box}
h1{font-size:1.5em;margin:8px 0 4px}
.lead{color:#a8a29a;font-size:.9em;margin:0 0 6px}
.note{color:#a8a29a;font-size:.82em;margin:0 0 20px}
.toc{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 22px}
.toc a{background:#111317;border:1px solid #2b2f36;border-radius:18px;padding:6px 12px;font-size:.85em;text-decoration:none}
section{margin:0 0 26px}
h2{font-size:1.1em;color:#ef4444;border-bottom:2px solid #ef4444;padding-bottom:6px;margin:0 0 10px;display:flex;justify-content:space-between;align-items:baseline;gap:10px}
h2 span{color:#a8a29a;font-size:.7em;font-weight:400}
ul{list-style:none;margin:0;padding:0;display:grid;gap:8px}
li a{display:block;background:#111317;border:1px solid #2b2f36;border-radius:10px;padding:10px 12px;text-decoration:none;color:#f4f1ea;font-size:.92em}
li a b{color:#ffb454;font-weight:700;font-size:.8em;margin-inline-start:8px}
footer{color:#a8a29a;font-size:.8em;text-align:center;margin-top:28px}
</style>
</head>
<body>
<nav><a href="index.html">← رجوع للرئيسية</a></nav>
<main>
<h1>🎬 مكتبة الفيديوهات</h1>
<p class="lead">%d فيديو وشورت، مرتبين بالموضوع.</p>
<p class="note">الترتيب جوه كل موضوع هو ترتيب القائمة عندنا، مش بالتاريخ: معظم الفيديوهات مسجل معاها الموضوع بس، والتاريخ مش مسجل غير لأربعة منها. عشان كده مش بنرتبهم بالتاريخ بدل ما نخمّن. وكل فيديو بيتكتب مرة واحدة تحت أول موضوع ليه.</p>
<div class="toc">%s</div>
"""

FOOT = """<footer>الفيديوهات من قناة <a href="https://www.youtube.com/channel/UCNLMhxo5HLbXt8lMdA3RBtg" target="_blank" rel="noopener">يوتيوب إيدج</a>. • <a href="sources.html">المصادر وسياسة التصحيح</a></footer>
</main>
</body>
</html>
"""


def main():
    data = json.load(open('videos/videos.json', encoding='utf-8'))
    videos = data.get('videos') or []
    shorts = data.get('shorts') or []
    groups = {k: [] for k, _ in TOPICS}
    for kind, items in (('فيديو', videos), ('شورت', shorts)):
        for it in items:
            topics = it.get('topics') or ['misc']
            t = topics[0] if topics[0] in groups else 'misc'
            groups[t].append((kind, it))
    total = sum(len(v) for v in groups.values())
    toc = ''.join('<a href="#t-%s">%s (%d)</a>' % (k, LABEL[k], len(groups[k]))
                  for k, _ in TOPICS if groups[k])
    out = [HEAD % (total, toc)]
    for k, label in TOPICS:
        items = groups[k]
        if not items:
            continue
        rows = []
        for kind, it in items:
            vid = html.escape(it.get('id', ''))
            title = html.escape(it.get('title') or vid)
            rows.append('<li><a href="videos/%s.html">%s<b>%s</b></a></li>' % (vid, title, kind))
        out.append('<section id="t-%s"><h2>%s <span>%d</span></h2><ul>%s</ul></section>'
                   % (k, label, len(items), ''.join(rows)))
    out.append(FOOT)
    open('library.html', 'w', encoding='utf-8').write(''.join(out))
    print('library.html:', total, 'entries,', len([1 for k, _ in TOPICS if groups[k]]), 'topics')


if __name__ == '__main__':
    main()
