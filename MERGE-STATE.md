# Merge state (daily film guards -> the wired build)

**REBASED ONTO origin/main (31 Dec, 08:11).** `git fetch` moved main by 1021 commits; the branch is
now `d430cb26` directly on `origin/main` (0 behind, 1 ahead). Main had changed only
`scripts/build_film.py` since the fork point (+58 lines: `check_pairing` and `assert_faststart`), and
render/vertical/preflight were untouched, so the resolution was: this branch's file, plus main's
`check_pairing` (called before and after the build), `assert_faststart` (called after the concat and
again after the loudness pass, because that pass rewrites the file).

**Defect found in the merge:** `assert_faststart` was defined after the `if __name__ == "__main__"`
block, so the build called it before it existed - `NameError: name 'assert_faststart' is not defined`
on the first merged run. The entry point is now the last thing in the file.

**Measured on the merged code, from scratch:** 82.75 s, 13,407,618 bytes, duration gate 82.72 vs
82.67, **-16.0 LUFS**, `ATOM ORDER ftyp moov free mdat` / `FASTSTART OK` before and after the
loudness pass, `PAIRING_SKIPPED` before and after the build (the daily episode has no
photo_slots.json). **8 of 8 tests, exit 0.** The numbers did not move from yesterday's branch build.

**REBASE FIRST (30 Dec, 23:07).** `git fetch origin main` shows this clone was cut from an **old
main**: origin/main is **958 commits ahead**, and main's `scripts/build_film.py` carries
`check_pairing` (line 183) and `assert_faststart` (line 264, from `d35a98ac`) that this branch's
version does not have. **A branch built on an old main is a second copy of the repo, not a merge.**
The commit below is therefore **not mergeable as it stands** - the site lane's `git am` failed on
exactly this.

Plan for the morning, in order:
1. `git fetch origin main && git rebase origin/main`. Conflicts in `build_film.py` are expected.
2. Resolve `build_film.py` **from main's file, not from this branch's**: keep `check_pairing` and
   `assert_faststart` and their call sites, then add on top - constants (`PUSH` 0.06, `GRID` 0.6667,
   `LEAD`/`TRAIL` 0.30, `HOLD_EPS` 0.5, `REFRAME_MIN` 0.5, `TITLE_MAX_CARDS` 2,
   `TITLE_MAX_SECONDS` 15), helpers (`snap_up`, `load_points`, `points_for`, `bar_label`,
   `beat_seconds`, `frames_of`, `frame_diff`, `first_frame`, `section_guard`, `title_guard`,
   `hold_guard`, `same_picture_guard`, `loudnorm_two_pass`, `loudness_target`), the `part()` changes
   (points timing, bar, push), the `build()` changes (`only`/`work`/`reuse`, identity file, gates,
   marks with bar and crop), and the `_main()` CLI (`--work`, `--vertical`, `--beats`). Never "take
   both sides" of a conflict - that leaves undefined names, which is what stopped the push.
3. Rebuild from scratch on the merged code and **re-measure**: 82.75 s / -16.0 LUFS / 8-of-8 are
   numbers for this branch's file, not for the merged one.
4. One clean patch, then hand it to the site lane.

**Commit `51cff08c`** (now `a2a7381d`) - local only. This lane has no GitHub credentials (`gh` not logged in, no token
in the environment, no credential file), so the commit has not been pushed to `andrew101018/EDGE`.
A patch of it is attached to the report to main: `merge-51cff08c.patch`.

Updated: 30 Dec 2026, 19:50 EET.

## Landed in the working tree (NOT committed)

- `scripts/render.py` — **replaced with the fork's renderer** (has `opening`, `photo_bg`, `_guard_credit`,
  `_box`/`check_layout`, `set_bar`/`_topbar`). Caption accent moved to the leading (right) edge.
- `scripts/vertical.py` — **replaced with the fork's**, plus `set_bar`/`_topbar` at measured vertical
  coordinates: count right-aligned at (1010, 86), rule 96..984 at y=124 (mark box ends at 108),
  label at (890, 86). Caption accent moved to the right edge.
