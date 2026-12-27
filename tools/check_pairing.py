#!/usr/bin/env python3
"""Stop a film build when the picture records disagree.

Two files describe the same fact: photo_slots.json says which slot holds which file and which
beats it belongs to; visual_map.json says what the build actually shows at each beat. A lane
that fixes only the slot table changes nothing in the film. This compares them beat by beat.

Usage: check_pairing.py <film_dir>
Exit 0 only when every record agrees and every held asset exists. Any disagreement is a named
failure. If it cannot see its inputs it refuses - it never passes on an empty read.
"""
import json, os, sys

def die(msg):
    print("PAIRING_FAIL: " + msg)
    sys.exit(2)

def main():
    if len(sys.argv) != 2:
        die("usage: check_pairing.py <film_dir>")
    d = sys.argv[1]
    slots_p, map_p, beats_p = (os.path.join(d, n) for n in ("photo_slots.json", "visual_map.json", "script/beats.tsv"))
    for p in (slots_p, map_p, beats_p):
        if not os.path.exists(p):
            die("missing input " + p)
    slots = json.load(open(slots_p, encoding="utf-8"))
    vmap = json.load(open(map_p, encoding="utf-8"))
    beats = [l.rstrip("\n").split("\t")[0] for l in open(beats_p, encoding="utf-8") if l.strip()]

    if not slots: die("slot table is empty")
    if not vmap: die("visual map is empty")
    if not beats: die("beats.tsv is empty")

    errors = []
    photo_beats = [b for b, v in vmap.items() if v.get("type") == "photo"]

    # 1. the two files must describe the same beats
    missing = sorted(set(beats) - set(vmap))
    extra = sorted(set(vmap) - set(beats))
    if missing: errors.append("beats with no visual-map entry: " + ", ".join(missing))
    if extra: errors.append("visual-map entries with no beat: " + ", ".join(extra))

    # 2. every photo beat must agree with its slot, and its asset must exist
    for b in photo_beats:
        v = vmap[b]
        sid, asset = v.get("slot"), v.get("asset")
        if not sid or sid not in slots:
            errors.append("%s: slot %r not in the slot table" % (b, sid)); continue
        s = slots[sid]
        if s.get("decision") == "card":
            errors.append("%s: shows a photo but slot %s is a card" % (b, sid))
        if b not in s.get("beats", []):
            errors.append("%s: slot %s does not list this beat (table/map disagree)" % (b, sid))
        if asset != s.get("held"):
            errors.append("%s: map shows %r but slot %s holds %r" % (b, asset, sid, s.get("held")))
        if asset and not os.path.exists(os.path.join(d, asset)):
            errors.append("%s: asset missing on disk: %s" % (b, asset))

    # 3. a slot the table calls held must actually appear in the film
    for sid, s in slots.items():
        if s.get("decision") == "card" or not s.get("held"):
            continue
        shown = [b for b in s.get("beats", []) if vmap.get(b, {}).get("type") == "photo"]
        if not shown:
            errors.append("slot %s is held but no beat in the film shows it" % sid)

    # 4. a held slot's beats must not be cards in the map
    for sid, s in slots.items():
        if s.get("decision") == "card" or not s.get("held"):
            continue
        for b in s.get("beats", []):
            if vmap.get(b, {}).get("type") == "card":
                errors.append("%s: card in the film but slot %s lists it" % (b, sid))

    # 5. refuse a blind pass
    if len(photo_beats) == 0:
        die("no photo beats in the map - nothing was checked")

    if errors:
        print("PAIRING_FAIL: %d disagreement(s) between photo_slots.json and visual_map.json" % len(errors))
        for e in errors: print("  - " + e)
        sys.exit(2)
    print("PAIRING_OK beats=%d photo=%d card=%d slots=%d held=%d"
          % (len(vmap), len(photo_beats), len(vmap) - len(photo_beats), len(slots),
             sum(1 for s in slots.values() if s.get("held") and s.get("decision") != "card")))

main()
