# Plan: the time-varying pipeline and the wind-tunnel test

Written 16 Nov 2026, before any wind-tunnel data has been inspected for results.

## Why this milestone

On static data the question is answered: the biomimetic stages that help (compression and
normalisation) work equally well in generic form, and the expansion layer does not help on real
sensor data (`demo_drift_mechanisms.py`, `demo_drift_svm.py`). The remaining open question is
time. Synaptic depression and adaptation act on *changes over time*, and on the recorded fly
neurons depression cut the error from 70 to 17 Hz (`demo_depression.py`). The static drift data
has no time course, so it could never show what these stages are for. The wind-tunnel recordings
can.

## The data (UCI 251, Vergara; facts from the UCI page, not yet checked against the files)

- 72 metal-oxide sensors (9 modules × 8), 10 gases, 6 positions downwind of the source (L1
  nearest), 3 fan speeds, heater voltages 4–6 V in 0.5 V steps; recordings of 260 s at 100 Hz;
  plus temperature, humidity, fan and flow channels. Collected December 2010 to April 2012; date
  and time in each file name.
- 7.8 GB zipped text. Read files straight from the zip; do not extract everything.
- The page's licence is CC BY 4.0 but it also says research use only (as with the drift data).
- The page's file count is internally inconsistent (18,000 vs 11 folders × 6 × 300); count the
  files.
- Not on the page: when gas release starts and stops within each recording. Must be found from
  the files (flow-controller channels) or the associated paper, and checked.

## Pitfalls already known (Dennler, van Schaik & Schmuker's critique of Imam & Cleland)

- A single snapshot at a fixed time can be "recognised" before any gas is released, through
  drift and session effects. **Negative control:** a classifier given only the pre-release
  window must score at chance. If it does not, the split is leaking session identity.
- Recognition collapsed when baselines were subtracted and train/test used separate
  repetitions. **Rules:** subtract each recording's own pre-release baseline; never split
  randomly by recording; hold out by date (session), and separately by position and fan speed.

## Questions, fixed now

1. **Early recognition.** Accuracy as a function of time since gas onset, using only data up to
   that time. Hypothesis: stages that emphasise change (depression, adaptation) recognise a gas
   earlier than steady-state features.
2. **Robustness to plume conditions.** Train at some positions or fan speeds, test at others.
   Hypothesis: change-emphasising stages generalise better across turbulence and distance than
   amplitude features do.

Controls, in the style that settled the static question:
- a **generic high-pass filter** (exponential high-pass, matched time constant) as the
  non-biological analogue of depression and adaptation. If it matches them, the conclusion is
  "emphasise change", not "copy the fly";
- **steady-state snapshot features** as the static baseline;
- the **pre-release negative control** above.

Classifiers as before (logistic regression, linear/RBF SVM, 5-NN; tuned inside training data
only; project venv). Decision rules for each question are written into the demo before it runs.

## Architecture

`sw_enose/temporal.py`: a streaming pipeline over (time, channels):
1. front end: subtract the pre-release baseline, scale on training data (ON/OFF as in
   `sensors.py`);
2. optional synaptic depression (`depression.py`, rate form);
3. optional adaptation (stage 3, time constants in seconds);
4. Olsen normalisation at each time step;
5. readout features up to time *t* (current value, running integral).

The static pipeline stays as it is.

## Order of work

1. Inspect the files: column layout, gas-release timing, saturation, missing data, file counts.
   Build a loader that reads from the zip.
2. Tabulate recordings by gas × date × position × heater × fan; write the splits down before
   computing any accuracy.
3. Negative control and static baseline.
4. Temporal stages; questions 1 and 2, with the generic controls.
5. Only then: fold the remaining DM4 items in (depression in the default path, the low peaks).

Compute: 18,000 recordings of 26,000 time steps is large. Start with one heater voltage and a
subset of positions; widen only if results warrant it. GPU (`gpu-to-do.md`) becomes relevant
here, but only if the CPU proves too slow.

## Findings from inspection (16 Nov 2026; no accuracy computed yet)

- Download verified: all 18,151 files pass their CRC check. 107 GB uncompressed; read from zip.
- 18,150 recordings (plus a stray `batch_execution` file). CO_1000 has only 450 recordings on 4
  days; every other gas/concentration folder has 1,500–1,800 on 10–15 days.
- Gas release identical in all 40 recordings sampled: flow on at ~20.2 s, off at ~200.1 s, end at
  260 s. **0–20 s is a clean pre-release baseline.**
