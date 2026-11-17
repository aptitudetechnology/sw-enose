"""Can an EC50 for methanethiol on OR2T11 be predicted from the 13 measured ones?

Li et al. 2016 (SI Table S2, `data/li2016/`) give EC50 with 30 uM copper for 13 small sulfur
compounds on human OR2T11, but only a single-concentration response for methanethiol, so the
model has no measured value for it (`sw_enose/mixture.py`). This asks whether a *synthetic*
estimate could be defended, by testing candidate predictors on the measured values themselves.

Descriptors are counted from the structures the IUPAC names specify (carbon atoms, sulfur atoms,
free thiol, substitution at the SH carbon, unsaturation). Nothing is taken from outside the
paper.

Decision rules, fixed before running:
1. Leave-one-out over all 13. A model is worth considering only if its median fold-error beats
   the null (predict the geometric mean of the other 12) and its worst case is under 10x.
2. The real question is extrapolation: methanethiol (1 carbon) is smaller than every compound
   measured. So: train on the C3-C5 monothiols and predict ethanethiol (C2), the one compound
   that sits below its training range. If that fails, an extrapolated estimate for C1 cannot be
   defended whatever the leave-one-out number says.
"""
import csv
import itertools
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "data/li2016/or2t11_ec50.csv")

# carbons, sulfurs, free thiol, substitution at the SH carbon (1 primary .. 3 tertiary; 0 none),
# unsaturated: read off the IUPAC names in the table.
STRUCT = {
    "ethanethiol": (2, 1, 1, 1, 0),
    "propane-1-thiol": (3, 1, 1, 1, 0),
    "propane-2-thiol": (3, 1, 1, 2, 0),
    "2-methylpropane-2-thiol": (4, 1, 1, 3, 0),
    "2-methylpropane-1-thiol": (4, 1, 1, 1, 0),
    "butane-2-thiol": (4, 1, 1, 2, 0),
    "3-methylbutane-2-thiol": (5, 1, 1, 2, 0),
    "prop-2-ene-1-thiol": (3, 1, 1, 1, 1),
    "(methylthio)methanethiol": (2, 2, 1, 1, 0),
    "1-(methylthio)ethanethiol": (3, 2, 1, 2, 0),
    "thiolane-2-thiol": (4, 2, 1, 2, 0),
    "2,3,5-trithiahexane": (3, 3, 0, 0, 0),
    "bis(methylthiomethyl) disulfide": (4, 4, 0, 0, 0),
}
NAMES = ["carbons", "sulfurs", "free SH", "substitution", "unsaturated"]

rows = [r for r in csv.DictReader(l for l in open(CSV) if not l.startswith("#"))]
name = np.array([r["odorant"] for r in rows])
ec50 = np.array([float(r["or2t11_with_cu"]) for r in rows])
y = np.log10(ec50)
X = np.array([STRUCT[n] for n in name], float)
assert len(rows) == 13

print(f"{len(rows)} measured EC50 values with copper, {ec50.min()}-{ec50.max()} uM "
      f"(geometric mean {10 ** y.mean():.1f})")


def fit_predict(cols, tr, te):
    """Least-squares on log10 EC50 using the chosen descriptor columns, plus an intercept."""
    A = np.c_[np.ones(len(tr)), X[np.ix_(tr, cols)]] if cols else np.ones((len(tr), 1))
    B = np.c_[np.ones(len(te)), X[np.ix_(te, cols)]] if cols else np.ones((len(te), 1))
    coef, *_ = np.linalg.lstsq(A, y[tr], rcond=None)
    return B @ coef


MODELS = {"null (geometric mean)": (), "carbons": (0,), "sulfurs": (1,),
          "carbons + sulfurs": (0, 1), "carbons + sulfurs + substitution": (0, 1, 3),
          "all five descriptors": (0, 1, 2, 3, 4)}

print("\n1. Leave-one-out over all 13 (fold-error = max(pred/true, true/pred))")
print(f"   {'model':34s} {'median':>7s} {'mean':>7s} {'worst':>7s}")
loo = {}
for label, cols in MODELS.items():
    fold = []
    for i in range(len(y)):
        tr = np.array([j for j in range(len(y)) if j != i])
        fold.append(10 ** abs(fit_predict(cols, tr, np.array([i]))[0] - y[i]))
    fold = np.array(fold)
    loo[label] = fold
    print(f"   {label:34s} {np.median(fold):7.2f} {fold.mean():7.2f} {fold.max():7.2f}")

null = loo["null (geometric mean)"]
best = min((k for k in MODELS if k != "null (geometric mean)"), key=lambda k: np.median(loo[k]))
print(f"\n   Best by median: {best} ({np.median(loo[best]):.2f}x vs null {np.median(null):.2f}x);"
      f" worst case {loo[best].max():.1f}x")

