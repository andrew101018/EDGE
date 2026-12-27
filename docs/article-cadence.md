# How often the site publishes an article

Set by main on 27 December 2026, after the site lane reported that the numbered history
series had run at 1 to 7 pieces a day with no rule anywhere saying what it should be.

**The floor is two articles a day.** Two is the average the series already ran at (40
numbered pieces in 16 days, 2.5 a day), so it is a floor rather than a stretch. It is a
minimum, not a cap: a day that carries three because three were ready is fine, and a day
that carries one is behind.

The film cadence is a separate rule and lives in `docs/video-line.md`; this file covers
articles only. Publishing hours are separate again (8am to midnight Cairo, recorded in
the user's own preferences).

## Where the rule is counted

The count is taken from the `date` field of each file in `articles-src/`, grouped by
Cairo day. That field is not decoration: it is what the page prints, what orders the
home page and `/articles/`, and, since 27 December 2026, what the feed prints as the
item's `pubDate` (`scripts/build_feed.py` reads `datePublished` out of the built page).
Before that change the feed took each item's date from the page file's last git commit,
so every article in the feed carried the timestamp of the last build that touched the
pages, and a template change would have re-dated all of them to that day.

So the question «is today behind the line?» has a mechanical answer:

```
python3 - <<'PY'
import glob, json, datetime, zoneinfo
today = datetime.datetime.now(zoneinfo.ZoneInfo("Africa/Cairo")).date().isoformat()
n = sum(1 for f in glob.glob("articles-src/*.json")
        if json.load(open(f, encoding="utf-8")).get("date") == today)
print(today, n, "behind" if n < 2 else "on the line")
PY
```

No workflow enforces this yet. It is written down so a lane can apply it and so the
nightly report can state the day's count instead of leaving it to memory.

## What actually limits the output

Measured on 27 December 2026, writing piece #40 (Zambia, 10 blocks, 7 sources):

- Sources opened to file written and validated: about two minutes of machine time.
- The whole piece, including checking each fact against a page opened in the same
  session, the builder's own validation and a local build: under five minutes.
- What takes the time is not the writing. It is choosing the subject and getting a
  decision on it, which is a human step and arrives when it arrives.

The queue of written-and-unpublished pieces is zero, and has been zero throughout: each
piece is written on the day it ships. That is why a day can carry seven and the next can
carry one, and why the seven on 23 December happened at all.

A lane can write ahead. The material for a history piece does not expire, so three to
five pieces can be written in one sitting and queued by `date`, and the daily output then
stops depending on whether anyone had an idea that morning. The step that has to move for
that to work is approving subjects in a batch rather than one at a time.
