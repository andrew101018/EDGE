#!/usr/bin/env python3
"""EDGE - rebrand.py: one-off colour/font migration (navy + amber -> black + orange, same as the store).
Colours only (plus the Bebas Neue font link/rule). Skips store/, data, images, the image generators and publishing code.
Idempotent. Usage: python3 scripts/rebrand.py [--dry]"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = ('.html', '.css', '.js', '.json', '.py')
SKIP_DIRS = {'.git', 'store', 'site', 'docs', 'news', 'node_modules', '.github', 'captain-ledger'}
SKIP_FILES = {'build_og_images.py', 'build_prediction_card.py', 'brand.py', 'runner.py', 'refresh_matches.py', 'edge_editorial.py',
              'test_fb.py', 'test_push.py', 'test_scorers.py', 'yt_auth.py', 'rebrand.py', 'qrcode.min.js', 'sw.js',
              'posted.json', 'feed.xml', 'build_feed.py', 'build_news_ingest.py', 'build_tsdb_cache.py', 'resolve_predictions.py',
              'pl_tsdb.py', 'lineup.py', 'lineup.sample.json', 'build_sitemap.py'}
ACCENT = {'#fbbf24': '#ff8a1f', '#f59e0b': '#ff8a1f', '#eebf63': '#ffb454', '#d4a24e': '#ffb454'}
LIGHT_ACCENT = {'#fbbf24': '#c2410c', '#f59e0b': '#c2410c', '#eebf63': '#c2410c', '#d4a24e': '#c2410c'}
DARK = {'#0b1220': '#0b0d10', '#0f172a': '#0b0d10', '#16213a': '#111317', '#1a2338': '#111317', '#101a2e': '#111317',
        '#24344f': '#2b2f36', '#232f4d': '#2b2f36', '#1e293b': '#1b1e24', '#334155': '#2b2f36',
        '#e2e8f0': '#f4f1ea', '#94a3b8': '#a8a29a', '#cbd5e1': '#d9d4ca', '#64748b': '#8a857c'}
RGBA = {'rgba(11,18,32': 'rgba(11,13,16', 'rgba(11, 18, 32': 'rgba(11, 13, 16', 'rgba(251,191,36': 'rgba(255,138,31',
        'rgba(251, 191, 36': 'rgba(255, 138, 31', 'rgba(245,158,11': 'rgba(255,138,31', 'rgba(245, 158, 11': 'rgba(255, 138, 31',
        'rgba(22,33,58': 'rgba(17,19,23', 'rgba(22, 33, 58': 'rgba(17, 19, 23', 'rgba(15,23,42': 'rgba(11,13,16', 'rgba(15, 23, 42': 'rgba(11, 13, 16'}
HEX = re.compile(r'#[0-9a-fA-F]{6}\b')
FONT_OLD = 'family=Cairo:wght@400;700;800;900&display=swap'
FONT_NEW = 'family=Cairo:wght@400;700;800;900&family=Bebas+Neue&display=swap'
HEAD_RULE = "h1,h2,h3{font-family:'Bebas Neue','Cairo','Segoe UI',Tahoma,sans-serif;letter-spacing:.4px}"

def conv_line(line):
    light = 'data-theme="light"' in line or "data-theme='light'" in line
    def sub(m):
        h = m.group(0).lower()
        if light and h in ACCENT:
            seg = re.split(r'[;{]', line[:m.start()])[-1]
            return ACCENT[h] if 'background' in seg else LIGHT_ACCENT[h]
        if h in ACCENT: return ACCENT[h]
        if not light and h in DARK: return DARK[h]
        return m.group(0)
    line = HEX.sub(sub, line)
    if not light:
        for a, b in RGBA.items(): line = line.replace(a, b)
    return line

def conv(text, name):
    out = ''.join(conv_line(l) for l in text.splitlines(keepends=True))
    if name.endswith('.html') or name.endswith('.py'):
        out = out.replace(FONT_OLD, FONT_NEW)
        if name.endswith('.html') and HEAD_RULE not in out and 'Bebas+Neue' in out and '<style>' in out:
            out = out.replace('<style>', '<style>\n' + HEAD_RULE, 1)
    return out

def main():
    dry = '--dry' in sys.argv
    n = 0
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for f in files:
            if not f.endswith(EXT) or f in SKIP_FILES: continue
            p = os.path.join(d, f)
            try: t = open(p, encoding='utf-8').read()
            except Exception: continue
            o = conv(t, f)
            if f == 'index.html': o = o.replace('style.css?v=22', 'style.css?v=22')
            if o != t:
                n += 1
                if not dry: open(p, 'w', encoding='utf-8').write(o)
    print('changed', n, 'files', '(dry)' if dry else '')

if __name__ == '__main__':
    main()
