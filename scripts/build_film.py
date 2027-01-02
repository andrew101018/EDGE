#!/usr/bin/env python3
"""Assemble one EDGE daily film: stills + the voice lane's clips -> master.mp4.

    python3 build.py episode.json out/master.mp4

episode.json:
{"slug": "20261223",
 "beats": [{"card": "stat", "args": {...}, "caption": "ما يقوله الصوت",
            "audio": "/path/A01.wav", "min_dur": 4.0}, ...]}
"""
import hashlib, json, math, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "shared"))
sys.path.insert(0, os.path.join(_ROOT, "assets", "tools"))
import assets
import loudness
import rules_gate
import render as R
import crosspost
import short as shortcut
import vertical as V

# 30, not 25. At 90 BPM one beat is exactly 20 frames at 30 fps and 16.667 frames at 25, so at 25 the
# grid is unreachable: each part has to round to a whole frame and the cuts drift 13.3 ms per beat.
# Measured on 31 December's film: 106.7 ms off the grid by beat 16. 30 fps removes the constraint
# instead of making the edit obey it.
#
# This line was reverted on 1 January by a delete-and-re-upload of this file (7a37d07a, 46dbff36)
# that restored a copy from before cb1c720a. The cut-grid gate in scripts/tests/test_build_contract.py
# cannot pass at 25 fps, so the revert made every build of the line fail its own gate. It was reverted
# the same way again on 2 January (58e1177, "Replace scripts/build_film.py"), and that upload took the
# crop record with it: the build contract went red on main at 18d6b886 with "the build records no crop
# decision". A whole-file upload from a stale local copy is how a guard disappears without a diff.
FPS = 30
CRF = 20
PAD = 0.45
SILENT_MIN = 4.0


def sh(args):
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        sys.stderr.write(" ".join(args)[:400] + "\n" + p.stderr.decode()[-1200:] + "\n")
        raise SystemExit(1)
    return p


PUSH = 0.06           # every card moves: 1.00 to 1.06 across the beat, lanczos, centre-cropped (the fork's number, kept)
GRID = 0.6667          # 90 BPM: one beat of the bed, the unit every card duration snaps to
LEAD = 0.30            # silence kept before the first word of a beat
TRAIL = 0.30           # silence kept after the last word


def snap_up(d):
    """Round a beat up to a whole number of 90 BPM beats. Only ever adds held card, never cuts voice."""
    n = max(1, int(-(-d // GRID)))
    return round(n * GRID, 3), n


def load_points(path=None):
    """Speech in/out per clip, from the voice lane's own points.tsv, beside the wavs.

    Clips carry ~200 ms of digital silence at each end. Timing a beat from the file's duration times
    the silence, and the film drifts by the sum of it (measured 130 ms per beat on 29 December).
    A missing file or a row that cannot be read stops the build: a beat timed from its own length is
    a plausible number, and a plausible number is worse than a missing one because nobody looks at it.
    """
    p = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "points.tsv")
    if not os.path.exists(p):
        raise SystemExit("points: %s does not exist - every beat would be timed from its file's "
                         "length and carry the silence at both ends; refusing to build" % p)
    out = {}
    with open(p, encoding="utf-8") as f:
        head = f.readline().rstrip("\n").split("\t")
        for n, line in enumerate(f, start=2):
            if not line.strip():
                continue
            row = dict(zip(head, line.rstrip("\n").split("\t")))
            if not row.get("id"):
                continue
            try:
                out[row["id"]] = {"start": float(row["speech_start_ms"]) / 1000.0,
                                  "end": float(row["speech_end_ms"]) / 1000.0,
                                  "speech": float(row["speech_s"])}
            except (KeyError, ValueError):
                raise SystemExit("points: %s line %d is not a usable row (%r)"
                                 % (p, n, line.rstrip("\n")[:120]))
    if not out:
        raise SystemExit("points: %s carries no rows" % p)
    return out


def points_for(audio):
    return load_points(os.path.join(os.path.dirname(audio), "points.tsv"))


def bar_label(ep, beat=None):
    """The words beside the card number. Short, and never a digit the card cannot draw.

    Per beat when the beat says its section: the segment a card belongs to is a property of that
    card, not of the film, and a film-wide label is how "one heading on a quarter of the film" stays
    invisible to any check.
    """
    if beat is not None and beat.get("section"):
        return beat["section"]
    return ep.get("bar_label") or ep.get("section") or None


def beat_seconds(beat):
    """How long this beat is, from its own audio and the voice lane's points. One owner for the number."""
    audio = beat.get("audio")
    if audio:
        if not os.path.exists(audio):
            raise SystemExit("beat audio %s does not exist" % audio)
        key = os.path.splitext(os.path.basename(audio))[0].upper()
        pts = points_for(audio).get(key)
        if not pts:
            raise SystemExit("beat %s has no row in %s - timing it from the file's length would carry "
                             "the silence at both ends; refusing to build"
                             % (key, os.path.join(os.path.dirname(audio), "points.tsv")))
        d = pts["speech"] + LEAD + TRAIL
    else:
        d = SILENT_MIN
    d = max(d, float(beat.get("min_dur") or 0))
    return snap_up(d)


def frames_of(path):
    """Frame count, read from the file rather than assumed from its duration."""
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
                        "-show_entries", "stream=nb_read_packets", "-of", "default=nw=1:nk=1", path],
                       stdout=subprocess.PIPE)
    try:
        return int(p.stdout.decode().strip())
    except ValueError:
        return None