- Sampling irregular (≈100 Hz or ≈50 Hz, gaps up to ~1 s); resampled to 10 Hz by time.
- **Gas and day are confounded:** 91 of 111 days hold one gas, 20 hold two. The negative
  control is therefore essential.
- In one recording inspected, only 8% of sensors fell >10% in resistance during gas: responses
  may be weak, especially far downwind.

## Splits, fixed before any accuracy is computed

- **Primary subset:** heater 5.0 V only (3,630 recordings). CO_1000 excluded (4 days only), so
  10 classes, CO meaning CO_4000. Other heater voltages are a later robustness check.
- **Day split (main):** for each gas, sort its recording days; the first 70% of days (rounded
  up) train, the rest test. Every gas appears in both sets; no test day is ever seen in
  training.
- **Position split:** within the day split, train on L1–L3 and test on L4–L6, and the reverse.
- **Fan split:** within the day split, leave one fan set-point out at a time.
- **Negative control:** under the day split, a classifier using only the 0–20 s window (no gas
  yet) must score near chance (0.10). Anything clearly above chance measures day/session leakage
  and is subtracted from how any result is read.
- **Two-gas days:** as a secondary check free of the day confound, compare gases recorded on the
  same day where possible.

## Results: controls and static baseline (16 Nov 2026)

Heater 5.0 V, 3,494 recordings, 10 gases, day split as fixed above. Scripts:
`demo_windtunnel_baseline.py`, `demo_windtunnel_controls.py`, `demo_windtunnel_switch.py`.

| Held-out days (chance 0.10) | logistic | linear SVM | RBF SVM |
|---|---|---|---|
| negative control, 0–20 s (no gas) | 0.706 | 0.732 | 0.788 |
| baselined control, change within 0–20 s | 0.450 | 0.426 | 0.408 |
| snapshot at 90 s, no baseline | 0.760 | 0.792 | 0.798 |
| static, baselined (steady level and peak drop) | 0.542 | 0.583 | 0.596 |

Two-gas days (20 days, 794 recordings, "which of the day's two gases?", chance 0.50): pre-gas
control 0.90–0.92, baselined control 0.88–0.90, snapshot 0.98–0.99, static 0.98–0.99.

- **The negative control fails.** The clean-air window names the gas far above chance across
  days, after baseline subtraction, and within a single day. The Dennler et al. warning applies
  to this dataset in full.
- **Not carry-over.** Each two-gas day ran its gases in two blocks. On the first recording after
  the switch, the pre-gas window points to the *new* gas 0.90 of the time (the previous gas
  0.10).
- **Not logged early gas.** All mass-flow set-points are 0 before 20.2 s; the small flow readings
  (0–3%) look the same either side of a switch.
- **Not the fan.** Every switch goes fan 100 → 0, but so do 237 transitions inside blocks.
- **What happens:** at each switch the clean-air baseline shifts in a direction that matches gas
  B's usual baseline on other days (correlation across sensors, median +0.81, 16 of 20 switches;
  ordinary steps inside a block, +0.00). The shift is only modestly larger than normal
  recording-to-recording steps (median 2.0% vs 1.3%) and does not resemble gas B's response
  (+0.05). So trace gas arriving early is not supported (PLAUSIBLE only: a trace concentration
  need not look like the full response). Some setup change made with each gas, consistent per
  gas across days, is not recorded in the files.

**Consequence for the questions above.** Question 1 (early recognition) cannot be tested
cleanly here: the earliest windows carry the leak, so a time-based stage that looked earlier
could be reading it. Any result must be stated as the gain over the matched pre-gas control
within two-gas days. Question 2 (position and fan generalisation) compares responses during
gas and is less exposed; it is the better next test. Gas-on features still beat their own
controls by a margin (two-gas days 0.98 vs 0.90; held-out days 0.80 vs 0.79 unbaselined, so the
unbaselined snapshot is almost all leak).

## Distance decoding: the clean test (16 Nov 2026)

Schmuker et al. 2016 decode source distance from bout counts on this dataset. Reproduced
(`demo_windtunnel_bouts.py`): 0.19 m vs 0.18 published, chance 0.45. The session leak exists
for distance too (clean-air level alone 0.30 m) but bouts beat it for 9 of 11 gases and survive
holding out a whole position (0.22 vs 0.36). **Question 2 is therefore re-based on distance
decoding**: temporal stages against their cascaded filter (the generic "emphasise change"
control), clean-air level as the leak floor, then generalisation across fan speeds. Notes:
`reports/Schmuker-2016-plume-structure-notes.md`.

