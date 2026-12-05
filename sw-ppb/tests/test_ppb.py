"""Unit tests for sw_ppb concentration-resolution metrics and comparators."""

import numpy as np

from sw_ppb.resolution import (
    TWO_SAMPLE_Z95,
    fit_predict_log,
    miun_block_cv,
    resolution_metrics,
    uci_within_batch_eval,
)


def test_resolution_metrics_exact_zero_error_and_known_gaussian_noise():
    c = np.array([2.0, 5.0, 10.0, 20.0, 50.0])
    m0 = resolution_metrics(c, c)
    assert m0["mdare"] == 0.0
    assert m0["rmse_log"] == 0.0
    assert np.isclose(m0["bias_factor"], 1.0)
    assert np.isclose(m0["r95_emp"], 1.0)
    assert np.isclose(m0["r95_tot"], 1.0)

    # Known log-normal noise sigma = 0.20 (zero bias) -> both R95_emp and R95_tot ~ exp(2.772 * 0.20) = 1.741
    rng = np.random.default_rng(0)
    ct = np.full(500, 10.0)
    cp = ct * np.exp(rng.normal(0.0, 0.20, size=500))
    mg = resolution_metrics(ct, cp)
    expected = np.exp(TWO_SAMPLE_Z95 * 0.20)
    assert abs(mg["r95_tot"] - expected) < 0.08
    assert abs(mg["r95_emp"] - expected) < 0.10
    assert abs(mg["bias_factor"] - 1.0) < 0.05


def test_resolution_metrics_separates_systematic_drift_bias_from_spread():
    # Pure constant 3x multiplicative drift bias with zero spread:
    # r95_emp == 1.0 (precision intact), bias_factor == 3.0, r95_tot >> 3.0 (uncalibrated error huge)
    ct = np.array([5.0, 10.0, 20.0, 40.0])
    cp = 3.0 * ct
    m = resolution_metrics(ct, cp)
    assert np.isclose(m["r95_emp"], 1.0)
    assert np.isclose(m["bias_factor"], 3.0)
    assert m["r95_tot"] > 15.0


def test_comparators_recover_noiseless_log_linear_sensor():
    rng = np.random.default_rng(1)
    c = np.repeat([2.0, 5.0, 10.0, 25.0, 50.0], 10)
    # Sensor response proportional to log(c) + tiny noise
    X = np.column_stack([np.log(c), 2.0 * np.log(c) + 0.1, rng.normal(0, 0.01, len(c))])

    ct_f, cp_f = uci_within_batch_eval(X, c, "floor", mode="5fold")
    ct_r, cp_r = uci_within_batch_eval(X, c, "ridge", mode="5fold")
    ct_l, cp_l = uci_within_batch_eval(X, c, "ridge", mode="loco")

    mf = resolution_metrics(ct_f, cp_f)
    mr = resolution_metrics(ct_r, cp_r)
    ml = resolution_metrics(ct_l, cp_l)
    assert mf["r95_emp"] > 5.0
    assert mr["r95_emp"] < 1.15
    assert ml["r95_emp"] < 1.15


def test_miun_block_cv_respects_blocks():
    rng = np.random.default_rng(2)
    blocks = np.repeat(np.arange(6), 10)
    c = np.tile([2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 15.0, 18.0, 20.0, 25.0], 6)
    X = np.column_stack([np.log(c) + rng.normal(0, 0.05, len(c)), rng.normal(0, 1.0, len(c))])
    ct, cp = miun_block_cv(X, c, blocks, "ridge")
    m = resolution_metrics(ct, cp)
    assert m["n"] == 60
    assert m["r95_emp"] < 1.35
    # Floor must be much worse
    _, cp_f = miun_block_cv(X, c, blocks, "floor")
    assert resolution_metrics(ct, cp_f)["r95_emp"] > 4.0
