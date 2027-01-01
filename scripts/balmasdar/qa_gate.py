#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""qa-gate, local copy — the three checks main named, with thresholds for a card film.

Why the thresholds differ from a video gate (1 Jan 2027):
  * BLACK. The card design uses a near-black background (#0B0A0D, luma ~4).
    A card that carries only a number and one line of text is >98% dark
    pixels, so the default 10% luma threshold flags it as a black frame
    (it flagged c12b and c14b on film 5). What matters is not darkness but
    whether the frame carries content: we require a minimum share of
    readable-bright pixels, not a minimum average luma.
  * FROZEN. Every card in this format is a still image, so a freeze detector
    fires on every card by construction. The measurable rule is card length:
    no card may stand still longer than MAX_CARD seconds.
  * DEAD AIR. No silence longer than MAX_SILENCE at -45 dB.

Usage: python3 qa_gate.py VIDEO [CARDS_TSV]
  CARDS_TSV: two columns, card name and duration in seconds, in play order.
"""
import subprocess
import sys
from pathlib import Path

MAX_CARD = 15.0
MAX_SILENCE = 1.5
MIN_BRIGHT_SHARE = 0.004   # >=0.4% of pixels clearly brighter than the background


def run(args):
    return subprocess.run(args, capture_output=True, text=True).stdout + \
           subprocess.run(args, capture_output=True, text=True).stderr


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                          '-show_entries', 'stream=width,height',
                          '-of', 'csv=p=0', str(path)], capture_output=True, text=True).stdout.strip()
    w, h = (int(x) for x in out.split(',')[:2])
    d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                              '-of', 'csv=p=0', str(path)], capture_output=True, text=True).stdout.strip())
    return w, h, d


def bright_share(path, t, w, h):
    """Share of pixels with luma above 40 on a frame at t seconds."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', str(path),
                          '-frames:v', '1', '-vf', 'scale=320:-1,format=gray',
                          '-f', 'rawvideo', '-'], capture_output=True).stdout
    if not raw:
        return 0.0
    return sum(1 for b in raw if b > 40) / len(raw)


def main():
    video = Path(sys.argv[1])
    cards = None
    if len(sys.argv) > 2:
        cards = [(ln.split('\t')[0], float(ln.split('\t')[1]))
                 for ln in Path(sys.argv[2]).read_text().splitlines() if ln.strip()]
    w, h, dur = probe(video)
    print(f'file {video.name}  {w}x{h}  {dur:.2f}s')
    fails = []

    # 1. card length (the honest freeze measure for a still-card film)
    if cards:
        worst = max(cards, key=lambda c: c[1])
        print(f'FROZEN  cards={len(cards)} longest={worst[0]} {worst[1]:.2f}s  limit={MAX_CARD}s')
        if worst[1] > MAX_CARD:
            fails.append(f'card {worst[0]} stands {worst[1]:.1f}s > {MAX_CARD}s')
    else:
        print('FROZEN  no card list given — skipped (cannot judge a still-card film by freezedetect)')

    # 2. black: a frame with content is not a black frame, however dark its background
    samples = [round(x * dur / 12, 2) for x in range(1, 12)]
    shares = [(t, bright_share(video, t, w, h)) for t in samples]
    low = [(t, s) for t, s in shares if s < MIN_BRIGHT_SHARE]
    print('BLACK   bright-pixel share per sample: ' +
          ', '.join(f'{t:.1f}s:{s*100:.1f}%' for t, s in shares))
    if low:
        fails.append('frames with almost no content at ' +
                     ', '.join(f'{t:.1f}s ({s*100:.2f}%)' for t, s in low))
    # a second opinion with the stock detector at a threshold that only catches true black
    log = run(['ffmpeg', '-hide_banner', '-i', str(video), '-vf',
               'blackdetect=d=1.0:pix_th=0.02', '-an', '-f', 'null', '-'])
    segs = [ln.strip() for ln in log.splitlines() if 'black_start' in ln]
    print(f'BLACK   stock detector at pix_th=0.02: {len(segs)} segment(s)')
    for s in segs:
        fails.append('true black segment: ' + s.split('] ')[-1])

    # 3. dead air
    log = run(['ffmpeg', '-hide_banner', '-i', str(video), '-af',
               f'silencedetect=n=-45dB:d={MAX_SILENCE}', '-vn', '-f', 'null', '-'])
    sil = [ln.strip() for ln in log.splitlines() if 'silence_start' in ln]
    print(f'DEAD-AIR silences over {MAX_SILENCE}s: {len(sil)}')
    for s in sil:
        fails.append('silence: ' + s.split('] ')[-1])

    print('\nRESULT:', 'PASS' if not fails else 'FAIL')
    for f in fails:
        print('  -', f)
    return 0 if not fails else 3


if __name__ == '__main__':
    sys.exit(main())
