#!/usr/bin/env python3
"""The native short: the strongest 30-60 seconds of a film, cut on beat boundaries, vertical.

Why this exists (2 January 2027): the native cross-post for a film longer than three minutes is a short,
not a downscaled master - a 720p at 170 kbps is a file to store, not a thing to watch. But nothing in the
line cut one. `make_short.py` in the film lane is zero bytes and is not in this repo at all, so a film
could pass every gate and still ship with no native cross-post, which is the gap this closes.

    python3 scripts/short.py master_20270102.mp4 --vertical vertical_20270102.mp4 --tag edge-daily-20270102
    python3 scripts/short.py master_20270102.mp4 --marks master_20270102.json --start 129 --seconds 45
    python3 scripts/short.py master_20270102.mp4 --explain        # what it would pick, and why

It writes `short_<tag>.mp4` beside the master (or in --out) and prints one JSON line: the window, the beats
it covers, the score, and the runner-up. The cut itself is `crosspost.cut()`, so the file is checked the
same way the cross-post clip is: 30-60 s, portrait, faststart, audible, or no file.

## How "the strongest" is decided

A score has to be a number someone else can recompute, so this is the whole rule:

1. **Candidate windows are beat boundaries.** The build writes `master_<tag>.json` with every beat's start
   and duration. A window runs from one beat's start to another beat's end, so the short begins on a card
   and ends on a card - never mid-sentence, never on half a caption. Windows whose length falls outside
   30-60 s are dropped.
2. **A window with a photograph beats a window of cards.** The marks say which beats are photographs
   (`"card": "photo"`), and a 47-second short that is all cards puts half a phone screen of black in front
   of the viewer - the cards are a long-film style that holds the open, not a short. So windows are ranked
   in tiers: a window whose **first three seconds carry a photograph** first, then a window with any
   photograph in it, then the rest - and only inside a tier does loudness decide. A film with no
   photographs at all has no tiers to rank and falls back to loudness, and the JSON says so.
3. **The score is measured loudness.** For each candidate window, the mean RMS of the film's own audio in
   1-second bins, read from the same vertical cut the short is taken from. Loudest wins. The runner-up is
   printed next to it, so a near-tie is visible instead of hidden.
4. **No marks, no claim.** Without `master_<tag>.json` there are no beat boundaries, so the script falls
   back to the loudest 45 s window and says `"selection": "loudest window (no marks)"`. It never pretends
   to have cut on beats it could not read.

Ties break towards the earlier window. `--start` and `--seconds` override the choice entirely, for the day
the measurement and the editor disagree - and the JSON records which of the two decided.
"""
import argparse
import json
import os
import sys

import crosspost


def marks_for(master):
    """master_20270102.mp4 -> the beats the build wrote beside it, or [] when there are none."""
    stem = os.path.splitext(master)[0]
    for cand in (stem + ".json", os.path.join(os.path.dirname(master), "master.json")):
        if os.path.exists(cand):
            try:
                d = json.load(open(cand, encoding="utf-8"))
            except Exception:
                continue
            beats = d.get("beats") or []
            if beats and all("start" in b and "dur" in b for b in beats):
                return beats
    return []


def windows_from_beats(beats, lo, hi):
    """Every run of consecutive beats whose total length is inside [lo, hi]."""
    out = []
    for i in range(len(beats)):
        total = 0.0
        for j in range(i, len(beats)):
            total += float(beats[j]["dur"])
            if total > hi:
                break
            if total >= lo:
                out.append((i, j, float(beats[i]["start"]), total))
    return out


def rms_profile(path):
    """Mean RMS per 1-second bin, from the film's own audio."""
    _, _ = None, None
    return crosspost.rms_windows(path, 1.0)


def score_window(bins, start, seconds):
    a, b = int(start), int(round(start + seconds))
    part = bins[a:b]
    return (sum(part) / len(part)) if part else 0.0


