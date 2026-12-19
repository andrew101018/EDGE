#!/usr/bin/env python3
"""Attach each Short to the playlist of the film it was cut from.

YOUTUBE_TOKEN is the same JSON blob yt-upload.yml uses (refresh_token,
client_id, client_secret); this turns it into an access token, then for every
pair reuses or creates the playlist and adds what is missing from it.

PAIRS is a JSON list of
  {"film": "<video id>", "playlist": "<title, optional>", "shorts": ["<id>", ...]}
With no playlist title the film's own title is used.

Idempotent: playlists are matched by title, items by video id, so a second run
attaches nothing. MODE=plan prints the same record without writing.

Every Short prints one line with its own title and the playlist it went into,
so the run output is a record of what changed, not a tick.
"""
import json, os, sys, urllib.parse, urllib.request, urllib.error

API = "https://www.googleapis.com/youtube/v3"


def die(msg):
    print("FAIL " + msg)
    raise SystemExit(1)


def token():
    raw = (os.environ.get("YOUTUBE_TOKEN") or "").strip()
    if not raw:
        die("YOUTUBE_TOKEN is empty")
    blob = json.loads(raw) if raw.startswith("{") else {"refresh_token": raw}
    rt, cid, csec = blob.get("refresh_token"), blob.get("client_id"), blob.get("client_secret")
    if not (rt and cid and csec):
        die("YOUTUBE_TOKEN is not a refresh blob: keys=%s" % sorted(blob.keys()))
    body = urllib.parse.urlencode({"client_id": cid, "client_secret": csec,
                                   "refresh_token": rt,
                                   "grant_type": "refresh_token"}).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            tok = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        die("token refresh http=%s body=%s" % (e.code, e.read().decode()[:400]))
    print("refresh_ok scope=%s" % tok.get("scope"))
    return tok["access_token"]


def call(acc, method, path, params=None, payload=None):
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Authorization": "Bearer " + acc}
    if data:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        die("%s %s http=%s body=%s" % (method, path, e.code, e.read().decode()[:600]))


def titles(acc, ids):
    out = {}
    ids = list(dict.fromkeys(ids))
    for i in range(0, len(ids), 50):
        d = call(acc, "GET", "/videos", {"part": "snippet",
                                         "id": ",".join(ids[i:i + 50]),
                                         "maxResults": 50})
        for it in d.get("items") or []:
            out[it["id"]] = (it["snippet"].get("title") or "").strip()
    return out


def my_playlists(acc):
    out, page = {}, None
    while True:
        p = {"part": "snippet", "mine": "true", "maxResults": 50}
        if page:
            p["pageToken"] = page
        d = call(acc, "GET", "/playlists", p)
        for it in d.get("items") or []:
            out[(it["snippet"].get("title") or "").strip()] = it["id"]
        page = d.get("nextPageToken")
        if not page:
            break
    return out


def playlist_items(acc, pid):
    out, page = set(), None
    while True:
        p = {"part": "contentDetails", "playlistId": pid, "maxResults": 50}
        if page:
            p["pageToken"] = page
        d = call(acc, "GET", "/playlistItems", p)
        for it in d.get("items") or []:
            v = (it.get("contentDetails") or {}).get("videoId")
            if v:
                out.add(v)
        page = d.get("nextPageToken")
        if not page:
            break
    return out


def add(acc, pid, vid, label, name):
    call(acc, "POST", "/playlistItems", {"part": "snippet"},
         {"snippet": {"playlistId": pid,
                      "resourceId": {"kind": "youtube#video", "videoId": vid}}})
    print("ATTACHED %s | %s | -> %s (%s)" % (vid, label, name, pid))


def main():
    mode = (os.environ.get("MODE") or "plan").strip().lower()
    raw = (os.environ.get("PAIRS") or "").strip()
    if not raw:
        die("PAIRS is empty")
    try:
        pairs = json.loads(raw)
    except ValueError as e:
        die("PAIRS is not JSON: %s" % e)
    if not isinstance(pairs, list) or not pairs:
        die("PAIRS must be a non-empty list")
    acc = token()
    have = my_playlists(acc)
    print("existing_playlists=%d %s" % (len(have), sorted(have)))
    for pair in pairs:
        film = (pair.get("film") or "").strip()
        shorts = [s for s in (pair.get("shorts") or []) if s]
        if not film or not shorts:
            die("pair missing film or shorts: %r" % pair)
        t = titles(acc, [film] + shorts)
        name = (pair.get("playlist") or "").strip()
        if not name:
            name = t.get(film) or ""
            if not name:
                die("no title for film %s (is it on this channel?)" % film)
        pid = have.get(name)
        print("PLAYLIST %r film=%s shorts=%d %s" % (name, film, len(shorts),
                                                    ("reuse " + pid) if pid else "create"))
        if mode == "plan":
            print("PLAN %s | %s | -> %s" % (film, t.get(film, "?"), name))
            for s in shorts:
                print("PLAN %s | %s | -> %s" % (s, t.get(s, "?"), name))
            continue
        if not pid:
            d = call(acc, "POST", "/playlists", {"part": "snippet,status"},
                     {"snippet": {"title": name},
                      "status": {"privacyStatus": "public"}})
            pid = d["id"]
            have[name] = pid
            print("CREATED %s %s" % (pid, name))
        inside = playlist_items(acc, pid)
        if film in inside:
            print("SKIP %s | %s | already in %s" % (film, t.get(film, "?"), name))
        else:
            add(acc, pid, film, t.get(film, "?"), name)
        for s in shorts:
            if s in inside:
                print("SKIP %s | %s | already in %s" % (s, t.get(s, "?"), name))
            else:
                add(acc, pid, s, t.get(s, "?"), name)
    print("DONE mode=%s" % mode)


if __name__ == "__main__":
    main()
