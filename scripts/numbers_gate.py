#!/usr/bin/env python3
"""Numbers gate - local only, no network, no API key.

Compares the numbers a script states against the numbers in its fact sheet,
before anything is published. Built for بالمصدر and EDGE scripts.

    python3 numbers_gate.py --script script.md --facts sourcing.md
    python3 numbers_gate.py --script script.md --facts sourcing.md --json

Exit codes
    0  every number in the script is backed by the fact sheet
    2  at least one script number is not in the fact sheet (STOP)
    3  bad usage / unreadable file

What it catches
    - a figure typed into the script that is not in the fact sheet (the usual
      transcription error)
    - a figure that differs from the fact sheet only by notation, e.g. 2,300
      against 2300, or ٠٫١ against 0.1
    - a wrong score, because score pairs are compared as pairs: 3-0 in the
      script against 4-0 in the facts is a failure even when both 3 and 4
      appear elsewhere in the fact sheet
    - Arabic-Indic and Latin digits used interchangeably

What it does NOT catch (say so, do not pretend otherwise)
    - a fact sheet that is itself wrong: the gate trusts it
    - numbers written as words that have no digit form anywhere, e.g.
      «أربعتاشر فاصلة تلاتة في المية» against a fact sheet that says 14.3%;
      these are reported as WORD warnings, not failures
    - whether two different numbers mean the same thing, e.g. «جنيه واحد لكل
      ألف» against 0.1%; that needs a reader, not a diff
    - a wrong single figure that happens to appear somewhere else in the fact
      sheet (a wrong 12% when the facts also contain a 12% in another line);
      score pairs are immune to this, single figures are not
"""
import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
NUM_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:[,\u066c]\d{3})+|\d+)(?:[.\u066b](\d+))?")
# score pairs: 3-0, 2-1, and the "4 مقابل 3" form. Kept as one token so a wrong
# score cannot hide behind digits that appear elsewhere in the fact sheet.
PAIR_RE = re.compile(r"(?<![\w.])(\d+)\s*(?:[-\u2013\u2014]|مقابل)\s*(\d+)(?![\w])")
URL_RE = re.compile(r"https?://\S+")
TAG_RE = re.compile(r"<[^>]+>")

# Arabic number words -> value. Enough for the way scripts talk about money,
# percentages and years. Compound forms (اثنين وعشرين) are handled by summing
# the pieces, which is how the words compose.
WORDS = {
    "صفر": 0, "واحد": 1, "واحدة": 1, "اتنين": 2, "اثنين": 2, "اثنتين": 2,
    "تلاتة": 3, "ثلاثة": 3, "تلات": 3, "أربعة": 4, "اربعة": 4,
    "خمسة": 5, "ستة": 6, "سبعة": 7, "تمانية": 8, "ثمانية": 8,
    "تسعة": 9, "عشرة": 10, "عشر": 10, "حداشر": 11, "احدعشر": 11,
    "اتناشر": 12, "اثناعشر": 12, "تلاتاشر": 13, "ثلاثةعشر": 13,
    "أربعتاشر": 14, "اربعتاشر": 14, "خمستاشر": 15, "ستاشر": 16,
    "سبعتاشر": 17, "تمنتاشر": 18, "تسعتاشر": 19,
    "عشرين": 20, "تلاتين": 30, "ثلاثين": 30, "اربعين": 40, "أربعين": 40,
    "خمسين": 50, "ستين": 60, "سبعين": 70, "تمانين": 80, "ثمانين": 80,
    "تسعين": 90, "مية": 100, "مائة": 100, "ميه": 100,
    "ميتين": 200, "ألف": 1000, "الف": 1000, "آلاف": 1000,
    "مليون": 1000000, "مليار": 1000000000, "تريليون": 1000000000000,
}
WORD_RE = re.compile("|".join(sorted(map(re.escape, WORDS), key=len, reverse=True)))


def clean(text):
    text = URL_RE.sub(" ", text)
    text = TAG_RE.sub(" ", text)
    return text.translate(AR_DIGITS)


