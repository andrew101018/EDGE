# The video line

One production line for EDGE and بالمصدر: topic → facts → script → voice → picture →
export → package → publish → legs → report. Every stage writes a file the next stage
reads, and a gate at the end of each stage compares the new part against the parts
already on disk. Written 27 December 2026, after Andrew's «عايز خط انتاج الفيديوهات
تحط فيه مجهود كبير عشان ده أهم مصدر لينا».

## Why it is built this way

The morning of 27 December produced five failures of one shape:

1. a spoken time that disagreed with its own card;
2. a caption that named one thing while the voice named another;
3. a dictionary that disagreed with itself;
4. a title that carried Arabic-Indic digits the brand forbids;
5. a completeness check that ran after the upload instead of before it.

Each part was correct on its own. Nothing compared the parts, so nothing caught the
whole being inconsistent. `docs/one-door-rules.md` names the same shape from a
different direction: a rule enforced on one door is not a rule.

So the line has two properties, and they are the whole design:

- **A gate compares two artefacts.** Never "is this field present" alone: the card
  against the voice, the title against the facts, the upload against the master, the
  published caption against the caption that passed.
- **A gate is only a gate if it fails on the thing it is for.** `--selftest` seeds one
  defect per gate and reports any gate that stayed green (`VACUOUS`). A gate added
  without a negative fixture does not merge.

## The line

```
  intake ──▶ facts ──▶ script ──▶ voice ──▶ picture ──▶ export ──▶ package ──▶ publish ──▶ legs
    │          │         │          │          │           │           │           │          │
  piece.json facts.json beats      audio/*    assets.json durations  captions   publish.json legs
             + evidence  + budget   + measured + licence   + marks    + title    + readback  + reasons
```

| Stage | The lane writes | The gate at the end of it | Codes |
|---|---|---|---|
| 0 intake | `piece.json`: channel, class, slot, pillar, fixture, target | shape, ids, slot is an offset timestamp | G01 |
| 1 facts | `facts.json`: one row per claim, with URL, quote, retrieval time | evidence exists, is fresh, contested claims have two hosts | G02 |
| 2 script | `beats[]` in `piece.json`: line, caption, card, args | every published number is a fact; card = voice; times agree; digits; budget | G03–G07 |
| 3 voice | `audio/A01.wav…`, `audio_duration_s` per beat | voice against script: pace, missing files, the voice lane's numbers | G08 |
| 4 picture | `assets.json` + files | every beat has a licensed asset; real plus generated; no text on photos | G10 |
| 5 export | `durations.json`: master length, beat marks, audio lengths | export against parts: master = marks + overhead; a beat holds its line | G09 |
| 6 package | `captions/*.txt`, title, description, hashtags | title rules, description rules, hashtags, personal identifiers | G11–G13 |
| 7 publish | `publish.json`: id, title, duration, caption hashes, times | the platform's answer against what was approved | G14 |
| 8 legs | `legs{}` in `piece.json` | every leg has an id or a named reason; Telegram within ten minutes | G15 |

Run it:

```
python3 scripts/line_gate.py --job production/jobs/<piece> --stage 1
python3 scripts/line_gate.py --job production/jobs/<piece> --all
python3 scripts/line_gate.py --job production/jobs/<piece> --all --json
python3 scripts/line_gate.py --job production/jobs/<piece> --status   # the next stage to clear
python3 scripts/line_gate.py --make-example /tmp/example     # a clean job to copy (needs ffmpeg)
python3 scripts/line_gate.py --selftest                      # proves each gate can fail
```

Exit 0 clears the stage; exit 1 blocks it and names the gate and the two artefacts that
disagree. `--status` prints the earliest open stage and its first problems, which is the
line the night report carries. Nothing in the harness writes to a platform or the
network: it decides whether a lane may.

## The job directory

One directory per piece, `production/jobs/<channel>-<YYYYMMDD>-<slug>/`:

```
piece.json        the job: channel, class, slot, fixture, target, beats, captions, legs
facts.json        one row per claim: id, claim, value, source, url, retrieved_at, quote
assets.json       one row per file: licence, licence_page, author, subject, generated
audio/A01.wav     one file per beat, named by beat id; a readable WAV, measured by G08
assets/*          stills and clips
master.mp4        the film; probed by G09, not trusted from a record
vertical.mp4      the 9:16 cut when the piece needs one; probed for shape and length
captions/*.txt    one file per platform, exactly the bytes that will be sent
durations.json    written by the build: master_s, overhead_s, beat marks, audio lengths
publish.json      written by the publish lane: video id, title, duration, caption hashes
```

Three rules make the directory worth having:

- **The caption file is the caption.** The platform gets the bytes of `captions/*.txt`,
  and `publish.json` carries their sha256. A caption retyped into a composer is a
  caption that was never gated.
- **The build writes its own marks.** `durations.json` is the build's claim about what
  it produced; the gate checks the master against it and the beats against the voice.
  A build that reports success while dropping a beat fails G09.
- **A skip is a sentence, not a blank.** Every leg has an id or a reason of at least
  twelve characters (`legcheck.py` already enforces this; G15 reads the same rule).

## What each gate catches

