#!/usr/bin/env python3
"""Build site/search-index.json: a small static index of the site's own pages.

The home page search (app-extras.js) searches the live data it already holds
(matches, tables, players, news). This index adds the pages that data does not
cover: articles, team pages, player pages, store designs and the main sections.

Titles come from each page's own <title>/og:title, descriptions from the meta
description, so nothing is invented. Deterministic: a second run changes nothing.

Run from the repo root: python3 scripts/build_search_index.py
"""
import glob
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "site", "search-index.json")
SITE = "https://andrew101018.github.io/EDGE"

TITLE = re.compile(r"<title>(.*?)</title>", re.S | re.I)
OGT = re.compile(r'<meta property="og:title" content="([^"]*)"', re.I)
DESC = re.compile(r'<meta name="description" content="([^"]*)"', re.I)
H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)
TAGS = re.compile(r"<[^>]+>")
GENERATED = re.compile(r"<!-- edge:generated from articles-src/")


def text(value):
    value = html.unescape(TAGS.sub(" ", value or ""))
    return re.sub(r"\s+", " ", value).strip()


# A moved page (meta refresh + noindex) is not a search result: sending someone
# there from the site's own search just bounces them. Same rule as build_feed.py.
REDIRECT = re.compile(r'http-equiv=["\']refresh["\']|name=["\']robots["\'][^>]*noindex', re.I)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def title_of(page):
    m = OGT.search(page) or TITLE.search(page)
    t = text(m.group(1)) if m else ""
    t = re.sub(r"\s*[|\-—]\s*Edge (Football|Store)\s*$", "", t, flags=re.I).strip()
    t = re.sub(r"\s*—\s*تيشيرت وهودي\s*$", "", t).strip()
    return t


def desc_of(page):
    m = DESC.search(page)
    return text(m.group(1))[:160] if m else ""


def slug_words(slug):
    return slug.replace("-", " ").replace("_", " ")


def entry(kind, title, url, sub, extra=""):
    return {"t": title, "u": url, "s": sub, "k": (extra + " " + url).strip()}


def build():
    items = []

    # articles
    for path in sorted(glob.glob(os.path.join(ROOT, "articles", "*.html"))):
        slug = os.path.splitext(os.path.basename(path))[0]
        if slug == "index":
            continue
        page = read(path)
        if REDIRECT.search(page):
            continue
        t = title_of(page)
        if not t:
            continue
        d = desc_of(page)
        items.append(entry("article", t, "articles/%s.html" % slug, d, "مقال مقالة أخبار " + slug_words(slug)))

    # team pages
    for path in sorted(glob.glob(os.path.join(ROOT, "teams", "*.html"))):
        slug = os.path.splitext(os.path.basename(path))[0]
        if slug == "index":
            continue
        page = read(path)
        if REDIRECT.search(page):
            continue
        t = title_of(page)
        if not t:
            continue
        items.append(entry("team", t, "teams/%s.html" % slug, desc_of(page), "فريق ماتشات نتائج " + slug_words(slug)))

    # player pages
    for path in sorted(glob.glob(os.path.join(ROOT, "players", "*.html"))):
        slug = os.path.splitext(os.path.basename(path))[0]
        if slug == "index":
            continue
        page = read(path)
        if REDIRECT.search(page):
            continue
        t = title_of(page)
        if not t:
            continue
        items.append(entry("player", t, "players/%s.html" % slug, desc_of(page), "لاعب " + slug_words(slug)))

    # store designs
    for path in sorted(glob.glob(os.path.join(ROOT, "store", "p", "*.html"))):
        slug = os.path.splitext(os.path.basename(path))[0]
        page = read(path)
        if REDIRECT.search(page):
            continue
        t = title_of(page)
        if not t:
            continue
        items.append(entry("store", t, "store/p/%s.html" % slug, desc_of(page),
                           "متجر ستور تيشيرت هودي هوديز تصميم " + slug_words(slug)))

    # main sections that are not generated from data
    sections = [
        ("الجولة: ماتشات الأسبوع والقنوات", "round.html", "ماتشات الجولة مواعيد القنوات"),
        ("الدوري المصري", "egypt.html", "الدوري المصري الترتيب الهدافين"),
        ("كل مقالات إيدج", "articles/", "مقالات أرشيف"),
        ("كل الفرق", "teams/", "فرق صفحات"),
        ("دليل اللاعبين", "players/", "لاعبين هدافين"),
        ("Edge Store", "store/", "متجر تيشيرت هودي ستور"),
        ("اتعلم الإحصائيات", "learn.html", "xG كلين شيت إحصائيات شرح"),
        ("أسئلة شائعة", "faq.html", "أسئلة شائعة مساعدة"),
        ("كل قنواتنا", "links.html", "تيليجرام يوتيوب فيسبوك إنستجرام تيك توك"),
        ("عن الموقع", "about.html", "عن إيدج مين إحنا"),
        ("مصادر البيانات", "sources.html", "مصادر بيانات"),
    ]
    for title, url, keys in sections:
        items.append(entry("page", title, url, "", keys))

    # de-duplicate by url, keep first
    seen, out = set(), []
    for it in items:
        if it["u"] in seen:
            continue
        seen.add(it["u"])
        out.append(it)

    payload = {"built_for": "home page search", "count": len(out), "items": out}
    return payload


def main():
    payload = build()
    new = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    old = ""
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            old = f.read()
    if old != new:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with open(OUT, "w", encoding="utf-8") as f:
            f.write(new)
        print("wrote site/search-index.json (%d entries, %d bytes)" % (payload["count"], len(new)))
    else:
        print("unchanged site/search-index.json (%d entries)" % payload["count"])


if __name__ == "__main__":
    main()
