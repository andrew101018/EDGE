"""Refuse to draw a character the card font cannot print.

Pillow draws the same .notdef box for every character a face is missing, and the
card then publishes looking plausible with a box where a character should be. On
25 Dec a percent sign typed as ASCII "%" printed a box on the FPL flags card and
the render succeeded. A missing glyph is a corruption of the reader's text, so it
becomes a build error naming the character instead.

The reference is a private-use character, which no card face here has: any
character whose mask is byte-identical to it is missing from the face.
"""

from PIL import Image

NOTDEF = "\ue000"
_mask_cache = {}


def _mask(font, ch):
    """Size and pixels of one glyph, comparable between characters.

    Pillow hands back an ImagingCore on some versions and an Image on others, so
    both shapes are read the way tools/text_shape.py reads them."""
    key = (getattr(font, "path", id(font)), getattr(font, "size", 0), ch)
    got = _mask_cache.get(key)
    if got is None:
        m = font.getmask(ch)
        try:
            got = (m.size, bytes(m))
        except Exception:
            got = (m.size, Image.Image()._new(m).tobytes())
        _mask_cache[key] = got
    return got


def missing(text, font):
    """Characters this face cannot draw, in the order they first appear."""
    ref = _mask(font, NOTDEF)
    return [ch for ch in dict.fromkeys(text or "") if not ch.isspace() and _mask(font, ch) == ref]


def check(text, font, label="card text"):
    """Stop the render if any character in `text` would print as a box."""
    bad = missing(text, font)
    if bad:
        raise SystemExit(
            "refusing to draw: %s carries %r, which this card face cannot print. "
            "Fix the text, or draw that character from a face that has it."
            % (label, "".join(bad)))
