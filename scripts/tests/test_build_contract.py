#!/usr/bin/env python3
"""Four contracts a film build must meet, written as tests that fail on today's builds.

They exist because the film build that produces films is not always the build anyone reads, and three
defects shipped through four different programs unnoticed:

  1. 0.3 s of black on 28 beats  - the long-film build (`assemble30.py`) puts
     `fade=t=in:st=0:d=0.30:color=0x0B0D10` on every beat. The colour is the brand's near-black, not
     pure black, so `blackdetect` at its default threshold never saw it: the fade is measured here by
     what is on screen, not by what the encoder calls black.
  2. 19 clips carrying no marks - the treble build (`ger/`) rendered a batch before marks existed.
  3. a crop decision that falls back to `wide` in silence - the UCL build (`crowd2`, `team2`). No build
     records a crop decision at all, which is why this test fails everywhere it is run.

    python3 test_build_contract.py master.mp4 master.json [episode.json]

Exit 0 when all three pass, 1 otherwise, printing one line per test with the number it measured.
"""
import json, os, subprocess, sys, tempfile

# A frame is "empty" when nothing on it is bright: the fade to 0x0B0D10 peaks around 16, a finished
# card peaks near 250 because the mark, the title or the caption band is on it. The film's cards are
# dark by design (mean about 10 of 255), so a mean-luminance test would call every card black and
# teach nobody anything. Peak luminance is the measurement that separates an empty frame from a dark one.
EMPTY_PEAK = 80
# The defect is a single black frame at the head of a beat, not a stretch: 28 frames is about 1.2 s of
# film, but each one is a flash on a cut, and each one spans zero seconds. A duration threshold can
# never catch it, so the test counts frames.


