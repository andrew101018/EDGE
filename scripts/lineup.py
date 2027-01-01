# usage: python3 scripts/lineup.py match.json out.png   (EDGE lineup card, 1080x1350, no credits)
# Shirt numbers come from the official team sheet only: pass a player as {"name": "...", "n": 10}
# (or a plain string when the sheet gives no number).
#
# Card language (Andrew's reference, Main 15 Dec 21:22):
#   navy header with the EDGE lockup and a short gold rule under it;
#   formation and team name in gold above each pitch;
#   two green pitch panels side by side, or one full-width pitch for a single confirmed eleven;
#   a marker per player holding a photo, else the club crest, else the shirt number;
#   player name under every marker, with the shirt number under the name when the marker is a photo
#   or a crest;
#   footer bar carrying the competition and the kick-off time.
#
# Image policy (Main 15 Dec 21:53): club-issued press/handout photos first, CC0 or public-domain
# second, nothing that demands attribution, and no credit or source line anywhere on the card.
# Where no usable photo exists the crest stands alone - never a blank and never a made-up face.
# Both are optional fields: "img" on a player, "crest" on a team.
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
IMG_CACHE = os.environ.get("EDGE_IMG_CACHE", "/tmp/edge-card-images")

WESTERN = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")
DIGIT = {c: i for i, c in enumerate("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")}
DIGIT.update({c: i for i, c in enumerate("0123456789")})


def western_digits(value):
    """Every digit a reader sees is Arabic-Indic: comp, kickoff and formation alike."""
    if isinstance(value, str):
        return value.translate(WESTERN)
    if isinstance(value, list):
        return [western_digits(v) for v in value]
    if isinstance(value, dict):
        # image addresses keep their own digits: only what a reader sees is converted
        return {k: (v if k in ("img", "crest") else western_digits(v)) for k, v in value.items()}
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
    except Exception as exc:                                   # the wordmark can fall back
        print("latin font unavailable (%s), EDGE wordmark will use the sans fallback" % exc)
        return b""


def image_data_uri(url):
    """Inline a crest or a player photo. A miss is a soft miss: the slot simply stays empty."""
    if not url:
        return ""
    os.makedirs(IMG_CACHE, exist_ok=True)
    key = re.sub(r"[^A-Za-z0-9]+", "_", url)[-120:]
    path = os.path.join(IMG_CACHE, key)
    try:
        blob = _download(url, path, 200)
    except Exception as exc:
        print("image unavailable (%s): %s" % (exc, url))
        return ""
    head = blob[:12]
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        mime = "image/png"
    elif head[:3] == b"\xff\xd8\xff":
        mime = "image/jpeg"
    elif head[:4] == b"RIFF" and blob[8:12] == b"WEBP":
        mime = "image/webp"
    elif head[:6] in (b"GIF87a", b"GIF89a"):
        mime = "image/gif"
    else:
        print("image is not a png/jpeg/webp/gif, skipped: %s" % url)
        return ""
    return "data:%s;base64,%s" % (mime, base64.b64encode(blob).decode())


