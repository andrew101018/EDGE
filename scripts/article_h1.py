#!/usr/bin/env python3
"""EDGE - article_h1.py: turns the article title (first h3 with the title style) into the page's h1. Idempotent.
Usage: python3 scripts/article_h1.py [--dry]"""
import glob, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAT = re.compile(r'<h3( style="font-size:1\.35em;margin-bottom:6px;">)(.*?)</h3>', re.S)
n = 0
for p in sorted(glob.glob(os.path.join(ROOT, 'articles', '*.html'))):
    t = open(p, encoding='utf-8').read()
    if '<h1' in t: continue
    new, c = PAT.subn(r'<h1\1\2</h1>', t, count=1)
    if c:
        n += 1; print('patched', os.path.basename(p))
        if '--dry' not in sys.argv: open(p, 'w', encoding='utf-8').write(new)
print('files changed:', n)
