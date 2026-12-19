# Browser and upload route notes

Facts that cost a lane an hour to rediscover.

- Cloud browser, one config: a browser acquired without `--save-cookies` on a config still loads that config's saved cookies and logins, so it can read signed-in pages; it just keeps nothing it does. If the saving browser is held by another task, a non-saving lease on the same config is enough for reading Studio.
- YouTube captions: Studio's manual upload-file caption dialog does not work for us (four attempts across two runs: the file input appears but stays empty and the dialog closes with nothing attached). Known-good route: commit the SRT to the repo, create a release from it with `3-release-from-file.yml`, then run `yt-upload.yml` with `mode=captions`, `release_tag`, `caption_asset`, `video_id` and `language`. The caption step downloads `releases/download/<tag>/<asset>` and uploads it with `isDraft=false`.
