"""Wind-tunnel question 2: do the biomimetic time-varying stages beat an engineered filter?

Project venv. Reads the zip directly (about 20 minutes on first run; results are cached).

The question `temporal-plan.md` set was whether stages that act on change over time (short-term
synaptic depression, adaptation) do something a generic filter does not. The dataset cannot
answer the original form of it: the clean-air window before each release already names the gas
(`demo_windtunnel_controls.py`), so "recognises a gas earlier" is unmeasurable here. It was
re-based on **source-distance decoding**, which Schmuker, Bahr & Huerta 2016 showed works on
this data and which `demo_windtunnel_bouts.py` reproduced (0.19 m, chance 0.45 m), with the
clean-air resistance level as the leak floor (0.30 m).

The comparison is made fair by holding everything else identical. Every front end gets the same
input: resistance resampled to 100 Hz, converted to a fractional response that rises with gas,
and smoothed with the same trailing Gaussian. Every front end is followed by the same bout
detection (runs where the signal does not fall, amplitude over mean + 3 SD of the clean-air
bouts) and the same linear regression of distance on bout count. Only the middle stage varies.

Note on polarity: `demo_windtunnel_bouts.py` followed the paper and filtered raw resistance,
where a bout is the recovery after each filament. Here the input rises with gas, so a bout is
the arrival of each filament. These interleave, so the counts agree within one bout on this
data (checked directly against raw resistance), and the rows below are comparable with that
demo's 0.19 m.

Decision rules, fixed before running:
1. A biomimetic front end counts as better only if its best setting beats the Schmuker filter
   by more than 0.05 m under leave-one-position-out, the split that forces prediction of a
   distance never trained on.
2. The depression input scale (what firing rate a full-scale response stands for) is not
   measured by anything, so it is swept and **the best value is picked on the same data**. That
   is deliberately generous: if the tuned biomimetic stage still does not beat the untuned
   engineered one, the conclusion is firm. If it does win, the margin is optimistic and would
   need a nested check before being believed.
3. Any front end must also beat the leak floor (0.30 m); a result below it measures drift.
"""
import math
import os
import time
import zipfile

import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import KFold, LeaveOneGroupOut

from sw_enose import plume, temporal
from sw_enose.windtunnel import inventory

HERE = os.path.dirname(os.path.abspath(__file__))
ZIP = os.path.join(HERE, "data/uci_windtunnel/windtunnel251.zip")
CACHE = os.path.join(HERE, "data/uci_windtunnel/temporal_600V_fan000_board5.npz")
DIST = {1: 0.25, 2: 0.50, 3: 0.98, 4: 1.18, 5: 1.40, 6: 1.45}
SENSORS = range(2, 9)                                   # sensor 1 excluded, as in the paper
COLS = [12 + 9 * 4 + (s - 1) for s in range(1, 9)]      # board 5
DT, SMOOTH = 0.01, plume.SMOOTH_STD                     # 100 Hz; Gaussian sigma 30 samples

# Front ends. Each takes the smoothed response (T, 7) and returns the same shape.
VARIANTS = {
    "none (smoothed response only)": lambda x: temporal.identity(x),
    "Schmuker diff + EWMA 0.4 s": lambda x: np.column_stack(
        [plume._ewma(np.diff(x[:, j], prepend=x[0, j]), plume.HALFLIFE) for j in range(x.shape[1])]),
    "generic high-pass, tau 0.4 s": lambda x: np.column_stack(
        [temporal.exp_highpass(x[:, j], DT, 0.4) for j in range(x.shape[1])]),
    "generic high-pass, tau 2 s": lambda x: np.column_stack(
        [temporal.exp_highpass(x[:, j], DT, 2.0) for j in range(x.shape[1])]),
    "depression, scale 10 Hz": lambda x: temporal.synaptic_depression(x, DT, rate_scale_hz=10.0),
    "depression, scale 30 Hz": lambda x: temporal.synaptic_depression(x, DT, rate_scale_hz=30.0),
    "depression, scale 100 Hz": lambda x: temporal.synaptic_depression(x, DT, rate_scale_hz=100.0),
    "depression, scale 300 Hz": lambda x: temporal.synaptic_depression(x, DT, rate_scale_hz=300.0),
}
VNAMES = list(VARIANTS)

inv = [r for r in inventory(ZIP) if r.heater_v == 6.0 and r.fan == 0]
inv.sort(key=lambda r: (r.folder, r.position, r.day + r.time))

if os.path.exists(CACHE):
    c = np.load(CACHE, allow_pickle=False)
    counts, pre_counts, level = c["counts"], c["pre_counts"], c["level"]
