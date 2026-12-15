#!/usr/bin/env python3
"""EDGE - tsdb_http.py
One request path for TheSportsDB, shared by the three feed scripts.

The free key answers HTTP 429 when it is busy. A 429 is a message about our own polling rate, not
about the source being broken (see FEEDS.md): back off a bounded number of times and retry, and never
retry in a tight loop. Each attempt waits 20 s, then 40 s, and then gives up loudly.
"""
import json, time, urllib.error, urllib.request

UA = 'EDGE site (free API, paced)'
RETRY_CODES = (429, 500, 502, 503, 504)
WAITS = (20, 40)


class TsdbError(Exception):
    pass


# Requests made in this process, retries included. The scripts print one line per pass so the
# real call volume can be read from a run log instead of inferred from the code path.
CALLS = 0
STAMPS = []


def calls(reset=False):
    global CALLS
    n = CALLS
    if reset:
        CALLS = 0
    return n


def peak(window=10.0, reset=False):
    """Most requests in any `window` seconds of this process, retries included.

    The provider limits requests per minute, and a limit is met by the densest moment, not by the
    average: a pass that fires its calls back to back is a burst even when the hourly total is low.
    """
    global STAMPS
    ts = STAMPS
    best = 0
    j = 0
    for i in range(len(ts)):
        while ts[i] - ts[j] > window:
            j += 1
        if i - j + 1 > best:
            best = i - j + 1
    if reset:
        STAMPS = []
    return best


def get_events(base, path, timeout=25):
    """GET one TheSportsDB path and return its events list, or raise TsdbError."""
    global CALLS
    last = None
    for attempt in range(len(WAITS) + 1):
        CALLS += 1
        STAMPS.append(time.monotonic())
        req = urllib.request.Request(base + path, headers={'User-Agent': UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r).get('events') or []
        except urllib.error.HTTPError as ex:
            last = 'HTTP %s' % ex.code
            if ex.code not in RETRY_CODES:
                raise TsdbError('%s on %s' % (last, path))
        except Exception as ex:
            last = str(ex)[:120]
        if attempt < len(WAITS):
            wait = WAITS[attempt]
            print('tsdb: %s on %s, retrying in %ss' % (last, path, wait), flush=True)
            time.sleep(wait)
    raise TsdbError('%s on %s after %d attempts' % (last, path, len(WAITS) + 1))
