#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""line_gate.py — the EDGE / بالمصدر video line, as gates that compare parts.

Every gate here compares two artefacts of the same piece against each other, or an
artefact against the rule that produced it. A gate that only looks at one part is a
gate that certifies the thing it was meant to stop.

    python3 scripts/line_gate.py --job production/jobs/<piece> --all
    python3 scripts/line_gate.py --job production/jobs/<piece> --stage 1
    python3 scripts/line_gate.py --job production/jobs/<piece> --all --json
    python3 scripts/line_gate.py --make-example /tmp/line-example
    python3 scripts/line_gate.py --selftest

Exit 0: every gate in scope passed. Exit 1: at least one gate failed. Exit 2: the
job itself cannot be read (that is a failure too, not a crash to work around).

The job directory is described in docs/video-line.md. Nothing here writes to a
platform; it decides whether a lane may.
"""
import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave

# ---------------------------------------------------------------- constants

LEGS = ("youtube", "telegram", "instagram", "facebook", "threads", "tiktok")
SKIP_MIN = 12                      # a skip reason shorter than this is not a reason
BEAT_CHAR_MAX = 300                # the voice Space truncates past this, silently
BASE_CHAR_MAX = 185                # what the voice reads, harakat removed (28 Dec 2026)
TYPED_ENGINE_MAX = 200             # the string as typed, marks included: 200+ invents words
FRAGMENT_OPENERS = ("ملعب", "استاد", "نسخه", "ضد", "امام", "وفي", "ومن")
TITLE_MAX = 60
RATE_TOLERANCE = 0.20              # one beat's pace against the piece's own pace
MASTER_TOLERANCE = 0.60            # master vs sum of the build's own marks
AUDIO_TOLERANCE = 0.20             # voice lane's number vs the build's number
PUBLISH_TOLERANCE = 1.00           # uploaded duration vs local master
SLOT_TOLERANCE_MIN = 15            # published_at vs slot_at
TELEGRAM_WITHIN_MIN = 10           # Telegram leg after the YouTube publish
FACT_MAX_AGE_H = 36                # a news fact older than this is not today's
CLICKBAIT = ("مفاجأة", "صادم", "كارثة", "فضيحة", "مروع", "لا تتوقع")
PERSONAL = ("andygamall", "github.com/andrew101018")
STORE = "andrew101018.github.io/EDGE/store"

HARAKAT = re.compile("[\u064B-\u0652\u0670\u06D6-\u06ED]")

ARABIC_INDIC = "٠١٢٣٤٥٦٧٨٩"
EXTENDED_INDIC = "۰۱۲۳۴۵۶۷۸۹"
_DIGIT_MAP = {ord(c): str(i) for i, c in enumerate(ARABIC_INDIC)}
_DIGIT_MAP.update({ord(c): str(i) for i, c in enumerate(EXTENDED_INDIC)})

PROFILES = {
    "edge": {
        "western_digits": True,
        "description_sources": False,   # Andrew: no source line in EDGE posts
        "store_link": True,
        "description_forbidden": ("المصدر:", "المصادر:"),
    },
    "balmasdar": {
        "western_digits": False,        # main's 25 Dec carve-out
        "description_sources": True,    # Andrew: sources in the description
        "store_link": False,            # YouTube only, no store
        "description_forbidden": (),
    },
}


# ---------------------------------------------------------------- helpers

def western(s):
    return str(s).translate(_DIGIT_MAP)


def has_eastern(s):
    return any(c in ARABIC_INDIC or c in EXTENDED_INDIC for c in str(s))


def base_chars(s):
    """Characters the voice reads: the line with harakat removed, spaces included.

    185 needs no split; 188 is the working maximum that renders clean; 200 and over is
    where the voice invents words that are not in the line (measured 28 Dec 2026).
    """
    return len(HARAKAT.sub("", str(s)))


def continuation_shape(text):
    """A part after a split must start a sentence with a subject, not a fragment.

    The fault this exists for: a 161-character part that ended on «ألفين وتمانية،
    اليابان.» and then invented about twenty seconds of speech; the fragment belonged at
    the front of the next part. A mechanical splitter that counts characters only
    reproduces it, and the log looks correct.
    """
    words = norm_text(text).split()
    if not words:
        return False, "empty"
    if re.match(r"^\d", words[0]):
        return False, "starts with the number %r" % words[0]
    if words[0] in FRAGMENT_OPENERS:
        return False, "starts with the fragment %r" % words[0]
    if base_chars(text) < 20:
        return False, "too short to carry a subject"
    return True, ""


def numbers(s):
    """Numeric tokens, western-normalised. 17:00 yields 17 and 00. URLs are not text."""
    s = re.sub(r"https?://\S+", " ", str(s))
    return re.findall(r"\d+(?:[.,]\d+)?", western(s))


def clock_times(s):
    return re.findall(r"\b([0-2]?\d:[0-5]\d)\b", western(s))


def norm_text(s):
    s = western(str(s or "")).strip()
    s = re.sub(r"[إأآا]", "ا", s)
    s = s.replace("ة", "ه").replace("ى", "ي")
    s = re.sub(r"[\u0640\u200f\u200e]", "", s)          # tatweel, bidi marks
    s = re.sub(r"[^\w\s:]", " ", s, flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()


def read_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def wav_duration(path):
    """Measured length of a WAV, or None when the file cannot be read as one."""
    try:
        with wave.open(path, "rb") as w:
            rate = w.getframerate()
            return w.getnframes() / float(rate) if rate else None
    except Exception:
        return None


def probe_media(path):
    """ffprobe's answer for a media file: duration and frame size, or None."""
    if not shutil.which("ffprobe"):
        return None
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                              "format=duration:stream=width,height", "-of", "json", path],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        data = json.loads(out.stdout.decode() or "{}")
        dur = float((data.get("format") or {}).get("duration") or 0) or None
        st = (data.get("streams") or [{}])[0]
        return {"duration": dur, "width": st.get("width"), "height": st.get("height")}
    except Exception:
        return None


