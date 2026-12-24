# The open — hold, then earn the cut

Main, 24 Dec 14:54, correcting the 4.4 s-from-frame-zero rule. Evidence: six channels with real
audiences, frames frozen at 8 s and 45 s; the open is one held composed poster, 30-40 s, voice over
it, title built into the composition. Joseph Vincent's opening poster is the same frame at 8 s and
at 45 s; only the subtitle changes.

## The rule

1. The first shot is one composed image, not a cut sequence. The voice starts on frame zero.
2. It holds until the voice has made its first real point — for a 30 s open, 30 s of one image.
3. The title lives inside that image as part of the composition. It never cuts in as its own card,
   and it never returns.
4. The grid (4.4 s) starts after that first point. It governs the body, not the open.
5. Everything else stands: one element per card, the print inside the frame, no upscale, generated
   material only where the archive is empty, the mark on every beat.

## What it costs and what it demands

- At 145 words a minute, 30 s is ~72 words. The opening paragraph is written to that length and the
  hold is measured off the voiced clip with ffprobe, never estimated.
- The hook moves inside the poster: the headline and the first sentence, landing in the first five
  seconds instead of at a cut near twelve.
- Motion inside the hold is composition motion, not cuts, and **nothing scales**: the print is shown
  at 1:1 and the window travels a few integer pixels across it (the source must be at least the
  window's size, so travel costs no resolution and no resample); the rule draws once; the caption
  fades up on the word; the grain moves. No push, no zoom, no tolerance on the no-upscale gate.
  If that is not enough to stop it reading as a slide, a second print arrives inside the same
  poster on the beat.
- The first cut out of the open lands on a downbeat of the music.
