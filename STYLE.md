# EDGE style floor

Rules that come from a real failure, not from taste.

## Typography floor

- Reader-facing copy is 13px or larger at default zoom: card descriptions, captions, table cells, helper lines. A heading may be larger; nothing that carries meaning may be smaller.
- Never set description or body copy in dim grey on a dark card. On the dark surfaces (#0b0d10, #11141a) use #cfc9bf or lighter.
- Prices and accent lines follow the same floor.
- Check from rendered pixels, not from the stylesheet: read the computed font-size and colour on the live page, then look at a screenshot at 1x and at 2x before calling it done.

## Why this exists

On 13 December 2026 the round page store strip set its four card descriptions at 11.5px in dim grey. The copy was correct, but a reader reported the Arabic as mangled: "فلام إيدج كئ استردام" where the page actually said "فيلم إيدج عن أمستردام". The words were fine; the size and contrast were not. The fix was 0.84em (13.4px), colour #cfc9bf, line-height 1.65.

A page can be entirely correct and still look broken, and the reader blames the site, not the font size.

## Digits

Latin digits everywhere. No Arabic sentence carries a hyphenated score pair: in prose write "4 مقابل 3", keep bare pairs for table cells and heads only, and write odds in words.

Any tool that puts a number or a range into Arabic text must wrap every shape that flips, not only the two that were measured: scores (4-3, 10-0, with a hyphen or an en dash), minutes (57-60), seasons (1995-96, 2003/04), dates (10-16 فبراير), clocks (21:30), percentages (68-32%) and ratios. The wrapper is `<bdi dir="ltr" style="white-space:nowrap">`. The rule is checked on the built page, not in the code: `python3 scripts/check_bidi_numbers.py` walks every file in `articles/` and fails on any shape still sitting loose in Arabic prose. A page with a real finding gets fixed in its builder or its source, never in the generated HTML.
