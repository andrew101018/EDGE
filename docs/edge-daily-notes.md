# إيدج كل يوم — the daily film lane, notes for whoever runs it next

Started 22 December 2026. The previous lane's notes lived in a scratch box and were lost; these are
committed to the repo so that cannot happen twice. Read this before building anything.

## The film

One film a day on the EDGE YouTube channel: the day's matches as performance and tactical analysis,
not a score round-up. Six segments in a fixed order, seven card types, same look every day.

1. opening stat card — one number that contradicts the expected story, then the question
2. results — one row per match, most important first
3. the deep look — the one match worth explaining, in two or three beats
4. what repeats — the pattern across the day's matches
5. what is next — the fixtures still to come, Cairo times
6. end card — «تابع EDGE», the Telegram and Instagram addresses, nothing of his

## Slot and cutoff

Published at 19:30 Cairo. Coverage cutoff is 19:00 the same evening: the film carries everything
finished since the previous film's cutoff, which on a European night means the previous evening's
matches, plus anything that has finished by 19:00 today. The last segment is therefore tonight's
fixtures, not tomorrow's, and it must still be upcoming at the moment the film goes public.

Nothing publishes before Asr. 19:30 is after it.

## Length and script budget

About 920 characters of narration a film, roughly 68 seconds of talk, which lands at 1:20 to 1:30 of
film with the cards holding. That budget exists because the long films come out of the same voice pot;
it is not a style choice. Six segments, fewer beats, never fewer segments.

## Voice

His own cloned voice, the Egyptian oddadmix model. He chose it himself on 15 December 2026
(`/memory/knowledge/decisions/voice-andrew-clone.md`); it is the only voice decision on record and it is
what the channel ships. There is no character allowance and no date-based reset on it. The "TTSMaker
عماد, spent until 25 December" line in the previous lane's notes belongs to a different voice on a
different service and must not be repeated.

Tone comes from the script, not from the dial: he rejected both an energetic and a calm setting of the
same voice («لا الاتنين مش حلوين»). Write short punchy lines, one idea each, the point as the last word,
and leave the settings alone.

Three limits that actually bite:
- the Space truncates any single call past 300 characters, silently. Split the line before sending.
- the dataset takes 128 commits an hour. Upload a whole batch as one commit, never one per line.
- a free Colab T4 session dies after a few hours and you get one at a time; a cold start costs about
  four minutes. Plan one long session.

## Rules that have been broken before

- brand orange is #ff8a1f, not the gold #fbbf24 the site's older cards use
- his personal handle and his GitHub page never appear on screen or in a description
- no text written on photographs; no broadcast footage, ever
- every number spoken or shown comes from the episode's own data file, captured before the script
- the card carries the same words the voice says, so the eye and the ear agree
- no source, time or date line in the description

## Build

- `render.py` draws the cards (1920x1080, Noto Kufi Arabic, brand orange, bug on every frame)
- `build.py episode.json out/master.mp4` renders the stills, lays each beat against its audio clip and
  concatenates the master; it writes a sidecar json with the beat marks
- episode json: `{"slug": "...", "beats": [{"card": "stat|results|versus|pattern|fixtures|end",
  "args": {...}, "caption": "ما يقوله الصوت", "audio": "/path/A01.wav"}]}`

## Publish route

`.github/workflows/yt-upload-film.yml` takes a draft release asset plus title, description, tags,
privacy, `publish_at` and `thumbnail_url`, uploads private and lets YouTube publish it.

`publish_at` is passed to the YouTube API verbatim: the workflow does no timezone conversion. It is an
RFC3339 timestamp with an offset, so 19:30 Cairo in December (EET, UTC+2) is `2026-12-23T17:30:00Z`, and
`...T19:30:00Z` would go public at 21:30 Cairo.

Distribution after YouTube, per `video-pipeline-notes.md`: Telegram gets the whole film (the build must
fit the 50 MB bot limit), Instagram gets it as a Reel, Facebook gets a card with the link because the
token still has no `publish_video`, Threads is browser only, TikTok gets a cut. Every surface is read
back, never reported as sent.

## Data sources, and the two traps in them

- **ESPN** (`site.api.espn.com`) carries the European leagues with per-team match stats, and has no
  Egyptian league at all: `egy.1` answers 400. Do not conclude from that that the day is empty.
