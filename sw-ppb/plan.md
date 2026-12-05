# sw-ppb, plan: can a sensor array resolve clinical breath concentrations?

Written 18 Nov 2026, revised and fixed 5 Dec 2026 before any code ran. Writing it first means
the counting and resolution rules below cannot be relaxed once a number disappoints.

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

**Licences (settled 5 Dec 2026):** The UCI drift page states CC BY 4.0 *and* "exclusively for
research purposes. Commercial purposes are fully excluded" — a contradiction sw-enose already
recorded in `sw_enose/sensors.py`. The MIUN dataset (Hussain 2023, `doi:10.5878/7zs8-5611`,
recorded in `sw_enose/sulfur.py`) is **CC BY 4.0**. Neither archive is vendored.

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
2. **The floor (rule 2).** Log-concentration error and resolvable ratio of predicting each
   gas's training geometric mean concentration ($\exp(\operatorname{mean}(\log c_{\text{train}}))$)
   with no sensor information at all, within batch and across batches (plus, on MIUN, a
   clean-air `pre_features` negative control and a humidity+temperature-only environmental
   floor).
3. **Quantification within a batch (UCI) and leave-one-block-out (MIUN).** Predict $\log c$
   from sensor features, scored as **relative** error (`MdARE`, $\text{RMSE}_{\log}$) and the
   resolvable ratio below. On UCI, only `(gas, batch)` slices with **≥ 3 distinct
   concentrations and ≥ 15 measurements** are scored (skipping sparse/single-concentration
   batches explicitly and counting them), evaluated two ways: (a) 5-fold within-batch CV
   (best-case repeatability at known concentrations) and (b) leave-one-concentration-out CV on
   interior concentrations (calibration-curve interpolation). On MIUN, gases run in 12
   contiguous blocks (`76` CH₃SH across 6 blocks, `56` H₂S across 6 blocks), so evaluation is
   **leave-one-block-out CV** plus a chronological forward split (earlier half of blocks →
   later half). Plain comparators only, on features standardised with training statistics:
   `kNN(k=5)`, `Ridge(alpha=1.0)` on $\log c$, and `HistGradientBoostingRegressor(random_state=0)`.
   No tuning, and every comparator is reported separately (no best-of-N selection).
4. **The decisive statistic.** The **smallest concentration ratio distinguishable at 95%
   confidence ($R_{95}$)** from out-of-fold log-residuals $e_i = \log(\hat{c}_i / c_i)$:
   - **Precision / spread ratio (primary, assumption-free):**
     $R_{95}^{\text{emp}} = \exp\!\big(q_{0.95}(|e_i - e_j|)\big)$, the 95th percentile of
     pairwise residual differences (two concentrations must differ by at least this factor to
     separate at two-sided $\alpha = 0.05$ without assuming Gaussian tails).
   - **Total-error ratio (bias-inclusive):**
     $R_{95}^{\text{tot}} = \exp(1.96\sqrt{2}\,\text{RMSE}_{\log}) = \exp(2.772\,\text{RMSE}_{\log})$,
     reported alongside the **median bias factor** $\exp(\operatorname{median}(e))$ so a
     systematic multiplicative drift bias cannot hide behind low variance.
   This is the number the whole project turns on, because the H₂S diagnosis needs about **3×**.
5. **Degradation with time (support-matched).** The same statistics trained on batch 1 and
   tested on batches 2–10 — **restricted to each test batch's measurements inside Batch 1's
   `[min, max]` concentration range** for that gas (reported alongside full-range figures).
   Without support matching, kNN and gradient boosting clip flat outside Batch 1's range and
   conflate concentration-range shift with sensor drift. On MIUN (7.5-day span), chronological
   hold-out is labelled **short-term repeatability/drift**, never equated to 36-month aging.
6. **Humidity and temperature (MIUN).** Compare (a) `humidity + temperature` alone (environmental
   floor), (b) sensors alone, and (c) sensors + `humidity + temperature` under leave-one-block-out
   CV, plus correlation of sensor-only log-residuals with humidity and temperature.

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

## Review points (resolved 5 Dec 2026 before running)

1. **The 3× target:** kept as the primary decision threshold (healthy 63 ppb vs halitosis
   188 ppb for H₂S), while reporting exact achieved ratios $R_{95}^{\text{emp}}$ and
   $R_{95}^{\text{tot}}$ per gas and model so any stricter cutoff is directly readable.
2. **95% confidence definition:** fixed to the exact two-sample separation factor — primary
   assumption-free empirical $R_{95}^{\text{emp}} = \exp(q_{0.95}(|e_i - e_j|))$ alongside
   bias-inclusive $R_{95}^{\text{tot}} = \exp(1.96\sqrt{2}\,\text{RMSE}_{\log})$ and median
   bias factor.
