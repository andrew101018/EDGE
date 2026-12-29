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

### The reader's timezone, before any table

A fixtures page renders kickoff times in the timezone of whoever is reading it. Our fetcher
reads from the US East Coast, so premierleague.com shows 14:30 for a 19:30 London kickoff.
Converting by hand is how a card ends up five hours wrong.

So before any fixture table is used: establish which timezone the page rendered in, state
it, and convert from that. The check that worked on 29 December was to take one kickoff,
convert it to London time, and see whether it lands on a plausible slot (14:30 US Eastern
became 19:30 London, which is a normal midweek kickoff). If the conversion does not land
somewhere plausible, the table is not used.

## Faces on a fixtures card

A card carries a face only when **every** club on it has one. One club's captain above a
card that names others reads as taking a side, so a multi-club card with a single face is
not drawn at all.

Where a face would come from: the licensed photo cache at `site/tsdb-cache.json`. Checked
on 28 December 2026, that cache holds **national-team squads only** - 99 teams, each with
`squad[].img` and `squad[].credit`, and no club squads at all. So for a club fixture card
there is no licensed face to draw, and the answer is "no photograph" rather than a
photograph of one of the clubs.

Never borrow a broadcast frame or a photograph whose licence is not stated. If a licensed
club photo ever arrives, the credit line goes in the post, not on the card.

## The kickoff gap

`text_shape.draw_clock` places «م» after the hour with `suffix_gap = size * 0.30`. It was
`0.18` until 28 December, and at that value the space read as missing on some digits and
present on others: «9:30م» next to «10:15 م», because the ink of a 9 curves toward the «م»
while a 1 leaves air. At 0.30 the measured ink gap is 24 px for «9:30» and 26 px for
«10:15» at card size, which reads as one space in both.

## Where the fixtures come from

The match list is taken from **one declared source and the source and date are written down
with it**. For the Premier League that source is premierleague.com/en/matches: the round
page, read at a stated time, with its kickoff times converted from the page's own timezone
to Cairo. A second site is used only to break a tie, and then both are named.

A fixtures card that is wrong costs more than no card, because people plan their evening
around the times. If the source cannot be read, the card is not drawn and the reason is
reported; it is never filled in from memory.

Checked 29 December 2026 for 30 December: premierleague.com matchweek 18 lists Coventry v
Brentford, Crystal Palace v Bournemouth, Fulham v Arsenal, Man Utd v Sunderland, Newcastle v
Nott'm Forest at 14:30 page time, and Aston Villa v Liverpool, Ipswich v Chelsea at 15:15.
The page renders in the reader's timezone (US Eastern for our fetcher), so 14:30 there is
21:30 Cairo and 15:15 is 22:15 - which is what site/data.json carries.
