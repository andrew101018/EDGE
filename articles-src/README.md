# articles-src — source files for long articles

One JSON file per article. Commit `articles-src/<slug>.json` and the site builds
the page for you. Nothing else to touch: no HTML, no sitemap, no og image.

The build runs on every push that touches this folder (`articles-build`
workflow, `scripts/build_articles.py`). It takes about a minute.

## What you get from one file

| Built automatically | Where |
| --- | --- |
| The article page | `articles/<slug>.html` |
| A card at the top of the home-page article list | `index.html` (`#articles` section) |
| The og:image card (1200x630, Arabic, brand style) | `articles/og-<slug>.jpg` |
| An RSS item | `feed.xml` |
| A sitemap entry | `sitemap.xml` |
| A card in the article archive (every article, newest first) | `articles/index.html` |

## File name

`articles-src/<slug>.json`, where the slug is lowercase letters, digits and
dashes only: `egy-capital-cup-2026-12-02`. The slug is the URL:
`https://andrew101018.github.io/EDGE/articles/egy-capital-cup-2026-12-02.html`

Commit it at exactly `articles-src/<slug>.json` — not in a subfolder.

## Fields

| Field | Required | Notes |
| --- | --- | --- |
| `title` | yes | The h1 and the og:title. 30-90 chars reads best |
| `description` | yes | Meta description and og:description. 80-200 chars |
| `date` | yes | `YYYY-MM-DD`, the publish date shown on the page |
| `updated` | no | `YYYY-MM-DD`; adds "آخر تحديث" and `dateModified` |
| `lead` | yes | One intro paragraph under the date (40+ chars) |
| `blocks` | yes | The body, in order. See below |
| `sources` | yes | At least 2 `{"name": ..., "url": ...}` |
| `video` | no | Full URL of a related video page; adds the video link line |
| `image` | no | Full URL to override the og:image (defaults to the generated card) |
| `slug` | no | Only if you want it to repeat the file name (it must match) |

## Blocks

Each block is an object. Use one heading plus one body per block:

```json
{"h": "النتايج كاملة", "p": "الفقرة تحت العنوان."}
{"p": "فقرة من غير عنوان."}
{"h": "الأرقام", "list": ["سطر أول", "سطر ثاني"]}
{"h": "النتايج", "table": {"head": ["الماتش", "النتيجة"], "rows": [["زد — وادي دجلة", "1-1"]]}}
{"quote": "جملة مقتبسة، بتظهر في إطار على الجنب."}
```

A heading must have `p`, `list` or `table` with it. `quote` can stand alone or
sit in the same block as anything else. 12-18 blocks reads best; 2,500+ chars
of body is the length the long pieces run.

## Rules

- Plain text only. No HTML, no markdown: anything you type is escaped and shown
  as text.
- At least 2 sources, every one a real `http(s)` URL. No source, no page.
- No prices, no store wording, no internal workflow details, no staff names.
- Digits, the house rule, settled 2026-12-24: **Latin figures in the body**, including
  pairs like `1-0` and `90 نقطة`; **numbers in the title spelled in words** («حداشر
  وتلاتة», «تلات مصادر»), because the title is the hook and a spelled number reads as
  speech; **Arabic-Indic only when quoting a card or a graphic** the channel published
  that way. One piece mixing the three is the accident this rule exists to stop. The
  builder converts nothing; what you write is what the page shows.
- Score pairs: the first team named is the team whose goals come first, the way FilGoal
  lays out a result (home team on the right, its score on the right).
- Before writing a piece in a numbered series, search the series for the subject, not
  the title. «حكاية الكورة (٧)» and «1966» are the same subject written two ways, and
  a second piece on a covered subject reads as an accident unless the two point at
  each other.
- Odds are words, never a hyphenated pair: `بفرص 150 إلى 1`, `بهدفين دون رد`. The builder
  prints a warning when a pair sits next to odds wording.

- Numbers and scores must match the source you cite. If two sources disagree,
  say so in the body instead of picking one silently.

## Example

```json
{
  "title": "كأس عاصمة مصر: ٤ ماتشات في يوم واحد ونتايجها",
  "description": "أربع ماتشات في كأس عاصمة مصر يوم ٢ ديسمبر ٢٠٢٦ ونتايجها وأرقامها.",
  "date": "2026-12-02",
  "lead": "يوم ٢ ديسمبر ٢٠٢٦ كان فيه أربع ماتشات في كأس عاصمة مصر. دي النتايج واللي بيتكرر فيها.",
  "blocks": [
    {"h": "النتايج كاملة", "table": {"head": ["الماتش", "النتيجة"], "rows": [["زد — وادي دجلة", "1-1"]]}},
    {"h": "زد ١-١ وادي دجلة", "p": "الماتش الوحيد اللي ما اتحسمش، وكل فريق خد نقطة."}
  ],
  "sources": [
    {"name": "المصري اليوم", "url": "https://www.almasryalyoum.com/news/details/4427207"},
    {"name": "صدى البلد", "url": "https://www.elbalad.news/7203370"}
  ]
}
```

## Fixing and removing

- The build stops on a real error (missing field, fewer than 2 sources, bad
  date, broken JSON) and prints which file and field. Nothing is written when
  it fails, so a bad file never half-publishes.
- Warnings (short body, long title) are printed but still publish.
- To change an article, edit its JSON and commit: the page is rebuilt.
- To remove an article, delete its JSON and commit: the page, its og card and
  its home card go with it.
- Hand-written pages in `articles/` are never touched by the build.