def all_published_text(piece):
    """Every string that reaches a reader or a card, one list, one place."""
    out = [piece.get("title", ""), piece.get("description", "")]
    out += list(piece.get("hashtags") or [])
    for b in piece.get("beats") or []:
        out.append(b.get("line", ""))
        out.append(b.get("caption", ""))
        out += _strings(b.get("args"))
    return [x for x in out if x]


def _strings(obj):
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, (list, tuple)):
        out = []
        for v in obj:
            out += _strings(v)
        return out
    if isinstance(obj, dict):
        out = []
        for v in obj.values():
            out += _strings(v)
        return out
    if isinstance(obj, (int, float)):
        return [str(obj)]
    return []


def fact_values(facts):
    """Every numeric token any fact carries."""
    vals = set()
    for f in facts:
        vals.update(numbers(f.get("value", "")))
        vals.update(numbers(f.get("claim", "")))
        for v in f.get("values") or []:
            vals.update(numbers(v))
    return vals


def fact_times(facts):
    out = set()
    for f in facts:
        out.update(clock_times(f.get("value", "")))
        out.update(clock_times(f.get("claim", "")))
    return out


def parse_ts(s):
    """ISO-8601 with an offset -> epoch seconds. Naive input is refused."""
    from datetime import datetime
    d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("no offset in %r" % s)
    return d.timestamp()


# ---------------------------------------------------------------- job

class Job:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.piece = read_json(os.path.join(self.root, "piece.json"))
        self.facts = read_json(os.path.join(self.root, "facts.json"), []) or []
        self.assets = read_json(os.path.join(self.root, "assets.json"), []) or []
        self.durations = read_json(os.path.join(self.root, "durations.json"), {}) or {}
        self.publish = read_json(os.path.join(self.root, "publish.json"), {}) or {}
        self.channel = (self.piece or {}).get("channel", "")
        self.profile = PROFILES.get(self.channel, {})

    def path(self, rel):
        return os.path.join(self.root, rel)

    def beats(self):
        return (self.piece or {}).get("beats") or []


# ---------------------------------------------------------------- gates
# Each gate returns a list of problem strings. Empty list = pass.

def g01_shape(j):
    p = []
    piece = j.piece
    if not piece:
        return ["piece.json missing or unreadable"]
    for k in ("piece_id", "channel", "class", "slot_at", "title", "target"):
        if not piece.get(k):
            p.append("piece.json has no %r" % k)
    if piece.get("channel") not in PROFILES:
        p.append("unknown channel %r (known: %s)" % (piece.get("channel"), ", ".join(PROFILES)))
    try:
        parse_ts(piece.get("slot_at", ""))
    except Exception as e:
        p.append("slot_at is not an offset timestamp: %s" % e)
    if not j.beats():
        p.append("no beats")
    seen = set()
    for i, b in enumerate(j.beats(), 1):
        bid = b.get("id")
        if not bid:
            p.append("beat %d has no id" % i)
        elif bid in seen:
            p.append("duplicate beat id %r" % bid)
        seen.add(bid)
        for k in ("card", "line", "caption", "audio"):
            if not b.get(k):
                p.append("beat %s has no %r" % (bid or i, k))
        if b.get("hook_owns_caption") and b.get("caption") != b.get("line"):
            p.append("beat %s: hook_owns_caption is set and caption != line" % (bid or i))
    return p


def g02_evidence(j):
    p = []
    if not j.facts:
        return ["facts.json is empty: a script with no facts file is a script with no sources"]
    for f in j.facts:
        fid = f.get("id") or "(no id)"
        for k in ("id", "claim", "value", "source", "url", "retrieved_at"):
            if not f.get(k):
                p.append("fact %s has no %r" % (fid, k))
        if f.get("url") and not re.match(r"https?://", f["url"]):
            p.append("fact %s url is not a URL: %r" % (fid, f["url"]))
        if not f.get("quote"):
            p.append("fact %s has no quote: a source with nothing read from it is a check that checked nothing" % fid)
        try:
            age_h = (parse_ts(j.piece["slot_at"]) - parse_ts(f.get("retrieved_at"))) / 3600.0
            if age_h > FACT_MAX_AGE_H:
                p.append("fact %s was read %.1f h before the slot (max %d)" % (fid, age_h, FACT_MAX_AGE_H))
            if age_h < -1:
                p.append("fact %s is stamped after the slot" % fid)
        except Exception as e:
            p.append("fact %s retrieved_at unusable: %s" % (fid, e))
        if f.get("contested"):
            hosts = set()
            for s in f.get("sources") or []:
                u = s.get("url") if isinstance(s, dict) else s
                m = re.match(r"https?://([^/]+)", str(u))
                if m:
                    hosts.add(m.group(1))
            if len(hosts) < 2:
                p.append("fact %s is contested and has %d independent host(s)" % (fid, len(hosts)))
    return p


