# A scheduled film needs one status read before its slot

27 December 2026. Written after a scheduled film's flags were first looked at 8 hours
before its slot, by hand, because nothing in the repo looked at them at all.

## The gap

A scheduled film is invisible until it publishes. Between the upload and the slot,
nothing read its status:

- `yt-publish-check` judges slots that have already passed.
- `yt-embeddable` repairs videos that are already public.

So the first look at a scheduled film's `embeddable` and `publicStatsViewable` came after
the film was live. On 27 December that would have been 19:35, five minutes after a film
that could not be embedded was supposed to be cross-posted at 19:31. A film with
`embeddable: false` cannot be posted natively anywhere, and the person who finds out is
whoever is watching the slot, with no time to fix it.

## The fix, in `yt-upload-film.yml`

A step inside the Upload job, right after the scheduling readback and before the scheduled
record is written. It reads the two flags and prints them either way:

    PRESLOT_BEFORE {"embeddable": true, "publicStatsViewable": true}
    PRESLOT_OK video_id=... embeddable=True publicStatsViewable=True

When either is false it repairs instead of refusing, because a red run after the upload
leaves the fix to whoever is watching the slot:

    PRESLOT_REPAIR fields=embeddable sending=containsSyntheticMedia,embeddable,...,publishAt,...
    PRESLOT_ECHO ...
    PRESLOT_AFTER {"embeddable": true, "publicStatsViewable": true}
    PRESLOT_REPAIRED video_id=... fields=embeddable

The repair sends the whole status object it read, with the broken flags set true, so
`publishAt`, `license` and the made-for-kids fields survive. It fails the run only when
the repair itself does not take:

    PRESLOT_REPAIR_FAILED video_id=... still=embeddable

## The caveat that has to travel with it

`videos.list` never returns `containsSyntheticMedia`, so the echo from the write is the
only evidence and a read cannot confirm it. A green `PRESLOT_OK` means the two flags are
set; it says nothing about the disclosure. The repair re-asserts
`containsSyntheticMedia: true` from intent for the same reason: a whole-status PUT that
re-sent only what it could read would clear it.

## What was proven, and how

The block was extracted from the workflow file and run against stubs for the API, so the
code under test is the code in the file:

| case | result |
| --- | --- |
| both flags true | no write, `PRESLOT_OK` |
| `embeddable` false | one PUT, `publishAt` kept, disclosure re-asserted, `PRESLOT_REPAIRED` |
| `publicStatsViewable` false | same, one field |
| both false | one PUT covering both |
| repair does not take | `PRESLOT_REPAIR_FAILED`, run exits 1 |

The real first run of this step is the next scheduled film through `yt-upload-film.yml`.
Until then the manual equivalent is `yt-status-whole` with `confirm=no`, which reads and
prints the same fields without writing (run 22 on 27 December: private, `publishAt`
17:30Z, `embeddable` true, `publicStatsViewable` true).
