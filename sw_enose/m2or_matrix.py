"""The M2OR human screening data as a receptor x odorant response matrix.

M2OR (Lalis et al.), snapshot M2OR_20230428.csv in data/m2or/repo (gitignored, fetched by
script). Most of it is not dose-response: of 49,836 human rows only 2,339 carry an EC50, and
those reduce to 129 unique (receptor, odorant) pairs over 47 receptors and 69 odorants, a 4%
density with most rows and columns holding one entry. That is too sparse to learn from.

The bulk is fixed-concentration screening (`Parameter == "norm_other"`), which answers a binary
question instead: does this receptor respond to this odorant at all? Restricted to single
compounds (`Mixture == "mono"`) that is 30,441 rows, **25,007 unique pairs over 1,023 receptors
and 180 odorants, 13.6% dense, 5.0% of them responsive** -- a real dataset.

Verified from the file (17 Nov 2026):
  - 272 pairs carry both a responsive and a non-responsive record, from different studies or
    concentrations. `load_matrix` drops them by default rather than guessing which is right.
  - 66 odorants were screened against 10 or more receptors (one against 808); 439 receptors
    against 10 or more odorants (one against 127).
  - Odorants are keyed by InChIKey, which all 180 have. Only 53 carry a PubChem CID and none
    carries a SMILES string, so structures must come from elsewhere before any chemistry is
    added.
  - "Responsive" is the database's own flag. It pools different assays, concentrations and
    thresholds, so it is a weaker label than an EC50 and the pooling is not modelled here.
"""
import csv
from collections import defaultdict

import numpy as np

SCREEN_PARAM, SINGLE = "norm_other", "mono"


def load_matrix(path, drop_conflicts=True):
    """Binary response matrix for the human screening data.

    Returns a dict: receptors (R,), odorants (O,), names (O,) display names, y (R, O) with
    1 responsive, 0 not, and nan where the pair was never screened.
    """
    hits = defaultdict(set)
    display = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter=";"):
            if (r["species"].strip().lower() != "homo sapiens"
                    or r["Parameter"].strip() != SCREEN_PARAM
                    or r["Mixture"].strip() != SINGLE):
                continue
            rec, od = r["Gene ID"].strip(), r["InChI Key"].strip()
            if not rec or not od:
                continue
            hits[(rec, od)].add(r["Responsive"].strip())
            display.setdefault(od, r["Name"].strip())

    if drop_conflicts:
        hits = {k: v for k, v in hits.items() if len(v) == 1}
    receptors = sorted({k[0] for k in hits})
    odorants = sorted({k[1] for k in hits})
    ri = {r: i for i, r in enumerate(receptors)}
    oi = {o: j for j, o in enumerate(odorants)}
    y = np.full((len(receptors), len(odorants)), np.nan)
    for (rec, od), v in hits.items():
        y[ri[rec], oi[od]] = 1.0 if "1" in v else 0.0
    return {"receptors": np.array(receptors), "odorants": np.array(odorants),
            "names": np.array([display[o] for o in odorants]), "y": y}


def observed(m):
    """(receptor index, odorant index, label) for every screened pair."""
    r, o = np.where(~np.isnan(m["y"]))
    return r, o, m["y"][r, o]
