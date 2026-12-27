# Custom thumbnails on the بالمصدر channel: a known limitation

27 December 2026. The 20:00 film `nflfiz1LXEQ` cannot take a designed thumbnail
through the API, and the reason is narrower than "one token, one channel".

## What we tried, and the answer

`thumbnails.set` on `nflfiz1LXEQ` with the EDGE token returned:

    403 youtube.thumbnail / forbidden / location videoId
    "The thumbnail can't be set for the specified video. The request might not be properly authorized."

The same run's `videos.list` read returned no item at all — no title, no channel.
So the token cannot see the video, which is a different failure from an endpoint
refusing a call it is otherwise allowed to make. Nothing was set, so nothing had
to be undone.

## Why it is not the Manager role

The account behind the token, `andrewgamal471@gmail.com`, is a Manager on the
بالمصدر channel — Andrew added it on 7 December. **Being a Manager on a channel is
not the same as the OAuth client being authorised for that channel.** A Manager
sees the channel in YouTube Studio; an OAuth client sees only the channels linked
to its Google Cloud project, or the channel the token was minted for. The token
here was minted for EDGE, so the client is authorised for EDGE and nothing else.

This distinction cost an hour on 27 December and will cost it again, so it is
written down rather than remembered.

## The two routes out, both one step for someone who holds a credential

1. **A workflow that mints it.** Print the consent URL using the `client_id` from
   the stored secret, take the returned code as a dispatch input, exchange it
   inside the runner, and write the new refresh token straight to a secret. This
   needs a PAT with `secrets:write` stored once. The token must never be printed:
   this repository is public, so its Actions logs are public.
2. **Andrew consents in his own browser.** Sign in on that account, pick the
   بالمصدر channel on the account chooser, and paste the refresh token into
   Settings, Secrets as `YOUTUBE_TOKEN_MASDAR`. No project configuration changes.

Neither is worth asking him for until the gap is shown to matter. See below.

## What decides whether it matters

Whether the auto-generated frame reads as a thumbnail: if it is a card carrying
the number, the gap is small; if it is a blurry mid-transition frame, it is worth
his two minutes. Measure that first, then ask, with the picture.

## Rules that came out of this

- A probe against a live post uses that post's own image or nothing. Setting a
  designed image from another film would have been permanent: a custom thumbnail
  can be replaced but never removed.
- A 403 plus an empty read cannot be told apart from a wrong video id. Ask for the
  id's provenance before drawing a conclusion about access.
