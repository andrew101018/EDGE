# Feed and job rules

Read this before adding a job that calls a sports data API.

## The live feed's quota is not available to batch work. Ever.

The Premier League and Serie A live chains (`pl-tsdb`, `seriea-tsdb`) run every ten minutes and
re-dispatch themselves while a match is on or within fifty minutes of kickoff. They share one free
TheSportsDB key with everything else in this repo, and during a match window that key is theirs.

On 13 December 2026 a table job I added crawled twenty rounds per league to build a standings table.
It hit HTTP 429 after nine rounds, at about fifteen requests a minute, minutes before a Premier League
kickoff. Nothing broke that day because the crawl was stopped, but the failure mode is the bad one:
the live chain would have started returning nothing, and it would have looked like the source being
unreliable rather than us eating our own allowance during a match.

So:

- No batch TheSportsDB calls within two hours of any kickoff in the leagues we follow.
- No job other than the two live chains may call TheSportsDB on a schedule during match hours.
- A 429 is a message about our own polling rate, not about the source being broken. Back off and retry a
  bounded number of times (three, with growing waits); never retry in a tight loop, and say so when it happens.
- If a job needs bulk historical data, use a source that does not share that quota.

### The sleep between calls is what protects the limit

Measured on 15 December 2026: one leagues pass made 21 calls and never put more than two requests
into any ten-second window, because `leagues_tsdb.py` sleeps 8s between calls. The other two are
paced as well: `seriea_live.py` sleeps 4s, and `pl_tsdb.py` sleeps 2s between its round fetches with
one pass every two minutes while a match is live.

So a chain's burst is bounded by its sleep, not by its schedule. That sleep is what keeps us under
the documented free limit of 30 requests a minute. At 8s a chain runs about 7.5 requests a minute,
at 4s about 15, at 2s about 30, which makes `pl_tsdb.py`'s 2s the one closest to the ceiling.

Any change to those sleeps, or a new chain added beside them, gets checked against 30 a minute at the
densest ten seconds, never against the hourly total. Changing a cron moves when a chain fires; it
does not change how hard it hits when it does.

## A self-dispatching chain must survive its own failures

`pl-tsdb`, `leagues-tsdb` and `seriea-tsdb` each dispatch the next run from inside the current run. If that
dispatch sits at the end of a successful run, then any failure - a 429, a timeout, a bad response, a bug -
ends the chain, and nothing restarts it until a person notices. The ten-minute cron is not a substitute: on
13 December 2026 one 429 at 16:31 left the Premier League feed 42 minutes stale inside a live match window,
and the cron did not fill the gap.

So the dispatch step carries `if: always()` and fires whether the run succeeded or failed:

    if: always() && (steps.<fetch>.outputs.active == 'true' || steps.<fetch>.outcome == 'failure' || github.event.inputs.test_chain == 'true')

A transient failure then costs one cycle instead of an evening. The bounded retry above exists to cut noise,
not to hold the chain up.

### A dispatch-on-failure chain needs a loop guard

Dispatching on failure without a limit turns a permanent failure - a 429 that will not clear, a schema change, a
bad commit - into a chain that re-dispatches every cycle forever, burning the very quota that caused the first
failure. That is worse than a gap, because it is invisible until the day's allowance is gone.

So the dispatch step counts consecutive failures before it fires: read the workflow's own recent runs with the
run token, count the trailing runs that concluded failure including this one, and dispatch only while that streak
is below three. On the third, do not dispatch: exit non-zero with a one-line summary naming the streak and the
last error, and leave the run red so a later pass sees it. The watchdog steps obey the same guard, so a chain
that has hit its limit is not resurrected by the other feed's wake.

Dispatch on success always. Dispatch on failure up to three times in a row. Then stop and shout.

## Running a chain by hand

Two things that cost half an hour on the night of 13 December, when the three-pass leagues change was
being measured.

- Check for an in-flight run before dispatching. A run started on the old code holds the workflow's
  `concurrency` group, so the new dispatch queues behind it and can wait the whole job timeout. That
  night a six-pass cron run started twenty-one seconds before the fix and blocked the first run on the
  new code for about twenty-five minutes, until it was cancelled by hand.
- Read queue state from the run page, not from the API. The page said "Cancelled" for a run while the
  API still reported `in_progress`, so the API alone will tell you the group is busy when it is not.

