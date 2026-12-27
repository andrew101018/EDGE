#!/usr/bin/env python3
"""Put the print tier in the design name on the store.

The price tier (600/900 for a front and back print, 400/700 for a small chest
logo) was only visible in the mockup, so two cards side by side looked the same
but cost different money. This adds the qualifier to every design name, in the
catalogue, the featured strip, the jump list, the image alt text, the structured
data and the prefilled order message. No price is changed and no price goes in a
name.

Run from the repo root:
    python3 patch_store_names.py --dry-run
    python3 patch_store_names.py
    python3 scripts/build_product_pages.py     # regenerate store/p/*.html
Safe to run twice: every old name is gone after the first run.
"""
import argparse, os, sys

FILES = ["store/_designs.html", "store/index.html", "store/all.html"]

RENAMES = {'90+': '90+ · طبعة قدام وورا', '90TH MINUTE': '90TH MINUTE · طبعة قدام وورا', 'ATHLETIC DEPT.': 'ATHLETIC DEPT. · طبعة قدام وورا', 'BACK OF THE NET': 'BACK OF THE NET · طبعة قدام وورا', 'BALL IS LIFE': 'BALL IS LIFE · طبعة قدام وورا', 'BICYCLE KICK': 'BICYCLE KICK · طبعة قدام وورا', 'BY A HAIR': 'BY A HAIR · طبعة قدام وورا', 'COMET SHOT': 'COMET SHOT · طبعة قدام وورا', 'CROWNED': 'CROWNED · طبعة قدام وورا', 'DERBY NIGHT': 'DERBY NIGHT · طبعة قدام وورا', 'EDGE': 'EDGE · طبعة قدام وورا', 'EDGE STRIPE GOLD': 'EDGE STRIPE GOLD · طبعة قدام وورا', 'EDGE STRIPE MONO': 'EDGE STRIPE MONO · طبعة قدام وورا', 'EDGE STRIPE RED': 'EDGE STRIPE RED · طبعة قدام وورا', 'EDGE STRIPE SKY': 'EDGE STRIPE SKY · طبعة قدام وورا', 'EXTRA TIME': 'EXTRA TIME · طبعة قدام وورا', 'FINISH IT': 'FINISH IT · طبعة قدام وورا', 'FIRE BREATHER': 'FIRE BREATHER · طبعة قدام وورا', 'FIRST ELEVEN': 'FIRST ELEVEN · طبعة قدام وورا', 'FIRST WHISTLE': 'FIRST WHISTLE · طبعة قدام وورا', 'FLY HIGH': 'FLY HIGH · طبعة قدام وورا', 'FULL POWER': 'FULL POWER · طبعة قدام وورا', 'FULL TIME': 'FULL TIME · طبعة قدام وورا', 'GOLDEN BOOT': 'GOLDEN BOOT · طبعة قدام وورا', 'GOLDEN EAGLE': 'GOLDEN EAGLE · طبعة قدام وورا', 'HUNGRY FOR GLORY': 'HUNGRY FOR GLORY · طبعة قدام وورا', 'IN OUR BLOOD': 'IN OUR BLOOD · طبعة قدام وورا', 'KING OF THE PITCH': 'KING OF THE PITCH · طبعة قدام وورا', 'LAST LINE': 'LAST LINE · طبعة قدام وورا', 'LINE OF FIRE': 'LINE OF FIRE · طبعة قدام وورا', 'LONE WOLF': 'LONE WOLF · طبعة قدام وورا', 'MATCHDAY': 'MATCHDAY · طبعة قدام وورا', 'MATCHDAY LIGHTS': 'MATCHDAY LIGHTS · طبعة قدام وورا', 'NIGHT SHIFT': 'NIGHT SHIFT · طبعة قدام وورا', 'NO DAYS OFF': 'NO DAYS OFF · طبعة قدام وورا', 'OFFSIDE': 'OFFSIDE · طبعة قدام وورا', 'ONE SHOT': 'ONE SHOT · طبعة قدام وورا', 'RAGING BULL': 'RAGING BULL · طبعة قدام وورا', 'RISE AGAIN': 'RISE AGAIN · طبعة قدام وورا', 'SAFE HANDS': 'SAFE HANDS · طبعة قدام وورا', 'SEASON TICKET': 'SEASON TICKET · طبعة قدام وورا', 'STADIUM ROAR': 'STADIUM ROAR · طبعة قدام وورا', 'STORM FRONT': 'STORM FRONT · طبعة قدام وورا', 'SUPER STRIKE': 'SUPER STRIKE · طبعة قدام وورا', 'THE 12TH MAN': 'THE 12TH MAN · طبعة قدام وورا', 'THE CAPTAIN': 'THE CAPTAIN · طبعة قدام وورا', 'THE TERRACES': 'THE TERRACES · طبعة قدام وورا', 'TONIGHT IS OURS': 'TONIGHT IS OURS · طبعة قدام وورا', 'ULTRA': 'ULTRA · طبعة قدام وورا', 'ULTRAS': 'ULTRAS · طبعة قدام وورا', 'VAR CHECK': 'VAR CHECK · طبعة قدام وورا', '90+4': '90+4 · لوجو صغير على الصدر', 'CAIRO LINE': 'CAIRO LINE · لوجو صغير على الصدر', 'DERBY DAY': 'DERBY DAY · لوجو صغير على الصدر', 'EDGE مينيمال - لوجو صغير على الصدر': 'EDGE مينيمال · لوجو صغير على الصدر', 'HALF TIME': 'HALF TIME · لوجو صغير على الصدر', 'KICKOFF': 'KICKOFF · لوجو صغير على الصدر', 'NEXT GOAL': 'NEXT GOAL · لوجو صغير على الصدر', 'تيشيرت EDGE لوجو بس': 'تيشيرت EDGE لوجو صغير على الصدر'}

