#!/usr/bin/env python3
"""Take each guard out on purpose, and require the contract test that names it to fail.

`build-contract.yml` proves the contracts pass. It cannot prove they bite: a test whose guard was
quietly removed still passes while the tree still looks right, and a guard bypassed from somewhere
else - another module, a flag, a workflow - never runs its check at all. On 28 December the caption
band drew two lines on every beat and every frame-level check passed; a test that reads the same
inputs as the check cannot see that either.

So this removes one guard at a time and requires the build to go red naming the test that should have
caught it. A mutated tree that still passes means the guard is not protecting anything, and that is a
failed run here, not a warning: a guard that does not guard is the defect itself.

Runs on the checked-out tree, restores every file it touches, and refuses to start on a file that has
uncommitted changes - the mutation is not allowed to eat anyone's work.

    python3 scripts/tests/mutation_check.py
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Each entry removes one guard and names the contract test that has to notice. The edits are exact
# text, so a guard that moves or is reworded fails to apply here instead of silently stopping being
# tested - that failure is red as well, because it means this file no longer knows the guard.
MUTATIONS = [
    {
        "name": "caption band gate",
        "expect": "caption band",
        "file": "scripts/render.py",
        "edits": [
            # the two caption lines in one band are no longer measured against each other
            ('                if n1.startswith("caption") and n2.startswith("caption"):\n'
             '                    gap = b2[1] - b1[3] if b2[1] >= b1[1] else b1[1] - b2[3]\n'
             '                    if gap < CAPTION_MIN_GAP:\n'
             '                        tight.append((n1, b1, n2, b2, gap))\n'
             '                continue\n',
             '                continue\n'),
            # and a box is no longer required to sit inside the container it names
            ('    inside = {n: b for (n, b, c) in _BOXES if c is None}\n'
             '    out = []\n'
             '    for (n, b, c) in _BOXES:\n'
             '        if c is None or c not in inside:\n'
             '            continue\n'
             '        cb = inside[c]\n'
             '        if b[0] < cb[0] - 0.5 or b[1] < cb[1] - 0.5 or b[2] > cb[2] + 0.5 or b[3] > cb[3] + 0.5:\n'
             '            out.append((n, b, c, cb))\n',
             '    out = []\n'),
        ],
    },
    {
        "name": "crop decision recorded",
        "expect": "crop decision real",
        "file": "scripts/build_film.py",
        "edits": [
            # the marks say a crop was chosen whether or not the renderer chose one
            ('    return {"crop": d.get("mode") or "unknown", "crop_defaulted": bool(d.get("defaulted"))}',
             '    return {"crop": d.get("mode") or "unknown", "crop_defaulted": False}'),
        ],
    },
    {
        "name": "mark drawn on the frames",
        "expect": "mark on frames",
        "file": "scripts/render.py",
        "edits": [
            # the mark's box is still recorded, so every json check still passes; the picture is bare
            ('    d.text((96, 70), "EDGE", font=F(F_LAT, 34), fill=WHITE, anchor="lm")\n'
             '    d.ellipse([200, 62, 224, 86], fill=ORANGE)\n',
             ''),
        ],
    },
]


def fixture():
    """Build the smallest accepted film and let the build's own contracts decide."""
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "tests", "ci_fixture.py")],
                       cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def contract_lines(out):
    """The contract lines the build printed, as (label, verdict) pairs."""
    rows = []
    for line in out.splitlines():
        for verdict in ("PASS", "FAIL"):
            if " %s " % verdict in line:
                rows.append((line.split(" %s " % verdict)[0].strip(), verdict))
                break
    return rows


def dirty(path):
    r = subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "--", path],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode == 0 and bool(r.stdout.decode("utf-8", "replace").strip())


def main():
    files = sorted({m["file"] for m in MUTATIONS})
    for f in files:
        if dirty(f):
            print("%s has uncommitted changes: this check rewrites it and puts it back, so it will "
                  "not run over work in progress" % f)
            return 2

    # The tree has to be green before anything is removed from it, or a mutation "failing" proves
    # nothing about the guard.
    code, out = fixture()
    rows = contract_lines(out)
    if code != 0:
        print("the tree already fails before any guard is removed (%d checks seen):\n%s" % (len(rows), out))
        return 1
    print("baseline: %d checks pass on the checked-out tree (the build's contracts and the licence cases)"
          % len(rows))

    bad = 0
    for m in MUTATIONS:
        path = os.path.join(ROOT, m["file"])
        original = open(path, "rb").read()
        try:
            text = original.decode("utf-8")
            for old, new in m["edits"]:
                if text.count(old) != 1:
                    print("%-26s CANNOT APPLY  %s: the guard this check removes is not there once "
                          "(found %d), so the check no longer knows it" % (m["name"], m["file"], text.count(old)))
                    bad += 1
                    break
                text = text.replace(old, new, 1)
            else:
                open(path, "w", encoding="utf-8").write(text)
                code, out = fixture()
                rows = contract_lines(out)
                caught = [label for (label, verdict) in rows if verdict == "FAIL"]
                named = [label for label in caught if label == m["expect"]]
                if code != 0 and named:
                    print("%-26s RED as it should be  %s FAIL, and the build refused to ship the master"
                          % (m["name"], m["expect"]))
                elif code != 0:
                    print("%-26s WRONG TEST  the run failed on %s, not on %s: the guard may be real but "
                          "another test is what catches it" % (m["name"], caught or "nothing", m["expect"]))
                    bad += 1
                else:
                    print("%-26s STILL GREEN  %s passed with the guard removed: the guard does not "
                          "protect anything" % (m["name"], m["expect"]))
                    bad += 1
        finally:
            open(path, "wb").write(original)
            if open(path, "rb").read() != original:
                print("%-26s RESTORE FAILED  %s is not back to its checked-out bytes" % (m["name"], m["file"]))
                bad += 1

    print("%d of %d guards are load-bearing" % (len(MUTATIONS) - bad, len(MUTATIONS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