- `scripts/loudness.py` — NEW (copied from the fork). LONG_FILM -16, SHORT_REEL -14, TOLERANCE 1.0.
- `scripts/build_film.py` — guards ported:
  - `points.tsv` per clip dir, `LEAD`/`TRAIL` 0.30, **no fallback: a missing row fails the build**;
  - durations snap up to the 90 BPM grid (0.6667);
  - work dir identity from `episode.txt` (slug|beats|kind);
  - reuse check: audio ±0.05 s **and** frames ±1; **a part with no sidecar is rebuilt, not reused**;
  - duration gate before the master is written;
  - two-pass loudnorm with a gate that **fails closed** at ±1 LU;
  - `still()` adapter: `still_id` resolves through the stills index, `args.photo`+`licence` pass through.
- `shared/rules_gate.py`, `scripts/tests/test_build_contract.py` — present, uncommitted.
- `scripts/render.py` imports `assets` no more; `build_film.py` still calls `assets.motion()` and
  `assets.load_stills()` (harmless, kept for the stills index path).

## Proven in this run (19:51)

- `preflight.check_episode` now delegates to `B.still` instead of keeping its own copy of the draw
  logic (the copy passed `lines_type` straight to a card and resolved photos by an older rule):
  **10 beats drawn clean** on `episode_20261230A.json`.
- The wired build ran a real range: `--beats 1-3` drew and encoded three parts with the rules gate,
  preflight, points timing (`7.33 s = 11 beats`, `5.33 s = 8`, `13.33 s = 20`) and wrote a sidecar per
  part. Frame pulled from `sp01.mp4`: bar "1/10" top right, rule, mark, the opening question over the
  Emirates photograph, caption band with the accent on the right.
- The episode must run with **absolute paths** (photos, voice30): `assets.motion()` needs the repo's
  `assets/` tree, so the build runs from `/workspace/edge-check`, not from the fork's directory.

## Guards added after the 30 December measurement (19:55)

- `hold_guard`: beat 1 (or any `opening` card) must be held still. Measured as the **mean absolute
  difference between the clip's first and last frame** in 0-255 grey, not a hash: two encodes of one
  still never hash equal (compression noise). The wired build measures **0.038**; the published film's
  pushed opening measured **15.7**. `HOLD_EPS = 0.5` sits between them. Fails the build.
