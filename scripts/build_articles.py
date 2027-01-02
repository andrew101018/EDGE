#!/usr/bin/env python3
"""Build EDGE article pages from articles-src/*.json.

Each JSON file in articles-src/ becomes articles/<slug>.html using the same
template as the hand-written articles (RTL Arabic, same head, nav, social row,
card blocks, sources footer), and the home-page article list between the
EDGE:ARTICLES markers is rebuilt from the same files, newest first.

Plain text only: every string is HTML-escaped. No markdown, no raw HTML.

Run from the repo root:
    python3 scripts/build_articles.py

Deleting an articles-src/<slug>.json removes its generated page on the next
run. Hand-written pages (no generated marker) are never touched.
"""
import glob
import html
import json
import os
import re
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "articles-src")
OUT_DIR = os.path.join(ROOT, "articles")
INDEX = os.path.join(ROOT, "index.html")

SITE = "https://andrew101018.github.io/EDGE"
BRAND = "Edge Football"
LOGO = "https://cdn.jsdelivr.net/gh/andrew101018/EDGE@main/photo_2024-09-05_19-57-28.jpg"

NAV = ('<nav><a href="{s}/">Edge Football \u26bd الصفحة الرئيسية</a> · '
       '<a href="{s}/articles/">كل المقالات</a> · '
       '<a href="{s}/store/">🛒 Edge Store</a> · '
       '<a href="{s}/links.html">🔗 كل قنواتنا</a></nav>')

SOCIAL_LINKS = [
    ("https://t.me/edgefootballplatform", "📲 تيليجرام"),
    ("https://www.youtube.com/channel/UCNLMhxo5HLbXt8lMdA3RBtg", "📺 يوتيوب"),
    ("https://www.facebook.com/share/1Gohnia7GU/", "📘 فيسبوك"),
    ("https://www.tiktok.com/@andr8w_10?_r=1&_t=ZS-99DBAk3ILae", "🎵 تيك توك"),
    ("https://www.instagram.com/edge_footballl?igsi=cHU5dGY0ZTZvdmN4", "📸 إنستجرام"),
    ("https://www.threads.com/@edge_footballl", "🧵 ثريدز"),
]

MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
          "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MARKER_RE = re.compile(r"<!-- edge:generated from articles-src/([a-z0-9-]+)\.json -->")
START = "<!-- EDGE:ARTICLES:START -->"
END = "<!-- EDGE:ARTICLES:END -->"

PROBLEMS = []
WARNINGS = []


def esc(value):
    return html.escape(str(value), quote=True)


def ar_date(iso):
    d = date.fromisoformat(iso)
    return "%d %s %d" % (d.day, MONTHS[d.month - 1], d.year)


AR_DIGITS = str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")

# A pair of numbers joined by a hyphen (a score, a season span, a range) reads
# backwards in RTL when both numbers are Latin: "4-3" is laid out as one
# left-to-right run, so an Arabic reader meets the 3 first. Arabic-Indic digits
# are laid out right to left, so the first number sits next to the first team.
NUM_PAIR = re.compile(r"(?<![\d/.-])(\d{1,4})(\s*[-–]\s*)(\d{1,4})(?![\d/-])(?!\.\d)")


def ar_number_pairs(text):
    return NUM_PAIR.sub(
        lambda m: m.group(1).translate(AR_DIGITS) + m.group(2) + m.group(3).translate(AR_DIGITS),
        text,
    )


ODDS_HINT = re.compile(r"(فرص|فرصة|احتمال|بنسبة|مراهنا|odds)")


def clean(value, field, limit=None):
    raw = " ".join(str(value).split())
    for m in NUM_PAIR.finditer(raw):
        sides = (m.group(1), m.group(3))
        # A three-digit side beside a short one is the odds shape (150-1). Years and
        # season spans are four digits or two, so they stay quiet.
        if 3 in (len(sides[0]), len(sides[1])) and not ODDS_HINT.search(
            raw[max(0, m.start() - 40):m.start()]
        ):
            WARNINGS.append(
                "%s: large pair (%s) with no odds wording — left as written; if it is odds, "
                "say so in the sentence or write it with إلى" % (field, m.group(0))
            )
    text = no_pair_in_prose(raw, field)
    for pattern, why in INTERNAL_MARKS:
        if pattern.search(text):
            WARNINGS.append("%s: %s may hold %s" % (field, field, why))
    if "<" in text or ">" in text:
        WARNINGS.append("%s: contains < or > — escaped as text, plain text only is better" % field)
    if limit and len(text) > limit:
        WARNINGS.append("%s: %d chars (soft limit %d)" % (field, len(text), limit))
    return text


SCORE_PAIR = re.compile(r"(?<![\d/.\u2013-])(\d{1,2})(\s*-\s*)(\d{1,2})(?![\d/\u2013-])(?!\.\d)")
PROSE_SKIP = ("table cell", "table head")


