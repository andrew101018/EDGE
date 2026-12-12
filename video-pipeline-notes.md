# EDGE video distribution: limits and decisions

Written 12 December 2026 after Andrew's instruction that a big video goes out on the other platforms too,
and that the full file goes up wherever the platform takes it.

## The rule

1. Full video file, native, on every platform that will take it.
2. Where a platform refuses the length, a cut made for that platform, with the link in the caption so the
   rest can be reached.
3. A bare link only where even a segment is impossible.

This supersedes the earlier "no external URL on Facebook, Instagram or TikTok" rule, for posts that carry
our own video. That rule was aimed at bare link cards, which is a different thing.

## Platform limits

| Platform | Longest native video | Size | How we publish | Source |
| --- | --- | --- | --- | --- |
| Facebook Page | well beyond an 11 minute film | - | Graph API `/videos` | not confirmed from Meta docs; blocked anyway, see below |
| Instagram Reels | 3 seconds to 15 minutes | 300 MB | `media_type=REELS` with `video_url` | Meta IG User Media reference (3 s - 15 min, 300 MB, aspect 0.01:1-10:1, 9:16 recommended, 23-60 fps, VBR <= 25 Mbps) |
| TikTok | 10 minutes | - | Content Posting API | TikTok Content Posting API docs |
| Threads | no API route in place | - | browser only | see below |
| Telegram | 50 MB per bot upload (10 MB photos, 20 MB by URL) | 50 MB | Bot API `sendVideo` multipart | core.telegram.org/bots/api |

Film reference: the master is 58.8 MB, so the bot refuses it; the crf 20 build is 42.7 MB and fits.

## What each platform gets for a long film

- Instagram: the whole film as a Reel (fits the 15 minute limit).
- Telegram: the whole film using the 42.7 MB build.
- TikTok: a cut under 10 minutes, or a segment with the link.
- Threads: a segment with the link, posted in the browser.
- Facebook: a photo card with the YouTube link in the text, as today.

## Why Facebook does not get the film

`pages_manage_posts` covers photos and cards but not video. That is why every card and photo posted fine
with the same token while the film was refused at the Graph video edge. Video needs `publish_video`, which
is not on the token. `debug_token` on both tokens shows: pages_show_list, instagram_basic,
instagram_content_publish, pages_read_engagement, pages_manage_posts, public_profile. No `publish_video`.

The fix is a re-consent with that one permission added. **We are not doing it through the browser.**
Facebook flags automated sessions and the penalty lands on the user's personal account: checkpoint locks,
disabled accounts. That is a far bigger loss than native video on one platform is worth, so the decision is
final unless Andrew grants the permission himself from his own device, which is one click and his to make.

Do not reopen this next week thinking the browser route was overlooked. It was considered and refused, and
this is why.

## Threads has no API route

The Threads container call against the Instagram business id returns code 100, subcode 33: object does not
exist, cannot be loaded due to missing permissions, or does not support this operation. Threads publishing
needs its own Threads user id plus `threads_basic` and `threads_content_publish`, and neither scope is on the
token. Until that is set up on a quiet day, Threads is browser posts only.

## Cards and stills are unaffected

Photo and card posting works on every platform through the existing routes. Nothing here changes the
matchday card pipeline.
