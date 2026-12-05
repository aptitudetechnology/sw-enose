# sw-ppb, Milestone 2 plan: how many calibration concentrations restore 3× resolution across 36-month drift?

Written and committed 5 Dec 2026 **before any Milestone 2 code is written or run**, so the slice
eligibility rules, calibration protocols, comparators, and pass/fail bars cannot be relaxed once
results appear.

## Why this milestone exists

Milestone 1 (`plan.md`) established two distinct facts on UCI Gas Sensor Array Drift (`16` MOX
sensors, `6` non-sulfur gases, `10` batches over `36` months):

1. **Within a freshly calibrated batch**, plain regression resolves well better than the `3.0×`
   clinical ratio (`1.29×` 5-fold repeatability, `1.52×` interior leave-one-concentration-out
   interpolation for `ridge`).
2. **Across 36 months without recalibration**, regression collapses: `ridge` clears `R95_tot ≤ 3.0×`
   on **`0 / 38`** support-matched slices (`24×–26,826×` by Batch 10), `gbdt` on **`4 / 38`**, and
   `knn` on **`15 / 38`**.

Meanwhile, `sw-enose/demo_drift_calibration.py` showed that for *classification*, a few fresh
labelled samples per gas (`k = 3..10`) restore `0.82–0.98` accuracy—and shockingly, training on
those `k` fresh samples **alone** matched or beat keeping Batch 1. Nobody has tested whether
few-point recalibration restores *quantitative concentration resolution* (`R95_tot ≤ 3.0×`), how
many calibration concentrations $k$ it requires, or whether discarding Batch 1 still works in
128-dimensional regression.

## The question

**On UCI Drift (16 MOX sensors, 36 months), how many calibration-gas concentrations per batch
($k \in \{1, 2, 3, 5\}$) restore $\le 3.0\times$ concentration resolution ($R_{95}^{\text{tot}} \le
3.0\times$) on unseen concentrations—and which recalibration mechanism requires the least
calibration burden?**

## Rule 7 boundary (non-negotiable)

> **A negative transfers downward; a positive does not transfer upward.** UCI Drift measures
> non-sulfur gases at `10–1,000 ppm` (support-matched to Batch 1). Restoring `≤ 3.0×` at `k = 2`
> here says **nothing** about `8–112 ppb` breath-sulfur feasibility. What it quantifies honestly is
> the **recalibration burden** (number of calibration bottles per recalibration interval) required
> to keep a 16-sensor MOX array quantitatively calibrated across aging.

## Data & pre-code slice audit (fixed before modelling)

Pre-code audit of `data/uci_drift/raw/batch1.dat..batch10.dat` (support-matched to Batch 1's
`[c_min, c_max]` per gas, inherited from Milestone 1 so tree/kNN flat clipping out of range is not
confounded with drift):

- **Primary common slice set (`25` slices across Batches 2–10):** every `(gas, batch)` slice in
  Batches 2–10 with `n >= 15` measurements and **`n_conc >= 6` distinct concentrations** inside
  Batch 1's `[min, max]` range.
  - Why `n_conc >= 6`? So **all** of $k \in \{0, 1, 2, 3, 5\}$ are evaluated on the **exact same 25
    slices** with at least `1` strictly unseen concentration remaining at $k = 5$ (and `≥ 3` unseen
    concentrations at $k \in \{1, 2, 3\}$).
  - Coverage: all 6 gases (`Ethanol`: B2, B3, B6, B7, B10; `Ethylene`: B2, B3, B6, B7, B10;
    `Ammonia`: B3, B6, B7, B10; `Acetaldehyde`: B2, B3, B6, B7, B10; `Acetone`: B2, B3, B6, B7;
    `Toluene`: B6, B7), spanning the full 36-month horizon.
  - Audit note: on the four Batch-10 slices (`n_conc = 6`), `k = 5` leaves `100` measurements at
    `1` unseen concentration (`R95_tot` remains fully valid against true unseen concentration;
    `Ammonia B6` leaves `4` measurements across `4` unseen concentrations). We also record the
    `20`-slice subset (`n_conc >= 7`, leaving `≥ 2` unseen concentrations even at `k = 5`) in the
    summary.
