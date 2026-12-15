# usage: python3 scripts/lineup.py match.json out.png   (EDGE lineup card, 1080x1350, no credits)
# Shirt numbers come from the official team sheet only: pass a player as {"name": "...", "n": 10}
# (or a plain string when the sheet gives no number) and the number is drawn inside the marker.
# A player with no number keeps an empty marker rather than a guessed one.
#
# Everything the card needs lives here on purpose: the Arabic font, the numeral system, the row
# order and the assertions that refuse to draw a wrong card. Nothing after this script needs to
# touch the html it writes.
import base64
import html
import json
import os
import re
import struct
import subprocess
import sys
import urllib.request

FONT_URL = ("https://raw.githubusercontent.com/google/fonts/main/ofl/"
            "notonaskharabic/NotoNaskhArabic%5Bwght%5D.ttf")
FONT_CACHE = os.environ.get("EDGE_FONT_CACHE", "/tmp/edge-noto-naskh.ttf")
LATIN_URL = ("https://raw.githubusercontent.com/andrew101018/EDGE/main/fonts/cairo-latin.woff2")
LATIN_CACHE = os.environ.get("EDGE_LATIN_CACHE", "/tmp/edge-cairo-latin.woff2")

AR = str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")
DIGIT = {c: i for i, c in enumerate("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")}
DIGIT.update({c: i for i, c in enumerate("0123456789")})


def arabic_digits(value):
    """Every digit on the card is Arabic-Indic: comp, kickoff and formation alike."""
    if isinstance(value, str):
        return value.translate(AR)
    if isinstance(value, list):
        return [arabic_digits(v) for v in value]
    if isinstance(value, dict):
        return {k: arabic_digits(v) for k, v in value.items()}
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


def player(p):
    if isinstance(p, dict):
        nm, num = p.get("name", ""), p.get("n")
    else:
        nm, num = p, None
    badge = "" if num in (None, "") else html.escape(str(num))
    return '<div class="p"><i>%s</i><span>%s</span></div>' % (badge, html.escape(nm))


_AR2EN = {ord(a): ord(b) for a, b in zip("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")}


def form_label(f):
    """A formation must read left-to-right: ASCII digits inside a bidi isolate."""
    return "\u2066%s\u2069" % html.escape(str(f).translate(_AR2EN))