def order_rows(team):
    """Rows arrive in either order. Return (keeper, attack-first rows) after checking them."""
    name = team.get("name", "?")
    formation = team["formation"]
    digits = [DIGIT[c] for c in formation if c in DIGIT]
    if len(digits) != len(set(digits)) and len(digits) < 3:
        raise SystemExit("cannot read a formation from %r for %s" % (formation, name))
    rows = team["rows"]
    # The keeper is a one-player row at one END of the sheet, not any one-player row: a formation
    # that ends in a lone striker (4-2-3-1, 3-4-2-1) also produces a one-player outfield row, and
    # counting by length alone refused those sheets.
    keeper = None
    attack = None
    for k, rest in ([(rows[0], rows[1:])] if len(rows) > 1 and len(rows[0]) == 1 else []) + \
                   ([(rows[-1], rows[:-1])] if len(rows) > 1 and len(rows[-1]) == 1 else []):
        counts = [len(r) for r in rest]
        if counts == digits:
            keeper, attack = k, list(reversed(rest))
            break
        if counts == list(reversed(digits)):
            keeper, attack = k, rest
            break
    if keeper is None:
        singles = [r for r in rows if len(r) == 1]
        rest = [r for r in rows if len(r) != 1]
        counts = [len(r) for r in rest]
        if len(singles) == 1 and counts == digits:
            keeper, attack = singles[0], list(reversed(rest))
        elif len(singles) == 1 and counts == list(reversed(digits)):
            keeper, attack = singles[0], rest
        else:
            raise SystemExit("%s: cannot place the keeper; rows %s against formation %s"
                             % (name, [len(r) for r in rows], digits))
    if sum(len(r) for r in attack) != 10:
        raise SystemExit("%s: %d outfield players, expected 10" % (name, sum(len(r) for r in attack)))
    first = keeper[0]
    shown = first.get("name", "?") if isinstance(first, dict) else first
    print("%s: rows %s -> attack-first %s, keeper %s" % (
        name, [len(r) for r in rows], [len(r) for r in attack], shown))
    return keeper, attack


_AR2EN = {ord(a): ord(b) for a, b in zip("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")}


def form_label(f):
    """A formation must read left-to-right: ASCII digits inside a bidi isolate."""
    return "\u2066%s\u2069" % html.escape(str(f).translate(_AR2EN))


def marker(p, crest):
    """One player: a photo, else the club crest, else the shirt number; name, then number."""
    if isinstance(p, dict):
        nm, num = p.get("name", ""), p.get("n")
        photo = image_data_uri(p.get("img"))
    else:
        nm, num = p, None
        photo = ""
    art = photo or image_data_uri(crest)
    num_txt = "" if num in (None, "") else html.escape(str(num))
    under = '<span class="nm">%s</span>' % html.escape(nm)
    if art:
        cls = "mk art" if photo else "mk art badge"
        if num_txt:
            under += '<b class="no">%s</b>' % num_txt
        return '<div class="p"><div class="%s"><img src="%s" alt=""></div>%s</div>' % (cls, art, under)
    inside = ('<b class="no">%s</b>' % num_txt) if num_txt else ""
    return '<div class="p"><div class="mk">%s</div>%s</div>' % (inside, under)


def block(rows, team, side):
    crest = team.get("crest")
    body = "".join('<div class="r" style="--n:%d">%s</div>'
                   % (len(r), "".join(marker(p, crest) for p in r)) for r in rows)
    return ('<div class="panel %s"><div class="ptitle"><span class="tname">%s</span>'
            '<small class="form" dir="ltr">%s</small></div><div class="rows">%s</div></div>'
            % (side, html.escape(team["name"]), form_label(team["formation"]), body))


def flat_players(t):
    """Every player on one flat list, for the fallback card: no rows, no shape needed."""
    ps = t.get("players")
    if not ps:
        ps = [p for row in t.get("rows", []) for p in row]
    out = []
    for p in ps:
        if isinstance(p, dict):
            nm, num = p.get("name", ""), p.get("n")
        else:
            nm, num = p, None
        badge = "" if num in (None, "") else '<b class="no">%s</b>' % html.escape(str(num))
        out.append("<li>%s<span>%s</span></li>" % (badge, html.escape(nm)))
    return "".join(out)


def plain_body(d):
    def col(t):
        return ('<div class="pc"><div class="pt">%s</div><ul>%s</ul></div>'
                % (html.escape(t.get("name", "?")), flat_players(t)))
    return '<div class="plain">%s%s</div>' % (col(d["home"]), col(d["away"]))


