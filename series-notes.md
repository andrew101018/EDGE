# خطوط — series notes

Working notes for the EDGE tactics series. Facts about the format, the rules we hold to, and what each episode taught.

## Format

- Name: خطوط. Three-line structure per clip: the idea, the moment, the rule.
- Cadence: Monday / Wednesday / Friday, 8 PM. Evergreen clip by default; swap to a current match when one has a checkable moment.
- Length 30-45s, vertical 1080x1920, 30fps, EDGE logo on every frame, Arabic labels of three words or fewer.
- Voice: Sadachbia (the user's pick). Rasalgethi is out.
- Rendering: no footage, ever. The diagram is drawn in the renderer from a per-match manifest. plus90 is a reference for the format, not a source of frames.
- Never publish before Asr. Applies to every platform, every day.

## Rules that do not bend

- One tactical idea per clip, grounded in a real match, with the match named on screen.
- Every fact checked against the club's own match report plus a second source before the manifest is written. The hook card asks the question the script answers.
- When the diagram reconstructs rather than records, the clip carries «محاكاة تكتيكية». A reconstruction is never presented as footage of what happened.
- A score line reads home team first, in Arabic order: club, its score, dash, the other score, the other club.
- The first second must move. A hook that sits in a corner over an empty pitch is a black rectangle on a phone.

## Gate before publish

No episode publishes until someone who did not render it has read the exported frames at full size, not the strip and not the timeline. Look for three things: a label clipped or hanging off the card edge, two texts overlapping, and a score that can be read backwards. The renderer's own author misses these — ep1 v3 went through four rounds of self-checking and a different reader found four faults in one pass, then a fifth that was on no one's list. This is a gate, not a lesson: it runs on every episode, before the slot.

## Pipeline

1. Pick the moment, collect the sources, write the manifest (facts.match, facts.sources, hook lines, beats).
2. `render_manifest.py` validates the manifest, then renders. The frozen renderer stays as the reference for byte-identical frames.
3. Build the narration, mux, check the master by hash, cut the frame strip, publish.

## What ep1 taught

- **No club identity is the big one.** Two sets of anonymous circles force the viewer to take the caption's word for which eleven is which. Ep2 needs colour, a shirt number, a shape that reads as the team it is. Until then it is a good diagram, not EDGE covering a match.
- The space-behind-the-line band reads muddy as a flat slab. It dulls the pitch under it.
- Markers that only slide have no punch. The moment the pass is played needs acceleration.
- Score chips are a real risk: numbers between two Arabic club names can be read backwards. Put the clubs outside.
- The intro must fade out, not linger into the next beat, or the hook collides with the score chip.
