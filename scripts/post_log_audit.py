#!/usr/bin/env python3
"""Which post-log marks are genuinely unanswered.

WHY THIS EXISTS
---------------
On 19 Dec an audit counted 141 rows whose reading cell was empty and reported
them as unread marks. The true number was 2. The other 139 had already been
answered by a companion row: the log is append-only, so a mark that could not
be read is closed by a NEW row whose notes say SKIPPED, BLOCKED-SOURCE,
UNAVAILABLE or LATE READ, and that companion row's reading cell is empty too.
An audit that treats "empty reading cell" as "unread" therefore re-opens every
gap the log has ever closed, and the backlog it reports grows every time the
log grows. That is the fault this script exists to prevent, and the rule below
is the whole fix:

    A mark is answered when the SAME (platform, post_ref) pair has, anywhere in
    the file, either a non-empty reading cell or a companion row whose notes
    begin with SKIPPED, BLOCKED-SOURCE, UNAVAILABLE or LATE READ.

Read this header before changing the test. The next audit will be run by
whoever reads this file, not by whoever wrote it.

SECOND RULE, learned the same hour: never take a post_ref from a truncated
display. Three Facebook companions were appended with the ref cut to 28
characters, so they closed nothing and the audit kept reporting the same three
marks. This script therefore prints refs in full and flags any Facebook ref
whose post id is shorter than 15 digits as SUSPECT-REF, because that is what a
copy of a truncated display looks like.

WHAT IT DOES NOT DO
-------------------
It reads the log and prints. It never edits, never appends, never touches the
network. Appending a reading is still 1-log-append.yml, one line, rows joined by
a literal backslash-n, and the answer to "did it land" is the committed blob,
not a green run.

USAGE
    python3 scripts/post_log_audit.py                       # human report
    python3 scripts/post_log_audit.py --json                # machine report
    python3 scripts/post_log_audit.py --asof 2026-12-19T16:00:00+02:00
    python3 scripts/post_log_audit.py --path docs/post-log-readings.csv

Mark parsing: "<n>h" is n hours, "pre-2h" is 2 hours, "review" is 30 minutes.
Anything else has no due time and is listed under "unparsed" rather than being
silently dropped.
"""
import argparse
import csv
import datetime
import json
import re
import sys

ANSWER_NOTES = ("SKIPPED", "BLOCKED-SOURCE", "UNAVAILABLE", "LATE READ")
CAIRO = datetime.timezone(datetime.timedelta(hours=2))


def mark_minutes(mark):
    m = (mark or "").strip().lower()
    if not m:
        return None
    if m.startswith("pre-"):
        m = m[4:]
    if m == "review":
        return 30
    if m.endswith("h") and m[:-1].isdigit():
        return int(m[:-1]) * 60
    if m.endswith("d") and m[:-1].isdigit():
        return int(m[:-1]) * 1440
    return None


def load(path):
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        return []
    header = rows[0]
    out = []
    for r in rows[1:]:
        if not any(cell.strip() for cell in r):
            continue
        # The log has 11 columns; a short row is a malformed append, not a row
        # to guess at. Keep it visible instead of dropping it.
        r = r + [""] * (11 - len(r))
        out.append({
            "date": r[0].strip(),
            "published": r[1].strip(),
            "platform": r[2].strip(),
            "ref": r[3].strip(),
            "topic": r[4].strip(),
            "mark": r[5].strip(),
            "reading": r[6].strip(),
            "age_minutes": r[7].strip(),
            "observed_at": r[8].strip(),
            "source": r[9].strip(),
            "notes": r[10].strip(),
            "fields": len(r),
        })
    return header, out


def answered_keys(rows):
    answered = set()
    for row in rows:
        key = (row["platform"], row["ref"])
        notes = row["notes"].upper()
        if row["reading"]:
            answered.add(key)
        elif any(notes.startswith(n) or n in notes[:40] for n in ANSWER_NOTES):
            answered.add(key)
    return answered


