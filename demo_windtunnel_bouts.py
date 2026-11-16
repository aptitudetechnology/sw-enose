"""Wind tunnel: reproduce Schmuker et al. 2016 bout-count distance decoding, with negative controls
(project venv).

Their setting: heater 6.0 V, lowest fan (code 000), board 5 (centre line), sensors 2-8, 20 trials
at each of 6 distances, linear regression of distance on bout count, 5-fold cross-validation over
contiguous blocks of trials (no grouping by day). Their reported figure 5 result: acetaldehyde,
sensor 3 (TGS 2610), RMSE 0.18 +/- 0.03 m; best sensor per gas averages 0.17 m.

Decision rules, written before running:
- Reproduction holds if acetaldehyde/sensor 3 gives RMSE within 0.05 m of 0.18.
- The positions of each gas were recorded on separate days in sequence, so slow drift lines up
  with distance. Negative control 1: the clean-air resistance level (mean before release) of the
  same sensor, same regression and CV. Negative control 2: number of bouts inside the clean-air
  window, no threshold. If a control's RMSE comes within 0.05 m of the bout count's, the bout
  result cannot be separated from session effects for that gas.
- Stricter split: leave one position out (predict a distance never seen in training). A session
  signature cannot be memorised for an unseen label, but a drift monotonic in recording date
  still can, so the controls are run under this split too.
Chance: predicting the training mean.
"""
import os
import time
import zipfile
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import KFold, LeaveOneGroupOut, cross_val_predict

from sw_enose import plume
from sw_enose.windtunnel import inventory

HERE = os.path.dirname(os.path.abspath(__file__))
ZIP = os.path.join(HERE, "data/uci_windtunnel/windtunnel251.zip")
CACHE = os.path.join(HERE, "data/uci_windtunnel/bouts_600V_fan000_board5.npz")
DIST = {1: 0.25, 2: 0.50, 3: 0.98, 4: 1.18, 5: 1.40, 6: 1.45}
SENSORS = range(2, 9)                                     # sensor 1 excluded, as in the paper
BOARD = 5
COLS = [12 + 9 * (BOARD - 1) + (s - 1) for s in range(1, 9)]
OFFSET = int(10 * plume.SMOOTH_STD)                       # filtered index 0 = resampled index 300

inv = [r for r in inventory(ZIP) if r.heater_v == 6.0 and r.fan == 0]
inv.sort(key=lambda r: (r.folder, r.position, r.day + r.time))

if os.path.exists(CACHE):
    c = np.load(CACHE, allow_pickle=False)
    B_rec, B_sens, B_start, B_amp, B_base = c["rec"], c["sens"], c["start"], c["amp"], c["base"]
    level, pre_all, onsets = c["level"], c["pre_all"], c["onsets"]
else:
    t0 = time.time()
    rows, level, pre_all = [], np.zeros((len(inv), 9)), np.zeros((len(inv), 9))
    onsets = np.zeros(len(inv), int)
    with zipfile.ZipFile(ZIP) as z:
        for i, r in enumerate(inv):
            A = np.loadtxt(z.open(r.name), dtype=float)
            grid, X = plume.resample_linear(A[:, 0] / 1000.0, A[:, COLS + [6, 7, 8]])
            mfc = X[:, 8:]
            ends = [np.flatnonzero(m > m.max() / 2)[0] for m in mfc.T if m.max() > 0]
            onset = min(ends) if ends else 0                   # resampled index of release
            onsets[i] = onset
            base_end = onset - int(5 * plume.SMOOTH_STD)       # in filtered indices, as plumy
            for s in SENSORS:
                x = X[:, s - 1]
                level[i, s] = x[grid < 20.0].mean()          # fixed clean-air window (verified)
                st, en, am = plume.bouts(plume.filtered(x))
                inbase = np.zeros(len(st), bool)
                ib = np.flatnonzero((st > 0) & (en < base_end))
                if len(ib):
                    inbase[ib[0]:ib[-1]] = True                # plumy drops the last baseline bout
                pre_all[i, s] = len(ib)
                rows.append((np.full(len(st), i), np.full(len(st), s), st, am, inbase))
            if (i + 1) % 200 == 0:
                print(f"   {i + 1}/{len(inv)} ({time.time() - t0:.0f} s)", flush=True)
    B_rec, B_sens, B_start, B_amp, B_base = (np.concatenate([q[k] for q in rows]) for k in range(5))
    np.savez_compressed(CACHE, rec=B_rec, sens=B_sens, start=B_start, amp=B_amp, base=B_base,
                        level=level, pre_all=pre_all, onsets=onsets)