def g03_numbers(j):
    p = []
    known = fact_values(j.facts)
    spoken_required = [f for f in j.facts if f.get("spoken")]
    corpus = " ".join(all_published_text(j.piece))
    for n in sorted(set(numbers(corpus)), key=lambda x: (len(x), x)):
        if n not in known:
            p.append("number %r is published but is in no fact" % n)
    for f in spoken_required:
        if norm_text(f.get("value", "")) not in norm_text(corpus):
            p.append("fact %s is marked spoken and its value %r is not in the script"
                     % (f.get("id"), f.get("value")))
    return p


def g04_caption_is_speech(j):
    p = []
    for b in j.beats():
        cap, line = b.get("caption"), b.get("line")
        if not cap or not line:
            continue
        if norm_text(cap) != norm_text(line):
            p.append("beat %s: the card says %r and the voice says %r"
                     % (b.get("id"), cap[:60], line[:60]))
    return p


def g05_time_agreement(j):
    p = []
    known = fact_times(j.facts)
    for b in j.beats():
        for t in clock_times(b.get("caption", "")):
            if t not in known:
                p.append("beat %s shows %s, which is not a fact time" % (b.get("id"), t))
    fx = j.piece.get("fixture") or {}
    if fx.get("kickoff_local"):
        k = fx["kickoff_local"]
        if k not in known:
            p.append("fixture kickoff %s is not in the facts file" % k)
        if not any(k in (b.get("caption") or "") for b in j.beats()) and j.piece.get("class") in ("roundup", "analysis"):
            p.append("fixture kickoff %s never appears on a card" % k)
    for t in clock_times(j.piece.get("title", "")):
        if t not in known:
            p.append("title carries %s, which is not a fact time" % t)
    return p


def g06_digits(j):
    p = []
    if not j.profile.get("western_digits"):
        return p
    for field, value in (("title", j.piece.get("title")),
                         ("description", j.piece.get("description"))):
        if has_eastern(value or ""):
            p.append("%s carries Arabic-Indic digits: %r" % (field, value))
    for b in j.beats():
        for text in [b.get("caption", "")] + _strings(b.get("args")):
            if has_eastern(text):
                p.append("beat %s draws Arabic-Indic digits: %r" % (b.get("id"), text[:60]))
    for name, rel in (j.piece.get("captions") or {}).items():
        txt = _read_text(j, rel)
        if has_eastern(txt):
            p.append("%s caption carries Arabic-Indic digits" % name)
    return p


def g07_budget(j):
    p = []
    lines = [b.get("line", "") for b in j.beats()]
    total = sum(len(x) for x in lines)
    lo, hi = (j.piece.get("target") or {}).get("narration_chars") or [0, 10 ** 9]
    if not lo <= total <= hi:
        p.append("narration is %d chars, target %d-%d" % (total, lo, hi))
    for b in j.beats():
        line = b.get("line", "")
        bid = b.get("id")
        base = base_chars(line)
        if base > BASE_CHAR_MAX:
            p.append("beat %s line is %d base characters (writing max %d: 188 typed renders "
                     "clean, 200 typed invents words)" % (bid, base, BASE_CHAR_MAX))
        if len(line) > BEAT_CHAR_MAX:
            p.append("beat %s line is %d typed chars (max %d, the voice truncates silently)"
                     % (bid, len(line), BEAT_CHAR_MAX))
        parts = b.get("parts") or []
        if len(line) > TYPED_ENGINE_MAX and not parts:
            p.append("beat %s is %d typed chars with no declared split (engine max %d; "
                     "declare the parts so the boundary can be checked)"
                     % (bid, len(line), TYPED_ENGINE_MAX))
        prev = None
        for i, part in enumerate(parts, 1):
            if len(part) > TYPED_ENGINE_MAX:
                p.append("beat %s part %d is %d typed chars (engine max %d)"
                         % (bid, i, len(part), TYPED_ENGINE_MAX))
            if i > 1:
                if prev is not None and not prev.rstrip().endswith((".", "!", "?", "…", ":", "؛")):
                    p.append("beat %s part %d does not end a sentence, so part %d starts mid-thought"
                             % (bid, i - 1, i))
                ok, why = continuation_shape(part)
                if not ok:
                    p.append("beat %s part %d starts a fragment: %s" % (bid, i, why))
            prev = part
    return p


def g08_voice_matches_script(j):
    p = []
    d = j.durations.get("audio") or {}
    beats = j.beats()
    if not beats:
        return p
    total_chars = sum(len(b.get("line", "")) for b in beats)
    total_audio = 0.0
    for b in beats:
        bid = b.get("id")
        rel = b.get("audio")
        if not rel:
            continue
        path = j.path(rel)
        if not os.path.exists(path):
            p.append("beat %s audio file missing: %s" % (bid, rel))
            continue
        measured = wav_duration(path)
        if measured is None:
            p.append("beat %s audio is not a readable WAV: %s" % (bid, rel))
            continue
        rec = b.get("audio_duration_s")
        if rec is None:
            p.append("beat %s has no measured audio_duration_s" % bid)
        elif abs(measured - float(rec)) > AUDIO_TOLERANCE:
            p.append("beat %s: the file runs %.2fs, the voice lane recorded %.2fs"
                     % (bid, measured, float(rec)))
        if bid in d and abs(measured - float(d[bid])) > AUDIO_TOLERANCE:
            p.append("beat %s: the file runs %.2fs, the build says %.2fs"
                     % (bid, measured, float(d[bid])))
        total_audio += measured
    if total_chars and total_audio:
        rate = total_chars / total_audio
        for b in beats:
            rel = b.get("audio")
            if not rel or not os.path.exists(j.path(rel)):
                continue
            measured = wav_duration(j.path(rel))
            if measured is None:
                continue
            expected = len(b.get("line", "")) / rate
            if expected and abs(measured - expected) / expected > RATE_TOLERANCE:
                p.append("beat %s reads %.2fs for %d chars; the piece's own pace says %.2fs"
                         % (b.get("id"), measured, len(b.get("line", "")), expected))
    return p


