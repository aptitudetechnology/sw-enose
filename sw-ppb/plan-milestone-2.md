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

---

## Milestone 2 results (5 Dec 2026)

Run once via `PYTHONPATH=sw-ppb .venv/bin/python sw-ppb/demo_ppb_calibration.py` against
pre-registered commit `68285ac` (plan unmodified; full 4,175-row table in
`sw-ppb/reports/02_ppb_calibration.csv`).

### 1. Anchor check (`k = 0` vs Milestone 1)

Exact bit-for-bit reproduction on all 38 M1 slices: `floor 2/38`, `ridge 0/38`, `knn 15/38`,
`gbdt 4/38`. On the **25 primary common slices** (`n >= 15`, `n_conc >= 6`, support-matched to
Batch 1), uncalibrated `k = 0` passes `≤ 3.0×` on:
- `floor`: `0/25` (median `R95_tot = 9.59×`, `emp = 8.00×`, `MdARE = 0.54`)
- `ridge`: `0/25` (median `R95_tot = 31.60×`, `emp = 5.82×`, `MdARE = 0.64`, `bias = 0.44`)
- `knn`: `10/25` (median `R95_tot = 4.05×`, `emp = 2.66×`, `MdARE = 0.27`, `bias = 1.22`)
- `gbdt`: `1/25` (median `R95_tot = 6.17×`, `emp = 4.64×`, `MdARE = 0.44`, `bias = 0.82`)

### 2. Primary protocol (`span`: 1 measurement/bottle, strict unseen conc, `raw`, 10 draws)

Cells show `slices ≤ 3.0× / 25` and median `R95_tot` across the 25 slices (`*` = RESTORED
`≥ 20/25` & med `≤ 2.5×`; `~` = PARTIAL `13–19/25`).

| Mechanism | Model | `k = 1` | `k = 2` | `k = 3` | `k = 5` |
|---|---|---|---|---|---|
| `uncalibrated` *(paired test set)* | `ridge` | 0/25 (`38.06×`) | 0/25 (`39.06×`) | 0/25 (`42.04×`) | 0/25 (`52.97×`) |
| | `knn` | 10/25 (`3.88×`) | 12/25 (`3.16×`) | 13/25 (`2.75×`)~ | 14/25 (`2.75×`)~ |
| | `gbdt` | 1/25 (`7.56×`) | 5/25 (`4.83×`) | 5/25 (`5.26×`) | 7/25 (`5.61×`) |
| **`output_cal`** *(frozen B1 + zero/span)* | `ridge` | 6/25 (`10.28×`) | 6/25 (`13.71×`) | 4/25 (`9.66×`) | 6/25 (`7.67×`) |
| | **`knn`** | 12/25 (`3.24×`) | 14/25 (`2.61×`)~ | 17/25 (`2.64×`)~ | **18/25 (`2.40×`)~** |
| | `gbdt` | 4/25 (`6.46×`) | 4/25 (`7.22×`) | 6/25 (`5.72×`) | 7/25 (`4.93×`) |
| **`augment`** *(B1 + k fresh)* | `ridge` | 8/25 (`6.36×`) | 8/25 (`7.25×`) | 9/25 (`6.44×`) | 9/25 (`4.76×`) |
| | **`knn`** | 11/25 (`3.55×`) | 14/25 (`2.67×`)~ | 17/25 (`2.52×`)~ | **18/25 (`2.16×`)~** |
| | `gbdt` | 1/25 (`6.08×`) | 3/25 (`4.50×`) | 12/25 (`3.12×`) | 13/25 (`2.96×`)~ |
| **`fresh_only`** *(discard B1)* | `ridge` | 1/25 (`12.05×`) | 9/25 (`5.24×`) | 10/25 (`4.85×`) | 11/25 (`3.39×`) |
| | `knn` *(note 1)* | 1/25 (`12.05×`) | 2/25 (`6.64×`) | 1/25 (`9.68×`) | 1/25 (`11.09×`) |
| | `gbdt` *(note 1)* | 1/25 (`12.05×`) | 2/25 (`6.64×`) | 1/25 (`9.68×`) | 1/25 (`11.09×`) |

*Note 1:* Under 1-measurement-per-bottle `fresh_only`, `n_train = k ≤ 5`, so `knn(k=min(5, n_train))`
averages all training points (reducing to the geometric-mean floor) and `gbdt` (`min_samples_leaf=20`)
also predicts a constant.

**Primary verdict:** **NO setting reached `RESTORED` (`≥ 20/25` and median `≤ 2.5×`) under 1
measurement per calibration bottle (`span`), even at `k = 5`.** Best single-shot performance is
`PARTIAL` (`18/25`) for both `knn augment` (`2.16×`, `emp 1.80×`, `MdARE 0.190`) and
`knn output_cal` (`2.40×`, `emp 1.69×`, `MdARE 0.209`).

### 3. Time-horizon breakdown & sensitivity checks

