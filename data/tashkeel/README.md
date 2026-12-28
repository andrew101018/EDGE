# EDGE tashkeel

The Egyptian-Arabic vocaliser used for EDGE narration, and the lexicon behind it.

The lexicon is the asset. mishkal alone cannot do this: it applies fusha rules to Egyptian
speech and rewrites words ("مش" -> "مَشَّ", "اللي" -> "اللَّيَّ"), adds tanwin, ends words with
fusha case vowels, and sometimes drops a leading waw. So the order here is fixed:

1. `lexicon.tsv` decides every word it knows. mishkal never touches those words.
2. Only words the lexicon does not know go to mishkal, and every one of them is reported as a
   REVIEW item in `<word>\t<count>` form.
3. Post-rules on mishkal output: strip tanwin, strip a final fusha case vowel (not after ا/و/ى),
   restore a leading waw mishkal dropped.
4. Foreign names are listed in NAMES and left bare on purpose.

## Run

    python3 vocalise_tsv.py SRC.tsv OUT.tsv [REVIEW.tsv]   # id<TAB>text in, same ids out
    python3 split_long.py OUT.tsv FINAL.tsv                # split lines over 188 typed chars

## The gate

`tashkeel_check.py VOCALISED.tsv UNVOCALISED.tsv` (from the voice lane) must exit 0. It checks
letter equality after stripping marks and folding hamza forms, digits and Latin, and line length.
A split `_1`/`_2` pair must join back to the original line word for word.

## Every correction is a commit

When a word is fixed in `lexicon.tsv`, it is committed in the same breath. The lexicon only
earns its value if it survives.
