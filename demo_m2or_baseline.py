"""Step 1 of modelling receptor responses: how much room is there for chemistry?

Project venv. The question behind this is whether a model can supply receptor responses that
nobody has measured. Two routes are already ruled out: fitting the 13 measured EC50s of one
receptor fails to extrapolate, and the authors' own QM/MM binding energies do not order their
own measurements (`demo_or2t11_ec50.py`). This is the third route, a statistical model over all
the published screening data.

Before any chemistry is tried, this measures what can be predicted **without** it. Two facts
about the data give a lot away for free: some receptors respond to almost anything, and some
odorants activate almost everything. A chemistry model that beats chance but not those is
learning nothing about molecules. This is the same discipline as the wind-tunnel clean-air
control.

The splits, fixed before any number was computed, because they ask different questions:
  - **random pairs**: both the receptor and the odorant are seen in training. The easy case,
    and the one that flatters a model most.
  - **unseen odorants**: whole molecules held out. This is the case that matters for a gas with
    no measurement anywhere, such as the breath sulfur compounds. Note that the per-odorant
    rate is then unavailable by construction, so the chemistry-free floor is lower.
  - **unseen receptors**: whole receptors held out.
Only 5% of pairs are responsive, so accuracy is useless here; scored by ROC AUC (0.5 is chance)
and average precision (0.05 is chance).
"""
import os

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from sw_enose.m2or_matrix import load_matrix, observed

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "data/m2or/repo/M2OR_20230428.csv")
rng = np.random.default_rng(0)

m = load_matrix(CSV)
R, O, Y = observed(m)
n_rec, n_od = m["y"].shape
print(f"{len(Y)} screened pairs, {n_rec} receptors x {n_od} odorants, "
      f"{len(Y) / (n_rec * n_od):.1%} dense, {Y.mean():.1%} responsive")

K = 5
folds = {"random pairs": rng.integers(0, K, len(Y)),
         "unseen odorants": rng.integers(0, K, n_od)[O],
         "unseen receptors": rng.integers(0, K, n_rec)[R]}


def rates(idx, keys, n, prior):
    """Smoothed response rate per receptor or per odorant, from training pairs only."""
    s = np.full(n, prior * 5.0)
    c = np.full(n, 5.0)                      # pseudo-counts: 5 observations of the global rate
    np.add.at(s, keys[idx], Y[idx])
    np.add.at(c, keys[idx], 1.0)
    return s / c


MODELS = ("global rate", "receptor rate", "odorant rate", "receptor x odorant")
print(f"\n   {'split':18s} {'model':20s} {'ROC AUC':>8s} {'avg precision':>14s}")
best = {}
for split, fold in folds.items():
    for model in MODELS:
        pred = np.zeros(len(Y))
        for k in range(K):
            tr, te = fold != k, fold == k
            if not te.any() or not tr.any():
                continue
            prior = Y[tr].mean()
            rr, oo = rates(tr, R, n_rec, prior), rates(tr, O, n_od, prior)
            p = {"global rate": np.full(te.sum(), prior),
                 "receptor rate": rr[R[te]],
                 "odorant rate": oo[O[te]],
                 "receptor x odorant": rr[R[te]] * oo[O[te]] / prior}[model]
            pred[te] = p
        auc = roc_auc_score(Y, pred) if len(set(pred)) > 1 else 0.5
        ap = average_precision_score(Y, pred)
        best[(split, model)] = auc
        print(f"   {split:18s} {model:20s} {auc:8.3f} {ap:14.3f}")
    print()

print(f"""What this means for the next step:
 - **Random pairs are the wrong test.** Knowing only how broadly tuned each receptor is and how
   promiscuous each odorant is already gives AUC {best[('random pairs', 'receptor x odorant')]:.2f} with no chemistry at all. Any
   chemistry model evaluated this way would look good for the wrong reason.
 - **Unseen odorants is the honest test** and the one that matters for a molecule nobody has
   screened. There the odorant rate is unavailable by construction, and the floor drops to
   {best[('unseen odorants', 'receptor rate')]:.2f} (receptor tuning breadth alone). **That gap is the room chemistry has to
   earn.** A descriptor model must beat {best[('unseen odorants', 'receptor rate')]:.2f} on this split to have learned anything
   about molecules rather than about which receptors say yes often.
 - Note the asymmetry between the two held-out splits: it says how much of the signal lives in
   receptors versus in odorants, before any structure is considered.

Step 2 needs molecular structures. The file carries InChIKeys for all {n_od} odorants but no
SMILES and a CID for only 53, so structures have to be resolved from an external chemical
database first.""")
