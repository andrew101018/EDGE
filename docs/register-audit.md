# Register audit — 50 ideas, checked against the code

Checked 12 December 2026 against the repo (andrew101018/EDGE at d023762 and later), not against memory.
One line per idea. `shipped` means the feature is in the code and on the live site; `open` means it is not
there; `blocked` means it needs an account or a backend we do not have; `parked` means main set it aside.

| # | Idea | Status | Evidence / reason |
|---|------|--------|-------------------|
| 1 | A link of its own for every article | shipped | 13 pages in `articles/`, each with canonical + og:url |
| 2 | A fixed page for every big club | shipped | `teams/*.html` |
| 3 | A page for every well-known player | shipped | `players/*.html` |
| 4 | Structured data for articles and matches | shipped | Article JSON-LD on every article; Organization + WebSite on the home page |
| 5 | Sitemap that updates itself | shipped | `sitemap.xml` + `.github/workflows/sitemap.yml` |
| 6 | Its own preview image for every article | shipped | `articles/og-*.jpg`, wired into og:image and twitter:image |
| 7 | Titles and descriptions in Egyptian search words | open | started 12 Dec: `round.html`, `library.html`, `learn.html` and `videos/index.html` carry rewritten Egyptian titles and descriptions, and the home description no longer claims a live feed; the remaining pages were read on 12 Dec and their wording already matches how people search, so what is left is a second look rather than a rewrite |
| 8 | Google Search Console | blocked | needs an account Andrew signs up for |
| 9 | FAQ page with short answers | shipped | `faq.html` |
| 10 | Split app.js, delay the heavy tabs | shipped | `app-core.js`, `app-matches.js`, `app-sections.js`, `app-extras.js` |
| 11 | Native share button on a phone | shipped | `edgeShare` in `app-core.js`, with a copy fallback |
| 12 | Share card extended to the table and the scorers | shipped | `share.html` scorer card, linked from the leaders section |
| 13 | "My round prediction" as a story card | shipped | `share.html?type=predict` draws the saved round picks as a story or square card, and the predictions section links to it ("شارك توقعاتي (ستوري)" in `app-sections.js`) |
| 14 | QR code in the videos and images | shipped | `qrcode.min.js`, used by `share.html` |
| 15 | Add your team's matches to the phone calendar | shipped | calendar file generation in `app-sections.js` |
| 16 | Invite link for friends on the leaderboard | shipped | invite button in `loadBoard` (`app-sections.js`) |
| 17 | Trend of the week: most-read articles | parked | main: leave it parked |
| 18 | One links page for every EDGE account | shipped | `links.html` |
| 19 | RSS feed for articles and news | shipped | `feed.xml` + `.github/workflows/feed.yml` |
| 20 | A fixed #EDGE tag on every post and card | shipped | `edgeShare` appends `#EDGE` when it is missing |
| 21 | The weekly round page | shipped | `round.html`, painted from a build-time snapshot |
| 22 | Today's matches at Cairo time at the top of home | shipped | the strip in `pl-home.js`, now snapshot-backed |
| 23 | Choose your favourite team | shipped | team picker in the home header |
| 24 | "On this day" from the archive | shipped | `onthisday.js` |
| 25 | Question of the day | shipped | `dailyquestion.js` |
| 26 | Fantasy deadline reminder for notification subscribers | open | no reminder path exists; it would need push notifications, which the site does not have |
| 27 | Weekly email newsletter | blocked | needs an email service account |
| 28 | Egypt national team and Egyptians abroad | shipped | `egypt.html` |
| 29 | Weekly predictions challenge | shipped | the predictions section opens with a "🏆 تحدي الأسبوع" card: the scoring rule, the points you scored this week, your total, and the first upcoming kickoff as the deadline; the weekly points reset on the Cairo week (`cairoWeekKey`) |
| 30 | Levels on top of the existing achievements | shipped | `LEVELS` in `badges.js` |
| 31 | A page on the site for every video or short | shipped | 119 pages in `videos/` |
| 32 | Video library sorted by topic | shipped | `library.html`, 109 entries in 8 topic groups, built by `scripts/build_videos_library.py` through `.github/workflows/video-library.yml`, see the note below |
| 33 | A numbered "history of football" series | open | the series is live and numbered: piece 1 is `articles-src/premier-league-1992-founding.json` and 2 onward are `articles-src/history-of-football-N-<topic>.json`, one file per piece, each built by `articles-build` into a page, a home card, an og image, an RSS item and a sitemap entry, and each write of a new piece now dispatches that build on its own; what is left is the years after 1998 |
| 34 | A fixed fantasy page for every round | shipped | `scripts/build_fpl.py` writes one static page per gameweek (`fpl/gw12.html`, `fpl/gw13.html` live); the builder is paused with the FPL feed, so no new round pages are made while it stays paused |
| 35 | A companion article for every short | open | started 12 Dec: five companion pieces are live and each links back to its short (Egypt 1934, first AFCON 1957, Italy 11-3 Egypt 1928, the 2017 final, three AFCONs in a row); the other shorts are daily recaps, fantasy advice and news takes that age badly, so the plan is the evergreen ones first. **29 Dec 2026: the next five picked by number, not by memory.** Criterion, named here as asked: highest view count among public, EDGE-era, 25s+, evergreen-topic shorts that have no article yet. Views read from the YouTube Data API through `yt-stats.yml` at 2026-12-29T10:49:51Z for all 151 uploads. The 7-day and traffic-source figures are NOT available: the token carries `youtube` and `youtube.force-ssl` (`docs/yt-scope-map.md`), and traffic sources need `yt-analytics.readonly`, so "long life" here means total views and nothing more. Picks: `jf70_39fS2w` United after Ferguson (1,200 views), `SXXcBkLRoG0` Arsenal four goals in half a match (945), `H6XbIXXMeX8` Egypt's first World Cup point (468), `Hn5kT7SJPaI` first African team in an Olympic semi-final (419), `4F3ckwB3xxo` the seventy-four who died and the league that stopped (378). First one shipped 29 Dec: `manutd-after-ferguson-no-system`, written from the short's own transcript (YouTube transcript panel, read in the browser), not from its title |
| 36 | An "EDGE opinion" section kept apart from the news | shipped | the opinion section, labelled as opinion in the UI |
| 37 | Predictions archive: what we said and what happened | shipped | `renderPredictArchive` |
| 38 | A published posting schedule | shipped | shipped as "امتى الموقع بيتحدث؟" on `sources.html`: the real update rhythm, not a content calendar |
| 39 | Matching image templates in EDGE branding | shipped | `scripts/brand.py` holds the identity, `docs/TEMPLATES.md` lists the set, and `scripts/templates.py` renders three of them (result, stat, lineup) from plain data |
| 40 | Light voting on articles | blocked | needs a backend to store votes |
| 41 | An "about EDGE" page | shipped | `about.html` |
| 42 | Sources page and correction policy | shipped | `sources.html` |
| 43 | Bottom tab bar on the phone | shipped | bottom tab bar on every page |
| 44 | Compare two players | shipped | comparison in `app-sections.js` |
| 45 | Explanations of the stats (xG, clean sheet) | shipped | `learn.html` |
| 46 | Better font, contrast and a text-size option | shipped | self-hosted Cairo and Bebas, plus the text-size control |
| 47 | A useful 404 | shipped | `404.html` |
| 48 | Lazy loading for images | shipped | lazy loader with a viewport watcher |
| 49 | Simple visit counting without cookies | blocked | GoatCounter account; main said leave the account alone |
| 50 | Internal dashboard: what gets opened most | parked | main: parked |

