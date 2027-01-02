#!/usr/bin/env python3
"""The cross-post clip: the strongest 30-60 seconds of a film, vertical, named crosspost_<tag>.mp4.

Why this exists (2 January 2027): Andrew's film pY40CCNfLNQ was scheduled for 20:00 with no cross-post
clip anywhere. Across the last thirty releases, zero assets matched `crosspost*` - the film would have
gone out on YouTube and nowhere else, and nothing in the line had ever asked for the file. Main's rule
the same day: the clip is a build output on the same release as the master, and a film without one does
not schedule.

    python3 scripts/crosspost.py master_20270102.mp4 --tag 20270102
    python3 scripts/crosspost.py master_20270102.mp4 --vertical vertical_20270102.mp4 --seconds 45
    python3 scripts/crosspost.py film.mp4 --start 62.5 --check-only      # does this clip pass the gate?

Writes crosspost_<tag>.mp4 beside the master (or in --out), and prints one JSON line: the file, the
start, the seconds, the size, the sha256. Exits non-zero with a sentence when it cannot make a clip that
the release gate would accept - a clip that fails the gate is worse than no clip, because it looks done.

The clip is cut from the film's own 9:16 cut (vertical_<tag>.mp4), never cropped from the 16:9 master:
the master's burned-in captions are laid out for 16:9 and a 9:16 crop slices them in half, which was
measured on 20270101 before this line was written.

The strongest moment is chosen from the film's own audio: the loudest `--seconds`-long window, measured
in 1-second RMS bins. Deterministic, no model, no opinion. A film shorter than 30 s has no clip, and this
says so instead of writing a 26-second "clip" the gate then refuses.
"""
import argparse
import array
import hashlib
import json
import os
import struct
import subprocess
import sys

MIN_S = 30.0
MAX_S = 60.0


def run(args, **kw):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)


def probe(path, what="format=duration"):
    r = run(["ffprobe", "-v", "error", "-show_entries", what, "-of", "default=nw=1:nk=1", path])
    if r.returncode:
        raise SystemExit("crosspost: cannot read %s: %s" % (path, r.stderr.decode()[-300:]))
    return r.stdout.decode().split()


def tag_of(master):
    """master_20270102.mp4 -> 20270102. The tag is the film's own, never invented from the date."""
    base = os.path.basename(master)
    if base.startswith("master_") and base.endswith(".mp4"):
        return base[len("master_"):-len(".mp4")]
    return os.path.splitext(base)[0]


def duration(path):
    got = probe(path)
    return float(got[0]) if got else 0.0


def shape(path):
    got = probe(path, "stream=width,height")
    return (int(got[0]), int(got[1])) if len(got) >= 2 else (0, 0)


def faststart(path):
    """moov before mdat. A clip whose index sits at the end stalls on the platforms it is for."""
    size = os.path.getsize(path)
    order, off = [], 0
    with open(path, "rb") as f:
        while off < size:
            f.seek(off)
            head = f.read(8)
            if len(head) < 8:
                break
            n, kind = struct.unpack(">I4s", head)
            order.append(kind.decode("latin-1"))
            if n == 0:
                break
            if n == 1:
                off += struct.unpack(">Q", f.read(8))[0]
            else:
                off += n
    return "moov" in order and "mdat" in order and order.index("moov") < order.index("mdat")