- **Anchor check (`38` M1 slices at `k = 0`):** verify `k = 0` reproduces Milestone 1's exact
  `R95_tot` counts (`0/38` ridge, `4/38` gbdt, `15/38` knn) bit-for-bit before scoring recalibration.

## Calibration sampling protocol (strict unseen-concentration hold-out)

To prevent concentration-memorisation leakage, whenever $k$ distinct concentrations are drawn for
calibration from a test `(gas, batch)` slice, **every measurement at those $k$ concentrations is
excluded from the test set**. All metrics are computed strictly on measurements at the remaining
**unseen concentrations** in that slice.

Three pre-specified sampling protocols, each averaged over **`10` deterministic draws (`seed = 0..9`)**
for the replicate chosen at each concentration:

1. **`span` (Primary — realistic instrument calibration, 1 measurement per calibration bottle):**
   - `k = 1`: concentration closest to the geometric midpoint $\sqrt{c_{\min} c_{\max}}$ of the
     slice's distinct concentrations.
   - `k = 2`: lowest and highest concentrations in the slice (classic 2-point low/high span).
   - `k = 3`: lowest, geometric midpoint, highest.
   - `k = 5`: 5 distinct concentrations closest to log-uniform quantiles
     `[0, 0.25, 0.5, 0.75, 1.0]` without replacement.
   - For each chosen concentration, draw `1` random measurement (minimal single-shot calibration
     burden). Note that for $k \ge 2$, every unseen test concentration is strictly interior to the
     calibration bracket.
2. **`span_rep3` (Replicate-noise sensitivity check):** same $k$ `span` concentrations, drawing
   `min(3, count)` measurements per calibration concentration (still excluding *all* measurements
   at those $k$ concentrations from testing). Separates number of calibration bottles from
   single-shot noise per bottle.
3. **`random` (Unbracketed sensitivity check):** draw $k$ distinct concentrations uniformly at
   random without replacement (1 measurement per concentration, `10` draws), testing extrapolation
   when calibration points do not bracket the range.

*Exact paired comparison against `k = 0`:* for every `(slice, k, draw)`, `uncalibrated` (`k = 0`)
is also scored on the **exact same unseen-concentration test subset** (in addition to the full-slice
`k = 0` baseline), so improvements reflect recalibration rather than test-set subsetting.

## Recalibration mechanisms (all strictly non-transductive)

No mechanism uses unlabelled test-batch statistics. Every mechanism uses only Batch 1 data plus the
$k$ labelled calibration points from the test batch, paired with M1's three plain zero-tuned
regressors (`ridge` `alpha=1.0`, `knn` `k=min(5, n_train)`, `gbdt` `HistGradientBoostingRegressor(random_state=0)`)
and the `floor` (geometric mean of Batch 1, or of the $k$ calibration points for `fresh_only`):

1. **`uncalibrated` ($k = 0$):** Batch 1 model directly (M1 baseline).
2. **`output_cal` (Frozen Batch 1 model + log-output zero/span recalibration):**
   - Take frozen Batch 1 log-concentration predictions $\hat{y}_1(x) = \log \hat{c}_1(x)$.
   - At $k = 1$ (1-point multiplicative gain / log-offset):
     $$\hat{y}_{\text{cal}}(x) = \hat{y}_1(x) + \big(\bar{y}_{\text{cal}} - \overline{\hat{y}}_1(X_{\text{cal}})\big).$$
   - At $k \ge 2$ (2-point zero + span affine recalibration in log space): fit OLS
     $\hat{y}_{\text{cal}}(x) = a + b\,\hat{y}_1(x)$ on $(\hat{y}_1(X_{\text{cal}}), y_{\text{cal}})$,
     with a pre-specified stability guard: if $\operatorname{var}(\hat{y}_1(X_{\text{cal}})) < 10^{-10}$
     or $b \le 0$, fall back to the $k = 1$ offset-only correction. Clip output $\hat{y}_{\text{cal}} \in [-20, 20]$ as in M1.
3. **`augment` (Batch 1 + $k$ fresh calibration points combined, refit regressor):**
   - Exact regression analogue of `sw-enose/demo_drift_calibration.py`'s augmentation. Standardiser
     and regressor are refit on `vstack([X_b1, X_cal])`.
