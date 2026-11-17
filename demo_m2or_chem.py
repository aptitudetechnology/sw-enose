"""Step 2: does molecular structure predict which receptors respond?

Project venv. The bar was fixed in `receptor-prediction-plan.md` before any of this was run:

  Scored on the held-out-odorant split, against the chemistry-free floor (receptor response
  rate alone; per-fold mean 0.791 on this split -- the 0.712 once written here was the pooled
  figure from a different split and is not what the verdict uses), a model passes only if
    - mean ROC AUC gain is at least +0.05, and
    - the gain is positive in at least 4 of the 5 folds, and
    - it also passes a scaffold split (whole Bemis-Murcko groups held out) by at least +0.03.
  Anything less is a failure and the route closes. No tuning after seeing the test score.

The prior recorded in the plan was against passing: 24,735 pairs rest on only 180 distinct
molecules, so a fold trains on about 144 of them.

Three models. The first two describe each pair by the receptor's training-fold response rate
plus the 20 capped descriptors of the odorant, so receptor identity enters only through that
rate and any gain is attributable to structure.

**The third was added after the first two failed**, and is declared as such. Those two could
not express the hypothesis actually at stake: a receptor does not respond to "chemistry in
general" but to particular kinds of molecule, and with only a scalar response rate standing in
for the receptor, no model can learn that. The third adds, for each receptor, the mean
descriptor profile of the molecules it responded to **in the training fold only**, and the
similarity between the test molecule and that profile. This is the natural form of the
hypothesis. Adding a third attempt after seeing two fail makes a pass easier to reach by luck,
which is noted here and weighs against the result if it passes; the bar itself is unchanged.
"""
import os

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from sw_enose.chem import NAMES, descriptors, load_structures, scaffold
from sw_enose.m2or_matrix import load_matrix, observed

HERE = os.path.dirname(os.path.abspath(__file__))
m = load_matrix(os.path.join(HERE, "data/m2or/repo/M2OR_20230428.csv"))
struct = load_structures(os.path.join(HERE, "data/m2or/odorant_structures.csv"))
R, O, Y = observed(m)
n_rec, n_od = m["y"].shape

D = np.array([descriptors(struct[k]) for k in m["odorants"]])
scaf = np.array([scaffold(struct[k]) for k in m["odorants"]])
groups = {s: i for i, s in enumerate(sorted(set(scaf)))}
scaf_id = np.array([groups[s] for s in scaf])
print(f"{len(Y)} pairs, {n_rec} receptors, {n_od} molecules, {Y.mean():.1%} responsive")
print(f"{len(NAMES)} descriptors; {len(groups)} Bemis-Murcko scaffold groups "
      f"({(scaf == '').sum()} acyclic molecules share one)")

K = 5
rng = np.random.default_rng(0)
SPLITS = {"held-out odorants": rng.integers(0, K, n_od),
          "held-out scaffolds": rng.integers(0, K, len(groups))[scaf_id]}

MODELS = {"logistic": lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000)),
          "gradient boosting": lambda: HistGradientBoostingClassifier(random_state=0)}
WITH_PROFILE = "gradient boosting + agonist profile"


def agonist_profile(tr):
    """Per receptor: mean descriptor vector of the molecules it responded to in training.

    Receptors with no training agonist get the overall mean of responsive molecules. Uses
    training pairs only, so nothing leaks from the held-out molecules.
    """
    Z = (D - D.mean(0)) / np.where(D.std(0) > 0, D.std(0), 1.0)
    pos = tr & (Y == 1)
    overall = Z[O[pos]].mean(0) if pos.any() else np.zeros(Z.shape[1])
    s = np.zeros((n_rec, Z.shape[1]))
    c = np.zeros(n_rec)
    np.add.at(s, R[pos], Z[O[pos]])
    np.add.at(c, R[pos], 1.0)
    prof = np.where(c[:, None] > 0, s / np.maximum(c, 1)[:, None], overall)
    return Z, prof