BASE_CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;height:1350px;color:#fff;background:#0b1220;position:relative;overflow:hidden}
.hdr{position:absolute;top:0;left:0;right:0;height:196px;background:linear-gradient(#0b1220,#101c33);display:flex;align-items:center;justify-content:space-between;padding:0 40px}
.hside{width:96px;display:flex;align-items:center;justify-content:center}
.hcrest{width:86px;height:86px;object-fit:contain}
.hmid{flex:1;text-align:center}
.lock{font-size:34px;font-weight:900;color:#f2b52e;letter-spacing:12px;line-height:1}
.fix{font-size:31px;font-weight:900;color:#fff;margin-top:5px;line-height:1.15}
.hcomp{font-size:22px;font-weight:800;color:#f2b52e;margin-top:4px;line-height:1.2}
.rule{width:170px;height:4px;background:#f2b52e;margin:8px auto 0}
.main{position:absolute;left:24px;right:24px;top:212px;bottom:108px;display:grid;gap:18px;grid-template-columns:1fr 1fr}
.main.solo{grid-template-columns:1fr}
.panel{background:linear-gradient(#12502c,#177a3d);border:3px solid #e8eef7;border-radius:16px;display:flex;flex-direction:column;padding:10px 8px 12px;overflow:hidden}
.ptitle{display:flex;align-items:baseline;justify-content:center;gap:10px;padding:2px 0 8px;color:#f2b52e;font-weight:900;font-size:26px}
.ptitle .form{font-size:24px;color:#ffe6a3;font-weight:800}
.rows{flex:1;display:flex;flex-direction:column;justify-content:space-around}
.r{display:grid;grid-template-columns:repeat(var(--n,1),1fr);width:100%;justify-items:center}
.p{display:flex;flex-direction:column;align-items:center;min-width:0}
.mk{width:88px;height:88px;border-radius:50%;background:#fff;border:4px solid #f2b52e;display:flex;align-items:center;justify-content:center;overflow:hidden;flex:0 0 auto}
.mk.art{border-color:#e8eef7;background:#0b1220}
.mk img{width:100%;height:100%;object-fit:cover;display:block}
.mk.badge{background:#fff;border-color:#e8eef7;padding:9px}
.mk.badge img{object-fit:contain}
.mk .no{font-size:40px;font-weight:900;color:#0b1220;line-height:1}
.p .nm{font-size:22px;font-weight:800;text-align:center;margin-top:5px;text-shadow:0 2px 5px #000;line-height:1.12;max-width:100%;overflow-wrap:break-word}
.p .no{font-size:20px;font-weight:900;color:#ffe6a3;margin-top:1px;line-height:1.1}
.ftr{position:absolute;bottom:0;left:0;right:0;height:92px;background:linear-gradient(#101c33,#0b1220);display:flex;align-items:center;justify-content:center;padding:0 34px;border-top:3px solid #f2b52e}
.ftr .ko{font-size:30px;font-weight:900;color:#f2b52e}
.plain{position:absolute;left:24px;right:24px;top:212px;bottom:108px;display:grid;grid-template-columns:1fr 1fr;gap:22px;background:linear-gradient(#12502c,#177a3d);border:3px solid #e8eef7;border-radius:16px;padding:14px 22px}
.pc{display:flex;flex-direction:column;min-width:0}
.pt{font-size:32px;font-weight:900;color:#f2b52e;text-align:center;padding-bottom:8px;border-bottom:3px solid #e8eef7;margin-bottom:8px}
.pc ul{list-style:none;display:flex;flex-direction:column;justify-content:space-around;flex:1}
.pc li{display:flex;align-items:center;gap:10px;font-size:26px;font-weight:800;line-height:1.15;padding:2px 0}
.pc li .no{width:44px;height:44px;border-radius:50%;background:#fff;border:3px solid #f2b52e;display:flex;align-items:center;justify-content:center;font-size:20px;font-weight:900;color:#0b1220;flex:0 0 auto}"""

PROBE = ("<script>document.fonts.ready.then(function(){var c=document.createElement('canvas').getContext('2d');"
         "c.font='40px EDGECard';var w1=c.measureText('\\u0646\\u0627\\u0628\\u0648\\u0644\\u064a').width;"
         "c.font='40px monospace';var w2=c.measureText('\\u0646\\u0627\\u0628\\u0648\\u0644\\u064a').width;"
         "document.title=JSON.stringify({edgCardLoaded:document.fonts.check('26px EDGECard'),"
         "widthEdgCard:w1,widthFallback:w2,differs:w1!==w2});});</script>")


# ---------------------------------------------------------------- pixel gate

def _png_pixels(path):
    """Decode an 8-bit non-interlaced PNG to (width, height, bytes-per-pixel, rows). No PIL."""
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


def gate(path, expect_rows):
    """Refuse to hand back a card that is empty, blank or collapsed into one column."""
    width, height, bpp, rows = _png_pixels(path)
    if (width, height) != (1080, 1350):
        raise SystemExit("render gate: %dx%d, expected 1080x1350" % (width, height))
    colours = set()
    bright_cols = set()
    bright = 0
    total = 0
    for y in range(212, 1230, 4):
        line = rows[y]
        for x in range(0, width, 4):
            o = x * bpp
            r, g, b = line[o], line[o + 1], line[o + 2]
            colours.add((r >> 3, g >> 3, b >> 3))
            total += 1
            if r > 225 and g > 225 and b > 225:
                bright += 1
                bright_cols.add(x // 90)
    if len(colours) < 300:
        raise SystemExit("render gate: only %d colour buckets, the card is blank" % len(colours))
    share = bright / float(total)
    if share < 0.004:
        raise SystemExit("render gate: %.4f of the pitch is marker white, nothing was drawn" % share)
    if len(bright_cols) < 5:
        raise SystemExit("render gate: markers occupy %d of 12 width bands, the layout collapsed"
                         % len(bright_cols))
    print("render gate: %dx%d, %d colour buckets, marker white %.3f, %d/12 width bands"
          % (width, height, len(colours), share, len(bright_cols)))
    if expect_rows and len(bright_cols) < expect_rows:
        print("render gate note: %d width bands for %d expected rows" % (len(bright_cols), expect_rows))


def check_shape(team, rows):
    """The label is the first thing a reader checks: count the rows and refuse a mismatch.

    rows are the rows as they will be drawn, top to bottom, keeper row first. The formation string
    describes the outfield rows in that same order, so the counts below the keeper must equal the
    digits exactly. Anything else is a label that lies about the picture.
    """
    digits = [DIGIT[c] for c in str(team.get("formation", "")) if c in DIGIT]
    drawn = [len(r) for r in rows]
    outfield = drawn[1:] if drawn and drawn[0] == 1 else drawn
    name = team.get("name", "?")
    if outfield != digits:
        raise SystemExit("%s: formation %s says %s but the rows are %s - refusing to draw a card "
                         "whose label does not match its shape"
                         % (name, team.get("formation"), digits, outfield))
    print("%s: shape check ok - label %s, rows under the keeper %s"
          % (name, team.get("formation"), outfield))



def _stills_index():
    """The index the film already uses: subject, file, licence, author, release_asset."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "assets", "stills", "index.json")
    try:
        with open(path, encoding="utf-8") as f:
            return (json.load(f).get("images") or [])
    except (OSError, ValueError):
        return []


def licence_report(d, strict=True):
    """The licence of every image the card will draw. On by default: an opt-in gate is not a gate.

    The card drew any URL it was given with no licence question at all: the rule lived in a comment at
    the top of this file and in render._guard_credit, and nowhere in the path a card takes. A player may
    name a `still` from assets/stills/index.json - the licence and the author are read from the index,
    so nobody types a licence into a payload - or carry `img` with its own `licence`/`credit`.

    The guard protects the picture that is drawn, not the card: a lineup of names and a formation with
    no player photos passes with or without the flag. A licence that demands attribution (CC BY,
    share-alike) is not usable on a card at all, because the card writes nothing on a photograph.

    `--allow-unlicensed` is the one way past it, and it says so in the log.
    """
    index = _stills_index()
    by_path = {e.get("file_path"): e for e in index}
    by_asset = {e.get("release_asset"): e for e in index}
    missing, blocked, ok = [], [], []
    for team_key in ("home", "away"):
        team = d.get(team_key) or {}
        for row in team.get("rows") or []:
            for p in row or []:
                if not isinstance(p, dict):
                    continue
                name = p.get("name", "?")
                if p.get("still"):
                    entry = by_path.get(p["still"]) or by_asset.get(p["still"]) or {}
                    lic = (entry.get("licence") or p.get("licence") or "").strip()
                    credit = entry.get("author") or p.get("credit") or ""
                    where = "still %s" % p["still"]
                elif p.get("img"):
                    lic = (p.get("licence") or "").strip()
                    credit = p.get("credit") or ""
                    where = p["img"]
                else:
                    continue      # no image on this player: the guard has nothing to guard
                if not lic:
                    missing.append((name, where))
                elif "CC BY" in lic.upper() or "CC-BY" in lic.upper() or "-SA" in lic.upper() \
                        or " SA " in lic.upper():
                    blocked.append((name, where, lic))
                else:
                    ok.append((name, lic, credit))
    for name, lic, credit in ok:
        print("licence: %s -> %s%s" % (name, lic, (" (credit: %s)" % credit) if credit else ""))
    for name, where in missing:
        print("licence: %s -> NO LICENCE RECORDED (%s)" % (name, where))
    for name, where, lic in blocked:
        print("licence: %s -> %s is not usable on a lineup card (%s)" % (name, lic, where))
    if (missing or blocked) and strict:
        raise SystemExit("licence: %d image(s) cannot go on this card (%s) - refusing to draw it. "
                         "Name a still from assets/stills/index.json, or pass --allow-unlicensed to "
                         "ship it anyway and say so in the log."
                         % (len(missing) + len(blocked),
                            ", ".join(n for n, _ in missing) + ("; " if missing and blocked else "")
                            + ", ".join(n for n, _, _ in blocked)))
    return ok, missing, blocked


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    src, out = args[0], os.path.abspath(args[1])
    d = western_digits(json.load(open(src, encoding="utf-8")))
    ok, missing, blocked = licence_report(d, strict="--allow-unlicensed" not in sys.argv)
    if (missing or blocked) and "--allow-unlicensed" in sys.argv:
        print("LICENCE OVERRIDDEN: %d image(s) without a usable licence went on this card because "
              "--allow-unlicensed was passed (%s)" % (len(missing) + len(blocked),
                                                      ", ".join(n for n, *_ in missing + blocked)))

    sides = [t for t in (d["home"], d["away"]) if t.get("formation") and t.get("rows")]
    solo = len(sides) == 1
    plain = not sides
    ordered = []
    if not plain:
        try:
            for t in sides:
                k, a = order_rows(t)
                ordered.append((t, k, a))
        except SystemExit:
            print("FALLBACK: rows do not match the formation, using the flat two-column card")
            plain = True
    # Each keeper stands on the goal he defends: home keeper first row of his block,
    # away keeper last row of his. Forwards meet in the middle.
    if not plain and solo:
        team, keeper, attack = ordered[0]
        solo_rows = [keeper] + list(reversed(attack))
        assert len(solo_rows[0]) == 1, "single-team card: keeper is not alone at his own end"
        assert sum(len(r) for r in solo_rows) == 11, "single-team card: %d players" % sum(len(r) for r in solo_rows)
        assert len(solo_rows) >= 4, "single-team card collapsed to %d rows" % len(solo_rows)
    elif not plain:
        home_keeper, home_attack = ordered[0][1], ordered[0][2]
        away_keeper, away_attack = ordered[1][1], ordered[1][2]
        # Both panels are drawn the same way round: keeper at the top of his own pitch, then the
        # formation order downward. A label at the top of a panel must describe the rows under it.
        home_rows = [home_keeper] + list(reversed(home_attack))
        away_rows = [away_keeper] + list(reversed(away_attack))
        assert len(home_rows[0]) == 1 and home_rows[0] == home_keeper, "home keeper is not alone at his own end"
        assert len(away_rows[0]) == 1 and away_rows[0] == away_keeper, "away keeper is not alone at his own end"
        assert sum(len(r) for r in home_rows) == 11 and sum(len(r) for r in away_rows) == 11

    if not plain:
        if solo:
            check_shape(ordered[0][0], solo_rows)
        else:
            check_shape(d["home"], home_rows)
            check_shape(d["away"], away_rows)

    ar = base64.b64encode(noto_naskh()).decode()
    la = base64.b64encode(latin_font()).decode()
    faces = ("@font-face{font-family:'EDGECard';src:url(data:font/ttf;base64,%s) format('truetype');"
             "font-weight:400 900;font-style:normal;}" % ar)
    if la:
        faces += ("@font-face{font-family:'EDGELatin';src:url(data:font/woff2;base64,%s) format('woff2');"
                  "font-weight:400 900;font-style:normal;}" % la)
    over = (faces +
            ".comp,.ko,.tname,.form,.nm,.pt,.pc li{font-family:'EDGECard',sans-serif !important;}"
            ".lock,.mk .no,.p .no,.pc li .no{font-family:'EDGELatin','EDGECard',sans-serif !important;}")

    away_name = d["away"].get("name", "")
    vs = ("%s \u00d7 %s" % (html.escape(d["home"]["name"]), html.escape(away_name))
          if str(away_name).strip() else html.escape(d["home"]["name"]))
    print("match:", vs)

    # Header: crests in the band, EDGE lockup, gold rule. A crest that cannot be fetched simply
    # leaves its slot empty; nothing is drawn in its place. In RTL the first flex cell lands on
    # the right, so home goes first and reads on the right.
    home_crest = image_data_uri(d["home"].get("crest"))
    away_crest = image_data_uri(d["away"].get("crest")) if not solo else ""
    first_crest = home_crest or away_crest
    second_crest = "" if solo else away_crest
    head = ('<div class="hdr"><div class="hside">%s</div>'
            '<div class="hmid"><div class="lock">EDGE</div><div class="fix">%s</div>'
            '<div class="hcomp">%s</div><div class="rule"></div></div>'
            '<div class="hside">%s</div></div>'
            % (('<img class="hcrest" src="%s" alt="">' % first_crest) if first_crest else "",
               vs, html.escape(d["comp"]),
               ('<img class="hcrest" src="%s" alt="">' % second_crest) if second_crest else ""))
    # the competition sits in the header once; the footer carries the kick-off alone
    foot = '<div class="ftr"><div class="ko">%s</div></div>' % html.escape(d["ko"])

    if plain:
        body = head + plain_body(d) + foot
        print("PLAIN LAYOUT: two columns, no rows and no numbers")
        expect = 0
    elif solo:
        body = head + '<div class="main solo">%s</div>' % block(solo_rows, ordered[0][0], "top") + foot
        print("SOLO PITCH LAYOUT: one confirmed eleven, %d rows, %d players"
              % (len(solo_rows), sum(len(r) for r in solo_rows)))
        expect = max(len(r) for r in solo_rows)
    else:
        body = (head + '<div class="main">%s%s</div>'
                % (block(home_rows, d["home"], "top"), block(away_rows, d["away"], "bot")) + foot)
        print("PITCH LAYOUT: two elevens, %d + %d players"
              % (sum(len(r) for r in home_rows), sum(len(r) for r in away_rows)))
        expect = max(max(len(r) for r in home_rows), max(len(r) for r in away_rows))
    page = ('<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            '<style>%s</style><style>%s</style></head><body>%s%s</body></html>'
            % (BASE_CSS, over, body, PROBE))

    # The card pipeline post-processes this file with a blind replace of every space, which
    # would shred the document. Tabs are identical to the renderer, so there is nothing to hit.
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
    gate(out, expect)
    print("wrote", out)


if __name__ == "__main__":
    main()
