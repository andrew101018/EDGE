#!/usr/bin/env python3
"""EDGE - add_nav.py: adds an Edge Store link and an all-channels link to the top nav of subpages.
Idempotent. Skips store/, fpl/, site/, docs/, news/. Also patches the page generators so regenerated pages keep the links.
Usage: python3 scripts/add_nav.py [--dry]"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {'.git', 'store', 'fpl', 'site', 'docs', 'news', '.github', 'captain-ledger', 'node_modules'}
BASE = 'https://andrew101018.github.io/EDGE'
NAV = re.compile(r'<nav>(?:(?!</nav>).)*</nav>')
def patch_nav(m):
    s = m.group(0)
    if 'الصفحة الرئيس' not in s or '/store/' in s:
        return s
    if 'class="vd-back"' in s:
        add = ('<a class="vd-back" href="%s/store/">🛒 Edge Store</a>'
               '<a class="vd-back" href="%s/links.html">🔗 كل قنواتنا</a>') % (BASE, BASE)
    else:
        add = ' · <a href="%s/store/">🛒 Edge Store</a> · <a href="%s/links.html">🔗 كل قنواتنا</a>' % (BASE, BASE)
    return s[:-len('</nav>')] + add + '</nav>'
changed = 0
for d, dirs, files in os.walk(ROOT):
    dirs[:] = [x for x in dirs if x not in SKIP]
    for f in files:
        ext = os.path.splitext(f)[1]
        if ext not in ('.html', '.py') or f == 'add_nav.py' or f == 'rebrand.py':
            continue
        if ext == '.py' and os.path.basename(d) != 'scripts':
            continue
        p = os.path.join(d, f)
        t = open(p, encoding='utf-8').read()
        n = NAV.sub(patch_nav, t)
        if n != t:
            changed += 1
            print('patched', os.path.relpath(p, ROOT))
            if '--dry' not in sys.argv:
                open(p, 'w', encoding='utf-8').write(n)
print('files changed:', changed)