def dur_of(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", path], stdout=subprocess.PIPE)
    return float(p.stdout.decode().strip())


def resolve_hook(ep):
    """هوك الافتتاحية من بنك الهوكات. لو الهوك أو الخانة مش موجودة، البناء بيقف."""
    h = ep.get("hook")
    if not h:
        return None
    by_id = {x["id"]: x for x in assets.load_hooks()["hooks"]}
    hid = h.get("id")
    if hid not in by_id:
        raise SystemExit("hook %r مش موجود في البنك" % hid)
    line = by_id[hid]["line"]
    for slot, value in (h.get("slots") or {}).items():
        if slot not in line:
            raise SystemExit("الخانة %r مش في الهوك %r" % (slot, hid))
        if isinstance(value, list):
            for v in value:
                line = line.replace(slot, str(v), 1)
        else:
            line = line.replace(slot, str(value))
    left = re.findall(r"\[[^\]]+\]", line)
    if left:
        raise SystemExit("الهوك %r فيه خانات فاضية: %s" % (hid, ", ".join(left)))
    return assets.western(line)


def apply_hook(ep):
    """هوك الافتتاحية بيملك كابشن البيت الأول، والبناء بيقول كده بدل ما يمسحه في السكات.

    قبل كده كان الكابشن اللي حد يكتبه على بيت 1 بيتشال من غير ما حد يعرف: الفيلم يطلع
    أخضر والسطر ناقص. الكابشن اللي على بيت 1 إما يتشال، أو يتقال صراحة إن الهوك مالكه.
    """
    hook = resolve_hook(ep)
    if not hook:
        return None
    beats = ep.get("beats") or []
    if not beats:
        raise SystemExit("الفيلم مفيهوش ولا بيت، والهوك مالوش مكان")
    b1 = beats[0]
    if b1.get("caption") and not b1.get("hook_owns_caption"):
        raise SystemExit(
            "بيت 1 فيه كابشن والهوك بيكتب مكانه: %r\n"
            "اختار واحد: امسح كابشن بيت 1، أو حط \"hook_owns_caption\": true عليه "
            "لو الهوك هو اللي بيقول السطر." % str(b1.get("caption"))[:90])
    b1["caption"] = hook
    b1.pop("hook_owns_caption", None)
    print("hook owns beat 1's caption: %s" % hook)
    return hook


def resolve_photo(beat, ep=None):
    """صورة من المكتبة: still_id بالظبط، أو الاسم القديم مربوط بموضوع الحلقة."""
    exact = bool(beat.get("still_id"))
    name = beat.get("still_id") or beat.get("photo")
    if not name:
        raise SystemExit("بيت صورة من غير still_id ولا photo — الحلقة لازم تسمّي صورتها")
    row = None
    for r in assets.load_stills()["images"]:
        if r["release_asset"] == name:
            row = r
            break
    if row is None:
        raise SystemExit("الصورة %r مش في الفهرس" % name)
    if (not exact) and ep and ep.get("subject") and row["subject"] != ep["subject"]:
        raise SystemExit(
            "الصورة %r من موضوع %r والحلقة موضوعها %r — الهوك والصورة لازم يكونوا نفس الحكاية"
            % (name, row["subject"], ep["subject"]))
    if not row.get("licence"):
        raise SystemExit("الصورة %r من غير ترخيص في الفهرس، ومش بتترسم" % name)
    if not row.get("licence_page"):
        raise SystemExit(
            "الصورة %r ترخيصها من غير مصدر مكتوب (licence_page)، والترخيص بلا مصدر مش ترخيص" % name)
    author = row["author"].strip()
    half = len(author) // 2                      # كومونز بيرجّع الاسم مرتين ملزوقين
    if len(author) % 2 == 0 and author[:half] == author[half:]:
        author = author[:half]
    who = row.get("source_credit") or author or "مصدر غير معروف"
    return assets.resolve_still(row), "%s · %s" % (who[:70], row["licence"])


def guard_digits(beat, i=None):
    """أرقام عربية-هندية في أي نص بيترسم = البناء بيقف. الحارس هنا مش في lane تانية."""
    texts = [beat.get("caption")]
    for k, v in (beat.get("args") or {}).items():
        if isinstance(v, str):
            texts.append(v)
        elif isinstance(v, (list, tuple)):
            texts.extend(x for x in v if isinstance(x, str))
        elif isinstance(v, dict):
            texts.extend(x for x in v.values() if isinstance(x, str))
    for t in texts:
        if t and assets.has_eastern(t):
            raise SystemExit("بيت %s: أرقام عربية-هندية في نص بيترسم: %s" % (i or "?", str(t)[:80]))
    return True


def still(beat, path, mod=R, i=None, ep=None):
    """Draw one card. Two photo sources, one rule: a photograph must carry its licence and its credit.

    `still_id` resolves through the stills index, which refuses a row with no licence_page. A beat
    that names `photo` directly (the fork's episodes, and every film since 28 December) carries its
    licence in the beat, and the renderer's own guard refuses a licence with no credit. Neither path
    draws a photograph with nothing said about where it came from.
    """
    guard_digits(beat, i)
    args = dict(beat.get("args") or {})
    args.pop("lines_type", None)
    args["caption"] = beat.get("caption")
    # the photo card's own parameter is `path`; the guard knew only `photo` and `still_id`, so a
    # card that named its photograph the way the card takes it was refused as unnamed.
    _a = beat.get("args") or {}
    if beat.get("card") == "photo" and not (beat.get("photo") or beat.get("still_id")
                                            or _a.get("photo") or _a.get("path")):
        raise SystemExit("بيت صورة من غير still_id ولا photo — الحلقة لازم تسمّي صورتها")
    if beat.get("still_id") or (beat.get("photo") and not _a.get("photo") and not _a.get("path")):
        p, credit = resolve_photo(beat, ep)
        args["photo"], args["credit"] = p, credit
    mod.CARDS[beat["card"]](**args)
    if hasattr(mod, "check_layout"):
        mod.check_layout("beat %s %s" % (i or "?", beat["card"]))
    mod.CARDS[beat["card"]](**args).save(path)


def part(beat, i, workdir, mod=R, ep=None, total_beats=None):
    tag = "v" if mod is not R else "s"
    img = os.path.join(workdir, "%s%02d.png" % (tag, i))
    out = os.path.join(workdir, "%sp%02d.mp4" % (tag, i))
    # the fixed frame: the same bar, the same place, the same number on every card of the film.
    # The vertical cut keeps its own layout and carries no bar, so the call is conditional on the
    # renderer actually having one rather than on a flag somebody has to remember.
    if hasattr(mod, "set_bar"):
        mod.set_bar(i, total_beats or len((ep or {}).get("beats") or []), bar_label(ep or {}, beat))
    still(beat, img, mod, i, ep)
    audio = beat.get("audio")
    pts = points_for(audio).get(os.path.splitext(os.path.basename(audio))[0].upper()) if audio else None
    if audio and os.path.exists(audio):
        if not pts:
            # no fallback: a film timed from file durations drifts by the silence inside every clip,
            # and a drifted master that passes the gate is worse than no master at all.
            raise SystemExit("beat %02d: %s has no row in %s - the voice lane's points are part of the "
                             "input, and the build does not guess timing"
                             % (i, os.path.basename(audio), os.path.join(os.path.dirname(audio), "points.tsv")))
        # cut on the speech, not on the file: the lead and trail inside the clip are deliberate
        ss = max(0.0, pts["start"] - LEAD)
        t = pts["speech"] + LEAD + TRAIL
        a_in = ["-ss", "%.3f" % ss, "-t", "%.3f" % t, "-i", audio]
        a_filter = ["-af", "apad"]
    else:
        a_in = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        a_filter = []
    d, beats_n = beat_seconds(beat)
    print("   beat %02d %-9s %5.2f s = %d beats" % (i, beat["card"], d, beats_n))
    # the push: every card drifts in, except the opening, which card-rules holds still.
    vf = []
    if not (i == 1 or str(beat.get("card")) == "opening"):
        from PIL import Image as _Im
        w0, h0 = _Im.open(img).size
        vf = ["-vf", "scale=w='%d*(1+%.3f*t/%.3f)':h=-1:eval=frame:flags=lanczos,"
                     "crop=%d:%d:(iw-%d)/2:(ih-%d)/2" % (w0, PUSH, d, w0, h0, w0, h0)]
    cmd = ["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", img] + a_in
    cmd += ["-t", "%.3f" % d] + a_filter + vf
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", str(CRF), "-pix_fmt", "yuv420p",
            "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", out]
    sh(cmd)
    return out, d


