# card-rules.md — the one card file

This is the only card-rules file. It lives at `shared/card-rules.md` in the EDGE repo, and that path
is the only one: a copy anywhere else is wrong. The copy the build reads is the copy that gets
committed - **one file, one place**. The files it replaces
(`edge_rules/CARD_RULE.md`, `edge_tashkeel/CARDS_RULE.md`) are deleted, 29 Dec 2026. The photograph
rules below were held separately in `shared/card-rules.md` until the same day; they are merged here
so no lane can hold one half and believe it holds the whole.

**Every lane reads this file, as a file, before any build — not the rules as messages.** A lane that
cannot find `card-rules.md` says so and **does not build**. It does not read an old copy, and it does
not carry on.

**Merged 29 December 2026 from four divergent copies.** Three lanes held three different files under
this name, each believing it held the whole; a fourth rule set lived only in one lane's head. Every
rule below carries the fault that produced it, because a rule without its reason gets ignored by the
next person who finds it inconvenient.

    /downloads/edge_rules/card-rules.md              # the copy the build reads
    shared/card-rules.md in andrew101018/EDGE        # the canonical copy, same content

---

## The film as a whole

**Hold the open.** One picture, held still, the title inside it. No black, no silent ident, no
separate title card. The stillness is the choice, not an oversight. (Corrected 29 Dec: this rule
first read «open on movement», which contradicted Andrew's own instruction — «الافتتاحية صورة واحدة
ممسوكة، العنوان جوّاها، بتثبت مش بتدفع». His instruction wins.)

**The stillness has a number, and the number belongs to the frame rate.** The first and last frame
of the opening card must differ by no more than the limit for the film's frame rate:

| fps | limit |
| --- | --- |
| 24 | 0.5 |
| 25 | 0.5 |
| 30 | 1.0 |

**A rate that is not in this table fails the build** with `fps not measured`, and it does not take
the nearest row. The limit is an encoder noise floor, and a floor is measured per rate, not
interpolated: the same still opening read **0.034 at 25 fps** and **0.59 at 30 fps** - seventeen
times the noise for the same picture - while a card that really pushes read **15.7**. A new rate is a
new measurement before it is a new row. Numbers measured on 31 December 2026 on the year film
(`SMh-oxQFyKE`); the 24 fps row is the same floor as 25 until the film lanes measure their own.

**A real photograph at least every ten cards.** Measure the longest run of cards with no photograph
behind them. Five is acceptable at the top of an episode where no archive exists; ten is a slideshow.

**Every card moves.** No card sits still on screen, however small the movement.

**Movement is measured, not declared.** A beat can carry a movement flag and still look frozen:
if every beat restarts the same push from the same framing, the picture jumps back at every cut and
the run reads as one still image. Measure the first frame of each beat against the first frame of the
one before it (`measure_motion.py`), and treat identical framing as a failure however the code is
written. Measured on the 1955-56 teaser: consecutive score beats differed by 1.19 and 1.11 with a
movement flag on every beat, and by 32.4 and 29.7 once the movement was cycled. Present in the code
is not present on the screen.

## Cutting on the beat, not on silence (29 Dec 2026)

The old line — «قطع على الموسيقى» — is retired. **No EDGE film had music, not once**, so a rule that
asks for a cut on the music asks for something that does not exist, and every lane passes it by
ignoring it. A rule nobody can follow is worse than no rule.

> «القطع على نبضة، مش على الصمت. الشبكة ٩٠ BPM ثابتة افتراضيًا، وكل قطع وكل ظهور كارت بيقع على
> النبضة. ولما يبقى فيه تراك، التراك بيتختار الأول والشبكة بتتقاس منه — مش العكس.»

**The grid is 90 BPM by default. When a track exists, the track is chosen first and the grid is
measured off it — not the other way round.** Two cases, and both are correct:

**1. No track** — the state of every film until today. The grid is **90 BPM, fixed**, and the cuts
and the voice are set to it. Cutting on a beat with no music at all works; that is the default.

**2. A track exists.** The track comes first, its tempo is measured, and the picture is cut on that
beat. If the picture was cut before the track was chosen, the grid is ink on paper: the cut cannot
be on a beat it was never measured against.

What is never allowed is a track chosen after the picture was cut, or a grid imposed on a track that
is not on it. **The snapping stage takes the grid as an input; it does not assume one.** No track
means 90. A track means the measured BPM.

The UCL teaser is the proof, measured 29 Dec: its picture was cut first and the music was laid on
afterwards, and **3 of 16 cuts landed on the beat, with a median error of 199 ms.** Same grid, same
90 BPM, and it still missed, because the picture was already cut. The 90 BPM bed
(`/downloads/bed_112-34300631.wav`, 112 s, -17.2 LUFS, beat phase constant from 20 s to 110 s) is a
ready asset and is not used until main says so.

**Every track is logged in `MUSIC_PROVENANCE.md` before the mix, not after.** Origin, file, duration,
measured BPM, and the film it went into. No track enters a film without a line.

## Photographs