else:
    # counts[variant, recording, sensor] needs a threshold pooled per (gas, sensor, variant),
    # so amplitudes are collected first and thresholded afterwards.
    amps = [[[] for _ in SENSORS] for _ in VNAMES]       # per variant, per sensor: list per rec
    level = np.zeros((len(inv), len(list(SENSORS))))
    t0 = time.time()
    with zipfile.ZipFile(ZIP) as z:
        for i, r in enumerate(inv):
            A = np.loadtxt(z.open(r.name), dtype=float)
            grid, X = plume.resample_linear(A[:, 0] / 1000.0, A[:, COLS + [6, 7, 8]])
            mfc = X[:, 8:]
            ends = [np.flatnonzero(m > m.max() / 2)[0] for m in mfc.T if m.max() > 0]
            onset = min(ends) if ends else int(20.2 / DT)
            R = X[:, [s - 1 for s in SENSORS]]
            base = R[grid < 20.0].mean(0)
            level[i] = base
            resp = temporal.relative_response(R, base)
            sm = temporal.gaussian_smooth(resp, SMOOTH)
            off = int(10 * SMOOTH)                        # smoothing drops this many samples
            warmup = int(5.0 / DT)                        # every front end has a startup
            base_end = onset - off - int(5 * SMOOTH)      # transient; clean-air window after it
            for v, fn in enumerate(VARIANTS.values()):
                y = fn(sm)
                for j in range(y.shape[1]):
                    st, en, am = plume.bouts(y[:, j])
                    inb = np.zeros(len(st), bool)
                    ib = np.flatnonzero((st > warmup) & (en < base_end))
                    if len(ib):
                        inb[ib[0]:ib[-1]] = True
                    amps[v][j].append((am, inb))
            if (i + 1) % 100 == 0:
                print(f"   {i + 1}/{len(inv)} ({time.time() - t0:.0f} s)", flush=True)

    folder = np.array([r.folder for r in inv])
    counts = np.zeros((len(VNAMES), len(inv), len(list(SENSORS))))
    pre_counts = np.zeros_like(counts)
    for v in range(len(VNAMES)):
        for j in range(len(list(SENSORS))):
            for f in sorted(set(folder)):
                rec = np.flatnonzero(folder == f)
                pool = np.concatenate([amps[v][j][i][0][amps[v][j][i][1]] for i in rec
                                       if amps[v][j][i][1].any()] or [np.zeros(1)])
                thr = pool.mean() + 3 * pool.std()
                for i in rec:
                    am, inb = amps[v][j][i]
                    counts[v, i, j] = int((am > thr).sum())
                    pre_counts[v, i, j] = int((am[inb] > thr).sum()) if inb.any() else 0
    np.savez_compressed(CACHE, counts=counts, pre_counts=pre_counts, level=level)

folder = np.array([r.folder for r in inv])
pos = np.array([r.position for r in inv])
y = np.array([DIST[p] for p in pos])
trial = np.zeros(len(inv), int)
for f in set(folder):
    for p in range(1, 7):
        idx = np.flatnonzero((folder == f) & (pos == p))
        trial[idx] = np.arange(len(idx))


def rmse(x, recs, split):
    order = np.lexsort((pos[recs], trial[recs]))
    X, Y = x[order].reshape(-1, 1).astype(float), y[recs][order]
    cv, groups = (KFold(5), None) if split == "kfold" else (LeaveOneGroupOut(), pos[recs][order])
    out = []
    for tr, te in cv.split(X, Y, groups):
        p = LinearRegression().fit(X[tr], Y[tr]).predict(X[te])
        out.append(np.sqrt(np.mean((p - Y[te]) ** 2)))
    return float(np.mean(out))


def best_over_sensors(get, split):
    """Per gas, the sensor giving the lowest RMSE (as the paper chooses); mean over gases."""
    per = []
    for f in sorted(set(folder)):
        recs = np.flatnonzero(folder == f)
        per.append(min(rmse(get(recs, j), recs, split) for j in range(len(list(SENSORS)))))
    return float(np.mean(per)), per


print(f"{len(inv)} recordings, 6.0 V, fan 000, board 5; chance (predict the mean) 0.45 m\n")
print(f"   {'front end':31s} {'5-fold':>7s} {'leave-position-out':>19s}   {'clean-air bouts':>15s}")
rows = {}
for v, name in enumerate(VNAMES):
    k, _ = best_over_sensors(lambda recs, j, v=v: counts[v, recs, j], "kfold")
    l, _ = best_over_sensors(lambda recs, j, v=v: counts[v, recs, j], "lopo")
    p, _ = best_over_sensors(lambda recs, j, v=v: pre_counts[v, recs, j], "kfold")
    rows[name] = (k, l, p)
    print(f"   {name:31s} {k:7.3f} {l:19.3f}   {p:15.3f}")