- **TheSportsDB** carries the Egyptian Premier League, id 4829, season 2026-2027.
  - The old free key `3` is **permanently disabled and answers 403**. The test key `123` works.
  - Read fixtures from `eventsround.php`, never from `next-events.php`: next-events under-reports
    (it returned one match for a day the round call showed ten). Times in the payload are UTC;
    Cairo is UTC+2 in winter, so 15:00Z is 17:00 and 18:00Z is 20:00.
  - `lookuptable.php` returns only **five rows** on the free key, and `lookuplineup`, `lookuptimeline`
    and `lookupeventstats` return null for this league. There are no possession, shots or xG numbers.
  - The way round the five rows: count the table yourself from the round results, then check your top
    five against the official five. `fetch.py` does exactly that and refuses to write the file if the
    check fails, so a missing round can never shift a number into a script.
- A 429 from TheSportsDB is a rate limit, not a failure: wait it out, never retry in a tight loop.

## 23 Dec 2026 — parked by main: the yt-upload.yml captions-scope fix

Main's decision: do NOT paste .github/workflows/yt-upload.yml through the web editor.
Reason: the "revert" would be another 27 KB paste through the same editor, so a bad paste
needs a same-size repair, and that file publishes every film. A wrong caption check costs
one failed step; a corrupted upload workflow costs the pipeline.

State of the work:
- The fix is written and proven as a workflow: .github/workflows/fix-yt-upload-scope.yml
  (runs 1 dry run passed: 2 hunks, +9 -1, 27094 -> 27873 bytes, all 4 embedded scripts compile;
  runs 2 and 3 failed at the write).
- Why it failed: github.token is a GitHub App token and GitHub refuses workflow-file writes
  with "refusing to allow a GitHub App to create or update workflow ... without `workflows`
  permission". There is no `workflows` value in a workflow's permissions block. secrets.GITHUB_TOKEN
  failed too. No token in this repo can write a workflow file via the contents API.
- When to land it: the NEXT time that file needs a real change anyway (main says the
  privacyStatus line in the run summary is already queued for exactly that edit). Do both
  in one pass, scripted, when there is a reason to touch the file rather than only to correct it.
- Long term (not this week): a fine-grained PAT with workflows permission as a secret would
  make every future workflow-file change scriptable. It is on Andrew's list for his next sign-in.

Also this run: docs/yt-scope-map.md committed (3167 bytes, verified byte-identical) — the
scope table, the captions trap, the comment-reply wall.

Operational: unauthenticated api.github.com from this host is capped at 60 req/hour. It ran out
mid-verification. Use raw.githubusercontent.com (plus cache-busting query, though raw caching is
sticky for ~minutes) and the browser for reads. Never report a GitHub state from a cached raw read.

## 25 Dec 2026 — delivery rule (learned the hard way, twice)

A script is delivered when the receiving lane has confirmed the file is on its disk.
Not when it has been sent. Not when it appears in my own message history.

Two nights went dark because the 24 and 25 December scripts were written and sent as
message text, and the voice lane never had a file. Both lanes believed the other had it.
The fix: every batch goes out as a FILE ATTACHMENT with tab-separated `A01<TAB>line`
rows, exactly the format of out/voice_batch_20261223.txt, and the next message after
sending asks for confirmation that the path exists on their side.

Files:
- out/voice_batch_20261225A.txt — film A, 25 Dec, six lines, 915 chars of narration.

## 25 Dec 2026 — the runtime, as arithmetic

Fixed overhead is about 6.7 s: 0.45 s of breathing room per beat across six beats (2.7 s)
plus a 4.0 s end card. So:

    narration 66-68 s  +  ~6.7 s overhead  =  73-75 s film

Measured rate, from tonight's six clips: 915 characters of narration rendered to 74.00 s of
audio, which is 12.36 characters per second. So the script budget is

    66 s x 12.36 = 816     68 s x 12.36 = 841     ->  800-830 characters

Tonight came in at 915 characters, a 74 s narration and an 80.72 s film: over the 70-75 rule by
5.72 s. Not rounded down in the report. The 920-character budget that was in the brief before
tonight was the error - it was set by eye, not from the rate.

## 25 Dec 2026 — fetch.py was Egyptian-only and did not say so

ESPN's scoreboard endpoint answers 400 to a dashed date; it wants YYYYMMDD. fetch.py passed
`2026-12-26`, the request raised, and a bare `except: continue` swallowed it. The European half of
every data file since 23 December has been empty and nothing in the output said so - invisible while
the Egyptian round was running, fatal on a day it is not (Boxing Day, 26 December, has no Egyptian
football at all and seventeen European matches).

