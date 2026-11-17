"""Breath sulfur gases on real sensor data: can methyl mercaptan be told from hydrogen sulfide?

Needs the project venv (scikit-learn) and `scripts/fetch_miun_sulfur.sh`.

Why: the receptor route is blocked. Of the three gases of oral malodour, H2S has no human
receptor known to respond to it, dimethyl sulfide has never been tested on one, and methanethiol
has a measured response on OR2T11 but no EC50 (`data/li2016/`, `demo_or2t11_ec50.py`). A sensor
front end needs none of that. This asks what a 4-sensor array can do on two of the three gases,
with the controls the wind-tunnel work showed to be necessary.

The dataset (Hussain 2023, see `sw_enose/sulfur.py`): 132 exposures, 2-25 ppm, 20-50% humidity,
sensor outputs already in ppm. **Each gas runs in blocks of consecutive exposures** (6 blocks
each, every block a single gas), the same confound that made the wind-tunnel results
unreadable.

Protocol: **leave-one-block-pair-out**. Each fold holds out one CH3SH block and one H2S block
together and trains on the other ten, so no test exposure shares a block with any training
exposure, and every test fold still contains both gases. All 36 pairs are used. Scored by
balanced accuracy (mean of the two per-class recalls), so chance is exactly 0.50 however uneven
the blocks are.

(A first version of this demo used leave-one-block-out. That cannot work here: every block is a
single gas, so each test fold held one class only and "accuracy" measured which label the
classifier happened to favour, not whether it could tell the gases apart. The protocol was
replaced for that structural reason, before any conclusion was drawn from it.)

Decision rules, fixed before running:
1. **Negative control.** Features from the clean-air window *before* each exposure must not
   predict which gas is about to be released. Clearly above 0.50 means block identity is
   leaking, and every other number must be read as the margin over it.
2. **Concentration control.** The true concentration alone must not predict the gas (the two
   span the same 2-25 ppm range). If it does, the design is confounded.
3. **Pattern vs magnitude.** If the four sensors carry gas identity in their *pattern*, then
   L2-normalising each response (which discards overall magnitude, and with it most of the
   concentration signal) should not hurt. If it collapses, the classifier was reading
   intensity, not identity.
4. **The project's standing question.** Does the biomimetic stage (Olsen divisive
   normalisation) beat the generic alternative (log then L2), as it failed to on the drift
   data? Same classifiers, same folds.
"""
import itertools
import os
import warnings

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from sw_enose.sulfur import exposures, load_miun, pre_features, response

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data/miun_sulfur/DATASET01.csv")

data = load_miun(DATA)
exps = exposures(data)
y = np.array([e.label for e in exps])
block = np.array([e.block for e in exps])
ppm = np.array([e.ppm for e in exps])
rh = np.array([e.humidity for e in exps])
R = np.array([response(data, e) for e in exps])          # peak above the air level, 4 sensors
P = np.array([pre_features(data, e) for e in exps])      # clean-air window before each exposure

blocks_of = {g: sorted({b for b, l in zip(block, y) if l == g}) for g in (1, 2)}
PAIRS = list(itertools.product(blocks_of[1], blocks_of[2]))
print(f"{len(exps)} exposures ({(y == 1).sum()} CH3SH, {(y == 2).sum()} H2S), "
      f"{len(blocks_of[1])} + {len(blocks_of[2])} single-gas blocks, {len(PAIRS)} held-out pairs; "
      f"{ppm.min():g}-{ppm.max():g} ppm, {rh.min():.0f}-{rh.max():.0f}% RH")

CLF = {"logreg": lambda: LogisticRegression(max_iter=5000),
       "RBF SVM": lambda: SVC(kernel="rbf"),
       "5-NN": lambda: KNeighborsClassifier(5)}


def balanced(true, pred):
    return float(np.mean([(pred[true == g] == g).mean() for g in (1, 2)]))


