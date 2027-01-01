#!/usr/bin/env python3
"""Build one small film through the real build path, so the contract tests run on CI.

The eleven contracts live in `build()`, which runs on the machine that makes films. Nothing public
proved they pass, so "are they checked?" had no answer better than "on our machine, yes". This script
is the answer: it makes the smallest episode the build will accept - two beats, two tones with their
`points.tsv` - builds it through `build_film.build()`, and lets the build's own contract tests decide.
Exit 0 means every test passed on a film this script built from nothing.

    python3 scripts/tests/ci_fixture.py

Writes into a temporary directory and prints the build's output unchanged: the test lines come from the
build, not from here. A failure in the build is a failure here.
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "assets", "tools"))


def tone(path, seconds=3.0, freq=300):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                    "sine=frequency=%d:duration=%s" % (freq, seconds),
                    "-c:a", "pcm_s16le", path], check=True)


def main():
    import build_film as B
    d = tempfile.mkdtemp(prefix="ci-film-")
    for name in ("A01", "A02"):
        tone(os.path.join(d, name + ".wav"))
    with open(os.path.join(d, "points.tsv"), "w", encoding="utf-8") as f:
        f.write("id\tspeech_start_ms\tspeech_end_ms\tspeech_s\n")
        f.write("A01\t100\t2900\t2.8\n")
        f.write("A02\t100\t2900\t2.8\n")
    ep = {"slug": "ci-film", "kind": "preview", "section": "التجربة", "beats": [
        {"card": "pattern", "section": "التجربة", "audio": os.path.join(d, "A01.wav"),
         "args": {"title": "أول كارت", "lines": ["سطر أول"]}},
        {"card": "pattern", "section": "التجربة", "audio": os.path.join(d, "A02.wav"),
         "args": {"title": "تاني كارت", "lines": ["سطر تاني", "وسطر كمان"]}},
    ]}
    master = os.path.join(d, "out", "master_ci.mp4")
    os.makedirs(os.path.dirname(master), exist_ok=True)
    try:
        info = B.build(ep, master, work=os.path.join(d, "work"))
    except SystemExit as e:
        print("BUILD REFUSED: %s" % e)
        return 1
    print("BUILT %.2fs, %d bytes" % (info.get("seconds", 0), info.get("size", 0)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