Fixed: `_ymd()` converts the date, failed leagues are collected into `espn_failed` and printed as a
warning, and each match carries `on_date` so a script can separate the target day's results from the
completed round the table needs. Also: the Egyptian round was hardcoded at 12 in three places;
`last_completed_round()` now detects it. Pinned at 12, round 13 opening on 27 December would have
computed the table from twelve rounds against an official thirteen-round snapshot and tripped the
guard as a false refusal.

Rule for any future data pull: a swallowed exception in a fetch loop is a silent empty half. Count
the failures and print them.

## 25 Dec 2026 — glyph guard in render.py

`ar()` now asserts that the font actually drawing the run has every glyph in it. Kufi ExtraBold has
no Latin punctuation at all: `.`, `/`, `—` all render as tofu. The captions use the SemiBold face,
which does have `.`, so the check must read the font in hand (`font.path`), not a fixed face.
Verified inert: rebuilding tonight's master after the change is byte-identical
(sha256 d214b6ee..., 2,511,862 bytes, 80.72 s).

## 25 Dec 2026 — local tree is ahead of the repo (unpushed)

The working tree in /workspace/edge-daily is ahead of what is on main for three files:

    fetch.py   -> scripts/fetch_film_data.py     (the ESPN date fix, round detection, cache warning)
    render.py  -> scripts/render.py              (the glyph guard, diagrams, caption wrapping)
    notes.md   -> docs/edge-daily-notes.md       (sections from 23-25 December)

Pushing needs the browser dispatch form with base64 in the form, which costs a lot of context for
three files. /workspace survives a rebuild, so this is durability debt, not a live risk. Pay it at a
wake with context headroom, and verify with the workflow's own readback (it compares sha256 of the
file on main against what it wrote).

BAN, as a line: `except: continue` around a network call, inside a loop that builds a list, is
forbidden. The count of failures leaves the loop and is printed, one way or another.

## 25 Dec 2026 — matchday coverage is two films, and the date decides which

Main's ruling, from Andrew's own rule: before a round, a film of what will happen and why; after the
round, a film of what did happen and the tactical reading of it. So the daily slot carries whichever
half the date calls for, and the 19:30 slot does not move for a big match — "a habit that moves for
one big match moves every time there is one."

Worked example, 26-27 December:
- 26 Dec, PREVIEW of the Boxing Day card. Seventeen European matches, no Egyptian football (round 13
  opens on the 27th). Honest that it is a preview: no scoreline. Newcastle v Manchester City is the
  game of the day, 20:00Z / 22:00 Cairo.
- 27 Dec, REVIEW of that same card with every result in, plus round 13, so the Egyptian league and
  the European one are in the same film.

Why it had to be split: at 19:30 Cairo on the 26th, six of the seventeen matches have not kicked off,
and the last one finishes at 22:00 Cairo. A review at the normal slot would have to skip the biggest
game of the day, and a preview written in the morning cannot know a result. The two-film rule is what
resolves it without moving the slot.

## 25 Dec 2026 — caption pre-flight, so a bad glyph fails at 09:00 not 19:20

The caption draws through ar(), so it draws through the glyph guard: a character the caption face
lacks now stops the render instead of printing a box. That is right, and it puts the failure at the
last step - a film already built around a caption that cannot be drawn.

`preflight.py` closes that. The spoken line and the caption are the same string, so the batch check is
the caption check:

    python3 preflight.py --batch out/voice_batch_YYYYMMDD.txt   # every spoken line, against the caption face
    python3 preflight.py episode_YYYYMMDDx.json                 # draws every card, names the failing beat

It runs the same card functions the build runs, so it cannot drift from the renderer, and it takes
about a second. `build.py` calls the episode check as its first step, before any encoding, so the
check cannot be skipped by accident - and the film it checks is byte-identical to one built without
it (verified on 25 December: sha256 d214b6ee..., 80.72 s).

Both checks pass on tonight's film and on its batch. The negative control fails correctly: a caption
carrying an em dash reports `FAIL A07: cannot draw '—'` and exits 1.

## A status update replaces the whole status object (25 December 2026)

`videos.update` with `part=status` does not patch the status object, it replaces it. On 25 December
the scheduling tool (`yt-update.yml`) sent only `privacyStatus` and `publishAt`, and every video it
scheduled came back with `embeddable` and `publicStatsViewable` reset to false. The film going out
that night lost both within a minute of being moved from 20:00 to 22:00, and nobody would have known
except that the readback was taken from the video instead of from the run.