HOLD_LIMITS = {24: 0.5, 25: 0.5, 30: 1.0}   # card-rules.md: the stillness limit, per frame rate


def hold_eps(fps=None):
    """The stillness limit for a held card, read from the table in card-rules.md.

    The limit is an encoder noise floor measured per frame rate: the same still opening read 0.034 at
    25 fps and 0.59 at 30 fps, seventeen times the noise for the same picture, while a card that
    really pushes read 15.7. A rate the table does not carry is refused rather than approximated -
    the nearest row would be a guess dressed as a measurement, and 24 fps (the film lanes' rate) is
    in the table precisely so nobody has to guess it.
    """
    rate = float(FPS if fps is None else fps)
    # exact rows only: 23.976 is not 24, and rounding it to the 24 row would be the nearest-number
    # guess this table exists to stop.
    key = next((k for k in HOLD_LIMITS if abs(k - rate) < 1e-6), None)
    if key is None:
        raise SystemExit("fps not measured: the film is %.3f fps and card-rules.md carries limits for %s. "
                         "Measure the noise floor on a still card at that rate, add the row, and rebuild."
                         % (rate, ", ".join(str(k) for k in sorted(HOLD_LIMITS))))
    return HOLD_LIMITS[key]


HOLD_EPS = hold_eps()   # mean abs difference of 0-255 between the first and last frame of a held card


