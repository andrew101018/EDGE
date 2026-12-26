#!/usr/bin/env python3
"""Announce changed pages to the search engines that accept IndexNow.

    python3 scripts/indexnow_submit.py           # only articles this push changed
    python3 scripts/indexnow_submit.py --full    # every URL in sitemap.xml

IndexNow reaches Bing, Yandex, Seznam.cz, Naver and Yep. It does not reach Google: Google is not a
participant and retired its anonymous sitemap ping in 2023, so Search Console remains the only route
there and it needs the owner's account.

The key file is <key>.txt at the repo root, served at /EDGE/<key>.txt. It is passed as keyLocation
because this site is a subpath of andrew101018.github.io and the host root is not ours. A submission
returns 202 while the engine has not yet fetched the key, 200 once it has; both mean accepted, and
anything else is a failure this script reports rather than swallows.
"""
import json
import os
import re
import subprocess
import sys

KEY = '2457f30e34d19de8415dd2c0aeb95f0b'
HOST = 'andrew101018.github.io'
BASE = 'https://andrew101018.github.io/EDGE'
ENDPOINT = 'https://api.indexnow.org/indexnow'
BATCH = 100


def sitemap_urls():
    with open('sitemap.xml', encoding='utf-8') as f:
        return [u for u in re.findall(r'<loc>([^<]+)</loc>', f.read()) if u.startswith(BASE + '/')]


def changed_urls():
    """Only article pages this push actually changed, and only ones that still exist."""
    try:
        out = subprocess.run(['git', 'diff', '--name-only', 'HEAD^', 'HEAD'],
                             capture_output=True, text=True, check=True).stdout
    except subprocess.CalledProcessError:
        # First commit, or a shallow edge with nothing to compare against: announce nothing.
        return []
    urls = []
    for path in out.splitlines():
        path = path.strip()
        if not (path.startswith('articles/') and path.endswith('.html')):
            continue
        if not os.path.exists(path):
            continue
        urls.append('%s/%s' % (BASE, path))
    return urls


def post(chunk):
    body = json.dumps({'host': HOST, 'key': KEY,
                       'keyLocation': '%s/%s.txt' % (BASE, KEY),
                       'urlList': chunk})
    p = subprocess.run(['curl', '-sS', '-X', 'POST', ENDPOINT,
                        '-H', 'Content-Type: application/json; charset=utf-8',
                        '--data-binary', body,
                        '-o', '/tmp/indexnow.out', '-w', '%{http_code}'],
                       capture_output=True, text=True)
    code = (p.stdout or '').strip()
    detail = ''
    try:
        with open('/tmp/indexnow.out', 'rb') as f:
            detail = f.read()[:200].decode('utf-8', 'replace')
    except OSError:
        pass
    return code, detail


def main():
    full = '--full' in sys.argv
    urls = sitemap_urls() if full else changed_urls()
    if not urls:
        print('nothing to announce')
        return 0
    print('announcing %d url(s)%s' % (len(urls), ' (full sitemap)' if full else ''))
    failed = 0
    for i in range(0, len(urls), BATCH):
        chunk = urls[i:i + BATCH]
        code, detail = post(chunk)
        print('batch %d: %d urls -> HTTP %s %s' % (i // BATCH + 1, len(chunk), code, detail))
        if code not in ('200', '202'):
            failed += len(chunk)
    if failed:
        print('%d url(s) were not accepted' % failed)
        return 1
    print('all urls accepted')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