3. **UCI vs MIUN scope:** reported completely separately; UCI tests 36-month drift on 6
   non-sulfur gases, MIUN tests actual H₂S and CH₃SH (2–25 ppm) over 7.5 days with humidity
   and temperature. Neither is extrapolated across analytes or down to ppb (Rule 7).
4. **MIUN sample size (132 exposures):** evaluated via leave-one-block-out CV (6 blocks per
   gas, zero within-block leakage) plus chronological forward split, with exact exposure counts
   and clean-air negative control printed beside every figure.

---

## Milestone 1 results (5 Dec 2026)

Run once via `python demo_ppb_resolution.py` against commit `4149174` (plan unmodified; full
table in `sw-ppb/reports/01_ppb_resolution.csv`).

### 1. Counting & low-decade check

- **UCI Drift** (16 MOX sensors, 128 features, 13,910 rows, 10 batches over 36 months, ppmv):
  ranges `[1.0, 230]` to `[10.0, 1000]` ppm; eligible within-batch slices (`n ≥ 15` and `≥ 3`
  distinct concentrations): **38 / 60** `(gas, batch)` slices (4–8 batches per gas; Toluene
  absent from batches 3–5).
- **MIUN Sulfur** (4 vendor-ppm sensors, 654,440 1-Hz rows → **132 exposures** over 7.5 days,
  2–25 ppm): `CH3SH` 76 exposures (6 blocks, 19 concentrations, RH 19–51%, T 21.9–24.2 °C);
  `H2S` 56 exposures (6 blocks, 19 concentrations, RH 15–50%, T 22.2–23.2 °C).
- **Low-decade check:** **ZERO measurements in the tested datasets** exist in the clinical
  `8–112 ppb` range (lowest measurement is `1.0 ppm` in UCI Drift and `2.0 ppm` in MIUN — 9×
  to 250× above clinical cutoffs). A follow-up literature check (5 Dec 2026) confirmed newer
  ppb-level MOX benchmarks exist for *non-sulfur* solvents (e.g. UCI GSA-LC, Zhao et al. 2023,
  50–200 ppb across 6 solvents, 5 replicates each, no multi-month drift), while public breath
  sulfur (H₂S/CH₃SH/DMS) sensor datasets still stop at `2–25 ppm`.

### 2. UCI Drift: within-batch resolution (median $R_{95}^{\text{emp}}$ across eligible batches)

| Gas (eligible batches) | Mode | Floor | `ridge` | `knn` | `gbdt` |
|---|---|---:|---:|---:|---:|
| Ethanol (7) | 5-fold / LOCO | 17.27× / 10.96× | **1.31× / 1.92×** | 1.48× / 3.03× | 1.59× / 3.33× |
| Ethylene (6) | 5-fold / LOCO | 17.12× / 7.96× | 2.11× / **1.96×** | **1.26×** / 2.48× | 1.35× / 2.20× |
| Ammonia (7) | 5-fold / LOCO | 5.01× / 4.30× | 1.37× / **1.56×** | 1.54× / 1.99× | **1.31×** / 2.30× |
| Acetaldehyde (6) | 5-fold / LOCO | 13.70× / 4.97× | **1.19× / 1.47×** | 1.80× / 2.12× | 2.35× / 5.12× |
| Acetone (8) | 5-fold / LOCO | 4.51× / 3.84× | **1.24× / 1.32×** | 1.38× / 1.80× | 1.36× / 1.83× |
| Toluene (4) | 5-fold / LOCO | 15.90× / 5.45× | **1.27× / 1.39×** | 1.35× / 2.35× | 1.76× / 2.32× |
| **Median across 6 gases** | **5-fold / LOCO** | **14.8× / 5.2×** | **1.29× / 1.52×** | **1.43× / 2.24×** | **1.48× / 2.31×** |

Within a single freshly calibrated batch at 10–1,000 ppm, the 16-sensor MOX array resolves well
better than 3× (`1.29×` repeatability, `1.52×` leave-one-concentration-out interpolation for
`ridge`, MdARE 3–8%).

### 3. UCI Drift: degradation with time (train Batch 1 → Batches 2–10, support-matched)

| Model | Slices ≤ 3.0× (`R95_tot`) | Batch 2 `R95_tot` range | Batch 10 `R95_tot` range (bias factor) | Failure mechanism |
|---|---:|---|---|---|
| `floor` | 2 / 38 | 3.73× – 15.35× | 3.71× – 20.58× | no sensor signal |
| **`ridge`** | **0 / 38** | 4.52× – 337× | 24.1× – 26,826× (`bias 0.10–0.44`) | linear extrapolation of sensor drift explodes |
| **`gbdt`** | **4 / 38** | 1.98× – 21.8× | 4.02× – 20.58× (`bias 0.40–1.04`) | fails 3× on 5/6 gases even by Batch 2 |
| **`knn`** | **15 / 38** | 1.78× – 4.28× | 2.30× – 14.78× (`bias 0.39–1.08`) | most drift-tolerant, still fails 23/38 slices |