def luma_series(master):
    """(pts_time, YMAX) for every frame, measured by ffmpeg's own signalstats."""
    fd, path = tempfile.mkstemp(suffix=".txt")
    os.close(fd)
    subprocess.run(["ffmpeg", "-v", "error", "-i", master,
                    "-vf", "signalstats,metadata=print:file=%s" % path,
                    "-an", "-f", "null", "-"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out, t = [], None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if line.startswith("frame:"):
                t = None
                for kv in line.split():
                    if kv.startswith("pts_time:"):
                        try:
                            t = float(kv.split(":", 1)[1])
                        except ValueError:
                            t = None
            elif "signalstats.YMAX=" in line and t is not None:
                try:
                    out.append((t, float(line.rsplit("=", 1)[1])))
                except ValueError:
                    pass
    os.unlink(path)
    return out


def empty_runs(master, peak=EMPTY_PEAK):
    """Every run of frames where nothing on screen is brighter than `peak`, as (start, frames)."""
    series = luma_series(master)
    runs, start, count = [], None, 0
    for t, ymax in series:
        if ymax < peak:
            if start is None:
                start, count = t, 0
            count += 1
        else:
            if start is not None:
                runs.append((start, count))
            start, count = None, 0
    if start is not None:
        runs.append((start, count))
    return runs, series


def test_no_black(master, peak=EMPTY_PEAK):
    """One empty frame is a flash on a cut and fails. Frames are counted, not seconds."""
    runs, series = empty_runs(master, peak=peak)
    if not series:
        return False, "no frames measured - the file did not decode"
    if runs:
        frames = sum(c for _, c in runs)
        fps = 25.0
        if len(series) > 1 and series[-1][0] > series[0][0]:
            fps = (len(series) - 1) / (series[-1][0] - series[0][0])
        return False, ("%d empty frame(s) in %d run(s), %.2fs of film (first at %.2fs, peak below %d)"
                       % (frames, len(runs), frames / fps, runs[0][0], peak))
    peak_min = min(y for _, y in series)
    return True, "no empty frame with peak below %d (darkest frame peaks at %d)" % (peak, peak_min)


def _beats(path):
    info = json.load(open(path, encoding="utf-8"))
    beats = info.get("beats") or []
    for i, b in enumerate(beats):
        b.setdefault("beat", i + 1)
    return info, beats


def test_every_beat_marked(marks_path, episode=None):
    """A beat with no mark cannot be cut, cued or cross-posted to a timestamp."""
    try:
        info, beats = _beats(marks_path)
    except Exception as e:
        return False, "marks file unreadable (%s)" % e
    if not beats:
        return False, "no beats in the marks file"
    missing = [b["beat"] for b in beats if b.get("start") is None or b.get("dur") is None]
    if missing:
        return False, "%d of %d beats carry no start/dur" % (len(missing), len(beats))
    if episode:
        ep = json.load(open(episode, encoding="utf-8"))
        if len(ep.get("beats") or []) != len(beats):
            return False, "episode has %d beats, the marks carry %d" % (len(ep["beats"]), len(beats))
    gaps = []
    for a, b in zip(beats, beats[1:]):
        gap = b["start"] - (a["start"] + a["dur"])
        if abs(gap) > 0.06:
            gaps.append((a["beat"], round(gap, 2)))
    if gaps:
        return False, "gaps between marks: %s" % gaps[:4]
    return True, "all %d beats marked, no gap above 0.06s" % len(beats)


def test_crop_decided(marks_path):
    """A crop that falls back to a default in silence is a decision nobody can audit.

    Recording a crop is not the same as choosing one. A build that writes "crop": "wide" because it
    could not decide has recorded the very defect this test exists to catch, so a beat must also say
    whether the value was chosen or defaulted. Two ways to fail, and the second is the subtle one:
    no crop recorded at all, or a crop recorded with crop_defaulted true - or with no crop_defaulted
    flag, because a build that cannot say whether it chose or defaulted has told nobody anything.
    """
    info, beats = _beats(marks_path)
    undecided = [b["beat"] for b in beats
                 if not (b.get("crop") or b.get("orientation") or b.get("aspect"))]
    if undecided:
        return False, "%d of %d beats record no crop decision (first: beat %s)" % (
            len(undecided), len(beats), undecided[0])
    silent = [b["beat"] for b in beats if b.get("crop_defaulted") is None]
    if silent:
        return False, ("%d of %d beats record a crop but no crop_defaulted flag, so a default cannot "
                       "be told from a choice (first: beat %s)" % (len(silent), len(beats), silent[0]))
    defaulted = [b["beat"] for b in beats if b.get("crop_defaulted") is True]
    if defaulted:
        return False, ("%d of %d beats fell back to a default crop, recorded as crop_defaulted: true "
                       "(first: beat %s)" % (len(defaulted), len(beats), defaulted[0]))
    return True, "every beat records a crop it chose (crop_defaulted false on all %d)" % len(beats)


def test_bar_present(marks_path):
    """The fixed frame's bar must be on every card but the last, at the same coordinates.

    A missing bar fails nothing on its own: every assertion about the bar's position passes when there
    is no bar to measure. Two masters shipped without one on 29 December for exactly that reason, so
    the bar is asserted by its presence first, and then by being the same box on every card.
    """
    info, beats = _beats(marks_path)
    if not beats:
        return False, "no beats in the marks file"
    missing = [b["beat"] for b in beats
               if not (b.get("bar") and b["bar"].get("count") and b["bar"].get("rule"))]
    if missing:
        return False, "%d of %d cards carry no bar (first: beat %s)" % (
            len(missing), len(beats), missing[0])
    # The count is right-aligned, so its right, top and bottom edges are the fixed geometry and its
    # left edge moves with the number of digits: a 10-card film draws "10/10" wider than "1/10".
    # Comparing whole boxes would fail a film whose bar is perfectly aligned.
    shapes = {(b["bar"]["count"][2], b["bar"]["count"][1], b["bar"]["count"][3],
               tuple(b["bar"]["rule"])) for b in beats}
    if len(shapes) != 1:
        return False, "%d different bar geometries across the film: %s" % (len(shapes), list(shapes)[:3])
    right, top, bottom, rule = list(shapes)[0]
    return True, "one bar on all %d cards, count anchored at x=%s y=%s..%s, rule %s" % (len(beats), right, top, bottom, rule)


def _build_mod():
    import importlib, os, sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, root)
    sys.path.insert(0, os.path.join(os.path.dirname(root), "assets", "tools"))
    return importlib.import_module("build_film")


def test_section_guard():
    """An episode whose beats carry no section must not build.

    The title guard measures sections. Given an episode with none, it found nothing to measure and
    passed the film - a gate that passes for lack of input is the defect this file exists to catch.
    """
    B = _build_mod()
    ep = {"slug": "t", "kind": "preview", "beats": [{"card": "stat", "args": {}}]}
    try:
        B.section_guard(ep)
    except SystemExit as e:
        return True, "refused an episode with no sections: %s" % str(e)[:90]
    return False, "an episode with no sections was accepted - the guard is not wired"


def test_title_guard():
    """One heading on three cards must be refused, and two cards must be accepted."""
    B = _build_mod()
    def ep(n, secs_audio="/workspace/edge-daily/voice30/A01.wav"):
        return {"slug": "t", "kind": "preview",
                "beats": [{"card": "pattern", "section": "آخر نص ساعة", "audio": secs_audio,
                           "args": {"title": "x%d" % i}} for i in range(1, n + 1)]}
    try:
        B.title_guard(ep(3))
        return False, "three cards on one section were accepted"
    except SystemExit as e:
        msg = str(e)
    try:
        B.title_guard(ep(2))
    except SystemExit as e:
        return False, "two cards on one section were refused: %s" % str(e)[:80]
    return True, "three cards refused (%s), two cards accepted" % msg[:80]


def test_hold_guard():
    """A held card passes; a card that moves is refused."""
    B = _build_mod()
    fd, still = tempfile.mkstemp(suffix=".mp4"); os.close(fd)
    fd2, moving = tempfile.mkstemp(suffix=".mp4"); os.close(fd2)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                    "color=c=0x203040:s=320x180:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", still],
                   check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                    "testsrc=s=320x180:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", moving],
                   check=True)
    try:
        B.hold_guard(still, {"card": "opening"}, 1)
    except SystemExit as e:
        return False, "a held card was refused: %s" % str(e)[:80]
    try:
        B.hold_guard(moving, {"card": "opening"}, 1)
    except SystemExit as e:
        return True, "held card passed, moving card refused (%s)" % str(e)[:80]
    return False, "a moving opening was accepted - the hold guard does not refuse"


