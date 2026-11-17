"""Molecular descriptors for the M2OR screening odorants.

Structures come from `data/m2or/odorant_structures.csv`, resolved once from PubChem by
`scripts/fetch_odorant_structures.py` and committed. Every SMILES there round-trips to the
InChIKey it was requested for (checked with RDKit, 180/180).

`receptor-prediction-plan.md` caps the descriptor set at 20 interpretable quantities and
excludes fingerprints, because only 180 distinct molecules carry the chemistry signal and a
held-out fold trains on about 144 of them. Fingerprints would overfit that and would not be
interpretable.
"""
import csv
import os

import numpy as np
from rdkit import Chem, RDLogger
from rdkit.Chem import Crippen, Descriptors, rdMolDescriptors
from rdkit.Chem.Scaffolds import MurckoScaffold

RDLogger.DisableLog("rdApp.*")

DESCRIPTORS = {
    "mol_weight": Descriptors.MolWt,
    "logp": Crippen.MolLogP,
    "tpsa": rdMolDescriptors.CalcTPSA,
    "heavy_atoms": lambda m: m.GetNumHeavyAtoms(),
    "rotatable_bonds": rdMolDescriptors.CalcNumRotatableBonds,
    "h_donors": rdMolDescriptors.CalcNumHBD,
    "h_acceptors": rdMolDescriptors.CalcNumHBA,
    "rings": rdMolDescriptors.CalcNumRings,
    "aromatic_rings": rdMolDescriptors.CalcNumAromaticRings,
    "fraction_sp3": rdMolDescriptors.CalcFractionCSP3,
    "molar_refractivity": Crippen.MolMR,
    "n_carbon": lambda m: sum(a.GetSymbol() == "C" for a in m.GetAtoms()),
    "n_oxygen": lambda m: sum(a.GetSymbol() == "O" for a in m.GetAtoms()),
    "n_nitrogen": lambda m: sum(a.GetSymbol() == "N" for a in m.GetAtoms()),
    "n_sulfur": lambda m: sum(a.GetSymbol() == "S" for a in m.GetAtoms()),
    "n_halogen": lambda m: sum(a.GetSymbol() in ("F", "Cl", "Br", "I") for a in m.GetAtoms()),
    "stereocentres": lambda m: len(Chem.FindMolChiralCenters(m, includeUnassigned=True)),
    "formal_charge": Chem.GetFormalCharge,
    "double_bonds": lambda m: sum(b.GetBondTypeAsDouble() == 2.0 for b in m.GetBonds()),
    "balaban_j": Descriptors.BalabanJ,
}
assert len(DESCRIPTORS) <= 20, "the plan caps the descriptor set at 20"
NAMES = list(DESCRIPTORS)


def load_structures(path):
    """{InChIKey: SMILES} from the committed table."""
    with open(path) as f:
        rows = list(csv.DictReader(l for l in f if not l.startswith("#")))
    return {r["inchikey"]: r["smiles"] for r in rows if r["smiles"]}


def descriptors(smiles):
    """The capped descriptor vector for one SMILES, or None if it will not parse."""
    m = Chem.MolFromSmiles(smiles)
    if m is None:
        return None
    return np.array([float(f(m)) for f in DESCRIPTORS.values()])


def scaffold(smiles):
    """Bemis-Murcko scaffold as SMILES; '' for acyclic molecules, which share one group."""
    m = Chem.MolFromSmiles(smiles)
    if m is None:
        return ""
    return MurckoScaffold.MurckoScaffoldSmiles(mol=m, includeChirality=False)


# --- Added 17 Nov 2026 for the fingerprint follow-up to receptor-prediction-plan.md.
# Settings copied from sw-qsor (sw_qsor/splits.py, sw_qsor/models.py) so that the two projects'
# results are directly comparable: Morgan radius 2, 2048 bits, 10 nearest neighbours.
MORGAN_RADIUS, MORGAN_BITS, TANIMOTO_K = 2, 2048, 10


def morgan_fingerprints(smiles, radius=MORGAN_RADIUS, n_bits=MORGAN_BITS):
    """Morgan fingerprints as RDKit bit vectors; None for anything that will not parse."""
    from rdkit.Chem import rdFingerprintGenerator
    gen = rdFingerprintGenerator.GetMorganGenerator(radius=radius, fpSize=n_bits)
    out = []
    for s in smiles:
        m = Chem.MolFromSmiles(s)
        out.append(None if m is None else gen.GetFingerprint(m))
    return out


def fingerprint_matrix(fps):
    """Bit vectors as a dense (n, n_bits) uint8 array."""
    from rdkit import DataStructs
    out = np.zeros((len(fps), fps[0].GetNumBits()), dtype=np.uint8)
    for i, fp in enumerate(fps):
        DataStructs.ConvertToNumpyArray(fp, out[i])
    return out


def tanimoto(fp, others):
    """Tanimoto similarity of one fingerprint against a list of them."""
    from rdkit import DataStructs
    return np.asarray(DataStructs.BulkTanimotoSimilarity(fp, list(others)))