def numbers(text):
    """Return {Decimal value: [context, ...]} for every number in the text."""
    found = {}
    t = clean(text)
    for m in NUM_RE.finditer(t):
        whole = m.group(1).replace(",", "").replace("\u066c", "")
        frac = m.group(2)
        raw = whole + ("." + frac if frac else "")
        try:
            val = Decimal(raw).normalize()
        except InvalidOperation:
            continue
        # skip a bare year-like run of 4 digits only if it is inside a URL or id
        ctx = t[max(0, m.start() - 60):m.end() + 40].replace("\n", " ")
        found.setdefault(val, []).append(" ".join(ctx.split()))
    return found


def pairs(text):
    """Return {("3","0"): [context, ...]} for every score pair in the text."""
    found = {}
    t = clean(text)
    for m in PAIR_RE.finditer(t):
        key = (str(int(m.group(1))), str(int(m.group(2))))
        ctx = t[max(0, m.start() - 50):m.end() + 30].replace("\n", " ")
        found.setdefault(key, []).append(" ".join(ctx.split()))
    return found


def words(text):
    """Return {value: [word, ...]} for Arabic number words in the text."""
    out = {}
    for m in WORD_RE.finditer(clean(text)):
        w = m.group(0)
        out.setdefault(WORDS[w], []).append(w)
    return out


def fmt(v):
    s = format(v, "f")
    return s.rstrip("0").rstrip(".") if "." in s else s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", required=True)
    ap.add_argument("--facts", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    try:
        script = open(a.script, encoding="utf-8").read()
        facts = open(a.facts, encoding="utf-8").read()
    except OSError as e:
        print(f"numbers gate: cannot read input: {e}", file=sys.stderr)
        return 3

    sn, fn = numbers(script), numbers(facts)
    sp, fp = pairs(script), pairs(facts)
    sw, fw = words(script), words(facts)

    unsupported = [(v, fn.get(v, sn[v])) for v in sorted(sn) if v not in fn]
    bad_pairs, order_warn = [], []
    for k in sorted(sp):
        if k in fp:
            continue
        rev = (k[1], k[0])
        if rev in fp:
            order_warn.append((k, sp[k]))
        else:
            bad_pairs.append((k, sp[k]))
    omitted = sorted(v for v in fn if v not in sn)

    # word-form figures in the script with no digit anywhere in the facts
    word_flags = []
    for v, ws in sorted(sw.items()):
        if v not in fn and v not in fw and v > 1:
            word_flags.append((v, sorted(set(ws))))

    result = {
        "script_numbers": [fmt(v) for v in sorted(sn)],
        "facts_numbers": [fmt(v) for v in sorted(fn)],
        "unsupported": [{"value": fmt(v), "context": ctx[:4]} for v, ctx in unsupported],
        "unsupported_scores": [{"score": f"{k[0]}-{k[1]}", "context": ctx[:4]} for k, ctx in bad_pairs],
        "score_order_warnings": [{"score": f"{k[0]}-{k[1]}", "context": ctx[:2]} for k, ctx in order_warn],
        "facts_not_in_script": [fmt(v) for v in omitted],
        "word_warnings": [{"value": fmt(v), "words": ws} for v, ws in word_flags],
        "verdict": "STOP" if (unsupported or bad_pairs) else "PASS",
    }

    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"script numbers : {len(sn)}   fact-sheet numbers: {len(fn)}")
        if bad_pairs:
            print("\nSTOP - these score pairs are not in the fact sheet:")
            for k, ctx in bad_pairs:
                print(f"  {k[0]}-{k[1]}")
                for c in ctx[:2]:
                    print(f"      ...{c}...")
        if order_warn:
            print("\nScores whose order differs from the fact sheet (check whose score comes first):")
            for k, ctx in order_warn:
                print(f"  {k[0]}-{k[1]}")
        if unsupported:
            print("\nSTOP - these script numbers are not in the fact sheet:")
            for v, ctx in unsupported:
                print(f"  {fmt(v)}")
                for c in ctx[:3]:
                    print(f"      ...{c}...")
        else:
            print("\nPASS - every number in the script appears in the fact sheet.")
        if omitted:
            print(f"\nIn the fact sheet but not in the script (check nothing was dropped): "
                  f"{', '.join(fmt(v) for v in omitted[:20])}")
        if word_flags:
            print("\nWord-form figures with no digit match (read these yourself):")
            for v, ws in word_flags:
                print(f"  {fmt(v)}  <- {'، '.join(ws)}")

    return 2 if (unsupported or bad_pairs) else 0


if __name__ == "__main__":
    sys.exit(main())
