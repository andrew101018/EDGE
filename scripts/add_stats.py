#!/usr/bin/env python3
"""EDGE - add_stats.py: adds the existing anonymous GoatCounter loader (analytics.js) to every site page and to the page
generators/templates. No other tracking. Skips store/, site/, captain-ledger/, docs/, news/, .github/. Idempotent.
Usage: python3 scripts/add_stats.py [--dry]"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {'.git', 'store', 'site', 'captain-ledger', 'docs', 'news', '.github', 'node_modules'}
TAG = '<script src="https://andrew101018.github.io/EDGE/analytics.js" defer></script>'
GEN = {'build_team_pages.py', 'build_videos.py', 'player_page_template.html', 'players_index_template.html'}
changed = 0
for d, dirs, files in os.walk(ROOT):
    dirs[:] = [x for x in dirs if x not in SKIP]
    for f in files:
        p = os.path.join(d, f)
        in_scripts = os.path.basename(d) == 'scripts'
        if in_scripts:
            if f not in GEN: continue
        elif not f.endswith('.html'): continue
        t = open(p, encoding='utf-8').read()
        if 'analytics.js' in t or '</body>' not in t: continue
        n = t.replace('</body>', TAG + '\n</body>')
        changed += 1; print('patched', os.path.relpath(p, ROOT))
        if '--dry' not in sys.argv: open(p, 'w', encoding='utf-8').write(n)
print('files changed:', changed)
