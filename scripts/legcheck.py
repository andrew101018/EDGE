#!/usr/bin/env python3
"""Leg checklist: a piece is not finished until every platform leg is accounted for.

The post log is a set of per-platform reads, so a leg that was never in the dispatch
list looks exactly like a piece that simply had fewer platforms. This tool records the
legs a piece is supposed to have and refuses to call it finished while any leg carries
neither a post id nor a named reason.

  legcheck.py open  --piece ID --date 2026-12-25 --title "..." [--platforms a,b,...]
  legcheck.py set   --piece ID --platform youtube --id POSTID [--at ISO8601]
  legcheck.py skip  --piece ID --platform youtube --reason "why this leg does not exist"
  legcheck.py check --piece ID
  legcheck.py audit
  legcheck.py md    --piece ID

Exit codes: 0 complete, 1 incomplete, 2 bad usage. `skip` without a reason is refused,
because an unnamed exemption is the thing this exists to stop.
"""
import argparse, json, os, sys, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.environ.get("LEGCHECK_STORE") or os.path.join(HERE, "store")
PLATFORMS = ["telegram", "youtube", "instagram", "facebook", "threads", "tiktok"]


def path(pid):
    return os.path.join(STORE, "%s.json" % pid)


def load(pid):
    if not os.path.exists(path(pid)):
        sys.exit("no such piece: %s (run `open` first)" % pid)
    return json.load(open(path(pid), encoding="utf-8"))


def save(p):
    os.makedirs(STORE, exist_ok=True)
    json.dump(p, open(path(p["piece"]), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def status(leg):
    if leg.get("id"):
        return "published"
    if leg.get("reason"):
        return "exempt"
    return "MISSING"


def cmd_open(a):
    plats = [x.strip() for x in (a.platforms or ",".join(PLATFORMS)).split(",") if x.strip()]
    bad = [p for p in plats if p not in PLATFORMS]
    if bad:
        sys.exit("unknown platform(s): %s (known: %s)" % (", ".join(bad), ", ".join(PLATFORMS)))
    p = {"piece": a.piece, "date": a.date, "title": a.title, "opened_at": now(),
         "legs": {x: {} for x in plats}}
    save(p)
    print("opened %s with %d legs: %s" % (a.piece, len(plats), ", ".join(plats)))


def cmd_set(a):
    p = load(a.piece)
    if a.platform not in p["legs"]:
        sys.exit("%s is not a leg of %s (legs: %s)" % (a.platform, a.piece, ", ".join(p["legs"])))
    p["legs"][a.platform] = {"id": a.id, "at": a.at or now()}
    save(p)
    print("%s %s = %s" % (a.piece, a.platform, a.id))


def cmd_skip(a):
    reason = (a.reason or "").strip()
    if len(reason) < 12:
        sys.exit("a skipped leg needs a real reason (12+ characters). An unnamed exemption is "
                 "how a missing leg hides.")
    p = load(a.piece)
    if a.platform not in p["legs"]:
        sys.exit("%s is not a leg of %s" % (a.platform, a.piece))
    p["legs"][a.platform] = {"reason": reason, "at": now()}
    save(p)
    print("%s %s exempt: %s" % (a.piece, a.platform, reason))


def table(p):
    rows = []
    for plat in PLATFORMS:
        if plat not in p["legs"]:
            continue
        leg = p["legs"][plat]
        rows.append((plat, status(leg), leg.get("id") or leg.get("reason") or "not accounted for"))
    return rows


def incomplete(p):
    return [r for r in table(p) if r[1] == "MISSING"]


def cmd_check(a):
    p = load(a.piece)
    print("%s  %s  %s" % (p["piece"], p["date"], p["title"]))
    for plat, st, detail in table(p):
        print("  %-10s %-10s %s" % (plat, st, detail))
    miss = incomplete(p)
    if miss:
        print("INCOMPLETE: %d leg(s) with neither a post id nor a named reason: %s"
              % (len(miss), ", ".join(m[0] for m in miss)))
        return 1
    print("COMPLETE: every leg carries a post id or a named reason")
    return 0


def cmd_audit(a):
    if not os.path.isdir(STORE):
        print("no pieces recorded")
        return 0
    bad = 0
    for fn in sorted(os.listdir(STORE)):
        if not fn.endswith(".json"):
            continue
        p = json.load(open(os.path.join(STORE, fn), encoding="utf-8"))
        miss = incomplete(p)
        if miss:
            bad += 1
            print("%s  %s  missing: %s" % (p["piece"], p["date"], ", ".join(m[0] for m in miss)))
    print("%d piece(s) incomplete" % bad)
    return 1 if bad else 0


def cmd_md(a):
    p = load(a.piece)
    print("| leg | status | id or reason |")
    print("|---|---|---|")
    for plat, st, detail in table(p):
        print("| %s | %s | %s |" % (plat, st, detail))
    return 0 if not incomplete(p) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("open"); o.add_argument("--piece", required=True); o.add_argument("--date", required=True)
    o.add_argument("--title", required=True); o.add_argument("--platforms"); o.set_defaults(fn=cmd_open)
    s = sub.add_parser("set"); s.add_argument("--piece", required=True); s.add_argument("--platform", required=True)
    s.add_argument("--id", required=True); s.add_argument("--at"); s.set_defaults(fn=cmd_set)
    k = sub.add_parser("skip"); k.add_argument("--piece", required=True); k.add_argument("--platform", required=True)
    k.add_argument("--reason", required=True); k.set_defaults(fn=cmd_skip)
    c = sub.add_parser("check"); c.add_argument("--piece", required=True); c.set_defaults(fn=cmd_check)
    au = sub.add_parser("audit"); au.set_defaults(fn=cmd_audit)
    m = sub.add_parser("md"); m.add_argument("--piece", required=True); m.set_defaults(fn=cmd_md)
    a = ap.parse_args()
    sys.exit(a.fn(a) or 0)


if __name__ == "__main__":
    main()