**Where scalar zero/span (`output_cal`) breaks down (`knn`, `span`, `raw`):**
- **Early drift (Batches 2–3):** `k = 3` restores **`9/9`** (`2.05×`) and `k = 5` reaches **`9/9`** (`1.63×`).
- **Mid/late drift (Batches 6–7 & Batch 10):** even `k = 5` drops to **`7/12`** (`2.68×`) on B6–7
  and **`2/4`** (`2.90×`) on B10 (`15/20`, `2.43×` on the `≥ 2` unseen-concentration subset).
- On `ridge`, `output_cal` fails at every `k` (`0/4` on Batch 10; `4–6/25` overall), and `gbdt`
  triggers the non-positive slope fallback on `24–25%` of draws—proving multi-year MOX aging
  distorts sensor-to-sensor direction, not just scalar offset and gain.

**What DOES achieve `RESTORED`: `span_rep3` at `k = 5` (3 replicates/bottle = 15 fresh points):**

| Protocol & Preprocess | Mechanism + Model (`k = 5`) | All 25 slices | `B2–3` (9) | `B6–7` (12) | `B10` (4) | `≥ 2` unseen conc (20) | Status |
|---|---|---:|---:|---:|---:|---:|---|
| `span_rep3` (`raw`) | **`fresh_only` `knn`** | **21/25 (`2.04×`)** | 9/9 (`1.68×`) | 8/12 (`2.46×`) | **4/4 (`1.85×`)** | 16/20 (`2.14×`) | **RESTORED** |
| `span_rep3` (`raw`) | **`augment` `knn`** | **20/25 (`2.10×`)** | 9/9 (`1.79×`) | 7/12 (`2.58×`) | **4/4 (`2.04×`)** | 15/20 (`2.11×`) | **RESTORED** |
| `span_rep3` (`raw`) | `augment` `gbdt` | 19/25 (`2.03×`) | — | — | — | — | PARTIAL |
| `span_rep3` (`raw`) | `output_cal` `knn` | 19/25 (`2.41×`) | — | — | — | — | PARTIAL |
| `span_rep3` (`raw`) | `fresh_only` `ridge` | 16/25 (`2.32×`) | — | — | — | — | PARTIAL |
| `random` (`raw`, 1-shot) | `output_cal` `knn` | 15/25 (`2.50×`) | — | — | — | — | PARTIAL |
| **`span` (`log_l2`, 1-shot)** | **`fresh_only` `ridge`** | **18/25 (`2.18×`)** | 7/9 (`2.18×`) | 7/12 (`2.30×`) | **4/4 (`2.26×`)** | 13/20 (`2.24×`) | **PARTIAL** |

### 4. What this discovered (including where pre-registered expectations were wrong)

1. **Cheap 1- or 2-point zero/span recalibration does NOT rescue 36-month MOX concentration
   regression.** Even `k = 5` single-shot calibration bottles only achieves `PARTIAL` (`18/25`),
   working cleanly on early drift (`B2–3`: `9/9`) but losing the `3×` bar on late batches (`B6–10`).
2. **Full recalibration from scratch (`fresh_only`) wins again—once `n_cal` is large enough.**
   Echoing `sw-enose/demo_drift_calibration.py` for classification, at `k = 5` × `3` replicates
   (`15` fresh measurements per gas), discarding Batch 1 completely (`fresh_only knn`: `21/25`,
   `2.04×`, `MdARE 14.8%`, `4/4` on Batch 10) **beats** both `augment` (`20/25`, `2.10×`) and
   frozen `output_cal` (`19/25`, `2.41×`). That sets a concrete recalibration burden: **at least 5
   bracketed calibration concentrations with multiple replicates (~15 exposures per gas per
   recalibration cycle)** to maintain `≤ 3.0×` across multi-year MOX aging.
3. **Bracketing (`span`) matters:** unbracketed `random` calibration drops `output_cal knn` from
   `18/25` to `15/25` at `k = 5`, and makes `k = 2` *worse* than `k = 1` (`8/25, 4.05×` vs `12/25,
   3.05×`) because fitting an affine slope to two nearby concentrations explodes on extrapolation.
4. **Nuanced surprise on the `log_l2` gain-control check (Expectation #4 partially wrong):**
   - For `knn` on frozen Batch 1 (`uncalibrated` / `output_cal`), `log_l2` **hurt sharply**, as
     predicted (`10/25 → 0/25` at `k = 0`; `18/25 → 10/25` at `output_cal k = 5`), because drift
     rotates sensor ratios across batches.
   - **Unexpectedly, for `fresh_only ridge` under 1-shot `span`, `log_l2` jumped from `11/25
     (3.39×)` to `18/25 (2.18×)` (`4/4` on Batch 10)**—matching the best Batch-1 model with zero
     Batch-1 history and only `5` single-shot exposures! Even after row-wise L2 normalisation removes
     overall vector magnitude, heterogeneous saturation across the 16 MOX sensors + 8 EMA dynamics
     encodes concentration in the *relative log-compressed pattern*, while bounded unit-norm scaling
     stabilizes `Ridge` at $n = 5 \ll p = 256$.
5. **Rule 7 reminder:** Every figure above is measured at `10–1,000 ppm` on non-sulfur gases. It
   quantifies the minimum recalibration cadence for MOX regression across drift and says **nothing**
   about `8–112 ppb` breath sulfur feasibility.