def cv(X, clfs=CLF):
    """Balanced accuracy on each of the 36 held-out block pairs (chance 0.50)."""
    out = {k: [] for k in clfs}
    for b1, b2 in PAIRS:
        te = (block == b1) | (block == b2)
        tr = ~te
        for k, make in clfs.items():
            p = make_pipeline(StandardScaler(), make()).fit(X[tr], y[tr]).predict(X[te])
            out[k].append(balanced(y[te], p))
    return {k: np.array(v) for k, v in out.items()}


def l2(X):
    n = np.linalg.norm(X, axis=1, keepdims=True)
    return X / np.where(n > 0, n, 1.0)


def olsen(A, n=1.5, sigma=12.0, m=10.63, rate=250.0):
    """Olsen 2010 divisive normalisation, as used on the drift data (demo_drift_mechanisms.py)."""
    orn = np.clip(A, 0, None) * rate
    s = m * orn.mean(1, keepdims=True) * 24 / 190.0
    x = orn ** n
    return 165.0 * x / (x + s ** n + sigma ** n)


def line(label, X):
    acc = cv(X)
    print(f"   {label:33s} " + "  ".join(f"{k} {v.mean():.3f}+-{v.std():.2f}"
                                         for k, v in acc.items()))
    return acc


print("\n1-2. Controls (rules 1 and 2): these must stay near 0.50.")
ctrl_pre = line("clean air before the exposure", P)
ctrl_ppm = line("true concentration alone", ppm.reshape(-1, 1))
ctrl_rh = line("humidity alone", rh.reshape(-1, 1))

print("\n3-4. Gas identity from the four sensors during the exposure (chance 0.50).")
res = {"raw peak response": line("raw peak response", R),
       "L2 (pattern only)": line("L2-normalised (pattern only)", l2(R)),
       "log then L2 (generic)": line("log then L2 (generic)", l2(np.log1p(np.clip(R, 0, None)))),
       "Olsen (biomimetic)": line("Olsen normalisation (biomimetic)", olsen(R))}

print("\n5. The clean-air control is not at chance, so the gain over it is what counts.")
print("   Paired by fold and classifier: gas-on feature minus the same classifier's clean-air")
print("   score on the same held-out pair of blocks.")
for label, acc in res.items():
    gains = {k: acc[k] - ctrl_pre[k] for k in CLF}
    print(f"   {label:33s} " + "  ".join(
        f"{k} {g.mean():+.3f} ({(g > 0).sum()}/{len(g)} folds)" for k, g in gains.items()))

best_ctrl = max(v.mean() for v in ctrl_pre.values())
best = max((v.mean(), f"{k} / {c}") for k, d in res.items() for c, v in d.items())
best_gain = max((acc[k] - ctrl_pre[k]).mean() for acc in res.values() for k in CLF)
print(f"""
Reading it:
 - Concentration and humidity are at chance, so the design is not confounded by either (rule 2).
 - **The clean-air control is not at chance**: up to {best_ctrl:.2f} against 0.50. Something
   about the apparatus before a release carries a hint of the gas to come, as in the wind
   tunnel, though far weaker: there it reached 0.90 within a single day. So the honest claim
   is the margin over it, not the raw score.
 - Best gas-on result {best[0]:.2f} ({best[1]}); best paired gain over the matched control
   {best_gain:+.3f}. The gases are genuinely distinguishable, with a smaller margin than the
   headline accuracy suggests.
 - Rule 3 (pattern vs magnitude): L2 normalisation, which throws away overall intensity, does
   not hurt and helps logistic regression a lot, so identity is carried by the pattern across
   the four sensors rather than by how strongly they respond.
 - Rule 4: Olsen and log-then-L2 land within the fold-to-fold spread of each other, as on the
   drift data. The biomimetic form again adds nothing a generic compression does not.
Limits no classifier can fix: two of the three breath gases (no dimethyl sulfide), lab air
rather than breath, four sensors whose models are not stated, outputs already calibrated to ppm
by someone else, and above all the concentration range. Breath holds these gases at 5-1,500 ppb
(`data/breath_vsc/`); 2-25 ppm is 18-250x above the diagnostic cutoffs even at its lower bound.
This is a gas-discrimination result, not a breath-meter result.""")
