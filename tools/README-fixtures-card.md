# EDGE fixtures card — generated, never stored

Why this exists: the 23 Dec 09:29 fixtures slot published as text because the card video
`fx23_reel.mp4` had been deleted with the downloads folder and nobody could recreate it.
A card that is drawn from the same JSON the post text comes from cannot go missing: if the
file disappears, run the generator again.

## Run it

    python3 make_fixtures_card.py --data site/data.json --slug egy.1 --date 2026-12-23 --out out/

- `--data` takes the repo's own `site/data.json` (or its raw URL).
- `--slug` is the league group inside that file (`egy.1` for the Egyptian league).
- `--date` defaults to today in Cairo.
- `--title` overrides the header line, default «مباريات النهاردة — ٢٣ ديسمبر».

Outputs in `--out`:

| file | what it is |
|---|---|
| `fixtures_card.png` | 1080x1920 still, for Instagram feed and any platform that takes an image |
| `fixtures_card.mp4` | the same card as a 10 s drifting cut, for Reels/Shorts slots |
| `fixtures_used.json` | the exact fixtures the card was drawn from, for the log and for checking |
| `fixtures_card.ass` | the subtitle source, kept so the text can be read without re-rendering |

The script prints one line per fixture and a WARNING listing any club with no Arabic name.

## Arabic names

`team_ar.json` maps the English `home`/`away` values in `site/data.json` to Arabic. When a card
shows an English club name, add it there and re-run. The generator never invents a name: an
unknown club stays in English and is listed in the warning.

## In CI, so it cannot be lost again

The fixtures post already runs from the repo. Add these steps to the fixtures post job, before
the platform uploads, and the asset is rebuilt on every run:

    - uses: actions/setup-python@v5
      with: { python-version: "3.11" }
    - name: Draw the fixtures card
      run: |
        sudo apt-get update -qq && sudo apt-get install -y -qq ffmpeg fonts-noto-core fonts-noto-ui-core
        python3 tools/make_fixtures_card.py --data site/data.json --slug egy.1 --out out/
    - name: Upload the card with the post
      run: echo "attach out/fixtures_card.mp4 (and .png) to the same post"

`ffmpeg` with libass and the Noto Arabic fonts are the only dependencies.

## Rules the card follows

- Dark field, EDGE mark at the top centre, one accent colour.
- Egyptian club on the right, the opponent on the left, kickoff time in the middle.
- Times in Arabic-Indic digits with «م», header in Arabic with the Arabic month name.
- Motion: the video cut drifts (zoom 1.0 to 1.05) with film grain, so it is never a still.
- No scores on a fixtures card: these matches have not been played.
