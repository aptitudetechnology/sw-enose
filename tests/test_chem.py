import os

import numpy as np
import pytest

from sw_enose import chem

TABLE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "data/m2or/odorant_structures.csv")


def test_descriptor_set_is_capped_and_named():
    assert len(chem.DESCRIPTORS) <= 20 and len(chem.NAMES) == len(chem.DESCRIPTORS)


def test_known_values():
    d = dict(zip(chem.NAMES, chem.descriptors("CCS")))          # ethanethiol
    assert abs(d["mol_weight"] - 62.14) < 0.01
    assert d["n_carbon"] == 2 and d["n_sulfur"] == 1 and d["rings"] == 0
    b = dict(zip(chem.NAMES, chem.descriptors("c1ccccc1")))     # benzene
    assert b["aromatic_rings"] == 1 and b["n_carbon"] == 6


def test_bad_smiles_returns_none():
    assert chem.descriptors("not a molecule") is None


def test_scaffold_groups_analogues_and_empties_acyclics():
    assert chem.scaffold("CCS") == ""                            # acyclic
    assert chem.scaffold("c1ccccc1C") == chem.scaffold("c1ccccc1CC")   # toluene / ethylbenzene


def test_descriptors_are_finite():
    v = chem.descriptors("CC(=O)OC1=CC=CC=C1C(=O)O")
    assert v is not None and np.all(np.isfinite(v))


@pytest.mark.skipif(not os.path.exists(TABLE), reason="structures not fetched")
def test_every_committed_structure_parses_and_round_trips():
    from rdkit import Chem as C
    s = chem.load_structures(TABLE)
    assert len(s) == 180
    for key, smi in s.items():
        m = C.MolFromSmiles(smi)
        assert m is not None, key
        assert C.MolToInchiKey(m) == key, f"{key} does not match its SMILES"
        assert chem.descriptors(smi) is not None


def test_morgan_fingerprints_and_tanimoto():
    fps = chem.morgan_fingerprints(["CCS", "CCCS", "c1ccccc1", "not a molecule"])
    assert fps[3] is None and all(f is not None for f in fps[:3])
    assert fps[0].GetNumBits() == chem.MORGAN_BITS
    s = chem.tanimoto(fps[0], fps[:3])
    assert s[0] == 1.0                                  # identical to itself
    assert s[1] > s[2]                                  # propanethiol closer than benzene


def test_fingerprint_matrix_shape_and_content():
    fps = chem.morgan_fingerprints(["CCS", "c1ccccc1"])
    M = chem.fingerprint_matrix(fps)
    assert M.shape == (2, chem.MORGAN_BITS) and M.max() == 1 and M.sum() > 0
