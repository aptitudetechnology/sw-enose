# Schmuker, Bahr & Huerta 2016, "Exploiting plume structure to decode gas source distance using metal-oxide gas sensors": full reading

*Sensors and Actuators B* 235 (2016) 636–646. Read from the arXiv version 1602.01815v2 (author
manuscript R1, 18 May 2016, with supplement), `sources/1602.01815v2.pdf`, obtained by the user.
Read in full on 16 Nov 2026. Not committed: the arXiv licence for this file was not checked.
Code: https://github.com/BioMachineLearning/exploiting_plume_structure (MIT; commit 56bce8d), cloned
to `data/schmuker2016/repo` (gitignored) and read, not run. Reimplemented in `sw_enose/plume.py`.

## What they did

- **Same dataset as ours**: the UCI wind tunnel (Vergara et al. 2013).
- **Task:** predict how far the sensor is from the gas source (0.25–1.45 m, our positions L1–L6),
  by linear regression, separately for each gas. This is not gas identification.
- **Feature:** a "bout count", the number of upward surges in the signal, which they read as
  plume filaments hitting the sensor. Causal filter: Gaussian smoothing (σ 0.3 s), then a
  first difference, then an exponential moving average (half-life 0.4 s). A bout is a stretch
  where the filtered signal rises. Bouts smaller than mean + 3 SD of the bouts in the clean-air
  period are discarded. In the code: the clean-air period ends at the flow-controller onset
  (~20 s), the threshold is pooled over all distances and trials of a gas and sensor, bouts are
  counted over the whole 260 s recording, the smoothing window is trailing (≈1.5 s lag), and the
  signal is raw resistance, so a "bout" is the recovering part of each dip in the derivative.
- **Data used:** mostly board 5 (centre line), one sensor at a time, 20 trials per
  gas × position, mostly heater 6 V and the lowest fan speed; sensor 1 (TGS 2611) dropped for
  artefacts.

## What they found (as reported; not reproduced here)

- Bout count falls with distance. Cross-validated error is 0.18 ± 0.03 m (acetaldehyde, TGS
  2610), against 0.74 m for a spectral feature. It works for every gas, average best-sensor
  error 0.17 m. Combining all 7 sensors helps for 7 of 11 gas folders.
- It holds at all three fan speeds (wind speed should be a regression input) and at 4–6 V.
- Bouts happen at the same moments on different sensors on a board (correlation 0.38 vs 0.20
  scrambled), so they look like real plume events, not sensor noise.
- Cross-wind: the spread of bout counts over repeats is smallest on the centre line.
- The cascaded filter gives the same bouts as deconvolving with a two-exponential sensor
  response (rise 0.1 s, decay 10 s), so it is effectively that deconvolution done cheaply.
- Different filter time constants suit different distances, so they suggest a "filter bank" and
  note that arthropod receptor neurons have one (Park et al. 2014).

## Facts about the dataset we did not know (from the paper; not checked against the files)

- **The 9 boards are spread across the tunnel** at each position; board 5 is the centre line.
  So the 72 "sensors" are 9 cross-wind locations × 8 sensor types, not 72 independent sensors.
  Boards 1–3 and 7–9 see little gas.
- Sensor columns per board: 1 TGS2611, 2 TGS2612, 3 TGS2610, 4 TGS2602, 5–6 TGS2600,
  7–8 TGS2620. Column 1 has jump artefacts, at least on board 5.
- Distances L1–L6: 0.25, 0.50, 0.98, 1.18, 1.40, 1.45 m. L6 is near the tunnel outlet, where the
  plume is distorted.
- Fan set-points correspond to 1500 / 3900 / 5500 rpm and 0.10 / 0.21 / 0.34 m/s (that 000 / 060
  / 100 map to these in that order is ASSUMED).
- Small inconsistencies in the paper: six heater voltages are claimed (the files hold five, 4.0–6.0
  V in 0.5 V steps), and acetaldehyde is listed at 2500 ppm in the methods but 500 ppm in the
  figures.

## Is their result exposed to the leak we found?

**Position is confounded with day, as gas is.** At 5.0 V, each gas's positions were recorded on
their own 1–3 days; only 15 of 126 gas-days hold more than one position (16 Nov 2026, from the
inventory). Their 5-fold cross-validation mixes trials within a position, so a day effect *could*
predict distance.

**But their feature is much less exposed than ours.** A bout count measures fast rises during
gas, not the baseline level. The leak we found is a baseline pattern, and our baseline-relative
features still leaked (0.41–0.45), so "less exposed" is PLAUSIBLE, not shown. The paper has no
negative control: pre-release bouts are only used to set the threshold (pooled over positions,
per gas and sensor).

**Check we can run (UNTESTED):** count bouts in the 0–20 s clean-air window with the same filter
and ask whether they predict distance. They should not. If they do, the distance result carries
a session effect.

## What it means for sw-enose

1. **Question 2 has an obvious first form:** distance decoding from fluctuations, with a
   published baseline (0.17–0.18 m) and open code to compare against. It also matches our
   "emphasise change" hypothesis directly: their filter is a generic high-pass/band-pass on the
   sensor signal.
2. **The generic control already exists.** Their cascaded filter *is* the non-biological
   "emphasise change" stage `temporal-plan.md` asked for. The fair test is whether depression or
   adaptation does better than this filter, not better than raw features.
3. **Time resolution:** their filter works at a 0.3–0.4 s scale. Our loader resamples to 10 Hz
   by default, which is coarse for that; fluctuation features should use 20–50 Hz.
4. **Boards are positions.** Features should be computed per board, and centre-line boards
   treated separately from edge boards. This also matters for the gas classifier: the edge
   boards may carry mostly session signal.
5. **Biological link (lead):** a bank of filters with different time constants, like the
   receptor neurons in Park et al. 2014 (lobster "bursting" ORNs), is a clean biomimetic
   variant to test against a single filter.

## Reproduction and negative controls (16 Nov 2026, `demo_windtunnel_bouts.py`)

Their setting (6.0 V, lowest fan, board 5, sensors 2–8, 5-fold CV over trial blocks), our
reimplementation, decision rules written into the demo first. Chance (predict the mean): 0.45 m.

- **Reproduced.** Acetaldehyde, TGS 2610: RMSE 0.189 ± 0.058 m (paper 0.18 ± 0.03). Best sensor
  per gas, mean over 11 gas folders: 0.190 m (paper ~0.17).
- **The session leak is real here too, but smaller than the signal.** Clean-air resistance level
  alone, same regression and best-sensor choice: mean 0.303 m. So day-to-day drift, which lines
  up with distance because positions were recorded in sequence, gets about a third of the way
  from chance to the bout result.
- **Bout counts beat the leak** by more than 0.05 m for 9 of 11 gases. Not for acetone (bouts
  0.41, level 0.37: neither works; 9 of its 20 L1 recordings have no usable flow onset) or
  ethylene (0.16 vs 0.20).
- **Clean-air bouts** carry little (mean 0.41), except CO_4000 (0.27) and ethylene (0.37): fewer
  clean-air bouts at L1 (about 9 vs 12 elsewhere). Unexplained; possibly gas near the source
  before release.
- **Leave one position out** (predict a distance never trained on): bouts 0.216, level 0.364.
  The bout result survives; the leak shrinks.

**Reading:** the distance result is mostly real, not a session artefact, ESTABLISHED for this
setting. That makes plume fluctuation the part of this dataset that a temporal stage can be
tested on fairly: a stage that "emphasises change" should be compared with their filter here,
with the clean-air level as the leak floor.