def choose(master, source, lo=30.0, hi=60.0):
    """The window, the beats it covers, the score, and the runner-up."""
    beats = marks_for(master)
    bins, _ = rms_profile(source)
    if not beats:
        _, start = crosspost.rms_windows(source, 45.0)
        secs = min(45.0, crosspost.duration(source))
        return dict(start=float(start), seconds=float(secs), beats=[], selection="loudest window (no marks)",
                    score=round(score_window(bins, start, secs), 1), runner_up=None, candidates=0)
    cands = windows_from_beats(beats, lo, hi)
    if not cands:
        _, start = crosspost.rms_windows(source, 45.0)
        secs = min(45.0, crosspost.duration(source))
        return dict(start=float(start), seconds=float(secs), beats=[], selection="loudest window (no beats fit)",
                    score=round(score_window(bins, start, secs), 1), runner_up=None, candidates=0)
    photos_in_film = [i for i, b in enumerate(beats) if (b.get("card") or "") == "photo"]
    scored = []
    for i, j, start, secs in cands:
        covered = list(range(i, j + 1))
        pics = [k for k in covered if k in photos_in_film]
        # tier 0: a photograph inside the first three seconds; tier 1: a photograph anywhere in the
        # window; tier 2: cards only. Main, 2 Jan: a short that opens on a card loses the viewer before
        # the first word, and half a phone screen of black is not a short.
        opens_on_photo = any(beats[k]["start"] < start + 3.0 for k in pics)
        tier = 0 if opens_on_photo else (1 if pics else 2)
        scored.append((tier, -score_window(bins, start, secs), start, secs,
                       [k + 1 for k in covered], len(pics)))
    scored.sort(key=lambda t: (t[0], t[1], t[2]))
    best = scored[0]
    if not photos_in_film:
        selection = "loudest beats inside %d-%ds, cut on beat boundaries (the film carries no photograph)" % (lo, hi)
    elif best[0] == 0:
        selection = "opens on a photograph, loudest such window inside %d-%ds, cut on beat boundaries" % (lo, hi)
    elif best[0] == 1:
        selection = "a photograph inside, loudest such window inside %d-%ds, cut on beat boundaries" % (lo, hi)
    else:
        selection = "loudest beats inside %d-%ds, cut on beat boundaries (no window with a photograph fits)" % (lo, hi)
    same_tier = [t for t in scored if t[0] == best[0] and t is not best]
    return dict(start=round(best[2], 2), seconds=round(best[3], 2), beats=best[4],
                selection=selection,
                score=round(-best[1], 1),
                photos_in_window=best[5], photos_in_film=len(photos_in_film),
                runner_up=(round(-same_tier[0][1], 1) if same_tier else None),
                candidates=len(scored))


def build(master, vpath, out_dir=None, tag=None):
    """The whole short in one call, for the film build: choose the window, cut it, return what was made."""
    tag = tag or crosspost.tag_of(master)
    pick = choose(master, vpath)
    info = crosspost.cut(master, tag, out_dir=out_dir, vertical=vpath, seconds=pick["seconds"],
                         start=pick["start"], out_name="short_%s.mp4")
    info.pop("crosspost", None)
    info["selection"] = pick["selection"]
    info["beats"] = pick["beats"]
    info["score"] = pick["score"]
    info["runner_up"] = pick["runner_up"]
    info["photos_in_window"] = pick.get("photos_in_window")
    info["photos_in_film"] = pick.get("photos_in_film")
    return info


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("master")
    ap.add_argument("--tag", help="the film's tag; default: taken from master_YYYYMMDD.mp4")
    ap.add_argument("--vertical", help="the 9:16 cut to take the short from (required unless --crop-master)")
    ap.add_argument("--marks", help="the build's master_<tag>.json (default: found beside the master)")
    ap.add_argument("--start", type=float, help="override the start in the film")
    ap.add_argument("--seconds", type=float, help="override the length, 30-60")
    ap.add_argument("--out", help="directory for short_<tag>.mp4 (default: beside the master)")
    ap.add_argument("--explain", action="store_true", help="print the choice and stop; cut nothing")
    ap.add_argument("--crop-master", action="store_true",
                    help="cut from the 16:9 master when there is no vertical (slices burned-in captions)")
    a = ap.parse_args(argv)
    tag = a.tag or crosspost.tag_of(a.master)
    source = a.vertical
    if not source:
        base = os.path.basename(a.master)
        if base.startswith("master_") and base.endswith(".mp4"):
            source = os.path.join(os.path.dirname(a.master), "vertical_" + base[len("master_"):])
    if not source or not os.path.exists(source):
        if not a.crop_master:
            raise SystemExit("short: no vertical cut at %s - the short is cut from the film's 9:16 cut, not "
                             "cropped from the 16:9 master (pass --crop-master to force it, and the burned-in "
                             "captions will be sliced)" % (source or "(none given)"))
        source = a.master

    if a.start is not None or a.seconds is not None:
        secs = float(a.seconds or 45.0)
        start = float(a.start or 0.0)
        pick = dict(start=start, seconds=secs, beats=[], selection="chosen by hand", score=None,
                    runner_up=None, candidates=0)
    else:
        pick = choose(a.master, source)
    pick["source"] = "vertical" if source != a.master else "master (cropped, captions sliced)"
    if a.explain:
        print(json.dumps(pick, ensure_ascii=False))
        return 0
    info = crosspost.cut(a.master, tag, out_dir=a.out, vertical=source, seconds=pick["seconds"],
                         start=pick["start"], out_name="short_%s.mp4", crop_master=a.crop_master)
    info.pop("crosspost", None)
    info["selection"] = pick["selection"]
    info["beats"] = pick["beats"]
    info["score"] = pick["score"]
    info["runner_up"] = pick["runner_up"]
    print(json.dumps(info, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
