# YouTube token: what each call we make needs

Written 23 December 2026 after the FPL captions upload failed at the insert step.
**CORRECTED 28 December 2026 22:23 Cairo, after a live captions insert succeeded.**

The token in `secrets.YOUTUBE_TOKEN` now carries both scopes:

    https://www.googleapis.com/auth/youtube
    https://www.googleapis.com/auth/youtube.force-ssl

Evidence, read the same minute: the refresh-token exchange's own `scope` field, printed by the
dispatch itself (`granted_scope=` in `docs/yt-caption-result.json`, commit `1884099`), and a
`captions.insert` that returned a `caption_id` instead of a 403. The 23 Dec 403 it replaces was
recorded on 19 December, before the re-authorisation of 26 December.

**The 23 Dec version of this file said captions = NO. That was true then and is wrong now.** Any
run that reads a stale copy of it will skip a captions step that would have worked.

Scope requirements below are from Google's YouTube Data API reference, checked 23 Dec 2026.

| Call | Scopes accepted | Do we have it | Used by |
| --- | --- | --- | --- |
| `videos.insert` (upload) | youtube, youtube.upload, youtube.force-ssl, youtubepartner | yes | yt-upload.yml, yt-upload-film.yml, yt-upload-draft.yml |
| `videos.update` (status, description) | youtube, youtube.force-ssl | yes | yt-set-privacy.yml, yt-set-unlisted.yml, yt-embeddable.yml |
| `videos.delete` | youtube, youtube.force-ssl | yes | video-library.yml |
| `videos.list` (status, snippet, statistics) | any read/write scope | yes | every probe |
| `thumbnails.set` | youtube, youtube.upload, youtube.force-ssl, youtubepartner | yes | yt-upload-film.yml:422, yt-upload-draft.yml:380 |
| `playlists.insert`, `playlistItems.insert` | youtube, youtube.force-ssl, youtubepartner | yes | yt-playlists.yml |
| `captions.insert` | youtube.force-ssl, youtubepartner | **YES** (28 Dec) | yt-captions.yml, yt-upload.yml mode=captions, scripts/yt_caption_attach.py |
| `captions.list` (read back) | youtube.force-ssl, youtubepartner | **YES** (28 Dec) | yt-captions.yml read-back, yt-upload.yml scope probe |
| `captions.download` | youtube.force-ssl, youtubepartner | **YES** (28 Dec, same scope) | not used yet |
| `commentThreads.insert`, `comments.insert` (replying to comments) | youtube.force-ssl only | **YES** (28 Dec, same scope) | not used yet |
| YouTube Analytics API (`reports.query`) | yt-analytics.readonly (different API) | **NO** | not used; view counts come from `videos.list` statistics instead |

## The two that will bite

**Captions - FIXED 28 Dec.** Until 26 December plain `/youtube` was the only scope, which is not
enough for any of the three captions methods. The token now carries `youtube.force-ssl` as well, and
a real insert on `HijQr0y37Ho` returned a `caption_id` (28 Dec 22:26). The wiring that attaches
captions automatically after every upload is `scripts/yt_caption_attach.py`; the one-line step that
calls it lives in `yt-upload.yml` and has to be added by a token that may write workflow files.

Historical note, kept because it is why the check exists:
The insert is the one people notice, but the read-back fails too, so a workflow that
only checks the insert scope still dies one step later. That is exactly what happened
on 23 Dec: `yt-upload.yml` counted `/youtube` as captions-capable, wrote
`captions_scope_present=True` into `docs/yt-scopes.txt`, and the probe three lines
below it returned 403. The check now requires `youtube.force-ssl` or `youtubepartner`,
and the captions path in `yt-upload.yml` refuses to run without it rather than burning
a 400-unit insert call that cannot succeed.

**Comment replies.** `commentThreads.insert` accepts `youtube.force-ssl` and nothing
else. No lane replies to YouTube comments today, so nothing is broken, but the day one
does, it needs the same re-authorisation as captions.

## What re-authorisation took (done 26 December 2026)

One OAuth consent with `https://www.googleapis.com/auth/youtube.force-ssl` added (it implies the
plain `youtube` permissions, but the token carries both), then the refresh token in
`secrets.YOUTUBE_TOKEN` replaced. Verified live on 28 December: `granted_scope` printed both
scopes and a captions insert succeeded.
