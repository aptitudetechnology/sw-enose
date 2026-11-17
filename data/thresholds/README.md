# Odour detection thresholds

- `acid_thresholds.csv` — the C2–C10 carboxylic acid panel. Primary values are analytically
  verified (Cometto-Muñiz & Abraham 2010, GC-confirmed vapour); secondary values are Nagata's
  triangle-odour-bag compilation.
- `sulfur_thresholds.csv` — ten sulfur compounds transcribed by hand from the Nagata table
  (Japan Ministry of the Environment, Odor Measurement Review).
- `abraham/` — fetched by `scripts/fetch_abraham_thresholds.sh`, gitignored. 268 compounds
  with CIDs and SMILES. See below before using it.

## The units of Abraham's `Log (1/ODT)`, established 17 Nov 2026

The archive states no units, and the paper is paywalled (doi 10.1093/chemse/bjr094; only the
abstract was readable). The units were therefore determined empirically rather than inferred.

The abstract says the work correlates "193 odor detection thresholds, ODTs, obtained by Nagata
using the Japanese triangular bag method". Matching Abraham's values against the Nagata table
by compound name gives **58 compounds agreeing to three decimal places**, among them hydrogen
sulfide (0.00041 ppm → 3.387), dimethyl sulfide (0.0030 → 2.523), valeric acid (0.000037 →
4.432) and propionic acid (0.0057 → 2.244).

**`Log (1/ODT)` is −log₁₀(ODT in ppm).** Converting: `ppb = 1000 × 10 ** −L`.

Compounds that do not match Nagata come from the compilation's other sources; the paper covers
353 thresholds of which 193 are Nagata's.

## What it did and did not give this project

**Did not fill the C3/C5 gap.** sw-enose wanted analytically verified thresholds for propanoic
(C3) and pentanoic (C5) acid. Abraham's entries for both are **the Nagata values already in
`acid_thresholds.csv`**, to four significant figures (5.702 vs 5.7 ppb; 0.03698 vs 0.037). It
is a compilation, not an independent measurement, so those two remain secondary and the gap
stands. C7, C9 and C10 are absent from it entirely.

**Did confirm the hand transcription.** The ten sulfur values in `sulfur_thresholds.csv` were
read by eye from a PDF table. Abraham's independently scraped copy agrees exactly on hydrogen
sulfide, dimethyl sulfide and dimethyl disulfide, so the transcription is sound.

**Did make 268 thresholds machine-readable**, with PubChem CIDs and SMILES, replacing ten
hand-entered rows — and with Abraham solvation descriptors (E, S, A, B, L, V) alongside, which
bear on the unfilled log P and partitioning gap.
