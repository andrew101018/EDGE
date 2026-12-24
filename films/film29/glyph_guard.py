# -*- coding: utf-8 -*-
"""Ask the font which characters it cannot draw, and replace them before drawing.

Why this exists: Noto Kufi Arabic has no glyph for the ASCII colon or the em dash, so a score
line like «سبورتنج تلاتة — بارتيزان تلاتة» drew two empty boxes on screen. Nobody notices in a
preview and everybody notices on a phone. The same face has no Latin, no £ $ → ≠ ÷ · ٬ either.
Hand-listing the bad characters is how the colon got through, so this asks the font itself.

Use in any card or still renderer:

    from glyph_guard import guard
    text, dropped = guard(text, KUFI_BOLD)
    if dropped:
        print('dropped:', dropped)

Stdlib only. It reads the font's cmap directly, so it works on any TTF/OTF, not just this face.
"""
import struct
import sys

# how a character with no glyph is replaced: punctuation that carries meaning becomes the
# Arabic comma, which keeps the shape of the line; anything else becomes a space
REPLACE = {
    ':': '\u060c',      # ،
    '\u061b': '\u060c',  # ؛
    '\u2014': '\u060c',  # —
    '\u2013': '\u060c',  # –
    '-': '\u060c',
    ',': '\u060c',
    '.': '',
}

_CACHE = {}


def _cmap(path):
    """Every codepoint the font maps to a real glyph, read from the file's own cmap table."""
    key = (path,)
    if key in _CACHE:
        return _CACHE[key]
    with open(path, 'rb') as fh:
        data = fh.read()
    num_tables = struct.unpack('>H', data[4:6])[0]
    cmap_off = None
    for i in range(num_tables):
        rec = 12 + i * 16
        tag = data[rec:rec + 4]
        if tag == b'cmap':
            cmap_off = struct.unpack('>I', data[rec + 8:rec + 12])[0]
            break
    if cmap_off is None:
        raise ValueError('no cmap table in %s' % path)
    n = struct.unpack('>H', data[cmap_off + 2:cmap_off + 4])[0]
    covered = set()
    for i in range(n):
        rec = cmap_off + 4 + i * 8
        off = cmap_off + struct.unpack('>I', data[rec + 4:rec + 8])[0]
        fmt = struct.unpack('>H', data[off:off + 2])[0]
        if fmt == 4:
            segx2 = struct.unpack('>H', data[off + 6:off + 8])[0]
            seg = segx2 // 2
            ends = struct.unpack('>%dH' % seg, data[off + 14:off + 14 + segx2])
            starts_off = off + 16 + segx2
            starts = struct.unpack('>%dH' % seg, data[starts_off:starts_off + segx2])
            for s, e in zip(starts, ends):
                if s == 0xFFFF:
                    continue
                covered.update(range(s, e + 1))
        elif fmt == 12:
            ngroups = struct.unpack('>I', data[off + 12:off + 16])[0]
            p = off + 16
            for _ in range(ngroups):
                s, e, _g = struct.unpack('>III', data[p:p + 12])
                covered.update(range(s, min(e, 0x2FFF) + 1))
                p += 12
    _CACHE[key] = covered
    return covered


def missing(path, text):
    """Characters in text the font has no glyph for, in the order they appear."""
    cov = _cmap(path)
    seen = []
    for ch in text:
        if ch in ' \n\t':
            continue
        if ord(ch) not in cov and ch not in seen:
            seen.append(ch)
    return seen


def guard(text, path):
    """Return (safe text, characters replaced). Safe text draws with no empty boxes."""
    if not text:
        return text, ''
    bad = missing(path, text)
    if not bad:
        return text, ''
    out = []
    for ch in text:
        if ch in bad:
            out.append(REPLACE.get(ch, ' '))
        else:
            out.append(ch)
    s = ''.join(out)
    while '\u060c\u060c' in s:
        s = s.replace('\u060c\u060c', '\u060c')
    import re
    s = re.sub(r'\s*\u060c\s*', '\u060c ', s)
    s = ' '.join(s.split()).strip('\u060c ')
    return s, ''.join(bad)


def report(strings, path):
    """Check a list of strings before rendering. Returns [(string, bad chars)] for the ones that fail."""
    out = []
    for s in strings:
        bad = missing(path, s)
        if bad:
            out.append((s, ''.join(bad)))
    return out


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print('usage: glyph_guard.py <font.ttf> <text> [...]')
        raise SystemExit(2)
    font = sys.argv[1]
    for t in sys.argv[2:]:
        safe, dropped = guard(t, font)
        print('%r -> %r%s' % (t, safe, '   dropped: ' + repr(dropped) if dropped else ''))
