#!/usr/bin/env python3
"""Print "yes" and the reason when the site's own match data has something happening now or soon.

Used by matches-refresh to decide whether to dispatch its next run. Two things here are more than
yes/no:

1. THE REASON. On 2 January 2027 the chain re-armed for four hours after the last fixture had
   finished (157 runs between 21:27Z and 02:57Z, median gap 18 seconds) and nobody could say why,
   because the only output was "yes". It now names the fixture and the field that decided it, so the
   next such window explains itself in the run log.

2. THE FEED'S AGE. A run finishes in about 21 seconds and re-arms immediately, which turns a live
   match into ~180 runs an hour. The chain should follow the feeds, not its own clock: when the feed
   was refreshed less than --min-feed-age seconds ago there is nothing new to publish, so it does
   not re-arm. Four minutes of live updates is what this site needs; twenty seconds is waste.

Near means: a match in progress, or a kickoff within the next two hours.

    python3 scripts/match_near.py [site/data.json] [--feeds /tmp/pl.json /tmp/leagues.json]
                                  [--min-feed-age 210]

Prints exactly one line, starting with yes or no:
    yes live Leeds v Everton (state=in)
    yes soon Arsenal v Ipswich (kickoff in 37 min)
    no fresh feed 42s old, under the 210s floor
    no feeds unreadable for 5 consecutive runs, chain stopped re-arming
    no nothing within two hours
"""
import argparse
import datetime
import json
import sys

WINDOW_MINUTES = 120
FAIL_OPEN_CEILING = 5


def now_utc():
    return datetime.datetime.now(datetime.timezone.utc)


def near_reason(data, now):
    """The first fixture that makes this a yes, with the field that decided it, or None."""
    for group in data.get("matches") or []:
        for item in group.get("items") or []:
            home, away = item.get("home"), item.get("away")
            if item.get("state") == "in":
                return "live %s v %s (state=in)" % (home, away)
            if item.get("state") != "pre":
                continue
            try:
                kick = datetime.datetime.fromisoformat(item["date"])
            except Exception:
                continue
            if kick.tzinfo is None:
                kick = kick.replace(tzinfo=datetime.timezone.utc)
            lead = (kick - now).total_seconds() / 60.0
            if 0 <= lead <= WINDOW_MINUTES:
                return "soon %s v %s (kickoff in %d min)" % (home, away, round(lead))
    return None


def newest_feed_age(paths, now):
    """(age in seconds, path) of the freshest feed that carries a readable generated_at."""
    best = None
    for path in paths:
        try:
            with open(path, encoding="utf-8") as f:
                feed = json.load(f)
        except Exception as e:
            print("feed unreadable %s: %s" % (path, e), file=sys.stderr)
            continue
        stamp = feed.get("generated_at")
        if not stamp:
            print("feed has no generated_at: %s" % path, file=sys.stderr)
            continue
        try:
            when = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        except Exception as e:
            print("feed generated_at unreadable %s: %s" % (path, e), file=sys.stderr)
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=datetime.timezone.utc)
        age = (now - when).total_seconds()
        if best is None or age < best[0]:
            best = (age, path)
    return best


def main(argv):
    parser = argparse.ArgumentParser(description="Is a match happening now or soon, and why?")
    parser.add_argument("path", nargs="?", default="site/data.json")
    parser.add_argument("--feeds", nargs="*", default=[],
                        help="feed JSON files carrying generated_at; the freshest one paces the chain")
    parser.add_argument("--min-feed-age", type=int, default=0,
                        help="do not re-arm when the freshest feed is younger than this many seconds")
    parser.add_argument("--missing-count", type=int, default=0,
                        help="how many runs in a row could not read the feeds; at the ceiling the chain stops")
    args = parser.parse_args(argv)

    now = now_utc()
    try:
        with open(args.path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print("no cannot read %s: %s" % (args.path, e), file=sys.stderr)
        print("no cannot read %s" % args.path)
        return 0

    reason = near_reason(data, now)
    if reason is None:
        print("no nothing within two hours")
        return 0

    if args.min_feed_age and args.feeds:
        freshest = newest_feed_age(args.feeds, now)
        if freshest is None:
            # Fail open on purpose - a floor that silently stops the scores is the worse bug - but
            # only for so long. A permanent fail-open is an outage in disguise: the hop goes back to
            # one run every twenty seconds and the only trace is a line nobody reads.
            if args.missing_count >= FAIL_OPEN_CEILING:
                print("no feeds unreadable for %d consecutive runs, chain stopped re-arming"
                      % args.missing_count)
                return 0
            print("yes %s (feeds unreadable, run %d of %d before the chain stops re-arming)"
                  % (reason, args.missing_count, FAIL_OPEN_CEILING))
            return 0
        age, path = freshest
        if age < args.min_feed_age:
            print("no fresh feed %ds old at %s, under the %ds floor (%s)"
                  % (age, path, args.min_feed_age, reason))
            return 0
        print("yes %s (feed %ds old)" % (reason, age))
        return 0

    print("yes %s" % reason)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
