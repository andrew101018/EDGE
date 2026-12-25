#!/bin/bash
# Film 29: voice in, cut out. One command once /downloads/film29/vo/ has B01..B22.mp3.
set -e
cd /downloads/film29/build
echo "== -1/4 rights gate: library + this film's paperwork"
python3 /downloads/edge_rules/check_film.py
echo "== 0/4 geometry gate on all cards"
python3 gate_cards.py
echo "== 1/4 measure voice"
python3 prep_voice.py
echo "== 2/4 render beat clips"
python3 assemble.py
echo "== 3/4 rebuild credits from the beats"
python3 credits.py
echo "== concat + voice + loudnorm"
python3 mux.py
echo "== 4/4 verify"
M=/downloads/film29/build/film29_master.mp4
ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$M"
ffmpeg -v error -i "$M" -af ebur128=framelog=quiet -f null - 2>&1 | tail -12 || true
sha256sum "$M"
echo "master: $M"
