#!/usr/bin/env python3
"""EDGE - tap_nav.py: 44px tap targets for subpage navs (inline nav / .vd-back CSS) and store + channels links on the 404 page.
Idempotent. Skips store/, fpl/, site/, docs/, news/ and build_fpl.py. Usage: python3 scripts/tap_nav.py [--dry]"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {'.git', 'store', 'fpl', 'site', 'docs', 'news', '.github', 'captain-ledger', 'node_modules'}
EXTRA = 'display:inline-block;padding:12px 6px;min-height:44px;box-sizing:border-box'
SUBS = [
    ('nav a{font-weight:bold;text-decoration:none}', 'nav a{font-weight:bold;text-decoration:none;' + EXTRA + '}'),
    ('nav a{{font-weight:bold;text-decoration:none}', 'nav a{{font-weight:bold;text-decoration:none;' + EXTRA + '}'),
    ('nav a{font-weight:bold}', 'nav a{font-weight:bold;' + EXTRA + '}'),
    ('nav a{{font-weight:bold}', 'nav a{{font-weight:bold;' + EXTRA + '}'),
    ('border-radius:20px; padding:8px 18px; color:#a8a29a; text-decoration:none; margin:14px 14px 4px;',
     'border-radius:20px; padding:12px 18px; color:#a8a29a; text-decoration:none; margin:14px 14px 4px;'),
]
B = 'https://andrew101018.github.io/EDGE'
LK404 = ('    <a class="lk" href="/EDGE/store/"><span class="ic">🛒</span><span>Edge Store<small>تيشيرتات وهوديز بتصميمات كورة</small></span></a>\n'
         '    <a class="lk" href="/EDGE/links.html"><span class="ic">🔗</span><span>كل قنواتنا<small>تيليجرام ويوتيوب وإنستجرام وغيرها</small></span></a>\n')
changed = 0
for d, dirs, files in os.walk(ROOT):
    dirs[:] = [x for x in dirs if x not in SKIP]
    for f in files:
        ext = os.path.splitext(f)[1]
        if ext not in ('.html', '.py') or f in ('tap_nav.py', 'add_nav.py', 'rebrand.py', 'build_fpl.py'): continue
        if ext == '.py' and os.path.basename(d) != 'scripts': continue
        p = os.path.join(d, f)
        t = open(p, encoding='utf-8').read(); n = t
        for a, b in SUBS:
            if b not in n: n = n.replace(a, b)
        if f == '404.html' and d == ROOT and '/EDGE/store/' not in n:
            i = n.rfind('  </nav>')
            if i > 0: n = n[:i] + LK404 + n[i:]
        if n != t:
            changed += 1; print('patched', os.path.relpath(p, ROOT))
            if '--dry' not in sys.argv: open(p, 'w', encoding='utf-8').write(n)
print('files changed:', changed)