The first affected date is **8 December 2026** (q2HkcviHKA8). In the ninety-day window, 31 videos
carried both flags false, dated 8 to 23 December, 29 of them public: for three weeks the site could
not embed most of what he published. All 31 were repaired on 25 December and the re-read of 122
videos in the window shows every one of them true and true. If the pattern ever starts again, the
date is the first thing worth looking at.

The rule from here: a status write reads the current status, keeps every writable field it finds,
applies only the fields it is asked to change, sends the whole object, and fails when the echo
disagrees with what it asked for. `yt-status-whole.yml` does exactly this, and `yt-update.yml` was
rewritten in place to do the same, so there is only one way to write status.

One field needs saying separately: `containsSyntheticMedia` is **not returned by `videos.list`**, so
a status write that omits it is what clears it, and the echo of a write is the only proof it took.
Every status write from now on carries it, and "unknown before, true and echoed now" is the honest
way to describe a video nobody has checked.

## One number per key, not one per row (25 December 2026)

The post log carries several rows for the same post, one per mark, and duplicates of those rows.
`1-yt-stats.yml` used to append a reading for the first row of a post that had none, which means a
second number for a post that already had one. It now collapses to one key per platform + post_ref +
mark and skips any key that any row already answers, with a number or with `SKIPPED`.

The measurement that justifies it: dispatched across six refs on 25 December, the collapsed run
appended 1 row and skipped 17. Five of those six refs already carried a number on another row (99,
41, 10, 12, 88), so an uncollapsed run would have written six rows, five of them a second number for
a post that already had one. Only 4BCE5VSITzw's 2h key was genuinely blank, and it now reads 104.
A blank row that duplicates an answered key stays blank: filling it would mean writing the same
number twice.

## The rule check runs before the write, not after it (25 December 2026)

EDGE writes Western digits in every field — cards, titles, descriptions, captions. بالمصدر is the
one exception main carved out on 25 December, and nothing in this repo writes to it.

What made the rule stick was moving it: a write-then-read check proves the write landed, not that
the text was allowed. On 25 December a readback certified a title carrying ٢٨ minutes after the rule
was set, because the read agreed with what had been sent. `scripts/yt_verify.py` now holds both
checks in one place, and the rule check runs on the string before the PUT. Proven in CI the same
day: a dispatch with the title «اختبار ٢٨» failed at the guard with `DIGITS_NOT_WESTERN the title
carries ٢ ٨` before any YouTube call was made, and nothing was written.

The general shape: the rule belongs on the input, the confirmation belongs on the output, and a
workflow that only has the second one will happily certify the thing the first one forbids.

## One place for the stale read (25 December 2026)

A read taken immediately after a write returns the old value. On 25 December that happened four
times in one day, to four different reads: YouTube's snippet after a description update, YouTube's
snippet after a title update, the GitHub contents API after a commit, and raw.githubusercontent
after a push. Each workflow grew its own retry, and each one was fixed only after it bit.

`scripts/yt_verify.py` is that fix once. `verify(read, want, echo=...)` polls the read four times
over about twelve seconds and returns one of three results rather than pass or fail: `matched`,
`no_match`, and `echo_only` — the write's own echo carried the value and the reads never did. The
third is the interesting one, because it means the write landed and the read is behind; it prints a
warning and leaves the run green. Only `no_match` fails.

Measured twice on 25 December on a video nobody watches (DHsDi6Vyp5o, `publicStatsViewable` set
false then true): the first read after each write returned the old value, the second read returned
the new one. That is the lag, in the open, on a status field.

## A check whose input never reaches it passes green (25 December 2026)

`1-yt-desc-readback.yml` declares `prefix_sha256` and `prefix_chars` as dispatch inputs and reads
them in its step — but its `env:` block never passed them through, so `os.environ.get` returned
empty and the prefix check was skipped. A caller who supplied a prefix hash got no check and a green
run.

Both inputs now reach the step, and `prefix_chars` without `prefix_sha256` refuses with
`PREFIX_INPUT_INCOMPLETE`, because a count on its own proves nothing. The rule is the same one the
build lanes already follow: a gate that cannot see its input must refuse, not pass. A guard that
covers the easy half of a problem is worse than no guard, because it produces a clean report.

## Two write routes that report success without doing what was asked (25 December 2026)

The upload page does not always replace a file. Uploading `.github/workflows/yt-status-whole.yml`
over the existing file created `yt-status-whole (2).yml` beside it and left the original untouched;
five earlier uploads the same evening had replaced their targets in place. The page said the file
was taken, and it was — under a different name.

The file editor is not a route for a whole-file write either: pasting an 8,230-byte workflow into it
reported 8,239 characters, and CodeMirror is virtualised, so the document cannot be read back to see
what the nine characters were.

