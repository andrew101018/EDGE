#!/usr/bin/env python3
"""Assemble one EDGE daily film: stills + the voice lane's clips -> master.mp4.

    python3 build.py episode.json out/master.mp4

episode.json:
{"slug": "20261223",
 "beats": [{"card": "stat", "args": {...}, "caption": "ما يقوله الصوت",
            "audio": "/path/A01.wav", "min_dur": 4.0}, ...]}
"""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R
import vertical as V

FPS = 25
CRF = 20
PAD = 0.45
SILENT_MIN = 4.0


def sh(args):
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        sys.stderr.write(" ".join(args)[:400] + "\n" + p.stderr.decode()[-1200:] + "\n")
        raise SystemExit(1)
    return p


def dur_of(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", path], stdout=subprocess.PIPE)
    return float(p.stdout.decode().strip())


def still(beat, path, mod=R):
    args = dict(beat.get("args") or {})
    args["caption"] = beat.get("caption")
    mod.CARDS[beat["card"]](**args).save(path)


def part(beat, i, workdir, mod=R):
    tag = "v" if mod is not R else "s"
    img = os.path.join(workdir, "%s%02d.png" % (tag, i))
    out = os.path.join(workdir, "%sp%02d.mp4" % (tag, i))
    still(beat, img, mod)
    audio = beat.get("audio")
    if audio and os.path.exists(audio):
        d = dur_of(audio) + PAD
        a_in = ["-i", audio]
        a_filter = ["-af", "apad"]
    else:
        d = SILENT_MIN
        a_in = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        a_filter = []
    d = max(d, float(beat.get("min_dur") or 0))
    cmd = ["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", img] + a_in
    cmd += ["-t", "%.3f" % d] + a_filter
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", str(CRF), "-pix_fmt", "yuv420p",
            "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", out]
    sh(cmd)
    return out, d


def preflight(ep_path):
    """Draw every card before any encoding work.

    A caption that cannot be drawn must fail here, in a second, rather than after the film has been
    assembled around it. Same card functions, same faces, same guard.
    """
    import preflight as P
    n, bad = P.check_episode(ep_path)
    for item in bad:
        print("PREFLIGHT FAIL beat %s (%s): %s" % (item[0], item[1], item[3][:160] or item[2]))
    if bad:
        raise SystemExit("preflight failed - fix the caption, never build around it")
    print("preflight: %d beats drawn clean" % n)


def build(ep, master, mod=R):
    os.makedirs(os.path.dirname(os.path.abspath(master)), exist_ok=True)
    work = tempfile.mkdtemp(prefix="edgefilm-")
    parts, total, marks = [], 0.0, []
    for i, b in enumerate(ep["beats"], 1):
        p, d = part(b, i, work, mod)
        parts.append(p)
        marks.append({"beat": i, "card": b["card"], "start": round(total, 2), "dur": round(d, 2)})
        total += d
        print("beat %02d %-9s %6.2fs  total %6.2f" % (i, b["card"], d, total))
    lst = os.path.join(work, "list.txt")
    with open(lst, "w") as f:
        for p in parts:
            f.write("file '%s'\n" % p)
    sh(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
        "-c", "copy", "-movflags", "+faststart", master])
    info = {"master": master, "seconds": round(dur_of(master), 2), "size": os.path.getsize(master),
            "beats": marks, "slug": ep.get("slug")}
    json.dump(info, open(os.path.splitext(master)[0] + ".json", "w"), ensure_ascii=False, indent=1)
    return info


def vertical_path(master):
    """master_YYYYMMDD.mp4 -> vertical_YYYYMMDD.mp4, beside it. Never "reel": that name let a copy of
    the master stand in for a vertical cut on 25 December."""
    d, name = os.path.split(master)
    if name.startswith("master_"):
        return os.path.join(d, "vertical_" + name[len("master_"):])
    return os.path.join(d, "vertical_" + name)


def main():
    ep = json.load(open(sys.argv[1], encoding="utf-8"))
    preflight(sys.argv[1])
    master = sys.argv[2]
    info = build(ep, master)
    print(json.dumps({k: info[k] for k in ("seconds", "size", "master")}, ensure_ascii=False))
    if "--no-vertical" not in sys.argv:
        vpath = vertical_path(master)
        vinfo = build(ep, vpath, V)
        print(json.dumps({"vertical": vpath, "seconds": vinfo["seconds"], "size": vinfo["size"]},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()
