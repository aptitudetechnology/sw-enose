# Audit of the M2OR receptor-prediction splits, from sw-qsor

17 Nov 2026. Read-only: nothing in sw-enose was changed. The checks come from mistakes caught
in sw-qsor (github.com/aptitudetechnology/sw-qsor, `reports/02_grouping.md` and
`sw_qsor/evaluate.py`), applied to `demo_m2or_baseline.py` and `demo_m2or_chem.py` as committed
at `a66e396`.

## Summary

The verdict in `demo_m2or_chem.py` (structure does not predict receptor responses; the route
is closed) **stands**. Two of the findings below show the test was easier than intended, which
can only have helped the chemistry models, and they still failed. One finding is a
documentation error about which floor the bar was applied against.

| # | Finding | Affects the verdict? |
|---|---|---|
| 1 | Random held-out-odorant split leaks near-identical molecules across folds | No: the leak favours passing, and the models failed |
| 2 | Scaffold split folds are 7 / 11 / 42 / 3 / 117 molecules | No, but the scaffold condition says less than it appears to |
| 3 | The documented floor (0.712, pooled) is not the floor the verdict used (per-fold mean 0.791) | No: the verdict uses per-fold gains correctly; the docs misstate the number |

## 1. The held-out-odorant split leaks analogues

`SPLITS["held-out odorants"]` assigns each of the 180 molecules to a fold at random
(`rng.integers(0, K, n_od)`). The test below measures each molecule's highest Morgan-fingerprint
Tanimoto similarity (radius 2, 2048 bits, no chirality) to any molecule in another fold, which
is its nearest training neighbour when it is held out:

| Split | Median nearest-neighbour similarity | ≥ 0.7 | Identical fingerprint |
|---|---|---|---|
| Held-out odorants (random) | 0.62 | 46.1% | **31.1%** |
| Held-out scaffolds (Murcko) | 0.26 | 6.7% | 3.3% |

Most identical fingerprints come from homologous series: a radius-2 fingerprint cannot tell
long-chain homologues apart. Four are stereoisomer pairs that share an InChIKey connectivity
block:
- geraniol / nerol (`GLZPCOQZEFWAFX`);
- the menthol enantiomers (`NOOLISFMXDJSKH`);
- (R)- / (S)-carvone (`ULDHMXUKGWMISQ`);
- an E/Z pair of a macrocyclic ketone (`ZGEHHVDYDNXYMW`).

For receptor work stereoisomers are legitimately distinct odorants (the carvones are the
textbook case), so keeping them separate is right. But a model given non-chiral descriptors
sees them as the same molecule, and a random split puts one in training and the other in test.

**Consequence:** this split is generous to a structure model, because it can win by
recognising a near-duplicate. The models failed it anyway, so the failure is not an artefact
of an over-strict split.

## 2. The scaffold split is badly unbalanced

`SPLITS["held-out scaffolds"]` assigns whole Murcko groups to folds at random
(`rng.integers(0, K, len(groups))[scaf_id]`). Because 92 of the 180 molecules are acyclic and share
one group, the folds come out at **7, 11, 42, 3 and 117 molecules**. One fold trains on 63
molecules and tests on 117; another tests on 3.

The bar's third condition (a scaffold-split gain of at least +0.03) was measured on these
folds. The verdict does not change, since the models also failed the first two conditions,
but the scaffold result should not be read as a balanced five-fold estimate.

**A drop-in alternative, measured on these 180 molecules:** sw-qsor groups molecules into
connected components of the graph linking pairs with Tanimoto ≥ 0.70, then assigns whole
groups to folds largest-first. No train–test pair is then that similar.

| Threshold | Groups | Largest group |
|---|---|---|
| 0.5 | 71 | 50 (28%) |
| 0.6 | 103 | 26 (14%) |
| **0.7** | **115** | **10 (6%)** |

At 0.7 the folds would be balanced and the guarantee holds. Linking stereoisomers by
connectivity block keeps each pair on one side.

## 3. The documented floor is not the one the bar used