bad = np.flatnonzero(np.abs(onsets / plume.RATE_HZ - 20.2) > 1.0)
print(f"{len(inv)} recordings; flow-based release time missing or not near 20.2 s in {len(bad)}"
      f" (their clean-air bouts then come from a wrong or empty window, as in plumy)")
folder = np.array([r.folder for r in inv])
pos = np.array([r.position for r in inv])
y = np.array([DIST[p] for p in pos])
# trial index within (folder, position), recordings already sorted by time
trial = np.zeros(len(inv), int)
for f in set(folder):
    for p in range(1, 7):
        idx = np.flatnonzero((folder == f) & (pos == p))
        trial[idx] = np.arange(len(idx))


def boutcounts(f, s):
    """Their feature: bouts over the whole recording above mean+3SD of pooled clean-air bouts."""
    recs = np.flatnonzero(folder == f)
    m = np.isin(B_rec, recs) & (B_sens == s)
    thr = plume.threshold([B_amp[m & B_base]])
    keep = m & (B_amp > thr)
    return np.bincount(B_rec[keep], minlength=len(inv))[recs]


def rmse_cv(x, recs, split):
    order = np.lexsort((pos[recs], trial[recs]))         # trial-major, as their regression code
    X, Y = x[order].reshape(-1, 1).astype(float), y[recs][order]
    if split == "kfold":
        cv, groups = KFold(5), None
    else:
        cv, groups = LeaveOneGroupOut(), pos[recs][order]
    out = []
    for tr, te in cv.split(X, Y, groups):
        p = LinearRegression().fit(X[tr], Y[tr]).predict(X[te])
        out.append(np.sqrt(np.mean((p - Y[te]) ** 2)))
    chance = [np.sqrt(np.mean((Y[te] - Y[tr].mean()) ** 2)) for tr, te in cv.split(X, Y, groups)]
    return np.mean(out), 2 * np.std(out), np.mean(chance)


folders = sorted(set(folder))
print("Reproduction: Acetaldehyde_500, sensor 3 (TGS2610), board 5, 6.0 V, fan 000")
recs = np.flatnonzero(folder == "Acetaldehyde_500")
m, sd, ch = rmse_cv(boutcounts("Acetaldehyde_500", 3), recs, "kfold")
print(f"   bout count, 5-fold:  RMSE {m:.3f} +/- {sd:.3f} m   (paper 0.18 +/- 0.03; chance {ch:.2f})")
for name, x in (("clean-air level", level[recs, 3]), ("clean-air bouts", pre_all[recs, 3])):
    m2, sd2, _ = rmse_cv(x if name == "clean-air bouts" else x, recs, "kfold")
    print(f"   {name:15s}, 5-fold: RMSE {m2:.3f} +/- {sd2:.3f} m")

print("\nAll gases, best sensor per gas and feature (chosen on the same CV, as the paper does;")
print("equally optimistic for every column). RMSE in m.")
print(f"   {'gas':17s} {'n':>4s} {'chance':>6s} | {'5-fold: bouts':>13s} {'level':>6s} {'pre-bouts':>9s} |"
      f" {'leave-position-out: bouts':>25s} {'level':>6s}")
summary = []
for f in folders:
    recs = np.flatnonzero(folder == f)
    res = {}
    for split in ("kfold", "lopo"):
        for feat in ("bouts", "level", "pre"):
            best = None
            for s in SENSORS:
                x = boutcounts(f, s) if feat == "bouts" else (level if feat == "level" else pre_all)[recs, s]
                r = rmse_cv(x, recs, split)
                if best is None or r[0] < best[0]:
                    best = r
            res[(split, feat)] = best
    summary.append((f, res))
    print(f"   {f:17s} {len(recs):4d} {res[('kfold', 'bouts')][2]:6.2f} | {res[('kfold', 'bouts')][0]:13.3f}"
          f" {res[('kfold', 'level')][0]:6.3f} {res[('kfold', 'pre')][0]:9.3f} |"
          f" {res[('lopo', 'bouts')][0]:25.3f} {res[('lopo', 'level')][0]:6.3f}")
mean = lambda k: np.mean([r[k][0] for _, r in summary])
print(f"   {'mean':17s} {'':4s} {'':6s} | {mean(('kfold', 'bouts')):13.3f} {mean(('kfold', 'level')):6.3f}"
      f" {mean(('kfold', 'pre')):9.3f} | {mean(('lopo', 'bouts')):25.3f} {mean(('lopo', 'level')):6.3f}")
close = [f for f, r in summary if r[("kfold", "level")][0] <= r[("kfold", "bouts")][0] + 0.05]
print(f"\nGases where the clean-air level comes within 0.05 m of the bout count (5-fold): "
      f"{len(close)}/{len(summary)}  {close}")