def test_same_picture_guard():
    """Two cards opening on the same framing must be refused; two different ones must pass."""
    B = _build_mod()
    import render as R
    a, b, c = (tempfile.mkstemp(suffix=".png")[1] for _ in range(3))
    args = {"title": "عنوان", "lines": ["سطر"]}
    R.CARDS["pattern"](**args).save(a)
    R.CARDS["pattern"](**args).save(b)
    R.CARDS["pattern"](title="عنوان تاني", lines=["سطر تاني", "وسطر"]).save(c)
    try:
        B.same_picture_guard(a, b, 2)
        return False, "two identical cards were accepted"
    except SystemExit as e:
        msg = str(e)
    try:
        B.same_picture_guard(a, c, 2)
    except SystemExit as e:
        return False, "two different cards were refused: %s" % str(e)[:80]
    return True, "identical refused (%s), different accepted" % msg[:80]


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    master, marks = argv[0], argv[1]
    ep = argv[2] if len(argv) > 2 else None
    checks = [("no black", test_no_black(master)),
              ("every beat marked", test_every_beat_marked(marks, ep)),
              ("crop decided", test_crop_decided(marks)),
              ("bar present", test_bar_present(marks)),
              ("section guard", test_section_guard()),
              ("title guard", test_title_guard()),
              ("hold guard", test_hold_guard()),
              ("same picture guard", test_same_picture_guard())]
    bad = 0
    for name, (ok, detail) in checks:
        print("%-18s %s  %s" % (name, "PASS" if ok else "FAIL", detail))
        bad += 0 if ok else 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
