#!/usr/bin/env python3
"""Refuse a push that deletes a name the tree was relying on.

On 2 January `58e1177` replaced `scripts/build_film.py` whole from a stale local copy. To git that is
an ordinary modification: the deleted `crop_record` sat between hundreds of unchanged lines, so the
diff read like a normal edit and nobody had a reason to open it. Three minutes later the build
contract went red on main - "the build records no crop decision" - and the film line was stopped.

A diff cannot catch this, so this does not read the diff. For every file the push touches it builds
the set of names the merge-base version carries and the set the head version carries, and a name that
was there and is gone now fails the push. Names, not lines: a function that moves is fine, a function
that disappears is the thing that hurt.

What counts as a name:

    .py   `def name`, `class name`, MODULE_CONSTANT = , and "key": pairs (a recorded field like
          crop_defaulted is a contract the build writes and other code reads)
    .yml  step `- name: ...`, `id:`, `uses:`, quoted path globs under paths:, and cron strings - a
          step or a watched path that vanishes stops a gate from running, which reads as green

The one exemption is the point of the check being usable: if the commit that touched that file says
`revert:` or `remove:` in its message, losing names there is what was meant, and it passes.

    python3 scripts/revert_guard.py --base <sha> --head <sha>

Exit 0 clean (or skipped with the reason printed), 1 when a name was lost.
"""
import argparse
import os
import re
import subprocess
import sys

PY_DEF = re.compile(r"^[ \t]*(?:async[ \t]+)?def[ \t]+([A-Za-z_]\w*)", re.M)
PY_CLASS = re.compile(r"^[ \t]*class[ \t]+([A-Za-z_]\w*)", re.M)
PY_CONST = re.compile(r"^([A-Z][A-Z0-9_]{2,})[ \t]*=", re.M)
PY_KEY = re.compile(r"""["']([a-z][a-z0-9_]{2,})["'][ \t]*:""")

YAML_STEP = re.compile(r"^[ \t]*-[ \t]*name:[ \t]*(.+?)[ \t]*$", re.M)
YAML_ID = re.compile(r"^[ \t]*(?:id|uses):[ \t]*(.+?)[ \t]*$", re.M)
YAML_PATH = re.compile(r"""^[ \t]*-[ \t]*["']([^"']+)["'][ \t]*$""", re.M)
YAML_CRON = re.compile(r"""cron:[ \t]*["']([^"']+)["']""")

TEXT = (".py", ".yml", ".yaml", ".sh", ".json", ".md")
EXEMPT = ("revert:", "remove:")