4. **`fresh_only` (Decisive control — discard Batch 1, fit ONLY on the $k$ fresh calibration points):**
   - Exact regression analogue of `demo_drift_calibration.py`'s `references_alone` control. At
     $k = 1$ (1 point), every model reduces to predicting that single calibration concentration.
   - Note for `gbdt`: `HistGradientBoostingRegressor` defaults to `min_samples_leaf=20`, which would
     silently predict a constant on `k <= 5` samples! Rather than silently hiding this, we keep
     M1's exact default `gbdt` (and note its constant prediction at small `n`) while `ridge` and
     `knn` (`k = min(5, n_train)`) naturally operate down to $k = 2$.
5. **Preprocessing control (`log_l2` vs `raw`, on `output_cal` and `fresh_only` under `span`):**
   - Reimplements `sw-enose/demo_drift_svm.py`'s generic `OnOffFrontEnd` (splitting positive/negative
     channels into 256 non-negative features scaled by training 95th percentile) followed by
     `log1p(250 * z)` and row-wise L2 normalisation—**copied independently into `sw_ppb`**, never
     importing `sw_enose`.
   - Directly tests `sw-enose`'s gain-control identity/intensity trade-off: does the `log → L2`
     preprocessing that helped *classification* under drift help or hurt *concentration regression*?

## Decisive metrics & pre-registered decision bars

For each `(slice, mechanism, model, protocol, k)`, aggregate across the `10` draws by taking the
**median** $R_{95}^{\text{tot}}$ (primary, bias-inclusive), median $R_{95}^{\text{emp}}$ (spread),
median `MdARE`, and median `bias_factor`.

- **Per-slice pass criterion:** median $R_{95}^{\text{tot}} \le \mathbf{3.0\times}$.
- **Setting classification (across the `25` primary slices):**
  - **RESTORED:** passes `≤ 3.0×` on **≥ 20 / 25 slices (≥ 80%)** AND median $R_{95}^{\text{tot}} \le 2.5\times$ across the 25 slices.
  - **PARTIAL:** passes on **13–19 / 25 slices (50–79%)**.
  - **INSUFFICIENT:** passes on **≤ 12 / 25 slices (< 50%)**.
- **Minimum recalibration burden $k^*$:** the smallest $k \in \{1, 2, 3, 5\}$ achieving **RESTORED**
  under the primary `span` protocol (1 measurement per calibration bottle, unseen concentrations).

## Expectations, stated in advance

1. **`k = 1` (`output_cal` offset-only)** will rescue many `knn` and `gbdt` slices by cancelling
   systematic multiplicative drift bias (`0.39–0.44` in M1), but will **not** rescue `ridge`
   because Batch 1's linear weights suffer slope/linearity explosion across 36 months (`24×–26,826×`),
   not merely a constant log offset.
2. **`k = 2` (`output_cal` zero+span affine)** is the strongest candidate to reach **RESTORED** on
   `knn` or `ridge` (fitting just 2 scalar parameters on top of Batch 1's 128-feature curve),
   whereas **`augment`** will fail at small $k$ because `1–5` fresh points are drowned out by
   `30–98` stale Batch 1 points.
3. **Reversal from classification (`fresh_only` control):** unlike `sw-enose` classification (where
   `fresh_only` beat keeping Batch 1), `fresh_only` will **lose to `output_cal` at $k = 2, 3$** in
   128-dimensional regression because `2–3` points cannot learn a 128-feature concentration map from
   scratch; `fresh_only` may only become competitive at `k = 5` with `span_rep3` (`15` points).
4. **Gain-control trade-off (`log_l2` control):** row-wise L2 normalisation discards overall sensor
   amplitude, so `log_l2` will **hurt** concentration regression (higher $R_{95}^{\text{tot}}$ than
   `raw`), mirroring `sw-enose`'s plume distance-decoding finding.

## Deliverables

- `sw_ppb/calibration.py`: slice selection, strict unseen-concentration `span` / `span_rep3` /
  `random` samplers, `output_cal` / `augment` / `fresh_only` mechanisms, and standalone `log_l2`
  preprocessing.
- `tests/test_calibration.py`: unit tests enforcing zero concentration-level leakage, `k = 0` exact
  parity with M1, affine fallback guard, and `log_l2` invariances.
- `demo_ppb_calibration.py`: runs the full pre-registered experiment once and writes
  `reports/02_ppb_calibration.csv`.
- Results section appended to this file, regardless of outcome.
