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


def test_beat_marks_contiguous(marks_path, episode=None):
    """The beat marks in the marks file tile the film: a beat with no mark cannot be cut or cued.

    This is about the beat table, not about the EDGE mark on the picture - that is test_mark_on_frames,
    and the old name made the two look like one check."""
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


def _frames_per_beat(fps):
    return 60.0 / 90.0 * fps


def test_cut_on_grid(marks_path, master=None):
    """Every cut must land on the 90 BPM grid, and the tolerance is the film's own half frame.

    Why the half frame and not a comfortable number: at 25 fps one 90 BPM beat is 16.667 frames, so
    the grid is unreachable at any tolerance wider than half a frame, and a wider tolerance would
    pass the exact defect this gate exists for. Measured on 31 December's film: the cuts drifted
    13.3 ms per beat to 106.7 ms by beat 16, and a gate set at "about a tenth of a second" would
    have called that a pass.
    """
    import json as _json
    import subprocess as _sub
    beats = _json.load(open(marks_path, encoding="utf-8"))["beats"]
    fps = 25.0
    if master:
        try:
            out = _sub.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                            "-show_entries", "stream=r_frame_rate", "-of", "default=nw=1:nk=1",
                            master], capture_output=True, text=True, check=True).stdout.strip()
            num, _, den = out.partition("/")
            fps = float(num) / float(den or 1)
        except Exception:
            pass
    grid = 60.0 / 90.0
    tol = 0.020  # main, 31 Dec: any cut more than 20 ms off the grid fails the build
    worst = (0, 0.0)
    for b in beats[1:]:
        err = abs(b["start"] - round(b["start"] / grid) * grid)
        if err > worst[1]:
            worst = (b["beat"], err)
    if worst[1] > tol:
        return False, ("beat %d lands %.1f ms off the 90 BPM grid at %.1f fps, tolerance is %.1f ms "
                       "(main, 31 Dec) - %d frames per beat is %.3f, so the grid cannot be hit by "
                       "rounding each part; render at 30 fps (20 frames a beat) or cut in multiples "
                       "of 3 beats"
                       % (worst[0], worst[1] * 1000, fps, tol * 1000, round(_frames_per_beat(fps)),
                          _frames_per_beat(fps)))
    return True, "every cut within %.1f ms of the grid at %.1f fps (worst: beat %d at %.1f ms)" % (
        tol * 1000, fps, worst[0], worst[1] * 1000)


def _has_photo(beat):
    args = beat.get("args") or {}
    if isinstance(args, str):
        return ("photo" in args) or ("'path'" in args)
    return bool(args.get("photo") or args.get("path"))


def test_photo_density(marks_path, episode_path):
    """No more than ten cards in a row without a real photograph behind them.

    The count is over the film as built, so it reads the episode for which beats carry a photograph
    and the marks for their order. A card that shows a picture is a card the viewer can look at; ten
    cards of type in a row is a slideshow, which is the thing the rule forbids.
    """
    import json as _json
    beats = _json.load(open(marks_path, encoding="utf-8"))["beats"]
    ep = _json.load(open(episode_path, encoding="utf-8"))
    by_num = {i + 1: b for i, b in enumerate(ep["beats"])}
    run = best = 0
    run_from = best_from = None
    for b in beats:
        src = by_num.get(b["beat"], {})
        if _has_photo(src):
            run, run_from = 0, None
        else:
            if run == 0:
                run_from = b["beat"]
            run += 1
            # the start is carried with the length: reading it off the last run examined reported
            # beat 15 for a run that actually began at beat 7.
            if run > best:
                best, best_from = run, run_from
    if best > 10:
        return False, ("%d cards in a row without a photograph, from beat %d - the limit is 10 "
                       "(a slideshow starts there)" % (best, best_from))
    return True, "longest run with no photograph is %d cards, from beat %s (limit 10)" % (best, best_from)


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
    # the audio is made here, not borrowed from a lane's working directory: a test that only runs on
    # one machine proves nothing about the code.
    d = tempfile.mkdtemp(prefix="title-guard-")
    secs_audio = os.path.join(d, "A01.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=6",
                    "-c:a", "pcm_s16le", secs_audio], check=True)
    with open(os.path.join(d, "points.tsv"), "w", encoding="utf-8") as f:
        f.write("id\tspeech_start_ms\tspeech_end_ms\tspeech_s\n")
        f.write("A01\t200\t6200\t6.0\n")
    def ep(n):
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


