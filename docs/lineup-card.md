# Lineup card: how it renders, and why the page is written with tabs

Everything the card needs lives in `scripts/lineup.py`. No workflow has to change for a card fix.

## The route

1. Dispatch `.github/workflows/fb-card-commit.yml` with:
   - `match_json`: `{comp, ko, home{name,formation,rows}, away{...}}`, rows as the club sheet lists them.
     A player carries a picture one of two ways:
     - `"still": "<subject>/<release_asset>"` — a file in `assets/stills/index.json`. **This is the way
       to do it.** The licence and the author are read from the index, so nobody types a licence into a
       payload and nobody can type the wrong one.
     - `"img": "<url>"` with `"licence"` and `"credit"` on the same player — the older form, kept for
       payloads that already carry a cleared licence.
     A licence that demands attribution (CC BY, share-alike) is not usable on a card: the card writes
     nothing on a photograph, so the condition cannot be met. Use a CC0 or public-domain still.
   - `commit_path`: `media/cards/<home>-<away>.png`
   - `dry_run`: `true` until the image has been looked at
2. The job runs `python3 scripts/lineup.py match.json card.png`, commits the PNG to `commit_path`, and Pages serves it at
   `https://andrew101018.github.io/EDGE/<commit_path>` (or `raw.githubusercontent.com/andrew101018/EDGE/main/<commit_path>`).
3. That URL is what the Facebook photo post and, when the file path works again, the Instagram post take.

## What lineup.py guarantees

- Every digit is Arabic-Indic: competition line, kickoff, formation.
- Rows are normalised to attack-first from the formation string, whatever order the payload arrives in.
- Assertions, not eyeballs: the outfield row counts must equal the formation digits, there must be exactly one
  keeper row, the outfield players must total ten, and each keeper must be alone at his own end. A payload that
  fails any of these aborts the run before an image is written.
- Each keeper stands on the goal he defends: home keeper is the first row of the top block, away keeper the last
  row of the bottom block, forwards meet at the halfway line. This is the pitch layout, not a list layout.
- The font is Noto Naskh Arabic, downloaded at run time from `google/fonts`, checked (TrueType magic bytes, size,
  and a name table that says "Naskh"), and embedded in the page. Nothing is committed and nothing is uploaded.
  If the check fails the run stops instead of quietly rendering in a fallback face.
- The wordmark sits in the header, clear of the bottom band where platform UI overlays the image.

## The tab trick, and why it exists

`fb-card-commit.yml` has a step that runs, after `lineup.py`:

```python
html = html.replace(" ", css + " ")
```

That is an unqualified replace of **every space in the document** with a block of CSS text. It shreds the HTML,
and it is what produced a blank card on 13 Dec: the CSS never becomes a stylesheet, the markup is destroyed, and
Chrome screenshots an empty dark rectangle.

The workflow cannot be edited from this account (the file-upload path refuses `.github/workflows/`), so the fix
lives on the other side of it:

- `lineup.py` writes the page with **tabs** where spaces would go, then asserts that no space character survives.
  The broken replace therefore finds nothing to replace and the page reaches Chrome intact.
- **The assertion is what makes this safe, not the tabs.** If a space ever gets back into the page, the run fails
  loudly on `assert " " not in page` instead of shipping a blank card. Never remove that assertion.

Verified on 14 Dec by simulating the step locally: it changed zero characters, and re-screenshotting the page gave
a byte-identical image. The dispatched run then committed a correct card.

## When the workflow becomes editable

Delete the `html = html.replace(" ", css + " ")` block from `fb-card-commit.yml` (the step that also loads
`fonts/cairo-*.woff2`). Then lineup.py can write ordinary spaces and the tab conversion plus its assertion can go.
Until that happens, leave both in place.

## Still true

- A card is published only after someone has opened the PNG and read it as an image.
- No shirt numbers until the renderer has a real number column.
- Verify the round number and the kickoff time per fixture from a source. A beautifully rendered card with the
  wrong round is still wrong.
