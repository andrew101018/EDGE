# Telegram image route

Settled 18 Dec 2026. How a card or a photo gets onto the Telegram channel, and what the limits are.

## The route: tg-photo-pages.yml

1. Commit the image to the repo under `media/` or `assets/`. Its Pages URL is
   `https://andrew101018.github.io/EDGE/media/<file>.png` (or `.jpg`).
2. Wait for Pages to serve it. Check before dispatching:
   `curl -s -r 0-7 -o /dev/null -w '%{http_code} %{content_type}' <url>`
   It must return `206 image/png` or `206 image/jpeg`. Deploy lag is normally 30 to 60 seconds; a 404 straight after the commit is expected, not a failure.
3. Verify the commit by its blob sha from the contents API against the bytes you meant to upload. A rendered page and a raw fetch can both differ from the blob.
4. Dispatch `tg-photo-pages.yml` with `photo_url`, `caption` (use ` || ` for line breaks) and `dry_run` false. The form defaults `dry_run` to true, so uncheck it or the run only validates.
5. Read the message back at `t.me/edgefootballplatform/<id>` and screenshot it before reporting the link.

## Limits

- A photo caption is capped at **1024 UTF-16 code units**. The workflow rejects anything longer. When a copy runs long, the photo post carries the short version plus the link, and the long version goes to Facebook, where it fits.
- The image must already be live on Pages. The workflow refuses any URL outside `andrew101018.github.io/EDGE/media|assets`, and refuses a file that is not a PNG or JPEG.
- Caption text is Arabic; keep `ص` or `م` after every time, no outlet names, no credit or archive lines.

## tg-card-v2.yml

Dispatch-only. It does not fire on pushes and is not in the repo's recent failed runs. Left in place deliberately on 18 Dec 2026: it will be removed deliberately, not as a hotfix.

## Proven

18 Dec 2026, `t.me/edgefootballplatform/4718`: the Barcelona film thumbnail (`media/barca_thumb.jpg`, blob sha `6881152d7ab`), committed, byte-checked, served with a 206, then posted as a photo with its caption and link.