def frame_diff(path):
    """Mean absolute difference between a clip's first and last frame, in 0-255 grey levels.

    Not a hash: two encodes of the same still never hash equal - the I-frame and the frames after it
    differ by compression noise. On the 30 December build the held opening measured 0.038, and the
    pushed opening on the published film measured 15.7, so the gap between "noise" and "a move" is
    two orders of magnitude and 0.5 sits in it.
    """
    import numpy as np
    from PIL import Image
    outs = []
    for where in ("first", "last"):
        dst = tempfile.mkstemp(suffix=".png")[1]
        pre = [] if where == "first" else ["-sseof", "-0.1"]
        subprocess.run(["ffmpeg", "-v", "error", "-y"] + pre + ["-i", path, "-frames:v", "1", dst],
                       check=True)
        outs.append(np.asarray(Image.open(dst).convert("L"), dtype=float))
        os.unlink(dst)
    return float(np.abs(outs[0] - outs[1]).mean())


# Measured on this metric, 30 December: the same card twice = 0.01, two cards of the same template
# with different text = 1.06, two different card types = 22-29. The floor sits between "the same
# picture" and "a different picture", because this measure reads the whole frame and cannot tell
# content from framing. The docs lane's framing test (1.19 = fail, 7.1 = pass) is a different metric
# on a different scale; it is not interchangeable with this one.
REFRAME_MIN = 0.5


def first_frame(path):
    import numpy as np
    from PIL import Image
    dst = tempfile.mkstemp(suffix=".png")[1]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-frames:v", "1", dst], check=True)
    a = np.asarray(Image.open(dst).convert("L"), dtype=float)
    os.unlink(dst)
    return a


def same_picture_guard(prev_path, part_path, i):
    """Two consecutive cards must not open on the same picture.

    The name is what it measures. This reads the whole frame, so it separates "the same picture"
    (0.01) from "a different picture" (1.06+); it cannot tell the same framing from a different one,
    because framing lives in the photograph's crop and scale, not in a frame difference. The docs
    lane's 1.19 / 7.1 figures are a different measure on a different scale and are not a case for
    this one. **Framing is not measured here** - when a film is seen with the same framing twice,
    that is the case to build the framing measure on, and to show refusing it first."""
    import numpy as np
    d = float(np.abs(first_frame(prev_path) - first_frame(part_path)).mean())
    if d < REFRAME_MIN:
        raise SystemExit("beat %02d opens on the same picture as the card before it: difference %.2f, floor %.2f"
                         % (i, d, REFRAME_MIN))
    print("   beat %02d opens on a different picture (difference %.1f)" % (i, d))


def hold_guard(part_path, beat, i):
    """The opening card is held still - `card-rules.md`: "Hold the open. One picture, held still...
    بتثبت مش بتدفع". A push on card 1 is not a style choice, it is the card contradicting the rule,
    so this fails the build rather than warning about it."""
    card = str(beat.get("card") or "")
    if i != 1 and card != "opening":
        return
    d = frame_diff(part_path)
    eps = hold_eps()
    if d > eps:
        raise SystemExit("beat %02d %s is not held: first and last frames differ by %.2f (limit %.2f at "
                         "%d fps) - the opening is a still, and a move here breaks card-rules.md"
                         % (i, card, d, eps, FPS))
    print("   beat %02d %s held still (frame difference %.3f)" % (i, card, d))


