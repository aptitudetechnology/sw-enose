# Plan: predicting receptor responses from molecular structure

Written 17 Nov 2026, after step 1 (`demo_m2or_baseline.py`) and before any chemistry has been
tried. Decision rules below are fixed now so that they cannot be adjusted to fit a result.

## Is "modelling the biochemistry" more plausible than we thought?

**For a different and weaker question, yes. For the question that was actually blocked, no.**
Keeping these apart is the point of this document.

What has **not** changed. Two routes to a missing EC50 were tested and both failed:

| Route | Test | Result |
|---|---|---|
| Fit the measured EC50s of related compounds | Predict ethanethiol from the C3-C5 thiols | 3-15x off; potency rises with size over C3-C5 and ethanethiol breaks the trend |
| Physics: QM/MM binding energy | Score Li et al.'s own calculation against their own 9 measured EC50s | Pearson +0.27 (p = 0.48); H2S computed to bind more strongly than two compounds that respond, while it does not respond at all |

Nothing found since weakens either result. **Predicting potency remains ruled out**, and with
it any computed EC50 for methanethiol.

What **is** newly plausible is a different target. M2OR's screening subset supports a binary
question -- does this receptor respond to this odorant at all? -- over 24,735 measured pairs.
That is a real dataset with a well-posed test, which the EC50 subset (129 pairs, 4% dense) is
not. Whether chemistry can actually answer it is still unknown: step 1 established only the bar.

So the honest summary is that the *question* improved, not the odds on the original one.

## What this could and could not deliver

Could, if it clears the bar:
- Extend receptor coverage, which this project has repeatedly found to be its ceiling, with a
  stated held-out error and labelled `synthetic:` throughout.
- Generate **candidate receptors to test** for the breath gases: run H2S and dimethyl sulfide
  against all 1,020 receptors and see whether any is predicted responsive. That is a lead for
  an experiment, never a substitute for one.

Could not, ever, on this data:
- An EC50 for anything. The labels are binary and pool different assays and concentrations.
- An answer for methanethiol, which is already known to respond; what is missing there is
  potency.
- Anything about copper dependence, which no screening label records.

## The data (verified 17 Nov 2026, `sw_enose/m2or_matrix.py`)

- 24,735 unique (receptor, odorant) pairs, 1,020 receptors x 180 odorants, 13.5% dense, 4.0%
  responsive. 272 conflicting pairs dropped.
- **The governing number is 180, not 24,735.** The chemistry signal lives in distinct
  molecules, and 5-fold held-out-odorant CV trains on about 144 of them. This is a small-sample
  QSAR problem wearing a large-sample disguise, and it is the main risk to the whole plan.
- Screens per molecule: median 7, range 1 to 808. 128 molecules have at least one responsive
  receptor; 52 have none.
- Structures are not in the file: InChIKeys for all 180, SMILES for none, PubChem CID for 53.

## Pitfalls, named before they bite

1. **The wrong split flatters everything.** Random pairs reach AUC 0.867 with no chemistry,
   because receptor tuning breadth and odorant promiscuity are each strong predictors. Results
   on that split are meaningless for this question and will not be reported as headline.
2. **Near-duplicate molecules.** With 180 molecules, a random odorant split can put two
   close analogues either side, and the model wins by recognising a neighbour rather than by
   learning chemistry. Addressed by the scaffold split below.
3. **Few molecules, many descriptors.** RDKit offers hundreds. With ~144 training molecules,
   an unconstrained descriptor set will overfit. The descriptor count is capped in advance.
4. **The label is noisy.** "Responsive" pools assays, concentrations and thresholds across
   studies. It is weaker than an EC50 and that pooling is not modelled.
5. **Class imbalance.** 4% responsive, so accuracy is useless; scored by ROC AUC and average
   precision only.

## The question, and the bar, fixed now

**Does molecular structure predict which receptors respond, beyond what receptor tuning
breadth already gives?**

Scored on the **held-out-odorant** split, where whole molecules are unseen and the per-odorant
rate is unavailable by construction. The chemistry-free floor there is the receptor rate alone.

> **Corrected 17 Nov 2026 after an audit from sw-qsor.** This sentence originally gave the
> floor as AUC 0.712. That number is the *pooled* out-of-fold AUC from step 1's own split, and
> is not the quantity the verdict uses. The verdict compares per-fold AUCs, where the floor on
> this plan's split is 0.718 / 0.759 / 0.812 / 0.768 / 0.896, **mean 0.791**. Pooling biases
> the floor down by about 0.04, because each fold's receptor rates come from different training
> data and pooling turns those offsets into spurious ranking. The verdict is unaffected: the
> comparison was paired per fold throughout, and the bar it had to clear was therefore higher
> than the documentation stated, not lower.

