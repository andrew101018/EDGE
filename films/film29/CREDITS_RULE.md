# Credit block is derived data

**Rule (main, 25 December 2026).** The credit block in every EDGE description is generated from the
beats file on every film. A hand-written credit list is never carried forward from a previous version.

Why it exists: film 29's description credited twenty-one photographs while the film carried eighteen
unique files in twenty placements, because beats 13 and 20 became cards during the photo audit and the
credit list was edited by hand around them. A credit list that is edited by hand stops describing the
film and starts describing an older film — and nobody reports that error, everybody notices it.

How it is enforced here:
- `credits.py` rebuilds everything from the «الصور» heading down: one line per **unique photograph
  actually used in the beats**, author, licence and Commons page from the harvest manifest.
- The editorial head (the two paragraphs above the credits) is kept in `description_head.txt` as
  written. Only the derived part is regenerated.
- A photograph in the manifest but on no beat gets no line. A photograph on a beat with no manifest row
  **fails the build** rather than shipping an uncredited image.
- `make_cut.sh` runs it as part of the cut, so the description cannot drift from the beats.

Same failure shape as the rights gate: a field that was true when it was written and was never
re-derived. Any such field is generated or checked, never remembered.