def g09_assembly(j):
    p = []
    marks = j.durations.get("beats") or []
    beats = j.beats()
    if not marks:
        return ["durations.json has no beat marks: the export was never compared to the build"]
    ids = [m.get("id") for m in marks]
    if ids != [b.get("id") for b in beats]:
        p.append("build marks %r do not match beats %r in order"
                 % (ids, [b.get("id") for b in beats]))
    overhead = j.durations.get("overhead_s")
    master = j.durations.get("master_s")
    if overhead is None or master is None:
        p.append("durations.json has no master_s/overhead_s")
        return p
    s = sum(float(m.get("dur") or 0) for m in marks) + float(overhead)
    if abs(float(master) - s) > MASTER_TOLERANCE:
        p.append("master is %.2fs, its own marks plus overhead say %.2fs" % (float(master), s))
    by_id = {b.get("id"): b for b in beats}
    for m in marks:
        b = by_id.get(m.get("id"))
        if not b:
            continue
        if float(m.get("dur") or 0) + 0.01 < float(b.get("audio_duration_s") or 0):
            p.append("beat %s holds %.2fs but its line runs %.2fs"
                     % (m.get("id"), float(m.get("dur") or 0), float(b.get("audio_duration_s") or 0)))
    master_rel = j.piece.get("master", "master.mp4")
    if not os.path.exists(j.path(master_rel)):
        p.append("the master file %s does not exist" % master_rel)
    else:
        got = probe_media(j.path(master_rel))
        if not got or not got.get("duration"):
            p.append("the master exists and cannot be measured (%s)" % master_rel)
        elif abs(got["duration"] - float(master)) > MASTER_TOLERANCE:
            p.append("the master file runs %.2fs, the build recorded %.2fs"
                     % (got["duration"], float(master)))
    if j.piece.get("requires_vertical"):
        vrel = j.piece.get("vertical", "vertical.mp4")
        if not os.path.exists(j.path(vrel)):
            p.append("no vertical cut (%s) and this piece needs one" % vrel)
        else:
            got = probe_media(j.path(vrel))
            if not got or not got.get("width") or not got.get("height"):
                p.append("the vertical cut cannot be measured (%s)" % vrel)
            elif got["height"] <= got["width"]:
                p.append("the vertical cut is %sx%s, not taller than wide"
                         % (got["width"], got["height"]))
            elif got.get("duration") and abs(got["duration"] - float(master)) > MASTER_TOLERANCE:
                p.append("the vertical cut runs %.2fs, the master %.2fs"
                         % (got["duration"], float(master)))
    return p


def g10_assets(j):
    p = []
    index = {a.get("file"): a for a in j.assets}
    for b in j.beats():
        files = b.get("assets") or []
        if not files:
            p.append("beat %s has no asset" % b.get("id"))
        for rel in files:
            a = index.get(rel)
            if not a:
                p.append("beat %s asset %s is not in assets.json" % (b.get("id"), rel))
                continue
            if not os.path.exists(j.path(rel)):
                p.append("asset %s does not exist" % rel)
            if not a.get("licence"):
                p.append("asset %s has no licence" % rel)
            if not a.get("licence_page"):
                p.append("asset %s has a licence with no page" % rel)
            if a.get("kind") == "photo" and a.get("has_text"):
                p.append("asset %s is a photo with text drawn on it" % rel)
            if a.get("generated") and not a.get("prompt"):
                p.append("asset %s is generated with no prompt on record" % rel)
    if j.piece.get("class") in ("analysis", "long", "roundup"):
        kinds = {a.get("generated") for a in j.assets}
        if True not in kinds:
            p.append("no generated scene in the piece (rule: real material plus generated fills)")
        if False not in kinds:
            p.append("no real photo or footage in the piece (generated only)")
    return p


def g11_title(j):
    p = []
    title = j.piece.get("title", "")
    if len(title) > TITLE_MAX:
        p.append("title is %d chars (max %d)" % (len(title), TITLE_MAX))
    for w in CLICKBAIT:
        if w in title:
            p.append("title carries %r" % w)
    known = fact_values(j.facts)
    for n in numbers(title):
        if n not in known:
            p.append("title number %r is in no fact" % n)
    fx = j.piece.get("fixture") or {}
    if fx.get("home") and j.piece.get("class") in ("analysis", "lineup"):
        if norm_text(fx["home"]) not in norm_text(title) and norm_text(fx.get("away", "")) not in norm_text(title):
            p.append("title names neither side of the fixture")
    return p


