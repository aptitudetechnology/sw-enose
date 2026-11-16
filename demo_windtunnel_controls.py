"""Wind tunnel: two checks on the leak found by demo_windtunnel_baseline.py (project venv).

That demo found that sensor readings from BEFORE any gas is released identify the gas 71-79% of
the time on held-out days (chance 0.10): gases were recorded in blocks of consecutive days, so
drifting baselines encode the gas. Baseline-relative features scored lower (0.54-0.60). These two
checks were designed after seeing that result, before running them.

1. Baselined negative control: the same relative-change features as the static baseline, but
   computed entirely inside the clean-air window (mean over 10-20 s and the lowest value in
   10-20 s, each relative to the mean over 0-10 s). Same day split and classifiers. Well above
   chance means even baseline-relative features leak.
2. Two-gas days: on each day that recorded two gases at 5.0 V, train on every recording NOT from
   that day and ask only "which of these two gases?" (chance 0.50). The day's baseline cannot
   separate two gases recorded the same day. Each feature set is shown with its own pre-gas
   control on the same days. Fixed settings (no tuning inside 20 folds): logistic C = 1, linear
   SVM C = 0.1, RBF SVM C = 10, gamma "scale".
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
EXTRA = os.path.join(HERE, "data/uci_windtunnel/features_500V_prerel.npz")

inv = [r for r in inventory(ZIP) if r.heater_v == 5.0 and r.folder != "CO_1000"]
gases = sorted({r.gas for r in inv})
c = np.load(CACHE, allow_pickle=False)
F_pre, F_snap, F_static = c["pre"], c["snap"], c["static"]
assert len(F_pre) == len(inv), "feature cache does not match the inventory; rerun the baseline demo"

if os.path.exists(EXTRA):
    F_prerel = np.load(EXTRA, allow_pickle=False)["prerel"]
else:
    t0, rows = time.time(), []
    with zipfile.ZipFile(ZIP) as z:
        for i, r in enumerate(inv):
            rec = read_recording(z, r.name)
            t, S = rec["t"], rec["sensors"]
            b0 = S[t < 10.0].mean(0)
            safe = np.where(b0 > 0, b0, 1.0)
            late = S[(t >= 10.0) & (t < 20.0)]
            rows.append(np.r_[(late.mean(0) - b0) / safe, (late.min(0) - b0) / safe])
            if (i + 1) % 1000 == 0:
                print(f"   {i + 1}/{len(inv)} ({time.time() - t0:.0f} s)", flush=True)
    F_prerel = np.array(rows)
    np.savez_compressed(EXTRA, prerel=F_prerel)

y = np.array([gases.index(r.gas) for r in inv])
day = np.array([r.day for r in inv])
train = np.zeros(len(inv), bool)
for g in gases:
    days = sorted({r.day for r in inv if r.gas == g})
    cut = set(days[: math.ceil(0.7 * len(days))])
    train |= np.array([(r.gas == g) and (r.day in cut) for r in inv])
test = ~train

# ------------------------------------------------------------------ 1
GRIDS = {"logistic": (LogisticRegression(max_iter=5000), {"clf__C": [0.01, 0.1, 1, 10, 100]}),
         "linear SVM": (LinearSVC(max_iter=20000), {"clf__C": [0.01, 0.1, 1, 10, 100]}),
         "RBF SVM": (SVC(kernel="rbf"), {"clf__C": [1, 10, 100, 1000], "clf__gamma": ["scale", 0.001, 0.01]})}


def tuned(F):
    out = {}
    for name, (clf, grid) in GRIDS.items():
        pipe = make_pipeline(StandardScaler(), clf)
        pipe.steps[-1] = ("clf", clf)
        g = GridSearchCV(pipe, grid, cv=GroupKFold(5), n_jobs=-1).fit(F[train], y[train], groups=day[train])
        out[name] = float((g.predict(F[test]) == y[test]).mean())
    return out


print("1. Day split, 10 gases (chance 0.10)")
for fname, F in (("baselined control: inside 0-20 s", F_prerel), ("static, baselined (for comparison)", F_static)):
    print(f"   {fname:38s}" + "  ".join(f"{m} {v:.3f}" for m, v in tuned(F).items()), flush=True)

# ------------------------------------------------------------------ 2
FIXED = {"logistic": lambda: LogisticRegression(C=1.0, max_iter=5000),
         "linear SVM": lambda: LinearSVC(C=0.1, max_iter=20000),
         "RBF SVM": lambda: SVC(kernel="rbf", C=10, gamma="scale")}
two = sorted(d for d in set(day) if len(set(y[day == d])) == 2)
print(f"\n2. Two-gas days at 5.0 V: {len(two)} days, {int(np.isin(day, two).sum())} recordings (chance 0.50)")
res = {}
for d in two:
    hold = day == d
    pair = sorted(set(y[hold]))
    for fname, F in (("pre-gas control (0-20 s)", F_pre), ("baselined control (in 0-20 s)", F_prerel),
                     ("snapshot @ 90 s", F_snap), ("static, baselined", F_static)):
        for mname, make in FIXED.items():
            model = make_pipeline(StandardScaler(), make()).fit(F[~hold], y[~hold])
            scores = model.decision_function(F[hold])
            cols = [list(model.classes_).index(p) for p in pair]
            pred = np.array(pair)[np.argmax(scores[:, cols], axis=1)]
            res.setdefault((fname, mname), []).append(float((pred == y[hold]).mean()))
print(f"   {'':32s}" + "".join(f"{m:>12s}" for m in FIXED) + "   (mean over days; min-max per day)")
for fname in ("pre-gas control (0-20 s)", "baselined control (in 0-20 s)", "snapshot @ 90 s", "static, baselined"):
    print(f"   {fname:32s}" + "".join(f"{np.mean(res[(fname, m)]):12.3f}" for m in FIXED)
          + f"   {min(min(res[(fname, m)]) for m in FIXED):.2f}-{max(max(res[(fname, m)]) for m in FIXED):.2f}")


# ------------------------------------------------------------------ 3 (added after 1 and 2)
# Hypothesis from 1-2: carry-over -- same-gas recordings ran back-to-back, so sensors are still
# recovering from the previous run. Prediction: on the FIRST recording after a gas switch, the
# pre-gas readings should point to the PREVIOUS gas.
stamp = np.array([r.day + r.time for r in inv])
rows = []
for d in two:
    idx = np.flatnonzero(day == d)
    idx = idx[np.argsort(stamp[idx], kind="stable")]
    seq, hold = y[idx], day == d
    pair = sorted(set(y[hold]))
    model = make_pipeline(StandardScaler(), FIXED["logistic"]()).fit(F_pre[~hold], y[~hold])
    cols = [list(model.classes_).index(p) for p in pair]
    pred = np.array(pair)[np.argmax(model.decision_function(F_pre[idx])[:, cols], axis=1)]
    pos = 0
    for k in range(1, len(idx)):
        pos = 0 if seq[k] != seq[k - 1] else pos + 1
        rows.append((pos, seq[k], seq[k - 1], pred[k]))
R = np.array(rows)
first = R[:, 0] == 0
print(f"\n3. Carry-over test: {int(first.sum())} gas switches on two-gas days")
print(f"   first recording after a switch: pre-gas readings predict the CURRENT gas "
      f"{(R[first, 3] == R[first, 1]).mean():.2f}, the PREVIOUS gas {(R[first, 3] == R[first, 2]).mean():.2f}")
print(f"   later recordings in a block:    CURRENT gas {(R[~first, 3] == R[~first, 1]).mean():.2f}")
print("""
Reading it: the leak survives baseline subtraction (control 0.41-0.45 on held-out days, chance
0.10), survives within a single day (0.90 on two-gas days, chance 0.50), and is present from the
FIRST recording of each gas block -- so it is not carry-over from the previous run. Something at
the level of the apparatus changes with each gas switch (trace gas before the nominal release, or
another setup change); the data cannot say which. Gas identity is readable from the clean-air
window, so this dataset cannot cleanly test whether time-dynamic stages recognise gases earlier
or generalise better: the earliest windows are the most contaminated.""")