A descriptor model **passes** only if, against that same floor on the same folds:
- mean ROC AUC gain is **at least +0.05**, and
- the gain is positive in **at least 4 of the 5 folds**, and
- it also passes the **scaffold split** (molecules grouped by Bemis-Murcko scaffold, whole
  groups held out) with a mean gain at least +0.03.

Anything less is reported as a failure and the route is closed, in the same way the QM/MM and
descriptor-extrapolation routes were closed. No tuning after seeing the test score; any
hyperparameter is chosen inside the training folds.

## Architecture

`sw_enose/chem.py`: resolve the 180 InChIKeys to structures, cache them in the repo as a small
committed CSV with provenance (so the lookup happens once and the result is reviewable), and
compute a **capped set of at most 20 interpretable RDKit descriptors** (molecular weight, logP,
topological polar surface area, counts of heavy atoms, rotatable bonds, H-bond donors and
acceptors, rings, and element counts including sulfur). Fingerprints are deliberately excluded
at this stage: with 144 training molecules they would overfit and would not be interpretable.

`demo_m2or_chem.py`: the model is a per-pair classifier over [receptor identity features,
molecular descriptors]. Receptor identity enters only as its training-fold response rate, so
the model cannot recover the floor's information twice. Classifiers as elsewhere in this
project: logistic regression and gradient boosting, tuned inside the training folds only.

## Order of work

1. Resolve structures for the 180 odorants and commit the table with provenance. External
   lookup of chemical identifiers only; no project information leaves the machine.
2. Compute descriptors; sanity-check a few against known values (ethanethiol MW 62.14, etc.).
3. Run the held-out-odorant and scaffold splits against the fixed bar. Report pass or fail.
4. **Only if it passes:** apply it to the breath gases as a hypothesis generator, and consider
   extending receptor coverage with the held-out error carried as uncertainty.
5. If it fails: record the result, close the route, and say plainly that receptor coverage
   cannot be extended by modelling on current public data.

## Expected outcome

Stated in advance so the result can be read honestly either way: with 144 training molecules,
a noisy pooled label, and the strong chemistry-free floor already at 0.712, **the prior is
against passing**. The most likely informative outcome is a small gain that fails the scaffold
test, which would mean the model recognises near neighbours rather than learning chemistry.
That is still worth measuring, because it bounds how far public screening data can take a
software-only nose.

## Outcome: failed, route closed (17 Nov 2026)

`sw_enose/chem.py`, `demo_m2or_chem.py`. All 180 structures resolved from PubChem and committed
(`data/m2or/odorant_structures.csv`); every SMILES round-trips to the InChIKey it was requested
for. 20 capped descriptors, 37 Bemis-Murcko scaffold groups.

Gain in ROC AUC over the chemistry-free floor, paired on the same folds:

| model | held-out odorants | folds up | held-out scaffolds | verdict |
|---|---|---|---|---|
| logistic | −0.027 | 1/5 | −0.051 | FAIL |
| gradient boosting | +0.011 | 4/5 | +0.003 | FAIL |
| gradient boosting + agonist profile | −0.008 | 2/5 | −0.033 | FAIL |

The bar was +0.05 on held-out odorants, positive in at least 4 of 5 folds, and +0.03 on
scaffolds. Nothing comes close: the best gain is +0.011, a fifth of what was required, and it
falls to +0.003 once structurally similar molecules are held out together.

The third model was added **after** the first two failed, and is declared as such in the demo.
The first two could not express the hypothesis at stake, since a receptor was represented only
by a scalar response rate and so could not prefer particular kinds of molecule. The third gave
each receptor the mean descriptor profile of its training-fold agonists and the similarity of
the test molecule to it. **It did worse than the plain model and worse than the floor.** Adding
a third attempt makes a lucky pass easier, so this strengthens rather than weakens the negative.

**Route closed.** Receptor coverage cannot be extended by modelling on current public data.
With three independent routes now tested and failed -- fitting related EC50s, QM/MM binding
energies, and descriptor models over 24,735 screening pairs -- the conclusion is not about any
one method. The binding data is the ceiling, and the way past it is measurement.

