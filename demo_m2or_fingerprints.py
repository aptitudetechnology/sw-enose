"""Follow-up: the structural baseline that receptor-prediction-plan.md never ran.

Project venv. Reads `data/m2or/odorant_structures.csv`, already committed.

`demo_m2or_chem.py` closed route 3 using 20 interpretable descriptors, having excluded
fingerprints on the reasoning that about 144 training molecules could not support them. The
sibling project sw-qsor has since found, on 4,981 molecules, that the model hardest to beat is
not a descriptor model at all but **nearest-neighbour lookup on Morgan fingerprints**, which
has no fitted parameters and so is not subject to that overfitting argument. sw-enose therefore
closed the route without running the simplest structural method available.

This runs it. Settings are copied from sw-qsor so the two projects' numbers are comparable:
Morgan radius 2, 2048 bits, 10 neighbours, random forest of 1,000 trees with sqrt features.

**The bar is not changed.** It is the one fixed in receptor-prediction-plan.md before any
chemistry was tried, on the same splits from the same seed, against the same chemistry-free
floor:
    mean ROC AUC gain over the floor >= +0.05 on held-out odorants, positive in >= 4 of 5
    folds, and >= +0.03 on the scaffold split.

Two outcomes, both worth having. If these models also fail, route 3 closes with the strongest
baseline tested rather than the most convenient. If either passes, the conclusion in README.md
is wrong and must be corrected.

A third split is reported as **secondary, deciding nothing**: similarity components at Tanimoto
>= 0.70, which is what sw-qsor adopted after finding Murcko scaffolds useless for acyclics.
51% of these 180 molecules are acyclic, so sw-enose's scaffold split has the same defect. It is
secondary because the plan did not name it.
"""
import os

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

from sw_enose.chem import (MORGAN_BITS, TANIMOTO_K, fingerprint_matrix, load_structures,
                           morgan_fingerprints, scaffold, tanimoto)
from sw_enose.m2or_matrix import load_matrix, observed

HERE = os.path.dirname(os.path.abspath(__file__))
m = load_matrix(os.path.join(HERE, "data/m2or/repo/M2OR_20230428.csv"))
struct = load_structures(os.path.join(HERE, "data/m2or/odorant_structures.csv"))
R, O, Y = observed(m)
n_rec, n_od = m["y"].shape
smiles = [struct[k] for k in m["odorants"]]
fps = morgan_fingerprints(smiles)
assert all(f is not None for f in fps)
FP = fingerprint_matrix(fps).astype(np.float32)
SIM = np.array([tanimoto(f, fps) for f in fps])          # (n_od, n_od) molecule similarities

scaf = np.array([scaffold(s) for s in smiles])
scaf_id = np.array([sorted(set(scaf)).index(s) for s in scaf])

# Secondary grouping: connected components of the graph linking molecules at Tanimoto >= 0.70.
comp = -np.ones(n_od, int)
c = 0
for i in range(n_od):
    if comp[i] >= 0:
        continue
    stack, comp[i] = [i], c
    while stack:
        j = stack.pop()
        for k in np.flatnonzero((SIM[j] >= 0.70) & (comp < 0)):
            comp[k] = c
            stack.append(int(k))
    c += 1
sizes = np.bincount(comp)
print(f"{len(Y)} pairs, {n_rec} receptors, {n_od} molecules, {Y.mean():.1%} responsive")
print(f"Murcko: {len(set(scaf))} groups, largest {np.bincount(scaf_id).max()} "
      f"({np.bincount(scaf_id).max() / n_od:.0%} of molecules)")
print(f"Similarity components at 0.70: {c} groups, largest {sizes.max()} "
      f"({sizes.max() / n_od:.0%})")

K = 5
rng = np.random.default_rng(0)
# Drawn in the same order as demo_m2or_chem.py so the first two splits are identical.
SPLITS = {"held-out odorants": rng.integers(0, K, n_od),
          "held-out scaffolds": rng.integers(0, K, len(set(scaf)))[scaf_id]}
SPLITS["held-out similarity groups (secondary)"] = rng.integers(0, K, c)[comp]


def receptor_rate(tr):
    prior = Y[tr].mean()
    s, cnt = np.full(n_rec, prior * 5.0), np.full(n_rec, 5.0)
    np.add.at(s, R[tr], Y[tr])
    np.add.at(cnt, R[tr], 1.0)
    return s / cnt


def knn_tanimoto(tr, te, k=TANIMOTO_K):
    """For each held-out pair, the mean response of the k molecules most similar to it that
    this same receptor was tested against in training. Falls back to the training rate when a
    receptor has none. No fitted parameters."""
    prior = Y[tr].mean()
    by_rec = {}
    for idx in np.flatnonzero(tr):
        by_rec.setdefault(R[idx], []).append(idx)
    out = np.full(te.sum(), prior)
    for pos, idx in enumerate(np.flatnonzero(te)):
        seen = by_rec.get(R[idx])
        if not seen:
            continue
        seen = np.array(seen)
        s = SIM[O[idx], O[seen]]
        top = np.argsort(-s, kind="stable")[:k]
        out[pos] = Y[seen[top]].mean()
    return out


