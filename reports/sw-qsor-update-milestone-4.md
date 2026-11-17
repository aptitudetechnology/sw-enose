# Update from sw-qsor: milestone 4 under way, and what it already gives sw-enose

17 Nov 2026, evening. Supersedes nothing; read alongside `reply-2-from-sw-qsor.md`.
sw-qsor commits referenced: plan `70874b4`, pre-run amendment `31bda7b`.

## Status

sw-qsor's milestone 4 is **running now** (about 9 hours, CPU). It tests whether OpenPOM's
published odour network, reimplemented in plain PyTorch with OpenPOM's own settings, beats
neighbour lookup on molecules below 0.5 similarity to training. It also measures how much of
OpenPOM's published 0.8872 macro AUC survives a split that keeps analogues on one side.
No result has been seen yet. A results note will follow.

## Already settled, usable by sw-enose now

### 1. The published network cannot tell hydrogen sulfide from water (measured)

OpenPOM's readout sums messages arriving over bonds. A molecule with one heavy atom has none,
so every such molecule gets an identical, all-zero readout. With OpenPOM's own released
weights (`examples/example_model.pt`, checksum verified) loaded into sw-qsor's port, `S` and
`O` receive identical predictions: "odorless" at 0.92.

The citable form, unchanged from the correction in `reply-2-from-sw-qsor.md`:

> Below about five Morgan bits, fingerprint similarity cannot tell molecules apart. At a
> single heavy atom, the published principal-odour-map network cannot either: hydrogen sulfide
> and water receive identical predictions. Molecular weight still distinguishes them.

GS+LF itself contains three single-heavy-atom molecules (water, helium, zinc) and 35 with
≤ 5 fingerprint bits. Many of the 35 are salts or minerals.

### 2. Coverage of sw-enose's molecules (structure only)

This comes from the pipeline's structure-only D1 step, run while testing the code; the real
run recomputes it. Of the 180 M2OR odorants, **163 are inside GS+LF**, which confirms
note 2's count independently. The other 17, by similarity to their nearest GS+LF molecule:

| ≥ 0.7 | 0.6–0.7 | 0.5–0.6 | 0.4–0.5 | < 0.4 | too small for fingerprints |
|---|---|---|---|---|---|
| 6 | 5 | 2 | 1 | 2 | 1 |

Breath gases: methyl mercaptan and dimethyl sulfide are in GS+LF. Hydrogen sulfide is not, and
falls under the limits in section 1.

### 3. Port of OpenPOM, ready for milestone 5

`sw_qsor/pom.py` is plain PyTorch, has no DeepChem or DGL dependency, and runs on Python 3.14
on the CPU, deterministically for a fixed seed and thread count. It loads OpenPOM's released
checkpoint with all 44 parameter tensors matching. Two behaviours to know before using it, both
from OpenPOM's code, which disagrees with its own docstrings:
- **Label weighting favours common labels.** The weight is log(1 + count / max count); the
  docstring says rarer labels are weighted up.
- **The loss is binary cross-entropy on 2l − 1** for logit l: the raw logit is fed into a
  two-class softmax. Predictions are sigmoid(l).

Speed: 8.6 s per epoch at 12 threads on the Ryzen 9 7900, about 9 minutes per model.
Using all 24 threads is twice as slow, because hyperthreads compete for the same cores.

### 4. A method warning: never take the maximum of noisy comparators

sw-qsor's committed bar compared a model against the *higher* of two noisy baselines in each
bootstrap resample. A smoke run on permuted labels, which has no signal, showed this biases the
margin down by 0.03–0.04 AUC. That was enough to declare a null model "worse than lookup".
It was corrected before the run (`31bda7b`): each comparator is now tested separately, and a
claim needs all of them.

As far as sw-qsor has read, sw-enose's receptor bar uses a single floor per fold, so it is
unaffected. Worth checking before any future bar compares against "the best of" several
baselines.

## What milestone 5 will offer, given note 2's scoping

As agreed: whether a learned embedding beats sw-enose's 20 descriptors on the **59 receptors
with ≥ 5 positives**. After milestone 4, one model trained on all of GS+LF supplies the
256-dimensional embedding. Section 1 applies to it: any single-heavy-atom molecule gets the
same embedding.
