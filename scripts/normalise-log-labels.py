#!/usr/bin/env python3
"""Move status words out of the reading cell and into the notes, per Main, 25 Dec 2026.

The rule: a reading cell holds a reading or it holds UNCONFIRMED. It never holds a
status word. Where a row carries a label like BLOCKED-SOURCE in its notes and nothing
in its reading cell, the reading cell becomes UNCONFIRMED and the notes keep the label
with the reason it was there.

Rows are parsed one line at a time with csv so quoted notes that contain commas are
read correctly, and unchanged rows are written back byte for byte: the diff touches
only the rows that actually change, instead of re-quoting the whole file.

  python3 scripts/normalise-log-labels.py            # report only
  python3 scripts/normalise-log-labels.py --write    # rewrite the file
"""
import csv
import sys
from pathlib import Path

LOG = Path("docs/post-log-readings.csv")
LABELS = ("BLOCKED-SOURCE", "UNAVAILABLE", "SKIPPED", "MISSING", "DELETED", "NONE")
STAMP = "NORMALISED 25 Dec 2026"


def quote(field):
    """Quote one field only when it needs it, so the file keeps its existing style."""
    if any(c in field for c in (',', '"', '\n')):
        return '"' + field.replace('"', '""') + '"'
    return field


def main():
    write = "--write" in sys.argv
    lines = LOG.read_text(encoding="utf-8").splitlines()
    changed, unparsed, by_label = [], [], {}
    out = []
    for n, line in enumerate(lines, 1):
        if not line.strip():
            out.append(line)
            continue
        try:
            cells = next(csv.reader([line]))
        except Exception:
            unparsed.append(n)
            out.append(line)
            continue
        if len(cells) != 11:
            unparsed.append(n)
            out.append(line)
            continue
        reading, notes = cells[6].strip(), cells[10]
        if reading:
            out.append(line)
            continue
        label = next((l for l in LABELS if l in notes), None)
        if not label:
            out.append(line)
            continue
        cells[6] = "UNCONFIRMED"
        if STAMP not in notes:
            cells[10] = (notes.rstrip() + " | " + STAMP + ": the reading cell held no reading; "
                         "the status word " + label + " was in the notes cell, so it stays here "
                         "with its reason and the reading cell now says UNCONFIRMED")
        by_label[label] = by_label.get(label, 0) + 1
        changed.append(n)
        out.append(",".join(quote(c) for c in cells))

    print("rows scanned:", len(lines))
    print("rows changed:", len(changed))
    print("by label:", ", ".join("%s %d" % (k, v) for k, v in sorted(by_label.items())))
    print("lines that would not parse as 11 fields:", len(unparsed), unparsed[:10])
    if changed:
        print("first:", changed[0], "last:", changed[-1])
    if write and changed:
        LOG.write_text("\n".join(out) + "\n", encoding="utf-8")
        print("written:", LOG)


if __name__ == "__main__":
    main()
