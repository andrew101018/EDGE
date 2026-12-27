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
