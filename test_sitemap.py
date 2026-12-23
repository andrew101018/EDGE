# -*- coding: utf-8 -*-
"""Checks for the sitemap generator.

A page that tells crawlers not to index it must never be advertised in sitemap.xml, wherever
it lives. Run from the repo root: python3 test_sitemap.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts"))
import build_sitemap as bs


def entry(path):
    return bs.url(bs.SITE + "/" + path, "0.6")


def main():
    d = tempfile.mkdtemp()
    for name, body in (
        ("offline.html", '<meta name="robots" content="noindex">'),
        ("robots2.html", "<meta name='robots' content='noindex, nofollow'>"),
        ("faq.html", "<title>faq</title>"),
    ):
        with open(os.path.join(d, name), "w", encoding="utf-8") as f:
            f.write(body + "\n")

    cwd = os.getcwd()
    os.chdir(d)
    try:
        assert bs.noindex("offline.html") is True, "a noindex page was not detected"
        assert bs.noindex("robots2.html") is True, "single-quoted noindex was not detected"
        assert bs.noindex("faq.html") is False, "a normal page was wrongly treated as noindex"
        assert bs.noindex("missing.html") is False, "a missing file must not raise"

        kept = bs.keep_indexable([entry("offline.html"), entry("faq.html"), entry("videos/")])
        kept_paths = [bs.listed_path(e) for e in kept]
        assert "offline.html" not in kept_paths, "a noindex page survived the filter"
        assert "faq.html" in kept_paths, "an indexable page was dropped"
        assert "videos/" in kept_paths, "a directory URL must survive the filter"
    finally:
        os.chdir(cwd)

    print("ok: noindex detected in both quoting styles; the filter drops noindex pages and keeps the rest")


if __name__ == "__main__":
    main()