def no_pair_in_prose(raw, field):
    """Odds read as words; a score stays a score.

    Changed on main's word, 28 December 2026. This used to rewrite every hyphenated
    pair as «4 مقابل 3», which is right for odds and wrong for a result: in Arabic
    sports writing a scoreline is «4-3», and «مقابل» reads like a translation of
    "versus". It also defeated score_run(), which wraps a pair in a bdi run so it
    keeps its left-to-right order inside an Arabic paragraph: by the time score_run
    saw the text there was no pair left to wrap.

    So the pair is kept and the wrapper does the bidi work, except where the
    sentence is about odds: a pair within 40 characters of فرص، احتمال، نسبة،
    مراهنا or odds is written «150 إلى 1». A pair carrying a three- or four-digit
    side and no odds wording is left exactly as written and warned about, because
    that is a shape where the author should say which one it is.
    """
    if field in PROSE_SKIP:
        return raw

    def sub(m):
        before = raw[max(0, m.start() - 40):m.start()]
        if ODDS_HINT.search(before):
            return "%s إلى %s" % (m.group(1), m.group(3))
        return m.group(0)

    return NUM_PAIR.sub(sub, raw)


# 28 December 2026, main's rule: a draft must never reach a reader with its own
# review marks still in it. «... في الدقيقة 117؟ لا: مولامبا سجل ...» was written
# into a live piece on this day; the fact was right and the sentence was a note to
# self. These are errors, not warnings: the build stops and names the line.
# A colon after a number is NOT in this list: «2005: يوفنتوس» is the house shape for
# a dated heading, and «كسبتها 6-0: هدفين لكيمبس» is prose. The artifact those two
# share is the «لا:» that follows a question mark, and that is what gets caught.
INTERNAL_MARKS = [
    (re.compile(r"؟\s*(لا|لأ)\s*[:،]"), "a question mark followed by «لا:» — a review note, not prose"),
    (re.compile(r"(?<![.\n])\s(لا|لأ)\s*:\s"), "«لا:» in the middle of a sentence — a review note"),
    (re.compile(r"\([^)]*(صح|تأكد|تأكّد|مصدر)[^)]*\)"), "a parenthetical holding a review word (صح / تأكد / مصدر)"),
]

# Absolute claims are where a wrong sentence does the most damage: "the only",
# "the first", "twice". They are not made fatal here, because 39 blocks in the
# 30 existing pieces carry one and a true «الهدف الوحيد» is not a defect. Every
# one is printed in the build log so it is checked rather than trusted.
# The claim is the meaning, not the wording: anything that says no one else did it needs
# its proof named. «أول ماتش» was passing the old list while «أول فريق» was caught, and
# that is the same claim in two shapes. «الشوط الأول» and «أول ربع ساعة» are not claims
# at all, so they are excluded: a check that fires on ordinary prose teaches people to
# ignore it.
ABSOLUTE_CLAIM = re.compile(
    r"(الوحيد في|الوحيد اللي|الوحيد من|الوحيدة في|الوحيدة اللي|الأول والوحيد"
    r"|أول وآخر|لسه الوحيد"
    r"|أول\s+(?:فريق|نادي|منتخب|لاعب|مدرب|بطولة|لقب|كأس|ماتش|مرة|نهائي|هداف|حارس"
    r"|مصري|عربي|أفريقي|عالمي|دوري|أول مرة في تاريخ)"
    r"|آخر\s+(?:فريق|نادي|منتخب|لاعب|مدرب|مرة|لقب|بطولة|ماتش)"
    r"|مفيش\s+(?:نادي|فريق|منتخب|لاعب|حد|أي\s+حد)"
    r"|لحد\s+(?:دلوقتي|النهاردة|الآن)"
    r"|ما\s+(?:حصلش|اتعملش|حصل)\s+قبل\s+كده)"
)

# Ordinary prose that contains a first/last word without making a claim about history.
NOT_A_CLAIM = re.compile(
    r"(?:الشوط|الوقت|الربع|النص|التلت|الدقيقة|الدقايق|الجزء|الفصل|الصف|السطر|الهدف|الأسبوع|الجولة)"
    r"\s+(?:الأول|الأخير)"
    r"|أول\s+(?:ربع|نص|تلت|دقيقة|دقايق|دقيقتين|خمس|عشر|تلات|أربع|شوط|وقت|جزء)"
    r"|آخر\s+(?:دقيقة|دقايق|دقيقتين|خمس|عشر|تلات|أربع|ربع|نص|شوط|وقت|جزء)"
)


# A build log is read by a person deciding whether a sentence is right. A cut of the
# sentence makes that reader judge words the piece does not contain, which is worse
# than no check at all, so every finding prints the whole sentence around the match.
SENTENCE_END = re.compile(r"[.\u061f!\n]")


def sentence_at(text, start, end):
    left = 0
    for m in SENTENCE_END.finditer(text, 0, start):
        left = m.end()
    m = SENTENCE_END.search(text, end)
    right = m.end() if m else len(text)
    return text[left:right].strip()


def check_internal_marks(slug, where, text, problems):
    for pattern, why in INTERNAL_MARKS:
        m = pattern.search(text)
        if m:
            problems.append("%s: %s has %s — «%s»" % (slug, where, why, sentence_at(text, m.start(), m.end())))