*Support-matching diagnostic (Batch 10 GBDT):* without restricting to Batch 1's `[min, max]`
concentration range, out-of-range clipping inflates Ethanol `4.57× → 12.95×`, Acetone
`4.02× → 8.87×`, and Toluene `12.58× → 69.81×`.

### 4. MIUN Sulfur: actual H₂S & CH₃SH (2–25 ppm, 7.5 days, leave-one-block-out CV)

| Gas | Feature set | Floor (`R95_emp` / `tot`) | `ridge` (`emp` / `tot`) | `knn` (`emp` / `tot`) | `gbdt` (`emp` / `tot`) |
|---|---|---:|---:|---:|---:|
| **CH₃SH** (76 exp, 6 blk) | `sensors` | 7.84× / 7.80× | 13.52× / 11.71× | **3.25× / 3.06×** | 3.41× / 3.38× |
| | `sensors+env` | — | 15.90× / 13.19× | 4.72× / 4.60× | 3.37× / 3.33× |
| | `env_only` (RH+T floor) | — | 8.61× / 8.59× | 8.44× / 8.55× | 8.11× / 7.99× |
| | **`pre_air_ctrl` (neg ctrl)** | — | 4.37× / 4.21× | **3.63× / 3.99×** | 4.24× / 4.28× |
| | `forward_7.5d` (chron) | 6.67× / 6.62× | 889× / 512× | 3.00× / 2.98× | 6.67× / 6.62× |
| **H₂S** (56 exp, 6 blk) | `sensors` | 7.22× / 7.05× | 13.29× / 8.09× | **3.43× / 3.27×** | 5.10× / 5.38× |
| | `sensors+env` | — | 23.07× / 10.95× | 4.03× / 4.14× | 5.07× / 5.21× |
| | `env_only` (RH+T floor) | — | 7.11× / 7.30× | 9.59× / 10.95× | 7.66× / 7.79× |
| | **`pre_air_ctrl` (neg ctrl)** | — | 4.41× / 3.82× | **3.29× / 3.68×** | 4.49× / 4.99× |
| | `forward_7.5d` (chron) | 5.02× / 5.70× | 3.68× / 3.28× | 4.16× / 3.48× | 3.98× / 3.93× |

**Three decisive findings on MIUN:**
1. **Not a single comparator clears 3.0× under leave-one-block-out CV** for either H₂S (best
   `3.27×` total / `3.43×` emp) or CH₃SH (best `3.06×` total / `3.25×` emp), even at 2–25 ppm
   (18–250× above clinical cutoffs).
2. **Negative-control catch (`pre_air_ctrl`):** clean-air features measured *before each gas
   exposure starts* achieve `3.29×` emp (`3.68×` tot) on H₂S and `3.63×` emp (`3.99×` tot) on
   CH₃SH with `knn` — virtually identical to the peak sensor responses (`3.43×` / `3.25×`)!
   That shows sequential exposure carryover in the air baseline accounts for most of MIUN's
   apparent gain over the `7.05×–7.80×` floor.
3. **Humidity & temperature:** `env_only` sits right at the floor (`7.1×–11.0×`), so RH/T do
   not leak concentration directly; however, sensor-only log-residuals correlate noticeably
   with RH on CH₃SH (`r = −0.26` to `−0.31`) and with temperature on H₂S (`r = +0.33` to
   `+0.34`), and adding RH+T to small-sample models did not improve `R95` (even across MIUN's
   mild 15–51% RH lab range, far below saturated warm breath).

### 5. Verdict under Rule 7

- **UCI Drift (16-sensor MOX, non-sulfur, 10–1,000 ppm):** **NOT RULED OUT AT PPM within a
  freshly calibrated batch** (`1.29×–1.52×`), **but uncalibrated sensor aging destroys 3×
  resolution** (`0/38` slices for `ridge`, `4/38` for `gbdt`, `15/38` for `knn`). By Rule 7,
  ppm resolution says **nothing** about 8–112 ppb feasibility.
- **MIUN Sulfur (4 vendor-ppm sensors, actual H₂S & CH₃SH, 2–25 ppm):** **CLOSED for this
  sensor class** — cannot reliably resolve a 3× ratio under block hold-out even at 2–25 ppm,
  and the clean-air negative control (`3.29×–3.63×`) exposes sequential carryover. By Rule 7,
  that negative transfers downward to 8–112 ppb.
- **Overall takeaway:** Confirming breath-concentration (8–112 ppb) feasibility for H₂S,
  CH₃SH, and (CH₃)₂S cannot be done from public datasets (zero data below 1 ppm); any real
  instrument path requires (i) dedicated sub-ppm hardware measurements and (ii) active drift
  recalibration, since uncalibrated MOX regression collapses within batches.