def due_at(row):
    minutes = mark_minutes(row["mark"])
    if minutes is None:
        return None
    stamp = (row["published"] or "00:00").lstrip("~").strip()
    try:
        start = datetime.datetime.strptime(
            "%s %s" % (row["date"], stamp), "%Y-%m-%d %H:%M").replace(tzinfo=CAIRO)
    except ValueError:
        return None
    return start + datetime.timedelta(minutes=minutes)


def suspect_refs(rows):
    """A Facebook ref whose post id is under 15 digits is a truncated copy."""
    bad, seen = [], set()
    for row in rows:
        ref = row["ref"]
        if row["platform"].lower() != "facebook" or ref in seen:
            continue
        m = re.match(r"^(\d+)_(\d+)$", ref)
        if m and len(m.group(2)) < 15:
            seen.add(ref)
            bad.append({"ref": ref, "post_id_digits": len(m.group(2))})
    return bad


def audit(rows, asof):
    answered = answered_keys(rows)
    open_marks, unparsed, malformed, intervals = [], [], [], []
    for row in rows:
        if row["fields"] != 11:
            malformed.append(row)
        due = due_at(row)
        if due is None:
            if row["mark"]:
                if re.match(r"^\d+[hd]\d*$", row["mark"].strip().lower()):
                    intervals.append(row)
                else:
                    unparsed.append(row)
            continue
        if (row["platform"], row["ref"]) in answered:
            continue
        if due > asof:
            continue
        open_marks.append({
            "platform": row["platform"],
            "ref": row["ref"],
            "date": row["date"],
            "published": row["published"],
            "mark": row["mark"],
            "topic": row["topic"],
            "due": due.isoformat(),
            "late_minutes": int((asof - due).total_seconds() // 60),
        })
    open_marks.sort(key=lambda x: x["due"])
    return {
        "rows": len(rows),
        "answered_pairs": len(answered),
        "open_marks": open_marks,
        "unparsed_marks": [{"platform": r["platform"], "ref": r["ref"], "mark": r["mark"]}
                           for r in unparsed],
        "recorded_intervals": [{"platform": r["platform"], "ref": r["ref"], "mark": r["mark"]}
                               for r in intervals],
        "suspect_refs": suspect_refs(rows),
        "malformed_rows": [{"platform": r["platform"], "ref": r["ref"], "fields": r["fields"]}
                           for r in malformed],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default="docs/post-log-readings.csv")
    ap.add_argument("--asof", default=None,
                    help="ISO timestamp; defaults to now in Cairo")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.asof:
        asof = datetime.datetime.fromisoformat(args.asof)
        if asof.tzinfo is None:
            asof = asof.replace(tzinfo=CAIRO)
    else:
        asof = datetime.datetime.now(CAIRO)

    try:
        header, rows = load(args.path)
    except FileNotFoundError:
        print("FAIL no such file: %s" % args.path)
        return 2

    result = audit(rows, asof)
    result["asof"] = asof.isoformat()

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    print("as of %s  (%d rows)" % (asof.isoformat(), result["rows"]))
    print("answered pairs: %d" % result["answered_pairs"])
    print("open marks: %d" % len(result["open_marks"]))
    for m in result["open_marks"]:
        print("  %-12s %s  %-4s due %s  late %d min  %s"
              % (m["platform"], m["ref"], m["mark"], m["due"][:16],
                 m["late_minutes"], m["topic"][:40]))
    if result.get("recorded_intervals"):
        print("recorded intervals (not marks): %d" % len(result["recorded_intervals"]))
    if result.get("suspect_refs"):
        print("SUSPECT-REF (post id too short, likely a truncated copy): %d"
              % len(result["suspect_refs"]))
        for m in result["suspect_refs"]:
            print("  %s  post id %d digits" % (m["ref"], m["post_id_digits"]))
    if result["unparsed_marks"]:
        print("unparsed marks: %d" % len(result["unparsed_marks"]))
        for m in result["unparsed_marks"]:
            print("  %-12s %s  %r" % (m["platform"], m["ref"], m["mark"]))
    if result["malformed_rows"]:
        print("malformed rows (field count != 11): %d" % len(result["malformed_rows"]))
        for m in result["malformed_rows"]:
            print("  %-12s %s  %d fields" % (m["platform"], m["ref"], m["fields"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
