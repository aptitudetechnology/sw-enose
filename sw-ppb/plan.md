# sw-ppb, plan: can a sensor array resolve clinical breath concentrations?

Written 18 Nov 2026, revised 4 Dec 2026 after model-free data audit of UCI Drift and MIUN
Sulfur (before any code exists for this question). Writing it first means the counting rules
below cannot be relaxed once a number disappoints.

A sub-project of sw-enose, not a separate repository: it uses sw-enose's sensor datasets, its
Henry's-law constants and its breath concentrations, and it answers a question about sw-enose's
own applied end. It is kept in its own folder because the plan, module and demos belong
together; sw-enose's root-level plans (`receptor-prediction-plan.md`, `temporal-plan.md`) are
the precedent for the document, not for the layout.

## The question

**Can a metal-oxide sensor array, modelled in software from public data, resolve the
concentration differences a breath diagnosis depends on — and if not, where does it stop?**

The clinical numbers, from `data/breath_vsc/thresholds_ppb.csv`: healthy controls average about
63 ppb hydrogen sulfide, tongue-coating halitosis medians about 188 ppb, with diagnostic
cutoffs from 8 to 112 ppb across the three gases. So the task is to tell roughly a **3×
concentration ratio** of one sulfur compound apart from two chemically similar ones.

## Scope: a limits analysis, not a device emulation

This project does **not** model the OralChroma or any other commercial instrument. Their sensor
response curves and column chemistry are proprietary and incompletely published, so emulating
one would mean inventing its internals. What is modelled is the physics and statistics of the
**class** of instrument, against data that carries true concentrations.

Entirely in software. No hardware is bought, and no claim is made that would require it.

## Rule 7, the one this project adds

Six rules are inherited (below). This is the new one, and it governs every conclusion here:

> **A negative transfers downward; a positive does not transfer upward.** Public data covers
> 2–25 ppm. The diagnosis needs 8–112 ppb, 18 to 250 times lower, where response is weaker and
> noise relatively larger. If an array cannot resolve a 3× ratio at 25 ppm, it certainly cannot
> at 100 ppb, and that conclusion is valid. If it can, **nothing follows** about ppb
> performance. No figure measured at ppm may be quoted as a ppb capability.

So this project can **close** the breath-diagnostic direction cheaply and **cannot** confirm
it. A pass means "not yet ruled out", never "feasible". That is stated now so a pass cannot be
read as a success later.

## The inherited rules

1. **Count distinct measurements, concentrations and gases — never rows.** MIUN's 132 exposures
   are sampled per second; the exposure count is the sample size, not the row count.
2. **Establish the floor before the model.** For concentration regression the floor is
   predicting each gas's mean concentration with no sensor information at all. A model that
   does not beat that has learned nothing about the gas.
3. **Hold out by time, not at random.** Sensors age, so the grouping variable here is the
   batch, as sw-enose's own drift demos already do. A random split over 36 months of recordings
   would put a sensor's neighbouring measurements on both sides and flatter every model.
4. **Fix the bar before the run,** in writing, including what counts as failure.
5. **Negative results are results,** recorded with the same care and in the same files.
6. **Provenance on every number**, measured or modelled, with its source.

## Data, all already fetched by sw-enose

Verified present on 18 Nov 2026:

| Source | What it gives | Concentration ground truth |
|---|---|---|
| `data/uci_drift/raw/batch*.dat` | 16 metal-oxide sensors, 6 gases, 13,910 measurements, 10 batches over 36 months, 8 features per sensor | **yes** — `gas;concentration`. **Audit catches (4 Dec 2026):** Gas 6 is absent from 3 of 10 batches; every gas has at least one batch with only 1 distinct concentration; and Batch 1 vs Batch 10 concentration ranges do not match (e.g. Gas 1 `[10, 275]` vs `[2.5, 250]`, Gas 5 `[25, 500]` vs `[50, 1000]`, Gas 6 `[5, 75]` vs `[1, 100]` ppm). |
| `data/miun_sulfur/DATASET01.csv` | 4 sensors, H₂S and CH₃SH, 132 exposures (76 Gas 1, 56 Gas 2) across 19 distinct concentrations in 2–25 ppm | **yes** — `True_concentration[ppm]`, `Humidity[%]`, `Temperature[C]`. **Audit catches (4 Dec 2026):** total span is only **~7.5 days** (651,730 s, not multi-month drift); 1 row has `Labels == 0` disagreeing with `True_concentration == 0` (must be cleaned cleanly in the loader); and sensor columns are reported as `Sensor1[ppm]`..`Sensor4[ppm]` (already factory-calibrated to ppm, not raw resistance — recorded under Rule 6). |
| `data/breath_vsc/thresholds_ppb.csv` | clinical cutoffs and ceilings for the three breath gases | the target to be reached |
| `data/henry/sander_v5_subset.csv` | Henry's-law constants | air-to-liquid partitioning |
| `data/thresholds/` | human detection thresholds (Abraham, sulfur, acids) | for comparison with instrument limits |

**Licences must be settled before any figure is published.** The UCI drift page states CC BY 4.0
*and* "exclusively for research purposes. Commercial purposes are fully excluded" — a
contradiction sw-enose has already recorded in `sw_enose/sensors.py`. The MIUN dataset's terms
have not been checked here and must be, with absence recorded as "not stated".

