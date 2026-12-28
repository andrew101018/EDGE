#!/usr/bin/env python3
"""EDGE — news_record.py
Writes one verified-news record into news/incoming/ from the command line.

One command, one file, no editing by hand:

  python3 scripts/news_record.py \
    --section news \
    --title "العنوان كما سينشر" \
    --body "نص الخبر كما سينشر، فقرة واحدة أو أكتر" \
    --source-name "اليوم السابع" --source-url "https://..." \
    --also "https://..." \
    --published-at "2026-12-28T20:15:00+02:00"

What it checks before writing (the same contract build_news_ingest.py enforces,
plus the house rules, so a bad record never reaches the workflow):
  * section is news | world | opinion
  * title, body, source name and source URL are present
  * every source URL starts with http and at least two distinct sources are given
  * timestamps carry an explicit timezone offset (published_at may be a bare date)
  * the id is new: not already in news/incoming/ and not already in site/data.json
  * the body carries no HTML tags and no markdown links

It never fetches anything. It writes what the operator verified, and nothing else.
Run from the repo root: python3 scripts/news_record.py --help
"""
import argparse, glob, json, os, re, sys, unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INCOMING = os.path.join(ROOT, 'news', 'incoming')
DATA = os.path.join(ROOT, 'site', 'data.json')
CAIRO = ZoneInfo('Africa/Cairo')
SECTIONS = ('news', 'world', 'opinion')
PREFIX = {'news': 'nws', 'world': 'wld', 'opinion': 'opn'}


def fail(msg):
    sys.stderr.write('news_record: ' + msg + '\n')
    raise SystemExit(2)


def parse_ts(raw, field, allow_date=False):
    raw = str(raw).strip()
    if allow_date and re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw):
        return raw
    try:
        dt = datetime.fromisoformat(raw.replace('Z', '+00:00'))
    except ValueError:
        fail('%s is not an ISO 8601 timestamp: %r' % (field, raw))
    if dt.tzinfo is None:
        fail('%s must carry an explicit timezone offset, e.g. 2026-12-28T20:15:00+02:00' % field)
    return raw


def slugify(title, limit=48):
    """A record id is ASCII: Latin letters and digits from the title, lowercased.
    An Arabic title leaves nothing to slug, so the id falls back to a short
    content hash — stable, unique, and still readable next to its date."""
    out = []
    for ch in title:
        if ch.isascii() and (ch.isalnum()):
            out.append(ch.lower())
        elif ch in ' -_/':
            out.append('-')
    s = re.sub(r'-+', '-', ''.join(out)).strip('-')[:limit].strip('-')
    if len(s) < 3:
        import hashlib
        s = hashlib.sha1(title.encode('utf-8')).hexdigest()[:8]
    return s


def existing_ids():
    ids = set()
    for f in glob.glob(os.path.join(INCOMING, '*.json')):
        try:
            r = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        if isinstance(r, dict) and r.get('id'):
            ids.add(str(r['id']))
        for m in (r.get('results') or []) if isinstance(r, dict) else []:
            if isinstance(m, dict) and m.get('id'):
                ids.add(str(m['id']))
    try:
        data = json.load(open(DATA, encoding='utf-8'))
        ids |= {str(x) for x in (data.get('news_ids') or [])}
        for sec in SECTIONS:
            for it in (data.get(sec) or []):
                if isinstance(it, dict) and it.get('id'):
                    ids.add(str(it['id']))
    except FileNotFoundError:
        pass
    return ids


def main():
    p = argparse.ArgumentParser(description='Write one verified-news record into news/incoming/.')
    p.add_argument('--section', required=True, choices=SECTIONS)
    p.add_argument('--title', required=True)
    p.add_argument('--body', required=True)
    p.add_argument('--source-name', required=True)
    p.add_argument('--source-url', required=True)
    p.add_argument('--also', action='append', default=[], metavar='URL',
                   help='a second (or third) independent source URL; at least one is required')
    p.add_argument('--published-at', help='ISO 8601 with offset, or a bare YYYY-MM-DD; default: now (Cairo)')
    p.add_argument('--checked-at', help='ISO 8601 with offset; default: now (Cairo)')
    p.add_argument('--image', default='', help='image URL, optional')
    p.add_argument('--id', help='record id; default: <prefix>-<YYYY-MM-DD>-<slug of title>')
    p.add_argument('--dry-run', action='store_true', help='validate and print, write nothing')
    a = p.parse_args()

    title, body = a.title.strip(), a.body.strip()
    if len(title) < 12:
        fail('title is too short to be a headline (%d chars)' % len(title))
    if len(body) < 80:
        fail('body is too short to be a news item (%d chars)' % len(body))
    if re.search(r'<[a-zA-Z/][^>]*>', body) or re.search(r'\[[^\]]+\]\([^)]+\)', body):
        fail('body must be plain text: no HTML tags and no markdown links')

    urls = [a.source_url.strip()] + [u.strip() for u in a.also]
    for u in urls:
        if not u.startswith('http'):
            fail('source URL must start with http: %r' % u)
    distinct = []
    for u in urls:
        if u not in distinct:
            distinct.append(u)
    if len(distinct) < 2:
        fail('two independent sources are required (README rule); add --also "https://..."')

    now = datetime.now(CAIRO)
    checked = parse_ts(a.checked_at, 'checked_at') if a.checked_at else now.isoformat(timespec='seconds')
    if a.published_at:
        published = parse_ts(a.published_at, 'published_at', allow_date=True)
    else:
        published = now.isoformat(timespec='seconds')

    day = (a.checked_at or checked)[:10]
    rid = a.id or '%s-%s-%s' % (PREFIX[a.section], day, slugify(title))
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{4,90}', rid):
        fail('id must be lowercase a-z, 0-9 and dashes: %r' % rid)
    if rid in existing_ids():
        fail('id already exists (%s); a record is never ingested twice — change the title or pass --id' % rid)

    rec = {
        'id': rid,
        'section': a.section,
        'title': title,
        'body': body,
        'source_name': a.source_name.strip(),
        'source_url': distinct[0],
        'sources': distinct,
        'published_at': published,
        'checked_at': checked,
        'image': a.image.strip(),
    }
    path = os.path.join(INCOMING, rid + '.json')
    if a.dry_run:
        print('news_record: OK (dry run, nothing written)\n' + json.dumps(rec, ensure_ascii=False, indent=1))
        return
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(rec, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    print('news_record: wrote %s' % os.path.relpath(path, ROOT))
    print('  section=%s sources=%d published=%s checked=%s' % (a.section, len(distinct), published, checked))
    print('  next: commit news/incoming/%s.json — the news-ingest workflow merges it into site/data.json' % rid)


if __name__ == '__main__':
    main()
