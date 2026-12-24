#!/usr/bin/env python3
"""Print "yes" when the site's own match data has something happening now or soon.

Used by matches-refresh to decide whether to dispatch its next run. The five-minute
cron is throttled in practice (on 24 Dec 2026 it fired at 01:35, 01:38, 01:48 and
then not until 07:17), so around kickoffs the workflow keeps itself alive; outside
that window a self-dispatch would only burn runner minutes, and the cron is enough.

Near means: a match in progress, or a kickoff within the next two hours.
Usage: python3 scripts/match_near.py [path/to/data.json]
"""
import datetime
import json
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else "site/data.json"


def main():
    try:
        with open(PATH, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print("no")
        print("cannot read %s: %s" % (PATH, e), file=sys.stderr)
        return 0
    now = datetime.datetime.now(datetime.timezone.utc)
    for group in data.get("matches") or []:
        for item in group.get("items") or []:
            if item.get("state") == "in":
                print("yes")
                return 0
            if item.get("state") != "pre":
                continue
            try:
                kick = datetime.datetime.fromisoformat(item["date"])
            except Exception:
                continue
            if kick - datetime.timedelta(minutes=120) <= now <= kick:
                print("yes")
                return 0
    print("no")
    return 0


if __name__ == "__main__":
    sys.exit(main())
