import numpy as np
import pytest
pd = pytest.importorskip("pandas")
from sw_enose import plume


def test_filter_matches_pandas():
    rng = np.random.default_rng(0)
    x = np.cumsum(rng.normal(size=3000)) + 500
    s = pd.Series(x).rolling(300, win_type="gaussian").mean(std=30.0).diff()
    ref = s.ewm(halflife=40, adjust=False, ignore_na=True).mean().values
    ref = ref[~np.isnan(ref)]
    ours = plume.filtered(x)
    assert ours.shape == ref.shape
    assert np.allclose(ours, ref, rtol=1e-9, atol=1e-12)


def test_bouts_on_known_signal():
    y = np.array([0, 1, 2, 1, 0, 1, 3, 2, 1.0])
    s, e, a = plume.bouts(y)
    # runs where y does not fall start at a fall->rise change
    assert list(s) == [4] and list(e) == [6] and np.allclose(a, [3.0])


def test_resample_drops_duplicates():
    t = np.array([0.0, 0.01, 0.01, 0.03])
    x = np.array([0.0, 1.0, 99.0, 3.0])
    g, r = plume.resample_linear(t, x, duration_s=0.03)
    assert np.allclose(g, [0.01, 0.02, 0.03]) and np.allclose(r, [1.0, 2.0, 3.0])
