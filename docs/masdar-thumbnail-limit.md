# Custom thumbnails on the بالمصدر channel: no limitation, and how a 403 fooled us

27 December 2026, corrected the same day at 10:42 Cairo. This file replaces an
earlier version that said the EDGE token could not set a thumbnail on بالمصدر.
That was wrong, and the way it went wrong is worth more than the conclusion.

## What is true

`thumbnails.set` with `secrets.YOUTUBE_TOKEN`, the EDGE token, returned **HTTP 200**
on `nlfIiz1LXEQ`, a بالمصدر video, twice on 27 December: run 3 with the wrong image
and run 4 with the right one. The token can manage thumbnails on both channels.

Nothing has to be minted. No second token, no `YOUTUBE_TOKEN_MASDAR`, and Andrew is
not asked for anything.

Evidence: `media/yt-thumb-set.json` at commits `1bd05434` and `7958e4e4`, plus the
video's own `maxresdefault.jpg` showing the designed card.

## How the mistake happened

The first call went to `nflfiz1LXEQ`. That is a mistyped id with two letters
transposed, not the video's id. YouTube answered:

    403 youtube.thumbnail / forbidden / location videoId
    "The thumbnail can't be set for the specified video. The request might not be properly authorized."

and `videos.list` for the same id returned no item at all.

Both of those are exactly what a video id that does not exist produces. I read them
as an access wall, then wrote a note explaining the wall with a distinction that
sounded right: a Manager on the channel is not the same as an OAuth client
authorised for it. It read as analysis. It was a guess sitting on top of a typo.

The corrected id came from the Studio DOM, the read-only probe returned the film's
title and channel, and the set call returned 200 on the first try. Nothing about the
token had ever been wrong.

## How to tell the two apart

Do the read first. `1-yt-probe.yml` takes a video id, runs a read-only `videos.list`
GET and commits `media/yt-probe.json`. If it comes back with a title and a channel,
the token can see the video, and a 403 on a set call is about something else. If it
comes back empty, suspect the id before suspecting access.

    run 18, 27 Dec: nlfIiz1LXEQ -> بالمصدر, "الإيرادات الضريبية زادت ٧٠٪..."
    earlier:        nflfiz1LXEQ -> no item

Same token, same day, two letters apart. A 403 with `location: videoId` next to an
empty read means the id is wrong until it is proven otherwise.

## Rules that came out of this

- **The image and the video are named in the same sentence before a set call runs.**
  "Here is the image" in one message and "the video is X" in another is how the EDGE
  football card landed on a tax film.
- **Every set is verified by looking at YouTube's own image.** Fetch
  `https://i9.ytimg.com/vi/<id>/maxresdefault.jpg` with a cache-busting query, open
  it, and confirm the card. An API 200 says the request was accepted, not that the
  right picture is on the video. This is the standard for both channels.
- **The image has to be a public URL.** `thumbnails.set` fetches it, so a local file
  is written to the repo first (`media/thumbs/<name>.jpg` through `1-write-file.yml`)
  and the Pages URL is checked against the local sha256 before the set call. The
  bytes YouTube reads are then the bytes that were approved.
- **A custom thumbnail can be replaced but never removed.** A wrong one is
  recoverable, which is why the second set overwrites the first and there is no
  third state to fall back to.

## What this changes going forward

Every بالمصدر film gets a designed thumbnail from now on, set the same way and read
back by looking at the image. Click-through on that channel has been close to zero,
and for a day this was believed to be unavailable.

The filename is kept because links point at it. The title says what is true.