## Totals

- shipped: 40
- open: 4 (7, 26, 33, 35)
- blocked: 4 (8, 27, 40, 49)
- parked: 2 (17, 50)

Corrected on a second pass the same day: 32, 13 and 34 were checked again against the code and moved to shipped.
32 shipped as `library.html`, 13 already existed as the predict card in `share.html`, and 34 exists as the
gameweek page builder, which is paused with the FPL feed.

## Note on 32, the video library by topic

`videos/videos.json` holds 14 videos and 95 shorts, and every one of the 109 entries carries a `topics` array.
The topics in use: misc 45, epl 21, barca 16, ucl 9, nt 7, egy 6, united 5, legends 5, madrid 3.

So the library was built on data that already existed, with two honest limits that still apply:
- `misc` is 41% of the entries, so it needs either a label that says what it is (منوّع) or a tagging pass to break it up.
- only 4 entries carry `published` and `duration`, so sorting inside a topic has to be by the order in the file
  rather than by date, or the dates have to come from the publisher's side.

## Store analytics labels (added 12 Dec 2026)

`analytics.js` sends four fixed GoatCounter labels on the store pages, so the store can say whether anyone
clicks through to order. No order text, size, colour, destination URL or identifier leaves the page.

| Label | Fires when |
|-------|------------|
| `edge_store_offer_open` | the offer call-to-action on the store front is clicked |
| `edge_store_bundle_telegram_click` | the Telegram button is clicked on a fully configured bundle |
| `edge_store_product_telegram_click` | the Telegram button is clicked on a product card |
| `edge_store_general_telegram_click` | a plain Telegram contact link is clicked |

An incomplete bundle fires nothing: the page blocks that click, and a blocked click is not an intent to order.
These are clicks, not orders, not messages and not discount redemptions.

Known QA events, ours and not customers': `edge_store_offer_open` at 19:04 Cairo on 12 Dec 2026, from the
verification click made while shipping the labels. Subtract it from any baseline. Every other verification
click that day was intercepted in the browser and never sent.

Rules: no campaign or UTM parameter near the store URL without main's word; use a per-browser QA opt-out before
verifying in production; the counter account is not touched from this side, including to delete a single hit.

## Fixed on the evening of 12 Dec (found while building 29)

The predictions tab saved every match under the same key. The live feed carries an `eid`, but the static
fixture list does not, so `saved[m.eid]` was `saved[undefined]` for all 40 rows: only the last score typed
survived a reload, and scoring credited one match. Predictions are now keyed by `slug + date + home + away`
when there is no `eid`, in `app-sections.js` and in the predict card in `share.html`. The predict card also stops
showing a saved match once its kickoff has passed, the same rule the predictions list now follows.

## Where a workflow file may be written (17 Dec 2026)

Nothing under `.github/workflows/` goes through the write path. GitHub refuses any push from the write
workflow's bot token that creates or updates a workflow file, whatever `permissions` that workflow declares,
so the run burns five push attempts and ends red. Measured on 17 Dec 2026: runs 93 and 95 tried to write
`.github/workflows/yt-schedule.yml` and both died on "refusing to allow a GitHub App to create or update
workflow `.github/workflows/yt-schedule.yml` without `workflows` permission". Workflow files go through the
web editor, at `/edit/main/.github/workflows/<file>`.

Those two runs are also why the read-back step earns its place: the write had succeeded locally and never
reached `main`, and the run said so instead of going green.