## Where bulk results come from

League tables are computed from the season results published by football-data.co.uk:
`https://www.football-data.co.uk/mmz4281/<season>/E0.csv` (Premier League) and `I1.csv` (Serie A),
season code `2627` for 2026-27. Two downloads per run, no key, no per-match calls, no shared quota.
The table is computed here rather than served whole by an API, so the page says so.

TheSportsDB's own table endpoint is not usable for this: the free tier returns five rows.

## TheSportsDB's next-events endpoint under-reports fixtures; round has them all

Measured on 22 Dec 2026 against the Egyptian league (id `4829`, round 12):
- `eventsnextleague.php?id=4829` returned exactly one fixture for the round, Abou Qir v Wadi Degla on 22 Dec.
- `eventsround.php?id=4829&r=12&s=2026-2027` returned all ten of the round's fixtures, including the other
  three played on 22 Dec (Asyut Petroleum v ENPPI, Ghazl El Mahalla v Al-Mokawloon, National Bank v El Qanah)
  and the six on 23 and 24 Dec.

So a thin round in `leagues-tsdb.json` is not evidence that the round is thin. It is what the next-events
list happens to carry. Seven Egyptian outlets (Youm7, Btolat, Al-Masry Al-Youm, El-Balad, Al-Wafd,
Instakora, FilGoal) carried the same four fixtures for 22 Dec while the feed carried one.

`scripts/leagues_tsdb.py` currently calls `eventsround` only when one of the listed fixtures is within
180 minutes behind or 50 minutes ahead of the run (`near_now`), so outside that band the feed is built
from the under-reporting endpoint alone. The round call needs two things the next/past lists supply:
`intRound` and `strSeason` (`2026-2027`), which is why the cheap fix is to keep those two list calls and
always make the round call for the nearest round, rather than to drop the lists.

Why only this one script gated the call: it was deliberate, not an accident. `leagues_tsdb.py` carried the
reason in its own comment - the per-round detail was "only worth a call while a match is on or about to
start", and those calls were "up to half of this pass". The saving was real; the premise was wrong, because
the round call is not per-round detail, it is the only complete list of a round's fixtures. `pl_tsdb.py` and
`seriea_live.py` never gated it, which is why those two feeds were complete all along.

Fixed 22 Dec 2026 by dropping that gate (the two-round cap stays). Measured on the same source, key and
window, one pass of `league('4829')`: gated code returned 1 fixture, 1 of them on 22 Dec; ungated returned
10 fixtures, 4 on 22 Dec. Cost, as priced before the change: up to +2 calls per league per pass (+10 in
practice, one active round each), about +80s of pacing per pass, and nothing at all on a run that the gate
stops before any API call.

The free key note, learned the same day: the old `3` key is permanently disabled and answers 403 with a
message saying so; the test key `123` works for these public endpoints.

## What TheSportsDB carries per match: stats for England, nothing for Egypt, and lineups you cannot trust

Measured 22 Dec 2026 on the free key (`123`), on **finished** matches - a null on an unplayed fixture proves
nothing, which is the first trap here:

| League | Match | `lookupeventstats` | `lookuplineup` |
|---|---|---|---|
| Egyptian Premier League | ENPPI 1-0 Tala'ea El Gaish, 16 Dec, event `2561179` | `{"eventstats":null}` | `{"lineup":null}` |
| Premier League | Chelsea 0-2 Aston Villa, 21 Dec, event `2494153` | 5 rows | 5 entries |

The five Premier League stat rows: `expected_goals` 1.47 home against 1.48 away, `Shots insidebox`,
`Shots outsidebox`, `Blocked Shots`, `Passes accurate`. No possession, no corners, no total-shots line.

So this is not a tier ceiling: the same key, the same call, returns xG and shot data for an English match and
nothing at all for an Egyptian one. One reading says try another route; the other says give up, and it is the
first.

The lineup endpoint is worse than empty, it is wrong in a way that reads as authoritative. For that finished
Premier League match it returned five entries, and among them **Emiliano Martinez, Aston Villa's goalkeeper,
listed on the Chelsea side**. An incomplete lineup gets noticed; a lineup with the opposition's keeper in it
gets screenshotted. This is why lineups are taken from the club's own announcement first
(`docs/browser-route-notes.md`); that rule was caution, and now it has evidence behind it.

## Branches

