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

## Threads: fill the composer by paste, and compare before clicking

Typing Arabic into the Threads composer with per-character keystrokes truncates the head of the sentence.
A short test line lost its first words twice in a row, which means every keystroke-filled post is suspect
even when it looks fine.

The fix, tested 12 December: put the text on the clipboard and dispatch a single paste event into the
editor, then read the box back and compare it character for character against the caption file.

```js
const e = [...document.querySelectorAll('[contenteditable=true]')].pop();
e.focus();
const sel = window.getSelection(), r = document.createRange();
r.selectNodeContents(e); sel.removeAllRanges(); sel.addRange(r);
document.execCommand('delete', false, null);
const dt = new DataTransfer(); dt.setData('text/plain', CAPTION);
e.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
// then: (e.innerText || '').trim() === CAPTION.trim()
```

Hard gate: if that comparison is false, do not click Post and do not retry blindly.

## Threads: the duplicate post

Twice on 12 December a single trusted click on the modal's Post produced two identical posts within a
minute. Cause not yet proven. A request counter hooked into the page (counting GraphQL POSTs) is the way to
settle whether the app sends twice or the server/retry produces the second. Install it immediately before
the next real post, click once, read the counter. Until then: nothing on Threads that cannot be deleted
cleanly, and read the profile within the minute after posting.

## Standing defects (checked 12 Dec 2026, evening)

These three block publishing and are not worked around silently. Each one has the same shape: a browser session hands a file to a page and the page ends up with nothing usable.

1. **Release assets do not attach.** Uploading an asset through the release form reports the file consumed and then never creates the asset row; the API lists zero assets. This removes the public URL that the Instagram and Facebook publishing APIs need.

2. **Instagram web composer rejects a staged mp4.** The file is accepted into the composer input (1,709,693 bytes staged) and the composer then answers "Files must be 1KB or more - <file> is too small". Same file plays locally and uploads nowhere else. Not a size limit: it is the upload body arriving empty.

3. **GitHub web upload page fails at commit.** Any file staged on /upload/<branch>/<dir> and committed returns HTTP 400, including a 344-byte PNG. Text commits through the file editor on the same session work fine, so the session itself is authenticated and healthy; it is the multipart upload path that fails.

Consequence: until one of these is fixed there is no route that puts a video at a public URL, so Instagram reels can only be posted when the browser upload works, and it does not. The test to run next is whether a different browser config delivers file bytes correctly, then re-test the release-asset form on it.

## The dialect is a condition, not a style (29 December 2026)

A daily script is written in Egyptian dialect. A long script - a Rafinha narration, a profile, anything
that is not the daily film - drifts into MSA without anyone noticing, because MSA is what a written
sports paragraph looks like by default. The drift is invisible in the text and unmistakable in the
voice: MSA words read in an Egyptian accent come out neither one nor the other, which is what the
Rafinha narration sounded like on 29 December and what nobody caught for a month because the daily
film was fine.

So the dialect is checked **before** the voice, never after. Read the first three beats aloud; if they
sound like a news bulletin ("أعلن النادي", "يُعدّ", "شهدت الجولة"), the script is MSA and the voice is
wasted. A scan for the markers (أعلن، يُعدّ، شهدت، أسفرت، تمكن، من جانبه، يذكر أن، الجدير بالذكر) is
cheap and belongs next to the numbers check. Dialect markers in the other direction: قعد، بقى، إمبارح،
مفيش، برّه، جوّه، جاب، خلصوا، هيلحقهم، بيتلعبوا.

And the other half: the script the voice was given must be compared to the script in the episode,
word by word, before publishing. On 29 December one word differed in beat 5 - the caption said
«بثلاثين» and the voice lane recorded «بتلاتين» - same number, different form, caught only by the
comparison.

## Loudness: two targets, one file (29 December 2026)

- **Long film -16 LUFS** (the daily film, documentaries).
- **Short reel -14 LUFS.**
- Tolerance +/-1 LU, true peak -1.5 dBFS. Both numbers live in `edge-daily/loudness.py`; `build.py`
  reads `LONG_FILM` from there and normalises the PCM mix before the single AAC encode.

Measured with `ebur128` on the finished file, never on the filter that produced it. The 29 December
film was born at -19.5 LUFS because the mix was peak-normalised and nothing else; the same file also
read as "11 dead-air gaps" in the old gate, because the bed sat below -30 dB - one defect wearing the
costume of two.