def validate(slug, data):
    problems = []

    def need(key):
        if data.get(key) in (None, "", [], {}):
            problems.append("%s: missing required field '%s'" % (slug, key))
            return None
        return data[key]

    if data.get("slug") and data["slug"] != slug:
        problems.append("%s: 'slug' field '%s' does not match the file name" % (slug, data["slug"]))

    title, description = need("title"), need("description")
    published, lead, blocks, sources = need("date"), need("lead"), need("blocks"), need("sources")
    if problems:
        return None

    if not 15 <= len(title) <= 110:
        WARNINGS.append("%s: title is %d chars (aim 30-90)" % (slug, len(title)))
    if not 60 <= len(description) <= 200:
        WARNINGS.append("%s: description is %d chars (aim 80-200; it is the meta description)" % (slug, len(description)))
    try:
        date.fromisoformat(str(published))
    except ValueError:
        problems.append("%s: date must be YYYY-MM-DD, got %r" % (slug, published))
    if data.get("updated"):
        try:
            date.fromisoformat(str(data["updated"]))
        except ValueError:
            problems.append("%s: updated must be YYYY-MM-DD, got %r" % (slug, data["updated"]))
    if not isinstance(lead, str) or len(lead) < 40:
        problems.append("%s: lead must be a real intro paragraph (40+ chars)" % slug)

    if not isinstance(blocks, list) or not blocks:
        problems.append("%s: blocks must be a non-empty list" % slug)
        blocks = []
    for i, block in enumerate(blocks, 1):
        if not isinstance(block, dict):
            problems.append("%s: block %d must be an object" % (slug, i))
            continue
        if not [k for k in ("h", "p", "list", "quote", "table") if k in block]:
            problems.append("%s: block %d has none of h/p/list/quote/table" % (slug, i))
        if "h" in block and not [k for k in ("p", "list", "table") if k in block]:
            problems.append("%s: block %d has a heading but no p, list or table under it" % (slug, i))
        for field in ("h", "p", "quote"):
            if isinstance(block.get(field), str):
                check_internal_marks(slug, "block %d.%s" % (i, field), block[field], problems)
                for m in ABSOLUTE_CLAIM.finditer(block[field]):
                    if NOT_A_CLAIM.fullmatch(m.group(1)) or NOT_A_CLAIM.match(m.group(1)):
                        continue
                    claim = m.group(1)
                    sentence = sentence_at(block[field], m.start(), m.end())
                    # From 7 January 2027 an absolute claim needs its proof named on the block.
                    # Pieces published before that keep the warning: main's call on 28 December
                    # was that rewriting 39 live blocks to satisfy a new rule costs more than it
                    # buys, while a new piece should never be born without the check.
                    if str(data.get("date") or "") >= "2027-01-07" and not block.get("checked"):
                        problems.append(
                            "%s: block %d.%s makes an absolute claim (%s) and the block has no 'checked' "
                            "field naming what proves it — «%s»" % (slug, i, field, claim, sentence)
                        )
                    else:
                        WARNINGS.append(
                            "%s: block %d.%s makes an absolute claim (%s) — check it against a source — «%s»"
                            % (slug, i, field, claim, sentence)
                        )
        if isinstance(block.get("list"), list):
            for item in block["list"]:
                if isinstance(item, str):
                    check_internal_marks(slug, "block %d.list" % i, item, problems)
        if "table" in block:
            table = block["table"]
            if not isinstance(table, dict) or not table.get("head") or not table.get("rows"):
                problems.append("%s: block %d table needs 'head' and 'rows'" % (slug, i))

    if not isinstance(sources, list) or len(sources) < 2:
        problems.append("%s: needs at least 2 sources (site rule: every claim verifiable)" % slug)
        sources = []
    for i, src in enumerate(sources, 1):
        if not isinstance(src, dict) or not src.get("name") or not src.get("url"):
            problems.append("%s: source %d needs 'name' and 'url'" % (slug, i))
        elif not re.match(r"^https?://", str(src["url"])):
            problems.append("%s: source %d url must start with http:// or https://" % (slug, i))

    for key in ("video", "image"):
        if data.get(key) and not re.match(r"^https?://", str(data[key])):
            problems.append("%s: %s must be a full http(s) URL" % (slug, key))

    chars = len(lead) + sum(len(str(b.get("p", ""))) + len(str(b.get("h", "")))
                            + len(" ".join(map(str, b.get("list") or [])))
                            for b in blocks if isinstance(b, dict))
    if chars < 1200:
        WARNINGS.append("%s: body is %d chars — the long pieces run 2,500+" % (slug, chars))
    if len(blocks) > 24:
        WARNINGS.append("%s: %d blocks is a lot (12-18 reads best)" % (slug, len(blocks)))

    if problems:
        PROBLEMS.extend(problems)
        return None
    return data


CARD_OPEN = ('<div style="background:#111317;border:1px solid #2b2f36;border-radius:12px;'
             'padding:16px;margin-bottom:12px;">')
H3 = '<h3 style="color:#ff8a1f;margin-bottom:6px;font-size:1.05em;">'
P = '<p style="line-height:1.9;">'

SCORE_RE = re.compile(r'(?<![\d\u2013-])(\d{1,2}\s*[-\u2013]\s*\d{1,2})(?![\d\u2013-])')
# The separator may be an en dash: a date range in a table cell is written 10–16, and the
# ASCII-only pattern left it unwrapped until 30 December 2026.
# A score is two short numbers around one hyphen. 4-4-2 and 2026-12-23 are
# not scores: the lookarounds refuse a hyphen that is itself inside a longer
# chain, so a formation is never split into a bdi run and a stray -2.