def test_number_faces():
    """A punctuated number must be printed in a face that has the punctuation.

    On 31 December the big number on a stat card was drawn in Kufi, which has no hyphen and no full
    stop: "2-0" came out as "2" + a notdef box + "0", "62.8" the same, and eight of eight tests
    passed while it was in the master. The Arabic faces are not expected to carry Latin punctuation -
    that is why numstr routes a punctuated number to a Latin face. What this checks is the route:
    every punctuation a card can print must be drawable by the face the card ends up using.
    """
    import os, sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, root)
    sys.path.insert(0, os.path.join(os.path.dirname(root), "assets", "tools"))
    import render as R
    samples = {"hyphen": "2-0", "full stop": "62.8", "percent": "99.7%", "colon": "1:24",
               "digits": "0123456789", "comma": "6,810,966", "slash": "1/16"}
    bad = []
    # the Latin face must draw every sample: it is the face the route sends punctuation to
    for label, text in samples.items():
        miss = R.missing_glyphs(text, R.F_LAT)
        if miss:
            bad.append(("F_LAT", label, miss))
    # and the route itself must be right: punctuated -> Latin face, plain digits -> the Arabic face
    for text in ("2-0", "62.8", "99.7%", "1:24", "6,810,966", "1/16"):
        chosen = R.F_LAT if any(ch in text for ch in "-:/.,%") else R.F_B
        miss = R.missing_glyphs(text, chosen)
        if miss:
            bad.append(("route for %r" % text, chosen.split("/")[-1], miss))
    for text in ("104", "308"):
        miss = R.missing_glyphs(text, R.F_B)
        if miss:
            bad.append(("plain digits on the Arabic face", text, miss))
    # and the card itself: whatever face stat() picks for the number must be able to draw it. This is
    # the check that would have caught the 31 December defect, where the route existed and the card
    # simply did not take it.
    drawn = []
    orig = R.num
    def spy(d, xy, text, font, fill, anchor="mm"):
        miss = R.missing_glyphs(str(text), getattr(font, "path", None))
        if miss:
            drawn.append((str(text), miss))
        return orig(d, xy, text, font, fill, anchor)
    R.num = spy
    try:
        for value in ("2-0", "62.8", "99.7%", "104"):
            R.CARDS["stat"](number=value, label="عنوان", context="سياق", caption="سطر.")
    finally:
        R.num = orig
    if drawn:
        bad.append(("stat card draws a number its face cannot print", drawn[:3]))
    if bad:
        return False, "%d face/glyph pairs cannot draw what a card prints: %s" % (len(bad), bad[:4])
    return True, ("Latin face draws all %d samples, the numstr route lands correctly, plain digits on Kufi, "
                  "and the stat card draws 2-0 / 62.8 / 99.7%% / 104 in faces that have those glyphs" % len(samples))