def run(name, od_fold):
    fold = od_fold[O]                                    # per-molecule folds -> per-pair
    rows = {m: [] for m in ("floor", "kNN-Tanimoto", "RF-Morgan")}
    pred = {m: np.zeros(len(Y)) for m in rows}
    for f in range(K):
        tr, te = fold != f, fold == f
        if not te.any() or len(set(Y[tr])) < 2:
            continue
        rr = receptor_rate(tr)
        pred["floor"][te] = rr[R[te]]
        pred["kNN-Tanimoto"][te] = knn_tanimoto(tr, te)
        X = np.c_[rr[R].astype(np.float32), FP[O]]
        rf = RandomForestClassifier(n_estimators=1000, max_features="sqrt", min_samples_leaf=1,
                                    random_state=0, n_jobs=-1).fit(X[tr], Y[tr])
        pred["RF-Morgan"][te] = rf.predict_proba(X[te])[:, list(rf.classes_).index(1)]
        for k in rows:
            rows[k].append(roc_auc_score(Y[te], pred[k][te]) if len(set(Y[te])) > 1 else np.nan)
    print(f"\n{name}")
    print(f"   {'model':16s} {'pooled AUC':>10s} {'avg prec':>9s} {'mean fold':>10s} "
          f"{'gain':>7s} {'folds up':>9s}")
    out = {}
    for k in rows:
        g = np.array(rows[k]) - np.array(rows["floor"])
        up, n = int(np.nansum(g > 0)), int(np.sum(~np.isnan(g)))
        out[k] = (float(np.nanmean(g)), up, n)
        tag = "" if k == "floor" else f"{np.nanmean(g):+7.3f} {up:>4d}/{n:<4d}"
        print(f"   {k:16s} {roc_auc_score(Y, pred[k]):10.3f} "
              f"{average_precision_score(Y, pred[k]):9.3f} {np.nanmean(rows[k]):10.3f} {tag}")
    return out


res = {n: run(n, f) for n, f in SPLITS.items()}

print("\nAgainst the bar fixed in receptor-prediction-plan.md (unchanged):")
verdict = {}
for mdl in ("kNN-Tanimoto", "RF-Morgan"):
    g1, up1, n1 = res["held-out odorants"][mdl]
    g2, _, _ = res["held-out scaffolds"][mdl]
    c1, c2, c3 = g1 >= 0.05, up1 >= 4, g2 >= 0.03
    verdict[mdl] = c1 and c2 and c3
    print(f"   {mdl}: odorant gain {g1:+.3f} (>= +0.050) {'PASS' if c1 else 'FAIL'}; "
          f"{up1}/{n1} folds up (>= 4) {'PASS' if c2 else 'FAIL'}; "
          f"scaffold gain {g2:+.3f} (>= +0.030) {'PASS' if c3 else 'FAIL'}")
print(f"\nVerdict: {'PASSES' if any(verdict.values()) else 'FAILS'} "
      f"({sum(verdict.values())} of {len(verdict)} models clear every condition).")
print(f"\nSecondary, deciding nothing -- similarity-group split: "
      + ", ".join(f"{k} {v[0]:+.3f}" for k, v in res["held-out similarity groups (secondary)"].items()
                  if k != "floor"))


# --- Why, not just whether. The first explanation tried here was wrong and is kept visible:
# sw-qsor found neighbour lookup works at 0.5-0.7 similarity to training and fails below 0.4,
# so the guess was that these 180 molecules sit further apart. They do not.
fold = SPLITS["held-out odorants"]
nn = np.array([SIM[i][fold != fold[i]].max() for i in range(n_od)])
edges = [0.0, 0.4, 0.5, 0.6, 0.7, 1.01]
counts = [int(((nn >= a) & (nn < b)).sum()) for a, b in zip(edges, edges[1:])]
print(f"""
Nearest-neighbour similarity to the nearest molecule in another fold
   M2OR median {np.median(nn):.2f}; sw-qsor's GS+LF folds median 0.56 -- these molecules are
   if anything CLOSER together, so coverage is not the explanation.""")
print(f"   {'bin':>10s} " + " ".join(f"{a:.1f}-{b:.1f}".rjust(9) for a, b in zip(edges, edges[1:])))
print(f"   {'M2OR 180':>10s} " + " ".join(f"{c:4d} ({c / n_od:3.0%})" for c in counts))
print(f"   {'GS+LF':>10s} " + " ".join(s.rjust(9) for s in ("9%", "13%", "31%", "47%", "-")))

tested = np.bincount(R, minlength=n_rec)
pos = np.bincount(R, weights=Y, minlength=n_rec)
seen = tested > 0
print(f"""
The actual limit is positives per receptor, not molecules per dataset
   molecules tested per receptor: median {np.median(tested[seen]):.0f}, mean {tested[seen].mean():.1f}
   POSITIVES per receptor:        median {np.median(pos[seen]):.0f}, mean {pos[seen].mean():.2f}
   receptors with no known agonist at all: {int((pos[seen] == 0).sum())} of {int(seen.sum())} ({(pos[seen] == 0).mean():.0%})
   in a 4/5 training split, a receptor has on average {pos[seen].mean() * 0.8:.2f} positive examples

This is the reading that matters. The task is not one structure-property relationship learned
from 180 molecules; it is {int(seen.sum())} separate relationships learned from under one positive example
each. sw-qsor's smallest label had about 40 positives in training and its largest 1,500.
No choice of features or model repairs a training set with a median of zero positives, which
is why kNN-Tanimoto -- parameter-free, and the hardest model to beat in sw-qsor -- also lands
below the floor here. README.md attributed this failure to 180 molecules in 37 scaffold
groups; that was true but was not the binding constraint.""")
