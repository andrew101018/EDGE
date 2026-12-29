#!/usr/bin/env python3
"""Rebuild sitemap.xml from the pages actually in the repo (idea #5).

Scans articles/, teams/, players/, videos/, fpl/ plus the homepage, so new pages are
picked up automatically when they land on main. lastmod comes from each
file's last git commit date (truthful modification date), never the run
date. Run from the repo root:

    python3 scripts/build_sitemap.py           # write sitemap.xml
    python3 scripts/build_sitemap.py --check   # verify the file on disk, write nothing

Either way the run fails (exit 1) when an indexable page under articles/ or videos/ is
not in the sitemap, or when the sitemap lists a page in those folders that no longer
exists. The gate is the point: on 29 December the builder was correct and the workflow
that runs it was not, so five video pages sat in the repo and not in the sitemap for a
whole day and nothing complained.
"""
import glob
import os
import re
import subprocess
import sys

SITE = "https://andrew101018.github.io/EDGE"

# Folders whose pages must every one appear in the sitemap. A page here that the
# sitemap does not list is a fault, and so is a listed page that is gone.
COVERED_DIRS = ("articles", "videos")


def lastmod(path):
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", path],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return out or None
    except subprocess.CalledProcessError:
        return None


def noindex(path):
    """A page that tells crawlers not to index it does not belong in the sitemap."""
    try:
        with open(path, encoding="utf-8") as f:
            head = f.read(4096)
    except OSError:
        return False
    return re.search(r'name=["\']robots["\'][^>]*noindex', head) is not None


def listed_path(entry):
    m = re.search(r"<loc>" + re.escape(SITE) + r"/([^<]+)</loc>", entry)
    return m.group(1) if m else None


def keep_indexable(entries):
    """Drop any entry whose page says noindex, wherever the page lives.

    Covers root pages, generated article and video pages, and the redirect stubs the video
    builder writes. A directory URL such as /videos/ maps to a path that is not a file, so it
    is kept.
    """
    return [e for e in entries if not noindex(listed_path(e) or "")]


def url(loc, priority, mod=None, changefreq=None):
    lines = ["  <url>", f"    <loc>{loc}</loc>"]
    if mod:
        lines.append(f"    <lastmod>{mod}</lastmod>")
    if changefreq:
        lines.append(f"    <changefreq>{changefreq}</changefreq>")
    lines.append(f"    <priority>{priority}</priority>")
    lines.append("  </url>")
    return "\n".join(lines)


def page_url(path):
    """The URL a file is served at: a folder's index.html is the folder's own URL."""
    folder, base = os.path.split(path)
    if base == "index.html":
        return f"{SITE}/{folder}/" if folder else SITE + "/"
    return f"{SITE}/{path}"


def expected_pages():
    """Every indexable page under COVERED_DIRS, as the URL it is served at."""
    want = set()
    for folder in COVERED_DIRS:
        for path in glob.glob(f"{folder}/**/*.html", recursive=True):
            if noindex(path):
                continue
            want.add(page_url(path))
    return want


def listed_locs(text):
    return set(re.findall(r"<loc>([^<]+)</loc>", text))


def coverage_report(text):
    """Pages that must be listed and are not, and listed pages that are gone."""
    want = expected_pages()
    have = listed_locs(text)
    missing = sorted(want - have)
    extra = sorted(
        loc for loc in have
        if any(loc.startswith(f"{SITE}/{folder}/") for folder in COVERED_DIRS) and loc not in want
    )
    return missing, extra


def fail_if_incomplete(text, where):
    missing, extra = coverage_report(text)
    if not missing and not extra:
        print(f"coverage ok: every indexable page in {' and '.join(COVERED_DIRS)} is listed")
        return 0
    for loc in missing:
        print(f"MISSING from sitemap ({where}): {loc}", file=sys.stderr)
    for loc in extra:
        print(f"LISTED but no page on disk ({where}): {loc}", file=sys.stderr)
    print(
        f"sitemap incomplete: {len(missing)} missing, {len(extra)} stale", file=sys.stderr
    )
    return 1


def build():
    entries = [url(SITE + "/", "1.0", changefreq="hourly")]

    # Other standalone root pages (faq.html, ...) - index.html is the homepage above.
    for path in sorted(glob.glob("*.html")):
        if path == "index.html" or noindex(path):
            continue
        entries.append(url(f"{SITE}/{path}", "0.6", lastmod(path)))

    if os.path.exists("articles/index.html"):
        entries.append(url(SITE + "/articles/", "0.6", lastmod("articles/index.html")))
    for path in sorted(glob.glob("articles/**/*.html", recursive=True)):
        if path == "articles/index.html" or noindex(path):
            continue
        entries.append(url(page_url(path), "0.6", lastmod(path)))

    if os.path.exists("teams/index.html"):
        entries.append(url(SITE + "/teams/", "0.7", lastmod("teams/index.html")))
    for path in sorted(glob.glob("teams/*.html")):
        if path.endswith("index.html"):
            continue
        entries.append(url(f"{SITE}/{path}", "0.7", lastmod(path)))

    if os.path.exists("videos/index.html"):
        entries.append(url(SITE + "/videos/", "0.6", lastmod("videos/index.html")))
    for path in sorted(glob.glob("videos/**/*.html", recursive=True)):
        if path == "videos/index.html" or noindex(path):
            continue
        entries.append(url(page_url(path), "0.5", lastmod(path)))

    if os.path.exists("fpl/index.html"):
        entries.append(url(SITE + "/fpl/", "0.6", lastmod("fpl/index.html")))
    for path in sorted(glob.glob("fpl/*.html")):
        if path.endswith("index.html"):
            continue
        entries.append(url(f"{SITE}/{path}", "0.5", lastmod(path)))

    if os.path.exists("store/index.html"):
        entries.append(url(SITE + "/store/", "0.9", lastmod("store/index.html")))
    for path in sorted(glob.glob("store/*.html")):
        if path.endswith("index.html") or os.path.basename(path).startswith("_"):
            continue
        entries.append(url(f"{SITE}/{path}", "0.6", lastmod(path)))

    for path in sorted(glob.glob("store/p/*.html")):
        entries.append(url(f"{SITE}/{path}", "0.7", lastmod(path)))

    if os.path.exists("players/index.html"):
        entries.append(url(SITE + "/players/", "0.8", lastmod("players/index.html")))
    for path in sorted(glob.glob("players/*.html")):
        if path.endswith("index.html"):
            continue
        entries.append(url(f"{SITE}/{path}", "0.6", lastmod(path)))

    entries = keep_indexable(entries)

    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "\n".join(entries) + "\n</urlset>\n")
    return sitemap, len(entries)


def main(argv):
    if "--check" in argv:
        try:
            with open("sitemap.xml", encoding="utf-8") as f:
                text = f.read()
        except OSError as exc:
            print(f"cannot read sitemap.xml: {exc}", file=sys.stderr)
            return 1
        print(f"checking sitemap.xml ({len(listed_locs(text))} URLs)")
        return fail_if_incomplete(text, "sitemap.xml on disk")

    sitemap, count = build()
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(sitemap)
    print(f"wrote sitemap.xml with {count} URLs")
    with open("sitemap.xml", encoding="utf-8") as f:
        return fail_if_incomplete(f.read(), "sitemap.xml just written")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