def g12_description(j):
    p = []
    desc = j.piece.get("description", "")
    if not desc:
        return ["no description"]
    for bad in j.profile.get("description_forbidden", ()):
        if bad in desc:
            p.append("description carries %r, which the channel forbids" % bad)
    if j.profile.get("description_sources"):
        have = set(re.findall(r"https?://\S+", desc))
        want = {f.get("url") for f in j.facts if f.get("url")}
        for u in sorted(want - have):
            p.append("description does not carry the source %s" % u)
        for u in sorted(have - want):
            if "youtube.com" in u or "youtu.be" in u:
                continue
            p.append("description carries a source that is in no fact: %s" % u)
    if j.profile.get("store_link") and STORE not in desc:
        p.append("description has no store link")
    for who in PERSONAL:
        if who in desc or who in j.piece.get("title", ""):
            p.append("description or title carries the personal identifier %r" % who)
    return p


def g13_hashtags(j):
    p = []
    tags = list(j.piece.get("hashtags") or [])
    if not 2 <= len(tags) <= 5:
        p.append("%d hashtags on the piece (2-5)" % len(tags))
    if len(set(tags)) != len(tags):
        p.append("duplicate hashtag in the piece")
    for name, rel in (j.piece.get("captions") or {}).items():
        txt = _read_text(j, rel)
        found = re.findall(r"#([^\s#]+)", txt)
        if len(found) != len(set(found)):
            p.append("%s caption repeats a hashtag" % name)
        if re.search(r"\S#", txt.replace("\\n", "\n")):
            p.append("%s caption glues a hashtag to the word before it" % name)
    if j.piece.get("class") == "lineup":
        fx = j.piece.get("fixture") or {}
        for side in ("home", "away"):
            want = "#" + str(fx.get(side, "")).replace(" ", "_")
            if fx.get(side) and want not in tags:
                p.append("lineup card has no %s hashtag" % want)
        if not any(("الدوري" in t) or ("البريميرليج" in t) or ("دوري" in t) for t in tags):
            p.append("lineup card has no league hashtag")
    return p


def g14_readback(j):
    p = []
    pub = j.publish
    if not pub:
        return ["publish.json missing: nothing was read back"]
    vid = pub.get("video_id")
    if not vid:
        p.append("publish.json has no video_id")
    if pub.get("title") != j.piece.get("title"):
        p.append("the platform title %r is not the approved title %r"
                 % (pub.get("title"), j.piece.get("title")))
    master = j.durations.get("master_s")
    if pub.get("duration_s") is None:
        p.append("publish.json has no duration_s")
    elif master and abs(float(pub["duration_s"]) - float(master)) > PUBLISH_TOLERANCE:
        p.append("uploaded duration %.2fs is not the master's %.2fs" % (float(pub["duration_s"]), float(master)))
    try:
        delta = abs(parse_ts(pub.get("published_at")) - parse_ts(j.piece.get("slot_at"))) / 60.0
        if delta > SLOT_TOLERANCE_MIN:
            p.append("published %.1f min from the slot (max %d)" % (delta, SLOT_TOLERANCE_MIN))
    except Exception as e:
        p.append("published_at unusable: %s" % e)
    hashes = pub.get("captions_sha256") or {}
    for name, rel in (j.piece.get("captions") or {}).items():
        if not os.path.exists(j.path(rel)):
            p.append("%s caption file missing" % name)
            continue
        want = sha256_file(j.path(rel))
        if hashes.get(name) != want:
            p.append("%s caption sent is not the caption gated (hash %s)"
                     % (name, (hashes.get(name) or "absent")[:12]))
    return p


def g15_legs(j):
    p = []
    legs = j.piece.get("legs") or {}
    for leg in LEGS:
        row = legs.get(leg)
        if not row:
            p.append("leg %s is not accounted for" % leg)
            continue
        if row.get("id"):
            continue
        reason = row.get("skip_reason") or ""
        if len(reason) < SKIP_MIN:
            p.append("leg %s has neither an id nor a named reason" % leg)
    yt, tg = legs.get("youtube") or {}, legs.get("telegram") or {}
    if yt.get("published_at") and tg.get("published_at"):
        try:
            gap = (parse_ts(tg["published_at"]) - parse_ts(yt["published_at"])) / 60.0
            if gap > TELEGRAM_WITHIN_MIN:
                p.append("Telegram leg came %.1f min after YouTube (max %d)" % (gap, TELEGRAM_WITHIN_MIN))
            if gap < -1:
                p.append("Telegram leg is stamped before YouTube")
        except Exception as e:
            p.append("leg timestamps unusable: %s" % e)
    return p


def _read_text(j, rel):
    path = j.path(rel)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as fh:
        return fh.read()


STAGE_NAMES = {1: "facts and script", 2: "voice", 3: "picture", 4: "export",
               5: "package", 6: "publish and legs"}

GATES = [
    ("G01", 1, "job shape", g01_shape),
    ("G02", 1, "facts carry evidence", g02_evidence),
    ("G03", 1, "every published number is a fact", g03_numbers),
    ("G04", 1, "the card says what the voice says", g04_caption_is_speech),
    ("G05", 1, "times agree with facts", g05_time_agreement),
    ("G06", 1, "western digits", g06_digits),
    ("G07", 1, "narration budget", g07_budget),
    ("G08", 2, "voice matches script", g08_voice_matches_script),
    ("G09", 4, "export matches parts", g09_assembly),
    ("G10", 3, "assets licensed and present", g10_assets),
    ("G11", 5, "title rules", g11_title),
    ("G12", 5, "description rules", g12_description),
    ("G13", 5, "hashtags", g13_hashtags),
    ("G14", 6, "publish read-back", g14_readback),
    ("G15", 6, "legs accounted", g15_legs),
]


