#!/usr/bin/env python3
"""EDGE - chain_guard.py
Decide whether a feed run may dispatch the next one.

Dispatch on success always. Dispatch on failure up to three times in a row, then stop and shout: a
permanent failure (a 429 that will not clear, a schema change, a bad commit) must not turn into a chain
that re-dispatches every cycle, because that burns the very quota that caused the first failure, and it
is invisible until the day's allowance is gone. See FEEDS.md.

Usage: python3 scripts/chain_guard.py <workflow-file> [--current-failed]
Exit 0 = dispatch allowed. Exit 1 = stop the chain and leave the run red.
"""
import json, os, sys, urllib.request

LIMIT = 3


def recent_runs(repo, workflow):
    url = 'https://api.github.com/repos/%s/actions/workflows/%s/runs?per_page=10' % (repo, workflow)
    req = urllib.request.Request(url, headers={
        'Authorization': 'Bearer ' + os.environ.get('GH_TOKEN', ''),
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'EDGE site chain guard'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r).get('workflow_runs') or []


def main():
    if len(sys.argv) < 2:
        print('chain_guard: need a workflow file name')
        return 1
    workflow = sys.argv[1]
    current_failed = '--current-failed' in sys.argv[2:]
    in_flight = '--in-flight' in sys.argv[2:]
    repo = os.environ.get('GITHUB_REPOSITORY', '')
    streak = 0
    runs = []
    try:
        runs = recent_runs(repo, workflow)
        for run in runs:
            conclusion = run.get('conclusion')
            if conclusion is None:
                continue  # this run, still in progress, or one queued behind it
            if conclusion == 'failure':
                streak += 1
            else:
                break
    except Exception as ex:
        # A read error must not stop the feed. Say so and allow the dispatch.
        print('chain_guard: could not read run history (%s), allowing the dispatch' % str(ex)[:100])
        return 0
    if in_flight:
        live = 0
        for run in runs:
            if str(run.get('id')) == os.environ.get('GITHUB_RUN_ID'):
                continue
            if run.get('status') in ('in_progress', 'queued') and run.get('conclusion') is None:
                live += 1
        if live:
            print('chain_guard: %d run(s) of %s already in flight; not starting another' % (live, workflow))
            return 0
        print('chain_guard: nothing else in flight for %s' % workflow)
        return 1
    if current_failed:
        streak += 1
    print('chain_guard: %s has %d consecutive failed runs (limit %d)' % (workflow, streak, LIMIT))
    if streak >= LIMIT:
        print('chain_guard: STOPPING the chain. %d failures in a row is not a transient problem.' % streak)
        print('chain_guard: nothing dispatched. Fix the cause, then start the workflow by hand.')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
