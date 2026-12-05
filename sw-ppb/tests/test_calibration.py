"""Unit tests for sw-ppb Milestone 2 drift recalibration (strict anti-leakage & sanity checks)."""

from pathlib import Path

import numpy as np
import pytest

from sw_ppb.calibration import (
    LogL2FrontEnd,
    apply_output_cal,
    choose_span_concentrations,
    eligible_drift_slices,
    evaluate_slice_recalibration,
    sample_calibration_split,
)
from sw_ppb.data import load_uci_drift
from sw_ppb.resolution import uci_drift_eval


def test_span_concentrations_exact_bracketing():
    u = np.array([10.0, 25.0, 50.0, 100.0, 250.0, 500.0])
    c1 = choose_span_concentrations(u, 1)
    assert len(c1) == 1 and c1[0] in (50.0, 100.0)
    c2 = choose_span_concentrations(u, 2)
    assert np.allclose(c2, [10.0, 500.0])
    c3 = choose_span_concentrations(u, 3)
    assert c3[0] == 10.0 and c3[-1] == 500.0 and len(c3) == 3
    c5 = choose_span_concentrations(u, 5)
    assert c5[0] == 10.0 and c5[-1] == 500.0 and len(np.unique(c5)) == 5


@pytest.mark.parametrize("protocol", ["span", "span_rep3", "random"])
@pytest.mark.parametrize("k", [1, 2, 3, 5])
def test_zero_concentration_leakage_in_split(protocol, k):
    c_te = np.repeat(np.array([10.0, 25.0, 50.0, 100.0, 200.0, 400.0]), 5)
    cal_idx, test_idx = sample_calibration_split(c_te, k, protocol=protocol, seed=7)
    assert len(np.intersect1d(cal_idx, test_idx)) == 0
    assert set(c_te[cal_idx]).isdisjoint(set(c_te[test_idx]))
    assert len(np.unique(c_te[cal_idx])) == k
    assert len(np.unique(c_te[test_idx])) == 6 - k
    expected_cal_n = 3 * k if protocol == "span_rep3" else k
    assert len(cal_idx) == expected_cal_n


def test_output_cal_recovers_exact_offset_and_affine_and_guards_negative_slope():
    # Exact pure multiplicative drift (log offset = -1.2)
    y_true = np.log([10.0, 50.0, 250.0])
    y_b1 = y_true - 1.2
    pred, mode = apply_output_cal(y_b1[:1], y_true[:1], y_b1)
    assert mode == "offset"
    assert np.allclose(pred, y_true)

    # Exact affine drift (y_b1 = 0.4 + 0.5 * y_true)
    y_b1_aff = 0.4 + 0.5 * y_true
    pred2, mode2 = apply_output_cal(y_b1_aff[[0, 2]], y_true[[0, 2]], y_b1_aff)
    assert mode2 == "affine"
    assert np.allclose(pred2, y_true)

    # Negative slope guard -> falls back cleanly to offset-only
    y_b1_inv = -0.8 * y_true + 5.0
    pred3, mode3 = apply_output_cal(y_b1_inv[[0, 2]], y_true[[0, 2]], y_b1_inv)
    assert mode3 == "offset_fallback"
    assert np.allclose(pred3, y_b1_inv + np.mean(y_true[[0, 2]] - y_b1_inv[[0, 2]]))


def test_log_l2_front_end_nonnegative_unit_norm():
    rng = np.random.default_rng(0)
    X_tr = rng.normal(size=(40, 16))
    X_te = rng.normal(size=(15, 16))
    fe = LogL2FrontEnd().fit(X_tr)
    Z_tr = fe.transform(X_tr)
    Z_te = fe.transform(X_te)
    assert Z_tr.shape == (40, 32)
    assert Z_te.shape == (15, 32)
    assert np.all(Z_tr >= 0.0) and np.all(Z_te >= 0.0)
    assert np.allclose(np.linalg.norm(Z_te, axis=1), 1.0, atol=1e-6)


def test_k0_matches_milestone1_bit_exact():
    raw_dir = Path(__file__).resolve().parents[2] / "data" / "uci_drift" / "raw"
    if not raw_dir.exists():
        pytest.skip("UCI Drift data not fetched")
    uci = load_uci_drift(raw_dir)
    slices = eligible_drift_slices(uci, min_n=15, min_conc=6, support_matched=True)
    assert len(slices) == 25

    # Check Ethanol Batch 2 & Batch 10 against M1 uci_drift_eval bit-for-bit
    m1_rows = {r["batch"]: r for r in uci_drift_eval(uci, 0, "ridge", support_matched=True)}
    for sl in slices:
        if sl.gas_idx == 0 and sl.batch in (2, 10):
            res = evaluate_slice_recalibration(sl, "ridge", "uncalibrated", 0)
            assert np.isclose(res["r95_tot"], m1_rows[sl.batch]["r95_tot"], rtol=0, atol=1e-12)
            assert np.isclose(res["r95_emp"], m1_rows[sl.batch]["r95_emp"], rtol=0, atol=1e-12)
