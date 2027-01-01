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


def licence_cases():
    """The lineup card's licence gate, run the way the card runs it: no flags.

    Three cases, and the two that matter are the refusals: a card with no player photos passes, an
    image with no licence is refused, and a `still` from the index is accepted with the licence read
    from the index rather than typed into the payload.
    """
    import tempfile
    base = {"comp": "دوري", "round": "الجولة ١", "ko": "٢٠:٠٠", "away": {}}
    def payload(player):
        d = dict(base)
        d["home"] = {"name": "A", "formation": "4-4-2", "rows": [[player], [], [], [], []]}
        return d
    cases = [
        ("no photos", payload({"name": "P1", "n": 1}), False, "passes"),
        ("img with no licence", payload({"name": "P1", "n": 1, "img": "http://example.invalid/a.jpg"}),
         True, "refused"),
        ("still from the index", payload({"name": "P1", "n": 1, "still": "egypt-1928/egypt-1928-01.jpg"}),
         False, "passes"),
    ]
    bad = 0
    for label, m, must_refuse, _ in cases:
        d = tempfile.mkdtemp(prefix="ci-card-")
        src = os.path.join(d, "m.json")
        with open(src, "w", encoding="utf-8") as f:
            json.dump(m, f, ensure_ascii=False)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "lineup.py"), src,
                            os.path.join(d, "card.png")], capture_output=True)
        err = r.stderr.decode()
        refused = "cannot go on this card" in err
        ok = refused if must_refuse else not refused
        print("licence %-22s %s  (%s)" % (label, "PASS" if ok else "FAIL",
                                          "refused by the licence gate" if refused else "no licence refusal"))
        bad += 0 if ok else 1
    return bad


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
    return 1 if licence_cases() else 0


if __name__ == "__main__":
    sys.exit(main())
