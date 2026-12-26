#!/usr/bin/env python3
"""Prove the structural facts about a rendered film by measuring frames, not by trusting the build.

Three claims are checked on the film itself, at every sample:
  1. The EDGE mark is on screen. The plate's glyph pixels are checked in the frame at the
     plate's box for cream, low-saturation text; the fraction that match is the presence score.
  2. The mark reads. Contrast is measured inside the text block, between the letters and the
     pixels between them (the scrimmed background), because that is what a viewer sees. The
     build's own contrast target is measured on a clip BEFORE the mark is composited, so
     applying that formula to the finished film measures the letters against themselves and
     reports about 1.1 - which is a broken measurement, not a broken mark.
  3. The frame's flatness is measured and reported, but it is NOT a pass/fail criterion. A card
     is a mostly flat field, and so is a shot of sky or a green pitch, so the score cannot tell
     them apart. Reporting it as a verdict would be a check that cannot see its input claiming
     a clean result, which is the failure mode this whole file exists to avoid.

A sample that fails any of the three is named with its timestamp. The report keeps the whole
distribution so a pass can be read as a margin, not as a green tick.

Usage:
  frame_proof.py FILM.mp4 --plate PLATE.png --every 10 [--min-contrast 3.0] [--report OUT.json]
Exit: 0 every sample passed, 1 a sample failed, 2 the film or the plate could not be read.
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image

OX, OY = 24, 805


def rel_lum(rgb):
    c = np.asarray(rgb, dtype=float) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", path], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise SystemExit("CANNOT_READ_DURATION: %s %s" % (path, r.stderr[:200]))


def sample_frames(film, every, outdir):
    pattern = os.path.join(outdir, "f_%05d.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", film,
                    "-vf", "fps=1/%d" % every, pattern], check=True)
    return sorted(os.path.join(outdir, f) for f in os.listdir(outdir) if f.endswith(".png"))


def card_score(rgb):
    """Share of the frame taken by its single largest quantised colour cluster."""
    small = np.asarray(Image.fromarray(rgb).resize((240, 135)), dtype=np.uint8)
    q = (small // 16).astype(np.int32)
    keys = q[..., 0] * 256 + q[..., 1] * 16 + q[..., 2]
    counts = np.bincount(keys.ravel())
    return float(counts.max()) / float(keys.size)


def measure(path, plate_rgba, glyph, ground):
    rgb = np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)
    crop = rgb[OY:OY + plate_rgba.shape[0], OX:OX + plate_rgba.shape[1]]
    if crop.shape[:2] != plate_rgba.shape[:2]:
        raise SystemExit("PLATE_DOES_NOT_FIT_FRAME: crop %s plate %s" % (crop.shape[:2], plate_rgba.shape[:2]))
    px = crop[glyph].astype(np.int16)
    mn, mx = px.min(axis=1), px.max(axis=1)
    present = float(((mn > 140) & ((mx - mn) < 45)).mean())
    lum = rel_lum(crop)
    lg = float(np.percentile(lum[glyph], 90))
    lb = float(np.percentile(lum[ground], 50))
    hi, lo = max(lg, lb), min(lg, lb)
    return present, (hi + 0.05) / (lo + 0.05), card_score(rgb)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--plate", required=True)
    ap.add_argument("--every", type=int, default=10)
    ap.add_argument("--min-contrast", type=float, default=3.0)
    ap.add_argument("--min-present", type=float, default=0.90)
    ap.add_argument("--max-card", type=float, default=0.55)
    ap.add_argument("--report")
    a = ap.parse_args()
    try:
        plate = Image.open(a.plate).convert("RGBA")
    except Exception as e:
        raise SystemExit("CANNOT_READ_PLATE: %s" % e)
    pa = np.asarray(plate)
    glyph = (pa[..., 3] > 200) & (pa[..., :3].min(axis=2) > 180)
    if not glyph.any():
        raise SystemExit("PLATE_HAS_NO_GLYPH: the plate's opaque bright pixels are what the proof measures, and it found none")
    ys, xs = np.nonzero(glyph)
    box = np.zeros_like(glyph)
    box[ys.min():ys.max() + 1, xs.min():xs.max() + 1] = True
    ground = box & ~glyph          # between the letters: the scrimmed background the text sits on
    if not ground.any():
        raise SystemExit("PLATE_HAS_NO_TEXT_BLOCK: no pixels between the letters to measure against")
    dur = duration(a.film)
    with tempfile.TemporaryDirectory(prefix="frameproof-") as tmp:
        frames = sample_frames(a.film, a.every, tmp)
        if not frames:
            raise SystemExit("NO_FRAMES_EXTRACTED")
        rows = []
        for i, f in enumerate(frames):
            t = i * a.every
            present, contrast, card = measure(f, pa, glyph, ground)
            rows.append({"t": t, "present": round(present, 4), "contrast": round(contrast, 3), "card": round(card, 4)})
    fails = [r for r in rows if r["present"] < a.min_present or r["contrast"] < a.min_contrast]
    rep = {
        "film": a.film, "plate": a.plate, "duration_s": round(dur, 1), "sampled_every_s": a.every,
        "samples": len(rows), "min_contrast_required": a.min_contrast,
        "min_contrast_measured": min(r["contrast"] for r in rows),
        "median_contrast_measured": sorted(r["contrast"] for r in rows)[len(rows) // 2],
        "min_present_measured": min(r["present"] for r in rows),
        "max_card_measured": max(r["card"] for r in rows),
        "card_note": "flatness only; a sky or pitch shot scores like a card, so this is a measurement and not a verdict",
        "failing_samples": fails,
        "verdict": "pass" if not fails else "fail",
        "rows": rows,
    }
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
        print("report written to %s" % a.report)
    print("%s: %d samples every %ds | mark present min %.3f | contrast min %.2f median %.2f (need %.1f) | flatness max %.3f (not a verdict)"
          % (a.film, len(rows), a.every, rep["min_present_measured"], rep["min_contrast_measured"],
             rep["median_contrast_measured"], a.min_contrast, rep["max_card_measured"]))
    for r in fails[:20]:
        print("  FAIL t=%ds present=%.3f contrast=%.2f flatness=%.3f" % (r["t"], r["present"], r["contrast"], r["card"]))
    if len(fails) > 20:
        print("  ... %d more" % (len(fails) - 20))
    print("VERDICT:", rep["verdict"].upper())
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
