"""Wind tunnel: the negative control and the static baseline (run with the project venv).

Design fixed before running (see temporal-plan.md): heater 5.0 V; CO_1000 excluded (10 classes);
per-gas day split (first 70% of each gas's days train, rest test). Classifiers: tuned logistic
regression, linear SVM, RBF SVM, hyperparameters chosen by cross-validation GROUPED BY DAY inside
the training days.

Feature sets:
  negative control  -- mean resistance of each sensor in 0-20 s, before any gas. Must be near
                       chance (0.10); anything above measures day/session leakage.
  snapshot @ 90 s   -- raw resistance at t = 90 s, no baseline subtraction (the setup Dennler et
                       al. criticised).
  static, baselined -- each sensor's relative change from its own 0-20 s baseline: mean over
                       150-200 s, and the largest drop during gas (20-200 s).
Features are cached in data/uci_windtunnel/features_500V.npz (gitignored).
"""
import math
import os
import time
import warnings
import zipfile
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC, LinearSVC

from sw_enose.windtunnel import inventory, read_recording

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
ZIP = os.path.join(HERE, "data/uci_windtunnel/windtunnel251.zip")
CACHE = os.path.join(HERE, "data/uci_windtunnel/features_500V.npz")

inv = [r for r in inventory(ZIP) if r.heater_v == 5.0 and r.folder != "CO_1000"]
gases = sorted({r.gas for r in inv})

if os.path.exists(CACHE):
    c = np.load(CACHE, allow_pickle=False)
    F_pre, F_snap, F_static = c["pre"], c["snap"], c["static"]
    print(f"loaded cached features for {len(F_pre)} recordings")
else:
    t0 = time.time()
    F_pre, F_snap, F_static = [], [], []
    with zipfile.ZipFile(ZIP) as z:
        for i, r in enumerate(inv):
            rec = read_recording(z, r.name)
            t, S = rec["t"], rec["sensors"]
            base = S[t < 20.0].mean(0)
            safe = np.where(base > 0, base, 1.0)
            F_pre.append(base)
            F_snap.append(S[np.argmin(np.abs(t - 90.0))])
            steady = (S[(t >= 150) & (t < 200)].mean(0) - base) / safe
            drop = (S[(t >= 20) & (t < 200)].min(0) - base) / safe
            F_static.append(np.r_[steady, drop])
            if (i + 1) % 500 == 0:
                print(f"   {i + 1}/{len(inv)} recordings ({time.time() - t0:.0f} s)", flush=True)
    F_pre, F_snap, F_static = map(np.array, (F_pre, F_snap, F_static))
    np.savez_compressed(CACHE, pre=F_pre, snap=F_snap, static=F_static)

y = np.array([gases.index(r.gas) for r in inv])
day = np.array([r.day for r in inv])
train = np.zeros(len(inv), bool)
for g in gases:
    days = sorted({r.day for r in inv if r.gas == g})
    cut = set(days[: math.ceil(0.7 * len(days))])
    train |= np.array([(r.gas == g) and (r.day in cut) for r in inv])
test = ~train
print(f"{len(inv)} recordings, {len(gases)} gases; train {train.sum()} on "
      f"{len(set(day[train]))} days, test {test.sum()} on {len(set(day[test]))} days; "
      f"test days also in train: {len(set(day[train]) & set(day[test]))}")

MODELS = {
    "logistic": (LogisticRegression(max_iter=5000), {"clf__C": [0.01, 0.1, 1, 10, 100]}),
    "linear SVM": (LinearSVC(max_iter=20000), {"clf__C": [0.01, 0.1, 1, 10, 100]}),
    "RBF SVM": (SVC(kernel="rbf"), {"clf__C": [1, 10, 100, 1000], "clf__gamma": ["scale", 0.001, 0.01]}),
}


def score(F):
    out = {}
    for name, (clf, grid) in MODELS.items():
        pipe = make_pipeline(StandardScaler(), clf)
        pipe.steps[-1] = ("clf", clf)
        g = GridSearchCV(pipe, grid, cv=GroupKFold(5), n_jobs=-1)
        g.fit(F[train], y[train], groups=day[train])
        out[name] = float((g.predict(F[test]) == y[test]).mean())
    return out


print("\nHeld-out-day accuracy (chance 0.10):")
for fname, F in (("negative control: 0-20 s, no gas", F_pre), ("snapshot @ 90 s, no baseline", F_snap),
                 ("static, baselined", F_static)):
    s = score(F)
    print(f"   {fname:36s}" + "  ".join(f"{m} {v:.3f}" for m, v in s.items()), flush=True)