**A photograph must show the place the line names.** If the line says Belgrade and the frame is a
Budapest crowd, the frame is a lie the viewer cannot check. Either the photograph shows what the line
describes, or the beat becomes a card, or the beat goes. Never a stand-in from somewhere else, and
never a caption that renames it. The credit naming the real place does not repair this: the viewer
sees the frame, not the credit.

**The series is monochrome unless colour is asked for.** Archive is mono, cards are navy. One colour
photograph inside a mono film reads as a mistake, not as a choice. The builder converts every
photograph to mono unless the manifest asks for colour on purpose (`"colour": true` on the beat).

**Cards are punctuation, not substance.** Count the beats that sit on a real photograph, not the
beats that carry a credit: a photograph that needs no attribution still counts as a photograph.
Public-domain and CC0 images are the reason a count of credit lines understates how much real
material a film has.

**Never let a caption claim a year the photograph does not have.** A caption on a 1953 photograph
reading 1956 is a false claim in the frame itself, and worse than no caption. If the year is
uncertain, the caption carries the place and nothing else, and the credit carries the date.

## Digits

Every number drawn on a card goes through `western_digits.py` first: chapter counters, minutes,
scores, dates. Arabic-Indic and extended Arabic-Indic both map to 0-9.

    from western_digits import western
    head = western(head)

Narration is not touched: it is spoken and spells its numbers out. The same rule applies to subtitle
cue text. Film 29 keeps its Arabic-Indic card labels because it is not being re-rendered: a recorded
exception, not a precedent. The FPL reel was rebuilt with Western digits on 29 Dec for consistency
with the two films on the channel that night, not because of a quoted instruction.

**LRM before every number applies the moment a card carries digits as text.** It does not apply to a
score bug that draws digits as pixels.

**Three numeral systems on one card is the tell.** A card carrying «٢٨ ديسمبر», «الجولة 13» and
«1-0» at once is one card with three conventions. Converting everything to Arabic-Indic is the wrong
repair: it treats a bidi problem as a translation problem.

## The safe box

**96 px on every side of a 1920x1080 card.** The headline is fitted to the largest size that fits
inside frame-minus-96, not the largest that fits the frame: text that touches the edge reads as
cropped even when it is not, and on a phone the edge is where the platform's own chrome sits. The
flame sits inside the same margin.

## Space for the burned-in subtitles

The subtitle block is two lines at 34 px with a 36 px bottom margin, so it occupies roughly the
bottom 130 px of the 1080 frame and grows upward. A card's lowest element — label plate, rule,
credit — stays above y=900 of 1080. **The band card is the named exception: its band is the subtitle
itself, and the film carries no separate subtitle track, so the space reserved for burned-in subtitles
is not space this card can give up.** The deviation is recorded on the card, not left implicit.

## The mark

Every beat carries the EDGE mark, per Andrew's standing instruction. On a card that is
`mark_card.png`; `logo_overlay.png` has a black disc baked in and shows as a blob on navy. On a
photograph the disc is right and `logo_overlay.png` is the one to use.

**Check it on the first frame of every clip, not the middle.** 19 clips in the Germany master
carried no mark at all and were found only by opening a frame from the head of each one, 29 Dec.

## Weight band

- **280 to 420 pixels** of block height for any card whose content is a number or a short phrase.
- A card whose content is **one word**, or **one full sentence**, deliberately sits **below** the
  band. The rule exists to stop an empty card, not to force every card to be a poster.
- The block is centred vertically in the frame.

## Hierarchy

- **Kicker = the name**, fixed at 34 px on every card, because it is a signpost that runs across the
  whole film and stops being one if it changes size. Name appears once, never twice.
- **The big orange line is figures only.** No unit, no currency.
- **The white line under it carries the unit and the currency.**
- **The period sticks to the number**, not to the kicker.
- A card with no big number grows its own line size, not empty space.

## Glyphs

Noto Kufi Arabic has no `+ − → ≠ ÷ ·` glyphs and **no ASCII period, colon, comma or parenthesis**;
they render as empty boxes. Noto Sans Arabic carries the whole set and is the face for anything with
punctuation; Latin (the EDGE wordmark) is DejaVu. Check the rendered PNG, never the string in the
code, and refuse to render if a character is missing from the face that will draw it.

**An em dash is the one that keeps coming back.** `—` is not in Kufi either, and a label written
«أبها — آخر الجدول» stops the draw (2 January: ten of a fifty-one-beat film carried one, and the
cards were rendered before the voice arrived only because the film was rehearsed card by card).
The writer's rule, so nobody spends a build on it: **no `—`, `:` or `;` in any card field.** Use «،»
between two ideas, or split them into two fields — `context` beside a number, two `lines` in a
pattern — because a dash is a sentence that was not decided.

## Numbers

Every figure on a card must also be spoken in the script, in the same form. `card_numbers.py` reads
the card text and the spoken lines, turns both into values, and fails on any card figure the voice
never says. Season labels («موسم ٧٤ و٧٥») are named exceptions.