# A season range is four digits, a hyphen and two more: 1995-96, 2012-13. In an Arabic
# paragraph the pair swaps and the reader meets «96-1995». The score pattern below cannot catch
# it, because it asks for one or two digits on each side, and the lookarounds here keep a date
# such as 2026-12-23 from being split at its first hyphen.
SEASON_RE = re.compile(r'(?<![\d\u2013/-])(\d{4}\s*[-\u2013]\s*\d{2,4})(?![\d\u2013/-])')

MINUTE_RE = re.compile(r'(\d+\+\d+)')
# A kickoff time (21:30) and a percentage (20%) flip as well, and both are ordinary in this
# site's prose. The clock pattern needs digits on both sides of the colon with no space, so a
# title such as «أرسنال 2003/04: 38 ماتش» is not read as a time.
CLOCK_RE = re.compile(r'(?<![\d:])(\d{1,2}:\d{2})(?![\d:])')
PERCENT_RE = re.compile(r'(\d+(?:[.,]\d+)?\s*%)')


def score_run(text):
    """Keep a score like 2-1, and a minute like 90+1, as one left-to-right run.

    The table cells already kept a score from wrapping mid-pair; the same treatment is
    needed in running text for stoppage time. In an Arabic paragraph the plus sign makes
    90+1 display as 1+90 - measured on the live page on 22 Dec 2026 by comparing the
    x positions of the four characters - so the reader meets the wrong minute. Both
    patterns are wrapped here, and every body field goes through this function.
    """
    text = SEASON_RE.sub(r'<bdi dir="ltr" style="white-space:nowrap">\1</bdi>', text)
    text = SCORE_RE.sub(r'<bdi dir="ltr" style="white-space:nowrap">\1</bdi>', text)
    text = CLOCK_RE.sub(r'<bdi dir="ltr" style="white-space:nowrap">\1</bdi>', text)
    text = PERCENT_RE.sub(r'<bdi dir="ltr" style="white-space:nowrap">\1</bdi>', text)
    return MINUTE_RE.sub(r'<bdi dir="ltr" style="white-space:nowrap">\1</bdi>', text)


def render_blocks(blocks):
    out = []
    for block in blocks:
        head = H3 + score_run(esc(clean(block["h"], "heading"))) + "</h3>" if block.get("h") else ""
        # Every body part a block carries is rendered. These used to be an if/elif
        # chain, so a block holding both a paragraph and a table drew the paragraph
        # and dropped the table without a word. Content is never discarded silently:
        # anything unknown here is a hard error, not an empty body.
        body = ""
        if block.get("p"):
            body += P + score_run(esc(clean(block["p"], "paragraph"))) + "</p>"
        if block.get("list"):
            items = "".join("<li>%s</li>" % score_run(esc(clean(x, "list item"))) for x in block["list"])
            body += '<ul style="margin:0;padding-inline-start:22px;line-height:1.9;">%s</ul>' % items
        if block.get("table"):
            table = block["table"]
            thead = "".join('<th style="text-align:right;padding:6px 8px;border-bottom:1px solid #2b2f36;">%s</th>'
                            % score_run(esc(clean(c, "table head"))) for c in table["head"])
            rows = ""
            for row in table["rows"]:
                cells = "".join('<td style="padding:6px 8px;border-bottom:1px solid #1b1e23;">%s</td>'
                                % score_run(esc(clean(c, "table cell"))) for c in row)
                rows += "<tr>%s</tr>" % cells
            body += ('<table class="art-tbl" style="width:100%;border-collapse:collapse;font-size:.95em;margin-top:6px;">'
                     "<thead><tr>" + thead + "</tr></thead><tbody>" + rows + "</tbody></table>")
        if not body and not head and not block.get("quote"):
            raise SystemExit("block has nothing renderable: %r" % sorted(block))
        if head or body:
            out.append(CARD_OPEN + head + body + "</div>")
        if block.get("quote"):
            out.append('<blockquote style="border-inline-start:3px solid #ff8a1f;margin:0 0 12px;'
                       'padding:6px 14px;opacity:.9;line-height:1.9;">%s</blockquote>'
                       % score_run(esc(clean(block["quote"], "quote"))))
    return "\n".join(out)


def today_cairo():
    """The publishing day, in the timezone the site publishes for.

    The date field is what a reader sees and what orders the home page, /articles/ and the
    feed, so an article dated 11 January must not exist on 2 January. On 2 January 2027
    eighteen articles dated 3-11 January were live: the builder wrote every page the moment
    its JSON was committed and never looked at the date. The queue is right; publishing it
    early was not. This is the day the build compares against, and it is Cairo's day, not
    UTC's, because a 20:00 Cairo piece is still today's piece.
    """
    return datetime.now(ZoneInfo("Africa/Cairo")).date().isoformat()


REDIRECT_TARGET = re.compile(r"^[a-z0-9-]+$")


