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
