#!/usr/bin/env python3
"""Add a "اقرأ كمان" (read more) block to every article page under articles/.

Most readers land on an article straight from a Facebook or WhatsApp share, so
each page should lead them to another one. The block is plain HTML links (no
JavaScript), built from the other article pages in the folder, newest first.

Works for both hand-written pages and pages generated from articles-src/*.json.
Idempotent: the block lives between two markers and is replaced in place, so a
second run changes nothing.

Run from the repo root: python3 scripts/build_related.py
"""
import glob
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_articles import score_run  # noqa: E402  one wrapper for every page, not a second copy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "articles")
START = "<!-- edge:related:start -->"
END = "<!-- edge:related:end -->"
OG_TITLE = re.compile(r'<meta property="og:title" content="([^"]*)"', re.I)
TITLE = re.compile(r"<title>(.*?)</title>", re.S | re.I)
DATE_LD = re.compile(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})"')
DATE_SLUG = re.compile(r"(\d{4}-\d{2}-\d{2})")
TAGS = re.compile(r"<[^>]+>")
PICK = 3

MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
          "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def text(value):
    return re.sub(r"\s+", " ", html.unescape(TAGS.sub(" ", value or ""))).strip()


def esc(value):
    return (value.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def ar_date(iso):
    try:
        y, m, d = (int(x) for x in iso.split("-"))
    except ValueError:
        return ""
    if not 1 <= m <= 12:
        return ""
    return "%d %s %d" % (d, MONTHS[m - 1], y)


def page_info(path):
    with open(path, encoding="utf-8") as f:
        page = f.read()
    m = OG_TITLE.search(page) or TITLE.search(page)
    title = text(m.group(1)) if m else ""
    title = re.sub(r"\s*[|\-—]\s*Edge Football\s*$", "", title, flags=re.I).strip()
    m = DATE_LD.search(page)
    date = m.group(1) if m else ""
    if not date:
        m = DATE_SLUG.search(os.path.basename(path))
        date = m.group(1) if m else ""
    return {"path": path, "slug": os.path.splitext(os.path.basename(path))[0],
            "title": title, "date": date, "page": page}


def block(current, others):
    picks = [o for o in others if o["slug"] != current["slug"]][:PICK]
    if not picks:
        return ""
    rows = []
    for o in picks:
        when = ar_date(o["date"])
        meta = ('<span style="opacity:.6;font-size:.78em;">%s</span>' % esc(when)) if when else ""
        rows.append(
            '  <li style="padding:9px 0;border-bottom:1px solid #2b2f36;">'
            '<a href="%s.html" style="color:#f4f1ea;text-decoration:none;font-weight:700;font-size:.95em;">%s</a>'
            '<br>%s</li>' % (esc(o["slug"]), score_run(esc(o["title"])), meta))
    return (START + "\n"
            '<section aria-label="مقالات تانية" style="background:#111317;border:1px solid #2b2f36;'
            'border-radius:12px;padding:14px 16px;margin-top:18px;text-align:right;">\n'
            '  <h2 style="color:#ff8a1f;font-size:1.02em;margin:0 0 6px;">📚 اقرأ كمان</h2>\n'
            '  <ul style="list-style:none;margin:0;padding:0;text-align:right;">\n'
            + "\n".join(rows) + "\n"
            '  </ul>\n'
            '  <p style="margin:10px 0 0;"><a href="https://andrew101018.github.io/EDGE/articles/" '
            'style="color:#ff8a1f;font-weight:700;font-size:.9em;">كل مقالات إيدج ←</a></p>\n'
            "</section>\n" + END)


def main():
    pages = [page_info(p) for p in sorted(glob.glob(os.path.join(ART, "*.html")))
             if os.path.splitext(os.path.basename(p))[0] != "index"]
    pages = [p for p in pages if p["title"]]
    pages.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)

    changed = 0
    for cur in pages:
        page = cur["page"]
        new_block = block(cur, pages)
        if START in page and END in page:
            updated = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _m: new_block, page, flags=re.S)
        elif new_block and "</main>" in page:
            updated = page.replace("</main>", new_block + "\n</main>", 1)
        else:
            print("skip articles/%s.html: no </main> to insert before" % cur["slug"])
            continue
        if updated != page:
            with open(cur["path"], "w", encoding="utf-8") as f:
                f.write(updated)
            changed += 1
    print("related blocks: %d page(s) updated, %d article(s) in the list" % (changed, len(pages)))


if __name__ == "__main__":
    main()
