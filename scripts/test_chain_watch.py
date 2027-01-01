#!/usr/bin/env python3
"""Tests for the chain guard.

The guard answers one question, and a wrong answer is expensive in both directions: too eager and
it dispatches over a healthy chain, too quiet and a dead chain reaches a kickoff. So each case
below pins one side of the line.

    python3 scripts/test_chain_watch.py
"""
import datetime
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chain_watch as cg  # noqa: E402

NOW = datetime.datetime(2027, 1, 1, 17, 0, tzinfo=datetime.timezone.utc)


def pl_feed(stamp, kickoff):
    return {"generated_at": stamp, "matches": [{"kickoff": kickoff, "home": "A", "away": "B"}]}


def leagues_feed(stamp, entries):
    return {"generated_at": stamp, "leagues": entries}


class ChainGuardTest(unittest.TestCase):
    def test_a_healthy_chain_is_left_alone(self):
        go, age, near = cg.decide(pl_feed("2027-01-01T16:40:00Z", "2027-01-01T20:00:00Z"),
                                  "pl-tsdb", NOW)
        self.assertFalse(go)
        self.assertEqual(int(age.total_seconds() // 60), 20)

    def test_an_old_feed_with_a_near_kickoff_is_dispatched(self):
        go, age, near = cg.decide(pl_feed("2027-01-01T14:40:00Z", "2027-01-01T20:00:00Z"),
                                  "pl-tsdb", NOW)
        self.assertTrue(go)
        self.assertEqual(int(age.total_seconds() // 60), 140)
        self.assertEqual(near.strftime("%H:%M"), "20:00")

    def test_an_old_feed_with_no_match_close_is_left_alone(self):
        go, _, near = cg.decide(pl_feed("2027-01-01T10:00:00Z", "2027-01-03T15:00:00Z"),
                                "pl-tsdb", NOW)
        self.assertFalse(go)
        self.assertIsNone(near)

    def test_a_match_beyond_three_hours_does_not_count(self):
        go, _, _ = cg.decide(pl_feed("2027-01-01T14:40:00Z", "2027-01-01T20:05:00Z"),
                             "pl-tsdb", NOW)
        self.assertFalse(go)

    def test_a_match_already_started_still_counts_as_near(self):
        go, _, near = cg.decide(pl_feed("2027-01-01T14:40:00Z", "2027-01-01T16:50:00Z"),
                                "pl-tsdb", NOW)
        self.assertTrue(go)
        self.assertEqual(near.strftime("%H:%M"), "16:50")

    def test_seriea_reads_only_its_own_entry(self):
        feed = leagues_feed("2027-01-01T10:00:00Z", [
            {"key": "seriea", "updated_at": "2027-01-01T16:55:00Z",
             "matches": [{"kickoff": "2027-01-01T19:00:00Z"}]},
            {"key": "egy", "updated_at": "2027-01-01T10:00:00Z",
             "matches": [{"kickoff": "2027-01-01T19:00:00Z"}]},
        ])
        go, age, _ = cg.decide(feed, "seriea-tsdb", NOW)
        self.assertFalse(go, "seriea wrote five minutes ago, nothing to do")
        self.assertEqual(int(age.total_seconds() // 60), 5)

    def test_leagues_ignores_the_seriea_entry(self):
        feed = leagues_feed("2027-01-01T16:55:00Z", [
            {"key": "seriea", "updated_at": "2027-01-01T16:55:00Z",
             "matches": [{"kickoff": "2027-01-01T19:00:00Z"}]},
            {"key": "egy", "updated_at": "2027-01-01T14:00:00Z",
             "matches": [{"kickoff": "2027-01-01T19:30:00Z"}]},
        ])
        go, age, _ = cg.decide(feed, "leagues-tsdb", NOW)
        self.assertTrue(go)
        self.assertEqual(int(age.total_seconds() // 60), 180)

    def test_a_fresh_feed_with_a_failed_last_run_is_dispatched(self):
        go, age, _ = cg.decide(pl_feed("2027-01-01T16:55:00Z", "2027-01-01T20:00:00Z"),
                               "pl-tsdb", NOW, last_conclusion="failure")
        self.assertTrue(go, "the stamp is five minutes old but the run that wrote it died")
        self.assertEqual(int(age.total_seconds() // 60), 5)

    def test_a_fresh_feed_with_a_cancelled_last_run_is_dispatched(self):
        go, _, _ = cg.decide(pl_feed("2027-01-01T16:55:00Z", "2027-01-01T20:00:00Z"),
                             "pl-tsdb", NOW, last_conclusion="cancelled")
        self.assertTrue(go)

    def test_a_failed_last_run_with_no_match_close_is_left_alone(self):
        go, _, _ = cg.decide(pl_feed("2027-01-01T16:55:00Z", "2027-01-03T15:00:00Z"),
                             "pl-tsdb", NOW, last_conclusion="failure")
        self.assertFalse(go)

    def test_a_successful_last_run_and_a_fresh_feed_is_left_alone(self):
        go, _, _ = cg.decide(pl_feed("2027-01-01T16:55:00Z", "2027-01-01T20:00:00Z"),
                             "pl-tsdb", NOW, last_conclusion="success")
        self.assertFalse(go)

    def test_a_missing_timestamp_is_not_a_dispatch(self):
        go, age, _ = cg.decide({"matches": []}, "pl-tsdb", NOW)
        self.assertIsNone(go)
        self.assertIsNone(age)

    def test_the_cli_exits_ten_when_it_would_dispatch(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "pl.json")
            json.dump(pl_feed("2027-01-01T14:40:00Z", "2027-01-01T20:00:00Z"),
                      open(path, "w", encoding="utf-8"))
            code = cg.main(["--feed", path, "--chain", "pl-tsdb",
                            "--workflow", "pl-tsdb.yml", "--now", "2027-01-01T17:00:00Z"])
            self.assertEqual(code, 10)

    def test_the_cli_exits_zero_on_a_healthy_chain(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "pl.json")
            json.dump(pl_feed("2027-01-01T16:40:00Z", "2027-01-01T20:00:00Z"),
                      open(path, "w", encoding="utf-8"))
            code = cg.main(["--feed", path, "--chain", "pl-tsdb",
                            "--workflow", "pl-tsdb.yml", "--now", "2027-01-01T17:00:00Z"])
            self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