- `live` — `pl-tsdb.json`, rewritten and force-pushed by `pl-tsdb` on every run. It holds one file.
  Do not put anything else there: the next run will drop it.
- `live-leagues` — `leagues-tsdb.json`, rewritten by `leagues-tsdb` and, for the `seriea` entry only,
  by `seriea-tsdb`.
- `live-tables` — `tables.json`, rewritten by `tables`.

## What each feed records

Both live feeds keep a `lag` map keyed by event id: `kickoff`, `first_live`, `first_score`,
`first_final`, all stamped by our own clock. That is how the site's real delay is measured rather than
guessed. Sampling is one to two minutes while a match is on, so the numbers are only that precise.

## A birth wake has to land inside the gate, not on its edge

The gate (`scripts/feed_gate.py`) opens a window 50 minutes before kickoff and holds it until 180
minutes after: `BEFORE = 180`, `AFTER = 50`. A wake that fires before the gate opens does not start
the chain. It runs, the gate says no, the run stops in seconds, and the feed sits stale through the
match exactly as if nothing had been scheduled.

So a wake's whole fire window must sit inside the gate window, never straddle its edge. A wake at
kickoff-55 with a 15-minute threshold can fire at kickoff-55, gate false and die. Birth wakes go at
kickoff-48 minutes with a threshold of 8: every possible fire lands between 48 and 40 minutes before
the whistle, comfortably after the gate opens.

One birth covers several kickoffs when the gate never closes between them. The gate stays open until
180 minutes after a kickoff, so any next kickoff within that span keeps the same chain alive; do not
create a second wake for a window the first one already covers.

GitHub's scheduler is a bonus, not the trigger. A five-minute cron fired three times in seven days in
December 2026, at minutes that did not match its own expression, so the wake is what starts a chain and
the cron is what occasionally saves one.

## Two wakes per window, and neither of them has a trigger

A birth wake exists to start a chain at a moment a chain must start. There is nothing for it to be
"relevant" to, so it carries no trigger: a trigger that can skip leaves the window uncovered and the
wake still looks like it did its job. On 16 December the 16:12 birth for the leagues chain had a
trigger, fired, was skipped, and no run existed until a person dispatched one at 16:20 with kickoff
40 minutes away.

So each window gets two wakes, and they do not depend on each other:

- the birth, at kickoff-48 with threshold 8. When it fires it looks for a run created in the last ten
  minutes and dispatches only if there is none, so a wake that fires twice costs nothing and a wake
  whose earlier dispatch silently failed is caught by the same wake.
- the backstop, at kickoff-38 with threshold 5. Its only instruction: is there a run inside this
  window (created since the gate opened at kickoff-50); if not, dispatch one and say so.

Two cheap checks that cannot both be skipped are worth more than one clever check that can.

## When the feed loses a live match, the gate closes on itself

16 December, Egyptian league, a match live and the site showing nothing for thirty-two minutes. The
mechanism is worth knowing because it is a deadlock, not a delay.

The 14:59 publish dropped Al-Mokawloon v Modern Sport: the source's own past/next lists were momentarily
short and the publisher kept only what they returned. The gate decides from the committed feed, so from
that moment every run was told "nothing in the window", exited cleanly, and published nothing. Green runs,
stale feed, no way out without a person. Two fixes came out of it:

- `scripts/leagues_tsdb.py` carries a fixture forward. A match that was in the last published feed and is
  missing from the new fetch is kept if it kicked off in the last six hours or starts within the next one,
  and the run prints what it carried. A momentary gap in the source can no longer erase a live match.
- `EDGE_FORCE=1` opens the gate for one run (`scripts/feed_gate.py`). The `force` input on the publisher
  workflow passes it through. This is the lever for a deadlocked chain: one run past the gate republishes
  the feed and the chain carries on by itself.

And one trap inside the rescue: GitHub keeps only one pending run per concurrency group, so a forced run
queued behind a heartbeating chain is cancelled by the chain's next hop. Five rescue attempts died that
way in ten minutes. Forced runs therefore get their own concurrency group, which the chain cannot cancel.
If you ever remove that, remove the force lever with it, or a rescue will look like it ran and change
nothing.

