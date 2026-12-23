# Video duplicates on the channel, and what the site does about them

Four titles existed twice on the EDGE channel, so four pairs of site pages carried the same name and
competed with each other in search. Each pair was checked against YouTube itself on 23 December 2026,
not against our own pages: the channel's public uploads playlist (UUNLMhxo5HLbXt8lMdA3RBtg) and each
watch page were read directly.

## Removed uploads

The video is gone from the channel (watch page: "Video unavailable"; absent from the public uploads
playlist). The site page stays at its address as a redirect, canonical on the copy that survived.

| Dead id | Live copy | Title |
| --- | --- | --- |
| -tEejhVCLCs | C91yaYXYw20 | «القمة»: إمتى بقى ماتش الأهلي والزمالك ماتش البلد كلها؟ |
| KD3zJqsxdAc | FdaTsvMt9sY | «الموازنة»: إزاي برشلونة خسر ميسي وهو مش عايز يمشي؟ |

## Re-uploads

Both copies were public, the same length within a second, uploaded a day apart, with the older one
ahead on views. The newer one was set to **unlisted** on 23 December 2026 and the older kept public,
because the older carries the views and the watch history. **The unlisting was done through the
YouTube API using the EDGE uploader token, not in YouTube Studio** — Studio is not reachable from the
shared browser profile, which is signed into a different channel, so anything on the EDGE channel goes
through that token. To undo it, set the visibility back to public with the same token; nothing was
deleted.

| Unlisted id | Public id kept | Title |
| --- | --- | --- |
| ZnEyBKL0Kls | 4gZ8R1kyWmY | اتنين واحد — مصر رجعت المونديال بعد ٢٨ سنة |
| DHsDi6Vyp5o | 4F3ckwB3xxo | أربعة وسبعين واحد ماتوا، والدوري وقف سنتين |

Both unlisted pages are redirects too, canonical on the copy that stayed public. No title was changed
on any of the eight pages: the four live ones keep the names they were published under, and the four
redirect pages carry their own generated title.

The map lives in `videos/videos.json` under `redirects`, so every rebuild regenerates the redirect
pages; `scripts/build_videos.py` writes them and keeps them when it prunes.

## Videos that no longer exist

Three pages pointed at videos that are gone from the channel (oEmbed 404 on 23 December 2026). Their
pages were removed and the ids deleted from `videos.json`; they are deliberately **not** in the redirect
map, because a redirect from a specific video to a generic page is a soft 404 and search treats it as a
broken promise. A page for a video that does not exist should not exist.

| Removed id | Title |
| --- | --- |
| TkDit6S078s | فانتازي الجولة ١٦ — القفل إمتى ومين الكابتن |
| 7KgsIIClBPI | مصر رجعت المونديال بعد ٢٨ سنة وخسرت التلاتة |
| M7KKer7PU | «الباب»: ست سنين ريال مدريد بيخرج من دور الستاشر |

They cannot come back from a stale list: `videos-sync` enumerates the live channel through yt-dlp, and a
video that no longer exists is not in that enumeration, so it is never re-added.
