"""The channel's loudness targets, in one place.

Long films and short reels are not the same animal: a ten-minute film is watched on a sofa or a phone
held still, a reel is watched in a feed next to other reels. One target for both means one of them is
always wrong, and on 29 December a film was mastered at -19.5 LUFS against a -14 target that was
itself the wrong target for a long film. Both numbers live here so nobody has to remember which
document said what.

Measured with ffmpeg's ebur128, integrated, on the finished file - never on the filter that made it.
"""
LONG_FILM = -16     # the daily film, the documentaries, anything minutes long on the channel
SHORT_REEL = -14    # reels, shorts, anything that plays inside a feed
TOLERANCE = 1.0     # a file outside target +/- this does not publish
TRUE_PEAK = -1.5    # dBFS ceiling


def target(kind):
    """The integrated target for a film kind, by the names the build already uses."""
    return SHORT_REEL if str(kind).lower() in ("reel", "short", "vertical-reel") else LONG_FILM