print("\n2. Extrapolation below the measured size range: the test that matters for methanethiol.")
mono = np.flatnonzero((X[:, 1] == 1) & (X[:, 2] == 1))          # the 8 simple monothiols
eth = int(np.flatnonzero(name == "ethanethiol")[0])
tr = np.array([i for i in mono if i != eth])
print(f"   Train on the {len(tr)} monothiols with 3-5 carbons, predict ethanethiol (2 carbons),")
print(f"   the only compound measured below its training range. True: {ec50[eth]:.1f} uM.")
for label, cols in MODELS.items():
    p = 10 ** fit_predict(cols, tr, np.array([eth]))[0]
    print(f"   {label:34s} predicts {p:8.2f} uM   ({max(p / ec50[eth], ec50[eth] / p):5.1f}x off)")

print("\n   What the training set alone says about the trend in carbon number:")
for n in sorted(set(X[tr, 0])):
    m = tr[X[tr, 0] == n]
    print(f"      {int(n)} carbons: n={len(m)}  EC50 {np.sort(ec50[m]).round(1)}  "
          f"geometric mean {10 ** y[m].mean():5.1f} uM")
print(f"      2 carbons (held out): {ec50[eth]:.1f} uM")
r = np.corrcoef(X[mono, 0], y[mono])[0, 1]
print(f"   Correlation of log10 EC50 with carbon number across all 8 monothiols: r = {r:+.2f}")

print("""
Verdict (rule 2): the measured EC50s of the monothiols do not vary systematically with size over
C2-C5, so no fitted model recovers ethanethiol from its neighbours, and an extrapolation one
carbon further down to methanethiol is unsupported. Any number produced this way would be an
invention dressed as a calculation. Methanethiol stays refused in the model; a measured
dose-response is the only route. The usable facts remain qualitative: methanethiol activates
OR2T11 strongly at 300 uM with copper, and not at all without it.""")


# ------------------------------------------------------------------ 3 (added 17 Nov 2026)
# "Could we model the biochemistry instead?" Li et al. already did, to a standard this project
# could not match: a homology model of OR2T11, two copper sites confirmed by mutagenesis, and
# QM/MM binding energies (SI Table S4). Those computed energies can be checked against the
# measured EC50s in the same paper. Pairs transcribed from Tables S4 and S2.
from scipy.stats import pearsonr, spearmanr

QMMM = {"methanethiol": -30.3, "ethanethiol": -33.2, "propane-1-thiol": -34.3,
        "propane-2-thiol": -34.4, "3-methylbutane-2-thiol": -12.8,
        "2-methylpropane-2-thiol": -36.2, "2-methylpropane-1-thiol": -22.2,
        "(methylthio)methanethiol": -30.4, "butane-2-thiol": -25.4,
        "prop-2-ene-1-thiol": -28.1, "hydrogen sulfide": -24.6}

paired = [(n, QMMM[n], ec50[list(name).index(n)]) for n in QMMM if n in list(name)]
E = np.array([e for _, e, _ in paired])
C = np.log10([c for _, _, c in paired])
print(f"\n3. Does the published QM/MM calculation predict the measured EC50s? "
      f"({len(paired)} compounds)")
print(f"   {'compound':26s} {'QM/MM kcal/mol':>14s} {'measured EC50 uM':>17s}")
for n, e, c in sorted(paired, key=lambda r: r[1]):
    print(f"   {n:26s} {e:14.1f} {c:17.1f}")
print(f"   Stronger binding should give a lower EC50, so these should correlate positively.")
print(f"   Pearson r = {pearsonr(E, C)[0]:+.2f} (p = {pearsonr(E, C)[1]:.2f}), "
      f"Spearman r = {spearmanr(E, C)[0]:+.2f} (p = {spearmanr(E, C)[1]:.2f})")
print(f"""
   And the decisive case: hydrogen sulfide is computed at {QMMM['hydrogen sulfide']:.1f} kcal/mol, binding
   *more* strongly than 3-methylbutane-2-thiol ({QMMM['3-methylbutane-2-thiol']:.1f}, EC50 28.2 uM) and
   2-methylpropane-1-thiol ({QMMM['2-methylpropane-1-thiol']:.1f}, EC50 9.1 uM), both of which do respond. H2S
   produces no response at all. The calculation would have predicted a working odorant.

Verdict on modelling the biochemistry: the authors' own state-of-the-art calculation, on their
own receptor, does not order their own measurements. Binding energy is not potency: an EC50 in
a cell assay also depends on how binding becomes signalling, which the calculation does not
model. So the answer for methanethiol cannot be computed, either from the measured EC50s
(part 2) or from physics (part 3). A measured dose-response is the only route.""")