def test_caption_band():
    """The caption band, measured on the drawn boxes: lines do not touch, and lines sit inside it.

    On 28 December four frames were approved by eye and every one of them was a caption that happened
    to draw on one line. The band in fact drew two lines on every beat, and on two of them the line
    boxes overlapped by 3 px with five more touching. The other half of the defect is the one a viewer
    sees first: a line can be inside the frame and still sit on the band's edge or above it, because
    the safe-area check only knows about the frame. So this test refuses to pass unless the caption it
    draws actually wraps, requires a positive gap between the boxes, and requires every caption box to
    be inside the band it names. Then it fires both guards deliberately to prove they are wired.
    """
    import os, sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, root)
    sys.path.insert(0, os.path.join(os.path.dirname(root), "assets", "tools"))
    import render as R
    from PIL import Image

    long_caption = ("آخر نص ساعة من الماتش هو اللي بيحسم كل حاجة، والتبديلات بتفرق أكتر من الخطة "
                    "لأن الدكة الأطول بتكسب الدقايق الأخيرة")
    R._BOXES.clear()
    R.cap(Image.new("RGB", (R.W, R.H), (10, 11, 14)), long_caption)
    caps = [b for (n, b, c) in R._BOXES if n.startswith("caption")]
    band = [b for (n, b, c) in R._BOXES if n == "band"]
    if len(caps) < 2:
        return False, ("the caption drew on %d line(s): the two-line case is the one that failed on "
                       "28 December and it is the only one this test can judge" % len(caps))
    if not band:
        return False, "the caption band recorded no box, so nothing can be checked against it"
    bb = band[0]
    outside = [tuple(round(v) for v in b) for b in caps
               if b[0] < bb[0] - 0.5 or b[1] < bb[1] - 0.5 or b[2] > bb[2] + 0.5 or b[3] > bb[3] + 0.5]
    if outside:
        return False, "caption boxes outside the band %s: %s" % (tuple(round(v) for v in bb), outside)
    caps.sort(key=lambda b: b[1])
    gaps = [round(caps[i + 1][1] - caps[i][3], 1) for i in range(len(caps) - 1)]
    floor = getattr(R, "CAPTION_MIN_GAP", 1.0)
    if min(gaps) < floor:
        return False, "caption lines touch: %d lines, box-to-box gaps %s px" % (len(caps), gaps)
    # and both guards have to fire when the case they describe is handed to them: a guard nobody has
    # seen fire is a guard nobody knows works.
    fired = []
    R._BOXES.clear()
    R._box("band", (120, 900, R.W - 120, 1000))
    R._box("caption1", (200, 900, 900, 940), container="band")
    R._box("caption2", (200, 940, 900, 980), container="band")
    try:
        R.check_layout("probe touching")
    except SystemExit as e:
        fired.append(str(e).splitlines()[-1].strip())
    R._BOXES.clear()
    R._box("band", (120, 900, R.W - 120, 1000))
    R._box("caption1", (200, 870, 900, 910), container="band")
    try:
        R.check_layout("probe outside")
    except SystemExit as e:
        fired.append(str(e).splitlines()[-1].strip())
    if len(fired) < 2:
        return False, ("only %d of the two guards fired: touching boxes and a box outside the band must "
                       "both be refused (fired: %s)" % (len(fired), fired))
    return True, ("%d lines, min gap %.1f px, all inside the band; touching refused and outside refused (%s)"
                  % (len(caps), min(gaps), " | ".join(f[:60] for f in fired)))


def test_crop_decision_is_real():
    """The crop a beat records must come from the renderer's measurement, not from a constant.

    `test_crop_decided` reads `crop_defaulted` and refuses a true value - but the build used to write
    `"crop_defaulted": False` for every beat, so that test measured a constant. This one makes the
    renderer do the work: a photograph that covers the frame without being blown up records a real
    crop, and a photograph that has to be upscaled past the limit records a fallback. Then it asks the
    build what it would write for that beat, and requires the two answers to differ.
    """
    import os, sys, tempfile
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, root)
    sys.path.insert(0, os.path.join(os.path.dirname(root), "assets", "tools"))
    import render as R
    import build_film as B
    from PIL import Image

    if not hasattr(B, "crop_record"):
        return False, ("the build records no crop decision: crop_defaulted is a constant in the marks, "
                       "so a silent fallback cannot be seen")

    d = tempfile.mkdtemp(prefix="ci-crop-")
    normal = os.path.join(d, "normal.jpg")
    tall = os.path.join(d, "tall.jpg")
    Image.new("RGB", (1600, 1067), (40, 80, 40)).save(normal, "JPEG")
    Image.new("RGB", (400, 2400), (30, 40, 90)).save(tall, "JPEG")

    out = {}
    for label, path in (("normal", normal), ("tall", tall)):
        R._BOXES.clear()
        R.CARDS["photo"](path=path, label="صورة", licence="CC0")
        out[label] = B.crop_record(R, {"args": {"path": path}})

    if out["normal"]["crop_defaulted"] is not False:
        return False, "a photograph that covers the frame was recorded as a defaulted crop: %s" % out["normal"]
    if out["tall"]["crop_defaulted"] is not True:
        return False, ("a photograph upscaled %.1fx to cover the frame was recorded as a real crop: %s"
                       % (R._CROP.get("upscale", 0), out["tall"]))
    if out["normal"]["crop"] == out["tall"]["crop"]:
        return False, "both photographs recorded the same crop %r" % out["normal"]["crop"]
    return True, ("normal 1600x1067 -> %r defaulted=%s; tall 400x2400 -> %r defaulted=%s"
                  % (out["normal"]["crop"], out["normal"]["crop_defaulted"],
                     out["tall"]["crop"], out["tall"]["crop_defaulted"]))


