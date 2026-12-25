# usage: python3 scripts/score_card.py score.json out.png
# EDGE score card, 1080x1350, no credits. Same shape as scripts/lineup.py: build the page,
# render it with headless Chrome, then refuse to hand back a card that is blank or collapsed.
#
# Input (every field below is required; the script refuses to draw if any is empty):
#   {
#     "comp":  "الدوري الإنجليزي الممتاز",
#     "round": "الجولة ١٦",
#     "home":  {"name": "ليفربول", "score": 2},
#     "away":  {"name": "توتنهام", "score": 1},
#     "scorers": [
#       {"team": "home", "name": "جاكبو", "minute": "٨٣"},
#       {"team": "away", "name": "سون", "minute": "٦١"}
#     ]
#   }
#
# Why it exists (Main, 20 Dec): a late goal arrives in every round and there was no route to a
# score card, so one had to be hand-drawn with PIL at 21:30 on 19 Dec. This is that route.
#
# The guard that matters: the number is the truth and the scorer list must not contradict it.
# More scorers on a side than that side scored is a card that lies, so the script refuses it.
import base64
import html
import json
import os
import re
import struct
import subprocess
import sys
import urllib.request
import zlib

FONT_URL = ("https://raw.githubusercontent.com/google/fonts/main/ofl/"
            "notonaskharabic/NotoNaskhArabic%5Bwght%5D.ttf")
FONT_CACHE = os.environ.get("EDGE_FONT_CACHE", "/tmp/edge-noto-naskh.ttf")
LATIN_URL = ("https://raw.githubusercontent.com/andrew101018/EDGE/main/fonts/cairo-latin.woff2")
LATIN_CACHE = os.environ.get("EDGE_LATIN_CACHE", "/tmp/edge-cairo-latin.woff2")

WESTERN = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")
DIGIT = {c: i for i, c in enumerate("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")}
DIGIT.update({c: i for i, c in enumerate("0123456789")})


def western_digits(value):
    """Every digit a reader sees is Western (Main, 25 Dec 11:35).

    A scoreline in Arabic-Indic is slower to read at a glance, which is the one
    thing a score card cannot be, and the models Andrew names set scores in
    Western digits. Either script is accepted on input."""
    if isinstance(value, str):
        return value.translate(WESTERN)
    if isinstance(value, list):
        return [western_digits(v) for v in value]
    if isinstance(value, dict):
        return {k: western_digits(v) for k, v in value.items()}
    return value


def _download(url, path, minimum):
    if os.path.exists(path) and os.path.getsize(path) >= minimum:
        return open(path, "rb").read()
    with urllib.request.urlopen(url, timeout=60) as r:
        blob = r.read()
    if len(blob) < minimum:
        raise SystemExit("downloaded file too small: %s bytes from %s" % (len(blob), url))
    open(path, "wb").write(blob)
    return blob


def _font_names(blob):
    count = struct.unpack(">H", blob[4:6])[0]
    names = []
    for i in range(count):
        tag, _cs, off, _ln = struct.unpack(">4sIII", blob[12 + 16 * i:28 + 16 * i])
        if tag != b"name":
            continue
        total, strings = struct.unpack(">HH", blob[off + 2:off + 6])
        for j in range(total):
            pid, _eid, _lid, nid, slen, soff = struct.unpack(">6H", blob[off + 6 + 12 * j:off + 18 + 12 * j])
            raw = blob[off + strings + soff:off + strings + soff + slen]
            try:
                text = raw.decode("utf-16-be") if pid in (0, 3) else raw.decode("latin-1")
            except Exception:
                continue
            if nid in (1, 4, 6):
                names.append(text)
    return names


