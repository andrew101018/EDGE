"""Keep media/yt-scheduled.json true to the videos.

Why this exists (25 December 2026): the file said ajrjXzQhhvc published at 18:00Z while the
video said 20:00Z, and it said so for hours. The publishing lane read the file, saw the
conflict, and had to ask a person which to believe. A remembered rule ("whatever changes a
slot rewrites this file") is what let it go stale; the rule only holds if the job that moves
a slot writes the file in the same run, which is what this module is for.

Two functions, no I/O of their own so both can be tested:

  upsert(entries, vid, publish_at, privacy, title)
      the new list: the entry for vid replaced, added, or removed. A video is "scheduled"
      only while it is private AND carries a publishAt - once it has gone out, or once its
      schedule is cleared, it does not belong in the file.

  render(entries, written_at, read_at)
      the document: written_at is when the file was written, read_at is when the video was
      read, and publishAtCairo is publishAt + 02:00 so nobody has to do the sum again.
      Cairo is UTC+2 in winter; a slot recorded in one zone and read as the other is a
      two-hour error that publishes on time and leaves a wrong note behind.
"""
import datetime

SOURCE = ("videos.list part=status,snippet; publishAt is what the video reports, "
          "publishAtCairo is that value +02:00")


def cairo(publish_at):
    """publishAt (RFC3339 Z) as the same instant at +02:00."""
    t = datetime.datetime.strptime(publish_at, "%Y-%m-%dT%H:%M:%SZ")
    return (t + datetime.timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%S+02:00")


def upsert(entries, vid, publish_at, privacy, title):
    """Replace, add or drop one video's entry. Returns a new list, sorted by publishAt."""
    kept = [e for e in entries if e.get("id") != vid]
    if publish_at and privacy == "private":
        kept.append({"id": vid, "publishAt": publish_at, "publishAtCairo": cairo(publish_at),
                     "privacyStatus": privacy, "title": title})
    kept.sort(key=lambda e: (e.get("publishAt") or "", e.get("id") or ""))
    return kept


def render(entries, written_at, read_at):
    return {"written_at": written_at, "read_at": read_at, "source": SOURCE,
            "scheduled": entries}


def load(path):
    """The entries in an existing file, or [] if it is missing or unreadable."""
    import json
    import os
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return (json.load(f) or {}).get("scheduled") or []


def now_z():
    return datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