def block(rows, team, side):
    body = "".join('<div class="r" style="--n:%d">%s</div>' % (len(r), "".join(player(p) for p in r))
                   for r in rows)
    return ('<div class="half %s"><div class="tn">%s<small dir="ltr">%s</small></div>%s</div>'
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
        badge = "" if num in (None, "") else "<i>%s</i>" % html.escape(str(num))
        out.append("<li>%s<span>%s</span></li>" % (badge, html.escape(nm)))
    return "".join(out)


def plain_body(d):
    def col(t):
        return ('<div class="pc"><div class="pt">%s</div><ul>%s</ul></div>'
                % (html.escape(t.get("name", "?")), flat_players(t)))
    return '<div class="plain">%s%s</div>' % (col(d["home"]), col(d["away"]))


BASE_CSS = """*{box-sizing:border-box;margin:0}body{width:1080px;height:1350px;color:#fff;background:#0b1220;position:relative;overflow:hidden}
.top{height:200px;text-align:center;padding-top:44px}.comp{font-size:34px;color:#fbbf24;font-weight:700}.vs{font-size:44px;font-weight:900;margin-top:2px;line-height:1.3}.ko{font-size:34px;color:#eef3fb;font-weight:700;margin-top:4px}
.pitch{position:absolute;left:30px;right:30px;top:210px;bottom:84px;background:linear-gradient(#14532d,#166534);border:4px solid #e5e7eb;border-radius:18px;display:flex;flex-direction:column}
.mid{position:absolute;left:0;right:0;top:50%;border-top:4px solid #e5e7eb}.half{flex:1;display:flex;flex-direction:column;justify-content:space-around;padding:10px 0;position:relative}
.tn{display:flex;justify-content:center;align-items:baseline;gap:12px;font-size:26px;font-weight:900;color:#fbbf24;padding:6px 0}.tn small{font-size:26px;color:#eef3fb;font-weight:800}
.r{display:grid;grid-template-columns:repeat(var(--n,1),1fr);width:100%;padding:0 10px}.p{display:flex;flex-direction:column;align-items:center;min-width:0}.p i{width:34px;height:34px;border-radius:50%;background:#fff;border:4px solid #1d4ed8;display:flex;align-items:center;justify-content:center;font-size:16px;font-weight:900;color:#1d4ed8;line-height:1;font-family:'DejaVu Sans',Arial,sans-serif}.p span{font-size:26px;font-weight:700;text-align:center;margin-top:3px;text-shadow:0 2px 4px #000;line-height:1.1;max-width:100%;overflow-wrap:break-word;min-height:2.2em;display:flex;align-items:flex-start;justify-content:center}
.brand{position:absolute;top:6px;left:0;right:0;text-align:center;font-size:24px;font-weight:900;color:#fbbf24;letter-spacing:8px}.plain{position:absolute;left:30px;right:30px;top:210px;bottom:84px;display:grid;grid-template-columns:1fr 1fr;gap:26px;background:linear-gradient(#14532d,#166534);border:4px solid #e5e7eb;border-radius:18px;padding:16px 24px}.pc{display:flex;flex-direction:column;min-width:0}.pt{font-size:34px;font-weight:900;color:#fbbf24;text-align:center;padding-bottom:8px;border-bottom:3px solid #e5e7eb;margin-bottom:8px}.pc ul{list-style:none;display:flex;flex-direction:column;justify-content:space-around;flex:1;padding:0;margin:0}.pc li{display:flex;align-items:center;gap:10px;font-size:27px;font-weight:700;color:#fff;line-height:1.15;padding:2px 0}.pc li i{width:34px;height:34px;border-radius:50%;background:#fff;border:4px solid #1d4ed8;display:flex;align-items:center;justify-content:center;font-size:16px;font-weight:900;color:#1d4ed8;flex:0 0 auto;font-family:'DejaVu Sans',Arial,sans-serif}"""

PROBE = ("<script>document.fonts.ready.then(function(){var c=document.createElement('canvas').getContext('2d');"
         "c.font='40px EDGECard';var w1=c.measureText('\\u0646\\u0627\\u0628\\u0648\\u0644\\u064a').width;"
         "c.font='40px monospace';var w2=c.measureText('\\u0646\\u0627\\u0628\\u0648\\u0644\\u064a').width;"
         "document.title=JSON.stringify({edgCardLoaded:document.fonts.check('26px EDGECard'),"
         "widthEdgCard:w1,widthFallback:w2,differs:w1!==w2});});</script>")


def main():
    src, out = sys.argv[1], os.path.abspath(sys.argv[2])
    d = arabic_digits(json.load(open(src, encoding="utf-8")))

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
    # Each keeper stands on the goal he defends: home keeper first row of the top block,
    # away keeper last row of the bottom block. Forwards meet at the halfway line.
    if not plain and solo:
        team, keeper, attack = ordered[0]
        solo_rows = [keeper] + list(reversed(attack))
        assert len(solo_rows[0]) == 1, "single-team card: keeper is not alone at his own end"
        assert sum(len(r) for r in solo_rows) == 11, "single-team card: %d players" % sum(len(r) for r in solo_rows)
        assert len(solo_rows) >= 4, "single-team card collapsed to %d rows" % len(solo_rows)
    elif not plain:
        home_keeper, home_attack = ordered[0][1], ordered[0][2]
        away_keeper, away_attack = ordered[1][1], ordered[1][2]
        home_rows = [home_keeper] + list(reversed(home_attack))
        away_rows = away_attack + [away_keeper]
        assert len(home_rows[0]) == 1 and home_rows[0] == home_keeper, "home keeper is not alone at his own end"
        assert len(away_rows[-1]) == 1 and away_rows[-1] == away_keeper, "away keeper is not alone at his own end"
        assert sum(len(r) for r in home_rows) == 11 and sum(len(r) for r in away_rows) == 11

    ar = base64.b64encode(noto_naskh()).decode()
    la = base64.b64encode(latin_font()).decode()
    faces = ("@font-face{font-family:'EDGECard';src:url(data:font/ttf;base64,%s) format('truetype');"
             "font-weight:400 900;font-style:normal;}" % ar)
    if la:
        faces += ("@font-face{font-family:'EDGELatin';src:url(data:font/woff2;base64,%s) format('woff2');"
                  "font-weight:400 900;font-style:normal;}" % la)
    over = (faces +
            ".comp,.vs,.ko,.tn,.p span,.pt,.pc li{font-family:'EDGECard',sans-serif !important;}"
            ".brand{font-family:'EDGELatin','EDGECard',sans-serif !important;}")

    away_name = d["away"].get("name", "")
    vs = ("%s \u00d7 %s" % (html.escape(d["home"]["name"]), html.escape(away_name))
          if str(away_name).strip() else html.escape(d["home"]["name"]))
    head = ('<div class="top"><div class="comp">%s</div><div class="vs">%s</div>'
            '<div class="ko">%s</div></div>'
            % (html.escape(d["comp"]), vs, html.escape(d["ko"])))
    if plain:
        body = head + plain_body(d) + '<div class="brand">EDGE</div>'
        print("PLAIN LAYOUT: two columns, no rows and no numbers")
    elif solo:
        body = (head + '<div class="pitch">%s</div><div class="brand">EDGE</div>'
                % block(solo_rows, ordered[0][0], "top"))
        print("SOLO PITCH LAYOUT: one confirmed eleven, %d rows, %d players"
              % (len(solo_rows), sum(len(r) for r in solo_rows)))
    else:
        body = (head + '<div class="pitch">%s<div class="mid"></div>%s</div>'
                '<div class="brand">EDGE</div>'
                % (block(home_rows, d["home"], "top"), block(away_rows, d["away"], "bot")))
        print("PITCH LAYOUT: two elevens, %d + %d players"
              % (sum(len(r) for r in home_rows), sum(len(r) for r in away_rows)))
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
    print("wrote", out)


if __name__ == "__main__":
    main()