def test_mark_on_frames(master, marks_path, max_samples=24):
    """The EDGE mark has to be on the picture, measured on the pixels of the encoded master.

    On 28 December nineteen clips went out with no mark. `test_bar_present` reads boxes out of the
    marks file, which the build writes whether or not the renderer drew anything - so a film with no
    watermark could pass every JSON check there is. This test opens the master, cuts the corner where
    the mark lives on each sampled beat, and requires the white letters and the orange dot to be there.
    """
    import tempfile
    from PIL import Image
    try:
        beats = json.load(open(marks_path, encoding="utf-8"))["beats"]
    except Exception as e:
        return False, "marks file unreadable (%s)" % e
    if not beats:
        return False, "no beats in the marks file"
    if len(beats) <= max_samples:
        picked = beats
    else:
        step = (len(beats) - 1) / float(max_samples - 1)
        idx = sorted({int(round(i * step)) for i in range(max_samples)} | {0, len(beats) - 1})
        picked = [beats[i] for i in idx]
    d = tempfile.mkdtemp(prefix="ci-mark-")
    missing = []
    weakest = None
    for b in picked:
        t = float(b["start"]) + min(0.4, max(0.1, float(b["dur"]) / 2.0))
        png = os.path.join(d, "m%03d.png" % b["beat"])
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % t, "-i", master,
                            "-frames:v", "1", "-vf", "crop=170:52:80:44", "-y", png],
                           capture_output=True)
        if not os.path.exists(png):
            missing.append((b["beat"], "frame not extracted"))
            continue
        raw = Image.open(png).convert("RGB").tobytes()
        peak = max(raw)
        orange = sum(1 for i in range(0, len(raw), 3)
                     if raw[i] > 200 and 90 < raw[i + 1] < 190 and raw[i + 2] < 80)
        if peak < 120 or orange < 20:
            missing.append((b["beat"], "peak %d, orange %d px" % (peak, orange)))
        if weakest is None or peak < weakest[1]:
            weakest = (b["beat"], peak, orange)
    if missing:
        return False, ("the EDGE mark is not on %d of %d sampled beats (first: beat %s, %s)"
                       % (len(missing), len(picked), missing[0][0], missing[0][1]))
    return True, ("mark present on %d of %d beats sampled (weakest beat %s: peak %d, orange %d px)"
                  % (len(picked), len(beats), weakest[0], weakest[1], weakest[2]))


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    master, marks = argv[0], argv[1]
    ep = argv[2] if len(argv) > 2 else None
    checks = [("no black", test_no_black(master)),
              ("beat marks contiguous", test_beat_marks_contiguous(marks, ep)),
              ("crop decided", test_crop_decided(marks)),
              ("bar present", test_bar_present(marks)),
              ("section guard", test_section_guard()),
              ("title guard", test_title_guard()),
              ("hold guard", test_hold_guard()),
              ("same picture guard", test_same_picture_guard()),
              ("number faces", test_number_faces()),
              ("caption band", test_caption_band()),
              ("crop decision real", test_crop_decision_is_real()),
              ("cut on the grid", test_cut_on_grid(marks, master)),
              ("mark on frames", test_mark_on_frames(master, marks)),
              ("photo density", test_photo_density(marks, ep) if ep else
               (False, "no episode given, so the photograph rule cannot be measured"))]
    bad = 0
    for name, (ok, detail) in checks:
        print("%-18s %s  %s" % (name, "PASS" if ok else "FAIL", detail))
        bad += 0 if ok else 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
