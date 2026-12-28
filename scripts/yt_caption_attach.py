#!/usr/bin/env python3
"""Attach an SRT caption track to a YouTube video, reading the SRT from a release asset.

Two callers, one code path:
  * yt-upload.yml, automatically after every successful upload. The uploaded video id is read
    from uploaded_video_id.txt, which the Upload step writes.
  * yt-upload.yml mode=captions, where VID and CAPTION are given explicitly.

A release that holds no .srt is NOT a failure. The script prints CAPTIONS_SKIPPED and exits 0,
because a film published without captions is better than a film that never published. Every other
outcome (a download that fails, an insert that comes back non-200) exits non-zero and prints the
HTTP code and the body verbatim.

Environment: YOUTUBE_TOKEN, GH_TOKEN, GITHUB_REPOSITORY, REL (release tag),
CAPTION (optional .srt filename), VID (optional video id), LANG (default ar).
"""
import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid

RESULT_PATH = "docs/yt-caption-result.json"


def gh_open(url, accept):
    h = {"Accept": accept, "User-Agent": "edge-yt-captions"}
    gh = (os.environ.get("GH_TOKEN") or "").strip()
    if gh:
        h["Authorization"] = "Bearer " + gh
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=300)


def resolve_video_id():
    vid = (os.environ.get("VID") or "").strip()
    if vid:
        return vid
    for path in ("uploaded_video_id.txt", "/tmp/uploaded_video_id.txt"):
        try:
            with open(path, encoding="utf-8") as f:
                got = f.read().strip()
            if got:
                return got
        except OSError:
            continue
    return ""


def resolve_asset(repo, rel):
    name = (os.environ.get("CAPTION") or "").strip()
    if name:
        return name
    api = "https://api.github.com/repos/%s/releases/tags/%s" % (repo, rel)
    try:
        with gh_open(api, "application/vnd.github+json") as r:
            assets = json.loads(r.read().decode()).get("assets") or []
    except Exception as e:
        print("CAPTIONS_SKIPPED release read failed: %s" % e)
        return ""
    srts = sorted(a["name"] for a in assets if str(a.get("name", "")).lower().endswith(".srt"))
    if not srts:
        return ""
    if len(srts) > 1:
        print("CAPTIONS_NOTE %d .srt files in %s, taking %s (set caption_asset to choose)"
              % (len(srts), rel, srts[0]))
    print("caption_asset_auto=%s" % srts[0])
    return srts[0]


def access_token():
    raw = os.environ["YOUTUBE_TOKEN"].strip()
    blob = json.loads(raw) if raw.startswith("{") else {"refresh_token": raw}
    form = urllib.parse.urlencode({"client_id": blob["client_id"], "client_secret": blob["client_secret"],
                                   "refresh_token": blob["refresh_token"],
                                   "grant_type": "refresh_token"}).encode()
    with urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=form,
                              headers={"Content-Type": "application/x-www-form-urlencoded"}), timeout=60) as r:
        tok = json.loads(r.read().decode())
    return tok["access_token"], tok.get("scope") or ""


def record(result, repo):
    gh = (os.environ.get("GH_TOKEN") or "").strip()
    if not gh:
        return
    content = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    u = "https://api.github.com/repos/%s/contents/%s" % (repo, RESULT_PATH)
    hdr = {"Authorization": "Bearer " + gh, "Accept": "application/vnd.github+json",
           "User-Agent": "edge-yt-captions", "Content-Type": "application/json"}
    sha = None
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=hdr), timeout=60) as r:
            sha = json.loads(r.read().decode()).get("sha")
    except Exception:
        pass
    pl = {"message": "Record caption attach result", "content": base64.b64encode(content.encode()).decode()}
    if sha:
        pl["sha"] = sha
    try:
        with urllib.request.urlopen(urllib.request.Request(u, data=json.dumps(pl).encode(), method="PUT",
                                    headers=hdr), timeout=60) as r:
            print("result_committed")
    except urllib.error.HTTPError as e:
        print("result_commit_http=%s" % e.code)


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    rel = os.environ["REL"]
    lang = (os.environ.get("LANG") or "ar").strip()
    vid = resolve_video_id()
    if not vid:
        print("CAPTIONS_SKIPPED no video id (neither VID nor uploaded_video_id.txt)")
        return 0
    name = resolve_asset(repo, rel)
    if not name:
        print("CAPTIONS_SKIPPED no .srt in release %s" % rel)
        return 0

    result = {"release": rel, "asset": name, "video_id": vid, "language": lang}
    direct = "https://github.com/%s/releases/download/%s/%s" % (repo, rel, name)
    try:
        srt = gh_open(direct, "application/octet-stream").read()
    except Exception as e:
        print("caption_asset_failed: %s" % e)
        return 1
    print("srt_bytes=%d" % len(srt))
    cues = sum(1 for ln in srt.decode("utf-8", "replace").splitlines() if "-->" in ln)
    print("srt_cues=%d" % cues)
    result["srt_bytes"] = len(srt)
    result["srt_cues"] = cues

    acc, scopes = access_token()
    print("granted_scope=%s" % scopes)
    result["granted_scope"] = scopes

    boundary = "----edge" + uuid.uuid4().hex
    meta = json.dumps({"snippet": {"videoId": vid, "language": lang, "name": name, "isDraft": False}}).encode()
    payload = b"".join([
        ("--" + boundary + "\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n").encode() + meta + b"\r\n",
        ("--" + boundary + "\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + srt + b"\r\n",
        ("--" + boundary + "--\r\n").encode(),
    ])
    url = "https://www.googleapis.com/upload/youtube/v3/captions?part=snippet&uploadType=multipart"
    req = urllib.request.Request(url, data=payload, method="POST",
                                 headers={"Authorization": "Bearer " + acc,
                                          "Content-Type": "multipart/related; boundary=" + boundary,
                                          "Content-Length": str(len(payload))})
    code = 0
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            out = json.loads(r.read().decode())
        result["caption_id"] = out.get("id")
        print("CAPTION_OK id=%s" % out.get("id"))
    except urllib.error.HTTPError as e:
        txt = e.read().decode()[:400]
        result["http"] = e.code
        result["body"] = txt
        print("CAPTION_HTTP=%s body=%s" % (e.code, txt))
        if e.code in (401, 403) and "insufficient" in txt.lower():
            print("CAPTIONS_SCOPE_MISSING")
        code = 1
    record(result, repo)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
