# YouTube token: what each call we make needs

Written 23 December 2026 after the FPL captions upload failed at the insert step.
The token in `secrets.YOUTUBE_TOKEN` holds exactly one scope:

    https://www.googleapis.com/auth/youtube

Evidence: the refresh-token exchange's own `scope` field (recorded in
`media/yt-channel-probe.json`), `tokeninfo` in `docs/yt-scopes.txt`, and a live
`captions.list` call that returns 403 `insufficientPermissions`.

Scope requirements below are from Google's YouTube Data API reference, checked 23 Dec 2026.

| Call | Scopes accepted | Do we have it | Used by |
| --- | --- | --- | --- |
| `videos.insert` (upload) | youtube, youtube.upload, youtube.force-ssl, youtubepartner | yes | yt-upload.yml, yt-upload-film.yml, yt-upload-draft.yml |
| `videos.update` (status, description) | youtube, youtube.force-ssl | yes | yt-set-privacy.yml, yt-set-unlisted.yml, yt-embeddable.yml |
| `videos.delete` | youtube, youtube.force-ssl | yes | video-library.yml |
| `videos.list` (status, snippet, statistics) | any read/write scope | yes | every probe |
| `thumbnails.set` | youtube, youtube.upload, youtube.force-ssl, youtubepartner | yes | yt-upload-film.yml:422, yt-upload-draft.yml:380 |
| `playlists.insert`, `playlistItems.insert` | youtube, youtube.force-ssl, youtubepartner | yes | yt-playlists.yml |
| `captions.insert` | youtube.force-ssl, youtubepartner | **NO** | yt-captions.yml, yt-upload.yml mode=captions |
| `captions.list` (read back) | youtube.force-ssl, youtubepartner | **NO** | yt-captions.yml read-back, yt-upload.yml scope probe |
| `captions.download` | youtube.force-ssl, youtubepartner | **NO** | not used yet |
| `commentThreads.insert`, `comments.insert` (replying to comments) | youtube.force-ssl only | **NO** | not used yet |
| YouTube Analytics API (`reports.query`) | yt-analytics.readonly (different API) | **NO** | not used; view counts come from `videos.list` statistics instead |

## The two that will bite

**Captions.** Plain `/youtube` is not enough for any of the three captions methods.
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

## What re-authorisation would take

One OAuth consent with `https://www.googleapis.com/auth/youtube.force-ssl` added (it
implies the plain `youtube` permissions, so it can replace the current scope rather
than sit beside it), then the refresh token in `secrets.YOUTUBE_TOKEN` replaced. Not
worth asking Andrew for over captions alone.
