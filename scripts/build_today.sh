#!/bin/sh
# Build today's film from the line, not from a copy of it.
#
#   scripts/build_today.sh <episode.json> <out/master_YYYYMMDD.mp4> [build_film.py args...]
#
# It does four things in this order, and any failure stops it:
#   1. fetch origin main and fast-forward this checkout to it, so the build runs main's bytes;
#   2. build_guard.py refuses if the checkout is not main or if a file that shapes the film is
#      uncommitted, and writes the provenance next to the master;
#   3. build_film.py draws the film;
#   4. the provenance file sits beside the master so the release can carry it: a film whose line
#      cannot be named is a film nobody can reproduce.
set -e

if [ $# -lt 2 ]; then
  sed -n '2,10p' "$0"
  exit 2
fi

episode=$1
master=$2
shift 2

repo=$(cd "$(dirname "$0")/.." && pwd)
outdir=$(dirname "$master")
mkdir -p "$outdir"

echo "line: fetching origin main"
git -C "$repo" fetch --quiet origin main
branch=$(git -C "$repo" rev-parse --abbrev-ref HEAD)
if [ "$branch" != "main" ]; then
  echo "NOT_ON_MAIN the checkout is on '$branch'; the line builds from main. Refusing." >&2
  exit 1
fi
git -C "$repo" merge --ff-only --quiet origin/main

echo "line: guard"
python3 "$repo/scripts/build_guard.py" --repo "$repo" --out "$outdir/build_provenance.json"

echo "line: build"
python3 "$repo/scripts/build_film.py" "$episode" "$master" "$@"

echo "line: provenance written to $outdir/build_provenance.json"