## Question 2 answered: depression loses to a one-pole high-pass (17 Nov 2026)

`sw_enose/temporal.py`, `demo_windtunnel_temporal.py`. 1,195 recordings at 6.0 V, fan 000,
board 5, sensors 2-8. Every front end gets the same input (100 Hz, fractional response rising
with gas, common Gaussian smoothing) and is followed by the same bout detection and the same
regression of distance on bout count. Only the middle stage varies. Chance 0.45 m.

| front end | 5-fold | leave-position-out | clean-air bouts |
|---|---|---|---|
| none (smoothed response only) | 0.241 | 0.267 | 0.432 |
| Schmuker diff + EWMA 0.4 s | 0.193 | 0.218 | 0.418 |
| **generic high-pass, tau 0.4 s** | **0.187** | **0.213** | 0.420 |
| generic high-pass, tau 2 s | 0.216 | 0.240 | 0.419 |
| depression, scale 10 Hz | 0.337 | 0.397 | 0.431 |
| depression, scale 30 Hz | 0.340 | 0.399 | 0.430 |
| depression, scale 100 Hz | 0.343 | 0.403 | 0.427 |
| depression, scale 300 Hz | 0.343 | 0.405 | 0.425 |
| leak floor: clean-air level | 0.303 | 0.364 | |

- **The engineered side reproduces.** Schmuker's cascade 0.193 m against 0.189 m in
  `demo_windtunnel_bouts.py`. A plain one-pole high-pass equals it, so the published cascade's
  extra structure buys nothing here.
- **Depression fails rule 1 by a wide margin and is worse than no front end at all**
  (0.397 vs 0.267 m, leave-one-position-out), across a 30-fold sweep of its one free parameter.
  Rule 2's deliberate generosity (tuning on the test data) was not needed.
- **Mechanism, measured not asserted:** depression is a gain control, dividing by recent input,
  so it suppresses the response most where input is strongest, near the source. Median bout
  amplitude L1/L5 is 14.3x under the high-pass but **0.5x** under depression: the near-far
  contrast is not merely compressed but inverted.
- **Negative control passes:** clean-air bout counts predict distance at 0.42-0.43 against
  chance 0.45 for every front end. Schmuker's result does not ride on the session leak either,
  which `reports/Schmuker-2016-plume-structure-notes.md` had left UNTESTED.
- **Scope:** this is about intensity-dependent decoding. It is not evidence against
  normalisation for *identity* tasks, where this project keeps finding it helps. The two tasks
  want opposite things from the same stage, which is itself the most useful thing learned here.

A bug worth recording: the first run clipped the response at zero (a firing rate cannot be
negative), which flattened the clean-air fluctuation that sets the bout threshold and put every
front end at chance, Schmuker's included. The reproduced baseline is what exposed it. Clipping
now happens inside the firing-rate model, after a spontaneous rate is added.

## Robustness check prompted by sw-qsor (17 Nov 2026)

sw-qsor warned (`reports/sw-qsor-update-milestone-4.md`, section 4) that comparing against the
*best of* several noisy baselines biases a margin, having measured a 0.03-0.04 AUC distortion
in their own bar. The M2OR receptor work here is unaffected: its floor is a single quantity per
fold. **The wind-tunnel demos are exposed**, because `best_over_sensors` takes the lowest RMSE
over 7 sensors per gas, for every column including the leak floor.

Recomputed under three selection schemes, leave-one-position-out:

| front end | best of 7 | mean of 7 | sensor 3 alone |
|---|---|---|---|
| none | 0.267 | 0.350 | 0.296 |
| Schmuker cascade | 0.218 | 0.306 | 0.280 |
| **generic high-pass 0.4 s** | **0.213** | **0.302** | **0.277** |
| high-pass 2 s | 0.240 | 0.323 | 0.291 |
| depression (best of 4 scales) | 0.397 | 0.468 | 0.466 |
| leak floor | 0.364 | 0.473 | 0.446 |

Best-of-7 inflates every column by about 0.09, and the ordering is identical under all three.
**The conclusion stands:** the one-pole high-pass leads, depression is far worse than no front
end at all, and depression sits at or below the leak floor. The absolute numbers reported in
this plan are optimistic by roughly 0.09 and should be read as such; the comparisons are not.