CAP = "WASHED CAP"  # no print, no qualifier

# The store header logo is an image whose alt text is exactly "EDGE". It is the
# shop's wordmark, not a design, so it must never take a print tier: on the first
# run it did, and every store page carried alt="EDGE · طبعة قدام وورا" next to
# "Edge Store". This puts it back and keeps it back on every later run.
LOGO_BAD = 'alt="EDGE · طبعة قدام وورا"><span>Edge Store</span>'
LOGO_OK = 'alt="EDGE"><span>Edge Store</span>'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    total = 0
    for rel in FILES:
        path = os.path.join(args.root, rel)
        if not os.path.exists(path):
            print("missing: " + rel, file=sys.stderr)
            return 1
        text = open(path, encoding="utf-8").read()
        count = 0
        # Colour-variant alt text: alt="NAME - تيشيرت أسود" carries the design name and
        # then a colour, so a bare-name pattern misses it. Qualify the name inside the
        # alt as well, or a screen reader and an image search cannot tell a 600 tee
        # from a 400 one even though the card can. Runs first, so the plain-name pass
        # below never sees an alt it has already qualified.
        altc = 0
        for old, new in RENAMES.items():
            pat = 'alt="%s - ' % old
            n = text.count(pat)
            if n:
                text = text.replace(pat, 'alt="%s - ' % new)
                altc += n
        if altc:
            print(f"{rel}: {altc} colour-variant alt(s) qualified")
        for old, new in RENAMES.items():
            for pattern in ('data-n="%s"' % old, 'alt="%s"' % old, '>%s<' % old, '"name":"%s"' % old):
                n = text.count(pattern)
                if n:
                    replacement = pattern.replace(old, new, 1)
                    text = text.replace(pattern, replacement)
                    count += n
        logo = text.count(LOGO_BAD)
        if logo:
            text = text.replace(LOGO_BAD, LOGO_OK)
        print(f"{rel}: {count} name occurrence(s) updated" + (f", {logo} logo alt restored" if logo else ""))
        total += count
        if not args.dry_run:
            open(path, "w", encoding="utf-8").write(text)
    print(f"total: {total}" + (" (dry run)" if args.dry_run else ""))
    if not args.dry_run:
        left = []
        for rel in FILES:
            text = open(os.path.join(args.root, rel), encoding="utf-8").read()
            for old in RENAMES:
                if 'data-n="%s"' % old in text or '>%s<' % old in text:
                    left.append(old)
        if left:
            print("still unsuffixed: " + ", ".join(left[:5]), file=sys.stderr)
            return 2
        print("every design name carries its print tier")
        print("next: python3 scripts/build_product_pages.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
