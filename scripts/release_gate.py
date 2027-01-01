#!/usr/bin/env python3
"""The release gate: the four assets a film release carries, checked before the upload.

A release is not "the mp4". On 31 December a release went out with the master and the 720p and no
subtitles; the caption was uploaded by hand afterwards and the film was fine, but only because someone
noticed. The gate it passed was checking the files it was told about, one at a time. A list of four is
checked once, against all four, or the fifth thing will be the one that goes missing.

    python3 scripts/release_gate.py DIR              # a directory of files about to be released
    python3 scripts/release_gate.py --from-api TAG   # what a published release actually carries
    python3 scripts/release_gate.py DIR --kind reel  # a reel carries no subtitle and no card

Exit 0 only when every required asset is present and passes its own check. Exit 1 otherwise, with one
line per asset saying what is wrong. Nothing here uploads anything: it is the door, not the room.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import urllib.request

REPO = "andrew101018/EDGE"

# name -> (what it must look like, how to find it)
REQUIRED = {
    "daily": {
        "master": dict(match=r"(^video\.mp4$|master.*\.mp4$)", check="video", note="the film itself"),
        "720p": dict(match=r"720.*\.mp4$", check="video", note="the 720p upload copy"),
        "srt": dict(match=r"\.srt$", check="srt", note="the subtitles"),
        "thumb": dict(match=r"(thumb|card).*\.(jpg|jpeg|png)$", check="image", note="the thumbnail card"),
    },
    "reel": {
        "master": dict(match=r"\.mp4$", check="video", note="the reel"),
    },
    "film": {
        "master": dict(match=r"(master|film).*\.mp4$|^video\.mp4$", check="video", note="the film"),
        "720p": dict(match=r"720.*\.mp4$", check="video", note="the 720p upload copy"),
        "srt": dict(match=r"\.srt$", check="srt", note="the subtitles"),
        "thumb": dict(match=r"(thumb|card).*\.(jpg|jpeg|png)$", check="image", note="the thumbnail card"),
    },
}


def atom_order(path):
    """The mp4 box order. moov after mdat plays on a desktop and stalls on the platforms."""
    size = os.path.getsize(path)
    order = []
    with open(path, "rb") as f:
        off = 0
        while off < size:
            f.seek(off)
            h = f.read(8)
            if len(h) < 8:
                break
            n = struct.unpack(">I", h[:4])[0]
            t = h[4:8].decode("latin1")
            if n == 1:
                n = struct.unpack(">Q", f.read(8))[0]
            elif n == 0:
                n = size - off
            if n < 8:
                break
            order.append(t)
            off += n
    return order


def probe(path, entries):
    if shutil.which("ffprobe") is None:
        sys.exit("RELEASE GATE: ffprobe is not installed, so no video or image can be checked")
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", entries,
                          "-of", "default=nw=1:nk=1", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return out.stdout.decode().strip().splitlines()


def fix_faststart(path):
    """Remux in place so moov comes before mdat. A copy, not a re-encode: same bytes, same length.

    On 31 December a master that YouTube and Instagram had accepted was refused by Facebook with
    NOT_FASTSTART, and it was fixed by hand. A remux that runs before the upload is the same repair
    without the manual step, and it costs a copy.
    """
    tmp = path + ".fs.mp4"
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-c", "copy",
                        "-movflags", "+faststart", tmp], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0 or not os.path.exists(tmp) or os.path.getsize(tmp) < 1024:
        if os.path.exists(tmp):
            os.remove(tmp)
        return False
    os.replace(tmp, path)
    return True


def dur_of(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                          "default=nw=1:nk=1", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        return float(out.stdout.decode().strip().splitlines()[0])
    except (IndexError, ValueError):
        return 0.0


def identity_problems(master, expect):
    """Is this file the film, or just a file in a release named after the film's day?

    On 31 December the release called edge-daily-20261231 held an eleven-minute film about Raphinha and
    the film published that evening was a 103-second one. Every asset was present and usable, and the
    gate would have passed it: it was checking a release, not a film. A release name has no authority
    over what is inside it, so the master is compared against the film's own record.
    """
    problems = []
    got = dur_of(master)
    want = expect.get("duration")
    # THE TOLERANCE IS NOT ZERO, AND IT IS NOT FLAT (Main, 1 Jan 22:16). The same master reads 1:48
    # on one surface and 1:50 on another, so an exact comparison would refuse every real film and the
    # gate would be worse than the sleeping one it replaces. A short piece gets one second; a film of
    # three minutes or more gets three, because the disagreement grows with the container. The sha256
    # has no tolerance at all: bytes are bytes.
    if want is not None:
        tol = 3.0 if float(want) >= 180.0 else 1.0
        if abs(got - float(want)) > tol:
            problems.append("is %.2fs but the film is %.2fs (tolerance %.0fs) - this is another film"
                            % (got, float(want), tol))
    want_sha = (expect.get("sha256") or "").lower()
    if want_sha:
        h = hashlib.sha256()
        with open(master, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        got_sha = h.hexdigest()
        if got_sha != want_sha:
            problems.append("sha256 %s.. is not the film's %s.." % (got_sha[:12], want_sha[:12]))
    return problems


def check_video(path):
    problems = []
    if os.path.getsize(path) < 1024:
        problems.append("is %d bytes" % os.path.getsize(path))
    order = atom_order(path)
    if "moov" not in order or "mdat" not in order:
        problems.append("has no moov or no mdat (%s)" % " ".join(order[:6]))
    elif order.index("moov") > order.index("mdat"):
        problems.append("is not faststart: moov sits after mdat")
    dims = probe(path, "stream=width,height")
    if len(dims) < 2:
        problems.append("has no video stream")
    else:
        w, h = int(dims[0]), int(dims[1])
        if w < 640 or h < 360:
            problems.append("is %dx%d" % (w, h))
    dur = probe(path, "format=duration")
    if not dur or not dur[0].replace(".", "").isdigit() or float(dur[0]) < 1.0:
        problems.append("has no usable duration")
    return problems


def check_srt(path):
    problems = []
    text = open(path, encoding="utf-8", errors="replace").read()
    if not text.strip():
        return ["is empty"]
    cues = re.findall(r"(\d\d):(\d\d):(\d\d)[,.](\d\d\d)\s*-->\s*(\d\d):(\d\d):(\d\d)[,.](\d\d\d)", text)
    if not cues:
        problems.append("has no timecoded cue")
    else:
        last = cues[-1]
        if int(last[4]) * 3600 + int(last[5]) * 60 + int(last[6]) < 1:
            problems.append("ends before one second")
    if re.search(r"^WEBVTT", text):
        problems.append("is a .vtt written to a .srt name")
    return problems


def check_image(path):
    problems = []
    if os.path.getsize(path) < 1024:
        problems.append("is %d bytes" % os.path.getsize(path))
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of",
                          "default=nw=1:nk=1", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    dims = out.stdout.decode().strip().splitlines()
    if len(dims) < 2:
        problems.append("is not a readable image")
    else:
        w, h = int(dims[0]), int(dims[1])
        if w < 1280:
            problems.append("is %dx%d, under 1280 wide" % (w, h))
        if abs((w / h) - (16 / 9)) > 0.35:
            problems.append("is %dx%d, not 16:9" % (w, h))
    return problems


CHECKS = {"video": check_video, "srt": check_srt, "image": check_image}


def audit(names, kind):
    """names: the file names a release carries. Returns (rows, missing)."""
    spec = REQUIRED[kind]
    rows, missing = [], []
    for role, rule in spec.items():
        found = [n for n in names if re.search(rule["match"], n, re.I)]
        if not found:
            rows.append((role, "-", ["MISSING: no %s in the release (%s)" % (role, rule["note"])]))
            missing.append(role)
            continue
        rows.append((role, found[0], []))
    return rows, missing


def audit_dir(path, kind):
    names = sorted(os.listdir(path))
    rows, missing = audit(names, kind)
    for role, name, problems in rows:
        if name == "-":
            continue
        rule = REQUIRED[kind][role]
        problems.extend(CHECKS[rule["check"]](os.path.join(path, name)))
        if problems:
            missing.append(role)
    return rows, missing


def audit_api(tag):
    url = "https://api.github.com/repos/%s/releases/tags/%s" % (REPO, tag)
    with urllib.request.urlopen(url, timeout=30) as r:
        d = json.load(r)
    return [a["name"] for a in d.get("assets", [])], d


def report(rows, missing, label):
    print("%s" % label)
    for role, name, problems in rows:
        print("  %-8s %-34s %s" % (role, name, "ok" if not problems else "; ".join(problems)))
    if missing:
        print("RELEASE GATE: %d asset(s) missing or unusable: %s" % (len(missing), ", ".join(missing)))
        print("RELEASE GATE: nothing is uploaded until all four are present")
        return 1
    print("RELEASE GATE: all %d assets present and usable" % len(rows))
    return 0


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--kind", default="daily", choices=sorted(REQUIRED) + ["auto"])
    ap.add_argument("--from-api", metavar="TAG")
    ap.add_argument("--recent", type=int, metavar="N", help="audit the last N published releases")
    ap.add_argument("--prefix", default="", help="with --recent: only tags starting with this")
    ap.add_argument("--expect-duration", type=float, metavar="SECONDS",
                    help="the film's own duration: a master that disagrees is a different film")
    ap.add_argument("--expect-sha256", metavar="HEX",
                    help="the film's own sha256: a master that disagrees is a different film")
    ap.add_argument("--fix-faststart", action="store_true",
                    help="remux any mp4 whose moov sits after mdat, before checking it")
    a = ap.parse_args(argv)
    if a.recent:
        url = "https://api.github.com/repos/%s/releases?per_page=%d" % (REPO, max(a.recent, 1))
        with urllib.request.urlopen(url, timeout=30) as r:
            rels = json.load(r)
        if a.prefix:
            rels = [x for x in rels if x["tag_name"].startswith(a.prefix)]
        rels = rels[:a.recent]
        bad = 0
        print("release                      published   kind   assets  missing")
        for rel in rels:
            names = [x["name"] for x in rel.get("assets", [])]
            # a reel release carries one file and saying it "lacks subtitles" is noise nobody reads.
            tag = rel["tag_name"]
            kind = a.kind
            if a.kind == "auto":
                kind = "daily" if tag.startswith("edge-daily") else ("film" if tag.startswith("film") else "reel")
            rows, missing = audit(names, kind)
            bad += 1 if missing else 0
            print("%-28s %-11s %-6s %6d  %s" % (tag, (rel.get("published_at") or "")[:10], kind,
                                                len(names), ", ".join(missing) or "-"))
        print("RELEASE AUDIT: %d of %d published releases incomplete (drafts are not visible here)"
              % (bad, len(rels)))
        return 1 if bad else 0
    if a.from_api:
        names, d = audit_api(a.from_api)
        rows, missing = audit(names, a.kind)
        # the API can say what a release carries, not whether the bytes are usable
        return report(rows, missing, "%s (%s, %d assets)" % (a.from_api, d.get("published_at"), len(names)))
    if not a.dir:
        ap.error("give a directory of files about to be released, or --from-api TAG")
    if not os.path.isdir(a.dir):
        print("RELEASE GATE: %s is not a directory" % a.dir)
        return 1
    if a.fix_faststart:
        for name in sorted(os.listdir(a.dir)):
            if not name.lower().endswith(".mp4"):
                continue
            full = os.path.join(a.dir, name)
            order = atom_order(full)
            if "moov" in order and "mdat" in order and order.index("moov") > order.index("mdat"):
                if fix_faststart(full):
                    print("  remuxed  %-34s moov now before mdat" % name)
                else:
                    print("  REMUX FAILED %s" % name)
    rows, missing = audit_dir(a.dir, a.kind)
    # the film's identity, when the caller knows it: read from the flags, or from <master>.json beside
    # the master, which is what the build writes.
    expect = {"duration": a.expect_duration, "sha256": a.expect_sha256}
    master_row = next((r for r in rows if r[0] == "master" and r[1] != "-"), None)
    if master_row:
        sidecar = os.path.join(a.dir, os.path.splitext(master_row[1])[0] + ".json")
        if os.path.exists(sidecar) and (expect["duration"] is None and not expect["sha256"]):
            with open(sidecar, encoding="utf-8") as f:
                rec = json.load(f)
            expect = {"duration": rec.get("duration"), "sha256": rec.get("sha256")}
            print("  identity %-34s from %s" % ("", os.path.basename(sidecar)))
        if expect["duration"] is not None or expect["sha256"]:
            probs = identity_problems(os.path.join(a.dir, master_row[1]), expect)
            if probs:
                idx = rows.index(master_row)
                rows[idx] = (master_row[0], master_row[1], probs)
                if "master" not in missing:
                    missing.append("master")
            else:
                print("  identity %-34s matches the film (%s)" % ("",
                      "%.2fs" % expect["duration"] if expect["duration"] is not None else "sha256"))
    return report(rows, missing, "%s (%s)" % (a.dir, a.kind))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