def section_guard(ep):
    """Every beat names its section. A guard whose input is missing passes for the wrong reason.

    On 30 December the title guard walked an episode with no `section` field at all: it found nothing
    to measure and let the film through, and the 22.7-second heading it exists to catch sat in the
    film untouched. A beat without a section is a beat whose heading nobody can check, so the build
    refuses the episode instead of passing it quietly.
    """
    missing = [i for i, b in enumerate(ep.get("beats") or [], 1)
               if not str(b.get("section") or "").strip()]
    if missing:
        raise SystemExit("episode %s: %d of %d beats carry no section (first: beat %s) - the section is "
                         "what the title guard measures, and a build that cannot measure it is not "
                         "checking anything" % (ep.get("slug") or "?", len(missing),
                                                len(ep.get("beats") or []), missing[0]))


TITLE_MAX_CARDS = 2    # one title may not carry more than two cards
TITLE_MAX_SECONDS = 15.0


def title_guard(ep):
    """A title is a label, not a section. One title running across three cards is a script that
    stopped making points: on 30 December "آخر نص ساعة" sat on cards 7, 8 and 9 for 22.7 seconds -
    a quarter of the film on one heading. The rhythm defect lives in the script, so the build refuses
    the script rather than the card."""
    beats = ep.get("beats") or []
    run_title, run = None, []
    def close(title, idxs):
        if not title or not idxs:
            return
        secs = sum(beat_seconds(beats[j - 1])[0] for j in idxs)
        if len(idxs) > TITLE_MAX_CARDS or secs > TITLE_MAX_SECONDS:
            raise SystemExit("title %r runs on %d cards (%s) for %.1fs - the limit is %d cards and "
                             "%.0fs; split the idea, do not stretch the title"
                             % (title, len(idxs), ",".join(map(str, idxs)), secs,
                                TITLE_MAX_CARDS, TITLE_MAX_SECONDS))
    for i, b in enumerate(beats, 1):
        # the section is the segment marker the bar carries; the card title is its heading. Either
        # one running across too many cards is the same defect, so the guard reads whichever the
        # beat has, section first.
        t = str(b.get("section") or (b.get("args") or {}).get("title") or "").strip()
        if t and t == run_title:
            run.append(i)
        else:
            close(run_title, run)
            run_title, run = (t, [i]) if t else (None, [])
    close(run_title, run)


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