| Code | Compares | The failure it exists for |
|---|---|---|
| G01 | piece shape against the schema | a beat with no audio, a slot with no timezone |
| G02 | each fact against its evidence | a source row with no quote: a check that checked nothing |
| G03 | every published number against `facts.json` | a number invented in the script or the title |
| G04 | the card caption against the spoken line | the eye and the ear telling different stories |
| G05 | every clock time against fact times | the spoken 17:00 over a card that says 18:00 |
| G06 | published text against the digit rule | «٢٨» in a title EDGE writes in western digits |
| G07 | narration length against the budget | a beat over 300 chars, which the voice truncates silently |
| G08 | each beat's WAV, measured, against its line and the piece's pace | one clip rendered at the wrong rate, a truncated or missing file |
| G09 | the master file, probed, against the build's marks, the audio and the vertical cut | a dropped beat, a stretched end card, a letterboxed "vertical" |
| G10 | each asset against its licence and the beat | an unlicensed still, a photo declared as carrying text |
| G11 | title against length, clickbait, facts, fixture | a title that promises what the film does not say |
| G12 | description against sources, store link, personal ids | a description missing a source it used, or carrying his handle |
| G13 | hashtags against the set and the platform text | a duplicated tag, a glued `#إيدج#كأس` |
| G14 | the platform's answer against the approved piece | a published title or duration that is not the one gated |
| G15 | the leg table against the six canonical legs | a leg that went missing quietly |

## What the line cannot see

Three things stay with the lane, and the line should not pretend otherwise:

- **Pixels.** G10 reads the asset record. `scripts/frame_proof.py`, `preflight.py` and a
  human look at the frames are what catch a card that is correct in the data and broken
  on the screen.
- **Pronunciation.** G08 measures pace, not sounds. The voice lane's word-by-word
  transcript against the script (26 December) is what catches «هيك المرنوك».
- **Whether a quote says what the claim says.** G02 proves a quote exists and is fresh;
  it cannot read Arabic for you. That is the editor's job, and it is the one job this
  line deliberately leaves human.

## Proof that the gates are gates

`--selftest` builds the clean example, runs every gate, then seeds one defect per gate and
requires that gate to fail. The result on 27 December 2026:

```
SELFTEST clean job: PASS
  G01 beat without audio            FIRED
  G02 fact with no quote            FIRED
  G03 number not in facts           FIRED  (also: G05)
  G04 card says a different name    FIRED
  G05 card time not in facts        FIRED  (also: G03)
  G06 Arabic-Indic digits in title  FIRED  (also: G14)
  G07 narration far over budget     FIRED  (also: G08)
  G08 one beat's audio out of pace  FIRED  (also: G09)
  G09 master longer than its marks  FIRED  (also: G14)
  G10 asset with no licence         FIRED
  G11 title too long                FIRED  (also: G14)
  G12 store link removed            FIRED
  G13 duplicate hashtag             FIRED
  G14 platform title differs        FIRED
  G15 Telegram leg missing          FIRED
SELFTEST vacuous gates: none
```

The same example, seeded with this morning's shapes, one at a time:

| Seeded defect | Gates that fired |
|---|---|
| the voice says 18:00, the card says 17:00 | G03, G04 |
| the card names بيراميدز, the voice names الزمالك | G04 |
| the title carries ٢٨ | G03, G06, G11, G14 |
| the platform title is not the approved one | G14 |
| a 320×180 file uploaded as the vertical cut | G09 |

A gate that never fires in the selftest is reported as `VACUOUS` and fails the selftest.
That is the answer to "several checks passed because they checked nothing": here a check
that checks nothing cannot pass its own test.

## Two profiles, one line

`PROFILES` in `scripts/line_gate.py`:

| | EDGE | بالمصدر |
|---|---|---|
| digits | western only | Arabic-Indic allowed (main's 25 Dec carve-out) |
| description | no source line, store link required | sources required, no store link |
| hashtags | 2–5; lineups carry league + both clubs | 2–5 |
| length | news and analysis, 70 s to 8 min | 3–40 min, one story |

The line is the same; only the profile changes. A rule that differs by channel is a
profile field, not a fork of the harness.

## Cadence and throughput

### EDGE

| Slot (Cairo) | Piece | Gate deadline |
|---|---|---|
| 09:30 | Shorts batch (3–5) | package by 09:15 |
| ~1 h before kick-off | lineup card | publish within 10 min of the sheet |
| 19:30 | daily film: the short film, review or preview, fixed slot, cutoff 19:00 | facts 13:00, script 15:00, voice 17:00, picture 18:00, export 19:00 |
| 21:00 on a match night | the 6–8 minute analysis film (master prompt item 1), in place of the stories/history film | facts 16:30, script 18:00, voice 19:30, picture 20:15, export 20:45 |
| 21:00 otherwise | the scheduled long film | export by 20:30 |
| 12–24 h before a gameweek | FPL episode | facts at publication |
| end of the day | results card | after the last whistle |

**A long film displaced by a match night is not dropped.** When the analysis film takes
21:00, the long film that would have run there takes the next free long slot. A trilogy
film is never quietly lost to a match night.

**The analysis film analyses a match that has finished by 21:00.** If the day's match
finishes after 21:00, its analysis takes the next long slot and 21:00 carries the
scheduled film; a film about a match still in play is not a film.

### بالمصدر

Two films a day, **16:30 and 20:00**. That is the settled cadence, not a trial.

The master prompt's «١٥ سلوت» reads as **7 long + 8 Shorts a week**, and Andrew agreed
to that reading on 27 December 2026. The daily pair is produced in batches (a
research-and-script day, a voice day, an edit day) so a thin news day cannot empty the
slots; a slot with nothing worth publishing is swapped, never padded.

### Settled by Andrew, 27 December 2026

Andrew approved («اوك», relayed by main at 16:52) both recommendations:

1. **EDGE's 19:30 daily film stays the short film.** The 6–8 minute analysis film takes
   the 21:00 slot on a match night, in place of the stories or history film that would
   have run there. On a night with nothing worth analysing, 21:00 belongs to whatever
   long film was scheduled.
2. **بالمصدر keeps two films a day at 16:30 and 20:00.** The master prompt's «15 slots»
   reads as 7 long + 8 shorts.

Nothing in this section is conditional. The gates and deadlines above follow from it.

### The daily shape

From the master prompt's 4.8, the three hours:

```
10 min  scan the day's matches and pick the piece
90 min  facts, script, voice, picture, export (the lane does the work; the gates run at each stage)
30 min  Shorts and reels cut from the same master
20 min  publish, cross-post, first replies
10 min  night report: what shipped, what was held, which gate held it
```

A piece that cannot clear its gate by its deadline is **held and reported**, not
published with a note. That is the same rule as «مفيش فيلم ضعيف بينزل عشان العدد».

### Script length and render cost

Render cost per line, measured 27 Dec 2026 on twenty controlled lines. A line costs 118 s fixed plus 0.63 s per character (correlation 0.93 across seventeen completed lines). Long lines (mean 172 characters) take 227 s and produce 8.0 s of audio; short lines (mean 68.6) take 161 s and produce 4.7 s. So a long line is 1.8x cheaper per character but only 1.2x cheaper per second of delivered audio, and a 15-minute film is 7.1 hours in long lines against 8.5 in short ones, about 17%. Fewer, longer lines are worth having and cost nothing, but they do not move a delivery date. Any older figure of 2.3x is superseded: it came from two points and compared characters to seconds.

Two consequences:

- **The writing rule stands.** The daily six-segment film keeps 130–140 character lines;
  long blocks (37+ lines) keep 150–185. Nothing in this document promises a date saving
  from line length, because the measurement does not support one.
- **A render session is reclaimed at about 60 minutes, so a run is twelve lines and never
  sixteen.** Twelve long lines is 45 minutes with fifteen minutes of slack; a reclaim
  costs the line in flight plus about six minutes of bootstrap. Portugal's 127 lines is
  eleven runs, not eight.

#### A line is 185 base characters or less, and a part is 200 typed characters or less

Two limits, two audiences, different questions:

- **The writing limit: 185 base characters, marks excluded.** Base characters are what the
  voice reads. Tashkeel adds about a third again to the typed string, so a limit counted on
  the typed string is one no fully vocalised Arabic line could meet. This belongs to
  whoever writes the lines.
- **The engine limit: 200 typed characters, marks included.** 188 is the working maximum
  that has rendered clean every time; 200 and over is where the voice invents speech that
  is not in the line. This belongs to the render side, and its split is mechanical.

The evidence: a 410-character part invented speech at 16–18 s and again at 27–34 s in the
same take; split at sentence boundaries into 188, 161 and 59 characters, the same passage
rendered clean. A 306-character part split into 178 and 127 came back clean. Two line sets
in a row arrived at 198–265, which doubled the part count and put a join in every line.

A fully vocalised 185-base-character line is about 245 typed, so it will be split for the
engine limit. That split is mechanical and changes no word; the shape rule below is what
keeps it from damaging the read.

G07 enforces both: 185 base on the line, 200 typed on every part, and 300 typed as the
point where the Space truncates silently.

#### A split ends on a full sentence with a subject

A split boundary is a rule about shape, not length. A 161-character part, well inside every
limit, ended on «ألفين وتمانية، اليابان.» and the voice then invented about twenty seconds
of speech; the tell was **4.8 characters per second** against a band of 12–15. The fix was
not the words: the fragment moved to the front of the next part, where it belonged, and
both parts re-rendered clean at 12.6 and 11.3 cps.

So a split ends on a full sentence with a subject. G07 refuses a continuation part that
starts with a number or a venue fragment, or that is too short to carry a subject, and
refuses a part whose predecessor does not end a sentence. A splitter that counts characters
only reproduces the fault and looks correct in the log.

#### An episode renders inside 2.25 hours

A three-hour working window minus that day's film leaves **2.25 hours** for series work.
Cost is dominated by a fixed charge per part, so the number of parts decides whether an
episode fits; writing style does not.

What 2.25 hours buys is a **range, not a number.** At the measured fit, 8,100 seconds is:

- **33 parts at the 200-character ceiling** — 244 s each, about **6,600 characters**
- **43 parts at the pilot's 116-character average** — 191 s each, about **4,970 characters**

So roughly **33 to 43 parts, or 4,700 to 6,600 characters**, and the shorter the lines the
fewer characters the same 2.25 hours holds. The pilot is the expensive end: 43 parts, 4,970
characters, 2.28 hours, of which 1.41 hours is the fixed cost of starting 43 parts. That is
why it sits on the line rather than under it.

An episode that will not fit is **two days on the calendar, not a squeezed launch.**

## Overrides

A blocked gate stops the publish. An override is a named, logged decision by main,
recorded on the piece with the gate code and the reason; it is never a retry and never
silent. A lane that overrides without recording it has published a piece the line says
is not ready.

## The five failures of 27 December, and where they now stop

| Failure | Gate that stops it now |
|---|---|
| spoken time against its own card | G05 (times against facts) and G04 (caption against line) |
| caption against the spoken name | G04, and G03 for the name's number |
| dictionary against itself | G06/G13 on the output; the dictionary is an input the gates read |
| title against the digit rule | G06, run before the write, not after |
| completeness check after the upload | G14 is a read-back; G01–G13 all run before a byte is sent |

The order matters as much as the checks: **rules run on the input, confirmations run on
the output.** A readback can only prove the write landed; it can never prove the text
was allowed.

## How the line meets the doors that already exist

The line does not replace the repo's tools; it calls them and then compares their
outputs.

| Stage | Existing tool | The line adds |
|---|---|---|
| facts | `scripts/fetch_film_data.py` (ESPN + TheSportsDB, failure counting) | G02: every fact carries a quote and a time |
| script | `scripts/preflight.py`, `scripts/glyph_guard.py` | G03/G04/G05/G07: numbers, speech, times, budget |
| voice | the voice lane's batch (TSV, 300-char limit) | G08: pace and file map, not "the batch ran" |
| picture | `scripts/render.py`, `scripts/lineup.py`, `scripts/thumb.py` | G10: licence and subject per asset |
| export | `scripts/build_film.py` (`build.py`) | G09: master against its own marks |
| package | `scripts/caption_gate.py`, `scripts/numbers_gate.py` | G11–G13: title, description, hashtags |
| publish | `yt-upload-film.yml`, `yt-status-whole.yml`, `tg-post.yml`, `fb-post.yml` | G14: the platform's answer against the approved piece |
| legs | `scripts/legcheck.py` | G15: the same rule, read from the job |

Where a door already enforces a rule (`caption_gate`, `numbers_gate`, `yt_verify`), the
line keeps it and adds the comparison the door cannot make alone. Where two doors do the
same job, both get the rule in the same change — that is `one-door-rules.md`, and it is
the line's standing instruction to whoever lands this.

## The build that ships has to be the build we can read

On 28 December the assets question ended somewhere nobody expected. The hook bank, the
stills library and the motion templates are all read by `scripts/build_film.py` and
`render.py`, and each one is provable the same way: delete the file, run the build, and
it stops naming the missing path. And none of that matters, because no workflow in the
repo runs `scripts/build_film.py` at all, and `yt-upload-film.yml` uploads «from a draft
release asset» — the film arrives as a file that was made somewhere else. The program
that actually produced the films is not in version control. On the day the two were
compared, the repo's build was 10,100 bytes with `resolve_hook()` calling
`assets.load_hooks()`, while the lane's `/workspace/edge-daily/build.py` was 13,308
bytes with no `resolve_hook`, no `assets` import and no hook, stills or motion lookup at
all: a fork, diverged before the wiring landed, with every change of that day on the far
side. So every guarantee we had tested — the asset exists, the asset is licensed, the
asset is read — was a guarantee about a program that does not produce the output, and
any change made on that machine was invisible to review. The fix is not an architecture
preference: put one build in the repo, give it a workflow that runs it, and make the
thing that makes the film the thing we can read.

## The bench

Tools being tried sit beside the line, never inside a gate. `bench/README.md` holds the
rule; `bench/TRIAGE.md` holds the 27 December tool list, one line per tool.

Two entries so far:

- **NotebookLM**, beside stage 1: a quote-supports-claim pass. On its first run it
  flagged a claim that G02 passed — the quote gave a kick-off time, the claim said
  «بعد المغرب» — which is exactly the check the line leaves to the editor.
- **Nano Banana**, beside stage 3: tested against the line's own image action on the same
  prompt and rejected. The in-house action returned a larger file (1440×810 against
  1344×756) in less time, with no browser or crop.

A bench tool may produce an artefact a lane reads. It may not decide whether a piece
ships, and promotion needs three pieces where its output changed something a reader could
see — not one good demo.

## Rollout

**Day 1 — land the line.**
1. `scripts/line_gate.py` and this document into the repo.
2. `production/jobs/` with the generated example (`--make-example`, which needs ffmpeg),
   committed as the template every lane copies.
3. `bench/` with the rule, the triage and the two entries.
4. One line in `MAINTENANCE.md` pointing here.

**Day 2 — wire the doors.**
5. `build_film.py` writes `durations.json` and refuses to exit 0 if `line_gate --stage 4`
   fails.
6. `yt-upload-film.yml` runs `line_gate --stage 6` before the insert and `--stage 7`
   after the read-back.
7. The cross-post lane runs `--stage 8` before it reports a piece done.

**Day 3–7 — prove it on real pieces.**
8. Every piece that ships gets a job directory, including the ones built by hand.
9. The night report carries one line per piece: `CLEAR` or `BLOCKED <codes>`.
10. The first week's review asks one question: which gate fired most, and was it right?

**Acceptance.** A lane that has never seen this repo can take the example job, replace
its parts, run the gates, and know whether the piece may ship. If that is not true, the
line is not finished.



## A film's score is read from a second source, not from the feed the page reads

Set by main on 28 December 2026, after the site lane measured the feed: `leagues-tsdb.json`
refreshes about every fifteen minutes, so a goal can sit wrong on the round page for a
quarter of an hour after it is scored.

That is acceptable for the page. The page labels it honestly — a fixture whose kickoff has
passed without a source score reads «بدأت أو خلصت، النتيجة لسه متحدثتش», and the live label
has a twenty-minute guard — so the reader is told what the page knows, not what it hopes.

It is not acceptable for a film. A film is spoken, uploaded and archived: a score that is
fifteen minutes stale is not a stale label, it is a wrong fact in a voice, on a platform,
in a file nobody re-reads.

**The rule.** No score, scorer or minute in a film comes from `leagues-tsdb.json` or
`pl-tsdb.json`. The facts stage reads the competition's own page or a second outlet
(`scripts/fetch_film_data.py` already reads ESPN and TheSportsDB side by side), and the job
records which source each fact came from, next to the quote and the time G02 already asks
for. A fact that exists only in the site's own feed files is not a film fact yet.

The same rule applies to anything else the site's feeds carry: tables, standings and
scorers in a film are read from the source, never from the copy the page is rendering.

## A short cut from a film keeps its transcript beside it

Set by main on 29 December 2026, after the site lane tried to write companion articles for
five evergreen shorts and could read back only one of them. The short that was an excerpt of
a long film had a YouTube transcript and the article written from it
(`articles/manutd-after-ferguson-no-system.html`) is built on the film's own words. The other
four had no transcript panel at all, no SRT anywhere in the repo's history, and no way to
fetch the audio: `yt-dlp` answers "Sign in to confirm you're not a bot" and the browser's
cookies do not leave the cloud session. A companion written from those titles would have
been writing that invents its subject, so none was written.

**The rule.** A short cut from a film ships with its text, in the same folder as the short:
the SRT the caption step already attaches, or the film's transcript when the caption step has
none. The file is named after the short's video id, so the text can be found from the video
page without a browser session.

**Why it is saved rather than fetched later.** The text already exists at build time — the
film was transcribed to make the captions. Fetching it afterwards costs a browser visit per
video and fails on exactly the shorts that never got captions. Saving it costs one file next
to the mp4.

**Scope.** This applies to shorts cut after today. The shorts already uploaded without a text
stay closed at their size: they get no companion article, and the count of companion pieces
does not grow by writing about them from their titles.

### بالمصدر: the card build and `qa-sheet` (1 January 2027)

The بالمصدر lane's card system now lives on this line: `scripts/balmasdar/build5.py` (the card renderer),
`build5b.py` (split cards), `short5.py` (the vertical cut), and `qa_gate.py` (the gate), with the fonts in
`assets/fonts/` (`IBMPlexSansArabic` Bold/SemiBold/Regular + `IBMPlexSans` Regular). Without those fonts
the cards render as empty boxes, so they are part of the line, not a convenience.

| gate | where | entered at | called from | what it refuses |
|---|---|---|---|---|
| `qa-sheet` | `scripts/balmasdar/qa_gate.py VIDEO [CARDS.tsv]` | this commit | before every upload and after any rebuild; the uploader reads the exit code and ships it with the link | a card standing longer than 15 s, a frame with no readable content (bright-pixel share under 0.4%), silence over 1.5 s at -45 dB |

Exit codes are the contract: `0` PASS, `3` FAIL, **any other code is a run error and is never read as a
pass**. A gate that returns a traceback must not look like a film that passed.

The three thresholds are measured, not assumed. `FROZEN` measures card length because every card in this
format is a still image, so a freeze detector fires on all of them by construction. `BLACK` measures the
share of readable-bright pixels because the design's background is `#0B0A0D` (luma about 4) and the
default 10% luma threshold flagged cards that carry text (c12b and c14b on film 5). `DEAD-AIR` is
`silencedetect` at -45 dB for 1.5 s.

**It refused a film that had already shipped.** بالمصدر film 5 (`2qmbxZByZwQ`) fails on one card: `c11`
stands 16.56 s against a 15 s limit. The film went out before the gate was calibrated. That is a note on
what was published, not a repair: the film is live and stays live. Short 5 (`dVTJPSFdI34`) passes, its
longest card 14.2 s.

## Waiting for a file is a recurring wake, not a single one (1 January 2027)

A one-shot wake that carries a condition is a wake that dies on its first miss: the condition is false at
the fire time, the wake is spent, and the thing it was waiting for - a voice track, a master, a set of
photos, a feed - never gets picked up. Nobody is told, because nothing failed. The lane simply stops.

So every wait on a file or a state in this line is one of these two, never a single timed wake:

- **A recurring wake with a trigger** (every 60-90 minutes), whose trigger is the condition itself. Each
  fire that does not match is skipped silently; the wait survives until the file appears.
- **Or a recurring wake with a trigger, plus a separate one-shot** on top of it as a deadline reminder.
  The one-shot is allowed to be missed; the recurring one underneath is what actually waits.

The trigger is written as a state, not an action: "the voice track for episode 20261231 exists", not
"check for the voice". A wake that wakes on a schedule and asks a question is a reminder; a wake that
wakes when the answer changes is a wait.

Where this bites: the trilogy films waiting on a voice track (Argentina), Portugal on 6 January, the daily
film waiting on its voice files before the 19:30 build, and بالمصدر waiting on its own voice. Each of
those is a wait on a file, so each is a recurring wake with a trigger - a single timed wake there is a
film that never gets made and a lane that looks idle.

**A recurring wake on an impossible condition is worse than no wake at all.** It looks like a lane that is
waiting, and it waits forever. Three rules make the wait real:

1. **Delivery is a message through main, not a path.** `/downloads` is not shared between agents: each one
   has its own, and a file crosses only as an attachment on a message. A file produced in one lane and
   needed in another goes **through main as an attachment** - not as a path on a disk, and not as a direct
   message between two lanes, because a task agent can only message its parent. The path belongs to the
   environment that wrote it, not to the work.
2. **The trigger names a shared surface, never another agent's disk.** A condition may point at a file in
   the repo (`media/yt-uploads-list.json`), at any published or shared surface (the repo, Drive, YouTube,
   Telegram, an API), or at a file in the waiting agent's own environment. It may **not** point at another
   agent's `/downloads` or at any path inside another agent's private environment. In one line: a file any
   agent can read is a shared surface; a file sitting in one agent's environment belongs to that agent
   alone.

   For a file handed from one lane to another the trigger is the receipt: "main sent the attachment", not
   "a message from any agent" and not "the file exists at /downloads/...".

   Because main is the crossing point, a long wait needs a wake at main too: a file that reaches main and
   sits there is a film that never gets made. The receiving lane's wake covers the handover, main's wake
   covers the file that arrived and was not passed on.
3. **Verify content, not the name.** A file's name changes between machines and between runs. What proves
   it is the right file is inside it: the duration, the sample rate, the number of rows in `points.tsv`.

The real case, 1 January 2027: بالمصدر's film 6 waited on a wake watching `/downloads/balmasdar-tts`, a
directory in a different agent's environment. The voice was written there and could never appear here, so
the film would have waited for ever while the lane looked busy. The wake was removed.

## A film ships with its cross-post clip, or it does not schedule (2 January 2027)

Andrew's film `pY40CCNfLNQ` (قمة الرياض) was scheduled for 20:00 on 2 January with **no cross-post clip
anywhere**. The releases API settles it: across the last thirty releases, zero assets match `crosspost*`,
including `edge-daily-20270101`, which carries fourteen assets - master in three parts, the 720p copy, the
short, two thumbs, the SRT, provenance - and not one clip. The film would have gone out on YouTube and
nowhere else, and the cross-post would have broken without a sound, because nothing in the line had ever
asked for the file.

**The clip is a build output, on the same release as the master.** Not a later cut, not a hand edit, not a
nice-to-have when there is time.

| | |
|---|---|
| name | `crosspost_<tag>.mp4`, `<tag>` being the film's own release tag (`crosspost_20270102.mp4`) |
| where | the release directory, next to the master; uploaded on the same release |
| shape | vertical 9:16, **30-60 s**, cut from the strongest moment of the film, the master's own audio |
| who writes it | the build (`scripts/build_film.py`), in the same run as the master |

The name is fixed because every lane reads it by that name: the release gate, the cross-post lane and the
Facebook and Telegram posters all look for the `crosspost_` prefix and nothing else. A clip called
`vertical_20270102.mp4` is a clip no lane finds.

**The gate throws; it does not warn.** `scripts/release_gate.py` carries a `crosspost` role for kinds
`daily` and `film`. The scheduling step runs it against the release that is about to be scheduled:

```
python3 scripts/release_gate.py --from-api <tag> --kind film     # before publishAt is set
```

Exit 0 and the film schedules. Anything else and the film **does not schedule**, and the gate names the
film it is refusing:

```
RELEASE GATE: edge-daily-20270101 (2027-01-02T02:59:31Z, 14 assets): 1 asset(s) missing or unusable: crosspost
RELEASE GATE: edge-daily-20270101 (2027-01-02T02:59:31Z, 14 assets) DOES NOT SCHEDULE: its crosspost_<tag>.mp4 is missing or unusable
```

A warning is what we had: the lane prints it, the schedule goes on, and the film ships without its clip.
The gate is the door, so it exits non-zero and the lane reports the film by name.

### Proof the clip gate fails when it should

Run on 2 January 2027, each case a real file:

| seeded | the gate's line | exit |
|---|---|---|
| no clip in the directory | `DOES NOT SCHEDULE: its crosspost_<tag>.mp4 is missing or unusable` | 1 |
| `edge-daily-20270101`, read from the API | the same line, naming the tag | 1 |
| a 1920×1080 clip | `is 1920x1080, and the cross-post clip is vertical` | 1 |
| a 12 s vertical clip | `is 12.0s, and the cross-post clip is 30-60s` | 1 |
| a 95 s vertical clip | `is 95.0s, and the cross-post clip is 30-60s` | 1 |
| a 1080×1920 40 s clip | `all 5 assets present and usable` | 0 |

A clip that is present and wrong is as refused as a clip that is absent: a landscape "vertical" is the
same failure as no file at all, one release later.

### The same gate stopped calling the 720p copy the master

Found while proving the above, and it matters more than the clip: `edge-daily-20270101` carries no whole
master, only `master_20270101.mp4.part1..3`. The master role matched the only whole mp4 in the release,
`master_20270101_720p.mp4`, and said **ok** - the gate was checking the upload copy and reporting the film.
Any `--expect-duration` or `--expect-sha256` run against that release measured the 720p and called it the
master.

Two changes:

- **A name the 720p role owns is not the master.** The master role drops candidates the 720p role matches.
- **A split master is named as split.** `master_<date>.mp4.part1..N` is reported as
  `part1..N (split: not checked as one file)`; the parts must be numbered without a gap and each must carry
  bytes. Seeded proof: parts 1, 2, 4 → `parts 1,2,4, and 3 is missing`, exit 1; a 0-byte part →
  `master_20270102.mp4.part2 is 0 bytes`, exit 1; the same set repaired → `all 5 assets present and usable`,
  exit 0.

The lesson is the line's own: the gate compared the file it found against the name it expected, and never
asked whether that file was the thing it claimed to be.

### The clip has a producer: `scripts/crosspost.py` (2 January 2027)

A gate that refuses a file nobody makes is a film that never ships. So the clip is built, not asked for:

```
python3 scripts/crosspost.py master_20270102.mp4 --vertical vertical_20270102.mp4
python3 scripts/crosspost.py film.mp4 --tag 20270102 --seconds 45 --start 62.5
python3 scripts/crosspost.py master_20270102.mp4 --check-only     # can a clip be cut from this film?
```

`build_film.py` calls it in `_main()` right after the vertical cut, so a build that produces a master and
a vertical also produces `crosspost_<tag>.mp4` beside them, and prints the line
`crosspost <path>: 45.0s from 129.0s, 1080x1920`.

**The clip is cut from the film's own 9:16 cut, never cropped from the master.** Measured on the real
film `edge-daily-20270101` before this line was written: a 9:16 crop of the 720p master sliced the
burned-in caption in half at both edges (`أربعة صفر على الرياض، وده رابع ماتش على` with both ends cut) and
cut the card's own text (`الهلال يستحوذ وبيني` losing its right edge). The same window cut from
`vertical_20270101.mp4` carries the header, the full card and all three caption lines. A crop that slices
captions still passes a shape check, which is why the script refuses the master path by default and
`--crop-master` has to be asked for by name.

**The strongest moment is measured, not chosen.** The loudest `--seconds`-long window of the film's own
audio, in 1-second RMS bins, pure stdlib: deterministic, no model, no opinion. On `20270101` that window
starts at 129.0 s of 368.7 s. The start can be overridden with `--start`.

**The producer refuses to write a clip the gate would refuse.** A film shorter than 30 s has no clip, and
the script says so instead of writing a 26-second file. Every clip it writes is re-probed before it
returns: 30-60 s, portrait, faststart, audible, and it exits non-zero naming what failed otherwise.

When the build cannot cut the clip it fails and **keeps the master**: the master is the expensive
artefact and the clip is one command to cut again. The film does not schedule until the clip exists.

### The gate now proves itself: `--selftest`

`python3 scripts/release_gate.py --selftest` builds a clean release with ffmpeg, removes one asset at a
time, seeds a landscape clip, a 12 s clip, a split master and a split master with a gap, and requires the
gate to fail on each:

```
RELEASE GATE SELFTEST
  clean release              PASS
  master missing             FIRED
  720p missing               FIRED
  srt missing                FIRED
  thumb missing              FIRED
  crosspost missing          FIRED
  crosspost landscape        FIRED
  crosspost 12s              FIRED
  split master               FIRED
  split master with a gap    FIRED
RELEASE GATE SELFTEST vacuous: none
```

It is not a test that can pass while the gate is broken: three deliberate mutations were run against it,
and each was named. Making `check_clip()` return nothing → `VACUOUS: crosspost landscape, crosspost 12s`.
Letting the master role accept the 720p again → `VACUOUS: split master, split master with a gap`. Deleting
the `crosspost` role from the daily spec → `VACUOUS: crosspost missing, crosspost landscape, crosspost
12s`. `build-contract.yml` runs it on every push that can change the film.

### What this changes for tonight's film

`1-release-fill.yml` and `3-release-from-file.yml` already run the gate, and the `crosspost` role is part
of the `daily` and `film` kinds. So from this commit:

- a daily film **cannot create its release** without a `crosspost_<tag>.mp4` in the assets directory;
- a release that exists without one **fails its fill job** and **does not schedule**;
- the master is never deleted by this: it stays in the lane and in the release, and one command cuts the
  clip from the vertical.

## A dispatch field that reverts is a run that proves nothing (2 January 2027)

The scheduling door was tested by dispatching `yt-upload-film.yml` by hand, and the first green-case run
came back red at **"Join split parts"** — a step four steps before the door. The cause was not the film and
not the gate: the dispatch dialog's inputs had reverted to their defaults between filling them and pressing
**Run workflow**, so the run went out with `mode=upload` and the default `asset_name` instead of
`mode=check` and the release under test.

Two rules follow, and they apply to every hand-dispatched run in this line:

- **Read the field back before submitting.** A fill that reports `filled: true` proves the field took the
  value at that moment, not that it still holds it after the dialog re-renders. Read the page, see the
  value, then press Run.
- **A red run whose failing step is not the step you meant to test is not evidence.** The red run that
  proved the clip door is 53280953155: step 9 success, **step 10 failure, step 11 skipped**. A red run that
  dies at "Join split parts" says nothing about the door and must not be reported as if it did.

The two runs that settled it, both on branch `crosspost-gate` and then on `main`:

| | release | steps 9 / 10 / 11 | job |
|---|---|---|---|
| red | `edge-daily-20270101`, no clip | success / **failure** / skipped | failure |
| green | `crosspost-gate-test`, clip + 720p | success / **success** / skipped | success |

The same trap in one line: a gate tested through a form is tested through the form's state, so check the
state, not the click.

### A guard that is not in the file is not a guard (2 January 2027)

The same morning, the same shape, one step further in. `build_film.py` was uploaded to `main` whole, from a
copy made minutes earlier, and that copy did not carry the site lane's newest work: `crop_record` was gone
and `FPS` was back to `25`. The file looked like a normal commit and its own contract tests ran; the guard
that the other lane had just added was simply not in the file any more, so nothing could fail on it. The
build-contract run went red three minutes later on `crop decision real`, and the run that reported it was
the film build, not the change.

So the rule, named the same way as the form rule above: **a guard that is not in the file is not a guard.**
Uploading a whole file from a local copy is how a guard disappears without a single failing test, because
deleting a check looks exactly like never having had one.

What follows, for every file this line shares with another lane:

- **Read the file from `origin` in the same minute you upload it**, never from a local copy, and diff your
  version against it before the upload. If the diff removes a `def`, a `class`, or a named contract that
  you did not mean to remove, stop.
- **The site lane's `scripts/revert_guard.py` belongs in this workflow as soon as it lands.** It fails a
  commit that drops a `def`/`class`/contract name present in the merge base, unless the commit message
  carries `revert:` or `remove:`. That is the mechanical version of this paragraph.
- **The mutation job is what caught it.** `build-contract` was green on the file that had lost the guard and
  only the mutation run (a deliberate defect seeded against the guards) turned red. A guard suite that has
  never been mutated is a suite that cannot tell "absent" from "passing".

## The native short has a cutter, and "strongest" is a number (2 January 2027)

The native cross-post for a film longer than three minutes is a **short**, not a downscaled master: a 720p
at 170 kbps is a file to store, not a thing to watch. That decision left a hole nobody had filled - the
film lane's `make_short.py` is zero bytes and is not in this repo at all - so a film could pass every gate
and still ship with no native cross-post. `scripts/short.py` is the cutter.

```
python3 scripts/short.py master_20270102.mp4 --vertical vertical_20270102.mp4 --tag edge-daily-20270102
python3 scripts/short.py master_20270102.mp4 --explain     # the window it would pick, and why
```

It writes `short_<tag>.mp4` (vertical 1080x1920, 30-60 s, faststart) and the build calls it in `_main()`
after the vertical cut, so a build that makes a master makes the short. **The gate accepts either name**:
`crosspost_<tag>.mp4` or `short_<tag>.mp4`, one required artifact with two accepted names, because the short
is the same thing done better. The beat-cut short is what the build emits.

### How "the strongest" is decided

A score has to be a number someone else can recompute, so this is the whole rule:

1. **Candidate windows are beat boundaries.** The build writes `master_<tag>.json` with every beat's start
   and duration; a window runs from one beat's start to another beat's end, so the short opens on a beat and
   closes on a beat, never mid-sentence and never on half a caption. Windows outside 30-60 s are dropped.
2. **A window with a photograph beats a window of cards.** The marks say which beats are photographs
   (`"card": "photo"`), and the first cut of this rule chose four cards in a row: the frames came back with a
   title at the top, a caption at the bottom, and **the middle of the phone screen empty**. That is the
   long-film style holding the open, not a short - the short is what carries reach. So windows are ranked in
   tiers: a window whose **first three seconds carry a photograph** first, then a window with a photograph
   anywhere, then the rest - and only inside a tier does loudness decide. A film with no photographs has no
   tiers and falls back to loudness, and the JSON says `"photos_in_film": 0` so the log never implies a
   photograph was available.
3. **The score is measured loudness.** Mean RMS of the film's own audio in 1-second bins, over each
   candidate window, read from the same vertical cut the short is taken from. Loudest wins inside its tier;
   the runner-up of the same tier is printed beside it so a near-tie is visible instead of hidden.
4. **No marks, no claim.** Without `master_<tag>.json` there are no beat boundaries, so it falls back to the
   loudest 45 s window and says `"selection": "loudest window (no marks)"`. It never claims to have cut on
   beats it could not read.

Measured on the real film `20270101` (51 beats, 368.7 s, 187 candidate windows, 2 of them photographs):

| rule | window | score | what the frames showed |
|---|---|---|---|
| loudness only (first cut) | start 128.01 s, 47.37 s, beats 17-23 | 3539.1 (runner-up 3537.0) | four cards, **middle of the screen empty** |
| photographs first (now) | start 208.01 s, 34.07 s, beats 29-32 | 3488.0 (runner-up 3485.3) | opens on the Elland Road photograph with its credit, closes on a full stat card |

Both ends were looked at, not inferred. The photograph tier costs 51 points of loudness out of 3539 and buys
a first three seconds that is a picture instead of a black rectangle.

`--start` and `--seconds` override the choice for the day the measurement and the editor disagree, and the
JSON records `"chosen by hand"` so the log never confuses a decision with a measurement.