def noto_naskh():
    blob = _download(FONT_URL, FONT_CACHE, 100000)
    if blob[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        raise SystemExit("font file is not a TrueType/OpenType font")
    names = _font_names(blob)
    if not any("Naskh" in n for n in names):
        raise SystemExit("downloaded font is not Noto Naskh Arabic: %r" % names[:4])
    print("font verified: %s (%d bytes)" % (sorted(set(names))[0], len(blob)))
    return blob


def latin_font():
    try:
        return _download(LATIN_URL, LATIN_CACHE, 1000)
    except Exception as exc:
        print("latin font unavailable (%s), EDGE wordmark will use the sans fallback" % exc)
        return b""


# ---------------------------------------------------------------- field gate

def text_of(value):
    return "" if value is None else str(value).strip()


def require(cond, message):
    if not cond:
        raise SystemExit("refusing to draw: " + message)


def check_score(score, side):
    raw = text_of(score)
    require(raw != "", "%s score is empty" % side)
    digits = [DIGIT[c] for c in raw if c in DIGIT]
    require(len(digits) == len(raw.replace(" ", "")), "%s score %r is not a number" % (side, raw))
    value = int("".join(str(d) for d in digits))
    require(0 <= value <= 99, "%s score %r is out of range" % (side, raw))
    return value


def validate(d):
    require(text_of(d.get("comp")) != "", "comp is empty")
    require(text_of(d.get("round")) != "", "round is empty")
    for side in ("home", "away"):
        team = d.get(side) or {}
        require(text_of(team.get("name")) != "", "%s name is empty" % side)
    home_goals = check_score((d.get("home") or {}).get("score"), "home")
    away_goals = check_score((d.get("away") or {}).get("score"), "away")
    scorers = d.get("scorers") or []
    require(len(scorers) > 0, "no scorer given")
    tally = {"home": 0, "away": 0}
    for i, s in enumerate(scorers, 1):
        require(text_of(s.get("name")) != "", "scorer %d has no name" % i)
        require(text_of(s.get("minute")) != "", "scorer %d (%s) has no minute" % (i, s.get("name")))
        team = text_of(s.get("team")).lower()
        require(team in ("home", "away"), "scorer %d (%s) does not say home or away" % (i, s.get("name")))
        minute = text_of(s.get("minute"))
        require(any(c in DIGIT for c in minute), "scorer %d minute %r is not a number" % (i, minute))
        tally[team] += 1
    require(tally["home"] <= home_goals,
            "%d home scorers listed but the home score is %d" % (tally["home"], home_goals))
    require(tally["away"] <= away_goals,
            "%d away scorers listed but the away score is %d" % (tally["away"], away_goals))
    if home_goals == 0 and away_goals == 0:
        require(len(scorers) == 0, "0-0 with scorers listed")
    print("fields ok: %s %d-%d %s, %d scorer(s)"
          % (d["home"]["name"], home_goals, away_goals, d["away"]["name"], len(scorers)))
    return home_goals, away_goals


# ---------------------------------------------------------------- card

CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;height:1350px;color:#fff;background:#0b1220;position:relative;overflow:hidden;
     display:flex;flex-direction:column}
