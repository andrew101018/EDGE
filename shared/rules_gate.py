#!/usr/bin/env python3
"""Pin the canonical card rules by hash, from the repo copy, not from a lane's /downloads.

Why this exists: on 29 December 2026 three lanes were found holding two different files under the
name `card-rules.md` - 15,945 bytes at 91b5c104 in one lane and 15,670 bytes at 5b94069b in another -
and each lane's gate reported "match" because each gate compared its file with itself. The merge had
assumed one shared disk, and there is no shared disk: every lane has its own /downloads and its own
/workspace. The repo is the only path all lanes reach.

    import rules_gate; rules_gate.check()      # raises SystemExit if the file is missing or differs
    python3 shared/rules_gate.py               # same check from the shell

The hash below is the contract. A lane that changes the file changes this line in the same commit,
and nothing else in the file changes without that commit.
"""
import hashlib
import os
import sys

CANONICAL_SHA256 = "91b5c10460a634661da8f5724cd26cad926fa44f9556d986b1f41228707a4a82"
CANONICAL_BYTES = 15945
HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, "card-rules.md")


def check(path=None, quiet=False):
    path = path or RULES
    if not os.path.exists(path):
        raise SystemExit("card-rules.md not found at %s - a lane that cannot find the rules does not build" % path)
    blob = open(path, "rb").read()
    got = hashlib.sha256(blob).hexdigest()
    if len(blob) != CANONICAL_BYTES or got != CANONICAL_SHA256:
        raise SystemExit(
            "card-rules.md is not the canonical file: %d bytes, sha256 %s\n"
            "expected %d bytes, sha256 %s\n"
            "refusing to build. Take the file from the repo at shared/card-rules.md; do not edit a lane copy."
            % (len(blob), got, CANONICAL_BYTES, CANONICAL_SHA256))
    if not quiet:
        print("card-rules.md ok: %d bytes, sha256 %s" % (len(blob), got))
    return got


if __name__ == "__main__":
    check(sys.argv[1] if len(sys.argv) > 1 else None)