## What sw-enose has already established, and must not be redone

- **Drift, three times over**: `demo_drift.py` (held out by time, protocols A and B),
  `demo_drift_mechanisms.py` (which ingredient of Olsen normalisation carries the gain, and what
  else compensates drift) and `demo_drift_calibration.py` (correction from a few labelled
  reference samples, as an instrument is recalibrated with calibration gas).
- **All of that work is classification** — *which gas is this?* This project asks *how much?*,
  which is regression, and nobody has asked it.
- **The concentration gap is already documented**: the only public sulfur sensor dataset runs
  18–250× above the diagnostic cutoffs, so `demo_sulfur.py` is a gas-discrimination result and
  sw-enose does not claim otherwise.
- **The best-of-7-sensors inflation** found in the wind-tunnel demos, since corrected. Any
  statistic here that takes a maximum over sensors, gases or settings inherits that bias and is
  forbidden; comparisons are made against one named comparator at a time.

## Milestone 1: can a 3× ratio be resolved at all?

No new physics model yet. The question is whether the data supports the project before one is
built.

1. **The counting.** Per gas: how many distinct concentrations, their range, how many
   measurements at the lowest decade present, and how that is distributed across the 10 time
   batches. If the low decade is empty, every later conclusion is an extrapolation and the plan
   says so.
2. **The floor (rule 2).** Relative error of predicting each gas's mean concentration with no
   sensor information, within batch and across batches.
3. **Quantification within a batch.** Predict concentration from sensor features, scored as
   **relative** error (and log-ratio error $|\log(\hat{c}/c)|$), because resolving a ratio needs
   relative precision. Only batches with **≥ 3 distinct concentrations** for that gas are scored
   (skipping single-concentration batches explicitly and counting them). Plain comparators
   only, on features standardised with training statistics: nearest neighbour, linear
   regression on log concentration, gradient boosting. No tuning.
4. **The decisive statistic.** The **smallest concentration ratio distinguishable at 95%
   confidence**, computed from the within-gas spread of log-concentration prediction residuals
   ($\exp(2 \times 1.96\,\sigma_{\log})$ for two-sample separation, plus empirical 95th-percentile
   pair-separation check so heavy tails are not masked by Gaussian assumptions). This is the
   number the whole project turns on, because the diagnosis needs about 3×.
5. **Degradation with time (support-matched).** The same statistic trained on batch 1 and
   tested on batches 2–10 — **restricted to each test batch's measurements inside Batch 1's
   `[min, max]` concentration range** for that gas (reported alongside full-range figures).
   Without support matching, kNN and gradient boosting clip flat outside Batch 1's range and
   conflate concentration-range shift with sensor drift. On MIUN (7.5-day span), chronological
   hold-out is labelled **short-term repeatability/drift**, never equated to 36-month aging.
6. **Humidity and temperature.** MIUN records both. How much of the apparent concentration error
   they explain, since breath is saturated and warm while calibration is neither.

Every result reports the concentration range it was measured over, and rule 7 forbids
restating it as a ppb figure.

## Decision rule for proceeding

- **Closed.** If a 3× ratio cannot be resolved at 95% confidence **within a single batch, at
  the highest concentrations available**, then this class of array cannot support the
  diagnosis and the direction is closed. By rule 7 that conclusion is valid, and it is the
  project's result.
- **Not ruled out.** If it can, record the ratio achieved, the range it holds over, and how
  fast drift destroys it. The next step would then require measurement at breath
  concentrations, which is hardware, and that decision gets its own document.
- **Inconclusive.** If the data cannot support the statistic — too few concentrations per gas,
  or none in the relevant decade — that is reported as a finding about the public data rather
  than about instruments.

## Expectation, stated in advance

**That drift dominates and the low decade is missing.** Specifically: that relative precision
will be adequate at the top of the range and poor at the bottom; that a model trained on batch 1
will lose the 3× resolution within a few batches without recalibration; and that the public data
contains little or nothing in the hundreds-of-ppb decade, so the honest outcome is a bound plus
a statement that confirming feasibility requires measurement nobody has published.

If instead a 3× ratio survives drift comfortably, that is a surprise worth reporting and still
does not make the ppb case.

## Deliverables

- `sw_ppb/` as an importable module, demos as callers, copying sw-enose's conventions. Shared
  evaluation machinery is copied with its origin noted in each docstring, never imported across
  projects.
- `demo_ppb_resolution.py`, printing the counts, the floor, the resolvable ratio and its decay
  with time.
- A results section appended to this file, written whether or not it is encouraging.

## Open for review before this is committed

1. **The 3× target.** Taken from healthy 63 ppb against halitosis 188 ppb for H₂S. The
   cutoff-based framing would be stricter — 8 ppb for dimethyl sulfide against a clinical
   maximum of 679 ppb is a much wider dynamic range than a single ratio captures.
2. **95% confidence for the resolvable ratio**, and computing it from within-gas prediction
   spread rather than from a formal detection-limit definition such as 3σ over blank.
3. **Whether UCI's six gases are informative at all**, since none is a sulfur compound. The
   transfer argument is that resolution is a property of the array and the signal-to-noise, not
   of the analyte — which is an assumption, and should perhaps be a measurement instead.
4. **Whether MIUN's 132 exposures are enough** to estimate a ratio at 95% confidence once held
   out by time.
