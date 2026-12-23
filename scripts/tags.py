#!/usr/bin/env python3
"""The single source of the tag line for every EDGE post.

Nothing else composes hashtags. A caption is built by calling tag_line() and
appending it, or by calling with_tags() which does both. The publish gate in
scripts/caption_gate.py refuses a caption whose tag line is missing or appears
more than once, so a hand-typed hashtag either matches this file or fails the run.

Main, 23 Dec 2026, after four posts went out with tags wrong in three different
ways: one place decides the tag line for every platform, and a post that should
carry a tag but does not is a defect, not a harmless inconsistency.
"""

BRAND = "#إيدج"

# Competition tag, keyed by a stable slug rather than by a display name, so a
# rename in the Arabic does not silently drop the tag.
COMPETITION_TAGS = {
    "egyptian-league": "#الدوري_المصري",
    "egyptian-cup": "#كأس_مصر",
    "epl": "#الدوري_الإنجليزي",
    "fpl": "#فانتازي_البريميرليج",
    "laliga": "#الدوري_الإسباني",
    "seriea": "#الدوري_الإيطالي",
    "ucl": "#دوري_أبطال_أوروبا",
    "caf-cl": "#دوري_أبطال_أفريقيا",
    "caf-conf": "#كأس_الكونفدرالية",
    "world-cup": "#كأس_العالم",
    "store": "#Edge_Store",
}

# Piece types that carry the brand tag with no competition tag.
BRAND_ONLY = {"store", "channel", "quiz"}


def tag_line(competition=None, extra=()):
    """Return the tag line for one piece.

    competition: a slug from COMPETITION_TAGS, or None for a brand-only piece.
    extra: additional hashtags, already formatted, appended in order.
    """
    tags = [BRAND]
    if competition:
        try:
            tags.append(COMPETITION_TAGS[competition])
        except KeyError:
            raise KeyError(
                "unknown competition slug %r; add it to COMPETITION_TAGS in scripts/tags.py"
                % (competition,)
            )
    tags.extend(t for t in extra if t)
    # Never emit the same tag twice, whatever the caller asked for.
    seen, out = set(), []
    for t in tags:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return " ".join(out)


def with_tags(body, competition=None, extra=(), sep="\n"):
    """Body plus its tag line, with the body's own trailing tags removed.

    Any hashtags already at the end of body are dropped first, so a caption that
    arrived with tags cannot end up carrying two tag lines.
    """
    return strip_trailing_tags(body).rstrip() + sep + tag_line(competition, extra)


def strip_trailing_tags(text):
    """Remove a trailing run of whitespace-separated hashtags."""
    words = text.rstrip().split(" ")
    while words and words[-1].startswith("#"):
        words.pop()
    return " ".join(words).rstrip()