def git(*args, **kw):
    r = subprocess.run(["git"] + list(args), cwd=kw.get("cwd"), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def names(path, text):
    """The names this file carries, as a set of 'kind name' strings."""
    out = set()
    ext = os.path.splitext(path)[1].lower()
    if ext == ".py":
        out |= {"def " + m for m in PY_DEF.findall(text)}
        out |= {"class " + m for m in PY_CLASS.findall(text)}
        out |= {"const " + m for m in PY_CONST.findall(text)}
        out |= {"key " + m for m in PY_KEY.findall(text)}
    elif ext in (".yml", ".yaml"):
        out |= {"step " + m for m in YAML_STEP.findall(text)}
        out |= {"uses " + m for m in YAML_ID.findall(text)}
        out |= {"path " + m for m in YAML_PATH.findall(text)}
        out |= {"cron " + m for m in YAML_CRON.findall(text)}
    return out


def show(rev, path):
    code, out, _ = git("show", "%s:%s" % (rev, path))
    return out if code == 0 else None


def exists(rev, path):
    code, _, _ = git("cat-file", "-e", "%s:%s" % (rev, path))
    return code == 0


def last_version(rev, path):
    """The newest commit at or before `rev` that carries this path.

    A delete-and-re-add is two commits: the file is gone in the first, and in the second it comes back
    from whatever copy the uploader had. Comparing against a base where the file does not exist would
    skip it, so the version to compare against is the last one the tree actually had.
    """
    code, out, _ = git("rev-list", rev, "--", path)
    if code != 0:
        return None
    for cand in out.split():
        if exists(cand, path):        # a commit that deleted the path is not a version of it
            return cand
    return None


def exempt(base, head, path):
    """Did the commit that touched this file say it meant to lose something?"""
    code, out, _ = git("log", "--format=%B", "%s..%s" % (base, head), "--", path)
    if code != 0:
        return None
    body = out.lower()
    for marker in EXEMPT:
        if marker in body:
            return marker
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default=os.environ.get("GITHUB_EVENT_BEFORE", ""),
                    help="the commit before the push (default: GITHUB_EVENT_BEFORE)")
    ap.add_argument("--head", default=os.environ.get("GITHUB_SHA", "HEAD"),
                    help="the pushed commit (default: GITHUB_SHA)")
    ap.add_argument("--root", default=".", help="checkout to inspect")
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    head = args.head or "HEAD"

    if not args.base or set(args.base) == {"0"}:
        print("SKIP: no base commit on this push (new branch or a first push), nothing to compare")
        return 0
    code, merge, err = git("merge-base", args.base, head, cwd=root)
    if code != 0:
        print("SKIP: no merge-base between %s and %s, so there is no version to compare against\n%s"
              % (args.base[:7], head[:7], err.strip()))
        return 0
    base = merge.strip()

    # The merge-base is what a branch inherited; the previous head is what main actually had. A merge
    # that reverts a change made on main after the branch forked is invisible to the first and obvious
    # to the second, so both are compared.
    versions = []
    for rev in (base, merge.strip()):
        if rev and rev not in versions:
            versions.append(rev)

    code, out, _ = git("diff", "--name-only", "--diff-filter=ACMRD", base, head, cwd=root)
    if code != 0:
        print("SKIP: git diff failed between %s and %s" % (base[:7], head[:7]))
        return 0
    files = [f for f in out.splitlines() if f.strip() and os.path.splitext(f)[1].lower() in TEXT]

    lost = []
    skipped = []
    unreadable = []
    for path in files:
        if exists(head, path):
            new = show(head, path)
            if new is None:
                unreadable.append(path)   # the object is not in this checkout: judge nothing, say so
                continue
        else:
            new = ""                      # deleted at head: every name in it is gone
        gone = set()
        compared = False
        for rev in versions:
            src = rev if exists(rev, path) else last_version(rev, path)
            if not src:
                continue                  # the path never existed before this push
            old = show(src, path)
            if old is None:
                if path not in unreadable:
                    unreadable.append(path)
                continue
            compared = True
            gone |= names(path, old) - names(path, new)
        if not compared or not gone:
            continue
        marker = exempt(base, head, path)
        if marker:
            skipped.append((path, marker, sorted(gone)))
            continue
        lost.append((path, sorted(gone)))

    print("compared %d changed file(s): head %s, against %s"
          % (len(files), head[:7], " and ".join(v[:7] for v in versions)))
    for path in unreadable:
        print("UNREAD   %s: the blob is not in this checkout, so nothing was judged" % path)
    for path, marker, gone in skipped:
        print("EXEMPT %s: %d name(s) lost, and the commit says %s (%s)"
              % (path, len(gone), marker, ", ".join(gone[:4]) + ("..." if len(gone) > 4 else "")))
    if not lost and not unreadable:
        print("no name was lost without a revert:/remove: in the commit message")
        return 0
    total = 0
    for path, gone in lost:
        total += len(gone)
        print("LOST   %s" % path)
        for name in gone:
            print("         %s" % name)
    if unreadable:
        # A check that cannot read the version before the push cannot say the names are still there.
        # Passing in that state is how a guard becomes decoration, so this fails and says why.
        print("\n%d file(s) could not be judged: the blob is not in this checkout. A name cannot be "
              "checked against a version that is not here, and a check that cannot judge must not pass. "
              "Fetch the history (`fetch-depth: 0`, or `git fetch --unshallow`) and run it again."
              % len(unreadable))
        return 1
    print("\n%d name(s) disappeared from %d file(s). If that was meant - a guard retired, a step removed "
          "for good - say so in the commit message with `remove:` or `revert:` and the push passes. If "
          "it was not meant, something was uploaded whole from an older copy: restore the name from the "
          "merge-base and push again." % (total, len(lost)))
    return 1


if __name__ == "__main__":
    sys.exit(main())