**From the outside that means one thing: a rescue dispatch sets `force` to 1.** A dispatch left at the
default `force=0` joins the chain's own group, sits `Pending` behind the run in progress, and is
cancelled by the next hop. On 29 December 2026 the first rescue of the 20:00 Cairo window went in at
`force=0` and the page said "waiting for another serialized run to finish" while the feed it was meant
to rescue published on its own two minutes later; the forced run is the one that executes.

## Two feeds, two shapes, and nothing comparing them (26 December 2026)

The browser and the card tooling read different files about the same matches.

- The live pages read the `live` and `live-leagues` branches straight from raw.githubusercontent.com:
  `pl-home.js` and `pl-round.js` fetch `pl-tsdb.json` and `leagues-tsdb.json`, and the team pages do the
  same. Those rows are shaped `{id, kickoff, gw, home, away, hs, as, finished, live}`, published by
  `pl-tsdb.yml` and `seriea-tsdb.yml` through `scripts/pl_tsdb.py` and `scripts/leagues_tsdb.py`.
- The card tooling reads `site/data.json`, committed by `matches-refresh`. Its rows are shaped
  `{date, home, away, hs, as, state, detail}` and there is no `finished` field at all.

On 26 December 2026 both described Aston Villa-Leeds correctly and differently: `data.json` said
`state: "in"`, `detail: «مباشر»`, 2-0; `pl-tsdb.json` said `finished: false`, `live: true`, 2-0. A reader
looking for `finished` in `data.json` concluded the field did not exist. A helper that mapped `"in"` to
`"post"` concluded the match was over, and a full-time results card was drawn for a match still being
played. Both mistakes happened the same afternoon, from the same fixture.

Known risk: nothing compares the two surfaces. The day they disagree, the site will show one thing and a
card will say another, and nobody will know which one lied. A check is owed — for every fixture present in
both, compare state/finished and the score, and fail loudly naming the fixture — and it is not built yet.

## `generated_at` is the age of the data, and a push that changes a feed must advance it (26 December 2026)

The field is read as "how old is this file" by `pl-home.js`, `pl-round.js` and `build_team_pages.py`,
and those readers are right to read it that way: it is stamped when the producer writes the feed.

On 26 December 2026 a fixtures commit edited `leagues-tsdb.json` at 09:52 to fill nine Liga MX
kickoffs and left `generated_at` at `2026-12-25T07:44:31Z`. The file was minutes old and read as 33
hours old. Nothing failed, because nothing was checking, and the field answered confidently either
way - the same shape as a shallow clone where `git log -1 -- index.html` names the newest commit of
any kind instead of the file's last writer.

`scripts/check_feed_stamps.py` now runs on every push to `live` and `live-leagues` and fails when a
feed file changed and its stamp did not, naming the file and both values. It does not rewrite
anything: a hand edit is allowed, but it has to say when it happened.

The stamp was not renamed, on purpose. `last_feed_publish` would describe the same fact more narrowly
and would license exactly the hand edit that caused this. What was wrong was a writer that produced
new data without recording the production, and the guard makes that impossible to leave silently.

One consequence to keep in mind: the leagues feed publishes on demand, so on a quiet day its stamp is
honest and old, while `pl-round.js` flags the leagues strip stale after twelve hours. The number is
right there and the threshold is wrong for a feed that publishes when it has something to say.

## A check that cannot see its input reports clean (26 December 2026)

The home-snapshot step in `pl-tsdb.yml` and `leagues-tsdb.yml` decided whether to rebuild the page's
match strip from this:

    last=$(git log -1 --format=%ct -- index.html)
    if [ $((now - last)) -lt 900 ]; then echo "skipping this cycle"; exit 0; fi

It was meant to ask "when did the snapshot last change". In an `actions/checkout` clone with the
default depth of one it asks "when did anything last change", because the shallow boundary commit has
no parent: its diff is computed against an empty tree, so it looks like it touched every file.

Measured, not reasoned: in a fresh `git clone --depth 1` of main,
`git log -1 -- index.html` returns the tip commit, which that diff shows adding 1757 files. The same
command with full history returns `4b860d69`, the articles build at 16:02, which is the commit that
actually wrote `index.html`.

So the gate almost never opened on a busy day. On 26 December the strip was rebuilt at 13:49, 14:09,
14:36, 14:56, 15:26 and 15:41, then not again for 58 minutes, straight through the end of the Aston
Villa match, because matches-refresh and an articles build kept landing commits. The page showed a
stale «مباشر» badge on a finished match until a hand dispatch.

