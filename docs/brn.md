# Browser and upload route notes

Facts that cost a lane an hour to rediscover.

- Cloud browser, one config: a browser acquired without `--save-cookies` on a config still loads that config's saved cookies and logins, so it can read signed-in pages; it just keeps nothing it does. If the saving browser is held by another task, a non-saving lease on the same config is enough for reading Studio.
- YouTube captions: Studio's manual upload-file caption dialog does not work for us (four attempts across two runs: the file input appears but stays empty and the dialog closes with nothing attached). Known-good route: commit the SRT to the repo, create a release from it with `3-release-from-file.yml`, then run `yt-upload.yml` with `mode=captions`, `release_tag`, `caption_asset`, `video_id` and `language`. The caption step downloads `releases/download/<tag>/<asset>` and uploads it with `isDraft=false`.
- A green workflow run is not a commit. A push retry loop can end without pushing and still exit 0, so read the file back after every write (its blob sha and size, or the row itself) instead of trusting the run status. The status is not the state.
- YouTube Studio's Feature eligibility page has no working direct URL: both `/settings/feature-eligibility` and `/settings/channel/feature-eligibility` return «حدث خطأ», which reads like the page does not exist. The only route in is الإعدادات → القناة → الأهلية لاستخدام الميزات. On 19 Dec all three levels read «مفعّلة» and the page says nothing about clickable description links or about pinning a comment.
