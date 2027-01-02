#!/usr/bin/env python3
"""Watch the chain, not the feed's content.

A live chain can die without anything failing: a run is cancelled, or a job is killed inside a
sleep, and the next hop is never dispatched. The feed then sits still and nobody notices until a
match is about to start. On 1 January 2027 the Premier League feed sat at 128 minutes with a
kickoff three hours away, and the only reason it was caught is that a person happened to look.

This decides one question per chain: is the feed old enough to worry about *and* is a match close
enough to matter? If both are true it dispatches the chain and prints a line for the log.

    python3 scripts/chain_guard.py --feed pl-tsdb.json --chain pl-tsdb --workflow pl-tsdb.yml
    python3 scripts/chain_guard.py ... --dispatch        (does the dispatch through the API)

A dispatch is skipped while a run of that workflow is still pending or in progress. On 2 January
2027 the guard dispatched pl-tsdb every 20-30 seconds because the feed was old; each dispatch
cancelled the previous run while it was still pending, so none of them ever reached the step that
writes the feed. The feed stayed old because the guard kept replacing the run that would have
refreshed it. An old feed is a reason to look, not a reason to fire again at a run already queued.

Exit codes: 0 nothing to do, 10 dispatched, 20 could not read the feed.

The thresholds are main's, set 1 January 2027: older than 90 minutes, with a kickoff inside the
next three hours. They are deliberately looser than the feed gate's 115-minute rule, so the guard
speaks before the gate does.
"""
import argparse
import datetime
import json
import os
import sys
import urllib.request

AGE_LIMIT = datetime.timedelta(minutes=90)
NEAR = datetime.timedelta(hours=3)
SERIEA = "seriea"


def parse_stamp(value):
    if not value:
        return None
    try:
        return datetime.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def kickoffs(feed, chain):
    """Every kickoff this chain is responsible for, as aware datetimes.

    The leagues feed carries ten competitions in one file; seriea-tsdb writes one of them and
    leagues-tsdb writes the rest. Reading the whole file for both chains would have each chain
    answering for matches it never fetches.
    """
    out = []
    if chain == "pl-tsdb":
        for m in feed.get("matches") or []:
            t = parse_stamp(m.get("kickoff"))
            if t:
                out.append(t)
        return out
    for entry in feed.get("leagues") or []:
        key = (entry.get("key") or "").lower()
        if chain == "seriea-tsdb" and key != SERIEA:
            continue
        if chain == "leagues-tsdb" and key == SERIEA:
            continue
        for m in entry.get("matches") or []:
            t = parse_stamp(m.get("kickoff"))
            if t:
                out.append(t)
    return out


def stamp_for(feed, chain):
    """The timestamp that says when this chain last wrote its own part of the feed."""
    if chain == "pl-tsdb":
        return parse_stamp(feed.get("generated_at"))
    for entry in feed.get("leagues") or []:
        key = (entry.get("key") or "").lower()
        if chain == "seriea-tsdb" and key != SERIEA:
            continue
        if chain == "leagues-tsdb" and key == SERIEA:
            continue
        t = parse_stamp(entry.get("updated_at"))
        if t:
            return t
    return parse_stamp(feed.get("generated_at"))


BUSY = ("pending", "queued", "requested", "waiting", "in_progress")