def check_pairing(film_dir, when):
    """الجدول والخريطة لازم يتفقوا قبل البناء وبعده.

    photo_slots.json بيقول كل سلوت شايل أنهي ملف، و visual_map.json بيقول البناء بيعرض إيه.
    جدول اتصلح لوحده من غير الخريطة مش بيغيّر حاجة في الفيلم، فاختلاف بينهم بيوقف البناء.
    حلقة من غير جدول سلوتات (الأفلام اليومية) بتقول إنها اتخطّت بصوت عالي، مش بتعدّي في الهدوء.
    """
    path = os.path.join(film_dir, "photo_slots.json")
    if not os.path.exists(path):
        print("PAIRING_SKIPPED no photo_slots.json in %s (%s)" % (film_dir, when))
        return
    r = subprocess.run([sys.executable, os.path.join(_ROOT, "tools", "check_pairing.py"), film_dir],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(r.stdout.decode(errors="replace").strip())
    if r.returncode != 0:
        raise SystemExit("pairing check failed %s - the slot table and the map disagree, do not build" % when)


def duration_gate(master, parts, tolerance=0.25):
    """The master against its own parts, both measured from the files.

    A cut master, a part that never made it into the concat, or a part of the wrong length all show
    up here as a difference in seconds. Both sides are read with ffprobe: nothing on either side is
    computed by the code that produced the other.
    """
    got = dur_of(master)
    want = sum(dur_of(p) for p in parts)
    if abs(got - want) > tolerance:
        if os.path.exists(master):
            os.remove(master)
        raise SystemExit("duration gate: the master is %.2fs but its %d parts are %.2fs (tolerance "
                         "%.2fs) - refusing to keep the master" % (got, len(parts), want, tolerance))
    print("duration gate: master %.2fs = %d parts %.2fs (files, tolerance %.2fs)"
          % (got, len(parts), want, tolerance))


def crop_record(mod, beat):
    """The crop this beat actually got, read from the renderer, never typed in here.

    A build that writes `crop_defaulted: false` as a constant cannot answer "did a crop fall back to a
    default in silence?" - the UCL build answered it twice with a field nobody could audit. So the
    renderer records what it did with the photograph (`render._CROP`: the photo's size, the frame, the
    upscale it needed, whether it had to fall back) and this reads it. A photo beat with no recorded
    decision is defaulted by definition: an unmeasured crop is the defect, not the exception.
    """
    args = beat.get("args") or {}
    is_photo = bool(args.get("photo") or args.get("path"))
    base = {"crop": "vertical" if mod is not R else "wide", "crop_defaulted": False}
    if not is_photo:
        return base
    d = getattr(mod, "_CROP", None)
    if not d:
        return {"crop": "unknown", "crop_defaulted": True}
    return {"crop": d.get("mode") or "unknown", "crop_defaulted": bool(d.get("defaulted"))}


def build(ep, master, mod=R, only=None, work=None, reuse=False):
    """Assemble the film, or a range of its beats, into a work directory that outlives one call.

    A full build draws every card and encodes every beat, which does not fit inside a single shell
    call. `only` builds just those beats and leaves their parts in `work`; a later call concatenates.
    """
    # THE EPISODE'S OWN RULES RUN HERE, not in _main(). A guard on the CLI path only is a guard that
    # every library call walks past: the same defect STYLE-rules named for the output checks, in the
    # input ones. build() is the one function every path goes through, so the guards live in it.
    section_guard(ep)
    title_guard(ep)
    print("   episode guards ok: every beat has a section, no heading over %d cards (build(), not _main())"
          % TITLE_MAX_CARDS)
    os.makedirs(os.path.dirname(os.path.abspath(master)), exist_ok=True)
    work = work or tempfile.mkdtemp(prefix="edgefilm-")
    os.makedirs(work, exist_ok=True)
    # the directory says which episode it belongs to. "Newest" is not an identity: on 29 December the
    # newest directory with eight parts belonged to another film, and nothing in the build noticed.
    ident = "%s|%d|%s" % (ep.get("slug") or "?", len(ep["beats"]), ep.get("kind") or "?")
    marker = os.path.join(work, "episode.txt")
    if os.path.exists(marker):
        got = open(marker, encoding="utf-8").read().strip()
        if got != ident:
            raise SystemExit("work directory %s belongs to %s, this build is %s" % (work, got, ident))
    else:
        open(marker, "w", encoding="utf-8").write(ident)

    idxs = list(only) if only else list(range(1, len(ep["beats"]) + 1))
    parts, total, marks = [], 0.0, []
    prev_part = None
    tag = "v" if mod is not R else "s"
    for i in idxs:
        b = ep["beats"][i - 1]
        existing = os.path.join(work, "%sp%02d.mp4" % (tag, i))
        side = os.path.join(work, "%sx%02d.json" % (tag, i))
        if reuse and os.path.exists(existing) and not os.path.exists(side):
            # a part from before the sidecar existed carries no record of its bar: keeping it would
            # put "no bar" on a film that has one. Rebuild it.
            print("beat %02d %-9s part has no sidecar - rebuilding" % (i, b["card"]))
            reuse_this = False
        else:
            reuse_this = reuse and os.path.exists(existing)
        if reuse_this:
            # only if it is this beat's part: a part whose length disagrees with its own beat is not
            # this beat's part, and on 29 December that is exactly what wrote an 88.73s film over a
            # 110.03s master.
            p, d = existing, dur_of(existing)
            want, _ = beat_seconds(b)
            # the audio decides the beat; the video is cut to whole frames near it.
            if abs(d - want) > 0.05:
                raise SystemExit("beat %02d %-9s reused part is %.3fs of audio but this beat is %.3fs - the "
                                 "work directory %s belongs to another episode"
                                 % (i, b["card"], d, want, work))
            nf = frames_of(existing)
            if nf is not None and abs(nf - round(want * FPS)) > 1:
                raise SystemExit("beat %02d %-9s reused part has %d frames, this beat is %d frames (+/-1)"
                                 % (i, b["card"], nf, round(want * FPS)))
            print("beat %02d %-9s %6.2fs  reused" % (i, b["card"], d))
        else:
            p, d = part(b, i, work, mod, ep, len(ep["beats"]))
            print("beat %02d %-9s %6.2fs  drawn" % (i, b["card"], d))
        if not reuse_this:
            hold_guard(p, b, i)
            if prev_part:
                same_picture_guard(prev_part, p, i)
        prev_part = p
        parts.append(p)
        # the bar is drawn at part() time, so its boxes are recorded beside the part: a concat call
        # that reuses every part never draws anything, and reading _BOXES then would record nothing.
        if reuse_this and os.path.exists(side):
            boxes = json.load(open(side, encoding="utf-8"))
        else:
            boxes = {name: list(bb) for name, bb, _ in getattr(mod, "_BOXES", [])}
            json.dump(boxes, open(side, "w"), ensure_ascii=False)
        marks.append({"beat": i, "card": b["card"], "start": round(total, 2), "dur": round(d, 2),
                      "crop": crop_record(mod, b)["crop"],
                      "crop_defaulted": crop_record(mod, b)["crop_defaulted"],
                      "bar": {"count": boxes.get("bar_count"), "rule": boxes.get("bar_rule")}})
        total += d
    if only:
        print("range built into %s (no concat)" % work)
        return {"work": work, "beats": [m["beat"] for m in marks]}

    # the gate that would have stopped 29 December before it touched the master. It compares the
    # master, measured, against the parts, measured - files on both sides. Comparing the assembled
    # total with sum(beat_seconds()) compares one function with itself: it can only prove the loop
    # ran, never that the film is the length the episode says.
    lst = os.path.join(work, "list.txt")
    with open(lst, "w") as f:
        for p in parts:
            f.write("file '%s'\n" % p)
    sh(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
        "-c", "copy", "-movflags", "+faststart", master])
    assert_faststart(master)
    duration_gate(master, parts)
    try:
        loudnorm_two_pass(master, loudness_target(ep))
    except SystemExit:
        if os.path.exists(master):
            os.remove(master)
        raise
    assert_faststart(master)   # the loudness pass rewrites the file: the atom order is checked again
    info = {"master": master, "seconds": round(dur_of(master), 2), "size": os.path.getsize(master),
            "beats": marks, "slug": ep.get("slug"), "kind": ep.get("kind")}
    json.dump(info, open(os.path.splitext(master)[0] + ".json", "w"), ensure_ascii=False, indent=1)
    # the contract tests are part of the build, not a thing someone remembers to run: a master that
    # fails one is deleted here, because a written master is a published film the moment nobody looks.
    test = os.path.join(_ROOT, "scripts", "tests", "test_build_contract.py")
    if os.path.exists(test):
        ep_copy = os.path.join(work, "episode.json")
        json.dump(ep, open(ep_copy, "w", encoding="utf-8"), ensure_ascii=False)
        r = subprocess.run([sys.executable, test, master, os.path.splitext(master)[0] + ".json", ep_copy],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = r.stdout.decode("utf-8", "replace").strip()
        print(out)
        if r.returncode != 0:
            for f in (master, os.path.splitext(master)[0] + ".json"):
                if os.path.exists(f):
                    os.remove(f)
            raise SystemExit("build contract: %s failed a contract test - the master was deleted, not "
                             "shipped:\n%s" % (master, out))
    return info


def loudness_target(ep):
    """Long films -16, reels -14. The numbers live in one module, never as literals in this file."""
    return loudness.target(ep.get("kind"))


def loudnorm_two_pass(path, target):
    """Measure, then apply. One pass undershoots: -16.5 for a -16 target and -14.1 for -14 on 30 Dec.

    Runs on the concatenated audio decoded to PCM and re-encoded once, then reads the loudness back
    off the file that was written - never off the filter that wrote it.
    """
    probe = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af",
                            "loudnorm=I=%d:TP=-1.5:LRA=11:print_format=json" % target,
                            "-f", "null", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    blob = probe.stderr.decode("utf-8", "replace")
    m = re.search(r"\{[^{}]*input_i[^{}]*\}", blob, re.S)
    if not m:
        raise SystemExit("loudness: %s did not measure - a film whose loudness is unknown does not ship "
                         "(leaving the mix as it is would print a number nobody checked)" % path)
    meas = json.loads(m.group(0))
    vals = [meas.get(k) for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")]
    if any(v is None or not math.isfinite(float(v)) for v in vals):
        raise SystemExit("loudness: %s measures %r - a silent or unreadable track has no integrated "
                         "loudness, and a film whose loudness is unknown does not ship"
                         % (path, meas.get("input_i")))
    af = ("loudnorm=I=%d:TP=-1.5:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:"
          "measured_thresh=%s:offset=%s" % (target, meas["input_i"], meas["input_tp"],
                                            meas["input_lra"], meas["input_thresh"],
                                            meas["target_offset"]))
    tmp = path + ".norm.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-c:v", "copy", "-af", af,
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                    "-movflags", "+faststart", tmp], check=True)
    os.replace(tmp, path)
    check = subprocess.run(["ffmpeg", "-v", "info", "-i", path, "-af", "ebur128=peak=true",
                            "-f", "null", "-"], stderr=subprocess.PIPE)
    log = check.stderr.decode("utf-8", "replace")
    got = [ln.split(":")[1].strip() for ln in log.splitlines() if ln.strip().startswith("I:")]
    if not got:
        raise SystemExit("loudness: %s did not measure - a film whose loudness is unknown does not ship" % path)
    measured = float(got[-1].split()[0])
    print("   loudness %.1f LUFS (target %d, tolerance %.1f, two-pass)" % (measured, target, loudness.TOLERANCE))
    if abs(measured - target) > loudness.TOLERANCE:
        # the gate fails closed: printing the number and shipping anyway is what 29 December did.
        raise SystemExit("loudness gate: %s measures %.1f LUFS against a %d target (tolerance %.1f) - "
                         "the film does not publish" % (path, measured, target, loudness.TOLERANCE))