def receptor_rate(tr):
    prior = Y[tr].mean()
    s, c = np.full(n_rec, prior * 5.0), np.full(n_rec, 5.0)
    np.add.at(s, R[tr], Y[tr])
    np.add.at(c, R[tr], 1.0)
    return s / c


def run(split_name, od_fold):
    fold = od_fold[O]
    floor = np.zeros(len(Y))
    allm = list(MODELS) + [WITH_PROFILE]
    preds = {k: np.zeros(len(Y)) for k in allm}
    per_fold = {k: [] for k in allm + ["floor"]}
    for k in range(K):
        tr, te = fold != k, fold == k
        if not te.any() or len(set(Y[tr])) < 2:
            continue
        rr = receptor_rate(tr)
        floor[te] = rr[R[te]]
        X = np.c_[rr[R], D[O]]
        for name, make in MODELS.items():
            preds[name][te] = make().fit(X[tr], Y[tr]).predict_proba(X[te])[:, 1]
        Z, prof = agonist_profile(tr)
        dot = np.einsum("ij,ij->i", Z[O], prof[R])
        dist = np.linalg.norm(Z[O] - prof[R], axis=1)
        cos = dot / np.maximum(np.linalg.norm(Z[O], axis=1) * np.linalg.norm(prof[R], axis=1), 1e-9)
        Xp = np.c_[X, dot, dist, cos]
        preds[WITH_PROFILE][te] = (HistGradientBoostingClassifier(random_state=0)
                                   .fit(Xp[tr], Y[tr]).predict_proba(Xp[te])[:, 1])
        per_fold["floor"].append(roc_auc_score(Y[te], floor[te]) if len(set(Y[te])) > 1 else np.nan)
        for name in allm:
            per_fold[name].append(roc_auc_score(Y[te], preds[name][te])
                                  if len(set(Y[te])) > 1 else np.nan)
    print(f"\n{split_name} (chemistry-free floor in the first row)")
    print(f"   {"model":36s} {'pooled AUC':>10s} {'avg prec':>9s} {'mean fold AUC':>14s} "
          f"{'gain':>7s} {'folds up':>9s}")
    f_auc = np.nanmean(per_fold["floor"])
    print(f"   {'receptor rate only':20s} {roc_auc_score(Y, floor):10.3f} "
          f"{average_precision_score(Y, floor):9.3f} {f_auc:14.3f} {'':>7s} {'':>9s}")
    out = {}
    for name in allm:
        g = np.array(per_fold[name]) - np.array(per_fold["floor"])
        out[name] = (float(np.nanmean(g)), int(np.nansum(g > 0)), int(np.sum(~np.isnan(g))))
        print(f"   {name:36s} {roc_auc_score(Y, preds[name]):10.3f} "
              f"{average_precision_score(Y, preds[name]):9.3f} "
              f"{np.nanmean(per_fold[name]):14.3f} {out[name][0]:+7.3f} "
              f"{out[name][1]:>4d}/{out[name][2]:<4d}")
    return out


res = {s: run(s, f) for s, f in SPLITS.items()}

print("\nAgainst the bar fixed in receptor-prediction-plan.md:")
verdicts = {}
for name in list(MODELS) + [WITH_PROFILE]:
    g1, up1, n1 = res["held-out odorants"][name]
    g2, _, _ = res["held-out scaffolds"][name]
    c1, c2, c3 = g1 >= 0.05, up1 >= 4, g2 >= 0.03
    verdicts[name] = c1 and c2 and c3
    print(f"   {name}: odorant gain {g1:+.3f} (needs >= +0.050) {'PASS' if c1 else 'FAIL'}; "
          f"{up1}/{n1} folds up (needs >= 4) {'PASS' if c2 else 'FAIL'}; "
          f"scaffold gain {g2:+.3f} (needs >= +0.030) {'PASS' if c3 else 'FAIL'}")
print(f"\nVerdict: {'PASSES' if any(verdicts.values()) else 'FAILS'} "
      f"({sum(verdicts.values())} of {len(verdicts)} models clear every condition).")
