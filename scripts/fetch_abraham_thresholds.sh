#!/bin/sh
# Fetch Abraham et al. 2012's compilation of 353 human odour detection thresholds, via Pyrfume,
# into data/thresholds/abraham/ (gitignored). See data/thresholds/README.md for the units,
# which are NOT stated in the archive and were established empirically here.
# Source: Abraham MH, Sanchez-Moreno R, Cometto-Muniz JE, Cain WS, "An Algorithm for 353 Odor
# Detection Thresholds in Humans", Chem Senses (2012), doi 10.1093/chemse/bjr094.
# Archive: pyrfume/pyrfume-data/abraham_2012 (repo MIT; no LICENCE file in the archive itself).
set -e
cd "$(dirname "$0")/.."
mkdir -p data/thresholds/abraham
B=https://raw.githubusercontent.com/pyrfume/pyrfume-data/main/abraham_2012
for f in molecules.csv stimuli.csv behavior.csv manifest.toml; do
  curl -sSL -o "data/thresholds/abraham/$f" "$B/$f"
done
echo "done: data/thresholds/abraham/ (268 compounds; behavior.csv column 'Log (1/ODT)', ODT in ppm)"