The gate now reads `pl.generated_at` out of the page's own `homeSnap` block and skips only when that is
under fifteen minutes old. It measures the age of the thing being protected instead of the age of the
repository, it cannot be confused by any other writer, and a missing or unparseable timestamp builds
rather than skips - a gate whose default on a missing input is to skip is how a page goes quiet for a
day and nobody notices.

## The chain has to stay alive through the quiet hours. Cron is not a promise.

Set by main on 29 December 2026, after a night that made the difference plain.

`leagues-tsdb.yml` carries `cron: '4-59/30 * * * *'`. On 28 December it fired twelve times, on the
half hour, from 15:18Z to 21:05Z. Then it fired twice on 29 December, at 03:36Z and 03:57Z, and
between those two pairs it fired **not at all**: a six-and-a-half-hour hole, then a five-and-a-half-hour
one. The cron does not apologise and it does not report. A schedule that says "every thirty minutes"
is a request, not a guarantee.

The feed still sat at 03:36:56Z at 09:15Z — 3h39m old — because the chain had done the right thing
and then stopped: the gate closed (no fixture near, feed fresh), and the heartbeat returned zero,
because it was armed for a fixture and nothing else. **The quiet hours are what killed it**, and the
quiet hours are exactly when it had to stay alive to be there for the first match.

So: a chain must stay alive through the quiet hours on its own. Depending on the cron is a silent
outage, and a silent outage is the only kind nobody notices until a match is on.

How it stays alive, as of commit `86fb962`:

* `feed_gate.should_run` opens on either layer — the feed's own age past **115 minutes**, or a fixture
  inside the window — and closes only when the feed is fresh **and** nothing is near.
* `feed_gate.heartbeat_wait` arms itself in the quiet hours too: it returns a hop sized to land when
  the feed crosses the same 115 minutes, capped at **30 minutes** because the job that holds the hop
  times out at 40. A 60-minute hop looks tidier and dies before it dispatches.
* **The gate's number and the hop's number are one number.** On 30 December 2026 main set both to
  115. The rule had said 120 while the hop aimed five minutes short of it, so every hop woke early,
  found the gate shut, and re-armed for a minute: the leagues feed sat at 125 minutes through about
  twenty-five green runs. A margin in front of a gate that opens later is not a margin, it is a loop.
  The rule is called "the feed is never two hours old", so the gate opens before two hours.
* `heartbeat.enabled` must exist for any of this to run; `heartbeat.allday` is not needed and should
  not be added, because the hop is now computed rather than forced to a flat ten minutes.

The test carries the cases both ways: a fresh feed with nothing near closes, a feed past two hours
opens, and the heartbeat hops 30 minutes at age 10, 10 minutes at age 110, and not at all once the
feed is already past the rule.

Since 29 December 2026 the hop also arms when the window is **already open**. `secs <= 0` used to
return 0, which handed the fifty minutes before kickoff back to the cron: the leagues run that opened
the 17:00 window published at 14:10:19Z, its passes ended around 14:25Z, and nothing was armed to poll
between then and the 15:00Z kickoff. An open window now hops five minutes (`window_hop=300`), and the
test has a case for it.

## A force-pushed branch answers a plain fetch with a lie (30 December 2026)

`live` and `live-leagues` are force-pushed on every write, so the branch history is rewritten each
time. A plain `git fetch` against them is rejected as non-fast-forward, and the local tracking ref
keeps the copy it already had. Nothing about that is loud: a script that reads the ref afterwards
gets a file that parses, holds real stamps, and is hours old.

On 30 December a feed check read `pl-tsdb.json` at `13:13:00Z` and reported a feed 216 minutes stale,
past the 115-minute rule. The real stamp at that moment was `15:19:49Z`; the 13:13 number came from a
tracking ref two hours behind. The gate was then asked about a file that no longer existed, and it
answered honestly about the wrong input.

So: read these branches with a forced fetch, every time, without deciding whether it is needed —

    git fetch -f origin refs/heads/live:refs/remotes/origin/live \
                     refs/heads/live-leagues:refs/remotes/origin/live-leagues

A fresh `git clone -b live` is also a forced read. And write every stamp with the moment it was read,
on the same line: `pl 15:19:49Z, read 16:50Z`. A stamp without its read time is not a fact; it is a
picture of the past being quoted as the present.
