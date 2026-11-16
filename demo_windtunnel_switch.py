"""Wind tunnel: what changes at a gas switch (project venv; needs the cache from
demo_windtunnel_baseline.py).

demo_windtunnel_controls.py found that the clean-air window (0-20 s) identifies the gas, even on
the first recording after a gas switch. The raw traces were then inspected (16 Nov 2026): every
mass-flow set-point is 0 before 20.2 s and the small flow readings (0-3%) look the same either
side of a switch, so there is no logged early gas. This demo asks what the baseline does at the
switch, on the 20 two-gas days at 5.0 V:
  - size of the step in log baseline resistance between consecutive recordings, at a switch vs
    inside a block (and the fan change, 100 -> 0 at every switch, also seen inside blocks);
  - direction of the step: its correlation across the 72 sensors with (a) gas B's typical
    baseline minus gas A's on OTHER days, and (b) gas B's typical response minus gas A's.
"""
import os
import numpy as np
from sw_enose.windtunnel import inventory

HERE = os.path.dirname(os.path.abspath(__file__))
ZIP = os.path.join(HERE, "data/uci_windtunnel/windtunnel251.zip")
CACHE = os.path.join(HERE, "data/uci_windtunnel/features_500V.npz")
inv = [r for r in inventory(ZIP) if r.heater_v == 5.0 and r.folder != "CO_1000"]
c = np.load(CACHE, allow_pickle=False)
P = c["pre"]
L = np.log(np.clip(P[:, :72], 1e-3, None))           # log baseline resistance per sensor
by = {}
for i, r in enumerate(inv): by.setdefault(r.day, []).append(i)
sw, within, fan_sw, fan_in = [], [], [], []
def mins(r): return int(r.time[:2]) * 60 + int(r.time[2:])
gaps_sw, gaps_in = [], []
for d, ix in by.items():
    ix = sorted(ix, key=lambda i: inv[i].time)
    if len({inv[i].gas for i in ix}) != 2: continue
    for a, b in zip(ix, ix[1:]):
        step = np.median(np.abs(L[b] - L[a]))
        gap = mins(inv[b]) - mins(inv[a])
        if inv[a].gas != inv[b].gas: sw.append(step); gaps_sw.append(gap); fan_sw.append((inv[a].fan, inv[b].fan))
        else: within.append(step); gaps_in.append(gap); fan_in.append((inv[a].fan, inv[b].fan))
sw, within = np.array(sw), np.array(within)
print(f"median |step| in log baseline resistance between consecutive recordings (two-gas days):")
print(f"  at a gas switch    n={len(sw):3d}  median {np.median(sw):.3f}  (~{100*np.median(sw):.0f}%)")
print(f"  within a gas block n={len(within):3d}  median {np.median(within):.3f}  95th pct {np.percentile(within,95):.3f}")
print(f"  switches larger than the within-block 95th percentile: {(sw > np.percentile(within,95)).sum()}/{len(sw)}")
print(f"  time gap at switch: median {np.median(gaps_sw):.0f} min (range {min(gaps_sw)}-{max(gaps_sw)}); within block median {np.median(gaps_in):.0f} min")
big = np.array(gaps_in) > 120
print(f"  within-block pairs with a >2 h gap: n={big.sum()}, median step {np.median(within[big]) if big.any() else float('nan'):.3f}")
from collections import Counter
print("  fan (before->after) at switches:", Counter(fan_sw).most_common(4))
print("  fan (before->after) within blocks, fan100->fan0:", Counter(fan_in)[(100, 0)], "pairs, median step",
      round(float(np.median(within[[f == (100, 0) for f in fan_in]])), 3) if Counter(fan_in)[(100, 0)] else "")

S = c["static"][:, 72:]   # drop during gas, relative
gas = np.array([r.gas for r in inv]); day = np.array([r.day for r in inv])
def corr(a, b): a, b = a - a.mean(), b - b.mean(); return float(a @ b / np.sqrt((a @ a) * (b @ b)))
rows = []
for d, ix in by.items():
    ix = sorted(ix, key=lambda i: inv[i].time)
    if len({inv[i].gas for i in ix}) != 2: continue
    k = next(j for j in range(1, len(ix)) if gas[ix[j]] != gas[ix[j-1]])
    A, B = gas[ix[0]], gas[ix[k]]
    oth = day != d
    toward = L[oth & (gas == B)].mean(0) - L[oth & (gas == A)].mean(0)     # B's typical baseline minus A's, other days
    respB = S[oth & (gas == B)].mean(0) - S[oth & (gas == A)].mean(0)      # B's typical response minus A's
    step = L[ix[k]] - L[ix[k-1]]
    null = [corr(L[b] - L[a], toward) for a, b in zip(ix[k:], ix[k+1:])] + [corr(L[b] - L[a], toward) for a, b in zip(ix[:k], ix[1:k])]
    rows.append((corr(step, toward), np.mean(null), corr(step, respB), corr(L[ix[k:]].mean(0) - L[ix[:k]].mean(0), respB)))
R = np.array(rows)
print("\ndirection of the baseline step at each switch (correlation across 72 sensors):")
print(f"  with B-minus-A typical BASELINE on other days: switch steps median {np.median(R[:,0]):+.2f} (positive {np.sum(R[:,0]>0)}/20); "
      f"ordinary within-block steps median {np.median(R[:,1]):+.2f}")
print(f"  with B-minus-A typical gas RESPONSE (log drop): switch step median {np.median(R[:,2]):+.2f}; "
      f"block-B minus block-A baseline median {np.median(R[:,3]):+.2f}")
print("""
Reading it: at each switch the clean-air baseline jumps toward gas B's usual baseline pattern
(ordinary steps inside a block show no such direction), and the jump is about as big as normal
recording-to-recording variation, so it is a change in pattern, not size. It does not resemble
gas B's response, so trace gas reaching the sensors early is not supported (PLAUSIBLE, not
proven: a trace concentration need not respond like the full one). What changes at each switch,
consistently per gas across days, is not in the logged channels.""")