def render_redirect(slug, target):
    """A page that moved keeps its old URL alive: meta refresh, noindex, canonical
    on the new page. The source file stays, because the builder deletes any page
    whose source is gone; a redirect page with no source survives only until the
    next build that touches articles-src."""
    url = SITE + "/articles/" + target + ".html"
    return (
        '<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>المقال اتنقل | Edge Football</title>'
        '<meta name="robots" content="noindex">'
        '<link rel="canonical" href="%s">'
        '<meta http-equiv="refresh" content="0; url=%s.html">'
        "<style>body{background:#0b0d10;color:#f4f1ea;font-family:'Segoe UI',Tahoma,sans-serif;"
        'direction:rtl;text-align:center;padding:60px 18px}a{color:#ff8a1f;font-weight:bold}</style>'
        '</head><body><p>المقال ده اتنقل لصفحة تانية.</p>'
        '<p><a href="%s.html">اضغط هنا لو ما اتنقلتش لوحدك</a></p></body></html>\n'
        % (url, target, target)
    )


def render_page(slug, data):
    title = clean(data["title"], "title")
    description = clean(data["description"], "description")
    lead = clean(data["lead"], "lead")
    published = str(data["date"])
    updated = str(data.get("updated") or "")
    url = "%s/articles/%s.html" % (SITE, slug)
    image = str(data.get("image") or "%s/articles/og-%s.jpg" % (SITE, slug))
    modified = updated if updated and updated != published else ""

    ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": title,
        "description": description,
        "inLanguage": "ar",
        "datePublished": published,
        "author": {"@type": "Organization", "name": BRAND},
        "publisher": {"@type": "Organization", "name": BRAND,
                      "logo": {"@type": "ImageObject", "url": LOGO}},
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "image": image,
    }
    if modified:
        ld["dateModified"] = modified

    video = ""
    if data.get("video"):
        video = ('    <p style="font-size:.85em;margin-top:10px;"><a href="%s" style="color:#ff8a1f;">'
                 "🎬 شاهد الفيديو المرتبط ↗</a></p>\n" % esc(data["video"]))

    updated_line = ""
    if modified:
        updated_line = ('    <p style="opacity:.7;font-size:.8em;margin:-10px 0 14px;">آخر تحديث: %s</p>\n'
                        % esc(ar_date(modified)))

    sources = " · ".join(
        '<a href="%s" style="color:#ff8a1f;" rel="noopener">%s</a>'
        % (esc(s["url"]), score_run(esc(" ".join(str(s["name"]).split())))) for s in data["sources"])

    socials = "".join(
        '<a href="%s" target="_blank" rel="noopener" style="background:#111317;border:1px solid #2b2f36;'
        'border-radius:20px;padding:7px 14px;color:#f4f1ea;font-size:.82em;font-weight:bold;'
        'text-decoration:none;">%s</a>' % (u, t) for u, t in SOCIAL_LINKS)

    head = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>%(title)s | %(brand)s</title>