def rms_windows(path, seconds):
    """Mean loudness per 1-second bin, from the film's own audio, in pure stdlib."""
    r = run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"])
    if r.returncode or not r.stdout:
        raise SystemExit("crosspost: %s has no readable audio, and the strongest moment is chosen by ear"
                         % path)
    pcm = array.array("h")
    pcm.frombytes(r.stdout[: len(r.stdout) // 2 * 2])
    bins = []
    step = 8000
    for i in range(0, len(pcm) - step + 1, step):
        chunk = pcm[i:i + step]
        acc = 0
        for v in chunk:
            acc += v * v
        bins.append((acc / step) ** 0.5)
    if not bins:
        return [], 0.0
    w = max(1, int(round(seconds)))
    if len(bins) <= w:
        return [sum(bins) / len(bins)], 0.0
    means = [sum(bins[i:i + w]) / w for i in range(len(bins) - w + 1)]
    best = max(range(len(means)), key=lambda i: means[i])
    return means, float(best)


def cut(master, tag, out_dir=None, vertical=None, seconds=45.0, start=None, quiet=False,
        crop_master=False, out_name=None):
    total = duration(master)
    if total < MIN_S:
        raise SystemExit("crosspost: %s is %.1fs, and the clip is %d-%ds - there is no clip to cut from a "
                         "film that short, so none is written" % (master, total, MIN_S, MAX_S))
    seconds = min(float(seconds), MAX_S, total)
    if seconds < MIN_S:
        seconds = min(MAX_S, total)
    source = vertical
    if not source or not os.path.exists(source):
        # The clip is cut from the film's own 9:16 cut, never from the master. Cropping the 16:9 master
        # slices the burned-in captions in half - measured on 20270101, where the card read "الهلال
        # يستحوذ وبيني" with both edges cut off. A clip with half a caption is a wrong clip that looks done.
        if not crop_master:
            raise SystemExit("crosspost: no vertical cut at %s - the clip is cut from the film's 9:16 cut, "
                             "not cropped from the 16:9 master (pass --crop-master to force a crop, and the "
                             "burned-in captions will be sliced)" % (vertical or "(none given)"))
        source = master
        sys.stderr.write("crosspost: WARNING cropping the 16:9 master - burned-in captions will be sliced; "
                         "this is not the production path\n")
    if start is None:
        _, start = rms_windows(source, seconds)
    start = max(0.0, min(float(start), max(0.0, total - seconds)))

    out_dir = out_dir or os.path.dirname(os.path.abspath(master))
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, (out_name or "crosspost_%s.mp4") % tag)
    # 9:16 from whatever we are given: cover the frame, then crop the middle. A true vertical source is
    # already 9:16, so the chain is exact for it and a crop for the master.
    vf = ("scale=1080:1920:force_original_aspect_ratio=increase,"
          "crop=1080:1920,setsar=1,fps=30")
    r = run(["ffmpeg", "-y", "-v", "error", "-ss", "%.3f" % start, "-t", "%.3f" % seconds,
             "-i", source, "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
             "-movflags", "+faststart", out])
    if r.returncode:
        raise SystemExit("crosspost: ffmpeg refused %s: %s" % (source, r.stderr.decode()[-400:]))

    d, (w, h) = duration(out), shape(out)
    problems = []
    if not (MIN_S - 0.5 <= d <= MAX_S + 0.5):
        problems.append("is %.1fs against %d-%ds" % (d, MIN_S, MAX_S))
    if h <= w:
        problems.append("is %dx%d and not vertical" % (w, h))
    if not faststart(out):
        problems.append("is not faststart")
    vol = run(["ffmpeg", "-v", "info", "-i", out, "-af", "volumedetect", "-f", "null", "-"])
    tail = vol.stderr.decode("utf-8", "replace")
    if "max_volume" not in tail:
        problems.append("has no audio")
    else:
        mv = float(tail.split("max_volume:")[1].split("dB")[0])
        if mv < -50:
            problems.append("is silent (max_volume %.1f dB)" % mv)
    if problems:
        raise SystemExit("crosspost: %s would not pass the release gate: it %s" % (out, "; ".join(problems)))

    info = {"file": out, "crosspost": out, "tag": tag, "start": round(start, 2), "seconds": round(d, 2),
            "shape": "%dx%d" % (w, h), "size": os.path.getsize(out),
            "sha256": hashlib.sha256(open(out, "rb").read()).hexdigest(),
            "source": "vertical" if source != master else "master (cropped to 9:16, captions sliced)"}
    if not quiet:
        print(json.dumps(info, ensure_ascii=False))
    return info


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("master")
    ap.add_argument("--tag", help="the film's tag; default: taken from master_YYYYMMDD.mp4")
    ap.add_argument("--vertical", help="the 9:16 cut to take the clip from (default: the master, cropped)")
    ap.add_argument("--seconds", type=float, default=45.0, help="clip length, %d-%d (default 45)"
                    % (MIN_S, MAX_S))
    ap.add_argument("--start", type=float, help="start in the film; default: the loudest window")
    ap.add_argument("--out", help="directory for crosspost_<tag>.mp4 (default: beside the master)")
    ap.add_argument("--crop-master", action="store_true",
                    help="cut from the 16:9 master when there is no vertical cut (slices burned-in captions)")
    ap.add_argument("--check-only", action="store_true", help="cut nothing; report whether it would pass")
    a = ap.parse_args(argv)
    tag = a.tag or tag_of(a.master)
    if a.check_only:
        total = duration(a.master)
        print(json.dumps({"master": a.master, "seconds": round(total, 2),
                          "can_cut": total >= MIN_S,
                          "clip_seconds": round(min(MAX_S, total), 2)}, ensure_ascii=False))
        return 0 if total >= MIN_S else 1
    cut(a.master, tag, out_dir=a.out, vertical=a.vertical, seconds=a.seconds, start=a.start,
        crop_master=a.crop_master)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
