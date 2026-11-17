import numpy as np

from sw_enose import plume, temporal


def test_relative_response_rises_with_gas_and_keeps_its_sign():
    r = temporal.relative_response(np.array([100.0, 80.0, 120.0]), 100.0)
    assert np.allclose(r, [0.0, 0.2, -0.2])         # signed: clipping here would flatten the noise


def test_gaussian_smooth_matches_plume_version():
    x = np.cumsum(np.random.default_rng(0).normal(size=500))
    assert np.allclose(temporal.gaussian_smooth(x, 30.0), plume._gaussian_trailing(x, 30.0))


def test_exp_highpass_removes_a_constant_and_keeps_a_step():
    const = np.full(500, 3.0)
    assert np.allclose(temporal.exp_highpass(const, 0.01, 0.4), 0.0)
    step = np.r_[np.zeros(200), np.ones(300)]
    y = temporal.exp_highpass(step, 0.01, 0.4)
    assert y[201] > 0.5 and abs(y[-1]) < 0.05       # responds at the edge, decays after


def test_adaptation_strength_zero_is_identity_and_one_is_highpass():
    x = np.cumsum(np.random.default_rng(1).normal(size=300))
    assert np.allclose(temporal.adaptation(x, 0.01, 0.4, strength=0.0), x)
    assert np.allclose(temporal.adaptation(x, 0.01, 0.4, strength=1.0),
                       temporal.exp_highpass(x, 0.01, 0.4))


def test_depression_suppresses_a_sustained_input_more_than_its_onset():
    y = temporal.synaptic_depression(np.full(2000, 0.5), 0.01)
    assert y[0] > y[-1]                              # resources deplete under sustained drive


def test_depression_preserves_small_fluctuation_after_its_startup_transient():
    """Clean-air noise must survive: clipping it flat is what broke bout detection once.

    Resources start full and settle over a few times tau, so the first second is a ramp that
    swamps a small signal; the demo discards the same warm-up.
    """
    rng = np.random.default_rng(3)
    x = rng.normal(scale=1e-3, size=4000)
    y = temporal.synaptic_depression(x, 0.01)[500:]
    assert np.corrcoef(x[500:], y)[0, 1] > 0.9
    assert np.ptp(y) > 0                             # fluctuation survives, not flattened


def test_depression_startup_transient_settles():
    y = temporal.synaptic_depression(np.zeros(4000), 0.01)
    assert abs(y[-1] - y[-500]) < 1e-6 and y[0] > y[-1]


def test_depression_handles_one_and_many_channels_alike():
    x = np.random.default_rng(2).random(400)
    one = temporal.synaptic_depression(x, 0.01)
    many = temporal.synaptic_depression(np.column_stack([x, x]), 0.01)
    assert np.allclose(many[:, 0], one) and np.allclose(many[:, 1], one)
