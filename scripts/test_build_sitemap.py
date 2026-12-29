#!/usr/bin/env python3
"""Tests for the sitemap coverage gate in build_sitemap.py.

The gate exists because the builder was right and the workflow that runs it was not:
on 29 December five video pages sat in the repo and not in sitemap.xml for a day and
nothing complained. So the thing under test is not "does the builder list pages" but
"does a page missing from the file make the run fail".

    python3 scripts/test_build_sitemap.py
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_sitemap as bs  # noqa: E402


INDEXABLE = '<!doctype html><html><head><title>t</title></head><body>x</body></html>'
NOINDEX = ('<!doctype html><html><head><meta name="robots" content="noindex">'
           '<title>t</title></head><body>x</body></html>')


class SitemapGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.getcwd()
        os.chdir(self.tmp.name)
        for folder in ("articles", "videos"):
            os.makedirs(folder)
        self.write("articles/index.html", INDEXABLE)
        self.write("articles/a.html", INDEXABLE)
        self.write("videos/index.html", INDEXABLE)
        self.write("videos/x.html", INDEXABLE)
        self.write("videos/hidden.html", NOINDEX)

    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()

    def write(self, path, text):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run_main(self, argv=()):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = bs.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def sitemap(self):
        with open("sitemap.xml", encoding="utf-8") as f:
            return f.read()

    def test_build_lists_every_page_and_folds_index_into_its_folder(self):
        code, out, err = self.run_main()
        self.assertEqual(code, 0, err)
        text = self.sitemap()
        self.assertIn("<loc>https://andrew101018.github.io/EDGE/articles/</loc>", text)
        self.assertIn("<loc>https://andrew101018.github.io/EDGE/articles/a.html</loc>", text)
        self.assertIn("<loc>https://andrew101018.github.io/EDGE/videos/</loc>", text)
        self.assertIn("<loc>https://andrew101018.github.io/EDGE/videos/x.html</loc>", text)
        self.assertNotIn("articles/index.html", text)

    def test_a_noindex_page_is_not_required_and_not_listed(self):
        self.run_main()
        text = self.sitemap()
        self.assertNotIn("videos/hidden.html", text)
        code, _, err = self.run_main(["--check"])
        self.assertEqual(code, 0, err)

    def test_a_page_missing_from_the_file_fails_the_check(self):
        self.run_main()
        text = self.sitemap().replace(
            '  <url>\n    <loc>https://andrew101018.github.io/EDGE/videos/x.html</loc>'
            '\n    <lastmod>', '  <url>\n    <loc>https://andrew101018.github.io/EDGE/videos/x.html</loc>'
            '\n    <lastmod>', 1)
        text = "\n".join(line for line in text.splitlines() if "videos/x.html" not in line)
        self.write("sitemap.xml", text)
        code, out, err = self.run_main(["--check"])
        self.assertEqual(code, 1, "a missing page has to fail the run")
        self.assertIn("videos/x.html", err)

    def test_a_listed_page_with_no_file_fails_the_check(self):
        self.run_main()
        text = self.sitemap().replace(
            "</urlset>",
            "  <url>\n    <loc>https://andrew101018.github.io/EDGE/videos/gone.html</loc>\n"
            "    <priority>0.5</priority>\n  </url>\n</urlset>")
        self.write("sitemap.xml", text)
        code, _, err = self.run_main(["--check"])
        self.assertEqual(code, 1)
        self.assertIn("videos/gone.html", err)

    def test_a_page_in_a_nested_folder_is_required(self):
        os.makedirs("videos/shorts")
        self.write("videos/shorts/y.html", INDEXABLE)
        code, out, err = self.run_main()
        self.assertEqual(code, 0, err)
        self.assertIn("videos/shorts/y.html", self.sitemap())
        os.remove("videos/shorts/y.html")
        code, _, err = self.run_main(["--check"])
        self.assertEqual(code, 1, "a nested page that vanished has to fail the check")

    def test_check_without_a_sitemap_fails_instead_of_passing(self):
        code, _, err = self.run_main(["--check"])
        self.assertEqual(code, 1)
        self.assertIn("cannot read sitemap.xml", err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
