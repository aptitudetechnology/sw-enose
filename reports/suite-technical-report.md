# Software-Defined Electronic Nose Suite: Technical Report

**Date:** 5 December 2026  
**Scope:** Synthesis of four open, software-only projects testing four distinct claims about computational olfaction and electronic noses on published data:
1. **[sw-enose](https://github.com/aptitudetechnology/sw-enose)** — biomimetic stage-by-stage modelling (air → mucus → receptors → neural processing) and sensor signal processing.
2. **[sw-ppb](https://github.com/aptitudetechnology/sw-enose/tree/main/sw-ppb)** — concentration-resolution limits for breath diagnostics on public metal-oxide sensor arrays.
3. **[sw-qsor](https://github.com/aptitudetechnology/sw-qsor)** — direct structure-to-odour prediction, dataset ceilings, and missing-label training objectives.
4. **[sw-odor-judge](https://github.com/aptitudetechnology/sw-odor-judge)** — individual-level olfactory pleasantness and detection predictability.

An interactive 14-chapter narrated overview of the same evidence lives in [`video/index.html`](../video/index.html).

---

## Abstract

Before buying sensor hardware or training end-to-end models, we tested four foundational claims of computational olfaction entirely in software against public datasets, fixing sample-counting rules, chemistry-free or sensor-free baselines, grouped hold-out splits, and explicit pass/fail bars in writing before running code.

Most of our results are negative, and the negatives are the primary contribution:

1. **Biomimetic stages tie generic ones, and gain control trades identity against intensity (`sw-enose`).** Fruit-fly divisive normalisation (Olsen et al. 2010) helps against long-term metal-oxide sensor drift, but a generic `log → L2` recipe matches it within `~0.01` across classifiers and datasets (mean `0.641` tie). On plume source-distance decoding, a one-pole high-pass filter (`0.213 m`) beats biological short-term synaptic depression (`0.397 m`, worse than raw `0.267 m`) because gain control inverts near–far bout contrast (`0.5×` vs `14.3×`). Six independent routes to predicting human receptor responses all failed because `719 / 1,020` receptors in M2OR have zero known agonists; receptor prediction is closed on current public data.
2. **Public breath-sulfur sensor data closes one sensor class and leaves the clinical decade unmeasured (`sw-ppb`).** Clinical halitosis discrimination requires resolving roughly a `3×` ratio of H₂S (`63 ppb` healthy vs `188 ppb` halitosis; cutoffs `8–112 ppb` across H₂S, CH₃SH, and DMS). Zero measurements in tested public sulfur datasets sit below `2 ppm`. On UCI's 16-sensor non-sulfur array, freshly calibrated regression resolves `1.29×–1.52×` within a batch, but uncalibrated 36-month drift destroys the `3×` bar (`0/38` slices for ridge, `4/38` for GBDT, `15/38` for kNN). On MIUN's 4-sensor H₂S/CH₃SH dataset (`2–25 ppm`), no model clears `3×` under block hold-out (`3.27×` H₂S, `3.06×` CH₃SH), and clean air measured *before* gas release scores nearly identically (`3.29×` / `3.63×`), exposing baseline carryover. By Rule 7 (a negative at ppm transfers downward to ppb; a positive does not), this sensor class is closed for breath sulfur quantification.
3. **Graph networks learn beyond similarity, but the remaining label ceiling is incomplete annotation, not loss functions (`sw-qsor`).** On `4,981` distinct molecules across `3,434` analogue-family groups (GoodScents + Leffingwell, `138` descriptors), a Morgan-fingerprint forest fails to beat nearest-neighbour lookup below `0.5` similarity, whereas a clean PyTorch reimplementation of OpenPOM keeps `0.881` macro AUC under analogue hold-out (vs `0.887` published) and beats similarity lookup by `+0.081 [+0.069, +0.093]` far from training—while misclassifying single-atom H₂S as `odorless` (`0.92`) because a bond-based GNN has no edges to pass. GoodScents and Leffingwell overlap on only `33%` of positive labels, yet a model trained on one ranks the other's unmentioned positives at `0.823` (`GS→LF`) and `0.773` (`LF→GS`), proving incompleteness dominates over subjectivity, with negligible membership inflation (`+0.0075`). Propensity-aware PU-EM training improves cross-source ranking by at most `+0.0055` / `+0.0027` (stopping at the `+0.010` Phase 1 gate), closing the ranking-loss route, while dropping OpenPOM's `BCE(2l − 1, y)` target quirk for plain `BCEWithLogitsLoss` cuts cross-source Brier error by `27–40%`.
4. **Individual pleasantness in Keller & Vosshall 2016 is swamped by single-trial noise (`sw-odor-judge`).** Across `55` subjects and `474` distinct molecules, median self-retest pleasantness reliability is `r = 0.508`, while the leave-one-subject-out average of the other `54` people already achieves `r = 0.497` (`0.495` on the subject's own ruler), leaving `+0.022` median headroom. Cross-dilution deviation stability is `r = 0.169` (`0.153` after removing per-subject scale slope $b_s \in [0.01, 1.69]$), failing the `0.30` bar even though genuine weak taste structure exists (affine-adjusted Mantel `r = 0.316`, $p = 0.0005$). Concentration strongly drives detection (`87.8%` vs `62.5%`) rather than pleasantness ($R^2 = 0.0058$). The pleasantness judge stopped at Milestone 1.

---

## 1. Suite Architecture & Shared Evaluation Discipline

Each project tests a separate scientific claim in its own isolated package so that a failure in one layer cannot quietly borrow credit from another:

| Project | Input → Output | Core Claim Tested | Current Verdict |
|---|---|---|---|
| **sw-enose** | air → mucus → receptor → neural stages; raw MOX arrays | Biomimetic processing stages earn their place over generic baselines; receptor responses can be modelled | Generic stages tie biomimetic ones; **receptor prediction closed** (6 routes failed) |
| **sw-ppb** | MOX sensor arrays → gas concentration ($\log c$) | Sensor arrays can resolve a `3×` clinical breath concentration ratio across drift | M1–M2 done: MIUN sulfur class **closed** (Rule 7); restoring `3×` across 36m MOX drift takes `k=5` × 3 reps fresh recalibration (`21/25`); sub-ppm data absent |
| **sw-qsor** | molecular structure → `138` population odour descriptors | Structure maps directly to percept beyond neighbour similarity; label noise can be lifted by PU loss | GNN clears lookup (`+0.081` far out); incompleteness dominates (`0.823`); **PU-EM ranking closed** |
| **sw-odor-judge** | molecular structure → one person's pleasantness / detection | The individual, not the population average, is the predictable unit of smell | **M1–M2 STOP** (both pleasantness and detection closed on Keller 2016) |

### The Eight Rules (forged from caught mistakes)

Every rule below entered the suite only after an earlier draft produced a convincing wrong answer:

1. **Count distinct entities, never rows.** M2OR's `24,735` screening pairs rest on `180` distinct molecules; MIUN's `654,440` 1-Hz rows are `132` exposures across `19` concentrations; Keller's `1,430,000` rows are `55` people.
2. **Establish the feature-free floor first.** Receptor base rate alone hits `0.75–0.79` AUC in M2OR; molecular weight alone hits `0.664` macro AUC in GS+LF (and `0.775` pooled micro AUC for a constant base-rate predictor); the leave-one-subject-out population mean hits `0.497` on individual pleasantness. Every model is judged by its margin over its matched floor.
3. **Hold out analogue families or time batches, never random rows.** For molecules, connected components at Morgan (r=2, 2048-bit) Tanimoto ≥ `0.70` plus InChIKey connectivity deduplication (replacing Bemis–Murcko scaffolds, which collapse `45%` of acyclic fragrance molecules into one group). For sensors, hold out whole time batches or contiguous exposure blocks.
4. **Fix the pass/fail bar in writing before running code.** Any change to the bar or model settings starts a new plan rather than revising an old verdict.
5. **Negative results and negative controls are first-class results.** Clean-air pre-release windows are always scored alongside gas exposures; null outcomes are committed in the same reports and tables as positive ones.
6. **Provenance on every number; no vendored third-party datasets.** Large archives are fetched by pinned script with checksums and observed licence checks; no invented constants or silent fallbacks.
7. **Asymmetric scale transfer (`sw-ppb`) & ceiling before model (`sw-odor-judge`).** A negative at `2–25 ppm` transfers downward to `8–112 ppb`, whereas a positive at ppm says nothing about ppb. For individuals, no predictor is scored without the subject's own test–retest reliability beside it.
8. **Declare what averaging hides (`sw-odor-judge`).** Any cross-subject figure is reported with its full distribution (min, Q25, median, Q75, max).

---

## 2. `sw-enose`: Biomimetic Stages & the Receptor Bottleneck

*Primary sources:* [`README.md`](../README.md), [`temporal-plan.md`](../temporal-plan.md), [`receptor-prediction-plan.md`](../receptor-prediction-plan.md), and `sw-qsor` [`plan-milestone-5.md`](https://github.com/aptitudetechnology/sw-qsor/blob/main/plan-milestone-5.md).

### 2.1 Sensor drift: biomimetic normalisation ties generic `log → L2`
On the UCI Gas Sensor Array Drift dataset (`16` MOX sensors, `6` gases, `13,910` measurements, `10` batches over `36` months):
- **Uncalibrated long-term drift** caps every classifier at `~0.39–0.50` accuracy (falling to `0.06–0.25` on Batch 8 when trained on Batch 1).
- **Olsen et al. (2010) divisive normalisation** improves robustness across drift, but dissecting its ingredients (`demo_drift_mechanisms.py`, `demo_drift_svm.py`) shows a generic **log-compress then L2-normalise** recipe ties Olsen exactly (`0.641` mean across protocols and classifiers, and within `~0.01` under tuned SVMs). The sparse Kenyon-cell expansion layer never beats 5-NN on the same normalised input (`0.399 / 0.714` vs `0.533 / 0.795`).
- **Fresh labelled recalibration is what works (`demo_drift_calibration.py`, `demo_drift_svm.py`):** recalibrating on `k = 3` or `k = 10` fresh labelled samples per gas lifts accuracy from `0.442` to `0.820` (`k=3`) and `0.918` (`k=10`), and up to `0.976` with a linear SVM on `log → L2` input. Strikingly, the `k` fresh samples *alone* match or beat retaining old batches (`0.839` at `k=3`, `0.950` at `k=10`): after months of drift, old calibration data is stale.

### 2.2 Time-varying plumes: control leak & gain-control trade-off
On the UCI Wind Tunnel dataset (`72` sensors, `10` gases):
- **Negative-control failure (`demo_windtunnel_controls.py`):** the `20 s` of clean air *before* gas release already classifies the upcoming gas at `0.71–0.79` accuracy on held-out days (`0.10` chance; `~0.90` between the two gases of a single day). That disqualifies the dataset for early-recognition claims.
- **Identity vs. intensity trade-off (`demo_windtunnel_temporal.py`, `temporal-plan.md`):** re-basing on source-distance decoding (following Schmuker et al. 2016) with identical inputs and readouts, a plain **one-pole high-pass filter (`0.213 m` MAE)** matches the published cascaded filter (`0.218 m`) and beats biological **short-term synaptic depression (`0.397 m`)**, which is worse than raw signal (`0.267 m`; chance `0.45 m`) across a 30-fold parameter sweep. Measured cause: depression divides by recent input, suppressing high-amplitude near-source bouts and inverting near–far bout contrast from `14.3×` (high-pass) to `0.5×` (depression). Gain control helps identity by stripping intensity and hurts distance decoding for the same reason.

### 2.3 Six independent routes to receptor prediction — all closed
Testing whether models can supply missing human OR responses in M2OR (`24,735` pairs, Apache-2.0):
1. **Homologous-series EC50 fitting (`demo_or2t11_ec50.py`):** fails by `3–15×` extrapolating below C3–C5 thiols because ethanethiol breaks the chain-length trend.
2. **Physics / QM/MM binding energies (Li et al. 2016):** binding energies do not order the paper's own `9` measured EC50s (Pearson `+0.27`, $p = 0.48$) and score non-activating H₂S above active ligands.
3. **Statistical models over M2OR (`demo_m2or_chem.py`):** best model gains `+0.011` AUC over the chemistry-free receptor-breadth floor (`0.75–0.79` AUC), dropping to `+0.003` on held-out scaffolds (failing `+0.05` / `+0.03` bars).
4. **Parameter-free Morgan nearest-neighbour lookup (`demo_m2or_fingerprints.py`):** fails on every split (`−0.034`, `0/5` folds).
5. **Per-receptor chemistry models:** worse than pooled models.
6. **Learned odour-map embedding (`sw-qsor` Milestone 5, `plan-milestone-5.md`):** a strictly held-out OpenPOM embedding scores `−0.0278` below `20` plain descriptors (`1/5` folds) on the `59` receptors with ≥ 5 positives, and `0.494` (chance) on the `14` best-measured receptors.

**Root cause:** `24,735` pairs rest on `180` distinct molecules, and **`719 / 1,020` human receptors have zero known agonists** (mean `0.77` training positives per receptor). The feature side is closed; only new deorphanisation measurements can move receptor prediction.

---

## 3. `sw-ppb`: Breath Concentration Limits Under Rule 7

*Primary sources:* [`sw-ppb/plan.md`](../sw-ppb/plan.md), [`sw-ppb/reports/01_ppb_resolution.csv`](../sw-ppb/reports/01_ppb_resolution.csv).

Clinical breath halitosis benchmarks (`data/breath_vsc/thresholds_ppb.csv`) put healthy H₂S near `63 ppb` and tongue-coating halitosis near `188 ppb` (a **`~3×` ratio**, with cutoffs `112 / 26 / 8 ppb` for H₂S / CH₃SH / DMS). We defined the decisive statistic as the smallest distinguishable concentration ratio at 95% confidence: assumption-free pairwise empirical $R_{95}^{\text{emp}} = \exp(q_{0.95}(|e_i - e_j|))$ alongside bias-inclusive $R_{95}^{\text{tot}} = \exp(2.772\,\text{RMSE}_{\log})$.

### 3.1 Key Milestone 1 measurements
- **Low-decade gap:** **zero** measurements in tested public datasets fall inside `8–112 ppb` (minimums are `1.0 ppm` in UCI Drift and `2.0 ppm` in MIUN Sulfur—`9×` to `250×` above clinical cutoffs). Newer public ppb MOX sets (e.g., UCI GSA-LC, `50–200 ppb`) cover non-sulfur solvents with `5` replicates and no multi-month drift.
- **UCI Drift (16 MOX sensors, non-sulfur, `10–1,000 ppm`, 38 eligible `(gas, batch)` slices):**
  - *Fresh within-batch calibration:* median $R_{95}^{\text{emp}}$ across 6 gases is **`1.29×`** (5-fold CV) and **`1.52×`** (leave-one-concentration-out) for `ridge` (`1.43× / 2.24×` for `knn`, `1.48× / 2.31×` for `gbdt`, against floors of `14.8× / 5.2×`).
  - *Uncalibrated 36-month drift (train Batch 1 → Batches 2–10, support-matched):* `ridge` passes `≤ 3.0×` on **`0 / 38`** slices (exploding to `24×–26,826×` by Batch 10), `gbdt` on **`4 / 38`**, and `knn` on **`15 / 38`**.
- **MIUN Sulfur (4 vendor-ppm sensors, actual H₂S & CH₃SH, `2–25 ppm`, `132` exposures over `7.5` days, leave-one-block-out CV):**
  - **No comparator clears `3.0×`:** best `sensors` scores are `3.43×` emp / `3.27×` tot on H₂S (`knn`) and `3.25×` emp / `3.06×` tot on CH₃SH (`knn`), against floors of `7.05×–7.84×`.
  - **Clean-air negative control catch (`pre_air_ctrl`):** pre-exposure clean air alone achieves **`3.29×` emp / `3.68×` tot** on H₂S and **`3.63×` emp / `3.99×` tot** on CH₃SH—virtually indistinguishable from peak gas responses—exposing sequential exposure carryover in the baseline.
  - **Humidity & temperature:** `env_only` sits at the floor (`7.1×–11.0×`), yet sensor residuals still correlate with RH on CH₃SH ($r = -0.26$ to $-0.31$) and temperature on H₂S ($r = +0.33$ to $+0.34$) even within MIUN's mild `15–51%` lab RH range.

### 3.2 Milestone 2: recalibration burden across 36-month drift ([`sw-ppb/plan-milestone-2.md`](../sw-ppb/plan-milestone-2.md))
Evaluating `k ∈ {1, 2, 3, 5}` distinct calibration concentrations per batch across the `25` common support-matched slices (`n >= 15`, `n_conc >= 6`, strict unseen-concentration hold-out, `10` draws):
- **Single-shot zero/span recalibration fails over 36 months:** no setting reaches the pre-registered `RESTORED` bar (`≥ 20/25` slices `≤ 3.0×` and median `≤ 2.5×`) with 1 measurement per bottle (`span`), even at `k = 5` (best `PARTIAL`: `18/25` for `knn augment` `2.16×` and `knn output_cal` `2.40×`; `ridge output_cal` stays at `4–6/25`, `0/4` on Batch 10). `knn output_cal` works on early drift (`B2–3`: `9/9`, `1.63×`) but breaks down on late drift (`B6–7`: `7/12`, `B10`: `2/4`).
- **Full periodic recalibration from scratch restores `≤ 3.0×`:** with `k = 5` bracketed concentrations × `3` replicates (`15` fresh measurements/gas, `span_rep3`), **`fresh_only knn` hits `21/25` (`2.04×`, `MdARE 14.8%`, `4/4` on Batch 10)**, beating both `augment knn` (`20/25`, `2.10×`) and frozen `output_cal knn` (`19/25`, `2.41×`). Unbracketed `random` calibration degrades performance (`15/25` at `k = 5`; `k = 2` worse than `k = 1` due to extrapolation).
- **Gain-control nuance (`log_l2` vs `raw`):** `log_l2` destroys frozen Batch-1 `knn` (`10/25 → 0/25` at `k = 0`, `18/25 → 10/25` at `output_cal k = 5`), yet unexpectedly lifts 1-shot `fresh_only ridge` from `11/25 (3.39×)` to **`18/25 (2.18×)` (`4/4` on Batch 10)** via log-linearising heterogeneous sensor saturation in bounded unit-norm space.

### 3.3 Verdict under Rule 7
- The 4-sensor MIUN class is **closed** for breath sulfur quantification (failure at `2–25 ppm` transfers downward to `8–112 ppb`).
- Uncalibrated 16-sensor MOX regression collapses rapidly under drift, and cheap 1- or 2-point zero/span checks do not rescue multi-year aging; holding `≤ 3×` across 36 months requires full multi-point fresh recalibration (~`5` bracketed concentrations × `3` replicates per gas). Confirming `8–112 ppb` breath-sulfur feasibility still requires dedicated sub-ppm hardware measurements.

---

## 4. `sw-qsor`: Direct Structure-to-Odour Prediction & the Label Ceiling

*Primary sources:* [`sw-qsor/plan.md`](https://github.com/aptitudetechnology/sw-qsor/blob/main/plan.md) through [`plan-milestone-7.md`](https://github.com/aptitudetechnology/sw-qsor/blob/main/plan-milestone-7.md) and [`sw-qsor/reports/`](https://github.com/aptitudetechnology/sw-qsor/tree/main/reports).

### 4.1 Progression across Milestones 1–7
| Milestone | Question | Headline Measured Result | Outcome |
|---|---|---|---|
| **M1** | What is in GS+LF? What is the chemistry-free floor? | `4,981` distinct molecules, `3,434` rule-3 groups, `138` labels (`112` with ≥ 50 positives). Molecular weight 50-NN floor = **`0.664`** macro AUC (constant base-rate pooled micro AUC = `0.775`). | **PASS** (dataset viable; Murcko scaffolds replaced by Tanimoto ≥ 0.70 groups) |
| **M2 & M3** | Does a Morgan-fingerprint forest learn beyond neighbour similarity? | `71 / 112` labels clear the MW floor and transfer to Arctander (`901` extra molecules), **but below `0.5` similarity RF-Morgan adds `+0.006 [−0.008, +0.020]` over Lookup-W** (and is worse far out). Post-hoc lineage check: Arctander↔Leffingwell exact full-vector match = `18.6%` vs `6.9%` GoodScents, confirming direct editorial lineage. | **LIMIT FOUND** (fingerprint forests track local similarity) |
| **M4** | Does OpenPOM's graph network beat Lookup-W far from training? | Clean PyTorch OpenPOM keeps **`0.881`** macro AUC under rule 3 (vs `0.887` published) and beats Lookup-W below `0.5` similarity by **`+0.081 [+0.069, +0.093]`**. **Tiny-molecule blind spot:** single-atom H₂S has no bonds and is called `odorless` at `0.92` (identical to H₂O). | **PASS** (GNN generalizes beyond similarity; single-atom limit documented) |
| **M5** | Does POM's learned embedding rescue `sw-enose` receptor prediction? | Held-out POM embedding scores **`−0.0278`** below `20` plain descriptors (`1/5` folds) on `59` receptors with ≥ 5 positives (`0.494` on top `14`). In-sample embedding flatters by `+0.063`. | **FAIL** (closes 6th and final receptor route) |
| **M6** | Is the `33%` GS↔LF positive overlap subjectivity or incomplete annotation? | Model trained on one source ranks the other's *unmentioned* positives at **`0.8232`** (`GS→LF`, 98.8% of own positive ref) and **`0.7729`** (`LF→GS`) vs MW floor `0.631 / 0.593`. Cross-source loss on a fixed key is only `0.015–0.025` AUC; Leffingwell is cleaner than GoodScents; `in_both` membership inflation is negligible (`+0.0075`). | **CEILING MEASURED** (incompleteness dominates; ranking already near ceiling) |
| **M7** | Does propensity-aware PU-EM training beat BCE under `48–60%` omission? | Phase 1 cross-source gate (`120` labels): `GS→LF` **`+0.0055 [+0.0019, +0.0092]`**, `LF→GS` **`+0.0027 [−0.0003, +0.0062]`** (fails `+0.010` bar; PR-AUC flat `+0.0033 / −0.0005`). **Calibration side finding:** replacing OpenPOM's `BCE(2l − 1, y)` quirk with plain `BCEWithLogitsLoss` cuts cross-source Brier error by **`27–40%`** (`0.0431 → 0.0258`, `0.0424 → 0.0310`); PU-EM lifts positive probabilities (`0.31 → 0.44`). | **STOP at Phase 1** (loss-function route closed on ranking) |

---

## 5. `sw-odor-judge`: Individual Taste Ceiling & the Attenuation Trap

*Primary sources:* [`sw-odor-judge/plan.md`](https://github.com/aptitudetechnology/sw-odor-judge/blob/main/plan.md), [`plan-milestone-2.md`](https://github.com/aptitudetechnology/sw-odor-judge/blob/main/plan-milestone-2.md), [`01_subject_survey.csv`](https://github.com/aptitudetechnology/sw-odor-judge/blob/main/reports/01_subject_survey.csv), and [`02_detection_survey.csv`](https://github.com/aptitudetechnology/sw-odor-judge/blob/main/reports/02_detection_survey.csv).

Using Keller & Vosshall 2016 (`pyrfume-data/keller_2016`, pinned commit `8054ea9`: `1,430,000` rows → `55` subjects × `1,000` presentations across `480` CIDs / `474` unique connectivity keys in `385` rule-3 groups, including `40` identical repeated stimuli per subject):

- **Exact missingness bijection:** all `13,711` `"I can't smell anything"` trials have `NaN` pleasantness/intensity; all `41,289` `"I smell something"` trials have numeric ratings (zero exceptions). Per-subject detection rates span **`0.389` to `1.000`** (median `0.766`).
- **The attenuation trap:** prior exploratory motivation saw within-subject retest $r \approx 0.52$ vs pairwise between-subject $r \approx 0.29$, suggesting large room for individual modelling. Measuring the proper floors exposed the trap: pairwise $r = 0.29$ correlates *two* noisy single-trial raters. Averaging the other `54` subjects strips trial noise and hits **median $r = 0.497$** (Floor a) and **$r = 0.495$** on the subject's own ruler (Floor c, RMSE `20.78`), right against the median self-retest **ceiling of $r = 0.508$** ($\sigma_{\text{noise}} = 16.47$ on a 0–100 scale). Median headroom is only **`+0.022`** (nearly half of subjects ≤ 0).
- **Scale-slope confound & stability:** per-subject regression slopes $b_s$ against the population consensus span **`0.01` to `1.69`**. Cross-dilution deviation stability (4b) has median $r = \mathbf{0.169}$ (`95%` group CI `[0.149, 0.210]`), dropping to **`0.153`** (max outlier `0.679 → 0.338`) after removing linear scale slope—well below the pre-registered `0.30` bar.
- **Real, weak taste exists, but trial noise swamps it:** between-subject deviation similarity transfers across disjoint rule-3 molecule halves (Mantel $r = 0.523$ raw, **`0.316`** affine-adjusted, $p = 0.0005$), proving individual taste is not zero, merely too small relative to single-trial noise ($\sigma \approx 16.5$) to support a single-trial pleasantness predictor.
- **Concentration drives detection, not valence:** high vs. low dilution shifts detection rate from **`62.5%` to `87.8%`** while explaining only **`0.58%`** ($R^2 = 0.0058$) of within-subject pleasantness variance.
- **Verdict & ethical boundary (M1 pleasantness):** **STOP** on pleasantness at Milestone 1 (`36/55` pass ceiling, but stability `0.169 < 0.30` and headroom `+0.022 < +0.05` both fail).
- **Milestone 2 (individual detection & specific anosmia) — STOP at Phase 1:** Despite wide raw detection rates (`39.4%–100%`), a 1-parameter personal sensitivity offset added to LOSO stimulus detectability (`Floor c`, Rasch additive-logit, out-of-fold under rule-3 splits) achieves **median ROC AUC `0.862`** across all `956` valid stimuli (`Brier 0.117`, `BSS 0.312`). On the `40` matched repeats, Floor (c) Brier (**`0.116`**) sits directly at the exact distribution-free Bayes trial-noise floor ($\frac{1}{2}P(Y_1 \ne Y_2) = \mathbf{0.113}$; median headroom **`−0.0015`**, BSS headroom `−0.013`). Cross-dilution Floor-c residual stability is indistinguishable from zero (**`r = 0.012 [−0.005, +0.032]`**, affine `0.015 [−0.006, +0.032]`), repeat-pair residual reliability is `0.050`, and high-consensus (`≥ 80%`) double-miss rates show zero excess over independent trials (`0.000` vs `0.009` / `0.003`), though faint shared structure exists (`affine Mantel r = 0.163`, $p = 0.0005$). All three Phase 1 gates fail; Phase 2 models do not run.
- **Founding ethical exclusion:** `sw-odor-judge` is never used to score, rank, or evaluate people, and demographic columns are excluded as model inputs.

---

## 6. Six Reusable Warnings for Computational Olfaction

Across all four repositories, six methodological traps recurred that are easy to miss without pre-registered controls:

1. **Row counts masquerade as sample sizes:** `24,735` M2OR pairs (`180` molecules, `719` orphan receptors), `654,440` MIUN rows (`132` exposures), `1.43M` Keller rows (`55` people).
2. **Pre-exposure clean air leaks the label:** `0.71–0.79` accuracy on UCI wind-tunnel clean air; `3.29×–3.63×` concentration resolution on MIUN pre-release air via baseline carryover. Never score a gas-sensor pipeline without scoring its pre-exposure window identically.
3. **Pooled micro metrics & naive floors flatter empty models:** constant base-rate prediction hits `0.775` pooled micro AUC on GS+LF; molecular weight hits `0.664` macro AUC; receptor breadth hits `0.75–0.79` AUC on M2OR; the 54-person average hits `0.497` on Keller pleasantness.
4. **Gain control helps identity and breaks intensity:** normalisation or synaptic depression discards concentration—raising drift classification accuracy while inverting plume source-distance contrast (`14.3× → 0.5×`).
5. **Pairwise human agreement understates the population floor:** comparing self-retest (`0.52`) to one other noisy person (`0.29`) creates illusory headroom that disappears once the other `54` raters are averaged (`0.497`).
6. **Graph networks can be blind to clinical volatiles:** a bond-based message-passing architecture has no edges on single-heavy-atom molecules like H₂S (`0.92` odorless), and Morgan fingerprints collapse below ~5 bits (`H₂S`, `CH₃SH`, `DMS`).

---

## 7. What Is Closed vs. What Would Unblock the Next Step

| Track | Status | What would genuinely unblock progress |
|---|---|---|
| Receptor prediction from public data (`sw-enose` + `sw-qsor` M5) | **Closed** | Wet-lab deorphanisation covering the `719` unliganded human ORs (especially breath VSC EC50s) |
| Missing-label ranking losses on GS+LF (`sw-qsor` M7) | **Closed** | Richer independent perceptual panels, or shifting focus from ranking to **calibration** / **odour mixtures** / **small-molecule architectures** |
| Single-trial pleasantness & detection judge on Keller 2016 (`sw-odor-judge` M1–M2) | **Closed** (both pleasantness and detection stopped at Phase 1 gates) | Multi-trial repeated ratings / 3-AFC forced-choice threshold datasets per subject to lift the single-trial noise floor (`0.508` pleasantness ceiling; `0.113` Bayes Brier detection floor) |
| Breath sulfur quantification from public MOX data (`sw-ppb` M1–M2) | **Closed** for MIUN class; **unmeasured** below `1 ppm`; `k=5 × 3` fresh recalibration burden quantified at ppm | A dedicated **sub-ppm hardware rig** (`10–500 ppb` H₂S/CH₃SH/DMS, `80–95%` RH, randomised exposure order with verified zero-air purge, plus periodic `≥ 5`-point fresh recalibration) |
| Minor `sw-enose` backlog | Open, low priority | Muezzinoglu antennal-lobe test on `temporal.py`; wind-tunnel cross-condition Q2; `k=1,2` drift recalibration |
