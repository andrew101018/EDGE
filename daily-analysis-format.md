# إيدج كل يوم — the fixed daily match-analysis format

Written 21 December 2026 for the EDGE YouTube channel. One long film every day, same shape every day, so
the only thing that changes between episodes is the football. Companion files: `series-notes.md` (خطوط
shorts, a different lane), `video-pipeline-notes.md` (where each platform takes a film).

## What the film is

The day's matches, told as performance analysis rather than a score round-up: how each team actually
played, why the result happened, and what repeats across the day. Arabic, Egyptian colloquial, EDGE's own
voice. No broadcast footage, ever — every picture is a real licensed still or a diagram drawn for the
episode.

**Slot.** 23:20 Cairo. Nothing publishes after midnight, and 21:00 belongs to the documentary lane. The
film covers every match finished by 22:50; a match still running at that point opens the *next* day's film
instead, and goes to Telegram and the site on the final whistle. This is a hard rule, not a preference:
on a European night the 21:00 CET kick-offs end at 23:50 Cairo, so a pre-midnight film can never carry
them.

**Length.** 8–12 minutes, set by the day, not by a target. Thin days get the deep look and the pattern;
they do not get padding.

## Running order

| # | Segment | On screen | Length | Rule |
|---|---------|-----------|--------|------|
| 1 | الافتتاحية | one number card, counting up | 0:15 | One number that contradicts the expected story, then the question the film answers. Never «أهلاً بيكم». |
| 2 | نتايج اليوم | one result card per match | 0:45–1:30 | 4 s per match, most important first. The voice reads the four that matter; the rest pass in silence. |
| 3 | الماتش الكبير | 4–6 diagram beats | 3:00–4:30 | The deep look. Each beat is one idea, 35–50 s: the shape, the mechanism, the numbers, the counter, what it means. |
| 4 | اللي بيتكرر | 3 cards + 1 diagram | 1:45–2:30 | The pattern across the day's matches, with the matches that show it named on screen. This is why the film is not a recap. |
| 5 | اللي جاي | fixture cards | 0:45–1:00 | Tomorrow's fixtures and the one tactical question worth watching. |
| 6 | الخاتمة | end card | 0:15 | One line, then subscribe, store, site. |

Total 6:45 on a one-match day, 10:30 on a full round.

## Graphics — seven types, fixed

All 1920×1080, black and orange, Noto Kufi Arabic, EDGE logo bug on every frame for the whole film.
No text written on photographs.

1. **Stat card** — one big number, a label, one line of context.
2. **Result card** — club, score, dash, score, club (home first, Arabic order), competition strip, one short note.
3. **Pitch diagram** — both shapes with shirt numbers, arrows for runs and passes, the decisive zone shaded.
4. **Comparison bars** — two teams, three metrics, the same three every episode.
5. **Pattern card** — the repeated idea in four words, with the matches that showed it.
6. **Fixture card** — tomorrow's matches, Cairo times.
7. **End card** — logo, store, site.

## How the deep-look match is picked

Deterministic, so the choice is auditable and nobody has to invent it again:

`score = competition weight (UCL 3, PL/Serie A/La Liga/Egyptian 2, other 1)`
`+ stakes (title/derby/relegation: 0–3)`
`+ style contrast (pressing side vs low block: 0–2)`
`+ drama (comeback, red card, goal after 85': 0–2)`
`− data penalty (no team stats available: −3)`

Highest score wins; a tie goes to the match with more goals. The score and the data file are committed with
the episode, so any pick can be re-checked later.

## Opening fifteen seconds

One number, spoken, over a card that animates from zero to that number, then the question. Examples of the
shape: «تلات ماتشات… وصفر أهداف من اللعب المفتوح» / «تمانين دقيقة، ولا تسديدة على المرمى». The opening never
names the channel, never greets, and never previews the running order.

## Numbers

Every number spoken or shown comes from the episode's own data file, captured from the match feed before
the script is written. A number that is not in the file is not said. The data file is committed with the
film; no source line goes in the description (Andrew's rule), the audit trail lives in the repo.

## What it never does

- No footage from another channel, no broadcast grabs, no other channel's graphics.
- No score line without the club names outside it, so a score can never be read backwards.
- No number without the data file.
- No episode that re-uses the previous day's opening shape.

## What each competitor gave the format

- **Tifo Football (English):** the unit of the deep look. A 5-minute tactics video is 8 chapters of 30–45 s,
  each one idea, opening straight on a claim, closing on a general truth rather than a summary. Also the
  proof that illustration — not footage — is what carries tactical explanation, and that a tactical video
  takes them five or six days; we do the same shape in one evening, which is only possible because the
  graphics are templates and the numbers are pulled, not drawn.
- **تيفو كورة (Arabic adaptation):** about five minutes, one video a week, translated and re-voiced, with the
  original illustrations credited. It shows the Arabic ceiling for illustrated tactics: high quality, low
  frequency. Our gap is daily, not better.
- **ElKaweer (Arabic, round reviews):** 12–23 minutes, a round at a time, one voice talking to the viewer
  with an opinion and no fear of a long argument, almost no graphics. It proves the Arabic audience will sit
  through a long analysis film — and that the thing holding attention is the argument, not the pictures.
- **Abdullah Ashkanani (Arabic, multi-match recaps):** one film across three or four matches, each match a
  story with a verdict; the opening is the weekend's biggest controversy. Gave us the "اللي بيتكرر" segment:
  a film about several matches needs one thread, not four summaries.
- **plus90 (cited in the channel's own tactics notes):** the reference for diagram-led explanation, and for
  the rule that a reconstruction is labelled as a reconstruction.