The rule: every upload of an existing path is followed by a head read before anything depends on it,
and a "(2)" in the tree is a failed write, not a new file. A delete followed by an upload under the
now-free name is the route that proved itself, with the window announced before it opens.

## What a check can and cannot prove (25 December 2026)

Two checks that looked like proof and are not. oEmbed returns 200 with a title for a video whose
`embeddable` is false, so it cannot be used to confirm a video is embeddable — read the status.
`captions.list` answers 403 "Request had insufficient authentication scopes" against a token holding
only `https://www.googleapis.com/auth/youtube`, so captions need `youtube.force-ssl`; until the token
carries it, no caption work can be read or written, whatever the upload route allows.

The general shape, again: name what a check reads before trusting what it answers. A 200 is not a
state, and a scope error is not a missing caption.

## A slot is two numbers, and `publishAt` is the UTC one (25 December 2026)

`publishAt` speaks UTC. Cairo is UTC+2 in winter, so a 22:00 Cairo slot is written
`2026-12-25T20:00:00Z` and a 21:00 Cairo slot is `2026-12-25T19:00:00Z`. Film 29 tonight carries
`20:00:00Z`, which publishes at **22:00 Cairo** — two hours later than the number looks.

The error this prevents is quiet: a note that says "20:00" and means Cairo is wrong by two hours,
while the video still publishes on time, so nothing in the system contradicts the note. Film 29 was
described in this lane as "set for 20:00" for part of the evening for exactly that reason; the slot
it had actually held earlier was `18:00:00Z` = 20:00 Cairo, which is where the number came from.

The rule: when a slot is written down, write both numbers — the Z value the API takes and the Cairo
value people work in — and check the sum. 18:00Z is 20:00, 19:00Z is 21:00, 20:00Z is 22:00.

## Three assets that existed as documents and were loaded by nothing (25 December 2026)

The hook bank, the stills library and the motion templates were finished, reviewed and accepted as
documents. None of them was an input to the build. `build_film.py` never opened the hook bank, so the
opening beat's line was typed by hand into the episode; `render.py` never read the stills index, so a
photo beat had nowhere to come from; `moves.json` was never loaded, so the mark on every card was a
hard rounded rectangle at a constant.

It went unnoticed for a simple reason: a document that describes a route looks exactly like a route.
The hook bank listed 44 lines with slot syntax, the stills index listed 42 images with licences, the
motion table listed 7 moves with timings and two anchors. Each read as working, and each was inert.

The test that separates the two is a loading line and an absence. For each asset: the file path, the
line in the build that opens it, and what the build does when the file is not there. An asset that
cannot produce those three answers is a document.

Wiring it also found the library's real defects, which reading had not: three stills were zero bytes
and would have drawn black frames, and three release names were duplicated so the 1956 Real Madrid
slot held a photograph of Abou Trika. A caption would have described a picture of somebody else. Both
were only visible once something tried to open the files by name.

Rules this leaves behind:

- Absence is an error, never a default. A missing hook file, a missing still, a missing anchor and a
  canvas with no anchor all stop the build and name the file or the canvas. None of them falls back.
- One number in one place. The mark's width and position live in `moves.json`; the code reads them and
  holds no constant. A table that describes the truth but is not consulted is a comment.
- A plate is conditional on the frame. On black there is no plate, only the wordmark and the dot; on a
  photograph the feathered plate carries it. Same rule as the caption band: drawn only when there is
  something behind it.
- The digits guard lives in the build, not in the lane that remembers. Any Arabic-Indic numeral in a
  string that gets drawn stops the build and names the beat.

## Digits: EDGE western, بالمصدر Arabic-Indic, and why (26 December 2026)

Not an accident of who typed the hook. EDGE draws western digits on every surface, cards included, and
the build refuses an Arabic-Indic numeral in any string it draws. بالمصدر draws Arabic-Indic on its
cards. Both are deliberate:

- EDGE is football. Football is written in western digits everywhere it is measured: the score, the
  minute, the table, the standings. A 2-1 set as ٢-١ next to a western scoreboard is one number in two
  shapes on one screen.
- بالمصدر is analysis meant to be read, and the Arabic-Indic form sits inside Arabic prose as part of
  it, which is the register its audience is used to.

So there is no single rule to spread. Both rules are **decided, not inferred**: the reason above is the
decision, written down here so the next person does not re-open it. The EDGE rule does not extend to
بالمصدر and the بالمصدر rule does not extend to EDGE, and nobody widens either one on their own reading
of the other brand.