Why it fails is visible in the numbers already recorded: the 24,735 pairs rest on 180 distinct
molecules, which reduce to 37 scaffold groups, 92 of the molecules sharing the single acyclic
group. That is the real sample size for learning chemistry, and it is too small for a problem
where each of 1,020 receptors has its own preferences.

What survives: the chemistry-free floor itself is a usable and honest predictor (AUC about
0.75), and it says something real, that how broadly tuned a receptor is predicts its responses
better than anything about the molecule. That is worth stating, and it is not what one would
assume.

## Follow-up: the structural baseline this plan never ran (17 Nov 2026)

`demo_m2or_fingerprints.py`. The sibling project sw-qsor found, on 4,981 molecules, that the
model hardest to beat is **nearest-neighbour lookup on Morgan fingerprints** -- which has no
fitted parameters, so the overfitting argument used here to exclude fingerprints does not apply
to it. This plan therefore closed route 3 without running the simplest structural method.
Running it now, against this plan's bar unchanged, on the same splits from the same seed:

| model | held-out odorants | folds up | held-out scaffolds | similarity groups (secondary) |
|---|---|---|---|---|
| kNN-Tanimoto | −0.034 | 0/5 | −0.041 | −0.043 |
| RF-Morgan | −0.107 | 0/5 | −0.210 | −0.122 |

Both land **below** the chemistry-free floor on every split. The conclusion stands, now with the
strongest available baseline tested rather than the most convenient. RF-Morgan doing worst of
all vindicates this plan's original reason for capping descriptors: 2,048 bits on ~144
training molecules overfits badly.

### The diagnosis in README.md was wrong, and is corrected

The failure was attributed to 180 distinct molecules in 37 scaffold groups. That is true but
was not the binding constraint. Two measurements show it:

1. **Molecular coverage is not the problem.** Nearest-neighbour similarity to the nearest
   molecule in another fold has median **0.62** here against **0.56** in sw-qsor's GS+LF folds,
   with 46% of molecules above 0.70. These molecules are if anything *closer* together than the
   dataset where structural models work.
2. **Positives per receptor is the problem.** Median positives per receptor: **0**. Mean 0.96.
   **719 of 1,020 receptors (70%) have no known agonist at all.** In a 4/5 training split a
   receptor has on average **0.77 positive examples**. sw-qsor's smallest label had about 40
   positives in training and its largest 1,500.

So the task was never "learn one structure-property relationship from 180 molecules". It was
**1,020 separate relationships learned from under one positive example each**. No choice of
features or model repairs a training set with a median of zero positives, which is why a
parameter-free neighbour lookup fails here as badly as a forest does.

This strengthens the closure rather than weakening it, and it says what more data would have
to look like: not more molecules, but **more positives per receptor** -- that is, more
deorphanised receptors, which is exactly the measurement that is missing.

## Audit from sw-qsor (17 Nov 2026)

`reports/sw-qsor-audit-m2or-splits.md`, written by the sibling project against commit `a66e396`.
All three findings were reproduced here independently before being recorded.

| # | Finding | Effect on the verdict |
|---|---|---|
| 1 | The held-out-odorant split leaks analogues: median nearest-neighbour similarity across folds 0.62, 46.1% at >= 0.7, and **31.1% with an identical radius-2 fingerprint** (homologous series, plus four stereoisomer pairs including the carvones) | None. The leak makes the split *generous* to a structure model, which could win by recognising a near-duplicate. The models failed anyway. |
| 2 | The scaffold split is badly unbalanced: folds of **7, 11, 42, 3 and 117** molecules, because 92 of 180 are acyclic and share one Murcko group | None, but the scaffold condition is not a balanced five-fold estimate and should not be read as one. |
| 3 | The documented floor (0.712) is not the floor the verdict used (per-fold mean 0.791) | None; corrected above. |

Findings 1 and 2 both mean the test was *easier* than intended, so they strengthen the
closure rather than weakening it. Finding 2's remedy, similarity components at Tanimoto >= 0.70,
was adopted in `demo_m2or_fingerprints.py` and gives 115 groups with the largest at 6%.

**The audit's proposed new test had already been run.** It suggested a per-receptor neighbour
lookup as "a cheap, sharp test of whether these 180 molecules carry *any* receptor signal in
their structure", with the reading that failure would mean structure carries no usable receptor
signal here. `demo_m2or_fingerprints.py` is that test: kNN-Tanimoto over each receptor's
training molecules scores **-0.034 below the floor, 0 of 5 folds positive**, and below it on
all three splits. By the audit's own stated reading, structure carries no usable receptor
signal in this data.
