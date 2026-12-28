# A rule enforced on one door is not a rule

27 December 2026. Two rules already existed in this repo, were written down, were
enforced by code — and were missing from a second path that does the same job.

**Western digits.** `check_digits` in `scripts/yt_verify.py` refuses Arabic-Indic
numerals. `yt-title-set.yml` has called it since 25 December. `yt-upload-film.yml`
did not, so a title reading «٤١ هدف» went onto a live video on 27 December and had to
be corrected by hand afterwards. The rule was never in doubt; only one of the two
doors had it.

**The synthetic-content disclosure.** `containsSyntheticMedia` is in
`yt_status.WRITABLE`, `yt-status-whole.yml` sets it from an explicit input, and the
standing instruction is that it stays on every film. `yt-upload-film.yml` never sent
it, so every upload through that workflow carried a cloned voice with no declaration
until the field was set by hand on 27 December.

Both are fixed in `ce68d7bc`: the guard runs before the insert, and the disclosure is
set at insert and kept in the publish merge.

## The shape

Each part is correct on its own. The whole is inconsistent. Nothing compares the
parts. On 27 December that shape appeared five times in one morning:

- the spoken time against its own card
- the caption against the spoken name
- the dictionary against itself
- the title against the brand's digit rule
- the completeness check after the upload instead of before it

## What to do about it

When a rule is added to a workflow, find the other workflow that does the same job
and add it there in the same change, or write down why that door is different. When
a check is added, ask what happens to the run if it fires after the irreversible step
— a check that reports after the upload turns a success into something that looks
like a failure, which is its own kind of wrong answer.

A check that compares two parts against each other catches what no check on either
part alone can.

## A workflow file cannot be pushed with the App token

27 December 2026. `apply-patch.yml` applied `patches/pre-slot-flags.diff`, committed it
as `d3a0aa14`, and then threw that commit away three times:

    ! [remote rejected]   HEAD -> main (refusing to allow a GitHub App to create or
                           update workflow `.github/workflows/yt-upload-film.yml`
                           without `workflows` permission)
    PUSH_FAILED the commit exists only in this run

That message reads like a lost race and is nothing of the sort. `GITHUB_TOKEN` inside a
workflow is not allowed to create or update a file under `.github/workflows`, so the push
is rejected and the commit exists only in that run. A retry loop cannot fix it and neither
can a rebase, which is why three attempts looked like contention.

Two routes work, and both were used on 27 December:

- the file editor in the signed-in browser, which commits as Andrew and has the
  permission (that is how `74fb487e` landed the pre-slot repair);
- a workflow that pushes with the PAT secret, the way `fix-yt-upload-scope.yml` uses
  `GH_ALT` (that is how this morning's `b28112b0` and `ce68d7bc` landed).

Either way, read the change back off origin afterwards: byte count and sha256 against the
file you meant to write, not a green run. A green run with a discarded commit is the exact
shape this document exists to catch.

## An upload of a name already staged lands as a second copy

28 December 2026. Pushing `docs/video-line.md` a second time inside one browser session
staged it as `video-line (2).md`, then `(3)`, then `(4)` on the following attempts. The
upload tool reported the plain name; the page held the suffixed one. A new tab did not
clear it. Only a fresh browser session did, because the suffix comes from that session's
staging directory and not from the page.

The failure shape is the one this document exists to catch: the commit lands, the run
looks green, and the repository holds `docs/video-line (2).md` beside a `docs/video-line.md`
that never changed. The real file stays stale and a second copy begins to drift.

So it is a step, not a hazard:

1. Before committing, read the staged filename off the page and confirm it is exactly the
   path you meant. The `Remove <name>` line is that check, not decoration.
2. If the name carries ` (2)` or higher, remove it, release the lease, take a new one, and
   upload again. Do not commit the suffixed file and do not rename it afterwards.
3. A re-upload of the same path therefore costs a new lease. Budget for it rather than
   discovering it mid-push.

## Arabic-Indic digits are counted with python, never with a grep character class

28 December 2026. Checking the store pages for Arabic-Indic digits after a build,
`grep -o '[٠-٩]'` reported 23,160 matches on `store/index.html`, a file that has none. Under
the C locale grep reads that bracket as a byte range, and ordinary Arabic UTF-8 bytes fall
inside it, so prose matches as if it were a digit. The tell was that the same command
reported the same 7,363 matches on every product page: a real digit count moves with the
content, a byte-range artefact does not.

Read as a regression it would have been reported as one, on a fix that was in fact intact.
Re-counted with python's unicode range the answer was 0 in the tree and 0 on the served
pages, at a HEAD another lane had already pushed on top of.

So it is a step:

1. Count Arabic-Indic digits with python, over the decoded text:
   `sum(1 for c in text if '\u0660' <= c <= '\u0669')`, and the extended range
   `\u06f0`-`\u06f9` too if Persian digits are in scope. Never with `grep -o '[٠-٩]'`,
   `sed`, `tr` or any other tool that decides characters one byte at a time.
2. Treat a count that is identical across pages with different content as a broken check,
   not as a finding. Re-measure before reporting a regression.