def decide(feed, chain, now, last_conclusion=None, last_status=None):
    """(dispatch?, age, next kickoff within NEAR or None).

    Two different faults reach the same place. The feed can go old while everything runs, or a run
    can fail and leave a fresh stamp behind it: on 1 January 2027 pl-tsdb #1193 wrote 18:57:42Z and
    then died on exit code 1, so the stamp looked healthy for the next half hour while the chain
    was down. The stamp alone cannot see that, which is why the last run's conclusion is read too.
    """
    stamp = stamp_for(feed, chain)
    if stamp is None:
        return None, None, None
    age = now - stamp
    # a match that kicked off up to three hours ago is still one this chain must be feeding:
    # the gate holds for 180 minutes after the whistle, and a stale feed during a live match is
    # the worst version of this fault, not an edge case
    live_window = datetime.timedelta(minutes=180)
    upcoming = [k for k in kickoffs(feed, chain) if k >= now - live_window]
    near = min(upcoming) if upcoming else None
    soon = near is not None and (near - now) <= NEAR
    stale = age > AGE_LIMIT and soon
    broken = soon and last_conclusion in ("failure", "cancelled")
    # a run that is still queued or running is already the answer to a stale feed: dispatching over
    # it cancels it and leaves the feed exactly as old as before
    if last_status in BUSY:
        return False, age, near if soon else None
    return (stale or broken), age, near if soon else None


def dispatch(repo, workflow, token):
    url = "https://api.github.com/repos/%s/actions/workflows/%s/dispatches" % (repo, workflow)
    body = json.dumps({"ref": "main"}).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Authorization", "Bearer %s" % token)
    req.add_header("Accept", "application/vnd.github+json")
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--feed", required=True)
    p.add_argument("--chain", required=True,
                   choices=["pl-tsdb", "leagues-tsdb", "seriea-tsdb"])
    p.add_argument("--workflow", required=True)
    p.add_argument("--dispatch", action="store_true")
    p.add_argument("--now", help="ISO stamp for a test run, defaults to now")
    p.add_argument("--last-conclusion",
                   help="conclusion of this chain's last completed run, from gh run list")
    p.add_argument("--last-status",
                   help="status of this chain's newest run, from gh run list: pending, in_progress, "
                        "completed. A pending or in-progress run is never dispatched over")
    args = p.parse_args(argv)

    try:
        feed = json.load(open(args.feed, encoding="utf-8"))
    except Exception as exc:
        print("CHAIN_GUARD unreadable %s: %s" % (args.feed, exc), file=sys.stderr)
        return 20

    now = parse_stamp(args.now) if args.now else datetime.datetime.now(datetime.timezone.utc)
    go, age, near = decide(feed, args.chain, now, args.last_conclusion, args.last_status)
    if age is None:
        print("CHAIN_GUARD no timestamp for %s in %s" % (args.chain, args.feed), file=sys.stderr)
        return 20

    if not go:
        # a guard that prints nothing when it is happy cannot be told apart from a guard that never
        # ran: the run's log is the only place anyone can see it looked, so it always says so. When
        # it is standing down for a run that is already in flight it says that too, because an old
        # feed with nothing dispatched is otherwise indistinguishable from a guard that missed it.
        action = "in-flight" if args.last_status in BUSY else "ok"
        print("%s chain=%s age=%dm next_kickoff=%s action=%s" % (
            now.strftime("%Y-%m-%dT%H:%M:%SZ"), args.chain, int(age.total_seconds() // 60),
            near.strftime("%Y-%m-%dT%H:%M:%SZ") if near else "-", action))
        return 0

    if args.last_status in BUSY:
        reason = "in-flight-%s" % args.last_status
    else:
        reason = "stale" if age > AGE_LIMIT else "last-run-%s" % (args.last_conclusion or "unknown")
    line = "%s chain=%s age=%dm next_kickoff=%s why=%s" % (
        now.strftime("%Y-%m-%dT%H:%M:%SZ"), args.chain, int(age.total_seconds() // 60),
        near.strftime("%Y-%m-%dT%H:%M:%SZ") if near else "-", reason)
    if args.dispatch:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        repo = os.environ.get("GITHUB_REPOSITORY")
        if not token or not repo:
            print("%s action=no-token" % line)
            return 0
        try:
            dispatch(repo, args.workflow, token)
            print("%s action=dispatched workflow=%s" % (line, args.workflow))
        except Exception as exc:
            print("%s action=dispatch-failed %s" % (line, exc))
        return 10
    print("%s action=would-dispatch" % line)
    return 10


if __name__ == "__main__":
    sys.exit(main())