def run(job, stages=None):
    results = []
    for code, stage, name, fn in GATES:
        if stages and stage not in stages:
            continue
        try:
            problems = fn(job)
        except Exception as e:
            problems = ["gate raised %s: %s" % (type(e).__name__, e)]
        results.append({"code": code, "stage": stage, "name": name,
                        "ok": not problems, "problems": problems})
    return results


# ---------------------------------------------------------------- example

EXAMPLE_LINES = [
    ("A01", "stat", "الجولة 13 بتلعب النهاردة في مصر، وفيها ماتشين.",
     ["assets/walkout.jpg"]),
    ("A02", "results", "إنبي والبنك الأهلي في 17:00، وبيراميدز والزمالك في 20:00.",
     ["assets/nbe.jpg"]),
    ("A03", "versus", "الفرق بينهم في الجدول مش في الاسم.",
     ["assets/pitch.jpg"]),
    ("A04", "pattern", "اللي بيتكرر إن الماتش الكبير بيتلعب بعد المغرب.",
     ["assets/generated-night.jpg"]),
    ("A05", "fixtures", "قدامنا ماتشين النهاردة، واحد في 17:00 والتاني في 20:00.",
     ["assets/fixtures.jpg"]),
    ("A06", "end", "تابع EDGE.", ["assets/end.jpg"]),
]


