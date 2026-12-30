#!/usr/bin/env python3
"""Tests for the bidi number check.

The check exists because the same bug reached a reader three times: a cover that reversed word
order, libass drawing left-to-right, and a builder that wrapped scores but not seasons. The rule
is about the built page, so the test builds tiny pages rather than calling the regexes directly.

    python3 scripts/test_check_bidi_numbers.py
"""
import io
import contextlib
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_bidi_numbers as cb  # noqa: E402

WRAP = '<bdi dir="ltr" style="white-space:nowrap">%s</bdi>'


def page(body, head=""):
    return ("<!doctype html><html lang='ar' dir='rtl'><head><title>عنوان</title>%s</head>"
            "<body>%s</body></html>" % (head, body))


class BidiNumbersTest(unittest.TestCase):
    def hits(self, html):
        return [(name, value) for name, value, _ in cb.findings(html)]

    def test_a_wrapped_score_passes(self):
        self.assertEqual(self.hits(page("إيطاليا %s مش غلطة." % (WRAP % "11-3"))), [])

    def test_an_unwrapped_season_fails(self):
        self.assertIn(("season", "1995-96"), self.hits(page("غاب عن أوروبا من 1995-96 لأول مرة.")))

    def test_an_unwrapped_score_fails(self):
        self.assertIn(("score", "2-1"), self.hits(page("كسبوا 2-1 في الوقت بدل الضايع.")))

    def test_a_date_range_with_an_en_dash_fails(self):
        self.assertIn(("score", "10\u201316"), self.hits(page("من 10\u201316 فبراير 1957.")))

    def test_an_unwrapped_clock_fails(self):
        self.assertIn(("ratio", "21:30"), self.hits(page("الماتش الساعة 21:30 بالليل.")))

    def test_a_colon_with_a_space_is_prose_not_a_ratio(self):
        self.assertEqual(self.hits(page("أرسنال 2003/04: 38 ماتش من غير خسارة.")), [])

    def test_a_full_date_is_not_read_as_a_season(self):
        self.assertIn(("date", "2026-12-23"), self.hits(page("اتلعب في 2026-12-23 على ملعبه.")))

    def test_a_latin_sentence_is_not_checked(self):
        self.assertEqual(self.hits(page("Sources: UEFA 2004-05 to 2010-11, full results.")), [])

    def test_dir_ltr_on_a_cell_counts_as_wrapped(self):
        body = ('<span dir="ltr" style="text-align:center;">0-1</span>'
                "<span>شاختار</span>")
        self.assertEqual(self.hits(page("النتيجة " + body)), [])

    def test_script_and_style_are_not_read_as_prose(self):
        body = "<style>.x{width:2026-12-23}</style><script>var d='2011-2012';</script>"
        self.assertEqual(self.hits(page("نص عادي " + body)), [])

    def test_an_attribute_is_not_read_as_prose(self):
        # a description attribute holds the same shapes as prose and none of them is read out
        # loud by a browser, so none of them is a finding here
        head = ('<meta name="description" content="مصر 1934 خسرت 4-2 من المجر في 27 مايو">'
                '<meta property="og:title" content="1995-96: الموسم اللي فات">')
        self.assertEqual(self.hits(page("نص عادي", head)), [])

    def test_exit_code_is_one_when_a_page_fails(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "p.html")
            open(path, "w", encoding="utf-8").write(page("كسبوا 2-1."))
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = cb.main([path])
            self.assertEqual(code, 1)
            self.assertIn("score", err.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
