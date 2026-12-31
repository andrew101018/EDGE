#!/usr/bin/env python3
"""Refuse to build a film from a copy of the line that is not the line.

Why this exists: on 31 December 2026 the daily film was built from `/workspace/edge-daily`, which is
not a git checkout at all. Nine guards were proven that morning on the merged code in the repo, and
none of them were in the program that actually produced the film. Every gate reported PASS, and the
film came out of different code. A gate that guards code the build does not run is decoration.

    python3 scripts/build_guard.py --repo . --out out/build_provenance.json

What it does, in order, and it stops at the first failure:
  1. `git fetch origin main` and compare HEAD with origin/main. A build from a commit main does not
     have is not a build of the line, whatever the branch is called.
  2. Refuse if any file that shapes the film has uncommitted changes: those bytes are not in any
     commit, so nothing downstream can reproduce them.
  3. Hash every file that shapes the film and write them into the provenance file with the commit
     and the time. The release carries that file, so a film can be traced to the exact bytes of the
     line that drew it.
  4. Print the provenance on one line for the build log.

Exit codes: 0 the copy is the line, 1 it is not, 2 the repo could not be read.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

# Everything that can change what a film looks or sounds like. Add a file here when a new one starts
# shaping the picture, and the guard starts covering it the same day.
SHAPES_THE_FILM = [
    "scripts/build_film.py",
    "scripts/render.py",
    "scripts/vertical.py",
    "scripts/lineup.py",
    "scripts/loudness.py",
    "shared/rules_gate.py",
    "shared/card-rules.md",
    "assets/tools/assets.py",
]


def git(repo, *args):
    p = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".", help="the git checkout the build will run from")
    ap.add_argument("--out", default=None, help="where to write the provenance json")
    ap.add_argument("--allow-unpushed", action="store_true",
                    help="only for a rehearsal on a commit main does not have yet; never for a film")
    args = ap.parse_args()
    repo = os.path.abspath(args.repo)

    rc, _, err = git(repo, "rev-parse", "--is-inside-work-tree")
    if rc != 0 or "true" not in _:
        raise SystemExit("NOT_A_CHECKOUT %s is not a git work tree: the build must run from one, "
                         "not from a copy nobody can name a commit for" % repo)

    git(repo, "fetch", "--quiet", "origin", "main")
    _, head, _ = git(repo, "rev-parse", "HEAD")
    rc, origin_main, _ = git(repo, "rev-parse", "origin/main")
    if rc != 0:
        raise SystemExit("NO_ORIGIN_MAIN could not read origin/main in %s" % repo)
    if head != origin_main and not args.allow_unpushed:
        _, ahead, _ = git(repo, "log", "--oneline", "origin/main..HEAD")
        _, behind, _ = git(repo, "log", "--oneline", "HEAD..origin/main")
        ahead_lines = ahead.splitlines()
        behind_lines = behind.splitlines()
        raise SystemExit(
            "NOT_THE_LINE HEAD is %s, origin/main is %s.\n"
            "not on main (%d):\n%s\n"
            "missing from this copy (%d):\n%s\n"
            "a film built here is not a film of the line. Check out main, or push first."
            % (head[:12], origin_main[:12],
               len(ahead_lines), "\n".join(ahead_lines[:5]) or "(none)",
               len(behind_lines), "\n".join(behind_lines[:5]) or "(none)"))

    _, dirty, _ = git(repo, "status", "--porcelain", "--", *SHAPES_THE_FILM)
    if dirty.strip():
        raise SystemExit("UNCOMMITTED_LINE these files shape the film and are not committed:\n%s\n"
                         "their bytes are in no commit, so the film could not be reproduced." % dirty)

    files = {}
    for rel in SHAPES_THE_FILM:
        path = os.path.join(repo, rel)
        if not os.path.exists(path):
            raise SystemExit("LINE_FILE_MISSING %s is part of the line and is not in this checkout" % rel)
        files[rel] = {"sha256": sha256(path), "bytes": os.path.getsize(path)}

    prov = {
        "commit": head,
        "origin_main": origin_main,
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "repo": repo,
        "files": files,
    }
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(prov, f, ensure_ascii=False, indent=1)
    print("LINE_OK %s files=%d provenance=%s" % (head[:12], len(files), args.out or "-"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