<meta name="description" content="%(desc)s">
<link rel="stylesheet" href="../fonts/fonts.css">
<link rel="preload" href="../fonts/cairo-arabic.woff2" as="font" type="font/woff2" crossorigin>
<link rel="canonical" href="%(url)s">
<meta property="og:site_name" content="%(brand)s">
<meta property="og:locale" content="ar_AR">
<meta property="og:type" content="article">
<meta property="og:title" content="%(title)s">
<meta property="og:description" content="%(desc)s">
<meta property="og:url" content="%(url)s">
<meta property="og:image" content="%(image)s">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="%(title)s">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="%(title)s">
<meta name="twitter:description" content="%(desc)s">
<meta name="twitter:image" content="%(image)s">
<meta name="theme-color" content="#ff8a1f">
<style>
body{margin:0;background:#0b0d10;color:#f4f1ea;font-family:'Cairo','Cairo Fallback','Segoe UI',Tahoma,sans-serif;line-height:1.8}
main{max-width:760px;margin:0 auto;padding:20px 16px 48px}
a{color:#ff8a1f}
nav{padding:14px 16px;background:#111317;border-bottom:1px solid #2b2f36;text-align:center}
nav a{font-weight:bold;text-decoration:none;display:inline-block;padding:12px 6px;min-height:44px;box-sizing:border-box}
@media (max-width:520px){.art-tbl th,.art-tbl td{padding:4px 5px!important}.art-tbl th{font-size:.78em!important}.art-tbl td:first-child{white-space:nowrap}}
@media (max-width:640px){nav{padding:8px 12px}nav a{padding:8px 5px}.art-socials{flex-wrap:nowrap!important;justify-content:flex-start!important;overflow-x:auto;gap:6px!important;padding:8px 12px 0!important;scrollbar-width:none}.art-socials::-webkit-scrollbar{display:none}.art-socials a{padding:6px 10px!important;font-size:.76em!important;white-space:nowrap}main{padding:10px 16px 48px}}
</style>
<script type="application/ld+json">
%(ld)s
</script>
</head>
<body>
%(nav)s
<div class="art-socials" style="display:flex;flex-wrap:wrap;gap:8px;justify-content:center;padding:10px 16px 0;">%(socials)s</div>
<main>
<article>
<!-- edge:generated from articles-src/%(slug)s.json -->
    <h1 style="font-size:1.35em;margin-bottom:6px;">%(h1)s</h1>
    <p style="opacity:.7;font-size:.85em;margin-bottom:14px;">%(date)s · إيدج</p>
%(updated)s    <p style="margin-bottom:14px;line-height:1.9;">%(lead)s</p>
%(blocks)s
%(video)s<p style="opacity:.7;font-size:.8em;margin-top:10px;">المصادر: %(sources)s.</p>
    </article>
</main>
<script src="../share-bar.js" defer></script>
<script src="https://andrew101018.github.io/EDGE/analytics.js" defer></script>
</body>
</html>
"""
    return head % {
        "title": esc(title), "h1": score_run(esc(title)), "brand": BRAND, "desc": esc(description), "url": url,
        "image": esc(image), "ld": json.dumps(ld, ensure_ascii=False, indent=2),
        "nav": NAV.format(s=SITE), "socials": socials, "slug": slug,
        "date": esc(ar_date(published)), "updated": updated_line, "lead": score_run(esc(lead)),
        "blocks": render_blocks(data["blocks"]), "video": video, "sources": sources,
    }


def render_home_card(slug, data):
    return ('    <article data-edge-article="%s">\n'
            '    <h3 style="font-size:1.35em;margin-bottom:6px;">%s</h3>\n'
            '    <p style="margin:-2px 0 10px;font-size:.8em;"><a href="articles/%s.html" '
            'style="color:#ff8a1f;">رابط المقال الدائم ↗</a></p>\n'
            '    <p style="opacity:.7;font-size:.85em;margin-bottom:14px;">%s · إيدج</p>\n'
            '    <p style="margin-bottom:14px;line-height:1.9;">%s</p>\n'
            '    <p style="font-size:.85em;margin-top:10px;"><a href="articles/%s.html" '
            'style="color:#ff8a1f;">اقرأ المقال كامل ↗</a></p>\n'
            '    </article>'
            % (slug, esc(clean(data["title"], "title")), slug,
               esc(ar_date(str(data["date"]))), score_run(esc(clean(data["lead"], "lead"))), slug))


def update_index(built):
    if not os.path.exists(INDEX):
        WARNINGS.append("index.html not found — home list skipped")
        return
    with open(INDEX, encoding="utf-8") as f:
        page = f.read()
    if START not in page or END not in page:
        WARNINGS.append("index.html has no EDGE:ARTICLES markers — home list skipped")
        return
    ordered = sorted(built, key=lambda item: (str(item[1]["date"]), item[0]), reverse=True)
    cards = "\n".join(render_home_card(slug, data) for slug, data in ordered)
    head, rest = page.split(START, 1)
    _, tail = rest.split(END, 1)
    new_page = head + START + "\n" + cards + "\n    " + END + tail
    if new_page != page:
        with open(INDEX, "w", encoding="utf-8") as f:
            f.write(new_page)
        print("index.html: %d article cards" % len(ordered))


INDEX_PAGE = os.path.join(OUT_DIR, "index.html")
DATE_RE = re.compile(r">(\d{1,2})\s+([^\s<>]+)\s+(\d{4})\s*·\s*إيدج")
H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S)
TAGS_RE = re.compile(r"<[^>]+>")


def plain(fragment):
    """The words without the markup, for the places that cannot hold it: alt text, JSON-LD.

    The lead and the h1 of a built page carry the <bdi> runs that keep a score in order. The
    archive card can hold them because it is HTML, but an alt attribute and a JSON-LD field
    cannot, and on 30 December 2026 the card escaped them instead, so the articles index
    showed «&lt;bdi dir=&quot;ltr&quot; …&gt;11-3&lt;/bdi&gt;» to a reader.
    """
    return re.sub(r"\s+", " ", TAGS_RE.sub("", fragment)).strip()
LEAD_RE = re.compile(r'<p style="margin-bottom:14px;line-height:1\.9;">(.*?)</p>', re.S)


def article_meta(path):
    """Read title, date and lead straight from a built article page."""
    with open(path, encoding="utf-8") as f:
        page = f.read()
    h1 = H1_RE.search(page)
    date_m = DATE_RE.search(page)
    lead = LEAD_RE.search(page)
    if not h1 or not date_m:
        return None
    day, month, year = int(date_m.group(1)), date_m.group(2), int(date_m.group(3))
    if month not in MONTHS:
        return None
    iso = "%04d-%02d-%02d" % (year, MONTHS.index(month) + 1, day)
    return {
        "title": html.unescape(h1.group(1)).strip(),
        "date": iso,
        "lead": html.unescape(lead.group(1)).strip() if lead else "",
    }


def build_index_page():
    """articles/index.html — every article page in one list, newest first."""
    entries = []
    for path in glob.glob(os.path.join(OUT_DIR, "*.html")):
        slug = os.path.splitext(os.path.basename(path))[0]
        if slug == "index":
            continue
        with open(path, encoding="utf-8") as f:
            if 'http-equiv="refresh"' in f.read():
                continue
        meta = article_meta(path)
        if not meta:
            WARNINGS.append("articles/%s.html: could not read title/date for the archive" % slug)
            continue
        meta["slug"] = slug
        entries.append(meta)
    entries.sort(key=lambda e: (e["date"], e["slug"]), reverse=True)

    cards = []
    for entry in entries:
        og = "og-%s.jpg" % entry["slug"]
        thumb = ""
        if os.path.exists(os.path.join(OUT_DIR, og)):
            thumb = ('<img src="%s" alt="%s" loading="lazy" style="width:100%%;max-width:220px;'
                     'border-radius:10px;border:1px solid #2b2f36;display:block;margin-bottom:10px;">'
                     % (og, esc(plain(entry["title"]))))
        lead = entry["lead"][:170] + ("…" if len(entry["lead"]) > 170 else "")
        cards.append(
            '<article style="background:#111317;border:1px solid #2b2f36;border-radius:12px;'
            'padding:16px;margin-bottom:14px;">' + thumb
            + '<h2 style="font-size:1.1em;margin:0 0 6px;"><a href="%s.html" '
            'style="color:#f4f1ea;text-decoration:none;">%s</a></h2>'
            % (entry["slug"], entry["title"])
            + '<p style="opacity:.7;font-size:.8em;margin:0 0 8px;">%s · إيدج</p>'
            % esc(ar_date(entry["date"]))
            + '<p style="margin:0 0 10px;line-height:1.9;font-size:.92em;">%s</p>' % lead
            + '<p style="font-size:.85em;margin:0;"><a href="%s.html" style="color:#ff8a1f;">'
            'اقرأ المقال كامل ↗</a></p></article>' % entry["slug"])

    socials = "".join(
        '<a href="%s" target="_blank" rel="noopener" style="background:#111317;border:1px solid #2b2f36;'
        'border-radius:20px;padding:7px 14px;color:#f4f1ea;font-size:.82em;font-weight:bold;'
        'text-decoration:none;">%s</a>' % (u, t) for u, t in SOCIAL_LINKS)

    title = "كل مقالات الكورة"
    description = "كل مقالات Edge Football في صفحة واحدة: تحليلات ونتائج وأدلة، مرتبة من الأحدث."
    url = "%s/articles/" % SITE
    ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": title,
        "url": url,
        "inLanguage": "ar",
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(entries),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1,
                 "url": "%s/articles/%s.html" % (SITE, e["slug"]), "name": plain(e["title"])}
                for i, e in enumerate(entries)
            ],
        },
    }
    ldjson = json.dumps(ld, ensure_ascii=False)
    page = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>%(title)s | Edge Football</title>
<meta name="description" content="%(desc)s">
<link rel="stylesheet" href="../fonts/fonts.css">
<link rel="preload" href="../fonts/cairo-arabic.woff2" as="font" type="font/woff2" crossorigin>
<link rel="canonical" href="%(url)s">
<meta property="og:site_name" content="Edge Football">
<meta property="og:locale" content="ar_AR">
<meta property="og:type" content="website">
<meta property="og:title" content="%(title)s">
<meta property="og:description" content="%(desc)s">
<meta property="og:url" content="%(url)s">
<meta property="og:image" content="%(logo)s">
<meta name="theme-color" content="#ff8a1f">
<style>
body{margin:0;background:#0b0d10;color:#f4f1ea;font-family:'Cairo','Cairo Fallback','Segoe UI',Tahoma,sans-serif;line-height:1.8}
main{max-width:760px;margin:0 auto;padding:20px 16px 48px}
a{color:#ff8a1f}
nav{padding:14px 16px;background:#111317;border-bottom:1px solid #2b2f36;text-align:center}
nav a{font-weight:bold;text-decoration:none;display:inline-block;padding:12px 6px;min-height:44px;box-sizing:border-box}
h1{font-size:1.5em;margin:0 0 4px;}
@media (max-width:640px){nav{padding:8px 12px}nav a{padding:8px 5px}.art-socials{flex-wrap:nowrap!important;justify-content:flex-start!important;overflow-x:auto;gap:6px!important;padding:8px 12px 0!important;scrollbar-width:none}.art-socials::-webkit-scrollbar{display:none}.art-socials a{padding:6px 10px!important;font-size:.76em!important;white-space:nowrap}main{padding:10px 16px 48px}}
</style>
</head>
<body>
<nav><a href="%(site)s/">Edge Football ⚽ الصفحة الرئيسية</a> · <a href="%(site)s/store/">🛒 Edge Store</a> · <a href="%(site)s/links.html">🔗 كل قنواتنا</a></nav>
<div class="art-socials" style="display:flex;flex-wrap:wrap;gap:8px;justify-content:center;padding:10px 16px 0;">%(socials)s</div>
<main>
<h1>كل مقالات إيدج</h1>
<p style="opacity:.7;font-size:.85em;margin:0 0 12px;">%(count)s مقال، مرتبين من الأحدث.</p>
<input id="q" type="search" placeholder="🔍 ابحث في المقالات: الأهلي، سيتي، دوري الأبطال..." aria-label="ابحث في المقالات" autocomplete="off" style="width:100%%;box-sizing:border-box;min-height:48px;background:#111317;color:#f4f1ea;border:1px solid #2b2f36;border-radius:12px;padding:10px 14px;font:inherit;margin:0 0 16px;">
<p id="none" hidden style="opacity:.75;text-align:center;margin:24px 0;">مفيش مقال بالاسم ده. جرّب كلمة تانية.</p>
<div id="list">
%(cards)s
</div>
</main>
<script>
(function(){
  var q=document.getElementById('q'),none=document.getElementById('none'),cards=[].slice.call(document.querySelectorAll('#list article'));
  function norm(t){return (t||'').toLowerCase().replace(/[\u064B-\u0652\u0640]/g,'').replace(/[\u0623\u0625\u0622]/g,'\u0627').replace(/\u0649/g,'\u064A').replace(/\u0629/g,'\u0647');}
  var idx=cards.map(function(c){return norm(c.textContent+' '+(c.querySelector('img')?c.querySelector('img').alt:''));});
  q.addEventListener('input',function(){
    var v=norm(q.value).trim(),shown=0;
    cards.forEach(function(c,i){var ok=!v||idx[i].indexOf(v)>-1;c.style.display=ok?'':'none';if(ok)shown++;});
    none.hidden=shown>0;
  });
})();
</script>
<script src="../share-bar.js" defer></script>
<script src="https://andrew101018.github.io/EDGE/analytics.js" defer></script>
</body>
</html>
""" % {"title": title, "desc": description, "url": url, "logo": LOGO, "site": SITE,
       "socials": socials, "count": len(entries), "cards": "\n".join(cards)}
    page = page.replace(
        '<meta name="theme-color" content="#ff8a1f">',
        '<meta name="theme-color" content="#ff8a1f">\n<script type="application/ld+json">'
        + ldjson + '</script>', 1)
    old = ""
    if os.path.exists(INDEX_PAGE):
        with open(INDEX_PAGE, encoding="utf-8") as f:
            old = f.read()
    if old != page:
        with open(INDEX_PAGE, "w", encoding="utf-8") as f:
            f.write(page)
        print("wrote articles/index.html (%d articles)" % len(entries))
    else:
        print("unchanged articles/index.html")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    built = []
    redirects = []
    for path in sorted(glob.glob(os.path.join(SRC_DIR, "*.json"))):
        slug = os.path.splitext(os.path.basename(path))[0]
        name = os.path.basename(path)
        if not SLUG_RE.match(slug):
            PROBLEMS.append("%s: slug must be lowercase a-z, 0-9 and dashes" % name)
            continue
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as exc:
            PROBLEMS.append("%s: invalid JSON (%s)" % (name, exc))
            continue
        if not isinstance(data, dict):
            PROBLEMS.append("%s: top level must be an object" % name)
            continue
        target = str(data.get("redirect") or "").strip()
        if target:
            if not REDIRECT_TARGET.match(target):
                PROBLEMS.append("%s: redirect must be the slug of the page it points at, got %r" % (name, target))
                continue
            if target == slug:
                PROBLEMS.append("%s: redirect points at itself" % name)
                continue
            redirects.append((slug, target))
            continue
        valid = validate(slug, data)
        if valid:
            built.append((slug, valid))

    if PROBLEMS:
        print("ERRORS:")
        for problem in PROBLEMS:
            print("  -", problem)
        print("\nNothing written. Fix the files above and run again.")
        return 1

    # An article dated after today is held, not published: no page, no card on the home page,
    # no entry in /articles/, no feed item and no sitemap URL. It is not an error and it is not
    # dropped -- the next build on or after its date publishes it, and the daily schedule in
    # .github/workflows/articles-build.yml is what wakes the build when nothing else changes.
    today = today_cairo()
    held = []
    publishable = []
    for slug, data in built:
        when = str(data["date"])
        if when > today:
            held.append((slug, when))
            continue
        publishable.append((slug, data))
    for slug, when in held:
        print("held articles/%s.html: dated %s, today is %s" % (slug, when, today))
    built = publishable

    for slug, data in built:
        out = os.path.join(OUT_DIR, slug + ".html")
        text = render_page(slug, data)
        old = ""
        if os.path.exists(out):
            with open(out, encoding="utf-8") as f:
                old = f.read()
        if old != text:
            with open(out, "w", encoding="utf-8") as f:
                f.write(text)
            print("wrote articles/%s.html" % slug)
        else:
            print("unchanged articles/%s.html" % slug)

    for slug, target in redirects:
        out = os.path.join(OUT_DIR, slug + ".html")
        text = render_redirect(slug, target)
        old = ""
        if os.path.exists(out):
            with open(out, encoding="utf-8") as f:
                old = f.read()
        if old != text:
            with open(out, "w", encoding="utf-8") as f:
                f.write(text)
            print("wrote articles/%s.html (redirect to %s)" % (slug, target))
        else:
            print("unchanged articles/%s.html (redirect to %s)" % (slug, target))

    keep = set(slug for slug, _ in built) | set(slug for slug, _ in redirects)
    for path in glob.glob(os.path.join(OUT_DIR, "*.html")):
        with open(path, encoding="utf-8") as f:
            match = MARKER_RE.search(f.read())
        if not match or match.group(1) in keep:
            continue
        slug = match.group(1)
        os.remove(path)
        og = os.path.join(OUT_DIR, "og-%s.jpg" % slug)
        if os.path.exists(og):
            os.remove(og)
        if slug in dict(held):
            print("removed articles/%s.html (dated %s, later than today %s)"
                  % (slug, dict(held)[slug], today))
        else:
            print("removed articles/%s.html (no articles-src/%s.json)" % (slug, slug))

    update_index(built)
    build_index_page()

    for warning in WARNINGS:
        print("WARN:", warning)
    print("%d article(s) built from articles-src/, %d held for a later date" % (len(built), len(held)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