- `reframe_guard`: each card must open on a frame that differs from the previous card's opening frame.
  `REFRAME_MIN = 4.0` (published film's closest pair 7.1; the failure case in card-rules.md was 1.19).
  Measured on tonight's episode through the wired build: **29.3** and **22.1**. Fails the build.
- `title_guard`: one heading may not run more than **2 cards or 15 s** (main's numbers, 30 Dec). It
  reads the beat's `section` first, then the card's `args.title`. Fires as a SystemExit.
  **Gap found:** tonight's episode carries no per-beat `section`, so the 22.7 s "آخر نص ساعة" run has
  no field to measure. `bar_label()` now takes the beat's `section`, so an episode that records its
  segments is both drawn and checked; `episode_20261230A.json` needs its sections added (7-9 =
  "آخر نص ساعة") before it can be judged by this rule.

## Every gate shown refusing its own case (30 Dec, 22:51)

| gate | case it was given | result |
|---|---|---|
| `section_guard` | `episode_20261230A.json` (no `section` on any beat) | **exit 1** - "10 of 10 beats carry no section (first: beat 1)" |
| `reframe_guard` | a two-beat episode with the same card twice | **exit 1** - "beat 02 opens on the previous card's framing: difference 0.01, floor 4.00" |
| `hold_guard` | the published film's opening (first 7.36 s of `master_20261230.mp4`) | **refused** - frame difference 29.33 against a 0.50 limit |
| `title_guard` | 3 consecutive beats sharing `section: "آخر نص ساعة"` | **SystemExit** - "runs on 3 cards (7,8,9) for 31.3s, limit 2 cards and 15s" |
| `rules_gate` | the pinned canonical file | passes at 15999 bytes / 57562593… |

`hold_guard` measures 29.33 where the docs lane's review measured 15.7 on the same opening: different
metrics (mean absolute difference over the beat versus theirs), same verdict. Both far above the floor.

**Consequence:** `episode_20261230A.json` no longer builds - it has no sections. Rebuilding it for the
comparison needs the sections written into the episode first (7-9 = "آخر نص ساعة"), and with them the
title guard refuses it too, which is the correct verdict on that script.

## Test suite: 8 tests, exit 0 (30 Dec, 22:52)

`python3 scripts/tests/test_build_contract.py <master> <marks.json> <episode.json>` ->
no black / every beat marked / crop decided / bar present / section guard / title guard /
hold guard / reframe guard: **8 PASS, exit 0**.

**A defect the test caught in the guard itself:** with `REFRAME_MIN = 4.0`, two cards of the same
template carrying different text measured **1.06** and were refused - a good film failing a test.
The floor is now **0.5**, between "the same picture" (0.01) and "a different picture" (1.06+).
This measure reads the whole frame, so it catches *the same picture twice* and **cannot** judge
*the same framing* - that needs the photo's crop/scale, not a frame difference.

## Next steps

1. Full wired build of `/workspace/edge-daily/episode_20261230A.json` (both renderers) into a work dir:
   `python3 scripts/build_film.py episode.json out/master.mp4 --work DIR` (run from the episode's dir so
   `photos/` and `voice30/` resolve). Expect preflight to draw all 10 beats first.
2. Run `scripts/tests/test_build_contract.py out/master_YYYYMMDD.mp4 out/master_YYYYMMDD.json episode.json`
   — four tests must pass.
3. Compare the rebuilt film against the shipped master (`8c8f5d36…`, 83.42 s) and the vertical
   (`f6faaec8…`) and report any difference rather than silently accepting it.
4. Commit everything in one commit, tests included (main's point 3), then send main the commit hash,
   the before/after and the test output.

## Known risks

- `preflight.py` imports `render`; the swapped renderer changes card signatures for photos
  (`photo=`/`licence=`/`credit=` instead of `path=`). `still()` maps them; check `preflight.py` too.
- The vertical cut has no hooks/entrance frames in the repo build; the fork's build had them. Not
  ported yet.

## How this landed on `main` (31 December 2026)

The patch reached `main` through the **web upload door** (github.com/andrew101018/EDGE/upload),
not through `git push`: the site lane holds no git token, so a real `git push` is impossible from
there (`could not read Username for 'https://github.com'`). The door commits **one folder at a
time**, so the single logical change became **three commits**:

- `74dc2122` — `scripts/` (build_film.py, loudness.py, preflight.py, render.py, vertical.py)
- `c8a4bf0a` — `scripts/tests/` (test_build_contract.py)
- `232c86b7` — the root (MERGE-STATE.md, video-pipeline-notes.md)

**This split is a known constraint, not an unfinished merge.** Nothing is missing because of it.
Whoever reads the history tomorrow should not go looking for a fourth commit or a lost file.

Verified after the push on a clean clone of `origin/main` at `232c86b7`: every one of the eight
files matches the patched copy by sha256, `py_compile` passes on all seven Python files,
`shared/rules_gate.py` imports and exposes `CANONICAL_SHA256` and `check`, the bidi check reports
98 pages clean, the sitemap tests pass (6), and every feed-gate case passes. Pages deployed from
that commit (build #6901, completed successfully).

The first patch offered (from the film lane, `a2a7381d`) was refused: it had been cut from an
older `main` that did not yet carry `check_pairing` and `assert_faststart`, so `build_film.py`
conflicted in three hunks. It was aborted, nothing was resolved by hand, and the lane re-cut the
patch on top of current `main`.

## A gate measured by the thing it measures is not a gate (31 Dec, review)

The duration gate compared `sum(beat_seconds())` with `sum(beat_seconds())`: both sides came out of the
same function, so it could only prove the loop ran. It is now `duration_gate(master, parts)`:
`dur_of(master)` against `sum(dur_of(part))` - ffprobe on both sides, nothing computed by the code that
produced the other side. Tolerance 0.25 s, and the master is deleted when it fails.

Shown refusing: a master cut to 5.10 s against 8.00 s of parts (`duration gate: the master is 5.10s but
its 2 parts are 8.00s`), and a master against one part instead of two. Shown accepting with the check
removed: the same 5.10 s file passed and stayed on disk.

Audit of the rest of `build_film.py` for the same pattern:

| comparison | sides | verdict |
|---|---|---|
| `duration_gate` | `dur_of(master)` vs `sum(dur_of(part))` | independent (files) |
| reuse check | `dur_of(existing)` vs `beat_seconds(b)` | independent (file vs computed) |
| reuse frames | `frames_of(existing)` vs `round(want*FPS)` | independent (file vs computed) |
| `loudnorm_two_pass` | measured `I` from the written file vs `loudness.TOLERANCE` | independent |
| `hold_guard` / `same_picture_guard` | frame differences from the encoded parts vs a floor | independent |
| `title_guard` | `sum(beat_seconds())` vs `TITLE_MAX_SECONDS` | independent (computed vs constant) |
| `points.tsv` timing | `pts["speech"]` from the file vs nothing | now refuses when the row is absent |

Rule: if both sides of a check are produced by the same function, the check is a print statement with a
raise attached. Find the file or the constant that makes one side independent.

Also fixed in the same review: `points.tsv` missing or a missing row now raises instead of timing the
beat as `dur_of(audio) + PAD` (a plausible number is worse than a missing one); an unmeasurable or
silent track (`input_i = -inf`) now raises instead of leaving the mix as it was; and `build()` runs
`scripts/tests/test_build_contract.py` and deletes the master and its json when a test fails.

## Two copies of a rule are two rules (31 Dec)

`_guard_credit` existed in `render.py` and again in `vertical.py`. The copy had already lost a clause:
its refusal said "is not one this film may use" where the original said "(PD, CC0 or CC BY only)". A
week, one copy, one constraint gone, nobody noticed - because nothing compares the two.

Rule: a check that decides what may be published lives in one function, and every surface imports it.
If a second copy is unavoidable, a test compares the copies; otherwise the copy is the one that runs.

Done here: `render.guard_credit` is the single entry point, `vertical.py` imports it and its copy is
deleted. Two defects fell out of doing it:

1. `vertical.photo()` never passed `licence` to `base()`, and `base()` is the one that checks - so every
   licensed photo on the vertical cut was refused with "no licence recorded". The vertical could not
   draw a licensed photograph at all. Now forwarded: CC BY + credit accepted, CC BY without a credit
   refused, CC0 with a credit refused, share-alike refused, no licence refused.
2. `scripts/lineup.py` had no licence check in any form - `licence` appeared only in a comment. A CC BY
   photo was fetched over http and inlined into the card with no question (`lineup.marker()` returns
   the data URI). It now reports every player photo's licence and has `--strict-licence`, which refuses.
   The payload has no licence field yet, so the refusal is off until the field is filled in: a gate that
   stops every lineup card on a working day is not a licence fix, it is an outage.

The field the card needs: `licence` and `credit` per player, taken from `assets/stills/index.json`
(`licence`, `author`, `licence_url`, `page`, `cleared_by`), resolved by `still` reference rather than a
bare URL. `assets.load_stills()` already refuses any index entry with no licence.

## A check that refuses the right thing and accepts the wrong one (31 Dec)

The vertical cut's licence guard ran twice: once in `photo()` with the licence, once inside `base()`
without it, because `photo()` never passed `licence` on. The result was not a missing check. It was a
check that refused every licensed photograph ("no licence recorded") and accepted the one thing it
should have refused - a card whose licence nobody had recorded at all, since that path never carried
the field either.

A gate that fails open is the usual worry. This one failed in both directions at once, and it looked
like a strict gate from the outside: every honest photo bounced, so nobody got as far as the dishonest
one. When a gate refuses something that is plainly correct, the gate is broken - not the input.

Shown after the fix, on the same file: no licence refused, share-alike refused, CC BY without a credit
refused, CC BY with a credit accepted, CC0 without a credit accepted, CC0 with a credit refused.

## Gaps found after the merge (31 Dec)

- **`photo_run()` did not survive the merge.** The rule "no more than three consecutive cards without
  a photograph" was in the older build and is **not in the merged `build_film.py`** - the film that
  ships is checked by `preflight` and by the four guards, and nothing counts the photo run. Today's
  floor is main's "one photograph every ten cards", which is looser than the rule that was lost. This
  is a **gap, not a choice**: the next change to the build adds `photo_run()` back, refusing above
  three consecutive cards, with the number printed beside motion, grid and bed.
- **The thumbnail's strongest material is the Egypt match, not the goal count.** For a year review the
  cover says 308 goals in 104 matches: readable at 320x180, and no tension in it. The film's actual
  hook is "Egypt 2-0 up on Argentina, and out" - it was not used on 31 December because the cover must
  promise what the film delivers, and the film's argument is the tournament's size, not one match.
  **It is the first candidate for the second cover** once the cover test has a baseline.

## Compare two builds only after checking both are builds (31 Dec)

Old `b9eea24` against merged `7a269511`, same episode, same voice files:

| | old | merged |
|---|---|---|
| duration | 26.971 s | 26.713 s |
| size | 728,444 B | 3,028,232 B |
| loudness | -16.17 LUFS | -16.02 LUFS |
| true peak | -2.92 dB | -2.71 dB |
| dark runs (peak luma < 80, >= 0.3 s) | 0 | 0 |
| bright pixels in the top band (3-10% of height) | 0 at every sample | ~1,550 |

The old build never finished: it died at `assert_faststart` with a `NameError`, so its master was
written without the loudness pass or any check. It also could not draw 6 of the 10 beats - `pattern()`
took no `lines_type`, `versus()` no `photo`, and `opening` did not exist - so the comparison ran on the
four beats both builds can draw (4, 6, 7, 10).

What changed, and why: the bar (0 -> ~1,550 bright pixels in the top band at 1 s, 5 s, 15 s and 24 s),
and the push (inside beat 3 the mean frame difference grows from 5.65 at 11 s to 8.46 at 21 s, which is
the 1.00 -> 1.06 zoom accumulating over the card). Everything else - text, pictures, caption positions -
is in the same place.

Rule: before comparing two builds, check that both are builds. A broken build against a working one says
"everything changed" and never says "the old one was crashing". Run each to completion first and compare
finished artefacts, or state plainly that the comparison is between an incomplete and a complete build.

## A defect in a second file is a pattern (31 Dec)

Three files carried the same licence rule: `render.py` as code, `vertical.py` as a copy that had already
lost a clause, `lineup.py` as a comment with no check at all. Each one was found separately and each was
worse than the one before. The second copy is the signal, not the accident: when a fix in one file turns
out to exist in another file too, the third file is the one that has not been read yet.

Before publishing a fix: grep for the rule's own words across every surface that could carry it (the
constants, the refusal text, the comment at the top of the file), and say in the report how many copies
were found and what happened to each. "I fixed it here" is not a fix while a second copy runs elsewhere.

## The guard guards the picture, not the card (31 Dec)

`--strict-licence` refuses an image that has no licence. It does not refuse a card. A lineup of names and
a formation with no player photos passes with or without the flag; the rule only wakes when the card
actually sends a picture. `assets/stills/index.json` holds 42 historical images and no current player
photos - current player photos are not public domain - so a normal lineup card carries no photos, and
that is a normal card, not a gap.

The first version of the report looked only at `img`, so a player sending the new `still` field was
invisible to it: the card would have drawn a picture the guard never saw. It now resolves `still`
through the index (`file_path` or `release_asset`) and takes the licence and author from there, and the
gate is on by default: an opt-in gate is a gate somebody forgets to opt into.

A licence that demands attribution (CC BY, share-alike) is not usable on a lineup card at all: the card
writes nothing on a photograph, so the condition cannot be met. That is not an exception to the rule, it
is a reason not to use the picture.
