import csv
import os

import numpy as np
import pytest

from sw_enose.m2or_matrix import load_matrix, observed

CSV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "data/m2or/repo/M2OR_20230428.csv")
COLS = ["species", "Parameter", "Mixture", "Gene ID", "InChI Key", "Name", "Responsive"]


def _write(tmp_path, rows):
    p = tmp_path / "m.csv"
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(COLS)
        w.writerows(rows)
    return str(p)


def _row(rec, od, resp, species="Homo sapiens", param="norm_other", mix="mono"):
    return [species, param, mix, rec, od, od.lower(), resp]


def test_builds_matrix_with_nan_for_unscreened(tmp_path):
    m = load_matrix(_write(tmp_path, [_row("OR1A1", "KEYA", "1"), _row("OR1A1", "KEYB", "0"),
                                      _row("OR2B1", "KEYA", "0")]))
    assert list(m["receptors"]) == ["OR1A1", "OR2B1"]
    assert m["y"][0, 0] == 1.0 and m["y"][0, 1] == 0.0
    assert np.isnan(m["y"][1, 1])            # never screened


def test_drops_conflicting_pairs_by_default(tmp_path):
    p = _write(tmp_path, [_row("OR1A1", "KEYA", "1"), _row("OR1A1", "KEYA", "0"),
                          _row("OR1A1", "KEYB", "1")])
    dropped = load_matrix(p)
    assert list(dropped["odorants"]) == ["KEYB"]               # the conflicted pair is gone,
    assert dropped["y"].shape == (1, 1)                        # and with it its whole column
    kept = load_matrix(p, drop_conflicts=False)
    assert list(kept["odorants"]) == ["KEYA", "KEYB"]
    assert kept["y"][0, 0] == 1.0                              # responsive wins when kept


def test_filters_species_mixtures_and_dose_response_rows(tmp_path):
    p = _write(tmp_path, [_row("OR1A1", "KEYA", "1"),
                          _row("OR9Z9", "KEYZ", "1", species="Mus musculus"),
                          _row("OR8Y8", "KEYY", "1", mix="mixture"),
                          _row("OR7X7", "KEYX", "1", param="ec50")])
    assert list(load_matrix(p)["receptors"]) == ["OR1A1"]


def test_observed_returns_only_screened_pairs(tmp_path):
    m = load_matrix(_write(tmp_path, [_row("OR1A1", "KEYA", "1"), _row("OR2B1", "KEYB", "0")]))
    r, o, y = observed(m)
    assert len(y) == 2 and set(y) == {0.0, 1.0}


@pytest.mark.skipif(not os.path.exists(CSV), reason="M2OR snapshot not fetched")
def test_real_snapshot():
    m = load_matrix(CSV)
    r, o, y = observed(m)
    assert m["y"].shape == (1020, 180)
    assert len(y) == 24735
    assert abs(y.mean() - 0.040) < 0.002
