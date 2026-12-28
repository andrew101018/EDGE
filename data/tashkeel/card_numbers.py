#!/usr/bin/env python3
"""Card numbers against spoken numbers.

The film's argument is its figures, and a figure that appears on a card in one form and in
the voice in another is the cheapest thing for a viewer to catch. This reads the card text
from cards5.py's CARDS and the spoken lines, turns both into values, and reports every card
figure the script never says.

Not a judge of truth: it only says whether the number on screen is also in the mouth.
"""
import re, sys, importlib.util

UNITS = {"مية":100,"مِيّة":100,"ميه":100,"ميتين":200,"مئتين":200,"تلتمية":300,"تلاتمية":300,
         "ربعمية":400,"أربعمية":400,"خمسمية":500,"خمسمية":500,"ستميه":600,"ستميّة":600,
         "سبعمية":700,"تمنمية":800,"تمنمائة":800,"تسعمية":900,"تسعمائة":900}
SMALL = {"واحد":1,"اتنين":2,"تنين":2,"تلاتة":3,"اربعة":4,"أربعة":4,"خمسة":5,"ستة":6,"سبعة":7,
         "تمانية":8,"تسعة":9,"عشرة":10,"حداشر":11,"اتناشر":12,"تلاتاشر":13,"اربعتاشر":14,
         "خمستاشر":15,"ستاشر":16,"سبعتاشر":17,"تمنتاشر":18,"تسعتاشر":19,"عشرين":20,"تلاتين":30,
         "اربعين":40,"خمسين":50,"ثلاثين":30,"اربعين":40,"ستين":60,"سبعين":70,"تمانين":80,"تسعين":90}
BIG = {"ألف":1e3,"الف":1e3,"ألفين":2e3,"مليون":1e6,"مليونين":2e6,"مليار":1e9}
DIGIT = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")

def words_values(text):
    """Every number expression in a line, as a value. Words and digits both.

    A digit followed by a unit is one number: «٧٩٠ مليون» is 790,000,000, not 790 and
    a million. Those are folded first, then removed from the text before the word pass.
    """
    out = []
    def fold(m):
        v = float(m.group(1).translate(DIGIT))
        return " %s " % (v * BIG[m.group(2)],)
    text = re.sub(r"([٠-٩]+(?:٫[٠-٩]+)?)\s*(مليون|ألف|مليار)", fold, text)
    text = re.sub(r"\d+\.\d+", " ", text)
    text = re.sub(r"\b\d+\b", " ", text)
    for m in re.finditer(r"[٠-٩]+(?:٫[٠-٩]+)?", text):
        out.append(float(m.group(0).translate(DIGIT)))
    toks = re.findall(r"[\u0621-\u064A]+", text)
    total = 0.0; group = 0.0; started = False
    for t in toks:
        bare = t.replace("و", "", 1) if t.startswith("و") and len(t) > 2 else t
        if bare in SMALL: group += SMALL[bare]; started = True
        elif bare in UNITS: group += UNITS[bare]; started = True
        elif bare in BIG:
            mult = BIG[bare]
            val = (group if group else 1) * mult
            total += val; group = 0.0; started = True
            out.append(total); total = 0.0  # each big-unit closes a number
        else:
            if started and group: out.append(group)
            group = 0.0; started = False
    if group: out.append(group)
    return [v for v in out if v]

def main(cards_py, spoken_tsv):
    spec = importlib.util.spec_from_file_location("cards", cards_py)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    spoken = " ".join(l.rstrip("\n").split("\t")[1] for l in open(spoken_tsv, encoding="utf-8") if "\t" in l)
    said = words_values(spoken)
    print("numbers in the spoken script:", len(said))
    # season labels read as figures to a parser but are not: «موسم ٧٤ و٧٥» names a season.
    SEASON_LABELS = ("موسم", "المركز")
    missing = []
    for name, kicker, number, label, lines in m.CARDS:
        parts = [x for x in (kicker, number, label, *(lines or [])) if x]
        for p in parts:
            if any(t in p for t in SEASON_LABELS):
                continue
            for v in words_values(p):
                if v < 10: continue
                if 1900 <= v <= 2100 and abs(v - round(v)) < 1e-9:
                    continue   # a year, not a figure
                hit = any(abs(v - s) <= max(0.5, v * 0.0005) for s in said)
                if not hit:
                    missing.append((name, p, v))
    print("card figures never said:", len(missing))
    for name, p, v in missing:
        print(f"   {name:18s} {p[:44]:46s} = {v:,.4g}")
    return 0 if not missing else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
