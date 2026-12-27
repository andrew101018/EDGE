#!/usr/bin/env python3
"""Assert that a clone is current before any claim about what the repo holds.

Usage:
  python3 scripts/clone_check.py [--path .] [--max-age-minutes 10] [--quiet]

Why this exists (Main, 27 Dec 22:23): on 27 Dec the EDGE clone stopped advancing
at about 21:00 because a local edit left the working tree dirty, so every
`git pull --ff-only` aborted with "Your local changes ... would be overwritten by
merge" and nobody read the exit status. For eighty minutes the tree answered
questions about a frozen snapshot, and one of those answers - "the site lane's
uploads are not present" - was acted on by another lane. A read that cannot tell
you whether it is current is not a read.

The rule this enforces: before saying something is or is not in the repo, run
this. It fetches, refuses a dirty tree, refuses a HEAD that is behind the remote,
and refuses a HEAD older than --max-age-minutes. On success it prints one line
carrying the head sha, its commit time, its age and the clean state, so a report
line can quote its own provenance:

  CLONE OK head=<sha> committed=<iso> age=<n>m clean=yes current=yes

Exit 0 only when all four hold. Any other outcome prints CLONE STALE or
CLONE DIRTY with the reason and exits 1, and the honest report line is then
"cannot verify, clone stale" rather than "not present".
"""
import argparse
import datetime
import os
import subprocess
import sys


def git(*args):
    p = subprocess.run(["git"] + list(args), capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--path", default=".")
    ap.add_argument("--max-age-minutes", type=int, default=10)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    os.chdir(args.path)

    code, _, err = git("rev-parse", "--is-inside-work-tree")
    if code != 0:
        print("CLONE STALE not a git work tree: %s" % err[:200])
        return 1

    code, _, err = git("fetch", "--quiet", "origin")
    if code != 0:
        print("CLONE STALE fetch failed: %s" % err[:200])
        return 1

    # A pull can abort for reasons `status` does not show: an untracked file that
    # collides with an incoming path blocks --ff-only exactly as a local edit does
    # (27 Dec, twice in ten minutes). So attempt the pull and report its failure
    # rather than predicting it.
    pull_code, pull_out, pull_err = git("pull", "--ff-only", "--quiet", "origin", "main")
    pull_failed = pull_code != 0

    code, head, _ = git("rev-parse", "HEAD")
    code2, remote, _ = git("rev-parse", "origin/main")
    if code != 0 or code2 != 0:
        print("CLONE STALE cannot resolve HEAD or origin/main")
        return 1

    # Only tracked changes can make a pull abort. Untracked files do not, so
    # they are reported but do not fail the check.
    code, porcelain, _ = git("status", "--porcelain", "--untracked-files=no")
    dirty = bool(porcelain.strip())
    code, untracked, _ = git("status", "--porcelain", "--untracked-files=normal")
    untracked_only = [l for l in untracked.splitlines() if l.startswith("??")]

    code, ts, _ = git("show", "-s", "--format=%cI", "HEAD")
    try:
        committed = datetime.datetime.fromisoformat(ts)
    except Exception:
        print("CLONE STALE cannot read HEAD commit time")
        return 1
    now = datetime.datetime.now(committed.tzinfo)
    age_min = int((now - committed).total_seconds() // 60)

    behind = head != remote
    too_old = age_min > args.max_age_minutes
    ok = (not dirty) and (not behind) and (not too_old) and (not pull_failed)

    line = ("CLONE %s head=%s committed=%s age=%dm clean=%s current=%s"
            % ("OK" if ok else "STALE", head[:12], committed.isoformat(),
               age_min, "yes" if not dirty else "no",
               "yes" if not behind else "no"))
    if untracked_only:
        line += " untracked=%d" % len(untracked_only)
    if not ok:
        reasons = []
        if dirty:
            reasons.append("working tree dirty (a pull would abort): %s"
                           % porcelain.splitlines()[:3])
        if behind:
            reasons.append("HEAD %s is behind origin/main %s" % (head[:12], remote[:12]))
        if too_old:
            reasons.append("HEAD commit is %dm old, limit %dm"
                           % (age_min, args.max_age_minutes))
        if pull_failed:
            reasons.append("git pull --ff-only failed: %s"
                           % (pull_err or pull_out)[:200])
        line += " | " + "; ".join(reasons)
    if not args.quiet or not ok:
        print(line)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