**Any number-dash-number is wrapped in an LTR isolate when it is drawn** — a score, a date range, a
ratio — in the card system itself, not by hand in the copy. Arabic bidi reorders a run like «0-2»
inside an Arabic line and the frame comes out «2-0»: the film says the wrong team won. The text in
the file reads correctly, so no text check can catch it. **The only check is the frame.** A card with
spaces around the dash survived and one without them flipped, so the fix is not spacing — it is the
isolate at draw time (U+2066 … U+2069), applied once in the renderer.

**The voice is authoritative for any number.** If a title or body states a different figure from the
one the narration says, the card is what is wrong, not the voice.

**No phrase of five or more words may appear in two text elements on one card.** Title, body and band
are read in order, and any repeat reads as a stutter.

**Two identical Arabic letters in a row is a report, not a gate.** Measured on the two scripts that exist: 37 hits in the 1955-56 episode and 8 in the teaser, every one of them grammatical — «اللي»، «للدول»، «وولفرهامبتون»، «بسبب»، «تتفرج» — and not one a typo. A gate that cries 37 times over clean Arabic teaches people to wave it through, which is exactly what happened with the music rule. So every build prints the count and the pairs for review and stops nothing. The thing that would actually catch a typo is a dictionary that knows the word, not a regex; noted, not built.

## Canvas, type and photographs (merged 29 Dec from the club history lane)

**The canvas is 1920x1080, never 1280.** A film built at 1280 and upscaled is a soft film, and the
defect is invisible on a laptop and obvious on a television. `check_shots.py` reads the canvas from the
shot map and exits 1 on anything else.

**Nothing upscales.** A photograph may shrink; it may never grow. At 1920 the 1050-wide archive tier is
already 1.83x and a single frame can be 2.58x, so a photograph is a native print on black and cards are
the only full-frame elements. `print_window` raises on scale above 1.0.

**A line wider than the frame fails the render.** Type is measured against the safe width before it is
drawn, not clipped afterwards.

**Type never lands on a print without a scrim under it.** The card measures the print and the type
and chooses side-by-side or print-on-top; a caption cannot overlap the photograph it belongs to.
**Text over a photograph is allowed when a scrim sits under the type** — the opening is the named
case: one held photograph with the title inside it and a graded scrim behind the words. That is
Andrew's approved design and this rule exists to protect it, not to forbid it. What is banned is type
dropped straight onto a photograph with nothing between the letters and the image.

**Western digits, and here is the reason in the font itself.** In NotoSansArabic-Black at card size
٤ reads as ٣ and ٧ reads as a V. The copy file may keep Arabic-Indic; `card_system.digits()` converts
at draw time, and the narration keeps the spoken words.

**Latin on a card is set in the Latin face, or it does not go on a card.** The same cmap guard runs
against the face actually used for that line.

**A claim on a card needs a source, exactly as a claim in the description does.** A number, a record or
a claim about another team is either in the fact check or it does not go on a card. «ضد تسعة لاعبين»
came off a card on 29 December for want of a source.

**The credit lives in the description, one line per image: file title, photographer, licence, file
page.** The burned-in credit panel is cropped off every frame, so that line is the image's only
attribution. It is generated from the Commons metadata, never typed by hand.

## Proof

A card is not done until a frame of the finished encode has been opened and looked at: the mark
present, the digits Western, the text inside the frame, and the lowest element clear of the subtitle
band.

---

## Gates — the rules that make the rest of them real

**A silent fallback is a defect.** Any path that substitutes something when the original is missing
must refuse and name the beat. Not produce something and carry on. Every failure of 29 December —
Germany's `cards/G73.jpg` fallback, the 19 unmarked clips, AI03 shipping with no short, Argentina's
script never reaching the voice lane — was this same defect wearing a different coat.

**Every beat records its crop decision, and a default is recorded as a default.** A beat that fell
back to `wide` looks exactly like a beat that chose `wide` unless the record says which it was. The
build writes `crop` and `crop_defaulted` for every beat, and a recorded default is not a decision:
the checker may see it, the reader must see it too.

**Every card needs a spec.** A card with no spec is `PAIRING_FAIL`. A card standing in for a failed
photograph is named as a failure, not as a card.

**Files are the source of truth, not counters.** Before any assembly, count what is on disk and
compare it against the beats required. Short means stop, and name what is missing. A `DONE` counter
that disagrees with the disk is a counter that is lying.

**An asset that exists in one place only does not exist.** And «it's on GitHub» is not a fact until
somebody downloaded it and compared the hash. A draft release is not a copy.

**A manifest is written from the file itself, after it is written, never from notes.** A manifest
describing a file that is not on disk is worse than no manifest.

**Handed over is not received.** A file in one lane's folder is not in another lane's hands until it
is in a message with a recipient named. If a lane has no channel to send on, it says so and names
the file and the recipient — main carries it.

**The gate order is manifest, copy, shot, render.** Any failure stops the build before a frame exists.

**A rejected frame stays in the pairing table with its reason.** A deleted frame is a rediscovery.