def vertical_path(master):
    """master_YYYYMMDD.mp4 -> vertical_YYYYMMDD.mp4, beside it. Never "reel": that name let a copy of
    the master stand in for a vertical cut on 25 December."""
    d, name = os.path.split(master)
    if name.startswith("master_"):
        return os.path.join(d, "vertical_" + name[len("master_"):])
    return os.path.join(d, "vertical_" + name)


def emit_crosspost(master, vpath):
    """The cross-post clip is a build output, on the same release as the master (Main, 2 January).

    A film with no crosspost_<tag>.mp4 does not schedule - scripts/release_gate.py refuses it and names
    the film - so the build makes the clip here instead of leaving it to whoever remembers. It is cut
    from the film's own 9:16 cut, never cropped from the master: on 20270101 a 9:16 crop of the master
    sliced the burned-in captions in half at both edges.

    When this fails the master stays on disk. The master is the expensive artefact and the clip is one
    command to cut again; the build fails loudly, and the film does not schedule until the clip exists.
    """
    tag = crosspost.tag_of(master)
    try:
        info = shortcut.build(master, vpath, tag=tag)
    except SystemExit as e:
        raise SystemExit("%s\nthe master is built and kept at %s, and the film does not schedule until "
                         "short_%s.mp4 exists: python3 scripts/short.py %s --vertical %s"
                         % (e, master, tag, master, vpath))
    print("   short %s: %.1fs from %ss (beats %s), %s" % (info["file"], info["seconds"], info["start"],
                                                          info["beats"], info["shape"]))
    return info


