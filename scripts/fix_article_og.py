#!/usr/bin/env python3
"""Give every hand-written article page its own social preview.

Each articles/<slug>.html gets:
  og:image            -> https://andrew101018.github.io/EDGE/articles/og-<slug>.jpg
  og:image:width/height/alt
  twitter:card/title/description/image (summary_large_image)

The og-<slug>.jpg cards are built by the share-images workflow; a page whose
card does not exist is left alone and reported. Generated pages (built from
articles-src/*.json) are skipped: build_articles.py owns those.

Idempotent: a second run changes nothing.
"""
import glob
import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://andrew101018.github.io/EDGE"
ART = os.path.join(ROOT, "articles")
GENERATED = re.compile(r"<!-- edge:generated from articles-src/")
OG_IMAGE = re.compile(r'<meta property="og:image" content="([^"]*)"')
OG_TITLE = re.compile(r'<meta property="og:title" content="([^"]*)"')
OG_DESC = re.compile(r'<meta property="og:description" content="([^"]*)"')
TITLE = re.compile(r"<title>(.*?)</title>", re.S)
DESC = re.compile(r'<meta name="description" content="([^"]*)"')


def attr(value):
    return value.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")


def main():
    changed = skipped = missing = 0
    for path in sorted(glob.glob(os.path.join(ART, "*.html"))):
        slug = os.path.splitext(os.path.basename(path))[0]
        if slug == "index":
            continue
        with open(path, encoding="utf-8") as f:
            page = f.read()
        if GENERATED.search(page):
            continue
        card_rel = "articles/og-%s.jpg" % slug
        if not os.path.exists(os.path.join(ROOT, card_rel)):
            print("skip articles/%s.html: no %s yet" % (slug, card_rel))
            missing += 1
            continue
        card = "%s/%s" % (SITE, card_rel)
        m_title = OG_TITLE.search(page) or TITLE.search(page)
        m_desc = OG_DESC.search(page) or DESC.search(page)
        title = html.unescape(m_title.group(1)).strip() if m_title else slug
        desc = html.unescape(m_desc.group(1)).strip() if m_desc else ""

        new = page
        if OG_IMAGE.search(new):
            new = OG_IMAGE.sub('<meta property="og:image" content="%s"' % card, new, count=1)
        else:
            print("skip articles/%s.html: no og:image tag" % slug)
            skipped += 1
            continue

        extra = []
        if 'property="og:image:width"' not in new:
            extra.append('<meta property="og:image:width" content="1200">')
        if 'property="og:image:height"' not in new:
            extra.append('<meta property="og:image:height" content="630">')
        if 'property="og:image:alt"' not in new:
            extra.append('<meta property="og:image:alt" content="%s">' % attr(title))
        if 'name="twitter:card"' not in new:
            extra.append('<meta name="twitter:card" content="summary_large_image">')
            extra.append('<meta name="twitter:title" content="%s">' % attr(title))
            if desc:
                extra.append('<meta name="twitter:description" content="%s">' % attr(desc))
            extra.append('<meta name="twitter:image" content="%s">' % card)
        if extra:
            block = "\n".join(extra)
            new = re.sub(r'(<meta property="og:image" content="[^"]*">)', r"\1\n" + block.replace("\\", "\\\\"), new, count=1)

        if new != page:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new)
            print("updated articles/%s.html" % slug)
            changed += 1

    print("%d page(s) updated, %d skipped, %d without a card" % (changed, skipped, missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
