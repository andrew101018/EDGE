#!/usr/bin/env python3
"""Check every drawn string before anything is assembled.

    python3 preflight.py episode_20261225A.json          # draws every card, reports the beat that fails
    python3 preflight.py --batch out/voice_batch_20261225A.txt

Captions now draw through ar(), so a character the caption face lacks stops the render instead of
printing a box. That is right, and it moves the failure to the last step - a film built around a
caption that cannot be drawn. This runs the same card functions the build runs, and the caption face
over every spoken line, in about a second. A caption that will fail should fail while there is time
to rewrite it, not at 19:20.

The spoken line and the caption are the same string, so the batch check is the caption check.
"""
import json
import os
import sys
import tempfile

import render as R


def check_batch(path):
    bad = []
    lines = 0
    with open(path, encoding="utf-8") as f:
        for n, raw in enumerate(f, 1):
            if not raw.strip():
                continue
            parts = raw.rstrip("\n").split("\t")
            text = parts[1] if len(parts) > 1 else parts[0]
            lines += 1
            miss = R.missing_glyphs(text, R.F_CAP)
            if miss:
                bad.append((parts[0].strip(), miss, text))
    return lines, bad


def check_scores(ep):
    """Every result row must be home, home score, away score, away - and the home score goes right.

    The score was drawn as one "%s - %s" run, which puts the away score beside the home team in a
    right-to-left frame and reads as the opposite result. This refuses a row whose scores are not
    digits and a renderer whose sides have been swapped.
    """
    bad = []
    for i, b in enumerate(ep.get("beats") or [], 1):
        if b.get("card") != "results":
            continue
        for row in (b.get("args") or {}).get("rows") or []:
            if len(row) != 5:
                bad.append((i, "results", ["row has %d fields, want 5" % len(row)], str(row)[:120]))
                continue
            comp, home, sh, sa, away = row
            if not (str(sh).strip().isdigit() and str(sa).strip().isdigit()):
                bad.append((i, "results", ["score is not a digit pair"], "%s %r-%r %s" % (home, sh, sa, away)))
                continue
            right, left = R.score_sides(sh, sa)
            if right != str(sh) or left != str(sa):
                bad.append((i, "results", ["home score is not on the right"], str(row)[:120]))
    return bad


def check_episode(path):
    ep = json.load(open(path, encoding="utf-8"))
    import build_film as B  # نفس قرارات البناء: الهوك والصورة والحارس
    B.apply_hook(ep)      # نفس قرار البناء: الهوك بيملك كابشن بيت 1، ومش بيمسحه في السكات
    bad = []
    work = tempfile.mkdtemp(prefix="edgepreflight-")
    for i, b in enumerate(ep.get("beats") or [], 1):
        fn = R.CARDS.get(b.get("card"))
        if fn is None:
            bad.append((i, b.get("card"), ["no such card"], ""))
            continue
        args = dict(b.get("args") or {})
        if b.get("caption"):
            args["caption"] = b["caption"]      # the caption lives on the beat, not in args; without this
        try:                                     # the caption is never drawn and the check is vacuous
            B.guard_digits(b, i)
            if b.get("card") == "photo" and not (b.get("photo") or b.get("still_id")):
                raise SystemExit("بيت صورة من غير still_id ولا photo — الحلقة لازم تسمّي صورتها")
            if b.get("photo") or b.get("still_id"):
                args["path"], args["credit"] = B.resolve_photo(b, ep)
            fn(**args).save(os.path.join(work, "%02d.png" % i))
        except SystemExit as e:
            bad.append((i, b.get("card"), ["see message"], str(e)))
        except TypeError as e:
            bad.append((i, b.get("card"), ["bad args"], str(e)))
        except Exception as e:
            bad.append((i, b.get("card"), [type(e).__name__], str(e)))
    bad.extend(check_scores(ep))
    return len(ep.get("beats") or []), bad


def main():
    args = sys.argv[1:]
    data = None
    if "--data" in args:
        k = args.index("--data")
        data = args[k + 1]
        del args[k:k + 2]
    if not args:
        raise SystemExit(__doc__)
    if args[0] == "--batch":
        n, bad = check_batch(args[1])
        what = "spoken lines"
    else:
        n, bad = check_episode(args[0])
        what = "beats drawn"
    for item in bad:
        print("FAIL beat %s (%s): %s  %s"
              % (item[0], item[1], "; ".join(map(str, item[2])), str(item[3])[:160]))
    if data:
        ep_path = args[1] if (args and args[0] == "--batch") else (args[0] if args else None)
        ep = None
        if ep_path and args[0] != "--batch":
            try:
                ep = json.load(open(ep_path, encoding="utf-8"))
            except Exception:
                ep = None
        if ep is not None:
            for i, tok in check_numbers(ep, data):
                print("NUMBER beat %s: %s is not in %s" % (i, tok, data))
    print("%d %s checked, %d failed" % (n, what, len(bad)))
    if bad:
        raise SystemExit(1)




# --- numbers: every number the film says must exist in that day's data ------------------------

WORDS = {
    "صفر": 0, "واحد": 1, "اتنين": 2, "اثنين": 2, "تلاتة": 3, "تلات": 3, "أربع": 4, "اربعة": 4,
    "خمسة": 5, "خمس": 5, "ستة": 6, "ست": 6, "سبع": 7, "سبعة": 7, "تمانين": 8, "تمانية": 8,
    "تسعة": 9, "تسع": 9, "عشرة": 10, "عشر": 10, "حداشر": 11, "اتناشر": 12, "تلتاشر": 13,
    "عشرين": 20, "تلاتين": 30, "أربعين": 40, "خمسين": 50, "ستين": 60, "سبعين": 70,
    "تمانين": 80, "تسعين": 90, "مية": 100,
}


def _numbers_in(obj, out):
    """Every integer that appears anywhere in the data file, as a string."""
    if isinstance(obj, dict):
        for v in obj.values():
            _numbers_in(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _numbers_in(v, out)
    elif isinstance(obj, bool):
        pass
    elif isinstance(obj, int):
        out.add(str(obj))
    elif isinstance(obj, str):
        for tok in "".join(c if c.isdigit() else " " for c in obj).split():
            out.add(str(int(tok)))
            out.add(tok.lstrip("0") or "0")


def check_numbers(ep, data_path):
    """Numbers the film says that are not literally in the day's data file.

    A warning, not a block: a derived number (the seven-point gap between 34 and 27) is honest and is
    not in the file as text. What this catches is the other kind - an invented or mistyped figure -
    and it should be read at 09:00, while the script can still be rewritten.
    """
    have = set()
    _numbers_in(json.load(open(data_path, encoding="utf-8")), have)
    missing = []
    for i, b in enumerate(ep.get("beats") or [], 1):
        said = []
        cap = str(b.get("caption") or "")
        said += [t for t in "".join(c if c.isdigit() else " " for c in cap).split()]
        for w in cap.replace("،", " ").replace(".", " ").split():
            if w in WORDS:
                said.append(str(WORDS[w]))
        for tok in said:
            if str(int(tok)) not in have:
                missing.append((i, tok))
    return missing
if __name__ == "__main__":
    main()