def main():
    try:
        _main()
    except assets.AssetMissing as e:
        raise SystemExit("الأصل ناقص: %s" % e)


def _main():
    ep = json.load(open(sys.argv[1], encoding="utf-8"))
    apply_hook(ep)
    assets.motion("16x9")
    if "--no-vertical" in sys.argv:
        # no 9:16 cut means no cross-post clip, and a film with no clip does not schedule (2 Jan). The
        # flag stays for a preview build, and the build says out loud what it is not making.
        print("NO CLIP --no-vertical leaves no 9:16 source: no crosspost_<tag>.mp4 is written, and the "
              "release gate refuses this film until one exists", file=sys.stderr)
    else:
        assets.motion("9x16")
    film_dir = ep.get("film_dir") or os.path.dirname(os.path.abspath(sys.argv[1]))
    check_pairing(film_dir, "before build")
    rules_gate.check()   # the canonical rules or nothing: the build never draws on a lane copy
    preflight(sys.argv[1])
    master = sys.argv[2]
    work = sys.argv[sys.argv.index("--work") + 1] if "--work" in sys.argv else None
    vertical_only = "--vertical" in sys.argv
    mod = V if vertical_only else R
    target = vertical_path(master) if vertical_only else master
    if "--beats" in sys.argv:
        a, _, b = sys.argv[sys.argv.index("--beats") + 1].partition("-")
        rng = list(range(int(a), int(b or a) + 1))
        if not work:
            raise SystemExit("--beats needs --work DIR so the parts survive the call")
        build(ep, target, mod=mod, only=rng, work=work)
        return
    info = build(ep, target, mod=mod, work=work, reuse=bool(work))
    check_pairing(film_dir, "after build")
    if vertical_only:
        print(json.dumps({"vertical": target, "seconds": info["seconds"], "size": info["size"]},
                         ensure_ascii=False))
        emit_crosspost(master, target)
        return
    print(json.dumps({k: info[k] for k in ("seconds", "size", "master")}, ensure_ascii=False))
    if "--no-vertical" not in sys.argv:
        vpath = vertical_path(master)
        vinfo = build(ep, vpath, V, work=work, reuse=bool(work))
        print(json.dumps({"vertical": vpath, "seconds": vinfo["seconds"], "size": vinfo["size"]},
                         ensure_ascii=False))
        emit_crosspost(master, vpath)




def assert_faststart(path):
    """Refuse a master whose moov atom sits after mdat (Main, 28 Dec 15:24).

    A file like that plays in a player that reads the whole file and stalls the
    platforms that fetch progressively: on 28 Dec an Instagram container sat
    IN_PROGRESS for 40 minutes on a master whose only fault was atom order.
    Every master this script writes is checked before the build reports success.
    """
    import struct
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
    print("ATOM ORDER %s %s" % (path, " ".join(order)))
    if "moov" not in order or "mdat" not in order:
        raise SystemExit("FASTSTART_UNKNOWN %s: no moov or no mdat" % path)
    if order.index("moov") > order.index("mdat"):
        raise SystemExit("NOT_FASTSTART %s: moov is after mdat - re-mux with -movflags +faststart" % path)
    print("FASTSTART OK %s" % path)


if __name__ == "__main__":
    main()
