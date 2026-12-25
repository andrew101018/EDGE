#!/usr/bin/env python3
"""Prune stale draft releases, with a rule rather than a sweep (Main, 25 Dec 2026).

Why this has to run inside Actions: draft releases are invisible to anyone without a
push-scoped token. An unauthenticated GET on this repo returns 66 published releases
and zero drafts, so the drafts cannot even be counted from a task lane, let alone
deleted. This script needs GITHUB_TOKEN with contents: write.

The rule, in the order it is applied:
  1. a draft with no assets goes;
  2. a draft whose name matches a published release - exactly, or as a prefix either
     way - goes, because that film has already published;
  3. anything else stays, and is printed with its assets so a human can account for it.

Nothing is deleted in report mode, which is the default. Run it once with no flag,
read the list, then run it with --delete.

  python3 scripts/prune-drafts.py                # report only
  python3 scripts/prune-drafts.py --delete       # apply the rule
"""
import json
import os
import sys
import urllib.request

API = "https://api.github.com"
REPO = os.environ.get("GITHUB_REPOSITORY", "andrew101018/EDGE")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""


def call(path, method="GET"):
    req = urllib.request.Request(API + path, method=method)
    req.add_header("Authorization", "Bearer " + TOKEN)
    req.add_header("Accept", "application/vnd.github+json")
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode()
        return json.loads(body) if body.strip() else None


def all_releases():
    out, page = [], 1
    while True:
        batch = call("/repos/%s/releases?per_page=100&page=%d" % (REPO, page))
        if not batch:
            break
        out += batch
        if len(batch) < 100:
            break
        page += 1
    return out


def main():
    delete = "--delete" in sys.argv
    if not TOKEN:
        sys.exit("no GITHUB_TOKEN/GH_TOKEN in the environment: this script cannot see drafts without it")
    releases = all_releases()
    published = [r for r in releases if not r["draft"]]
    drafts = [r for r in releases if r["draft"]]
    pub_names = [r["name"] or r["tag_name"] for r in published]
    print("releases: %d (%d published, %d draft)" % (len(releases), len(published), len(drafts)))

    empty, matched, keep = [], [], []
    for r in drafts:
        name = r["name"] or r["tag_name"] or ""
        if not r["assets"]:
            empty.append(r)
        elif any(name and (name == p or p.startswith(name) or name.startswith(p)) for p in pub_names):
            matched.append(r)
        else:
            keep.append(r)

    print("drafts with no assets (delete):", len(empty))
    print("drafts matching a published release (delete):", len(matched))
    print("drafts holding an asset with no published match (KEEP, needs a human):", len(keep))
    for r in keep:
        print("   KEEP name=%r tag=%r created=%s assets=%s"
              % (r["name"], r["tag_name"], (r["created_at"] or "")[:10],
                 [(a["name"], a["size"]) for a in r["assets"]]))

    targets = empty + matched
    if not delete:
        print("\nreport only. %d drafts would be deleted. re-run with --delete." % len(targets))
        for r in targets[:200]:
            print("   would delete name=%r assets=%d" % (r["name"], len(r["assets"])))
        return

    done = 0
    for r in targets:
        try:
            call("/repos/%s/releases/%d" % (REPO, r["id"]), method="DELETE")
            done += 1
        except Exception as e:
            print("FAILED to delete %r (%s): %s" % (r["name"], r["id"], e))
    print("deleted:", done, "of", len(targets))
    left = len(all_releases()) - len([x for x in all_releases() if not x["draft"]])
    print("drafts remaining:", left)


if __name__ == "__main__":
    main()
