# legcheck — a piece is not finished until every leg is accounted for

The post log is a set of per-platform reads, so a leg that was never in the dispatch list looks
exactly like a piece that simply had fewer platforms. On 25 Dec the فيلم 29 teaser went to TikTok,
Instagram, Facebook and Threads and never to YouTube, and nothing recorded the absence: the log had
no YouTube row at all, not even a MISSING one. This tool exists so that absence has to be named.

## Use it at publication, not afterwards

    python3 legcheck.py open  --piece edge-20261225-film29-teaser --date 2026-12-25 --title "..."
    python3 legcheck.py set   --piece ID --platform youtube  --id POSTID
    python3 legcheck.py skip  --piece ID --platform youtube  --reason "why this leg does not exist"
    python3 legcheck.py check --piece ID          # exit 1 while any leg is unaccounted for
    python3 legcheck.py audit                     # every piece with an unaccounted leg
    python3 legcheck.py md    --piece ID          # a table for the handover

Canonical legs: telegram, youtube, instagram, facebook, threads, tiktok. A piece opens with all six
unless `--platforms` narrows it, and narrowing it is itself a recorded decision.

`skip` refuses a reason shorter than twelve characters. An unnamed exemption is the thing this
exists to stop: «n/a» is how a missing leg hides.

## Where the legs are stored

The store defaults to `store/` beside the script. Set `LEGCHECK_STORE` to point it somewhere else —
the publishing lane points it at its own log directory so that recording a leg is not a repo write:

    LEGCHECK_STORE=/path/to/legs python3 legcheck.py set --piece ID --platform youtube --id POSTID

## The piece id

Titles drift between platforms (the same piece is «فيلم 29 — صفر صفر في أوليمبي» on Instagram and
«فيلم 29 — تيزر» on TikTok), so the checklist is keyed on an id the lane assigns, of the form
`edge-YYYYMMDD-slug`. Until the log carries that id on every row, this store is the only place the
legs of one piece are bound together.

## Two publication rules that come with it

1. The TikTok description carries the YouTube link. That makes the YouTube leg visible from the post
   itself instead of only from a cross-post table the next morning.
2. Every YouTube upload gets its Telegram link within ten minutes, with the Telegram id on the same
   row as the video id (already the rule in docs/cross-post-rules.md; the checklist enforces it).

## What it cannot do

It records and refuses; it cannot see the platforms. A lane that publishes without calling it leaves
no trace, which is why `open` belongs in the dispatch step next to the file handoff.
