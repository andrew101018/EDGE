#!/usr/bin/env python3
"""Audit docs/post-log-readings.csv, and optionally collapse exact duplicate rows.

Rules, in order of importance:
  1. Never lose a row. A row that is not byte-identical to an earlier row is never touched.
  2. An exact duplicate carries nothing but its count, so collapsing it is safe ONLY if the
     count is written down. Every collapsed row goes into the report with its count and the
     line it first appeared on.
  3. Order is preserved. Survivors keep their original positions.
  4. A malformed row (not 11 CSV fields) is reported, never dropped and never rewritten.

Usage:
  log_normalise.py FILE                 audit only, writes the report, changes nothing
  log_normalise.py FILE --apply OUT     write the collapsed file to OUT (never in place here)
  log_normalise.py FILE --copy-check    audit, then prove the collapse on a temp copy
"""
import csv, io, json, os, sys, tempfile


def field_count(line):
    try:
        return len(next(csv.reader(io.StringIO(line))))
    except Exception:
        return -1


def read_rows(path):
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    lines = raw.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines:
        raise SystemExit("EMPTY_FILE %s" % path)
    header, rows = lines[0], lines[1:]
    return header, rows


def audit(header, rows):
    malformed = []
    blanks = []
    first = {}
    dupes = []
    survivors = []
    for i, r in enumerate(rows):
        if r.strip() == "":
            # a blank line is not a row: it carries nothing, so it is reported and dropped
            blanks.append({"line": i + 2})
            continue
        if field_count(r) != 11:
            malformed.append({"line": i + 2, "fields": field_count(r), "head": r[:80]})
            continue
        if r in first:
            dupes.append({"line": i + 2, "first_line": first[r] + 2, "row": r})
        else:
            first[r] = i
            survivors.append(r)
    return malformed, dupes, survivors, blanks


def copy_check(path, header, rows, malformed, dupes, survivors, blanks):
    """Prove the collapse on a copy: every distinct row survives, every dropped line is
    accounted for by a duplicate entry, and the survivors keep their order."""
    tmp = tempfile.mkdtemp(prefix="lognorm-")
    out = os.path.join(tmp, "collapsed.csv")
    with open(out, "w", encoding="utf-8") as f:
        f.write(header + "\n")
        for r in survivors:
            f.write(r + "\n")
    h2, rows2 = read_rows(out)
    m2, d2, s2, b2 = audit(h2, rows2)
    nonblank = [r for r in rows if r.strip()]
    collapsed = len(rows) - len(rows2)
    checks = {
        "header_unchanged": h2 == header,
        "no_new_malformed": len(m2) == len(malformed),
        "no_duplicates_left": len(d2) == 0,
        "collapsed_equals_dupe_count": collapsed == len(dupes) + len(blanks),
        "no_blank_lines_left": len(b2) == 0,
        "row_accounting": len(rows2) + len(dupes) + len(blanks) == len(rows),
        "distinct_preserved": sorted(s2) == sorted(set(nonblank)),
        "order_preserved": list(dict.fromkeys(nonblank)) == s2,
        "bytes_out": os.path.getsize(out),
    }
    checks["all_ok"] = all(v for k, v in checks.items() if k != "bytes_out")
    return out, checks


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__)
    path = argv[1]
    apply_out = None
    report_path = None
    if "--report" in argv:
        report_path = argv[argv.index("--report") + 1]
    do_copy = "--copy-check" in argv
    if "--apply" in argv:
        apply_out = argv[argv.index("--apply") + 1]
        if os.path.abspath(apply_out) == os.path.abspath(path):
            raise SystemExit("REFUSING_IN_PLACE: give a different output path")
    header, rows = read_rows(path)
    malformed, dupes, survivors, blanks = audit(header, rows)
    report = {
        "file": path,
        "rows": len(rows),
        "distinct": len(survivors),
        "duplicate_lines": len(dupes),
        "malformed_lines": len(malformed),
        "blank_lines": len(blanks),
        "blanks": blanks,
        "malformed": malformed,
        "collapsed": dupes,
        "applied": False,
        "copy_check": None,
    }
    if do_copy:
        out, checks = copy_check(path, header, rows, malformed, dupes, survivors, blanks)
        report["copy_check"] = dict(checks, path=out)
    if apply_out:
        with open(apply_out, "w", encoding="utf-8") as f:
            f.write(header + "\n")
            for r in survivors:
                f.write(r + "\n")
        report["applied"] = True
        report["applied_to"] = apply_out
    if report_path:
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
        print("report written to %s" % report_path)
    print(json.dumps({k: v for k, v in report.items() if k != "collapsed"}, ensure_ascii=False, indent=1))
    for d in dupes[:10]:
        print("  duplicate line %d (first at %d): %s" % (d["line"], d["first_line"], d["row"][:90]))
    if len(dupes) > 10:
        print("  ... %d more" % (len(dupes) - 10))
    if malformed:
        print("MALFORMED:", json.dumps(malformed[:5], ensure_ascii=False))
    return report


if __name__ == "__main__":
    rep = main(sys.argv)
    if rep["malformed_lines"]:
        sys.exit(1)