def make_example(root):
    """Write a clean, internally consistent EDGE roundup job. Returns the path."""
    os.makedirs(root, exist_ok=True)
    for d in ("audio", "assets", "captions"):
        os.makedirs(os.path.join(root, d), exist_ok=True)

    slot = "2026-12-27T19:30:00+02:00"
    facts = [
        {"id": "F1", "claim": "إنبي والبنك الأهلي في 17:00", "value": "17:00", "spoken": True,
         "source": "site/data.json", "url": "https://andrew101018.github.io/EDGE/",
         "retrieved_at": "2026-12-27T15:20:00+02:00",
         "quote": "2026-12-27T17:00+02:00 ENPPI v National Bank of Egypt"},
        {"id": "F2", "claim": "بيراميدز والزمالك في 20:00", "value": "20:00", "spoken": True,
         "source": "site/data.json", "url": "https://andrew101018.github.io/EDGE/",
         "retrieved_at": "2026-12-27T15:20:00+02:00",
         "quote": "2026-12-27T20:00+02:00 Pyramids v Zamalek"},
        {"id": "F3", "claim": "الجولة 13", "value": "13", "spoken": True,
         "source": "site/data.json", "url": "https://andrew101018.github.io/EDGE/",
         "retrieved_at": "2026-12-27T15:20:00+02:00",
         "quote": "round 13, 27 December 2026"},
        {"id": "F4", "claim": "الماتش الكبير بعد المغرب", "value": "20:00", "spoken": False,
         "source": "site/data.json", "url": "https://andrew101018.github.io/EDGE/",
         "retrieved_at": "2026-12-27T15:20:00+02:00",
         "quote": "2026-12-27T20:00+02:00 Pyramids v Zamalek"},
    ]
    assets = [
        {"file": "assets/walkout.jpg", "kind": "photo", "licence": "CC BY-SA 4.0",
         "licence_page": "https://commons.wikimedia.org/wiki/File:Example.jpg",
         "author": "Example", "subject": "stadium", "generated": False},
        {"file": "assets/nbe.jpg", "kind": "photo", "licence": "CC BY-SA 4.0",
         "licence_page": "https://commons.wikimedia.org/wiki/File:Example2.jpg",
         "author": "Example", "subject": "crest", "generated": False},
        {"file": "assets/pitch.jpg", "kind": "graphic", "licence": "own work",
         "licence_page": "https://andrew101018.github.io/EDGE/", "author": "EDGE",
         "subject": "pitch", "generated": False},
        {"file": "assets/generated-night.jpg", "kind": "generated", "licence": "own work",
         "licence_page": "https://andrew101018.github.io/EDGE/", "author": "EDGE",
         "subject": "night match", "generated": True, "prompt": "stadium at night, no faces"},
        {"file": "assets/fixtures.jpg", "kind": "graphic", "licence": "own work",
         "licence_page": "https://andrew101018.github.io/EDGE/", "author": "EDGE",
         "subject": "fixtures", "generated": False},
        {"file": "assets/end.jpg", "kind": "graphic", "licence": "own work",
         "licence_page": "https://andrew101018.github.io/EDGE/", "author": "EDGE",
         "subject": "end card", "generated": False},
    ]
    for a in assets:
        with open(os.path.join(root, a["file"]), "wb") as fh:
            fh.write(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
    rate = 12.4
    beats, marks, audio = [], [], {}
    def write_wav(path, seconds):
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * int(round(seconds * 8000)))
    t = 0.0
    for bid, card, line, files in EXAMPLE_LINES:
        a = round(len(line) / rate, 2)
        dur = round(a + (4.0 if card == "end" else 0.45), 2)
        beats.append({"id": bid, "card": card, "line": line, "caption": line,
                      "audio": "audio/%s.wav" % bid, "audio_duration_s": a,
                      "assets": files})
        marks.append({"id": bid, "start": round(t, 2), "dur": dur})
        audio[bid] = a
        t += dur
        write_wav(os.path.join(root, "audio", "%s.wav" % bid), a)
    overhead = 0.0
    master = round(t, 2)
    total_chars = sum(len(x[2]) for x in EXAMPLE_LINES)
    title = "الجولة 13 في مصر: إنبي والبنك، وبيراميدز والزمالك"
    description = ("تحليل الجولة 13 في الدوري المصري: ماتشين النهاردة، وواحد منهم بعد المغرب.\n"
                   "اشترك في القناة: https://andrew101018.github.io/EDGE/store")
    captions = {
        "telegram": title + "\n\n#الدوري_المصري #إنبي #بيراميدز",
        "instagram": title + "\n\n#الدوري_المصري #إنبي #بيراميدز",
        "facebook": title + "\n\n#الدوري_المصري #إنبي #بيراميدز",
        "threads": title + "\n\n#الدوري_المصري #إنبي #بيراميدز",
        "tiktok": title + "\n\n#الدوري_المصري #إنبي #بيراميدز",
    }
    cap_hashes = {}
    for name, text in captions.items():
        rel = "captions/%s.txt" % name
        with open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
            fh.write(text)
        cap_hashes[name] = sha256_file(os.path.join(root, rel))

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("make_example needs ffmpeg and ffprobe: the example carries a real "
                         "master and a real vertical cut, because the gates measure them")
    for rel, size in (("master.mp4", "320x180"), ("vertical.mp4", "180x320")):
        subprocess.run(["ffmpeg", "-y", "-v", "error",
                        "-f", "lavfi", "-i", "color=c=black:s=%s:r=5" % size,
                        "-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono",
                        "-t", "%.2f" % master, "-c:v", "libx264", "-preset", "ultrafast",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                        os.path.join(root, rel)], check=True, capture_output=True)

    piece = {
        "schema": 1, "channel": "edge", "piece_id": "edge-20261227-daily",
        "class": "roundup", "slot_at": slot, "title": title,
        "requires_vertical": True, "master": "master.mp4", "vertical": "vertical.mp4",
        "description": description,
        "hashtags": ["#الدوري_المصري", "#إنبي", "#بيراميدز"],
        "target": {"narration_chars": [total_chars - 40, total_chars + 40],
                   "duration_s": [master - 5, master + 5]},
        "fixture": {"home": "إنبي", "away": "البنك الأهلي",
                    "kickoff_local": "17:00", "competition": "الدوري المصري"},
        "beats": beats,
        "captions": {k: "captions/%s.txt" % k for k in captions},
        "legs": {
            "youtube": {"id": "EXAMPLE01", "published_at": "2026-12-27T19:31:00+02:00"},
            "telegram": {"id": "1001", "published_at": "2026-12-27T19:33:00+02:00"},
            "instagram": {"skip_reason": "الملف الأفقي فقط في هذا البناء"},
            "facebook": {"id": "2001"},
            "threads": {"id": "3001"},
            "tiktok": {"skip_reason": "لا مسار مؤتمت، والمقطع الطولي لم يجهز"},
        },
    }
    publish = {"video_id": "EXAMPLE01", "title": title,
               "published_at": "2026-12-27T19:31:00+02:00",
               "duration_s": master, "captions_sha256": cap_hashes}
    durations = {"master_s": master, "overhead_s": overhead,
                 "beats": marks, "audio": audio}

    for name, obj in (("piece.json", piece), ("facts.json", facts),
                      ("assets.json", assets), ("durations.json", durations),
                      ("publish.json", publish)):
        with open(os.path.join(root, name), "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=2)
    return root


# ---------------------------------------------------------------- selftest

def _mutations():
    """One seeded defect per gate. Each entry: (gate code, label, mutate(job dicts))."""
    def m(over):
        def fn(d):
            for path, value in over:
                node = d
                for k in path[:-1]:
                    node = node[k]
                node[path[-1]] = value
        return fn

    def drop(path):
        def fn(d):
            node = d
            for k in path[:-1]:
                node = node[k]
            node.pop(path[-1], None)
        return fn

    return [
        ("G01", "beat without audio", drop(("piece", "beats", 0, "audio"))),
        ("G02", "fact with no quote", m([(("facts", 0, "quote"), "")])),
        ("G03", "number not in facts", m([(("piece", "beats", 1, "line"),
                                          "إنبي والبنك الأهلي في 18:00، وبيراميدز والزمالك في 20:00."),
                                        (("piece", "beats", 1, "caption"),
                                          "إنبي والبنك الأهلي في 18:00، وبيراميدز والزمالك في 20:00.")])),
        ("G04", "card says a different name", m([(("piece", "beats", 2, "caption"),
                                                 "الفرق بينهم في الجدول مش في النتيجة.")])),
        ("G05", "card time not in facts", m([(("piece", "beats", 4, "line"),
                                             "قدامنا ماتشين النهاردة، واحد في 17:00 والتاني في 21:00."),
                                           (("piece", "beats", 4, "caption"),
                                             "قدامنا ماتشين النهاردة، واحد في 17:00 والتاني في 21:00.")])),
        ("G06", "Arabic-Indic digits in the title", m([(("piece", "title"),
                                                        "الجولة ١٣ في مصر: إنبي والبنك")])),
        ("G07", "narration far over budget", m([(("piece", "beats", 3, "line"),
                                                 "اللي بيتكرر " + "جدا " * 80),
                                               (("piece", "beats", 3, "caption"),
                                                 "اللي بيتكرر " + "جدا " * 80)])),
        ("G07", "a 200-base-character line", m([(("piece", "beats", 0, "line"), "كلمة " * 40),
                                               (("piece", "beats", 0, "caption"), "كلمة " * 40),
                                               (("piece", "target", "narration_chars"), [0, 10000])])),
        ("G07", "typed over 200 with no split", m([(("piece", "beats", 0, "line"), "كلمة " * 45),
                                                  (("piece", "beats", 0, "caption"), "كلمة " * 45),
                                                  (("piece", "target", "narration_chars"), [0, 10000])])),
        ("G07", "a split that starts on a fragment",
         m([(("piece", "beats", 0, "parts"),
             ["الجملة الأولى كاملة ولها فاعل وتنتهي هنا.", "1990، ملعب أوليمبيكو"]),
            (("piece", "beats", 0, "line"), "الجملة الأولى كاملة ولها فاعل وتنتهي هنا. 1990، ملعب أوليمبيكو"),
            (("piece", "beats", 0, "caption"), "الجملة الأولى كاملة ولها فاعل وتنتهي هنا. 1990، ملعب أوليمبيكو"),
            (("piece", "target", "narration_chars"), [0, 10000])])),
        ("G08", "one beat's audio out of pace", m([(("piece", "beats", 2, "audio_duration_s"), 9.5)])),
        ("G09", "master longer than its marks", m([(("durations", "master_s"), 999.0)])),
        ("G10", "asset with no licence", m([(("assets", 1, "licence"), "")])),
        ("G11", "title too long", m([(("piece", "title"), "الجولة " + "13 " * 30)])),
        ("G12", "store link removed", m([(("piece", "description"), "تحليل الجولة 13 في الدوري المصري.")])),
        ("G13", "duplicate hashtag", m([(("piece", "hashtags"),
                                          ["#الدوري_المصري", "#إنبي", "#إنبي"])])),
        ("G14", "platform title differs", m([(("publish", "title"), "عنوان تاني خالص")])),
        ("G15", "Telegram leg missing", drop(("piece", "legs", "telegram"))),
    ]


def selftest(verbose=True):
    """A gate is only a gate if it fails on the thing it is for."""
    tmp = tempfile.mkdtemp(prefix="line-selftest-")
    base = make_example(os.path.join(tmp, "clean"))
    clean = run(Job(base))
    failed_clean = [r["code"] for r in clean if not r["ok"]]
    fired = {code: [] for code, _, _, _ in GATES}
    rows = []
    for idx, (code, label, fn) in enumerate(_mutations(), 1):
        d = copy.deepcopy({k: read_json(os.path.join(base, k + ".json"), {})
                           for k in ("piece", "facts", "assets", "durations", "publish")})
        fn(d)
        bad = os.path.join(tmp, "m-%02d-%s" % (idx, code))
        shutil.copytree(base, bad)
        for k, v in d.items():
            with open(os.path.join(bad, k + ".json"), "w", encoding="utf-8") as fh:
                json.dump(v, fh, ensure_ascii=False, indent=2)
        res = {r["code"]: r for r in run(Job(bad))}
        hit = not res[code]["ok"]
        if hit:
            fired[code].append(label)
        others = [c for c, r in res.items() if not r["ok"] and c != code]
        rows.append((code, label, hit, others))
    vacuous = [c for c, hits in fired.items() if not hits]
    if verbose:
        print("SELFTEST clean job: %s" % ("PASS" if not failed_clean else "FAIL " + ",".join(failed_clean)))
        for code, label, hit, others in rows:
            print("  %s %-28s %s%s" % (code, label, "FIRED" if hit else "DID NOT FIRE",
                                       ("  (also: %s)" % ",".join(others)) if others else ""))
        print("SELFTEST vacuous gates: %s" % (", ".join(vacuous) if vacuous else "none"))
    shutil.rmtree(tmp, ignore_errors=True)
    return (not failed_clean) and not vacuous


# ---------------------------------------------------------------- cli

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--job")
    ap.add_argument("--stage", type=int, action="append")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--make-example")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args(argv)

    if a.make_example:
        print(make_example(a.make_example))
        return 0
    if a.selftest:
        return 0 if selftest() else 1
    if not a.job:
        ap.error("--job DIR, --make-example DIR or --selftest")
    job = Job(a.job)
    if not job.piece:
        print("JOB_UNREADABLE %s: no piece.json" % a.job)
        return 2
    stages = set(a.stage or []) or None
    results = run(job, stages)
    if a.status:
        blocked = [r for r in results if not r["ok"]]
        if not blocked:
            print("CLEAR: %s has passed every gate" % job.piece.get("piece_id"))
            return 0
        first = blocked[0]
        print("NEXT: stage %d (%s) — %s %s" % (first["stage"], STAGE_NAMES[first["stage"]],
                                               first["code"], first["name"]))
        for prob in first["problems"]:
            print("  - %s" % prob)
        print("%d gate(s) still open: %s" % (len(blocked), ", ".join(r["code"] for r in blocked)))
        return 1
    if a.json:
        print(json.dumps({"job": a.job, "ok": all(r["ok"] for r in results),
                          "results": results}, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print("%s %s %-38s %s" % ("PASS" if r["ok"] else "FAIL", r["code"], r["name"],
                                      "" if r["ok"] else r["problems"][0]))
            for prob in r["problems"][1:]:
                print("     %s" % prob)
        bad = [r["code"] for r in results if not r["ok"]]
        print("\n%s (%d gates, %d failed%s)" % ("BLOCKED" if bad else "CLEAR",
                                                len(results), len(bad),
                                                ": " + ", ".join(bad) if bad else ""))
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