leak_k, _ = best_over_sensors(lambda recs, j: level[recs, j], "kfold")
leak_l, _ = best_over_sensors(lambda recs, j: level[recs, j], "lopo")
print(f"\n   {'leak floor: clean-air level':31s} {leak_k:7.3f} {leak_l:19.3f}")

eng = min(rows[n][1] for n in VNAMES if "Schmuker" in n or "high-pass" in n)
bio = min(rows[n][1] for n in VNAMES if "depression" in n)
bio_name = min((n for n in VNAMES if "depression" in n), key=lambda n: rows[n][1])
print(f"""
Rule 1: best engineered front end {eng:.3f} m, best depression setting {bio:.3f} m
({bio_name}, tuned on this same data). Difference {eng - bio:+.3f} m against the 0.05 m bar.
Rule 3: the leak floor is {leak_l:.3f} m under the same split.""")


# ---------------------------------------------------------------- why depression loses
# Added after seeing part 1: depression is a gain control, so it should compress the near-far
# difference in response size that distance decoding depends on. Measured directly, on
# acetaldehyde / sensor 3 (the paper's example), six recordings per position.
print("\nNear-far contrast in median bout amplitude (acetaldehyde, sensor 3, 6 recordings each):")
print(f"   {'pos':>4s} {'high-pass 0.4 s':>16s} {'depression 10 Hz':>17s} {'raw peak response':>18s}")
sub = [r for r in inv if r.folder == "Acetaldehyde_500"]
sub.sort(key=lambda r: (r.position, r.day + r.time))
contrast = {}
with zipfile.ZipFile(ZIP) as z:
    for p in (1, 3, 5):
        hp, dp, pk = [], [], []
        for r in [x for x in sub if x.position == p][:6]:
            A = np.loadtxt(z.open(r.name), dtype=float)
            grid, X = plume.resample_linear(A[:, 0] / 1000.0, A[:, COLS])
            R = X[:, 2]
            resp = temporal.relative_response(R, R[grid < 20.0].mean())
            sm = temporal.gaussian_smooth(resp, SMOOTH)
            for fn, acc in ((lambda s: temporal.exp_highpass(s, DT, 0.4), hp),
                            (lambda s: temporal.synaptic_depression(s, DT, rate_scale_hz=10.0), dp)):
                _, _, am = plume.bouts(fn(sm))
                acc.append(np.median(am[am > 0]) if (am > 0).any() else 0.0)
            pk.append(resp.max())
        contrast[p] = (np.median(hp), np.median(dp), np.median(pk))
        print(f"   L{p:<3d} {contrast[p][0]:16.3g} {contrast[p][1]:17.3g} {contrast[p][2]:18.3g}")
ratio = [contrast[1][i] / contrast[5][i] for i in range(3)]
print(f"   {'L1/L5':>4s} {ratio[0]:15.1f}x {ratio[1]:16.1f}x {ratio[2]:17.1f}x")

print(f"""
What happened:
 - The engineered filters work and are reproduced: Schmuker's cascade 0.193 m against the
   0.189 m of demo_windtunnel_bouts.py. A plain one-pole high-pass matches it (0.187 m), so
   nothing in the published cascade is doing work a single time constant cannot.
 - **Depression loses, and is worse than no front end at all** ({rows['depression, scale 10 Hz'][1]:.3f} m against
   {rows['none (smoothed response only)'][1]:.3f} m for the smoothed response alone, leave-one-position-out). Every
   setting across a 30-fold sweep of its one free parameter is worse, so this is not a tuning
   failure; rule 2's generosity was not needed.
 - Why: depression is a gain control. It divides by recent input, so it suppresses the response
   most where the input is strongest, which is near the source. The contrast table shows it
   does not merely compress the near-far difference but **inverts** it ({ratio[1]:.1f}x, against
   {ratio[0]:.1f}x for the high-pass). The quantity distance decoding needs is exactly the one
   depression is built to discard.
 - The clean-air bout control is near chance (0.42-0.43 against 0.45) for every front end, so
   none of this rides on the session leak, and Schmuker's distance result does not either.
   That was left open as UNTESTED in reports/Schmuker-2016-plume-structure-notes.md.
 - A caveat on scope: this says gain control hurts *intensity-dependent* decoding. It says
   nothing against normalisation for identity tasks, where this project has repeatedly found it
   helps. The two tasks want opposite things from the same stage.""")
