#!/usr/bin/env python3
"""Assemble one EDGE daily film: stills + the voice lane's clips -> master.mp4.

    python3 build.py episode.json out/master.mp4

episode.json:
{"slug": "20261223",
 "beats": [{"card": "stat", "args": {...}, "caption": "ما يقوله الصوت",
            "audio": "/path/A01.wav", "min_dur": 4.0}, ...]}
"""
import json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "assets", "tools"))
import assets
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
    guard_digits(beat, i)
    args = dict(beat.get("args") or {})
    args["caption"] = beat.get("caption")
    if beat.get("card") == "photo" and not (beat.get("photo") or beat.get("still_id")):
        raise SystemExit("بيت صورة من غير still_id ولا photo — الحلقة لازم تسمّي صورتها")
    if beat.get("photo") or beat.get("still_id"):
        args["path"], args["credit"] = resolve_photo(beat, ep)
    mod.CARDS[beat["card"]](**args).save(path)


def part(beat, i, workdir, mod=R, ep=None):
    tag = "v" if mod is not R else "s"
    img = os.path.join(workdir, "%s%02d.png" % (tag, i))
    out = os.path.join(workdir, "%sp%02d.mp4" % (tag, i))
    still(beat, img, mod, i, ep)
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


def build(ep, master, mod=R):
    os.makedirs(os.path.dirname(os.path.abspath(master)), exist_ok=True)
    work = tempfile.mkdtemp(prefix="edgefilm-")
    parts, total, marks = [], 0.0, []
    for i, b in enumerate(ep["beats"], 1):
        p, d = part(b, i, work, mod, ep)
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
    assert_faststart(master)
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
    try:
        _main()
    except assets.AssetMissing as e:
        raise SystemExit("الأصل ناقص: %s" % e)


def _main():
    ep = json.load(open(sys.argv[1], encoding="utf-8"))
    apply_hook(ep)
    film_dir = ep.get("film_dir") or os.path.dirname(os.path.abspath(sys.argv[1]))
    check_pairing(film_dir, "before build")
    assets.motion("16x9")
    if "--no-vertical" not in sys.argv:
        assets.motion("9x16")
    preflight(sys.argv[1])
    master = sys.argv[2]
    info = build(ep, master)
    check_pairing(film_dir, "after build")
    print(json.dumps({k: info[k] for k in ("seconds", "size", "master")}, ensure_ascii=False))
    if "--no-vertical" not in sys.argv:
        vpath = vertical_path(master)
        vinfo = build(ep, vpath, V)
        print(json.dumps({"vertical": vpath, "seconds": vinfo["seconds"], "size": vinfo["size"]},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()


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
