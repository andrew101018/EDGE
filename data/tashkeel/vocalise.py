#!/usr/bin/env python3
"""Egyptian-Arabic vocaliser for EDGE narration.

Order matters and it is the whole design:
  1. The Egyptian lexicon decides every word it knows. mishkal is never allowed to
     touch those words, because it applies fusha rules to Egyptian speech and
     rewrites them ("مش" -> "مَشَّ", "اللي" -> "اللَّيَّ").
  2. Only words the lexicon does not know go to mishkal, and every one of them is
     reported as a REVIEW item. The ratio of harakat is not the measure; a word
     reads correctly or it does not.
  3. The line structure of the input is preserved exactly. A vocalised file with a
     different line count is a different script.
"""
import csv, re, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
HARAKAT = "َُِّْ"
LEX = {}
REVIEW = {}
for r in csv.reader(open(os.path.join(HERE, "lexicon.tsv"), encoding="utf-8"), delimiter="\t"):
    if len(r) == 2: LEX[r[0]] = r[1]

def strip_tashkeel(s):
    return re.sub("[" + HARAKAT + "]", "", s)

def coverage(s):
    ar = [c for c in strip_tashkeel(s) if "\u0621" <= c <= "\u064A"]
    if not ar: return 0.0
    n = sum(1 for i, c in enumerate(s) if c in HARAKAT)
    return n / len(ar)

STATS = {"lex": 0, "mish": 0, "name": 0}

NAMES = set("""ترافورد مانشستر يونايتد ليفربول جلايزر أولد فيرجسون جلوازر أمريكا إنجلترا لندن
ميلتون كينز ويمبلي أولدترافورد سكاي سبورتس راتكليف""".split())

def vocalise_line(line, tashkeel, review):
    out = []
    for tok in re.split(r"([\u0621-\u064A]+)", line):
        if not tok or not re.match(r"[\u0621-\u064A]", tok):
            out.append(tok); continue
        if tok in LEX:
            STATS["lex"] += 1
            out.append(LEX[tok])
        else:
            bare = strip_tashkeel(tok)
            if bare in NAMES:
                out.append(bare)
                STATS.setdefault("name", 0); STATS["name"] += 1
                continue
            if bare in LEX:
                STATS["lex"] += 1
                out.append(LEX[bare])
            else:
                v = tashkeel.tashkeel(tok).strip()
                # mishkal ends words with fusha case vowels. Egyptian narration does not
                # carry them, and a final damma makes a spoken line read as fusha.
                if len(v) > 2 and v[-1] in "\u064E\u064F\u0650" and v[-2] not in "\u0649\u0627\u0648":
                    v = v[:-1]
                # mishkal sometimes drops a leading waw on a conjunction; put it back.
                if bare.startswith("و") and not strip_tashkeel(v).startswith("و"):
                    v = "وَ" + v
                STATS["mish"] += 1
                out.append(v)
                review[bare] = review.get(bare, 0) + 1
    return "".join(out)

def main(src, dst):
    from mishkal.tashkeel import TashkeelClass
    t = TashkeelClass()
    lines = open(src, encoding="utf-8").read().split("\n")
    review = {}
    out = []
    for ln in lines:
        out.append(vocalise_line(ln, t, review) if ln.strip() else ln)
    open(dst, "w", encoding="utf-8").write("\n".join(out))
    body = "\n".join(out)
    # Egyptian narration never carries tanwin; mishkal adds it because it reads fusha.
    body = re.sub("[\u064B\u064C\u064D]", "", body)
    out = body.split("\n")
    open(dst, "w", encoding="utf-8").write(body)
    nlines = len([l for l in lines if l.strip()])
    print(f"lines in {nlines}, lines out {len([l for l in out if l.strip()])}")
    print(f"harakat per Arabic letter: {coverage(body):.3f}")
    tot = STATS["lex"] + STATS["mish"]
    print("words: %d from lexicon, %d through mishkal, %d total (%.0f%% lexicon)"
          % (STATS["lex"], STATS["mish"], tot, 100.0 * STATS["lex"] / max(tot, 1)))
    print(f"words needing review (mishkal): {len(review)} distinct, {sum(review.values())} occurrences")
    for w, n in sorted(review.items(), key=lambda x: -x[1])[:40]:
        print(f"   {n:3d}  {w}")
    return review

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
