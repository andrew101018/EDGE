#!/usr/bin/env python3
"""Tests for scripts/match_near.py: the reason it prints, and the feed-age floor that paces the chain.

The case that matters is the one that happened: a chain that kept re-arming after the last fixture
had finished. These tests pin both halves of the fix - the line has to say WHICH fixture decided it,
and a feed that was refreshed seconds ago must not re-arm the chain.

    python3 scripts/tests/test_match_near.py
"""
import datetime
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import match_near  # noqa: E402


def iso(delta_minutes):
    when = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=delta_minutes)
    return when.isoformat()


def site_data(items):
    return {"matches": [{"title": "Premier League", "items": items}]}


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="near-")

    def write(self, name, payload):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f)
        return path

    def run_near(self, data, *extra):
        path = self.write("data.json", data)
        return match_near.main([path] + list(extra))

    def capture(self, data, *extra):
        out = io.StringIO()
        real = sys.stdout
        sys.stdout = out
        try:
            self.run_near(data, *extra)
        finally:
            sys.stdout = real
        return out.getvalue().strip()


class Reason(Base):
    def test_a_match_in_progress_names_itself(self):
        line = self.capture(site_data([{"state": "in", "home": "Leeds", "away": "Everton",
                                        "date": iso(-30)}]))
        self.assertTrue(line.startswith("yes"), line)
        self.assertIn("Leeds v Everton", line)
        self.assertIn("state=in", line)

    def test_a_kickoff_soon_names_the_fixture_and_the_wait(self):
        line = self.capture(site_data([{"state": "pre", "home": "Arsenal", "away": "Ipswich",
                                        "date": iso(37)}]))
        self.assertTrue(line.startswith("yes"), line)
        self.assertIn("Arsenal v Ipswich", line)
        self.assertIn("kickoff in 3", line)

    def test_three_hours_out_is_not_near(self):
        line = self.capture(site_data([{"state": "pre", "home": "Arsenal", "away": "Ipswich",
                                        "date": iso(180)}]))
        self.assertEqual(line, "no nothing within two hours")

    def test_a_kickoff_in_the_past_is_not_near(self):
        # The exact shape of the stuck case: state pre, kickoff long gone.
        line = self.capture(site_data([{"state": "pre", "home": "Leeds", "away": "Everton",
                                        "date": iso(-240)}]))
        self.assertTrue(line.startswith("no"), line)

    def test_an_offset_date_is_read_as_an_instant(self):
        when = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2))) + datetime.timedelta(minutes=30)
        line = self.capture(site_data([{"state": "pre", "home": "Cagliari", "away": "Genoa",
                                        "date": when.isoformat()}]))
        self.assertTrue(line.startswith("yes"), line)

    def test_an_unreadable_file_says_no_and_does_not_crash(self):
        path = os.path.join(self.dir, "broken.json")
        open(path, "w").write("{not json")
        out = io.StringIO()
        real = sys.stdout
        sys.stdout = out
        try:
            code = match_near.main([path])
        finally:
            sys.stdout = real
        self.assertEqual(code, 0)
        self.assertTrue(out.getvalue().strip().startswith("no"), out.getvalue())


class FeedFloor(Base):
    def feeds(self, generated_minutes_ago):
        when = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=generated_minutes_ago)
        return self.write("pl.json", {"generated_at": when.strftime("%Y-%m-%dT%H:%M:%SZ")})

    def test_a_feed_refreshed_seconds_ago_does_not_re_arm(self):
        data = site_data([{"state": "in", "home": "Leeds", "away": "Everton", "date": iso(-10)}])
        line = self.capture(data, "--feeds", self.feeds(0.7), "--min-feed-age", "210")
        self.assertTrue(line.startswith("no"), line)
        self.assertIn("fresh feed", line)

    def test_a_feed_older_than_the_floor_lets_the_chain_re_arm(self):
        data = site_data([{"state": "in", "home": "Leeds", "away": "Everton", "date": iso(-10)}])
        line = self.capture(data, "--feeds", self.feeds(5), "--min-feed-age", "210")
        self.assertTrue(line.startswith("yes"), line)
        self.assertIn("Leeds v Everton", line)
        self.assertIn("feed 30", line)

    def test_the_freshest_of_several_feeds_decides(self):
        data = site_data([{"state": "in", "home": "Leeds", "away": "Everton", "date": iso(-10)}])
        line = self.capture(data, "--feeds", self.feeds(30), self.feeds(1), "--min-feed-age", "210")
        self.assertTrue(line.startswith("no"), line)

    def test_an_unreadable_feed_does_not_silence_a_real_match(self):
        data = site_data([{"state": "in", "home": "Leeds", "away": "Everton", "date": iso(-10)}])
        broken = os.path.join(self.dir, "broken-feed.json")
        open(broken, "w").write("nope")
        line = self.capture(data, "--feeds", broken, "--min-feed-age", "210")
        self.assertTrue(line.startswith("yes"), line)

    def test_unreadable_feeds_keep_the_chain_alive_at_first(self):
        data = site_data([{"state": "in", "home": "Leeds", "away": "Everton", "date": iso(-10)}])
        broken = os.path.join(self.dir, "broken-feed.json")
        open(broken, "w").write("nope")
        line = self.capture(data, "--feeds", broken, "--min-feed-age", "210", "--missing-count", "2")
        self.assertTrue(line.startswith("yes"), line)
        self.assertIn("run 2 of 5", line)

    def test_five_unreadable_runs_in_a_row_stop_the_chain(self):
        data = site_data([{"state": "in", "home": "Leeds", "away": "Everton", "date": iso(-10)}])
        broken = os.path.join(self.dir, "broken-feed.json")
        open(broken, "w").write("nope")
        line = self.capture(data, "--feeds", broken, "--min-feed-age", "210", "--missing-count", "5")
        self.assertEqual(line, "no feeds unreadable for 5 consecutive runs, chain stopped re-arming")

    def test_without_the_floor_the_old_behaviour_is_kept(self):
        data = site_data([{"state": "in", "home": "Leeds", "away": "Everton", "date": iso(-10)}])
        line = self.capture(data, "--feeds", self.feeds(0))
        self.assertTrue(line.startswith("yes"), line)


if __name__ == "__main__":
    unittest.main(verbosity=2)
