#!/usr/bin/env python3
"""Diff two YouTube statistics snapshots and say what moved.

media/yt-stats.json is overwritten on every read, so without a diff a run tells you the
numbers and not what changed since the last one. This reads the old snapshot and the new
one and writes the movement: per video, views/likes/comments before and after, the hours
between the two reads, and views per hour; plus videos that appeared and videos that
vanished.

It refuses to invent a baseline. If the old snapshot is missing or unreadable, the diff
says so and reports every video as "new", rather than printing zeros that would look like
a channel that had never been read.

Usage:
  yt_stats_diff.py OLD.json NEW.json [--report OUT.json]
Exit codes: 0 diff written, 3 no usable baseline (diff still written, every video "new").
"""
import json, sys


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        return None, "no previous snapshot at %s" % path
    except Exception as e:
        return None, "previous snapshot unreadable: %s" % e
    if not isinstance(d, dict) or not isinstance(d.get("videos"), list):
        return None, "previous snapshot has no videos list"
    return d, None


def num(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def diff(old, new):
    old_by = {v.get("id"): v for v in (old or {}).get("videos", []) if v.get("id")}
    new_by = {v.get("id"): v for v in (new or {}).get("videos", []) if v.get("id")}
    rows = []
    for vid, nv in new_by.items():
        ov = old_by.get(vid)
        row = {"id": vid, "title": nv.get("title"), "published_at": nv.get("published_at")}
        for k in ("views", "likes", "comments"):
            after, before = num(nv.get(k)), num((ov or {}).get(k))
            row[k + "_before"] = before
            row[k + "_after"] = after
            row[k + "_delta"] = (after - before) if (after is not None and before is not None) else None
        row["new"] = ov is None
        rows.append(row)
    hours = None
    if old and old.get("checked_at") and new.get("checked_at"):
        from datetime import datetime
        try:
            a = datetime.strptime(old["checked_at"], "%Y-%m-%dT%H:%M:%SZ")
            b = datetime.strptime(new["checked_at"], "%Y-%m-%dT%H:%M:%SZ")
            hours = round((b - a).total_seconds() / 3600.0, 2)
        except Exception:
            hours = None
    for r in rows:
        if hours and hours > 0 and r["views_delta"] is not None:
            r["views_per_hour"] = round(r["views_delta"] / hours, 2)
        else:
            r["views_per_hour"] = None
    appeared = [i for i in new_by if i not in old_by]
    vanished = [i for i in old_by if i not in new_by]
    moved = [r for r in rows if (r["views_delta"] or 0) != 0]
    moved.sort(key=lambda r: r["views_delta"] or 0, reverse=True)
    return {
        "old_checked_at": (old or {}).get("checked_at"),
        "new_checked_at": (new or {}).get("checked_at"),
        "hours_between": hours,
        "videos_old": len(old_by),
        "videos_new": len(new_by),
        "appeared": appeared,
        "vanished": vanished,
        "changed": len(moved),
        "unchanged": len(rows) - len(moved),
        "total_views_before": sum(num((old_by.get(r["id"]) or {}).get("views")) or 0 for r in rows),
        "total_views_after": sum(num(new_by[r["id"]].get("views")) or 0 for r in rows),
        "rows": rows,
    }


def main(argv):
    if len(argv) < 3:
        raise SystemExit(__doc__)
    old, why = load(argv[1])
    new, new_why = load(argv[2])
    if new is None:
        raise SystemExit("NEW_SNAPSHOT_UNUSABLE: %s" % new_why)
    d = diff(old, new)
    d["baseline_problem"] = why
    out = argv[argv.index("--report") + 1] if "--report" in argv else None
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        print("diff written to %s" % out)
    print("snapshot %s -> %s (%s h apart)" % (d["old_checked_at"], d["new_checked_at"], d["hours_between"]))
    print("videos %d -> %d | appeared %d | vanished %d | changed %d | unchanged %d"
          % (d["videos_old"], d["videos_new"], len(d["appeared"]), len(d["vanished"]), d["changed"], d["unchanged"]))
    print("views %d -> %d (%+d)" % (d["total_views_before"], d["total_views_after"],
                                    d["total_views_after"] - d["total_views_before"]))
    for r in d["rows"][:15]:
        if r["new"]:
            print("  NEW      %s  %s views" % (r["id"], r["views_after"]))
        elif (r["views_delta"] or 0) != 0:
            print("  %+5d v  %+4d l  %+3d c  %5s v/h  %s  %s"
                  % (r["views_delta"], r["likes_delta"] or 0, r["comments_delta"] or 0,
                     r["views_per_hour"], r["id"], (r["title"] or "")[:48]))
    if d["vanished"]:
        print("  VANISHED:", ", ".join(d["vanished"]))
    if why:
        print("BASELINE PROBLEM:", why, "- every video is reported as new, no deltas invented")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
