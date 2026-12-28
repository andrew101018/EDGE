# EDGE card rule

Cards are standalone full frames in a film, not overlays. The text block is measured and placed
by `cards5.py`; nothing here is set by eye.

## Weight band

- **280 to 420 pixels** of block height for any card whose content is a number or a short phrase.
- A card whose content is **one word**, or **one full sentence**, deliberately sits **below** the
  band. The rule exists to stop an empty card, not to force every card to be a poster. A single
  word blown up to 250 px reads as shouting, and a whole sentence at that size reads as a label.
- The block is centred vertically in the frame.

## Hierarchy

- **Kicker = the name**, fixed at 34 px on every card, because it is a signpost that runs across
  the whole film and stops being one if it changes size. Name appears once, never twice.
- **The big orange line is figures only.** `١٦٦٫٢`, `٩٨١`. No unit, no currency.
- **The white line under it carries the unit and the currency.** «مليون جنيه استرليني».
- **The period sticks to the number**, not to the kicker: «٢٠١٢ و٢٠١٦ لـ٢٠٢٢», «من ٢٠٠٥ لـ٢٠٢٤».
- A card with no big number grows its own line size, not empty space.

## Glyphs

Noto Kufi Arabic has no `+ − → ≠ ÷ ·` glyphs. They render as empty boxes. Use Arabic connectors
(«و», «لـ») instead of symbols, and check the rendered PNG, never the string in the code.

## Numbers

Every figure on a card must also be spoken in the script, in the same form.
`card_numbers.py` reads the card text and the spoken lines, turns both into values, and fails on
any card figure the voice never says. Season labels («موسم ٧٤ و٧٥») are named exceptions.