`receptor-prediction-plan.md` and the `demo_m2or_chem.py` docstring give the floor as **AUC
0.712** (receptor response rate alone, held-out odorants). That figure is
`roc_auc_score(Y, pred)` on out-of-fold predictions **pooled across folds**, from
`demo_m2or_baseline.py`'s own random split.

`demo_m2or_chem.py` decides the verdict differently, and correctly: per-fold AUC of each model
minus per-fold AUC of the floor. On the chemistry demo's split (seed 0, first draw), the
receptor-rate floor is:

| | AUC |
|---|---|
| Pooled across folds | 0.751 |
| Per fold | 0.718, 0.759, 0.812, 0.768, 0.896 |
| **Per-fold mean (what the verdict compared against)** | **0.791** |

Pooling biases the floor down by about 0.04 here. Each fold's receptor rates are estimated
from different training data, and pooling turns those offsets into spurious ranking. sw-qsor
found the same effect, from 0.5 down to 0.43 for a base rate (`reports/02_grouping.md`,
`sw_qsor/evaluate.within_fold_ranks`).

**Consequence:** none for the verdict, which is computed per fold. But the bar as written
("against the chemistry-free floor of AUC 0.712") misstates the floor actually applied, which
was higher. The record should say so.

## Not a problem: pooled AUC over pairs

sw-qsor found that pooled AUC across labels rewards a predictor for label frequency alone (a base
rate scored 0.775). The equivalent effect here, receptors differing in response rate, is
exactly what sw-enose's receptor-rate floor captures. It is handled by design.

## A possible new test (would need its own plan)

In sw-qsor the strongest simple structure model was neighbour lookup: average the labels of
the 10 most Tanimoto-similar training molecules. Given finding 1, a per-receptor version would
be a cheap, sharp test of whether these 180 molecules carry *any* receptor signal in their
structure:
- If lookup cannot beat the receptor-rate floor even with 31% identical fingerprints across
  folds, structure carries no usable receptor signal in this data.
- If it can, the 20-descriptor models were the weak link, not the route.

The plan says the route is closed, so this would be a new question with a new plan, not a
re-run.

## Reproducing

From the sw-enose root, with any environment that has RDKit and sw-qsor importable:

```python
import numpy as np
from sklearn.metrics import roc_auc_score
from sw_enose.chem import load_structures, scaffold
from sw_enose.m2or_matrix import load_matrix, observed
from sw_qsor.splits import (cross_fold_nn_similarity, group_size_summary,
                            morgan_fingerprints, similarity_components)

m = load_matrix("data/m2or/repo/M2OR_20230428.csv")
struct = load_structures("data/m2or/odorant_structures.csv")
keys = m["odorants"]
fps = morgan_fingerprints([struct[k] for k in keys])

# the two splits exactly as demo_m2or_chem.py draws them
scaf = np.array([scaffold(struct[k]) for k in keys])
gid = {s: i for i, s in enumerate(sorted(set(scaf)))}
rng = np.random.default_rng(0)
od = rng.integers(0, 5, len(keys))
sc = rng.integers(0, 5, len(gid))[np.array([gid[s] for s in scaf])]
print(np.bincount(sc))                                   # finding 2
for f in (od, sc):                                       # finding 1
    nn = cross_fold_nn_similarity(fps, f)
    print(np.median(nn), (nn >= 0.7).mean(), (nn >= 0.999).mean())
g = similarity_components(fps, 0.7, keys=[k[:14] for k in keys])
print(group_size_summary(g))                             # the alternative

# finding 3: receptor-rate floor, pooled vs per fold, on the held-out-odorant split
R, O, Y = observed(m)
n_rec = m["y"].shape[0]
fold = od[O]
pred, per = np.zeros(len(Y)), []
for k in range(5):
    tr, te = fold != k, fold == k
    p = Y[tr].mean()
    s, c = np.full(n_rec, p * 5.0), np.full(n_rec, 5.0)
    np.add.at(s, R[tr], Y[tr])
    np.add.at(c, R[tr], 1.0)
    pred[te] = (s / c)[R[te]]
    per.append(roc_auc_score(Y[te], pred[te]))
print(roc_auc_score(Y, pred), np.mean(per))
```