.hdr{height:196px;background:linear-gradient(#0b1220,#101c33);display:flex;flex-direction:column;
     align-items:center;justify-content:center;border-bottom:4px solid #f2b52e}
.lock{font-size:38px;font-weight:900;color:#f2b52e;letter-spacing:14px;line-height:1}
.comp{font-size:30px;font-weight:800;color:#fff;margin-top:12px;line-height:1.2;text-align:center}
.round{font-size:26px;font-weight:800;color:#f2b52e;margin-top:6px;line-height:1.2}
.mid{flex:none;display:flex;flex-direction:column;align-items:center;
     justify-content:center;background:linear-gradient(#12502c,#177a3d);margin:auto 24px;
     border:3px solid #e8eef7;border-radius:18px;padding:64px 30px}
.teams{display:flex;align-items:center;justify-content:space-between;width:100%;gap:14px}
.tn{flex:1;font-size:46px;font-weight:900;text-align:center;line-height:1.15;overflow-wrap:break-word}
.score{font-size:120px;font-weight:900;color:#f2b52e;line-height:1;white-space:nowrap;
       text-shadow:0 6px 18px rgba(0,0,0,.45)}
.dash{color:#e8eef7;font-weight:900;font-size:80px;margin:0 10px}
.sc{width:100%;display:grid;grid-template-columns:1fr 1fr;gap:18px}
.col{display:flex;flex-direction:column;gap:12px}
.col.right{align-items:flex-start;text-align:right}
.col.left{align-items:flex-end;text-align:left}
.div{width:100%;height:4px;background:#f2b52e;opacity:.55;margin:34px 0 6px}
.s{font-size:30px;font-weight:800;line-height:1.2;color:#fff;text-shadow:0 2px 6px #000}
.s .m{color:#ffe6a3;font-weight:900;margin:0 8px}
.ftr{height:72px;background:linear-gradient(#101c33,#0b1220);border-top:4px solid #f2b52e}"""

PROBE = ("<script>document.fonts.ready.then(function(){var c=document.createElement('canvas').getContext('2d');"
         "c.font='40px EDGECard';var w1=c.measureText('\\u0646\\u0627\\u0628\\u0648\\u0644\\u064a').width;"
         "c.font='40px monospace';var w2=c.measureText('\\u0646\\u0627\\u0628\\u0648\\u0644\\u064a').width;"
         "document.title=JSON.stringify({edgCardLoaded:document.fonts.check('26px EDGECard'),"
         "differs:w1!==w2});});</script>")


def scorer_line(s):
    # The minute and its prime are one left-to-right unit: with Western digits the
    # prime is bidi-neutral, so left to itself it lands on the wrong side of the
    # number in an RTL line (seen on the 25 Dec test render).
    return ('<div class="s">%s<span class="m" dir="ltr" style="unicode-bidi:isolate">%s\u2032</span></div>'
            % (html.escape(text_of(s.get("name"))), html.escape(text_of(s.get("minute")))))


def build_page(d, home_goals, away_goals, faces):
    home = d["home"]
    away = d["away"]
    home_scorers = [s for s in d["scorers"] if text_of(s.get("team")).lower() == "home"]
    away_scorers = [s for s in d["scorers"] if text_of(s.get("team")).lower() == "away"]
    # home reads on the right in an RTL page, so home scorers sit in the right column
    cols = ('<div class="sc"><div class="col right">%s</div><div class="col left">%s</div></div>'
            % ("".join(scorer_line(s) for s in home_scorers),
               "".join(scorer_line(s) for s in away_scorers)))
    body = ('<div class="hdr"><div class="lock">EDGE</div>'
            '<div class="comp">%s</div><div class="round">%s</div></div>'
            '<div class="mid"><div class="teams">'
            '<div class="tn">%s</div>'
            '<div class="score">%s<span class="dash">-</span>%s</div>'
            '<div class="tn">%s</div></div><div class="div"></div>%s</div>'
            '<div class="ftr"></div>'
            % (html.escape(d["comp"]), html.escape(d["round"]),
               html.escape(home["name"]), html.escape(d["home"]["score"]),
               html.escape(d["away"]["score"]), html.escape(away["name"]),
               cols))
    return ('<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            '<style>%s</style><style>%s</style></head><body>%s%s</body></html>'
            % (CSS, faces, body, PROBE))


# ---------------------------------------------------------------- pixel gate

def _png_pixels(path):
    blob = open(path, "rb").read()
    if blob[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("render gate: %s is not a PNG" % path)
    pos, idat, width, height, depth, ctype = 8, b"", 0, 0, 0, 0
    while pos < len(blob):
        ln = struct.unpack(">I", blob[pos:pos + 4])[0]
        tag = blob[pos + 4:pos + 8]
        data = blob[pos + 8:pos + 8 + ln]
        if tag == b"IHDR":
            width, height, depth, ctype = struct.unpack(">IIBB", data[:10])
        elif tag == b"IDAT":
            idat += data
        elif tag == b"IEND":
            break
        pos += 12 + ln
    if depth != 8 or ctype not in (2, 6):
        raise SystemExit("render gate: unsupported PNG (depth %s, colour type %s)" % (depth, ctype))
    bpp = 3 if ctype == 2 else 4
    raw = zlib.decompress(idat)
    stride = width * bpp
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(height):
        ft = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        if ft == 1:
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 0xFF
        elif ft == 2:
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 0xFF
        elif ft == 3:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                line[x] = (line[x] + ((a + prev[x]) >> 1)) & 0xFF
        elif ft == 4:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                b = prev[x]
                c = prev[x - bpp] if x >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[x] = (line[x] + pr) & 0xFF
        rows.append(bytes(line))
        prev = line
    return width, height, bpp, rows


def gate(path):
    width, height, bpp, rows = _png_pixels(path)
    if (width, height) != (1080, 1350):
        raise SystemExit("render gate: %dx%d, expected 1080x1350" % (width, height))
    colours = set()
    gold = 0
    band_gold = 0
    for y in range(196, 1250, 2):
        line = rows[y]
        for x in range(0, width, 2):
            o = x * bpp
            r, g, b = line[o], line[o + 1], line[o + 2]
            colours.add((r >> 3, g >> 3, b >> 3))
            is_gold = r > 200 and 140 < g < 210 and b < 110
            if is_gold:
                gold += 1
                if 420 <= y <= 800:
                    band_gold += 1
    if len(colours) < 80:
        raise SystemExit("render gate: only %d colour buckets, the card is blank" % len(colours))
    if band_gold < 300:
        raise SystemExit("render gate: only %d gold pixels in the score band, the score is not on it"
                         % band_gold)
    print("render gate: %dx%d, %d colour buckets, %d gold pixels in the score band, %d overall"
          % (width, height, len(colours), band_gold, gold))


def main():
    if len(sys.argv) < 3:
        raise SystemExit("usage: python3 scripts/score_card.py score.json out.png")
    src, out = sys.argv[1], os.path.abspath(sys.argv[2])
    raw = json.load(open(src, encoding="utf-8"))
    home_goals, away_goals = validate(raw)
    d = western_digits(raw)
    d["home"]["score"] = str(home_goals)
    d["away"]["score"] = str(away_goals)

    ar = base64.b64encode(noto_naskh()).decode()
    la = base64.b64encode(latin_font()).decode()
    faces = ("@font-face{font-family:'EDGECard';src:url(data:font/ttf;base64,%s) format('truetype');"
             "font-weight:400 900;font-style:normal;}" % ar)
    if la:
        faces += ("@font-face{font-family:'EDGELatin';src:url(data:font/woff2;base64,%s) format('woff2');"
                  "font-weight:400 900;font-style:normal;}" % la)
    faces += ("\n.comp,.round,.tn,.s,.ftr{font-family:'EDGECard',sans-serif !important;}"
              "\n.lock,.score{font-family:'EDGELatin','EDGECard',sans-serif !important;}")

    page = build_page(d, home_goals, away_goals, faces)
    page = page.replace(" ", "\t")
    assert " " not in page, "space left in the page; the post-processing step would corrupt it"
    html_path = out + ".html"
    open(html_path, "w", encoding="utf-8").write(page)

    chrome = "google-chrome" if subprocess.call(["which", "google-chrome"],
                                                stdout=subprocess.DEVNULL) == 0 else "chromium"
    subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--allow-file-access-from-files", "--window-size=1080,1350",
                    "--virtual-time-budget=8000", "--screenshot=" + out,
                    "file://" + html_path], capture_output=True)
    dom = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu",
                          "--virtual-time-budget=8000", "--dump-dom", "file://" + html_path],
                         capture_output=True, text=True).stdout
    probe = re.search(r"<title>(.*?)</title>", dom, re.S)
    print("FONT PROBE:", probe.group(1) if probe else "none")
    if not os.path.exists(out) or os.path.getsize(out) < 20000:
        raise SystemExit("render gate: %s missing or too small to be a card" % out)
    gate(out)
    print("wrote", out)


if __name__ == "__main__":
    main()
