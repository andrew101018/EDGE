#!/usr/bin/env python3
"""Tests for scripts/chain_watch.py: an old feed never dispatches over a run that is already queued.

The case that happened on 2 January 2027: the pl-tsdb feed sat at 09:38Z, the guard read it as old,
and every matches-refresh run dispatched pl-tsdb again. Each dispatch cancelled the pending run
before it reached the step that writes the feed, so the feed stayed old and the guard kept firing -
a loop of about 180 dispatches an hour that could not end on its own.

    python3 scripts/tests/test_chain_watch.py
"""
import datetime
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import chain_watch  # noqa: E402

NOW = datetime.datetime(2027, 1, 2, 11, 20, tzinfo=datetime.timezone.utc)


def feed(age_minutes, kickoff_minutes):
    stamp = NOW - datetime.timedelta(minutes=age_minutes)
    kick = NOW + datetime.timedelta(minutes=kickoff_minutes)
    return {
        "generated_at": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "matches": [{"kickoff": kick.strftime("%Y-%m-%dT%H:%M:%SZ")}],
    }


class Dispatch(unittest.TestCase):
    def test_old_feed_with_nothing_running_dispatches(self):
        go, age, near = chain_watch.decide(feed(101, 70), "pl-tsdb", NOW,
                                           last_conclusion="success", last_status="completed")
        self.assertTrue(go)
        self.assertEqual(int(age.total_seconds() // 60), 101)
        self.assertIsNotNone(near)

    def test_old_feed_with_a_run_pending_does_not_dispatch(self):
        for status in ("pending", "queued", "in_progress", "requested", "waiting"):
            go, age, _ = chain_watch.decide(feed(101, 70), "pl-tsdb", NOW,
                                            last_conclusion="unknown", last_status=status)
            self.assertFalse(go, "%s must never be dispatched over" % status)
            self.assertEqual(int(age.total_seconds() // 60), 101)

    def test_fresh_feed_does_not_dispatch(self):
        go, _, _ = chain_watch.decide(feed(20, 70), "pl-tsdb", NOW,
                                      last_conclusion="success", last_status="completed")
        self.assertFalse(go)

    def test_no_kickoff_inside_the_window_does_not_dispatch(self):
        go, _, _ = chain_watch.decide(feed(400, 600), "pl-tsdb", NOW,
                                      last_conclusion="success", last_status="completed")
        self.assertFalse(go)

    def test_a_cancelled_run_on_a_fresh_feed_still_dispatches(self):
        go, _, _ = chain_watch.decide(feed(20, 70), "pl-tsdb", NOW,
                                      last_conclusion="cancelled", last_status="completed")
        self.assertTrue(go)


if __name__ == "__main__":
    unittest.main()
