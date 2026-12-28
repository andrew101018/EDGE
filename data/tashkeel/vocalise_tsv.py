#!/usr/bin/env python3
"""Vocalise a two-column TSV (id<TAB>text) with the Egyptian lexicon first, mishkal second."""
import sys, os, re, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vocalise as V

def main(src, dst, report=None):
    from mishkal.tashkeel import TashkeelClass
    t = TashkeelClass()
    rows = [l.rstrip("\n").split("\t") for l in open(src, encoding="utf-8") if l.strip()]
    out = []
    for r in rows:
        pid, text = r[0], r[1] if len(r) > 1 else ""
        out.append((pid, V.vocalise_line(text, t, V.REVIEW)))
    body = "\n".join(p + "\t" + t2 for p, t2 in out)
    body = re.sub("[\u064B\u064C\u064D]", "", body)
    open(dst, "w", encoding="utf-8").write(body + "\n")
    tot = V.STATS["lex"] + V.STATS["mish"]
    print("lines %d  lexicon %d  mishkal %d  (%.0f%% lexicon)"
          % (len(out), V.STATS["lex"], V.STATS["mish"], 100.0 * V.STATS["lex"] / max(tot, 1)))
    if report:
        with open(report, "w", encoding="utf-8") as f:
            for w, n in sorted(V.REVIEW.items(), key=lambda x: -x[1]):
                f.write("%d\t%s\n" % (n, w))
        print("review list:", report)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
